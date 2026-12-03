#!/usr/bin/env python3
"""f/s del port por ventana, a partir de las líneas `[wgpu-time]` de un run.log (PS2_GPU_WGPU_TIME=<N>).

Cada línea es de un bloque de N vblanks y dice cuántos ms de reloj duró cada uno:
    [wgpu-time] 500 vblanks: 21.30 ms a vblank, thread processor ...
(formato de runtime/src/gs/gpu/gpu.cpp, bloque `wt`). f/s del bloque = 1000 / ms. El bloque k cubre los vblanks (k-1)*N .. k*N
contados desde que se activó el contador (el arranque del juego entra en los primeros bloques).

Uso:  python tools/perf/wgpu_time_windows.py <run.log> [--from-block B] [--to-block E]
      (bloques contados desde 1; el rango es inclusivo)
Imprime una línea por bloque (rango de vblanks, ms, f/s) y el resumen del rango: f/s total (vblanks / tiempo), mediana, mín, máx.
Sale con 1 si no hay líneas válidas en el rango.
"""
from __future__ import annotations

import argparse
import re
import statistics
import sys
from pathlib import Path

LINE = re.compile(r"\[wgpu-time\]\s+(\d+)\s+vblanks:\s+([0-9]+(?:\.[0-9]+)?)\s+ms a vblank")


def parse(lines):
    """Devuelve [(n_vblanks, ms_por_vblank)] en orden; ignora líneas que no coinciden o con valores no positivos."""
    out = []
    for raw in lines:
        m = LINE.search(raw)
        if not m:
            continue
        n, ms = int(m.group(1)), float(m.group(2))
        if n <= 0 or ms <= 0:
            continue
        out.append((n, ms))
    return out


def windows(blocks):
    """[(primer_vblank, ultimo_vblank, ms, fps)] con los vblanks acumulados."""
    res, done = [], 0
    for n, ms in blocks:
        res.append((done, done + n, ms, 1000.0 / ms))
        done += n
    return res


def summarize(win):
    if not win:
        return None
    vblanks = sum(w[1] - w[0] for w in win)
    seconds = sum((w[1] - w[0]) * w[2] for w in win) / 1000.0
    fps = [w[3] for w in win]
    return vblanks / seconds, statistics.median(fps), min(fps), max(fps)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("log")
    ap.add_argument("--from-block", type=int, default=1)
    ap.add_argument("--to-block", type=int, default=10**9)
    args = ap.parse_args(argv)
    p = Path(args.log)
    if not p.is_file():
        print(f"error: no existe {p}", file=sys.stderr)
        return 1
    with p.open("r", encoding="utf-8", errors="replace") as f:
        blocks = parse(f)
    win = windows(blocks)
    sel = [(i + 1, w) for i, w in enumerate(win) if args.from_block <= i + 1 <= args.to_block]
    if not sel:
        print(f"error: sin bloques [wgpu-time] válidos en el rango (hay {len(win)} en total)", file=sys.stderr)
        return 1
    for k, (a, b, ms, fps) in sel:
        print(f"bloque {k:3d}  vblanks {a:6d}-{b:6d}  {ms:7.2f} ms  {fps:7.2f} f/s")
    total, med, lo, hi = summarize([w for _, w in sel])
    print(f"resumen: {len(sel)} bloques (de {len(win)}); f/s total {total:.2f}, mediana {med:.2f}, mín {lo:.2f}, máx {hi:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
