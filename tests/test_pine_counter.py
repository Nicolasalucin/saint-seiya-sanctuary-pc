"""Pruebas de tools/perf/pine_counter.py contra un servidor PINE FALSO en 127.0.0.1 (sin PCSX2 ni datos del juego).

El servidor imita el formato de pcsx2/PINE.cpp: petición = u32 LE tamaño total + opcode + argumentos; respuesta = u32 LE
tamaño total + resultado (0 OK, 0xFF fallo) + datos. Solo prueba que el script cumple ese formato; que PCSX2 real lo cumpla
se verifica con una corrida real.

Correr:  python -m unittest tests.test_pine_counter -v     (desde la raíz del repo)
"""
from __future__ import annotations

import socket
import struct
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "perf" / "pine_counter.py"
sys.path.insert(0, str(ROOT / "tools" / "perf"))
import pine_counter as pc  # noqa: E402


class FakePine:
    """Servidor de una sola conexión. mode: 'ok' (contador que sube `step` por lectura), 'fail', 'cut', 'frozen', 'paused'."""

    def __init__(self, mode="ok", start=1000, step=60):
        self.mode, self.value, self.step = mode, start, step
        self.requests = []
        self.srv = socket.socket()
        self.srv.bind(("127.0.0.1", 0))
        self.srv.listen(1)
        self.port = self.srv.getsockname()[1]
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def recv(self, conn, n):
        buf = b""
        while len(buf) < n:
            c = conn.recv(n - len(buf))
            if not c:
                return None
            buf += c
        return buf

    def run(self):
        conn, _ = self.srv.accept()
        self.srv.close()
        with conn:
            while True:
                head = self.recv(conn, 4)
                if head is None:
                    return
                size = struct.unpack("<I", head)[0]
                body = self.recv(conn, size - 4)
                if body is None:
                    return
                self.requests.append(head + body)
                op = body[0]
                if self.mode == "fail":
                    conn.sendall(struct.pack("<I", 5) + b"\xff")
                elif op == 0xF:
                    conn.sendall(struct.pack("<I", 9) + b"\x00" + struct.pack("<I", 1 if self.mode == "paused" else 0))
                elif op == 2:
                    if self.mode == "cut":
                        conn.sendall(struct.pack("<I", 9) + b"\x00" + b"\x01")  # promete 4 bytes de datos y cierra
                        return
                    conn.sendall(struct.pack("<I", 9) + b"\x00" + struct.pack("<I", self.value & 0xFFFFFFFF))
                    if self.mode != "frozen":
                        self.value += self.step


def run_tool(port, *extra):
    return subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOL), "--port", str(port), "--seconds", "0.4", "--interval", "0.1", *extra],
                          capture_output=True, text=True, encoding="utf-8", timeout=30)


class Units(unittest.TestCase):
    def test_bytes_de_la_peticion(self):
        # el ejemplo del contador del juego: 09 00 00 00 | 02 | F0 5A 3E 00
        self.assertEqual(pc.build_request(pc.OP_READ32, 0x003E5AF0), bytes.fromhex("09000000" "02" "F05A3E00"))
        self.assertEqual(pc.build_request(pc.OP_STATUS), bytes.fromhex("05000000" "0F"))

    def test_rate_y_vuelta_de_32_bits(self):
        self.assertAlmostEqual(pc.rate(100, 0.0, 190, 2.0), 45.0)
        self.assertAlmostEqual(pc.rate(0xFFFFFFF0, 0.0, 0x10, 1.0), 32.0)  # el contador dio la vuelta
        with self.assertRaises(ValueError):
            pc.rate(1, 1.0, 2, 1.0)

    def test_summarize(self):
        s = pc.summarize([(0.0, 0), (1.0, 50), (2.0, 150)])
        self.assertAlmostEqual(s[0], 75.0)   # total
        self.assertAlmostEqual(s[1], 75.0)   # mediana de 50 y 100
        self.assertEqual((s[2], s[3]), (50.0, 100.0))
        self.assertIsNone(pc.summarize([(0.0, 1)]))


class AgainstFake(unittest.TestCase):
    def test_camino_normal(self):
        fake = FakePine("ok", start=1000, step=60)
        r = run_tool(fake.port, "--address", "0x003E5AF0")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("resumen:", r.stdout)
        self.assertEqual(fake.requests[0], bytes.fromhex("05000000" "0F"))            # primero Status
        self.assertEqual(fake.requests[1], bytes.fromhex("09000000" "02" "F05A3E00"))  # luego Read32 de la dirección pedida
        self.assertIn("f/s total", r.stdout)

    def test_csv(self):
        import tempfile
        fake = FakePine("ok")
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "m.csv"
            r = run_tool(fake.port, "--csv", str(out))
            self.assertEqual(r.returncode, 0, r.stderr)
            lines = out.read_text(encoding="utf-8").splitlines()
            self.assertEqual(lines[0], "segundo,valor,fps")
            self.assertGreaterEqual(len(lines), 3)

    def test_fallo_de_pine(self):
        r = run_tool(FakePine("fail").port)
        self.assertEqual(r.returncode, 1)
        self.assertIn("fallo", r.stderr)

    def test_respuesta_cortada(self):
        r = run_tool(FakePine("cut").port)
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stderr)

    def test_contador_congelado(self):
        r = run_tool(FakePine("frozen").port)
        self.assertEqual(r.returncode, 1)
        self.assertIn("no avanzó", r.stderr)

    def test_pausa_avisa_pero_mide(self):
        r = run_tool(FakePine("paused").port)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("no está en marcha", r.stderr)

    def test_sin_servidor(self):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()  # puerto libre, nadie escucha
        r = run_tool(port)
        self.assertEqual(r.returncode, 1)
        self.assertIn("no pude conectar", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_argumentos_invalidos(self):
        r = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOL), "--seconds", "0"], capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 1)


if __name__ == "__main__":
    unittest.main()
