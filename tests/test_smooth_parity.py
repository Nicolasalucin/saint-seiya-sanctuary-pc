"""Pruebas de tools/run/smooth_parity.py. La logica se prueba siempre (sin datos del juego). La corrida real de ps2run, que necesita el
juego preparado y abre una ventana, corre solo con SS_SMOOTH_PARITY=1."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools" / "run"))
import smooth_parity as sp  # noqa: E402

LOG = ("[smooth] the game keeps its own clock (50 Hz) instead of --fps\n"
       "[ee] stopped after 1500 frames, 8847363000 cycles: frame limit reached\n"
       "[smooth] whole run: 900 pictures of the game that changed\n"
       "[audio] the device got 29.00 s of sound in 31.00 s; the queue ran dry 0 times (about 0.00 s of silence in between), 0 samples dropped\n")


def result(**changes):
    r = {"returncode": 0, "frames": 1500, "cycles": 8847363000, "dropped": 0, "smooth_on": False, "smooth_end": False, "fps": 49.9}
    r.update(changes)
    return r


SMOOTH = dict(smooth_on=True, smooth_end=True)


class Parsing(unittest.TestCase):
    def test_log(self):
        r = sp.parse_log(LOG)
        self.assertEqual((r["frames"], r["cycles"], r["dropped"], r["smooth_on"], r["smooth_end"]), (1500, 8847363000, 0, True, True))

    def test_empty_log(self):
        r = sp.parse_log("")
        self.assertEqual((r["frames"], r["cycles"], r["dropped"], r["smooth_on"], r["smooth_end"]), (None, None, None, False, False))

    def test_frame_rate_skips_the_start(self):
        text = "frame wall_ms cpu_ms\n2 500.0 0\n101 20.0 0\n102 20.0 0\n"
        self.assertAlmostEqual(sp.frame_rate(text), 50.0)

    def test_frame_rate_without_rows(self):
        self.assertIsNone(sp.frame_rate("frame wall_ms cpu_ms\n"))


class Binary(unittest.TestCase):
    def test_adds_exe_when_only_that_exists(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "ps2run.exe").write_bytes(b"x")
            self.assertEqual(sp.resolve_binary(Path(d) / "ps2run").name, "ps2run.exe")

    def test_keeps_the_name_when_it_exists_or_nothing_does(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(sp.resolve_binary(Path(d) / "ps2run").name, "ps2run")
            (Path(d) / "ps2run").write_bytes(b"x")
            self.assertEqual(sp.resolve_binary(Path(d) / "ps2run").name, "ps2run")


class Evaluation(unittest.TestCase):
    def check(self, smooth, equal=True, native=None):
        return sp.evaluate(native or result(), smooth, equal, 1500)

    def test_pass(self):
        self.assertEqual(self.check(result(**SMOOTH)), [])

    def test_cycles_differ(self):
        self.assertTrue(any("ciclos" in m for m in self.check(result(cycles=1, **SMOOTH))))

    def test_ram_differs(self):
        self.assertTrue(any("RAM" in m for m in self.check(result(**SMOOTH), equal=False)))

    def test_same_cycles_and_ram_but_accelerated_fails(self):
        self.assertTrue(any("acelerado" in m for m in self.check(result(fps=59.8, **SMOOTH))))

    def test_slower_than_native_fails(self):
        self.assertTrue(any("lento" in m for m in self.check(result(fps=44.0, **SMOOTH))))

    def test_option_not_active_fails(self):
        self.assertTrue(any("no activo" in m for m in self.check(result())))

    def test_dropped_audio_fails(self):
        self.assertTrue(any("audio" in m for m in self.check(result(dropped=10, **SMOOTH))))

    def test_crashed_run_fails(self):
        self.assertTrue(any("codigo" in m for m in self.check(result(returncode=3, frames=None, fps=None, **SMOOTH))))


class RealRun(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("SS_SMOOTH_PARITY") == "1", "necesita el juego preparado: SS_SMOOTH_PARITY=1")
    def test_smooth_fps_runs_at_the_console_speed(self):
        r = subprocess.run([sys.executable, str(ROOT / "tools" / "run" / "smooth_parity.py")], capture_output=True, text=True, timeout=1500)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
