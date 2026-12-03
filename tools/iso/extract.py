#!/usr/bin/env python3
"""Extrae archivos de la imagen a extracted/ y genera/verifica config/manifest.sha256 (solo hashes).

Uso:
  python tools/iso/extract.py [--iso RUTA] [--all] [--update]

Orden de trabajo (nada se escribe en extracted/ hasta que todo lo anterior pasó):
  1. Hashea TODOS los archivos de la imagen (sha256).
  2. Comprueba el ejecutable principal contra config/reference.json y el resultado contra el manifiesto.
  3. Recién entonces copia a extracted/, verificando de nuevo el hash de cada archivo copiado.

- Por defecto copia solo los archivos de hasta --max-mb (64 MB): el ELF, los IRX, SYSTEM.CNF, etc.
  Los archivos grandes (AFSDATA.AFS, videos) se hashean sin copiarse; el juego los lee de la imagen. --all los copia.
- El manifiesto (formato de `sha256sum`) lista TODOS los archivos. Si existe, debe coincidir exactamente.
  Si no existe, hay que crearlo a propósito con --update (así una ruta mal escrita no pasa por válida).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from iso9660 import Iso  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def find_iso(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    found = sorted((ROOT / "iso").glob("*.iso"))
    if len(found) != 1:
        sys.exit(f"Indicá la imagen con --iso (en iso/ hay {len(found)} archivos .iso).")
    return found[0]


def safe_target(out: Path, rel: str) -> Path:
    """Destino dentro de `out`. Rechaza '..', rutas absolutas, '\\' y ':' (en Windows ':' crea flujos de datos alternos)."""
    if not rel or rel.startswith("/") or "\\" in rel or ":" in rel or ".." in rel.split("/"):
        raise ValueError(f"ruta sospechosa en la imagen, no se extrae: {rel!r}")
    target = (out / rel).resolve()
    if out.resolve() not in target.parents:
        raise ValueError(f"ruta fuera de la carpeta de salida: {rel!r}")
    return target


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--iso")
    ap.add_argument("--out", default=str(ROOT / "extracted"))
    ap.add_argument("--manifest", default=str(ROOT / "config" / "manifest.sha256"))
    ap.add_argument("--reference", default=str(ROOT / "config" / "reference.json"))
    ap.add_argument("--all", action="store_true", help="copiar también los archivos grandes")
    ap.add_argument("--max-mb", type=int, default=64)
    ap.add_argument("--update", action="store_true", help="crear o reescribir el manifiesto")
    args = ap.parse_args(argv)

    out, manifest_path = Path(args.out), Path(args.manifest)
    ref = json.loads(Path(args.reference).read_text(encoding="utf-8"))
    limit = args.max_mb * 1024 * 1024
    hashes: dict[str, str] = {}

    with Iso(find_iso(args.iso)) as iso:
        if iso.volume_id != ref["volume_id"]:
            print(f"ERROR: volumen {iso.volume_id!r}, esperado {ref['volume_id']!r}. No es el disco correcto.", file=sys.stderr)
            return 1
        entries = list(iso.files())

        # 1) hashear todo
        for e in entries:
            h = hashlib.sha256()
            for chunk in iso.read_chunks(e):
                h.update(chunk)
            hashes[e.path] = h.hexdigest()
            print(f"  hasheado {e.path} ({e.size} B)")

        # 2) comprobaciones antes de escribir nada
        boot, want = ref["boot_file"], ref["boot_file_sha256"]["value"]
        if hashes.get(boot) != want:
            print(f"ERROR: sha256 de {boot} = {hashes.get(boot)}, esperado {want}. No se extrajo nada.", file=sys.stderr)
            return 1
        print(f"OK: {boot} coincide con la referencia.")

        text = "".join(f"{hashes[e.path]}  {e.path}\n" for e in entries)
        if args.update:
            manifest_path.parent.mkdir(parents=True, exist_ok=True)
            with open(manifest_path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
            print(f"Manifiesto escrito: {manifest_path} ({len(entries)} archivos).")
        elif not manifest_path.exists():
            print(f"ERROR: no existe el manifiesto {manifest_path}. Si es la primera vez, creálo a propósito con --update.", file=sys.stderr)
            return 1
        elif manifest_path.read_text(encoding="utf-8") != text:
            print(f"ERROR: el resultado difiere de {manifest_path}. No se extrajo nada. Usá --update solo si el cambio es intencional.", file=sys.stderr)
            return 1
        else:
            print(f"OK: el manifiesto {manifest_path.name} coincide ({len(entries)} archivos).")

        # 3) copiar, verificando cada archivo
        try:
            targets = {e.path: safe_target(out, e.path) for e in entries if args.all or e.size <= limit}
        except ValueError as err:
            print(f"ERROR: {err}", file=sys.stderr)
            return 1
        for e in entries:
            if e.path not in targets:
                continue
            target = targets[e.path]
            target.parent.mkdir(parents=True, exist_ok=True)
            h = hashlib.sha256()
            with open(target, "wb") as fh:
                for chunk in iso.read_chunks(e):
                    h.update(chunk)
                    fh.write(chunk)
            if h.hexdigest() != hashes[e.path]:
                target.unlink(missing_ok=True)
                print(f"ERROR: {e.path} cambió entre las dos lecturas de la imagen.", file=sys.stderr)
                return 1
            print(f"  copiado  {e.path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
