"""Pruebas de tools/re/ctor_table.py con un ELF32 SINTÉTICO (sin datos del juego).

Correr:  python -m unittest tests.test_ctor_table -v     (desde la raíz del repo)
"""
from __future__ import annotations

import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "re" / "ctor_table.py"
BASE = 0x00100000


def make_elf(words: list[int]) -> bytes:
    """ELF32 mínimo: cabecera de 52 B + 1 program header (PT_LOAD en BASE) + datos desde el offset 0x80."""
    data = b"".join(struct.pack("<I", w) for w in words)
    ehdr = bytearray(52)
    ehdr[0:4] = b"\x7fELF"
    struct.pack_into("<I", ehdr, 28, 52)          # e_phoff
    struct.pack_into("<HH", ehdr, 42, 32, 1)      # e_phentsize, e_phnum
    ph = struct.pack("<8I", 1, 0x80, BASE, BASE, len(data), len(data), 7, 4)
    return bytes(ehdr) + ph + b"\x00" * (0x80 - 52 - 32) + data


class CtorTableTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        # palabras: [0] dato no puntero, [1] nulo, [2..5] punteros a código, [6] valor fuera de rango
        self.words = [0x12345678, 0, 0x00100010, 0x00100020, 0x00100030, 0x00100040, 0xDEADBEEF]
        self.elf = self.dir / "t.elf"
        self.elf.write_bytes(make_elf(self.words))
        self.t_start = BASE + 2 * 4
        self.t_end = BASE + 6 * 4

    def tearDown(self):
        self.tmp.cleanup()

    def run_tool(self, *args: str):
        return subprocess.run([sys.executable, str(TOOL), "--elf", str(self.elf), *args], capture_output=True, text=True, encoding="utf-8")

    def test_explicit_range_reads_entries(self):
        r = self.run_tool("--start", hex(self.t_start), "--end", hex(self.t_end))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("4 entradas", r.stdout)
        self.assertIn("0x100010", r.stdout)
        self.assertNotIn("ADVERTENCIA", r.stderr)

    def test_explicit_range_warns_on_non_pointer(self):
        r = self.run_tool("--start", hex(BASE), "--end", hex(self.t_end))  # incluye 0x12345678 y 0
        self.assertEqual(r.returncode, 0)
        self.assertIn("ADVERTENCIA", r.stderr)

    def test_inferred_start_stops_at_null_and_says_so(self):
        r = self.run_tool("--end", hex(self.t_end))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("INFERIDA", r.stdout)
        self.assertIn("4 entradas", r.stdout)
        self.assertIn("palabra nula", r.stderr)

    def test_rejects_misaligned_and_reversed_ranges(self):
        self.assertEqual(self.run_tool("--start", hex(self.t_start + 1), "--end", hex(self.t_end)).returncode, 2)
        self.assertEqual(self.run_tool("--start", hex(self.t_end), "--end", hex(self.t_start)).returncode, 2)

    def test_entries_out_is_idempotent_and_normalizes_existing_tokens(self):
        out = self.dir / "entries.txt"
        out.write_text("# comentario\n0x00100010\n100020", encoding="utf-8")  # sin salto de línea final, con 0x y ceros
        args = ("--start", hex(self.t_start), "--end", hex(self.t_end), "--entries-out", str(out))
        self.assertEqual(self.run_tool(*args).returncode, 0)
        lines = [l for l in out.read_text(encoding="utf-8").split("\n") if l.strip()]
        self.assertEqual(lines[-2:], ["100030", "100040"])      # solo se agregaron las 2 faltantes
        self.assertEqual(lines[:3], ["# comentario", "0x00100010", "100020"])  # lo anterior queda intacto
        self.assertTrue(out.read_text(encoding="utf-8").endswith("\n"))
        before = out.read_text(encoding="utf-8")
        self.assertEqual(self.run_tool(*args).returncode, 0)
        self.assertEqual(out.read_text(encoding="utf-8"), before, "una segunda corrida no debe cambiar nada")

    def test_symbols_csv_has_header_sorted_unique_entries(self):
        out = self.dir / "entry_points.csv"
        r = self.run_tool("--start", hex(self.t_start), "--end", hex(self.t_end), "--symbols-csv", str(out), "--finding", "F-9999")
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = out.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[0], "address,name,kind,confidence,finding")
        self.assertEqual(lines[1:], [f"0x{a:08X},,entry,alta,F-9999" for a in (0x100010, 0x100020, 0x100030, 0x100040)])

    def test_address_outside_elf_is_reported_not_crashing(self):
        r = self.run_tool("--start", hex(BASE + 0x1000), "--end", hex(BASE + 0x1008))
        self.assertEqual(r.returncode, 0)
        self.assertIn("fuera del ELF", r.stderr)


if __name__ == "__main__":
    unittest.main()
