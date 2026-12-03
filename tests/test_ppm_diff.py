import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools", "perf"))
import ppm_diff  # noqa: E402


def ppm(w, h, pixels, comment=b""):
    return b"P6\n" + (b"#" + comment + b"\n" if comment else b"") + b"%d %d\n255\n" % (w, h) + bytes(pixels)


class PpmDiffTest(unittest.TestCase):
    def test_read_ppm_with_comment(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.ppm")
            open(p, "wb").write(ppm(2, 1, [1, 2, 3, 4, 5, 6], b"hola"))
            self.assertEqual(ppm_diff.read_ppm(p), (2, 1, bytes([1, 2, 3, 4, 5, 6])))

    def test_read_ppm_rejects_truncated_and_other_formats(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.ppm")
            open(p, "wb").write(ppm(2, 1, [1, 2, 3]))
            with self.assertRaises(ValueError):
                ppm_diff.read_ppm(p)
            open(p, "wb").write(b"P5\n1 1\n255\n\x00")
            with self.assertRaises(ValueError):
                ppm_diff.read_ppm(p)

    def test_compare_known_values(self):
        a = bytes([10, 10, 10, 10])
        b = bytes([10, 20, 10, 50])  # dos bytes distintos: diferencias 10 y 40
        different, mean, over = ppm_diff.compare(a, b, threshold=16)
        self.assertAlmostEqual(different, 0.5)
        self.assertAlmostEqual(mean, 12.5)
        self.assertAlmostEqual(over, 0.25)
        self.assertEqual(ppm_diff.compare(a, a), (0.0, 0.0, 0.0))

    def test_compare_size_mismatch(self):
        with self.assertRaises(ValueError):
            ppm_diff.compare(b"ab", b"abc")

    def test_main_on_two_folders(self):
        with tempfile.TemporaryDirectory() as d:
            for sub, px in (("ref", [0, 0, 0]), ("new", [0, 0, 30])):
                os.makedirs(os.path.join(d, sub))
                open(os.path.join(d, sub, "f.ppm"), "wb").write(ppm(1, 1, px))
            self.assertEqual(ppm_diff.main([os.path.join(d, "ref"), os.path.join(d, "new")]), 0)
            self.assertEqual(ppm_diff.main([os.path.join(d, "ref"), os.path.join(d, "ref"), "--top", "1"]), 0)


if __name__ == "__main__":
    unittest.main()
