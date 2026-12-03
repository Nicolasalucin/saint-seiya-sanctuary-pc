#!/usr/bin/env python3
"""Verifica que una imagen de disco sea el volcado de referencia (tamaño, CRC32, MD5 y SHA-1).

Uso:  python tools/iso/verify.py [--iso RUTA] [--reference config/reference.json]
Sin --iso busca una única .iso en iso/. Sale con 0 si todo coincide y con 1 si algo difiere.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def find_iso(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    found = sorted((ROOT / "iso").glob("*.iso"))
    if len(found) != 1:
        sys.exit(f"Indicá la imagen con --iso (en iso/ hay {len(found)} archivos .iso).")
    return found[0]


def hash_image(path: Path) -> dict[str, str | int]:
    md5, sha1, crc, size = hashlib.md5(), hashlib.sha1(), 0, 0
    with open(path, "rb") as f:
        while chunk := f.read(1 << 24):
            md5.update(chunk)
            sha1.update(chunk)
            crc = zlib.crc32(chunk, crc)
            size += len(chunk)
    return {"size": size, "crc32": f"{crc & 0xFFFFFFFF:08x}", "md5": md5.hexdigest(), "sha1": sha1.hexdigest()}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--iso")
    ap.add_argument("--reference", default=str(ROOT / "config" / "reference.json"))
    args = ap.parse_args()

    ref = json.loads(Path(args.reference).read_text(encoding="utf-8"))["image"]
    iso = find_iso(args.iso)
    print(f"Imagen: {iso}")
    got = hash_image(iso)
    ok = True
    for key in ("size", "crc32", "md5", "sha1"):
        match = str(got[key]).lower() == str(ref[key]).lower()
        ok &= match
        print(f"  {key:6} {'OK  ' if match else 'DIFIERE'}  obtenido={got[key]}  esperado={ref[key]}")
    print("RESULTADO: " + ("la imagen coincide con la referencia." if ok else "la imagen NO coincide con la referencia."))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
