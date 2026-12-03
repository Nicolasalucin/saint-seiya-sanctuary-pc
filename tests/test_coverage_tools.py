"""Pruebas de tools/re/coverage_check.py y tools/re/function_overlaps.py con CSV y trazas SINTÉTICOS (sin datos del juego).

Correr:  python -m unittest tests.test_coverage_tools -v     (desde la raíz del repo)
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COVERAGE = ROOT / "tools" / "re" / "coverage_check.py"
OVERLAPS = ROOT / "tools" / "re" / "function_overlaps.py"

CSV = (
    "Name,Start,End,Size\n"
    "entry,0x00100008,0x00100018,16\n"               # `entry` SÍ es una función (error nº 18)
    "FUN_00100020,0x00100020,0x00100040,32\n"
    "entry_00100030,0x00100030,0x00100034,4\n"        # etiqueta DENTRO de FUN_00100020
    "entry_00100100,0x00100100,0x00100104,4\n"        # etiqueta HUÉRFANA
    "entry_abc,0x00100300,0x00100310,16\n"            # NO es etiqueta (no tiene 8 hex): es una función real
)


def run(script: Path, *args: str):
    return subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True, encoding="utf-8")


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.csv = self.dir / "f.csv"
        self.csv.write_text(CSV, encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def trace(self, *addrs: int) -> Path:
        p = self.dir / "t.txt"
        p.write_text("\n".join(f"{a:08x}" for a in addrs) + "\n", encoding="utf-8")
        return p

    def test_classification_of_every_kind(self):
        t = self.trace(0x100008, 0x100024, 0x100030, 0x100100, 0x100200, 0x100300)
        r = run(COVERAGE, "--csv", str(self.csv), "--trace", str(t), "--show", "0")
        self.assertEqual(r.returncode, 1, r.stdout)  # 0x100200 no está cubierta
        for linea in ("inicio de función: 2", "interior de función: 1", "etiqueta dentro de función: 1",
                      "etiqueta HUÉRFANA (fuera de toda función): 1", "NO cubierta: 1"):
            self.assertIn(linea, r.stdout)

    def test_strict_counts_orphan_labels_as_uncovered(self):
        t = self.trace(0x100008, 0x100100)  # solo una etiqueta huérfana, nada "NO cubierta"
        normal = run(COVERAGE, "--csv", str(self.csv), "--trace", str(t), "--show", "0")
        strict = run(COVERAGE, "--csv", str(self.csv), "--trace", str(t), "--show", "0", "--strict")
        self.assertEqual(normal.returncode, 0, normal.stdout)
        self.assertEqual(strict.returncode, 1, strict.stdout)
        self.assertIn("criterio ESTRICTO: sin cubrir = 1", strict.stdout)

    def test_entries_csv_adds_and_never_overwrites_previous_work(self):
        out = self.dir / "dyn.csv"
        out.write_text("address,name,kind,confidence,finding\n0x00100999,,entry,alta,F-0001\n", encoding="utf-8")
        t = self.trace(0x100100, 0x100200)
        args = ("--csv", str(self.csv), "--trace", str(t), "--show", "0", "--strict", "--entries-csv", str(out), "--finding", "F-0018")
        self.assertEqual(run(COVERAGE, *args).returncode, 1)
        lines = out.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[0], "address,name,kind,confidence,finding")
        self.assertEqual(sorted(lines[1:]), sorted(["0x00100999,,entry,alta,F-0001", "0x00100100,,entry,alta,F-0018", "0x00100200,,entry,alta,F-0018"]))
        before = out.read_text(encoding="utf-8")
        run(COVERAGE, *args)
        self.assertEqual(out.read_text(encoding="utf-8"), before, "una segunda corrida no debe cambiar nada")
        self.assertFalse(list(self.dir.glob("*.tmp")), "no deben quedar temporales")

    def test_empty_trace_is_an_error_not_a_crash(self):
        t = self.dir / "vacia.txt"
        t.write_text("", encoding="utf-8")
        r = run(COVERAGE, "--csv", str(self.csv), "--trace", str(t))
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("Traceback", r.stderr)

    def test_trace_with_bom_is_accepted(self):
        t = self.dir / "bom.txt"
        t.write_bytes(b"\xef\xbb\xbf00100008\n")
        self.assertEqual(run(COVERAGE, "--csv", str(self.csv), "--trace", str(t), "--show", "0").returncode, 0)


class OverlapTests(unittest.TestCase):
    def test_nested_and_partial_pairs_and_labels_ignored(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "f.csv"
            p.write_text(
                "Name,Start,End,Size\n"
                "FUN_A,0x00000100,0x00000200,16\n"
                "FUN_B,0x00000120,0x00000140,32\n"        # anidada en A
                "FUN_C,0x000001F0,0x00000300,16\n"        # parcial con A
                "entry_00000130,0x00000130,0x00000134,4\n"  # etiqueta: se ignora
                "caseD_1,0x00000150,0x00000154,4\n",
                encoding="utf-8")
            r = run(OVERLAPS, "--csv", str(p))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("funciones: 3 | pares solapados: 2 (1 anidadas, 1 parciales)", r.stdout)
            self.assertIn("A=FUN_A", r.stdout)


if __name__ == "__main__":
    unittest.main()
