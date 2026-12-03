#!/usr/bin/env python3
"""Junta varias capturas .ppm (P6) de una corrida en UNA hoja de contactos .png, reducida, para revisarlas de un vistazo.

Uso:  python tools/run/contact_sheet.py <carpeta-de-shots> <salida.png> [--frames 300 600 900 ...] [--cols 4] [--shrink 4]
Sin --frames usa todas las capturas de la carpeta, en orden. Cada celda es la captura reducida por muestreo (cada --shrink píxeles), separadas por 2 píxeles de gris oscuro. Las celdas NO llevan
texto ni número: el orden es de izquierda a derecha y de arriba abajo, igual que la lista de fotogramas que imprime la herramienta. Las capturas y la hoja son del juego: NO se versionan (.ppm está en .gitignore; guardar la hoja fuera del repo).
Solo usa la biblioteca estándar.
"""
from __future__ import annotations

import argparse
import re
import struct
import sys
import zlib
from pathlib import Path


def read_ppm(path: Path) -> tuple[int, int, bytes]:
    """Lee un P6 de 8 bits. Tolera comentarios (# ...) y cualquier espaciado en la cabecera."""
    data = path.read_bytes()
    tokens: list[bytes] = []
    i = 0
    while len(tokens) < 4:
        while i < len(data) and data[i:i + 1].isspace():
            i += 1
        if i < len(data) and data[i:i + 1] == b"#":  # comentario hasta el fin de línea
            while i < len(data) and data[i:i + 1] != b"\n":
                i += 1
            continue
        j = i
        while j < len(data) and not data[j:j + 1].isspace():
            j += 1
        if j == i:
            raise ValueError(f"{path.name}: cabecera PPM incompleta")
        tokens.append(data[i:j])
        i = j
    i += 1  # un único byte de espacio separa la cabecera de los datos
    if tokens[0] != b"P6":
        raise ValueError(f"{path.name}: no es un P6")
    try:
        w, h, maxval = int(tokens[1]), int(tokens[2]), int(tokens[3])
    except ValueError as e:
        raise ValueError(f"{path.name}: cabecera PPM inválida") from e
    if w <= 0 or h <= 0 or maxval != 255:
        raise ValueError(f"{path.name}: solo se admiten P6 de 8 bits con tamaño positivo (recibí {w}x{h}, maxval {maxval})")
    pix = data[i:]
    if len(pix) != w * h * 3:
        raise ValueError(f"{path.name}: tamaño de datos inesperado ({len(pix)} B para {w}x{h})")
    return w, h, pix


def shrink(w: int, h: int, pix: bytes, k: int) -> tuple[int, int, bytes]:
    nw, nh = w // k, h // k
    rows = []
    for y in range(nh):
        row = pix[(y * k) * w * 3:(y * k + 1) * w * 3]
        rows.append(b"".join(row[(x * k) * 3:(x * k) * 3 + 3] for x in range(nw)))
    return nw, nh, b"".join(rows)


def write_png(path: Path, w: int, h: int, rgb: bytes) -> None:
    raw = b"".join(b"\x00" + rgb[y * w * 3:(y + 1) * w * 3] for y in range(h))

    def chunk(t: bytes, d: bytes) -> bytes:
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("shots")
    ap.add_argument("out")
    ap.add_argument("--frames", type=int, nargs="*")
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--shrink", type=int, default=4)
    args = ap.parse_args()

    if args.shrink < 1:
        print("--shrink debe ser >= 1", file=sys.stderr)
        return 2
    folder = Path(args.shots)
    files = {}
    for p in folder.glob("frame_*.ppm"):
        m = re.fullmatch(r"frame_(\d+)\.ppm", p.name)
        if m:  # los nombres que no son frame_<número>.ppm se ignoran
            n = int(m.group(1))
            if n in files:
                print(f"dos capturas para el fotograma {n}: {files[n].name} y {p.name}", file=sys.stderr)
                return 1
            files[n] = p
    if not files:
        print("no hay capturas frame_<número>.ppm en la carpeta", file=sys.stderr)
        return 1
    wanted = args.frames if args.frames else sorted(files)
    missing = [n for n in wanted if n not in files]
    if missing:
        print(f"faltan capturas: {missing}", file=sys.stderr)
        return 1

    cells = []
    try:
        for n in wanted:
            w, h, pix = read_ppm(files[n])
            if args.shrink > min(w, h):
                print(f"--shrink {args.shrink} es mayor que la captura ({w}x{h})", file=sys.stderr)
                return 2
            cells.append(shrink(w, h, pix, args.shrink))
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 1
    cw, ch = cells[0][0], cells[0][1]
    if any((w, h) != (cw, ch) for w, h, _ in cells):
        print("las capturas tienen tamaños distintos: no se pueden juntar en una hoja", file=sys.stderr)
        return 1
    cols = max(1, min(args.cols, len(cells)))
    rows = (len(cells) + cols - 1) // cols
    gap = 2
    W, H = cols * cw + (cols - 1) * gap, rows * ch + (rows - 1) * gap
    sheet = bytearray(b"\x40" * (W * H * 3))  # fondo gris oscuro
    for i, (w, h, pix) in enumerate(cells):
        ox, oy = (i % cols) * (cw + gap), (i // cols) * (ch + gap)
        for y in range(min(h, ch)):
            sheet[((oy + y) * W + ox) * 3:((oy + y) * W + ox + w) * 3] = pix[y * w * 3:(y + 1) * w * 3]
    try:
        write_png(Path(args.out), W, H, bytes(sheet))
    except OSError as e:
        print(f"no se pudo escribir {args.out}: {e}", file=sys.stderr)
        return 1
    print(f"{args.out}: {len(cells)} capturas, {cols} columnas x {rows} filas, celda {cw}x{ch}")
    print("orden (izquierda a derecha, arriba abajo):", " ".join(str(n) for n in wanted))
    return 0


if __name__ == "__main__":
    sys.exit(main())
