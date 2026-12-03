"""Pruebas de tools/perf/wgpu_time_windows.py con un log SINTÉTICO (sin datos del juego).

Correr:  python -m unittest tests.test_wgpu_time_windows -v     (desde la raíz del repo)
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "perf" / "wgpu_time_windows.py"
sys.path.insert(0, str(ROOT / "tools" / "perf"))
import wgpu_time_windows as w  # noqa: E402

LOG = (
    "ruido que no es un bloque\n"
    "[wgpu-time] 500 vblanks: 10.00 ms a vblank, thread processor 5.00 ms, in wgpu 1.000 ms (processor 0.5), own work 1 ms, 1.0 submits, 5 KiB written;\n"
    "[gs] download 8x8 psm 00\n"
    "[wgpu-time] 500 vblanks: 20.00 ms a vblank, thread processor 5.00 ms\n"
    "[wgpu-time] 500 vblanks: 0.00 ms a vblank, thread processor 5.00 ms\n"   # inválido: 0 ms
    "[wgpu-time] 250 vblanks: 40.00 ms a vblank, thread processor 5.00 ms\n"
)


def run(text, *extra):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "run.log"
        p.write_text(text, encoding="utf-8")
        return subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOL), str(p), *extra], capture_output=True, text=True, encoding="utf-8")


class Units(unittest.TestCase):
    def test_parse_ignora_ruido_y_valores_invalidos(self):
        self.assertEqual(w.parse(LOG.splitlines()), [(500, 10.0), (500, 20.0), (250, 40.0)])

    def test_windows_acumula_vblanks(self):
        win = w.windows([(500, 10.0), (500, 20.0)])
        self.assertEqual([(a, b) for a, b, _, _ in win], [(0, 500), (500, 1000)])
        self.assertAlmostEqual(win[0][3], 100.0)
        self.assertAlmostEqual(win[1][3], 50.0)

    def test_resumen_pondera_por_tiempo_no_promedia_fps(self):
        # 500 vblanks a 10 ms (5 s) + 500 a 20 ms (10 s): 1000 vblanks en 15 s = 66,67 f/s (no 75 = promedio de 100 y 50)
        total, med, lo, hi = w.summarize(w.windows([(500, 10.0), (500, 20.0)]))
        self.assertAlmostEqual(total, 1000 / 15.0)
        self.assertAlmostEqual(med, 75.0)
        self.assertEqual((lo, hi), (50.0, 100.0))
        self.assertIsNone(w.summarize([]))


class Cli(unittest.TestCase):
    def test_normal_y_rango(self):
        r = run(LOG)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("3 bloques", r.stdout)
        r = run(LOG, "--from-block", "2", "--to-block", "2")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("1 bloques (de 3)", r.stdout)
        self.assertIn("f/s total 50.00", r.stdout)

    def test_sin_bloques_falla(self):
        r = run("nada\notra cosa\n")
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stderr)

    def test_rango_vacio_falla(self):
        r = run(LOG, "--from-block", "9")
        self.assertEqual(r.returncode, 1)

    def test_no_existe_falla(self):
        r = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOL), "no_existe.log"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 1)


if __name__ == "__main__":
    unittest.main()
