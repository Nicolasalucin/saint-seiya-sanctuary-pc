"""Pruebas de tools/iso/ con una imagen ISO9660 SINTÉTICA (sin datos del juego).

Correr:  python -m unittest tests.test_iso_tools -v     (desde la raíz del repo)
"""
from __future__ import annotations

import hashlib
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "iso"))
from iso9660 import Entry, Iso, SECTOR  # noqa: E402
import extract  # noqa: E402

BOOT = b"BOOT-FILE-CONTENT" * 50  # 850 B: no es múltiplo de sector


def record(name: bytes, lba: int, size: int, flags: int = 0) -> bytes:
    n = 33 + len(name)
    n += n % 2
    r = bytearray(n)
    r[0] = n
    r[2:6] = struct.pack("<I", lba)
    r[6:10] = struct.pack(">I", lba)
    r[10:14] = struct.pack("<I", size)
    r[14:18] = struct.pack(">I", size)
    r[25] = flags
    r[32] = len(name)
    r[33 : 33 + len(name)] = name
    return bytes(r)


def dir_sector(entries: list[bytes], self_lba: int, parent_lba: int) -> bytes:
    body = record(b"\x00", self_lba, SECTOR, 2) + record(b"\x01", parent_lba, SECTOR, 2) + b"".join(entries)
    return body.ljust(SECTOR, b"\x00")


def build_iso(extra_root_entries: list[bytes] | None = None, volume: str = "TESTVOL", boot_lba: int = 20, total_sectors: int = 40) -> bytes:
    """Sectores: 16=PVD, 18=raíz, 19=subdirectorio SUB, 20=SYSTEM/BOOT, 21=A.BIN, 22=SUB/B.BIN."""
    img = bytearray(total_sectors * SECTOR)
    a_data, b_data = b"hello" * 1000, b"deep"
    img[20 * SECTOR : 20 * SECTOR + len(BOOT)] = BOOT
    img[21 * SECTOR : 21 * SECTOR + len(a_data)] = a_data
    img[22 * SECTOR : 22 * SECTOR + len(b_data)] = b_data
    root_entries = [
        record(b"BOOT.ELF;1", boot_lba, len(BOOT)),
        record(b"A.BIN;1", 21, len(a_data)),
        record(b"SUB", 19, SECTOR, 2),
    ] + (extra_root_entries or [])
    img[18 * SECTOR : 19 * SECTOR] = dir_sector(root_entries, 18, 18)
    img[19 * SECTOR : 20 * SECTOR] = dir_sector([record(b"B.BIN;1", 22, len(b_data))], 19, 18)
    pvd = bytearray(SECTOR)
    pvd[0], pvd[1:6] = 1, b"CD001"
    pvd[40:72] = volume.encode().ljust(32)
    pvd[80:84] = struct.pack("<I", total_sectors)
    pvd[156:190] = record(b"\x00", 18, SECTOR, 2)[:34].ljust(34, b"\x00")
    img[16 * SECTOR : 17 * SECTOR] = pvd
    return bytes(img)


class IsoReaderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, data: bytes, name: str = "t.iso") -> Path:
        p = self.dir / name
        p.write_bytes(data)
        return p

    def test_lists_files_in_order_and_reads_exact_sizes(self):
        with Iso(self.write(build_iso())) as iso:
            self.assertEqual(iso.volume_id, "TESTVOL")
            files = list(iso.files())
            self.assertEqual([f.path for f in files], ["A.BIN", "BOOT.ELF", "SUB/B.BIN"])
            self.assertEqual(iso.read_all(iso.find("boot.elf")), BOOT)  # tamaño no múltiplo de sector, sin relleno
            self.assertEqual(iso.read_all(iso.find("SUB/B.BIN")), b"deep")

    def test_rejects_file_extent_past_end_of_image(self):
        with Iso(self.write(build_iso(total_sectors=40))) as iso:
            past_end = Entry(path="X", lba=39, size=10 * SECTOR, is_dir=False)  # empieza dentro y termina fuera
            with self.assertRaises(ValueError):
                iso.read_all(past_end)

    def test_rejects_directory_cycle(self):
        loop = build_iso(extra_root_entries=[record(b"LOOP", 18, SECTOR, 2)])  # apunta a la raíz
        with Iso(self.write(loop)) as iso:
            with self.assertRaises(ValueError):
                list(iso.files())

    def test_rejects_multi_extent_and_duplicates(self):
        multi = build_iso(extra_root_entries=[record(b"BIG.BIN;1", 21, 10, 0x80)])
        with Iso(self.write(multi)) as iso:
            with self.assertRaises(ValueError):
                list(iso.files())
        dup = build_iso(extra_root_entries=[record(b"A.BIN;1", 21, 5)])
        with Iso(self.write(dup, "d.iso")) as iso:
            with self.assertRaises(ValueError):
                list(iso.files())

    def test_rejects_non_iso_sizes(self):
        with self.assertRaises(ValueError):
            Iso(self.write(b"x" * 1000))


class ExtractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = self.dir = Path(self.tmp.name)
        self.iso = d / "t.iso"
        self.iso.write_bytes(build_iso())
        self.ref = d / "ref.json"
        self.write_ref(hashlib.sha256(BOOT).hexdigest())
        self.manifest, self.out = d / "manifest.sha256", d / "out"

    def tearDown(self):
        self.tmp.cleanup()

    def write_ref(self, boot_sha: str):
        self.ref.write_text(json.dumps({"volume_id": "TESTVOL", "boot_file": "BOOT.ELF", "boot_file_sha256": {"value": boot_sha}}), encoding="utf-8")

    def run_extract(self, *extra: str) -> int:
        cmd = [sys.executable, str(ROOT / "tools" / "iso" / "extract.py"), "--iso", str(self.iso), "--out", str(self.out),
               "--manifest", str(self.manifest), "--reference", str(self.ref), *extra]
        return subprocess.run(cmd, capture_output=True, text=True).returncode

    def test_manifest_is_created_only_on_request_and_is_reproducible(self):
        self.assertEqual(self.run_extract(), 1, "sin manifiesto y sin --update debe fallar")
        self.assertFalse(self.out.exists(), "no debe extraer si falló")
        self.assertEqual(self.run_extract("--update"), 0)
        first = self.manifest.read_text(encoding="utf-8")
        self.assertEqual(self.run_extract(), 0, "la segunda corrida debe coincidir con el manifiesto")
        self.assertEqual(self.manifest.read_text(encoding="utf-8"), first)
        self.assertEqual((self.out / "BOOT.ELF").read_bytes(), BOOT)
        self.assertEqual((self.out / "SUB" / "B.BIN").read_bytes(), b"deep")
        self.assertIn(f"{hashlib.sha256(BOOT).hexdigest()}  BOOT.ELF", first)

    def test_tampered_manifest_fails_and_extracts_nothing(self):
        self.assertEqual(self.run_extract("--update"), 0)
        text = self.manifest.read_text(encoding="utf-8")
        self.manifest.write_text("0" + text[1:], encoding="utf-8")
        import shutil
        shutil.rmtree(self.out)
        self.assertEqual(self.run_extract(), 1)
        self.assertFalse(self.out.exists())

    def test_wrong_boot_hash_fails_before_writing(self):
        self.write_ref("0" * 64)
        self.assertEqual(self.run_extract("--update"), 1)
        self.assertFalse(self.out.exists())
        self.assertFalse(self.manifest.exists())

    def test_wrong_volume_fails(self):
        self.iso.write_bytes(build_iso(volume="OTHER"))
        self.assertEqual(self.run_extract("--update"), 1)

    def test_size_limit_skips_large_files_but_still_hashes_them(self):
        self.assertEqual(self.run_extract("--update", "--max-mb", "0"), 0)
        self.assertFalse((self.out / "A.BIN").exists())
        self.assertIn("A.BIN", self.manifest.read_text(encoding="utf-8"))

    def test_safe_target_rejects_dangerous_names(self):
        out = self.dir / "o"
        for bad in ("../x", "a/../../x", "/abs", "a:stream", "a\\b", ""):
            with self.assertRaises(ValueError, msg=bad):
                extract.safe_target(out, bad)
        self.assertEqual(extract.safe_target(out, "ok/file.bin"), (out / "ok" / "file.bin").resolve())


if __name__ == "__main__":
    unittest.main()
