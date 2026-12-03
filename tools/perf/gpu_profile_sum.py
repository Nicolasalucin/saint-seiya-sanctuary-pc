#!/usr/bin/env python3
"""Resume el archivo de PS2_GPU_PROFILE=<desde>,<hasta>,<archivo> (tiempos de GPU por pase).

Formato de cada línea (gpu.cpp, profile_submit):  <fotograma> <índice> <pipeline> <ns> <x> <y> [valores...]
La línea de la imagen final usa el pipeline `present`.

Imprime: fotogramas leídos, líneas válidas/ignoradas, ms de GPU por fotograma (mediana, p90, máx, media) y los
pipelines que más pesan (ms por fotograma medio). Sale 1 si no hay ninguna línea válida (nada que resumir).

Uso:  python tools/perf/gpu_profile_sum.py <archivo> [--top N]
"""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path


def parse(lines):
    """Devuelve (por_fotograma {f: ns}, por_pipeline {nombre: ns}, validas, ignoradas)."""
    per_frame: dict[int, int] = defaultdict(int)
    per_pipe: dict[str, int] = defaultdict(int)
    ok = bad = 0
    for raw in lines:
        parts = raw.split()
        if len(parts) < 4:
            if parts:
                bad += 1
            continue
        try:
            frame, _idx, ns = int(parts[0]), int(parts[1]), int(parts[3])
        except ValueError:
            bad += 1
            continue
        if ns < 0:
            bad += 1
            continue
        per_frame[frame] += ns
        per_pipe[parts[2]] += ns
        ok += 1
    return per_frame, per_pipe, ok, bad


def percentile(sorted_vals, p):
    if not sorted_vals:
        return 0.0
    k = min(len(sorted_vals) - 1, max(0, int(round(p * (len(sorted_vals) - 1)))))
    return sorted_vals[k]


def summarize(per_frame, per_pipe, top=5):
    ms = sorted(v / 1e6 for v in per_frame.values())
    n = len(ms)
    out = {
        "frames": n,
        "median_ms": percentile(ms, 0.5),
        "p90_ms": percentile(ms, 0.9),
        "max_ms": ms[-1] if ms else 0.0,
        "mean_ms": sum(ms) / n if n else 0.0,
        "top": [(name, ns / 1e6 / n) for name, ns in sorted(per_pipe.items(), key=lambda kv: -kv[1])[:top]] if n else [],
    }
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--top", type=int, default=5)
    args = ap.parse_args(argv)
    path = Path(args.file)
    if not path.is_file():
        print(f"error: no existe {path}", file=sys.stderr)
        return 1
    with path.open("r", encoding="utf-8", errors="replace") as f:
        per_frame, per_pipe, ok, bad = parse(f)
    if ok == 0:
        print(f"error: {path} no tiene ninguna línea válida ({bad} ignoradas)", file=sys.stderr)
        return 1
    s = summarize(per_frame, per_pipe, args.top)
    print(f"lineas validas: {ok}, ignoradas: {bad}, fotogramas: {s['frames']}")
    print(f"GPU por fotograma (ms): mediana {s['median_ms']:.2f}, p90 {s['p90_ms']:.2f}, max {s['max_ms']:.2f}, media {s['mean_ms']:.2f}")
    print("pipelines (ms por fotograma medio):")
    for name, v in s["top"]:
        print(f"  {name}: {v:.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
