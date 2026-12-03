"""Prueba de tools/run/contact_sheet.py con capturas P6 SINTÉTICAS (sin datos del juego).

Correr:  python -m unittest tests.test_contact_sheet -v     (desde la raíz del repo)
"""
from __future__ import annotations

import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "tools" / "run" / "contact_sheet.py"


def ppm(path: Path, w: int, h: int, rgb: tuple[int, int, int]) -> None:
    path.write_bytes(f"P6\n{w} {h}\n255\n".encode() + bytes(rgb) * (w * h))


def _png_raw(path: Path) -> bytes:
    """Datos de imagen sin comprimir (cada fila: 1 byte de filtro + píxeles RGB)."""
    d = path.read_bytes()
    assert d[:8] == b"\x89PNG\r\n\x1a\n"
    i, idat = 8, b""
    while i < len(d):
        n = struct.unpack(">I", d[i:i + 4])[0]
        if d[i + 4:i + 8] == b"IDAT":
            idat += d[i + 8:i + 8 + n]
        i += 12 + n
    return zlib.decompress(idat)


def png_size_and_pixel(path: Path) -> tuple[int, int, tuple[int, int, int]]:
    w, h = struct.unpack(">II", path.read_bytes()[16:24])
    return w, h, tuple(_png_raw(path)[1:4])  # filtro 0 + primer pixel


class ContactSheetTests(unittest.TestCase):
    def run_tool(self, *args: str):
        return subprocess.run([sys.executable, str(TOOL), *args], capture_output=True, text=True, encoding="utf-8")

    def test_tiles_selected_frames_in_order(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            ppm(d / "frame_00300.ppm", 16, 16, (255, 0, 0))
            ppm(d / "frame_00600.ppm", 16, 16, (0, 255, 0))
            ppm(d / "frame_00900.ppm", 16, 16, (0, 0, 255))
            out = d / "hoja.png"
            r = self.run_tool(str(d), str(out), "--frames", "900", "300", "--cols", "2", "--shrink", "4")
            self.assertEqual(r.returncode, 0, r.stderr)
            w, h, first = png_size_and_pixel(out)
            self.assertEqual((w, h), (4 + 2 + 4, 4))        # 2 celdas de 4x4 con 2 de separación
            self.assertEqual(first, (0, 0, 255))              # la primera celda es el fotograma 900 (azul)
            self.assertIn("900 300", r.stdout)

    def test_missing_frame_and_empty_folder_are_errors(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            self.assertEqual(self.run_tool(str(d), str(d / "x.png")).returncode, 1)
            ppm(d / "frame_00300.ppm", 8, 8, (1, 2, 3))
            self.assertEqual(self.run_tool(str(d), str(d / "x.png"), "--frames", "999").returncode, 1)

    def test_separator_color_and_second_cell(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            ppm(d / "frame_00001.ppm", 8, 8, (255, 0, 0))
            ppm(d / "frame_00002.ppm", 8, 8, (0, 255, 0))
            out = d / "h.png"
            self.assertEqual(self.run_tool(str(d), str(out), "--cols", "2", "--shrink", "4").returncode, 0)
            raw = _png_raw(out)
            w = 2 + 2 + 2   # celdas de 2 px + separación de 2 px
            px = lambda x: tuple(raw[1 + x * 3:1 + x * 3 + 3])
            self.assertEqual(px(0), (255, 0, 0))                 # primera celda
            self.assertEqual(px(2), (0x40, 0x40, 0x40))          # separación gris oscuro
            self.assertEqual(px(4), (0, 255, 0))                 # segunda celda
            self.assertEqual(len(raw), 2 * (1 + w * 3))          # 2 filas de 2 px de alto, cada una con su byte de filtro

    def test_header_with_comment_and_odd_spacing_is_accepted(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "frame_00005.ppm").write_bytes(b"P6\n# un comentario\n 4   4\n255\n" + bytes((9, 9, 9)) * 16)
            self.assertEqual(self.run_tool(str(d), str(d / "h.png"), "--shrink", "2").returncode, 0)

    def test_non_numeric_names_are_ignored(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            ppm(d / "frame_abc.ppm", 8, 8, (1, 1, 1))
            self.assertEqual(self.run_tool(str(d), str(d / "h.png")).returncode, 1)  # no queda ninguna válida
            ppm(d / "frame_00007.ppm", 8, 8, (1, 1, 1))
            r = self.run_tool(str(d), str(d / "h.png"))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertNotIn("Traceback", r.stderr)

    def test_invalid_shrink_values(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            ppm(d / "frame_00001.ppm", 8, 8, (1, 1, 1))
            self.assertEqual(self.run_tool(str(d), str(d / "h.png"), "--shrink", "0").returncode, 2)
            self.assertEqual(self.run_tool(str(d), str(d / "h.png"), "--shrink", "99").returncode, 2)

    def test_different_sizes_and_truncated_data_are_errors_without_traceback(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            ppm(d / "frame_00001.ppm", 8, 8, (1, 1, 1))
            ppm(d / "frame_00002.ppm", 16, 16, (1, 1, 1))
            r = self.run_tool(str(d), str(d / "h.png"))
            self.assertEqual(r.returncode, 1)
            self.assertNotIn("Traceback", r.stderr)
            (d / "frame_00002.ppm").write_bytes(b"P6\n16 16\n255\n" + b"\x00" * 10)  # datos truncados
            r = self.run_tool(str(d), str(d / "h.png"))
            self.assertEqual(r.returncode, 1)
            self.assertNotIn("Traceback", r.stderr)

    def test_unwritable_output_duplicate_frames_and_maxval(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            ppm(d / "frame_00001.ppm", 8, 8, (1, 1, 1))
            r = self.run_tool(str(d), str(d / "no_existe" / "h.png"))
            self.assertEqual(r.returncode, 1)
            self.assertNotIn("Traceback", r.stderr)
            ppm(d / "frame_1.ppm", 8, 8, (2, 2, 2))   # mismo fotograma 1 con otro nombre
            r = self.run_tool(str(d), str(d / "h.png"))
            self.assertEqual(r.returncode, 1)
            self.assertIn("dos capturas", r.stderr)
            (d / "frame_1.ppm").unlink()
            (d / "frame_00001.ppm").write_bytes(b"P6\n8 8\n65535\n" + b"\x00" * 8 * 8 * 6)  # 16 bits: no soportado
            r = self.run_tool(str(d), str(d / "h.png"))
            self.assertEqual(r.returncode, 1)
            self.assertNotIn("Traceback", r.stderr)

    def test_rejects_non_ppm(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "frame_00300.ppm").write_bytes(b"P5\n2 2\n255\nxxxx")
            r = self.run_tool(str(d), str(d / "x.png"))
            self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
