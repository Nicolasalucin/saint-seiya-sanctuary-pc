#!/usr/bin/env python3
"""Baja Dear ImGui (MIT) en una version FIJA a build/deps/imgui y comprueba su SHA-256.

No se versiona el codigo de ImGui: el launcher lo toma de build/deps/ (ignorado por git). Si el hash no coincide, el script falla
y no deja nada a medias (se extrae en una carpeta temporal y se mueve al final).

Uso:  python tools/launcher/fetch_imgui.py [--dest build/deps]
"""
from __future__ import annotations

import argparse
import hashlib
import io
import shutil
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

VERSION = "v1.91.9b"
URL = f"https://github.com/ocornut/imgui/archive/refs/tags/{VERSION}.zip"
# SHA-256 del .zip de esa etiqueta, anotado la primera vez que se bajo (confianza en el primer uso, TOFU): lo que protege es que una
# bajada posterior de otro contenido falle. Si cambia a proposito, se corrige aca con la fuente.
SHA256 = "fd37507c8476a6d14cc7c4b352401f31bcbd0f0d995d35390811e968c466f46e"
NEEDED = ["imgui.h", "imgui.cpp", "imgui_draw.cpp", "imgui_tables.cpp", "imgui_widgets.cpp", "imgui_internal.h", "imconfig.h",
          "imstb_rectpack.h", "imstb_textedit.h", "imstb_truetype.h",
          "backends/imgui_impl_sdl2.h", "backends/imgui_impl_sdl2.cpp",
          "backends/imgui_impl_sdlrenderer2.h", "backends/imgui_impl_sdlrenderer2.cpp", "LICENSE.txt"]


def check_sha(data: bytes, expected: str) -> None:
    got = hashlib.sha256(data).hexdigest()
    if got != expected:
        raise ValueError(f"SHA-256 distinto: esperado {expected}, recibido {got}")


def extract_needed(data: bytes, dest: Path) -> int:
    """Extrae solo los archivos de NEEDED (sin la carpeta raiz del zip) a `dest`. Devuelve cuantos."""
    count = 0
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = {n.split("/", 1)[1]: n for n in z.namelist() if "/" in n and not n.endswith("/")}
        for rel in NEEDED:
            if rel not in names:
                raise ValueError(f"falta {rel} en el zip")
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(z.read(names[rel]))
            count += 1
    return count


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dest", default="build/deps")
    ap.add_argument("--print-sha", action="store_true", help="solo bajar e imprimir el SHA-256 (para anotarlo la primera vez)")
    args = ap.parse_args(argv)
    final = Path(args.dest) / "imgui"
    if (final / "imgui.h").is_file() and not args.print_sha:
        print(f"ya esta: {final}")
        return 0
    print(f"bajando {URL}")
    with urllib.request.urlopen(URL, timeout=60) as r:
        data = r.read()
    if args.print_sha:
        print(hashlib.sha256(data).hexdigest())
        return 0
    try:
        check_sha(data, SHA256)
        with tempfile.TemporaryDirectory(dir=Path(args.dest).parent if Path(args.dest).parent.exists() else None) as tmp:
            n = extract_needed(data, Path(tmp) / "imgui")
            Path(args.dest).mkdir(parents=True, exist_ok=True)
            if final.exists():
                shutil.rmtree(final)
            shutil.move(str(Path(tmp) / "imgui"), str(final))
    except (ValueError, OSError, zipfile.BadZipFile) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"ImGui {VERSION}: {n} archivos en {final}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
