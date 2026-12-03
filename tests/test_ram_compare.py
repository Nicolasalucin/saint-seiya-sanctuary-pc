"""Pruebas de tools/perf/ram_compare.py con ELF y volcados sinteticos (sin datos del juego)."""
import importlib.util
import struct
import tempfile
import unittest
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location("ram_compare", Path(__file__).resolve().parents[1] / "tools" / "perf" / "ram_compare.py")
rc = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rc)


def fake_elf(segments):
    """ELF32 LE con los PT_LOAD dados: (vaddr, memsz, flags)."""
    phoff = 52
    head = bytearray(52)
    head[:4] = b"\x7fELF"
    head[4], head[5] = 1, 1
    struct.pack_into("<I", head, 0x1C, phoff)
    struct.pack_into("<HH", head, 0x2A, 32, len(segments))
    table = b"".join(struct.pack("<IIIIIIII", rc.PT_LOAD, 0, v, v, 0, m, f, 0x1000) for v, m, f in segments)
    return bytes(head) + table


class RamCompareTests(unittest.TestCase):
    def test_segments_are_read(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.elf"
            p.write_bytes(fake_elf([(0x100000, 0x3000, 5), (0x200000, 0x1000, 6)]))
            self.assertEqual(rc.load_segments(str(p)), [(0x100000, 0x3000, 5), (0x200000, 0x1000, 6)])

    def test_not_an_elf(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.bin"
            p.write_bytes(b"nope" * 20)
            with self.assertRaises(ValueError):
                rc.load_segments(str(p))

    def test_diff_by_segment(self):
        a = bytearray(rc.RAM)
        b = bytearray(rc.RAM)
        b[0x100000 + 5] = 1      # una pagina distinta dentro del codigo
        b[0x200000 + 0x1000] = 1  # fuera de los dos segmentos
        rows = rc.summarize(bytes(a), bytes(b), [(0x100000, 0x3000, 5), (0x200000, 0x1000, 6)])
        by_name = {r[0]: r for r in rows}
        self.assertEqual(by_name["seg0 codigo"][4], 1)
        self.assertEqual(by_name["seg1 datos"][4], 0)
        self.assertEqual(by_name["fuera del ELF"][4], 1)
        self.assertEqual(by_name["seg0 codigo"][3], 3)

    def test_short_dump_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.bin"
            p.write_bytes(b"\0" * 100)
            with self.assertRaises(ValueError):
                rc.read_ram(str(p))


if __name__ == "__main__":
    unittest.main()
