"""Pruebas de tools/perf/scene_geometry.py con un log sintetico cuyas respuestas se calcularon a mano.

Los formatos de linea son los que imprime el runtime (runtime/src/system.cpp: "[frame] N prims M"; runtime/src/gs/gpu/gpu.cpp: "[batch-dump] ...";
runtime/src/gs/queue.cpp: "[queue render] per second: ..."; y "[wait-stats] f<N> <f/s> frames/s, ..." de una corrida real).
"""
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools", "perf"))
import scene_geometry as sg  # noqa: E402

WAIT = "[wait-stats] f%d %.1f frames/s, game pictures 322 of 393 refreshes, 2.55 ms/frame; emulation thread waits 0.92 ms/frame (present 0.92 in 0.50 waits, download 0.00 in 0.00, vu-fence+other 0.00 in 0.00, state 0.00, ring-full 0.00); vu thread ring-full wait 0.00 ms/frame; window thread busy 62 %%; pictures in flight at frame end 2.01"
QUEUE = "[queue %s] per second: posts %d (published %d times), MB %.1f, consumer sleeps 0 (0 ms asleep), wakes sent 0, producer stalls 0 (0 ms), MB passed as pointers %.1f"
BATCH = ("[batch-dump] window 5601..7000: 2798 batches (2610 with a mipmap table); big batches (3073 tiles or more) 1399 (with a mipmap table 1000, a decoded texture 5, "
         "a frame mask 6, TME 7, BILINEAR 8); shape kinds, all batches: triangle 13990, sprite 2798, line 0, other 1399; in big batches: triangle 1, sprite 2, line 3, other 4; "
         "big batches by fpsm: 0x00 1, 0x01 2, 0x02 3, 0x0A 4, other 5")

LOG = "\n".join([
    "[queue render] per second: posts 9 (published 9 times), MB 99.0, consumer sleeps 0 (0 ms asleep), wakes sent 0, producer stalls 0 (0 ms), MB passed as pointers 99.0",  # antes de toda linea wait-stats: se ignora
    "[frame] 5600 prims 1000000",   # fuera de la ventana 5601..7000
    "[frame] 5625 prims 1002500",
    WAIT % (6000, 100.0),
    QUEUE % ("render", 600, 600, 20.0, 5.0),
    QUEUE % ("vu", 300, 300, 10.0, 0.0),
    "[frame] 6975 prims 1137500",
    WAIT % (6500, 80.0),
    QUEUE % ("render", 800, 800, 24.0, 4.0),
    "[frame] 7025 prims 1140000",   # fuera de la ventana
    WAIT % (9000, 50.0),
    QUEUE % ("render", 1, 1, 77.0, 77.0),   # su fotograma (9000) esta fuera de la ventana: se ignora
    BATCH,
]) + "\n"


class SceneGeometry(unittest.TestCase):
    def setUp(self):
        self.res = sg.analyse(io.StringIO(LOG), 5601, 7000)

    def test_primitives_per_frame(self):
        # (1137500 - 1002500) / (6975 - 5625) = 100
        self.assertAlmostEqual(self.res["prims_por_fotograma"], 100.0)
        self.assertEqual(self.res["prims_ventana"], "5625..6975")

    def test_batches(self):
        self.assertAlmostEqual(self.res["lotes_por_fotograma"], 2.0)             # 2798 / 1399
        self.assertAlmostEqual(self.res["lotes_con_mipmap_pct"], 100.0 * 2610 / 2798)
        self.assertAlmostEqual(self.res["lotes_grandes_por_fotograma"], 1.0)     # 1399 / 1399
        self.assertAlmostEqual(self.res["triangulos_por_fotograma"], 10.0)       # 13990 / 1399
        self.assertAlmostEqual(self.res["sprites_por_fotograma"], 2.0)
        self.assertAlmostEqual(self.res["lineas_y_otros_por_fotograma"], 1.0)    # (0 + 1399) / 1399
        self.assertEqual(self.res["lotes_ventana"], "5601..7000")

    def test_queue_per_frame(self):
        # render: 20 MB/s a 100 f/s = 0,2 MB/fot y 24 MB/s a 80 f/s = 0,3: media 0,25; prestados 5/100 y 4/80 = 0,05; mensajes 600/100 = 6 y 800/80 = 10: media 8
        self.assertAlmostEqual(self.res["cola_render_MB_por_fotograma"], 0.25)
        self.assertAlmostEqual(self.res["cola_render_MB_prestados_por_fotograma"], 0.05)
        self.assertAlmostEqual(self.res["cola_render_mensajes_por_fotograma"], 8.0)
        self.assertEqual(self.res["cola_render_lineas"], 2)   # no entran la anterior a toda wait-stats ni la de f9000
        self.assertAlmostEqual(self.res["cola_vu_MB_por_fotograma"], 0.1)
        self.assertAlmostEqual(self.res["cola_vu_mensajes_por_fotograma"], 3.0)

    def test_missing_data_is_not_invented(self):
        res = sg.analyse(io.StringIO("[frame] 6000 prims 5\n"), 5601, 7000)   # una sola linea [frame]: no hay diferencia que calcular
        self.assertEqual(res, {})

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            ok, empty = os.path.join(d, "ok.log"), os.path.join(d, "empty.log")
            with open(ok, "w") as f:
                f.write(LOG)
            with open(empty, "w") as f:
                f.write("nada\n")
            self.assertEqual(sg.main([ok, "--from-frame", "5601", "--to-frame", "7000"]), 0)
            self.assertEqual(sg.main([empty]), 1)


if __name__ == "__main__":
    unittest.main()
