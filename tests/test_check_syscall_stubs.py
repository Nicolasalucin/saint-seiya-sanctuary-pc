"""Pruebas de tools/re/check_syscall_stubs.py con un ELF32 y un TOML SINTÉTICOS (sin datos del juego).

Correr:  python -m unittest tests.test_check_syscall_stubs -v     (desde la raíz del repo)
"""
from __future__ import annotations

import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "re" / "check_syscall_stubs.py"
BASE = 0x00100000

LI_V1 = lambda n: 0x24030000 | (n & 0xFFFF)  # addiu v1, zero, n
SYSCALL, JR_RA, NOP = 0x0000000C, 0x03E00008, 0x00000000


def make_elf(words: list[int]) -> bytes:
    data = b"".join(struct.pack("<I", w) for w in words)
    ehdr = bytearray(52)
    ehdr[0:4] = b"\x7fELF"
    struct.pack_into("<I", ehdr, 28, 52)
    struct.pack_into("<HH", ehdr, 42, 32, 1)
    ph = struct.pack("<8I", 1, 0x80, BASE, BASE, len(data), len(data), 7, 4)
    return bytes(ehdr) + ph + b"\x00" * (0x80 - 52 - 32) + data


class CheckSyscallStubsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        words = [
            LI_V1(2), SYSCALL, JR_RA, NOP,                  # 0x100000 SetGsCrt  (patrón exacto, v1=2)
            LI_V1(-26), SYSCALL, JR_RA, NOP,                # 0x100010 iEnableIntc (negativo)
            0x08000000 | ((BASE >> 2) & 0x03FFFFFF), NOP, NOP, NOP,   # 0x100020 salto (j) al envoltorio
            LI_V1(5), SYSCALL, JR_RA, 0x24020001,           # 0x100030 delay slot que NO es nop -> fuera de patrón
            LI_V1(90), SYSCALL, JR_RA, NOP,                 # 0x100040 envoltorio (v1=90) que NO está en el TOML
        ]
        self.elf = d / "t.elf"
        self.elf.write_bytes(make_elf(words))
        self.toml = d / "f.toml"
        self.toml.write_text('[general]\nstubs = [\n  "SetGsCrt@0x00100000",\n  "iEnableIntc@0x00100010",\n  "SleepThread@0x00100020",\n  "Raro@0x00100030",\n]\n', encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def run_tool(self, toml: Path | None = None):
        return subprocess.run([sys.executable, str(TOOL), "--elf", str(self.elf), "--toml", str(toml or self.toml)],
                              capture_output=True, text=True, encoding="utf-8")

    def test_exact_pattern_negative_numbers_and_out_of_pattern(self):
        r = self.run_tool()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("selectores: 4 | patrón exacto: 2 | fuera de patrón: 2", r.stdout)
        self.assertIn("SetGsCrt", r.stdout)
        self.assertIn("v1=2", r.stdout)
        self.assertIn("v1=-26", r.stdout)
        self.assertIn("FUERA DE PATRÓN 0x00100020", r.stdout)
        self.assertIn("(j 0x100000)", r.stdout)
        self.assertIn("FUERA DE PATRÓN 0x00100030", r.stdout)  # el delay slot no es nop

    def test_csv_scan_finds_wrappers_missing_from_toml_and_skips_labels(self):
        csv_path = Path(self.tmp.name) / "f.csv"
        csv_path.write_text(
            "Name,Start,End,Size\n"
            "SetGsCrt,0x00100000,0x00100010,16\n"
            "caseD_1,0x00100010,0x00100020,16\n"            # etiqueta: debe ignorarse aunque tenga el patrón
            "Raro,0x00100030,0x00100040,16\n"              # delay slot no nop: no cuenta
            "FUN_00100040,0x00100040,0x00100050,16\n",
            encoding="utf-8")
        r = subprocess.run([sys.executable, str(TOOL), "--elf", str(self.elf), "--csv", str(csv_path), "--toml", str(self.toml)],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("[CSV] funciones revisadas: 3 | con patrón exacto de envoltorio: 2", r.stdout)
        self.assertIn("FUN_00100040", r.stdout)
        self.assertIn("v1=   90", r.stdout)
        self.assertIn("<- NO está en stubs del TOML", r.stdout)
        self.assertEqual(r.stdout.count("<- NO está en stubs del TOML"), 1)  # SetGsCrt sí está en el TOML

    def test_requires_toml_or_csv(self):
        r = subprocess.run([sys.executable, str(TOOL), "--elf", str(self.elf)], capture_output=True, text=True, encoding="utf-8")
        self.assertNotEqual(r.returncode, 0)

    def test_toml_without_selectors_fails(self):
        empty = Path(self.tmp.name) / "vacio.toml"
        empty.write_text("[general]\nstubs = []\n", encoding="utf-8")
        self.assertEqual(self.run_tool(empty).returncode, 1)


if __name__ == "__main__":
    unittest.main()
