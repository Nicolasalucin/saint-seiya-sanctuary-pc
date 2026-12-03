#!/usr/bin/env python3
"""Habla con PCSX2 por PINE: estado, cargar un savestate de una ranura y volcar la RAM del EE a un archivo.

Protocolo (el mismo de tools/perf/pine_counter.py, leido del codigo de PCSX2, pcsx2/PINE.cpp; el de LoadState y Title se
comprueba contra el PCSX2 real al correr este script, no se da por bueno de memoria):
  peticion: u32 LE con el tamano total (incluye esos 4 bytes) + una o mas ordenes (opcode de 1 byte + argumentos);
  respuesta: u32 LE con el tamano total + UN byte de resultado (0 = OK, 0xFF = fallo) + los datos de cada orden, seguidos.
  Opcodes usados: Read64 = 3 (u32 direccion), Version = 8, SaveState = 9 y LoadState = 0xA (u8 ranura), Title = 0xB,
  Status = 0xF.
Solo TCP en 127.0.0.1 (Windows). Una peticion con varias ordenes (lote) tiene limites en PCSX2; `read_block` los respeta
partiendo la lectura en tandas de `BATCH` lecturas de 8 bytes.

Uso:
  python tools/perf/pine_dump.py status
  python tools/perf/pine_dump.py load-state 1
  python tools/perf/pine_dump.py dump salida.bin [--start 0] [--size 0x2000000]
La salida de `dump` son los bytes de la RAM del EE tal cual (misma disposicion que `g_ram` del runtime).
"""
from __future__ import annotations

import argparse
import socket
import struct
import sys
import time

OP_READ64 = 3
OP_VERSION = 8
OP_SAVE_STATE = 9
OP_LOAD_STATE = 0xA
OP_TITLE = 0xB
OP_STATUS = 0xF
IPC_OK = 0
DEFAULT_PORT = 28011
BATCH = 4000  # lecturas de 8 bytes por peticion


class PineError(Exception):
    pass


def build_batch(commands: list[bytes]) -> bytes:
    """Una peticion con una o mas ordenes ya armadas (opcode + argumentos)."""
    body = b"".join(commands)
    return struct.pack("<I", 4 + len(body)) + body


def read64_command(address: int) -> bytes:
    return bytes([OP_READ64]) + struct.pack("<I", address)


def parse_batch_reply(data: bytes, sizes: list[int]) -> list[bytes]:
    """Parte la respuesta (sin los 4 bytes de tamano) en los datos de cada orden; `sizes` es cuantos bytes de datos espera cada una."""
    if not data or data[0] != IPC_OK:
        raise PineError("PINE contesto fallo")
    out: list[bytes] = []
    pos = 1
    for size in sizes:
        if pos + size > len(data):
            raise PineError("respuesta mas corta de lo esperado")
        out.append(data[pos:pos + size])
        pos += size
    return out


def recv_exact(sock: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise PineError("PINE cerro la conexion")
        buf += chunk
    return bytes(buf)


def exchange(sock: socket.socket, commands: list[bytes], sizes: list[int]) -> list[bytes]:
    sock.sendall(build_batch(commands))
    total = struct.unpack("<I", recv_exact(sock, 4))[0]
    if total < 5:
        raise PineError(f"respuesta de {total} bytes")
    return parse_batch_reply(recv_exact(sock, total - 4), sizes)


def connect(port: int) -> socket.socket:
    s = socket.create_connection(("127.0.0.1", port), timeout=10)
    s.settimeout(30)
    return s


def status(sock: socket.socket) -> int:
    return struct.unpack("<I", exchange(sock, [bytes([OP_STATUS])], [4])[0])[0]


def title(sock: socket.socket) -> str:
    sock.sendall(build_batch([bytes([OP_TITLE])]))
    total = struct.unpack("<I", recv_exact(sock, 4))[0]
    rest = recv_exact(sock, total - 4)
    if rest[0] != IPC_OK:
        raise PineError("Title fallo")
    n = struct.unpack("<I", rest[1:5])[0]
    return rest[5:5 + n].decode("utf-8", "replace").rstrip("\0")


def load_state(sock: socket.socket, slot: int) -> None:
    exchange(sock, [bytes([OP_LOAD_STATE, slot])], [0])


def read_block(sock: socket.socket, start: int, size: int) -> bytes:
    """`size` bytes desde `start`, en lecturas de 8 bytes (size multiplo de 8)."""
    if size % 8 or start % 8:
        raise ValueError("start y size deben ser multiplos de 8")
    out = bytearray()
    addr = start
    end = start + size
    while addr < end:
        n = min(BATCH, (end - addr) // 8)
        cmds = [read64_command(addr + 8 * i) for i in range(n)]
        parts = exchange(sock, cmds, [8] * n)
        out += b"".join(parts)
        addr += 8 * n
    return bytes(out)


def parse_int(s: str) -> int:
    return int(s, 0)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    p_load = sub.add_parser("load-state")
    p_load.add_argument("slot", type=int)
    p_dump = sub.add_parser("dump")
    p_dump.add_argument("out")
    p_dump.add_argument("--start", type=parse_int, default=0)
    p_dump.add_argument("--size", type=parse_int, default=0x2000000)
    args = ap.parse_args(argv)
    try:
        sock = connect(args.port)
    except OSError as e:
        print(f"error: no pude conectar a 127.0.0.1:{args.port} ({e}); PCSX2 abierto con EnablePINE = true?", file=sys.stderr)
        return 1
    try:
        if args.cmd == "status":
            st = status(sock)
            print(f"estado {st} (0 = en marcha, 1 = pausa, 2 = apagado); titulo: {title(sock)!r}")
        elif args.cmd == "load-state":
            load_state(sock, args.slot)
            print(f"LoadState ranura {args.slot}: PINE contesto OK")
        else:
            t0 = time.time()
            data = read_block(sock, args.start, args.size)
            tmp = args.out + ".part"
            with open(tmp, "wb") as f:
                f.write(data)
            import os
            os.replace(tmp, args.out)
            print(f"{len(data)} bytes de {args.start:#x} a {args.out} en {time.time() - t0:.1f} s")
    except (PineError, OSError, socket.timeout) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    finally:
        sock.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
