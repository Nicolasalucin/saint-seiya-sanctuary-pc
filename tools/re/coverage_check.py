#!/usr/bin/env python3
"""Compara una traza de direcciones de entrada (una dirección hex por línea) con el mapa de funciones exportado.

Uso:  python tools/re/coverage_check.py --csv config/functions.csv --trace trace.txt [--strict] [--show 20]
                                        [--entries-csv config/symbols/dynamic_entries.csv --finding F-0018]

La traza viene de una ejecución con el parche patches/ps2-native-recomp/trace-dispatch-entries.patch (PS2_TRACE_ENTRIES=<archivo>):
las direcciones por las que la EE entró mediante despacho (saltos indirectos, cruces entre unidades).

QUÉ CUENTA COMO "CUBIERTA" (se informa siempre por separado):
  1. inicio de función        : la dirección es el inicio de una fila de función del export (incluida `entry`).
  2. interior de función      : cae dentro de [Start, End) de una función (probable punto de reanudación; no es un fallo del mapa).
  3. etiqueta DENTRO de función: es una fila etiqueta (entry_XXXXXXXX, caseD_*, default...) contenida en una función.
  4. etiqueta HUÉRFANA        : es una fila etiqueta que NO está dentro de ninguna función.
  5. NO cubierta              : ni función, ni interior, ni etiqueta.
Sin --strict el código de salida es 1 solo si hay "NO cubierta". Con --strict las etiquetas huérfanas también cuentan como no
cubiertas (criterio estricto: toda entrada dinámica queda dentro de una función).

--entries-csv SUMA las direcciones no cubiertas (según el criterio elegido) al archivo indicado como filas kind=entry, sin duplicar
las que ya estén y sin perder las anteriores; escribe a un temporal y lo mueve al final. Solo lee el resto.
"""
from __future__ import annotations

import argparse
import bisect
import csv
import os
import re
import sys
from pathlib import Path

# Etiquetas que genera el exportador; `entry` (sin sufijo) es el punto de entrada del ELF y SÍ es una función.
LABEL = re.compile(r"(caseD_[0-9A-Fa-f]+$|default$|entry_[0-9A-Fa-f]{8}$|switchD_[0-9A-Fa-f]+$|LAB_[0-9A-Fa-f]{8}$)")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--trace", required=True)
    ap.add_argument("--show", type=int, default=20, help="cuántas direcciones problemáticas listar")
    ap.add_argument("--strict", action="store_true", help="las etiquetas huérfanas también cuentan como no cubiertas")
    ap.add_argument("--entries-csv", help="SUMA las direcciones no cubiertas a este CSV de símbolos kind=entry")
    ap.add_argument("--finding", default="", help="id del hallazgo que respalda esas entradas (p. ej. F-0018)")
    args = ap.parse_args()

    rows = list(csv.DictReader(open(args.csv, encoding="utf-8-sig")))
    funcs = sorted((int(r["Start"], 16), int(r["End"], 16), r["Name"]) for r in rows if not LABEL.match(r["Name"]))
    labels = {int(r["Start"], 16): r["Name"] for r in rows if LABEL.match(r["Name"])}
    starts = [f[0] for f in funcs]
    fstart = set(starts)

    def owner(a: int):
        i = bisect.bisect_right(starts, a) - 1
        return funcs[i] if i >= 0 and funcs[i][0] <= a < funcs[i][1] else None

    trace = sorted({int(t, 16) for t in Path(args.trace).read_text(encoding="utf-8-sig").split()})
    if not trace:
        print("la traza está vacía", file=sys.stderr)
        return 2

    kinds = {"inicio de función": [], "interior de función": [], "etiqueta dentro de función": [],
             "etiqueta HUÉRFANA (fuera de toda función)": [], "NO cubierta": []}
    for a in trace:
        if a in fstart:
            kinds["inicio de función"].append(a)
        elif a in labels:
            kinds["etiqueta dentro de función" if owner(a) else "etiqueta HUÉRFANA (fuera de toda función)"].append(a)
        elif owner(a):
            kinds["interior de función"].append(a)
        else:
            kinds["NO cubierta"].append(a)

    print(f"entradas distintas en la traza: {len(trace)} | rango {trace[0]:#x}..{trace[-1]:#x}")
    for k, v in kinds.items():
        print(f"  {k}: {len(v)}")
    uncovered = list(kinds["NO cubierta"]) + (kinds["etiqueta HUÉRFANA (fuera de toda función)"] if args.strict else [])
    print(f"criterio {'ESTRICTO' if args.strict else 'normal'}: sin cubrir = {len(uncovered)}")
    for k in ("NO cubierta", "etiqueta HUÉRFANA (fuera de toda función)", "interior de función"):
        if kinds[k] and args.show:
            print(f"\n{k} (primeras {min(args.show, len(kinds[k]))}):")
            for a in kinds[k][: args.show]:
                o = owner(a)
                print(f"  {a:#010x}  {labels.get(a, '')}  " + (f"dentro de {o[2]} [{o[0]:#x},{o[1]:#x})" if o else "fuera de toda función"))

    if args.entries_csv:
        out = Path(args.entries_csv)
        header = "address,name,kind,confidence,finding"
        existing = out.read_text(encoding="utf-8-sig").splitlines()[1:] if out.exists() else []
        have = {int(l.split(",")[0], 16) for l in existing if l.strip()}
        new = [f"0x{a:08X},,entry,alta,{args.finding}" for a in uncovered if a not in have]
        lines = sorted({l for l in existing if l.strip()} | set(new))
        tmp = out.with_suffix(out.suffix + ".tmp")
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(header + "\n" + "\n".join(lines) + ("\n" if lines else ""))
        os.replace(tmp, out)
        print(f"\n{out}: {len(existing)} entradas previas + {len(new)} nuevas = {len(lines)}")
    return 0 if not uncovered else 1


if __name__ == "__main__":
    sys.exit(main())
