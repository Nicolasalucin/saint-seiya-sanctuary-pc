#!/usr/bin/env python3
"""Lee del ELF una tabla de punteros a función, p. ej. la lista de constructores estáticos que recorre un bucle
`for (p = ini; p < fin; p += 4) (*p)();`.

Uso:
  python tools/re/ctor_table.py --elf extracted/SLES_532.01 --start 0x4B9530 --end 0x4B9610 [--entries-out RUTA]
  python tools/re/ctor_table.py --elf extracted/SLES_532.01 --end 0x4B9610            (infiere el inicio hacia atrás)

En este juego los dos extremos se leen de las instrucciones del ejecutable (no se infieren): la función de 0x00101F50
hace `lui a0,0x4C; addiu a0,a0,-27344` (=0x4B9530) y `lui a1,0x4C; addiu a1,a1,-27120` (=0x4B9610) antes de `jal 0x00102800`.
Con --start y --end la herramienta solo lee y valida que cada palabra parezca un puntero a código.
Sin --start, retrocede desde --end mientras la palabra parezca un puntero (alineada a 4 y dentro de [--min, --max)):
eso es una INFERENCIA y se avisa si llega al borde del segmento o a una palabra nula.
--entries-out agrega las direcciones (hex minúsculas, una por línea) a un archivo de entradas de ps2-native-recomp,
sin duplicar entradas ya presentes (acepta 0x, ceros a la izquierda y comentarios con #).
Solo lee el ELF; no escribe nada salvo --entries-out.
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path


def norm(token: str) -> str | None:
    token = token.split("#", 1)[0].strip().lower()
    if not token:
        return None
    return f"{int(token, 16):x}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--elf", required=True)
    ap.add_argument("--start", type=lambda s: int(s, 0))
    ap.add_argument("--end", required=True, type=lambda s: int(s, 0))
    ap.add_argument("--min", default=0x00100000, type=lambda s: int(s, 0), help="menor dirección de código plausible")
    ap.add_argument("--max", default=0x00500000, type=lambda s: int(s, 0), help="mayor dirección de código plausible (exclusiva)")
    ap.add_argument("--entries-out")
    ap.add_argument("--symbols-csv", help="escribe (pisa) un CSV para tools/ghidra/ApplySymbols.java con kind=entry")
    ap.add_argument("--finding", default="", help="id del hallazgo que respalda las entradas (p. ej. F-0012)")
    args = ap.parse_args()

    if args.end % 4 or (args.start is not None and args.start % 4):
        print("--start y --end deben estar alineados a 4", file=sys.stderr)
        return 2
    if args.start is not None and args.start >= args.end:
        print("--start debe ser menor que --end", file=sys.stderr)
        return 2

    elf = Path(args.elf).read_bytes()
    (phoff,) = struct.unpack_from("<I", elf, 28)
    phentsize, phnum = struct.unpack_from("<HH", elf, 42)
    loads = []
    for i in range(phnum):
        t, off, va, _pa, fsz, _msz, _fl, _al = struct.unpack_from("<8I", elf, phoff + i * phentsize)
        if t == 1 and fsz:
            loads.append((va, off, fsz))

    def word(v: int) -> int | None:
        for va, off, fsz in loads:
            if va <= v and v + 4 <= va + fsz:
                return struct.unpack_from("<I", elf, off + (v - va))[0]
        return None

    def is_ptr(w: int | None) -> bool:
        return w is not None and args.min <= w < args.max and w % 4 == 0

    if args.start is not None:
        words = []
        for v in range(args.start, args.end, 4):
            w = word(v)
            if not is_ptr(w):
                print(f"ADVERTENCIA: la palabra en {v:#x} ({'fuera del ELF' if w is None else f'{w:#x}'}) no parece un puntero a código", file=sys.stderr)
            words.append((v, w))
        mode = "leída (extremos dados)"
    else:
        words, v, stop = [], args.end - 4, "palabra que no es puntero"
        while True:
            w = word(v)
            if w is None:
                stop = "borde del segmento"
                break
            if w == 0:
                stop = "palabra nula"
                break
            if not is_ptr(w):
                break
            words.append((v, w))
            v -= 4
        words.reverse()
        if not words:
            print("no se encontró ningún puntero antes de --end", file=sys.stderr)
            return 1
        if stop != "palabra que no es puntero":
            print(f"ADVERTENCIA: el retroceso terminó en {stop}; el inicio inferido puede ser incorrecto", file=sys.stderr)
        mode = f"INFERIDA hacia atrás (se detuvo en: {stop})"

    vals = [w for _, w in words if w is not None]
    print(f"tabla {mode}: {words[0][0]:#x}..{args.end:#x}, {len(words)} entradas ({len(set(vals))} distintas)")
    for i, (addr, w) in enumerate(words):
        print(f"  [{i:3}] {addr:#x} -> {w if w is None else hex(w)}")

    if args.symbols_csv:
        with open(args.symbols_csv, "w", encoding="utf-8", newline="\n") as f:
            f.write("address,name,kind,confidence,finding\n")
            for w in sorted(set(vals)):
                f.write(f"0x{w:08X},,entry,alta,{args.finding}\n")
        print(f"escrito {args.symbols_csv} ({len(set(vals))} entradas)")

    if args.entries_out:
        out = Path(args.entries_out)
        known: set[str] = set()
        needs_newline = False
        if out.exists():
            text = out.read_text(encoding="utf-8")
            known = {n for n in (norm(t) for t in text.split("\n")) if n}
            needs_newline = bool(text) and not text.endswith("\n")
        new, seen = [], set(known)
        for w in vals:
            n = f"{w:x}"
            if n not in seen:
                seen.add(n)
                new.append(n)
        with open(out, "a", encoding="utf-8", newline="\n") as f:
            if needs_newline:
                f.write("\n")
            for t in new:
                f.write(t + "\n")
        print(f"agregadas {len(new)} entradas a {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
