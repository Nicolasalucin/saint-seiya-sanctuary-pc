"""Pruebas de tools/perf/gpu_profile_sum.py con un archivo SINTÉTICO (sin datos del juego).

Correr:  python -m unittest tests.test_gpu_profile_sum -v     (desde la raíz del repo)
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "perf" / "gpu_profile_sum.py"


def run(text: str | None):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "prof.txt"
        if text is not None:
            p.write_text(text, encoding="utf-8")
        return subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOL), str(p)], capture_output=True, text=True, encoding="utf-8")


class GpuProfileSum(unittest.TestCase):
    def test_normal(self):
        # fotograma 1: 2 ms + 1 ms = 3 ms; fotograma 2: 10 ms; fotograma 3: 5 ms (con valores extra al final)
        text = (
            "1 0 raster 2000000 8 8\n"
            "1 1 present 1000000 640 480 1 2 3 4\n"
            "2 0 raster 10000000 8 8 7 7\n"
            "3 0 snapshot 5000000 1 1\n"
        )
        r = run(text)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("fotogramas: 3", r.stdout)
        self.assertIn("mediana 5.00", r.stdout)   # 3, 5, 10 -> mediana 5
        self.assertIn("max 10.00", r.stdout)
        self.assertIn("raster: 4.000", r.stdout)  # 12 ms / 3 fotogramas

    def test_lineas_malas_se_cuentan(self):
        r = run("1 0 raster 1000000 1 1\nbasura\n1 x raster 5 1 1\n1 2 raster -5 1 1\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("validas: 1, ignoradas: 3", r.stdout)

    def test_vacio_falla(self):
        r = run("")
        self.assertEqual(r.returncode, 1)

    def test_solo_basura_falla(self):
        r = run("hola mundo\nno es un perfil\n")
        self.assertEqual(r.returncode, 1)

    def test_no_existe_falla(self):
        r = run(None)
        self.assertEqual(r.returncode, 1)


if __name__ == "__main__":
    unittest.main()
