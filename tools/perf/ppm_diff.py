#!/usr/bin/env python3
"""Cuanto cambia la imagen entre dos carpetas de capturas .ppm (P6) con los mismos nombres (F-0086, perfil rapido no exacto).

Por cada par de capturas mide: fraccion de bytes distintos, diferencia absoluta media por canal (0-255) y fraccion de bytes que
difieren en mas de un umbral (por defecto 16). Resume con la media, el maximo y la lista de las N capturas que mas cambian.
Solo lee las carpetas que se le dan; no escribe nada. Uso:
  python -I tools/perf/ppm_diff.py <carpeta-referencia> <carpeta-nueva> [--threshold 16] [--top 5] [--step 1]
"""
import argparse
import os
import sys


def read_ppm(path):
    """(ancho, alto, bytes de pixeles) de un P6 de 8 bits; ValueError si el formato no es ese."""
    with open(path, "rb") as f:
        data = f.read()
    pos = 0
    fields = []
    while len(fields) < 4:
        while pos < len(data) and data[pos:pos + 1].isspace():
            pos += 1
        if pos < len(data) and data[pos:pos + 1] == b"#":
            while pos < len(data) and data[pos:pos + 1] != b"\n":
                pos += 1
            continue
        start = pos
        while pos < len(data) and not data[pos:pos + 1].isspace():
            pos += 1
        if start == pos:
            raise ValueError("ppm truncado: " + path)
        fields.append(data[start:pos])
    pos += 1  # un solo espacio tras el maxval
    if fields[0] != b"P6" or int(fields[3]) != 255:
        raise ValueError("solo P6 de 8 bits: " + path)
    w, h = int(fields[1]), int(fields[2])
    pixels = data[pos:pos + w * h * 3]
    if len(pixels) != w * h * 3:
        raise ValueError("ppm con menos bytes de los que dice: " + path)
    return w, h, pixels


def compare(a, b, threshold=16):
    """(fraccion de bytes distintos, diferencia absoluta media, fraccion de bytes con diferencia > threshold) entre dos bytes iguales en largo."""
    if len(a) != len(b):
        raise ValueError("las imagenes tienen distinto tamano")
    n = len(a)
    if n == 0:
        return 0.0, 0.0, 0.0
    different = total = over = 0
    for x, y in zip(a, b):
        d = x - y if x >= y else y - x
        if d:
            different += 1
            total += d
            if d > threshold:
                over += 1
    return different / n, total / n, over / n


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("reference")
    ap.add_argument("candidate")
    ap.add_argument("--threshold", type=int, default=16)
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--step", type=int, default=1, help="mira una de cada N capturas (las imagenes pesan; Python puro es lento)")
    args = ap.parse_args(argv)
    names = sorted(n for n in os.listdir(args.reference) if n.endswith(".ppm") and os.path.exists(os.path.join(args.candidate, n)))[:: max(1, args.step)]
    if not names:
        print("ninguna captura en comun", file=sys.stderr)
        return 2
    rows = []
    for n in names:
        w1, h1, p1 = read_ppm(os.path.join(args.reference, n))
        w2, h2, p2 = read_ppm(os.path.join(args.candidate, n))
        if (w1, h1) != (w2, h2):
            print("tamano distinto en " + n, file=sys.stderr)
            return 2
        rows.append((n,) + compare(p1, p2, args.threshold))
    k = len(rows)
    print("capturas comparadas %d (umbral %d)" % (k, args.threshold))
    print("bytes distintos: media %.4f, maximo %.4f" % (sum(r[1] for r in rows) / k, max(r[1] for r in rows)))
    print("diferencia absoluta media por canal (0-255): media %.3f, maximo %.3f" % (sum(r[2] for r in rows) / k, max(r[2] for r in rows)))
    print("bytes con diferencia > %d: media %.4f, maximo %.4f" % (args.threshold, sum(r[3] for r in rows) / k, max(r[3] for r in rows)))
    print("las %d capturas que mas cambian (por diferencia media):" % min(args.top, k))
    for r in sorted(rows, key=lambda r: -r[2])[: args.top]:
        print("  %s distintos %.4f dif_media %.3f sobre_umbral %.4f" % r)
    return 0


if __name__ == "__main__":
    sys.exit(main())
