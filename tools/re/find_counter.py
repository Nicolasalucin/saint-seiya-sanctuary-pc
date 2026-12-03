#!/usr/bin/env python3
"""Busca en dos volcados de RAM (32 MB, formato de PS2_DUMP de ps2-native-recomp) palabras de 32 bits que avanzan EXACTAMENTE `--delta`.

Uso:  python tools/re/find_counter.py <volcadoA.bin> <volcadoB.bin> --delta 500 [--limit 40]

Sirve para encontrar un contador de fotogramas del juego: si B se tomó `delta` fotogramas después de A, el contador cumple
B - A == delta (módulo 2^32). Informa direcciones del EE (0x00000000..0x01FFFFFC). Muchas palabras de datos pueden cumplirlo por azar:
los candidatos hay que confirmarlos con un tercer volcado (--third volcadoC.bin --delta2 N). Solo lee.
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

RAM_BYTES = 32 * 1024 * 1024


def load(path: str) -> bytes:
    data = Path(path).read_bytes()
    if len(data) < RAM_BYTES:
        raise ValueError(f"{path}: {len(data)} B (se esperaban al menos {RAM_BYTES})")
    return data[:RAM_BYTES]


def candidates(a: bytes, b: bytes, delta: int) -> list[int]:
    out = []
    wa = struct.unpack(f"<{RAM_BYTES // 4}I", a)
    wb = struct.unpack(f"<{RAM_BYTES // 4}I", b)
    for i, (x, y) in enumerate(zip(wa, wb)):
        if ((y - x) & 0xFFFFFFFF) == delta and x != y:
            out.append(i * 4)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--delta", type=int, required=True)
    ap.add_argument("--third", help="tercer volcado para confirmar")
    ap.add_argument("--delta2", type=int, help="fotogramas entre B y el tercer volcado")
    ap.add_argument("--limit", type=int, default=40)
    args = ap.parse_args()
    try:
        a, b = load(args.a), load(args.b)
        found = candidates(a, b, args.delta)
        print(f"palabras que avanzan exactamente {args.delta} entre A y B: {len(found)}")
        if args.third:
            if args.delta2 is None:
                print("--third requiere --delta2", file=sys.stderr)
                return 2
            c = load(args.third)
            wc = struct.unpack(f"<{RAM_BYTES // 4}I", c)
            wb = struct.unpack(f"<{RAM_BYTES // 4}I", b)
            found = [ad for ad in found if ((wc[ad // 4] - wb[ad // 4]) & 0xFFFFFFFF) == args.delta2]
            print(f"de ellas, las que además avanzan {args.delta2} entre B y C: {len(found)}")
    except (ValueError, OSError) as e:
        print(str(e), file=sys.stderr)
        return 1
    for ad in found[: args.limit]:
        va = struct.unpack_from("<I", a, ad)[0]
        vb = struct.unpack_from("<I", b, ad)[0]
        print(f"  0x{ad:08X}: A={va} B={vb}")
    return 0 if found else 1


if __name__ == "__main__":
    sys.exit(main())
