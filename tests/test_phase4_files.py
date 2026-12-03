"""Pruebas de los archivos de la Fase 4 que no son codigo C++: receta de exploracion, scripts de preparacion, build de Windows y CI."""
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class Phase4Files(unittest.TestCase):
    def test_explore_presses_format(self):
        lines = [l.strip() for l in (ROOT / "config/explore_presses.txt").read_text(encoding="utf-8").splitlines()]
        entries = [l for l in lines if l and not l.startswith("#")]
        self.assertGreater(len(entries), 10)
        frames = []
        for e in entries:
            m = re.fullmatch(r"(\d+):([a-z0-9_]+)(?::(\d+))?", e)
            self.assertIsNotNone(m, e)
            frames.append(int(m.group(1)))
        self.assertEqual(frames, sorted(frames), "los cuadros deben ir en orden")
        self.assertLess(frames[-1], 9000, "la exploracion corre 9000 cuadros")

    def test_shell_scripts_parse(self):
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("sin bash")
        for name in ("setup-runtime.sh", "prepare-game.sh"):
            r = subprocess.run([bash, "-n", str(ROOT / "tools/run" / name)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_scripts_have_no_crlf_or_control_bytes(self):
        files = ["tools/run/setup-runtime.sh", "tools/run/prepare-game.sh", "config/explore_presses.txt", "scripts/build-windows.ps1",
                 ".github/workflows/ci.yml", "patches/ps2-native-recomp/pgo-flush.patch"]
        for f in files:
            data = (ROOT / f).read_bytes()
            bad = sorted({b for b in data if b < 32 and b != 10})
            self.assertEqual(bad, [], f)

    def test_patches_in_series_exist_and_are_lf(self):
        series = ROOT / "patches/ps2-native-recomp/SERIES"
        for l in series.read_text(encoding="utf-8").splitlines():
            l = l.strip()
            if l and not l.startswith("#"):
                p = series.parent / l
                self.assertTrue(p.is_file(), l)
                self.assertNotIn(b"\r", p.read_bytes(), l)

    def test_build_script_is_ascii(self):
        (ROOT / "scripts/build-windows.ps1").read_bytes().decode("ascii")

    def test_ci_runs_both_suites(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertIn("windows-latest", ci)
        self.assertIn("ctest", ci)
        self.assertIn("unittest discover", ci)
        self.assertNotIn("git push", ci)


if __name__ == "__main__":
    unittest.main()
