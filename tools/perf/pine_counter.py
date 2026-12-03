#!/usr/bin/env python3
"""Mide los fotogramas por segundo de PCSX2 leyendo por PINE un contador de 32 bits de la RAM del EE.

Protocolo (leído del código de PCSX2, pcsx2/PINE.cpp; NO de la especificación escrita):
  - Windows: TCP en 127.0.0.1, puerto = ranura (por defecto 28011; `EnablePINE`/`PINESlot` en PCSX2.ini).
  - Petición: u32 LE con el tamaño total (incluye esos 4 bytes) + opcode de 1 byte + argumentos.
      Read32 = opcode 2 + dirección u32 LE  -> 9 bytes.   Status = opcode 0xF (sin argumentos) -> 5 bytes.
  - Respuesta: u32 LE con el tamaño total + resultado de 1 byte (0 = OK, 0xFF = fallo) + datos (Read32: 4 bytes LE;
    Status: u32 LE, 0 = en marcha, 1 = en pausa, 2 = apagado).
Las lecturas fallan si no hay un juego cargado. En Linux/macOS PINE usa un socket Unix: este script solo habla TCP.

El contador de este juego (F-0025) es 0x003E5AF0: crece 1 por fotograma en la pelea VS (en PCSX2 NO se comprobó que esté
en la misma dirección: el script avisa si no avanza).

Uso:  python tools/perf/pine_counter.py [--address 0x003E5AF0] [--seconds 60] [--interval 1.0] [--port 28011] [--csv salida.csv]
Salida: una línea por intervalo (segundo, valor, f/s del intervalo) y un resumen (f/s total, mediana, mínimo, máximo).
Sale con 1 si no puede conectar, si PINE contesta con fallo o si el contador no avanza.
"""
from __future__ import annotations

import argparse
import socket
import statistics
import struct
import sys
import time

OP_READ32 = 2
OP_STATUS = 0xF
IPC_OK = 0
IPC_FAIL = 0xFF
DEFAULT_PORT = 28011
MAX_REPLY = 1 << 16


class PineError(Exception):
    pass


def build_request(opcode: int, *args: int) -> bytes:
    body = bytes([opcode]) + b"".join(struct.pack("<I", a) for a in args)
    return struct.pack("<I", 4 + len(body)) + body


def recv_exact(sock: socket.socket, n: int) -> bytes:
    out = bytearray()
    while len(out) < n:
        chunk = sock.recv(n - len(out))
        if not chunk:
            raise PineError("PINE cerró la conexión antes de terminar la respuesta")
        out += chunk
    return bytes(out)


def read_reply(sock: socket.socket) -> bytes:
    """Devuelve los datos de una respuesta OK; lanza PineError si es un fallo o está mal formada."""
    size = struct.unpack("<I", recv_exact(sock, 4))[0]
    if size < 5 or size > MAX_REPLY:
        raise PineError(f"tamaño de respuesta inválido: {size}")
    rest = recv_exact(sock, size - 4)
    if rest[0] == IPC_FAIL:
        raise PineError("PINE contestó con fallo (¿hay un juego cargado y la dirección es válida?)")
    if rest[0] != IPC_OK:
        raise PineError(f"código de resultado desconocido: 0x{rest[0]:02X}")
    return rest[1:]


def read32(sock: socket.socket, address: int) -> int:
    sock.sendall(build_request(OP_READ32, address))
    data = read_reply(sock)
    if len(data) != 4:
        raise PineError(f"Read32 devolvió {len(data)} bytes en vez de 4")
    return struct.unpack("<I", data)[0]


def status(sock: socket.socket) -> int:
    sock.sendall(build_request(OP_STATUS))
    data = read_reply(sock)
    if len(data) != 4:
        raise PineError(f"Status devolvió {len(data)} bytes en vez de 4")
    return struct.unpack("<I", data)[0]


def rate(v0: int, t0: float, v1: int, t1: float) -> float:
    """f/s entre dos lecturas; el contador es de 32 bits, así que se resta módulo 2**32."""
    dt = t1 - t0
    if dt <= 0:
        raise ValueError("el tiempo no avanza")
    return ((v1 - v0) & 0xFFFFFFFF) / dt


def summarize(samples):
    """samples: lista de (t, valor). Devuelve (total, mediana, mínimo, máximo) en f/s; None si hay menos de 2 muestras."""
    if len(samples) < 2:
        return None
    rates = [rate(a[1], a[0], b[1], b[0]) for a, b in zip(samples, samples[1:])]
    total = rate(samples[0][1], samples[0][0], samples[-1][1], samples[-1][0])
    return total, statistics.median(rates), min(rates), max(rates)


def parse_int(s: str) -> int:
    return int(s, 0)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--address", type=parse_int, default=0x003E5AF0)
    ap.add_argument("--seconds", type=float, default=60.0)
    ap.add_argument("--interval", type=float, default=1.0)
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--csv", help="guarda segundo,valor,f/s por intervalo")
    args = ap.parse_args(argv)
    if args.seconds <= 0 or args.interval <= 0:
        print("error: --seconds y --interval deben ser positivos", file=sys.stderr)
        return 1
    try:
        sock = socket.create_connection((args.host, args.port), timeout=5)
    except OSError as e:
        print(f"error: no pude conectar a {args.host}:{args.port} ({e}). ¿PCSX2 abierto, con EnablePINE = true y la ranura {args.port}?", file=sys.stderr)
        return 1
    samples = []
    rows = []
    try:
        with sock:
            st = status(sock)
            if st != 0:
                print(f"aviso: PCSX2 no está en marcha (estado {st}: 1 = pausa, 2 = apagado)", file=sys.stderr)
            start = time.monotonic()
            while True:
                t_before = time.monotonic()
                v = read32(sock, args.address)
                t = (t_before + time.monotonic()) / 2  # la lectura ocurre más o menos a mitad del viaje
                if samples:
                    r = rate(samples[-1][1], samples[-1][0], v, t)
                    print(f"t={t - start:7.2f} s  valor={v:10d}  {r:8.2f} f/s")
                    rows.append((t - start, v, r))
                else:
                    print(f"t={t - start:7.2f} s  valor={v:10d}")
                    rows.append((t - start, v, float("nan")))
                samples.append((t, v))
                if t - start >= args.seconds:
                    break
                time.sleep(max(0.0, args.interval - (time.monotonic() - t_before)))
    except (PineError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if args.csv:
        try:
            with open(args.csv, "w", encoding="utf-8") as f:
                f.write("segundo,valor,fps\n")
                for s, v, r in rows:
                    f.write(f"{s:.3f},{v},{r:.3f}\n")
        except OSError as e:
            print(f"error: no pude escribir {args.csv}: {e}", file=sys.stderr)
            return 1
    res = summarize(samples)
    if res is None:
        print("error: menos de 2 muestras", file=sys.stderr)
        return 1
    total, med, lo, hi = res
    print(f"resumen: {len(samples)} muestras en {samples[-1][0] - samples[0][0]:.1f} s; f/s total {total:.2f}, mediana {med:.2f}, mín {lo:.2f}, máx {hi:.2f}")
    if samples[-1][1] == samples[0][1]:
        print("error: el contador no avanzó (¿pausa, menú, o esa dirección no es el contador en PCSX2?)", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
