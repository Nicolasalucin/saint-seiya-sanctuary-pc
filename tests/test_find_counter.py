"""Prueba de tools/re/find_counter.py con volcados SINTÉTICOS de 32 MB (sin datos del juego).

Correr:  python -m unittest tests.test_find_counter -v     (desde la raíz del repo)
"""
from __future__ import annotations

import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "tools" / "re" / "find_counter.py"
RAM = 32 * 1024 * 1024


def dump(path: Path, words: dict[int, int]) -> None:
    buf = bytearray(RAM)
    for addr, val in words.items():
        struct.pack_into("<I", buf, addr, val & 0xFFFFFFFF)
    path.write_bytes(bytes(buf))


class FindCounterTests(unittest.TestCase):
    def run_tool(self, *args: str):
        return subprocess.run([sys.executable, str(TOOL), *args], capture_output=True, text=True, encoding="utf-8")

    def test_finds_exact_delta_and_ignores_others(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            dump(d / "a.bin", {0x100: 1000, 0x200: 7, 0x300: 5, 0x400: 0xFFFFFFF0})
            dump(d / "b.bin", {0x100: 1500, 0x200: 7, 0x300: 6, 0x400: 0xFFFFFFF0 + 500})   # 0x400 desborda: módulo 2^32
            r = self.run_tool(str(d / "a.bin"), str(d / "b.bin"), "--delta", "500")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("0x00000100", r.stdout)
            self.assertIn("0x00000400", r.stdout)          # contador que da la vuelta
            self.assertNotIn("0x00000200", r.stdout)       # no cambia
            self.assertNotIn("0x00000300", r.stdout)       # cambia 1, no 500

    def test_third_dump_confirms_only_real_counter(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            dump(d / "a.bin", {0x100: 10, 0x500: 40})
            dump(d / "b.bin", {0x100: 510, 0x500: 540})     # los dos cumplen A->B = 500
            dump(d / "c.bin", {0x100: 810, 0x500: 541})     # solo 0x100 sigue avanzando 300
            r = self.run_tool(str(d / "a.bin"), str(d / "b.bin"), "--delta", "500", "--third", str(d / "c.bin"), "--delta2", "300")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("0x00000100", r.stdout)
            self.assertNotIn("0x00000500", r.stdout)

    def test_no_candidates_and_bad_input(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            dump(d / "a.bin", {0x100: 1})
            dump(d / "b.bin", {0x100: 2})
            self.assertEqual(self.run_tool(str(d / "a.bin"), str(d / "b.bin"), "--delta", "500").returncode, 1)
            (d / "corto.bin").write_bytes(b"\x00" * 100)
            r = self.run_tool(str(d / "a.bin"), str(d / "corto.bin"), "--delta", "1")
            self.assertEqual(r.returncode, 1)
            self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
