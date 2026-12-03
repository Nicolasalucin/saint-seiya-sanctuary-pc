#!/usr/bin/env python3
"""Edita un .png RGBA de 8 bits sin entrelazar (los que vuelca --dump-textures) sin librerias externas.

Es una ayuda para probar el reemplazo de texturas (F-0099), no un reescalador: para mejorar texturas de verdad usa Upscayl o chaiNNer.
  tint   <entrada> <salida>        invierte los canales de color (para ver que el reemplazo se nota)
  scale  <entrada> <salida> <N>    agranda N veces repitiendo pixeles (comprueba que se aceptan texturas 2x/4x/8x)
"""
import struct
import sys
import zlib


def read_png(path):
    d = open(path, "rb").read()
    assert d[:8] == b"\x89PNG\r\n\x1a\n", "no es un PNG"
    pos, idat, hdr = 8, b"", None
    while pos < len(d):
        n, kind = struct.unpack(">I4s", d[pos:pos + 8])
        body = d[pos + 8:pos + 8 + n]
        if kind == b"IHDR":
            hdr = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            idat += body
        pos += 12 + n
    w, h, depth, ctype, _, _, interlace = hdr
    if (depth, ctype, interlace) != (8, 6, 0):
        raise SystemExit("solo RGBA de 8 bits sin entrelazar (profundidad %d, tipo %d, entrelazado %d)" % (depth, ctype, interlace))
    raw = zlib.decompress(idat)
    stride = w * 4
    rows, prev = [], bytearray(stride)
    for y in range(h):
        f = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            a = line[i - 4] if i >= 4 else 0
            b = prev[i]
            c = prev[i - 4] if i >= 4 else 0
            if f == 1: line[i] = (line[i] + a) & 255
            elif f == 2: line[i] = (line[i] + b) & 255
            elif f == 3: line[i] = (line[i] + ((a + b) >> 1)) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(line)
        prev = line
    return w, h, rows


def write_png(path, w, h, rows):
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + bytes(r) for r in rows)
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def main(argv):
    if len(argv) >= 4 and argv[1] == "tint":
        w, h, rows = read_png(argv[2])
        out = []
        for r in rows:
            r = bytearray(r)
            for i in range(0, len(r), 4):
                r[i], r[i + 1], r[i + 2] = 255 - r[i], 255 - r[i + 1], 255 - r[i + 2]
            out.append(r)
        write_png(argv[3], w, h, out)
    elif len(argv) >= 5 and argv[1] == "scale":
        n = int(argv[4])
        w, h, rows = read_png(argv[2])
        out = []
        for r in rows:
            big = bytearray()
            for i in range(0, len(r), 4):
                big += bytes(r[i:i + 4]) * n
            out += [big] * n
        write_png(argv[3], w * n, h * n, out)
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
