#!/usr/bin/env python3
"""F-0083: cuenta descargas del GS y entradas primitiva x tile de un run.log.

Entrada: log con `PS2_TRACE_DOWNLOADS=1` (lineas `[gs] download WxH psm XX: ... (frame N)`) y `PS2_BATCH_DUMP=<desde>,<hasta>,<detalle>`
(lineas `[batch-dump] frame N command C: shapes ..., tiles T, entries E, groups G ... screen box x0,y0..x1,y1`).
Descargas: se cuentan las de la ventana [--from-frame, --to-frame]. Entradas: promedio por fotograma sobre los fotogramas con lotes listados.
"""
import argparse
import collections
import re
import sys

DL = re.compile(r"\[gs\] download (\d+)x(\d+) psm (\w+): (\d+) qwords, read (\d+) in (\d+) reads \(frame (\d+)\)")
BD = re.compile(r"\[batch-dump\] frame (\d+) command \d+: shapes (\d+).*?tiles (\d+), entries (\d+), groups (\d+).*?screen box (-?\d+),(-?\d+)\.\.(-?\d+),(-?\d+)")


def analyze(lines, lo, hi):
    dl = collections.Counter()
    fr = collections.defaultdict(lambda: [0, 0, 0, 0, 0, 0])
    for l in lines:
        m = DL.match(l)
        if m and lo <= int(m[7]) <= hi:
            dl[(m[1] + "x" + m[2], m[3])] += 1
        m = BD.match(l)
        if m:
            a = fr[int(m[1])]
            a[0] += 1
            a[1] += int(m[2])
            a[2] += int(m[3])
            a[3] += int(m[4])
            a[4] += max(0, int(m[8]) - int(m[6])) * max(0, int(m[9]) - int(m[7]))
    res = {"downloads": dict(dl), "downloads_total": sum(dl.values()), "frames_listed": len(fr)}
    if fr:
        n = len(fr)
        res.update({k: sum(v[i] for v in fr.values()) / n for k, i in (("batches", 0), ("shapes", 1), ("tiles", 2), ("entries", 3), ("box_px", 4))})
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("log")
    ap.add_argument("--from-frame", type=int, default=0)
    ap.add_argument("--to-frame", type=int, default=10**9)
    a = ap.parse_args()
    with open(a.log, errors="replace") as f:
        r = analyze(f, a.from_frame, a.to_frame)
    print(f"descargas {a.from_frame}..{a.to_frame}: {r['downloads_total']} {r['downloads']}")
    if r["frames_listed"]:
        print(f"lotes por fotograma ({r['frames_listed']} fotogramas listados): lotes {r['batches']:.1f} formas {r['shapes']:.0f} tiles {r['tiles']:.0f} "
              f"entradas {r['entries']:.0f} suma de areas de caja {r['box_px'] / 1e6:.2f} Mpx")
    return 0


if __name__ == "__main__":
    sys.exit(main())
