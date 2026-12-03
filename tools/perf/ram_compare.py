#!/usr/bin/env python3
"""Compara dos volcados de la RAM del EE (32 MiB): por segmento del ELF y por paginas de 4 KiB.

Los volcados pueden venir de PCSX2 (tools/perf/pine_dump.py dump) o de ps2run (PS2_DUMP=archivo: los primeros 32 MiB del
archivo son la RAM del EE; el resto es la RAM del IOP y del SPU2 y se ignora). Dos emuladores en el mismo punto del juego NO
dan RAM igual (cronometros, pilas, buffers de dibujo); por eso la comparacion se separa por segmento del ELF:
  - los segmentos con codigo (flags X) deberian ser iguales salvo codigo automodificable, superposiciones (overlays) o parches;
  - los de datos cambian con el estado del juego;
  - lo que queda fuera del ELF (monton, pilas, buffers) es estado de ejecucion.
Para saber cuanto cambia sola la RAM de un emulador, pasar `--noise` con dos volcados del MISMO estado (dos cargas del mismo
savestate): se informa con el mismo corte y se puede comparar con el resultado principal.

Uso:  python tools/perf/ram_compare.py A.bin B.bin --elf extracted/SLES_532.01 [--noise N1.bin N2.bin] [--list 20]
"""
from __future__ import annotations

import argparse
import struct
import sys

RAM = 32 * 1024 * 1024
PAGE = 4096
PT_LOAD = 1
PF_X = 1


def load_segments(elf_path: str) -> list[tuple[int, int, int]]:
    """(vaddr, memsz, flags) de cada PT_LOAD de un ELF32 little endian."""
    with open(elf_path, "rb") as f:
        head = f.read(64)
        if head[:4] != b"\x7fELF" or head[4] != 1 or head[5] != 1:
            raise ValueError("no es un ELF de 32 bits little endian")
        phoff = struct.unpack_from("<I", head, 0x1C)[0]
        phentsize, phnum = struct.unpack_from("<HH", head, 0x2A)
        f.seek(phoff)
        table = f.read(phentsize * phnum)
    out = []
    for i in range(phnum):
        p_type, _off, vaddr, _paddr, _filesz, memsz, flags, _align = struct.unpack_from("<IIIIIIII", table, i * phentsize)
        if p_type == PT_LOAD and memsz:
            out.append((vaddr, memsz, flags))
    return out


def read_ram(path: str) -> bytes:
    with open(path, "rb") as f:
        data = f.read(RAM)
    if len(data) != RAM:
        raise ValueError(f"{path}: {len(data)} bytes, se esperaban {RAM}")
    return data


def page_diffs(a: bytes, b: bytes, start: int, end: int) -> list[int]:
    """Direcciones de las paginas de 4 KiB distintas dentro de [start, end)."""
    first = start - start % PAGE
    return [p for p in range(first, min(end, RAM), PAGE) if a[p:p + PAGE] != b[p:p + PAGE]]


def summarize(a: bytes, b: bytes, segments: list[tuple[int, int, int]]) -> list[tuple[str, int, int, int, int, list[int]]]:
    """Por segmento y para el resto: (nombre, inicio, fin, paginas, paginas_distintas, lista de distintas)."""
    rows = []
    covered = []
    for i, (vaddr, memsz, flags) in enumerate(segments):
        end = vaddr + memsz
        diffs = page_diffs(a, b, vaddr, end)
        pages = (end - (vaddr - vaddr % PAGE) + PAGE - 1) // PAGE
        kind = "codigo" if flags & PF_X else "datos"
        rows.append((f"seg{i} {kind}", vaddr, end, pages, len(diffs), diffs))
        covered.append((vaddr - vaddr % PAGE, end))
    top = max(e for _, e in covered) if covered else 0
    top += (-top) % PAGE
    rest = page_diffs(a, b, 0, RAM)
    in_elf = {p for s, e in covered for p in range(s, e, PAGE)}
    rest = [p for p in rest if p not in in_elf]
    nrest = (RAM // PAGE) - len(in_elf)
    rows.append(("fuera del ELF", 0, RAM, nrest, len(rest), rest))
    return rows


def print_rows(title: str, rows, list_n: int) -> None:
    print(title)
    for name, s, e, pages, nd, diffs in rows:
        pct = 100.0 * nd / pages if pages else 0.0
        print(f"  {name:16s} {s:#010x}-{e:#010x}  {pages:5d} paginas, {nd:5d} distintas ({pct:5.1f} %)")
        if list_n and nd and name.endswith("codigo"):
            print("    primeras distintas:", ", ".join(f"{p:#x}" for p in diffs[:list_n]))


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--elf", required=True)
    ap.add_argument("--noise", nargs=2, metavar=("N1", "N2"), help="dos volcados del mismo estado, para medir el ruido de un emulador")
    ap.add_argument("--list", type=int, default=0, help="listar hasta N paginas distintas de cada segmento de codigo")
    args = ap.parse_args(argv)
    try:
        segs = load_segments(args.elf)
        a, b = read_ram(args.a), read_ram(args.b)
        noise = (read_ram(args.noise[0]), read_ram(args.noise[1])) if args.noise else None
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"segmentos PT_LOAD del ELF: {len(segs)}")
    print_rows(f"{args.a}  contra  {args.b}", summarize(a, b, segs), args.list)
    if noise:
        print_rows(f"ruido ({args.noise[0]} contra {args.noise[1]}, mismo estado)", summarize(noise[0], noise[1], segs), args.list)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
