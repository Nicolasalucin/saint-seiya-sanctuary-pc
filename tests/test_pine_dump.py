"""Pruebas de tools/perf/pine_dump.py: armado y lectura del protocolo PINE, sin PCSX2 ni datos del juego."""
import importlib.util
import struct
import unittest
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location("pine_dump", Path(__file__).resolve().parents[1] / "tools" / "perf" / "pine_dump.py")
pine = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(pine)


class FakeSock:
    """Un PCSX2 de mentira: responde a un lote de Read64 con los bytes de una memoria dada."""

    def __init__(self, memory: bytes):
        self.memory = memory
        self.reply = b""

    def sendall(self, data: bytes) -> None:
        total = struct.unpack_from("<I", data, 0)[0]
        assert total == len(data)
        pos, out = 4, bytearray([pine.IPC_OK])
        while pos < total:
            assert data[pos] == pine.OP_READ64
            addr = struct.unpack_from("<I", data, pos + 1)[0]
            out += self.memory[addr:addr + 8]
            pos += 5
        self.reply = struct.pack("<I", 4 + len(out)) + bytes(out)

    def recv(self, n: int) -> bytes:
        chunk, self.reply = self.reply[:n], self.reply[n:]
        return chunk


class PineDumpTests(unittest.TestCase):
    def test_request_layout(self):
        req = pine.build_batch([pine.read64_command(0x3E5AF0), pine.read64_command(0x10)])
        self.assertEqual(struct.unpack_from("<I", req, 0)[0], len(req))
        self.assertEqual(len(req), 4 + 5 + 5)
        self.assertEqual(req[4], pine.OP_READ64)
        self.assertEqual(struct.unpack_from("<I", req, 5)[0], 0x3E5AF0)

    def test_reply_has_one_result_byte(self):
        data = bytes([pine.IPC_OK]) + b"A" * 8 + b"B" * 8
        self.assertEqual(pine.parse_batch_reply(data, [8, 8]), [b"A" * 8, b"B" * 8])

    def test_failure_and_short_reply(self):
        with self.assertRaises(pine.PineError):
            pine.parse_batch_reply(bytes([0xFF]), [8])
        with self.assertRaises(pine.PineError):
            pine.parse_batch_reply(bytes([pine.IPC_OK]) + b"A" * 4, [8])

    def test_read_block_across_batches(self):
        memory = bytes((i * 7) & 0xFF for i in range(8 * 10))
        old = pine.BATCH
        pine.BATCH = 3  # fuerza varias peticiones
        try:
            self.assertEqual(pine.read_block(FakeSock(memory), 0, len(memory)), memory)
            self.assertEqual(pine.read_block(FakeSock(memory), 16, 32), memory[16:48])
        finally:
            pine.BATCH = old

    def test_alignment_is_checked(self):
        with self.assertRaises(ValueError):
            pine.read_block(FakeSock(b"\0" * 64), 4, 8)


if __name__ == "__main__":
    unittest.main()
