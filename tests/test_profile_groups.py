import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools", "perf"))
import profile_groups as pg  # noqa: E402

SAMPLE = """# 1000 samples of the VU thread (about one per millisecond of wall time), 900 of them inside ps2run.exe
# percent of all samples, samples, function

# where the thread was, in ps2run.exe
 30.0%     300  gen::vu1_1D0BFF0970085067(ps2::vu::Vu&)
  9.0%      90  ps2::iop::execute(ps2::iop::Cpu&, long long&)

# functions of ps2run.exe with the system library time they caused added in
 40.0%     400  ps2::gs::queue::wait(std::__1::atomic<unsigned int>&, unsigned int, ps2::gs::queue::Wait)
 30.0%     300  gen::vu1_1D0BFF0970085067(ps2::vu::Vu&)
  5.0%      50  ps2::vuops::efu_squares(double)
  4.0%      40  ps2::vif::(anonymous namespace)::execute(int)
  3.0%      30  ps2::gs::queue::Ring::post(ps2::gs::queue::Type)
  2.0%      20  ps2::iop::execute(ps2::iop::Cpu&, long long&)
  1.0%      10  something_else()
"""


def run(text, *args):
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
        f.write(text)
        path = f.name
    out, err = io.StringIO(), io.StringIO()
    try:
        with redirect_stdout(out), redirect_stderr(err):
            rc = pg.main([path, *args])
    finally:
        os.unlink(path)
    return rc, out.getvalue(), err.getvalue()


class ProfileGroupsTest(unittest.TestCase):
    def test_groups_default_section(self):
        rc, out, _ = run(SAMPLE)
        self.assertEqual(rc, 0)
        self.assertIn("hilo VU, 1000 muestras, 7 funciones listadas con 850 muestras", out)
        self.assertRegex(out, r"espera \(queue::wait\)\s+400\s+40\.0 %")
        self.assertRegex(out, r"programas VU1 compilados\s+300\s+30\.0 %")
        self.assertRegex(out, r"EFU\s+50\s+5\.0 %")  # efu before the generic VU pattern
        self.assertRegex(out, r"GS: cola y GIF\s+30\s+3\.0 %")  # Ring::post is not the wait
        self.assertRegex(out, r"IOP\s+20\s+2\.0 %")  # from the chosen section, not the first one
        self.assertRegex(out, r"otros\s+10\s+1\.0 %")
        self.assertRegex(out, r"\(no listado\)\s+150\s+15\.0 %")

    def test_other_section(self):
        rc, out, _ = run(SAMPLE, "--section", "where the thread was, in ps2run.exe")
        self.assertEqual(rc, 0)
        self.assertRegex(out, r"IOP\s+90\s+9\.0 %")
        self.assertRegex(out, r"\(no listado\)\s+610\s+61\.0 %")

    def test_missing_section_fails(self):
        rc, _, err = run(SAMPLE, "--section", "nope")
        self.assertEqual(rc, 1)
        self.assertIn("seccion", err)

    def test_ambiguous_section_fails(self):
        rc, out, err = run(SAMPLE + "\n# where the thread was, outside ps2run.exe (system libraries)\n 1.0%  10  ntdll.dll!X\n", "--section", "where")
        self.assertEqual(rc, 1)
        self.assertIn("2 secciones", err)
        self.assertEqual(out, "")

    def test_missing_total_fails(self):
        rc, _, err = run(SAMPLE.split("\n", 1)[1])
        self.assertEqual(rc, 1)
        self.assertIn("samples", err)


if __name__ == "__main__":
    unittest.main()
