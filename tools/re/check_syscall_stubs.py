#!/usr/bin/env python3
"""Comprueba en el ELF envoltorios de syscalls de la EE.

Uso:
  python tools/re/check_syscall_stubs.py --elf extracted/SLES_532.01 --toml build/functions.toml
  python tools/re/check_syscall_stubs.py --elf extracted/SLES_532.01 --csv config/functions.csv [--toml build/functions.toml]

Patrón de un envoltorio (4 palabras):   addiu v1, zero, N ; syscall ; jr ra ; nop
- Con --toml: revisa cada selector `NOMBRE@0xDIRECCION` de la lista `stubs` e informa el número N (negativo en las variantes
  `i...`); lo que no encaja se lista aparte (p. ej. un `j` al envoltorio real).
- Con --csv: escanea TODAS las filas de funciones de config/functions.csv (no las etiquetas caseD_/default/entry_) buscando ese
  patrón, para obtener la lista COMPLETA y no solo la del TOML. Si además se da --toml, informa cuáles no están en `stubs`.
Solo lee. Los NOMBRES los asigna la extensión de Ghidra; esta herramienta solo mide el patrón y el número.
"""
from __future__ import annotations

import argparse
import csv
import re
import struct
import sys
from pathlib import Path

LABEL = re.compile(r"(caseD_[0-9A-Fa-f]+$|default$|entry_[0-9A-Fa-f]{8}$|switchD_[0-9A-Fa-f]+$|LAB_[0-9A-Fa-f]{8}$)")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--elf", required=True)
    ap.add_argument("--toml")
    ap.add_argument("--csv")
    args = ap.parse_args()
    if not (args.toml or args.csv):
        ap.error("hace falta --toml y/o --csv")

    elf = Path(args.elf).read_bytes()
    (phoff,) = struct.unpack_from("<I", elf, 28)
    phentsize, phnum = struct.unpack_from("<HH", elf, 42)
    loads = []
    for i in range(phnum):
        t, off, va, _pa, fsz, *_ = struct.unpack_from("<8I", elf, phoff + i * phentsize)
        if t == 1 and fsz:
            loads.append((va, off, fsz))

    def word(a: int) -> int | None:
        for va, off, fsz in loads:
            if va <= a and a + 4 <= va + fsz:
                return struct.unpack_from("<I", elf, off + (a - va))[0]
        return None

    def wrapper_number(a: int) -> int | None:
        """N si en `a` hay un envoltorio exacto de syscall; None si no."""
        w = [word(a + 4 * i) for i in range(4)]
        if None in w:
            return None
        is_li = (w[0] >> 26) == 0x09 and ((w[0] >> 16) & 31) == 3 and ((w[0] >> 21) & 31) == 0
        if is_li and (w[1] & 0xFC00003F) == 0x0C and w[2] == 0x03E00008 and w[3] == 0:  # w[3] == 0 es el nop del delay slot
            n = w[0] & 0xFFFF
            return n - 0x10000 if n & 0x8000 else n
        return None

    toml_addrs: set[int] = set()
    if args.toml:
        toml = Path(args.toml).read_text(encoding="utf-8")
        stubs = [(n, int(a, 16)) for n, a in re.findall(r'^\s*"([A-Za-z0-9_]+)@0x([0-9A-Fa-f]+)"', toml, re.M)]
        if not stubs:
            print("no hay selectores NOMBRE@0xDIR en el TOML", file=sys.stderr)
            return 1
        toml_addrs = {a for _, a in stubs}
        ok, other = [], []
        for name, a in stubs:
            n = wrapper_number(a)
            if n is not None:
                ok.append((a, name, n))
            else:
                w = [word(a + 4 * i) or 0 for i in range(4)]
                other.append((a, name, w))
        print(f"[TOML] selectores: {len(stubs)} | patrón exacto: {len(ok)} | fuera de patrón: {len(other)}")
        for a, name, n in sorted(ok):
            print(f"  {a:#010x}  {name:26} v1={n}")
        for a, name, w in other:
            j = f"  (j {(w[0] & 0x03FFFFFF) << 2:#x})" if (w[0] >> 26) == 0x02 else ""
            print(f"  FUERA DE PATRÓN {a:#010x}  {name:20} {' '.join(f'{x:08x}' for x in w)}{j}")

    if args.csv:
        rows = list(csv.DictReader(open(args.csv, encoding="utf-8")))
        funcs = [(int(r["Start"], 16), r["Name"], int(r["Size"])) for r in rows if not LABEL.match(r["Name"])]  # `entry` SÍ es una función
        found = [(a, name, size, wrapper_number(a)) for a, name, size in funcs]
        found = [f for f in found if f[3] is not None]
        print(f"[CSV] funciones revisadas: {len(funcs)} | con patrón exacto de envoltorio: {len(found)}")
        for a, name, size, n in sorted(found):
            tag = "" if (not args.toml or a in toml_addrs) else "   <- NO está en stubs del TOML"
            print(f"  {a:#010x}  {name:26} v1={n:5} tamaño={size}{tag}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
