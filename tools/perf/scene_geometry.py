#!/usr/bin/env python3
"""Cuanta geometria y cuantos datos mueve una escena: primitivas, lotes, mipmaps y MB hacia el dibujo, por fotograma, de un run.log.

Lee, de una corrida hecha con `--trace-iop PS2_WAIT_STATS=1 PS2_QUEUE_STATS=1 PS2_BATCH_DUMP=<de>,<a>` (corrida de GEOMETRIA, no de velocidad: esas
variables agregan trabajo al runtime), tres tipos de linea y los pasa a "por fotograma" en una ventana de fotogramas:

  [frame] <fotograma> prims <primitivas acumuladas>       (cada 25 fotogramas, solo con --trace-iop; runtime/src/system.cpp)
  [batch-dump] window <de>..<a>: <N> batches (<M> with a mipmap table); big batches (3073 tiles or more) <B> (...); shape kinds, all
      batches: triangle <t>, sprite <s>, line <l>, other <o>; ...                  (una sola linea al cerrar la ventana; gpu.cpp, patch 27)
  [queue render|vu] per second: posts <p> (published <n> times), MB <mb>, ... MB passed as pointers <ptr>   (cada 2 s de reloj; queue.cpp)

Primitivas por fotograma = (P2 - P1) / (F2 - F1) con la primera y la ultima linea [frame] dentro de la ventana.
Lotes, con mipmap, grandes, triangulos y sprites por fotograma = el contador de la linea [batch-dump] / (a - de) de ESA linea (su propia ventana).
MB por fotograma de una cola = MB por segundo de cada linea [queue] / f/s de la ultima linea [wait-stats] anterior a ella, promediado sobre las
lineas cuyo fotograma (el de esa linea [wait-stats]) cae en la ventana. Es una aproximacion: las lineas [queue] son cada 2 s, las [wait-stats] cada
1 s, y el fotograma de una linea [queue] es el de la ultima [wait-stats] vista.

Uso:  python tools/perf/scene_geometry.py <run.log> [--from-frame A] [--to-frame B]
Imprime lineas "clave = valor"; una clave sin datos en el log sale como "n/d". Sale con 1 si el log no tiene ninguna de las tres lineas.
"""
import argparse
import re
import sys

FRAME = re.compile(r"^\[frame\]\s+(\d+)\s+prims\s+(\d+)\s*$")
WAIT = re.compile(r"^\[wait-stats\]\s+f(\d+)\s+([0-9.]+)\s+frames/s")
BATCH = re.compile(
    r"^\[batch-dump\]\s+window\s+(\d+)\.\.(\d+):\s+(\d+)\s+batches\s+\((\d+)\s+with a mipmap table\);\s+big batches \(3073 tiles or more\)\s+(\d+)\s+"
    r".*?shape kinds, all batches: triangle (\d+), sprite (\d+), line (\d+), other (\d+);"
)
QUEUE = re.compile(r"^\[queue\s+(render|vu)\]\s+per second:\s+posts\s+(\d+)\s+\(published\s+(\d+)\s+times\),\s+MB\s+([0-9.]+),.*MB passed as pointers\s+([0-9.]+)\s*$")


def analyse(lines, lo, hi):
    frames, batch, queue = [], None, {"render": [], "vu": []}
    cur_frame, cur_fps = None, None
    for raw in lines:
        line = raw.rstrip("\r\n")
        m = FRAME.match(line)
        if m:
            f, p = int(m.group(1)), int(m.group(2))
            if lo <= f <= hi:
                frames.append((f, p))
            continue
        m = WAIT.match(line)
        if m:
            cur_frame, cur_fps = int(m.group(1)), float(m.group(2))
            continue
        m = BATCH.match(line)
        if m:
            batch = tuple(int(g) for g in m.groups())
            continue
        m = QUEUE.match(line)
        if m and cur_frame is not None and cur_fps and lo <= cur_frame <= hi:
            queue[m.group(1)].append((float(m.group(4)) / cur_fps, float(m.group(5)) / cur_fps, int(m.group(2)) / cur_fps))
    out = {}
    if len(frames) >= 2 and frames[-1][0] > frames[0][0]:
        out["prims_por_fotograma"] = (frames[-1][1] - frames[0][1]) / (frames[-1][0] - frames[0][0])
        out["prims_ventana"] = "%d..%d" % (frames[0][0], frames[-1][0])
    if batch:
        de, a, n, mip, big, tri, spr, lin, oth = batch
        span = a - de
        if span > 0 and n:
            out["lotes_por_fotograma"] = n / span
            out["lotes_con_mipmap_pct"] = 100.0 * mip / n
            out["lotes_grandes_por_fotograma"] = big / span
            out["triangulos_por_fotograma"] = tri / span
            out["sprites_por_fotograma"] = spr / span
            out["lineas_y_otros_por_fotograma"] = (lin + oth) / span
            out["lotes_ventana"] = "%d..%d" % (de, a)
    for name, rows in queue.items():
        if rows:
            out["cola_%s_MB_por_fotograma" % name] = sum(r[0] for r in rows) / len(rows)
            out["cola_%s_MB_prestados_por_fotograma" % name] = sum(r[1] for r in rows) / len(rows)
            out["cola_%s_mensajes_por_fotograma" % name] = sum(r[2] for r in rows) / len(rows)
            out["cola_%s_lineas" % name] = len(rows)
    return out


KEYS = ["prims_por_fotograma", "prims_ventana", "lotes_por_fotograma", "lotes_con_mipmap_pct", "lotes_grandes_por_fotograma", "triangulos_por_fotograma",
        "sprites_por_fotograma", "lineas_y_otros_por_fotograma", "lotes_ventana", "cola_render_MB_por_fotograma", "cola_render_MB_prestados_por_fotograma",
        "cola_render_mensajes_por_fotograma", "cola_render_lineas", "cola_vu_MB_por_fotograma", "cola_vu_MB_prestados_por_fotograma",
        "cola_vu_mensajes_por_fotograma", "cola_vu_lineas"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("log")
    ap.add_argument("--from-frame", type=int, default=0)
    ap.add_argument("--to-frame", type=int, default=10 ** 12)
    a = ap.parse_args(argv)
    with open(a.log, encoding="utf-8", errors="replace") as fh:
        res = analyse(fh, a.from_frame, a.to_frame)
    if not res:
        print("sin lineas [frame], [batch-dump] ni [queue] en el rango", file=sys.stderr)
        return 1
    for k in KEYS:
        v = res.get(k)
        print("%s = %s" % (k, "n/d" if v is None else ("%.3f" % v if isinstance(v, float) else v)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
