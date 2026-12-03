#!/usr/bin/env python3
"""Promedia las líneas `[wait-stats]` de un run.log (PS2_WAIT_STATS=1) en un rango de fotogramas.

Cada segundo el runtime imprime dos líneas (formato de runtime/src/gs/queue.cpp):
  [wait-stats] f<fotograma> <f/s> frames/s, <texto>, <ms>/frame; emulation thread waits <W> ms/frame (present <p> in <n> waits,
      download <d> in <n>, vu-fence+other <o> in <n>, state <s>, ring-full <r>); vu thread ring-full wait <v> ms/frame;
      window thread busy <b> %; pictures in flight at frame end <i>
  [wait-stats]   emulation thread: <cpu> ms/frame of its own CPU time, <w> ms/frame waiting (counted above), <x> ms/frame neither ...
Aquí un "frame" es lo que el runtime cuenta como fotograma (en estas corridas, un vblank).

Uso:  python tools/perf/wait_stats_summary.py <run.log> [--from-frame A] [--to-frame B] [--weighted]
Por defecto imprime la media simple por segundo (cada línea pesa igual) de cada magnitud y cuántos segundos entraron.
Con --weighted cada línea pesa los fotogramas que cubre (su fotograma menos el de la línea anterior del log, aunque esa quede fuera
del rango; la primera línea del log no tiene peso conocido y se descarta). Las magnitudes en ms/frame se promedian por fotogramas,
f/s = 1000·Σfotogramas / Σ(fotogramas·ms/frame), y las que son por segundo (hilo de ventana ocupado %, cuadros en vuelo) se
promedian por tiempo (fotogramas·ms/frame). Así una línea de carga de 1 fotograma lento ya no pesa lo mismo que un segundo de pelea.
Sale con 1 si no entra ninguna línea.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

NUM = r"(-?[0-9]+(?:\.[0-9]+)?)"   # con signo: "neither" sale negativo (p. ej. -0.99) por redondeo de relojes
FIRST = re.compile(
    r"\[wait-stats\] f(\d+) " + NUM + r" frames/s, .*?, " + NUM + r" ms/frame; emulation thread waits " + NUM +
    r" ms/frame \(present " + NUM + r" in " + NUM + r" waits, download " + NUM + r" in " + NUM + r", vu-fence\+other " + NUM + r" in " + NUM +
    r", state " + NUM + r", ring-full " + NUM + r"\); vu thread ring-full wait " + NUM + r" ms/frame; window thread busy " + NUM +
    r" %; pictures in flight at frame end " + NUM)
SECOND = re.compile(r"\[wait-stats\]\s+emulation thread: " + NUM + r" ms/frame of its own CPU time, " + NUM +
                    r" ms/frame waiting \(counted above\), " + NUM + r" ms/frame neither")

FIELDS = [
    ("frames/s", 1), ("ms/frame (reloj)", 2), ("emulación espera, total", 3), ("  presentación", 4), ("  descarga", 6),
    ("  vu-fence+otras", 8), ("  estado", 10), ("  anillo lleno", 11), ("hilo VU: anillo lleno", 12),
    ("hilo de ventana ocupado %", 13), ("cuadros en vuelo", 14),
]


def parse(lines, unpaired=None):
    """Devuelve [(fotograma, [valores de FIRST], [cpu, espera, ninguno])]; empareja cada primera línea con la segunda que la sigue.
    Si se pasa una lista en `unpaired`, le agrega el fotograma de cada primera línea que quedó sin su segunda."""
    out, pending = [], None
    for raw in lines:
        m = FIRST.search(raw)
        if m:
            if pending and unpaired is not None:
                unpaired.append(pending[0])
            pending = (int(m.group(1)), [float(g) for g in m.groups()[1:]])
            continue
        m = SECOND.search(raw)
        if m and pending:
            out.append((pending[0], pending[1], [float(g) for g in m.groups()]))
            pending = None
    if pending and unpaired is not None:
        unpaired.append(pending[0])
    return out


def means(rows):
    n = len(rows)
    first = [sum(r[1][i] for r in rows) / n for i in range(len(rows[0][1]))]
    second = [sum(r[2][i] for r in rows) / n for i in range(3)]
    return first, second


PER_SECOND = (12, 13)   # índices en FIRST (0 = f/s): hilo de ventana ocupado %, cuadros en vuelo


def weights(rows):
    """Devuelve [(fila, fotogramas)] con los fotogramas desde la fila anterior del log; la primera se descarta (peso desconocido).

    Si una línea se descartó por quedar sin emparejar, la siguiente cubre también sus fotogramas con sus propios ms/frame (sesgo
    chico; el aviso a stderr lo señala)."""
    out = []
    for prev, cur in zip(rows, rows[1:]):
        d = cur[0] - prev[0]
        if d > 0:
            out.append((cur, d))
    return out


def weighted_means(wrows):
    """Medias ponderadas de [(fila, fotogramas)]; f/s sale de Σfotogramas / Σtiempo. Devuelve (first, second, fotogramas)."""
    frames = sum(d for _, d in wrows)
    time = sum(d * r[1][1] for r, d in wrows)          # Σ fotogramas·ms/frame
    k = len(wrows[0][0][1])
    first = []
    for i in range(k):
        if i == 0:
            first.append(1000.0 * frames / time if time > 0 else 0.0)
        elif i in PER_SECOND:
            first.append(sum(d * r[1][1] * r[1][i] for r, d in wrows) / time if time > 0 else 0.0)
        else:
            first.append(sum(d * r[1][i] for r, d in wrows) / frames)
    second = [sum(d * r[2][i] for r, d in wrows) / frames for i in range(3)]
    return first, second, frames


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("log")
    ap.add_argument("--from-frame", type=int, default=0)
    ap.add_argument("--to-frame", type=int, default=10**12)
    ap.add_argument("--weighted", action="store_true", help="ponderar cada línea por los fotogramas que cubre")
    args = ap.parse_args(argv)
    p = Path(args.log)
    if not p.is_file():
        print(f"error: no existe {p}", file=sys.stderr)
        return 1
    with p.open("r", encoding="utf-8-sig", errors="replace") as f:
        unpaired = []
        allrows = parse(f, unpaired)
    total = len(allrows) + len(unpaired)
    if unpaired:
        print(f"aviso: {len(unpaired)} de {total} líneas [wait-stats] f… sin su segunda línea (descartadas), p. ej. f{unpaired[0]}",
              file=sys.stderr)
    inside = lambda r: args.from_frame <= r[0] <= args.to_frame  # noqa: E731
    if args.weighted:
        wrows = [(r, d) for r, d in weights(allrows) if inside(r)]
        if not wrows:
            print("error: ninguna línea [wait-stats] con peso en ese rango de fotogramas", file=sys.stderr)
            return 1
        first, second, frames = weighted_means(wrows)
        print(f"{len(wrows)} segundos, fotogramas {wrows[0][0][0]}..{wrows[-1][0][0]}, ponderado por {frames} fotogramas")
    else:
        rows = [r for r in allrows if inside(r)]
        if not rows:
            print("error: ninguna línea [wait-stats] en ese rango de fotogramas", file=sys.stderr)
            return 1
        first, second = means(rows)
        print(f"{len(rows)} segundos, fotogramas {rows[0][0]}..{rows[-1][0]}")
    for name, idx in FIELDS:
        print(f"{name:28s} {first[idx - 1]:8.2f}")
    print(f"{'emulación: CPU propia':28s} {second[0]:8.2f}  ms/frame")
    print(f"{'emulación: ninguna de las dos':28s} {second[2]:8.2f}  ms/frame (pausada por el sistema u otras esperas)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
