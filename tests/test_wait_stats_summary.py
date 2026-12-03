"""Pruebas de tools/perf/wait_stats_summary.py con líneas SINTÉTICAS con el formato de runtime/src/gs/queue.cpp (sin datos del juego).

Correr:  python -m unittest tests.test_wait_stats_summary -v     (desde la raíz del repo)
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "perf" / "wait_stats_summary.py"
sys.path.insert(0, str(ROOT / "tools" / "perf"))
import wait_stats_summary as ws  # noqa: E402


def first(frame, fps, total, present, download):
    return (f"[wait-stats] f{frame} {fps:.1f} frames/s, game pictures 35 of 70 refreshes, {1000 / fps:.2f} ms/frame; emulation thread waits {total:.2f} ms/frame "
            f"(present {present:.2f} in 0.50 waits, download {download:.2f} in 0.50, vu-fence+other 0.10 in 0.20, state 0.00, ring-full 0.05); "
            f"vu thread ring-full wait 0.20 ms/frame; window thread busy 40 %; pictures in flight at frame end 1.50\n")


def second(cpu, wait, none):
    return (f"[wait-stats]   emulation thread: {cpu:.2f} ms/frame of its own CPU time, {wait:.2f} ms/frame waiting (counted above), "
            f"{none:.2f} ms/frame neither (paused by the system, other waits)\n")


LOG = (
    "ruido\n"
    + first(100, 50.0, 6.0, 5.0, 0.0) + second(8.0, 6.0, 6.0)
    + "[wait-stats]   frame end (ms, wait inside it): vblank to the game's FINISH write 1.00 (0.50)\n"
    + first(200, 100.0, 2.0, 0.5, 1.0) + second(6.0, 2.0, 2.0)
    + first(300, 100.0, 4.0, 3.0, 0.5) + second(5.0, 4.0, 1.0)
)


# Pelea a 100 f/s, una línea de carga de 1 fotograma lentísimo (0,8 f/s = 1250 ms) y pelea a 50 f/s (el caso que falló en noche 9).
LOAD = (
    first(100, 100.0, 1.0, 0.0, 0.0) + second(5.0, 1.0, 0.0)          # primera del log: sin peso conocido
    + first(200, 100.0, 2.0, 0.0, 1.0) + second(6.0, 2.0, 2.0)        # 100 fotogramas
    + first(201, 0.8, 1000.0, 0.0, 900.0) + second(250.0, 1000.0, 0.0)  # 1 fotograma de carga
    + first(301, 50.0, 6.0, 0.0, 4.0) + second(10.0, 6.0, 4.0)        # 100 fotogramas
)


def run(text, *extra):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "run.log"
        p.write_text(text, encoding="utf-8")
        return subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOL), str(p), *extra], capture_output=True, text=True, encoding="utf-8")


class Units(unittest.TestCase):
    def test_parse_empareja_y_extrae(self):
        rows = ws.parse(LOG.splitlines())
        self.assertEqual([r[0] for r in rows], [100, 200, 300])
        self.assertEqual(rows[0][1][0], 50.0)      # frames/s
        self.assertEqual(rows[0][1][2], 6.0)       # espera total de la emulación
        self.assertEqual(rows[0][2], [8.0, 6.0, 6.0])

    def test_valores_negativos(self):
        # "neither" sale negativo en los logs reales (-0.99); antes el parser descartaba la fila en silencio
        rows = ws.parse((first(10, 50.0, 1.0, 1.0, 0.0) + second(9.94, 6.36, -0.99)).splitlines())
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][2], [9.94, 6.36, -0.99])

    def test_sin_emparejar_se_cuenta(self):
        unpaired = []
        ws.parse((first(1, 50.0, 1.0, 1.0, 0.0) + first(2, 50.0, 1.0, 1.0, 0.0) + second(1.0, 1.0, 0.0)
                  + first(3, 50.0, 1.0, 1.0, 0.0)).splitlines(), unpaired)
        self.assertEqual(unpaired, [1, 3])

    def test_primera_sin_segunda_se_descarta(self):
        rows = ws.parse((first(1, 50.0, 1.0, 1.0, 0.0)).splitlines())
        self.assertEqual(rows, [])

    def test_medias(self):
        rows = ws.parse(LOG.splitlines())
        a, b = ws.means(rows)
        self.assertAlmostEqual(a[0], (50 + 100 + 100) / 3)
        self.assertAlmostEqual(b[0], (8 + 6 + 5) / 3)


class Weighted(unittest.TestCase):
    def test_pesos_desde_la_linea_anterior(self):
        w = ws.weights(ws.parse(LOAD.splitlines()))
        self.assertEqual([(r[0], d) for r, d in w], [(200, 100), (201, 1), (301, 100)])

    def test_linea_de_carga_pesa_un_fotograma(self):
        a, b, frames = ws.weighted_means(ws.weights(ws.parse(LOAD.splitlines())))
        self.assertEqual(frames, 201)
        time = 100 * 10.0 + 1 * 1250.0 + 100 * 20.0
        self.assertAlmostEqual(a[0], 1000 * 201 / time)                       # f/s = 1000·Σf / Σ(f·ms)
        self.assertAlmostEqual(a[1], time / 201)                              # ms/frame
        self.assertAlmostEqual(a[5], (100 * 1.0 + 900.0 + 100 * 4.0) / 201)   # descarga
        self.assertAlmostEqual(a[12], 40.0)                                   # ocupado %: todas 40
        self.assertAlmostEqual(b[0], (100 * 6.0 + 250.0 + 100 * 10.0) / 201)
        # la media simple da otra cosa: (100 + 0,8 + 50) / 3
        self.assertAlmostEqual(ws.means(ws.parse(LOAD.splitlines())[1:])[0][0], (100 + 0.8 + 50) / 3)

    def test_cli_weighted_y_rango_con_anterior_fuera(self):
        r = run(LOAD, "--weighted")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("3 segundos", r.stdout)
        self.assertIn("ponderado por 201 fotogramas", r.stdout)
        r = run(LOAD, "--weighted", "--from-frame", "250")   # la anterior (201) queda fuera pero da el peso
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("ponderado por 100 fotogramas", r.stdout)
        self.assertIn("50.00", r.stdout)

    def test_cli_weighted_solo_primera_falla(self):
        r = run(first(100, 50.0, 1.0, 1.0, 0.0) + second(8.0, 1.0, 0.0), "--weighted")
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stderr)

    def test_cli_por_defecto_no_cambia(self):
        r = run(LOAD)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("4 segundos", r.stdout)
        self.assertNotIn("ponderado", r.stdout)

    def test_bom(self):
        r = run("﻿" + LOAD, "--weighted")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("ponderado por 201 fotogramas", r.stdout)


class Cli(unittest.TestCase):
    def test_normal_y_rango(self):
        r = run(LOG)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("3 segundos", r.stdout)
        r = run(LOG, "--from-frame", "150", "--to-frame", "350")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("2 segundos", r.stdout)
        self.assertIn("100.00", r.stdout)   # frames/s medio de los dos últimos

    def test_aviso_sin_emparejar(self):
        r = run(LOG + first(400, 50.0, 1.0, 1.0, 0.0))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("1 de 4 líneas", r.stderr)

    def test_sin_lineas_falla(self):
        r = run("nada de nada\n")
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stderr)

    def test_rango_vacio_falla(self):
        self.assertEqual(run(LOG, "--from-frame", "999").returncode, 1)

    def test_no_existe_falla(self):
        r = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOL), "no_existe.log"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 1)


if __name__ == "__main__":
    unittest.main()
