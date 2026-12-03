#!/usr/bin/env python3
"""Lista las funciones del export cuyos cuerpos se solapan con la siguiente.

Uso:  python tools/re/function_overlaps.py --csv config/functions.csv

Solo mira filas de funciones (no etiquetas caseD_/default/entry_...). Para cada par (A, B) con A.Start < B.Start < A.End informa si B
está contenida en A ("anidada": B.End <= A.End) o solo se montan ("parcial"), y cuántos bytes. Es información para el recompilador:
dos funciones que comparten código (cola compartida) pueden generarse dos veces o cortarse mal. Solo lee.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys

LABEL = re.compile(r"(caseD_[0-9A-Fa-f]+$|default$|entry_[0-9A-Fa-f]{8}$|switchD_[0-9A-Fa-f]+$|LAB_[0-9A-Fa-f]{8}$)")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--top", type=int, default=15, help="cuántas funciones contenedoras listar")
    ap.add_argument("--show", type=int, default=40, help="cuántos solapes parciales listar")
    args = ap.parse_args()
    rows = list(csv.DictReader(open(args.csv, encoding="utf-8")))
    funcs = sorted((int(r["Start"], 16), int(r["End"], 16), r["Name"]) for r in rows if not LABEL.match(r["Name"]))
    pairs = []
    for i, (s, e, n) in enumerate(funcs):
        j = i + 1
        while j < len(funcs) and funcs[j][0] < e:  # puede haber varias funciones dentro de una grande
            bs, be, bn = funcs[j]
            pairs.append((s, e, n, bs, be, bn, "anidada" if be <= e else "parcial", min(e, be) - bs))
            j += 1
    print(f"funciones: {len(funcs)} | pares solapados: {len(pairs)} "
          f"({sum(1 for p in pairs if p[6] == 'anidada')} anidadas, {sum(1 for p in pairs if p[6] == 'parcial')} parciales)")
    # Agrupado por la función contenedora A: una sola con el cuerpo no contiguo genera miles de pares.
    groups: dict[tuple[int, int, str], list[tuple]] = {}
    for p in pairs:
        groups.setdefault((p[0], p[1], p[2]), []).append(p)
    print(f"funciones A que contienen o pisan a otras: {len(groups)}")
    for (s, e, n), ps in sorted(groups.items(), key=lambda kv: -len(kv[1]))[: args.top]:
        print(f"  A={n} [{s:#x},{e:#x}) tamaño={e - s} B: {len(ps)} funciones dentro "
              f"({sum(1 for p in ps if p[6] == 'parcial')} parciales)")
    partial = [p for p in pairs if p[6] == "parcial"]
    print(f"\nsolapes PARCIALES (cola compartida entre dos funciones): {len(partial)}")
    for s, e, n, bs, be, bn, kind, ov in partial[: args.show]:
        print(f"  A={n} [{s:#x},{e:#x}) B={bn} [{bs:#x},{be:#x}) solape={ov} B")
    return 0


if __name__ == "__main__":
    sys.exit(main())
