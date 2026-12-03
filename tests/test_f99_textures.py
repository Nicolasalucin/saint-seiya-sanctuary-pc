"""F-0099: ayuda de texturas (tools/textures/png_edit.py) y parches de la serie. Sin datos del juego."""
import importlib.util
import os
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_tool():
    spec = importlib.util.spec_from_file_location("png_edit", os.path.join(ROOT, "tools", "textures", "png_edit.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class PngEditTest(unittest.TestCase):
    def setUp(self):
        self.m = load_tool()
        self.d = tempfile.mkdtemp()
        self.src = os.path.join(self.d, "a.png")
        rows = [bytearray(b"".join(bytes([(x * 40 + y * 7) % 256, (x * 13) % 256, (y * 90) % 256, 200 + x]) for x in range(4))) for y in range(3)]
        self.m.write_png(self.src, 4, 3, rows)
        self.rows = rows

    def test_round_trip(self):
        w, h, rows = self.m.read_png(self.src)
        self.assertEqual((w, h), (4, 3))
        self.assertEqual([bytes(r) for r in rows], [bytes(r) for r in self.rows])

    def test_tint_twice_is_identity_and_keeps_alpha(self):
        a, b = os.path.join(self.d, "b.png"), os.path.join(self.d, "c.png")
        self.assertEqual(self.m.main(["x", "tint", self.src, a]), 0)
        self.assertEqual(self.m.main(["x", "tint", a, b]), 0)
        w, h, once = self.m.read_png(a)
        _, _, twice = self.m.read_png(b)
        self.assertEqual([bytes(r) for r in twice], [bytes(r) for r in self.rows])
        self.assertNotEqual([bytes(r) for r in once], [bytes(r) for r in self.rows])
        self.assertEqual(once[0][3], self.rows[0][3])

    def test_scale(self):
        out = os.path.join(self.d, "s.png")
        self.assertEqual(self.m.main(["x", "scale", self.src, out, "2"]), 0)
        w, h, rows = self.m.read_png(out)
        self.assertEqual((w, h), (8, 6))
        self.assertEqual(bytes(rows[0][0:4]), bytes(self.rows[0][0:4]))
        self.assertEqual(bytes(rows[1][4:8]), bytes(self.rows[0][0:4]))

    def test_usage_without_args(self):
        self.assertEqual(self.m.main(["x"]), 2)


class SeriesTest(unittest.TestCase):
    def test_series_files_exist_and_are_lf(self):
        d = os.path.join(ROOT, "patches", "ps2-native-recomp")
        names = [l.strip() for l in open(os.path.join(d, "SERIES"), encoding="utf-8") if l.strip() and not l.startswith("#")]
        for n in ("audio-hd.patch", "res-scale-fps-counter.patch", "sharp-textures-options.patch"):
            self.assertIn(n, names)
        for n in names:
            data = open(os.path.join(d, n), "rb").read()
            self.assertNotIn(b"\r", data, n)
            self.assertNotIn(b"\x00", data, n)


if __name__ == "__main__":
    unittest.main()
