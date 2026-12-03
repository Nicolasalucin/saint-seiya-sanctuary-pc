#!/usr/bin/env python3
"""Inventario de solo lectura de la imagen: ELF, módulos IOP, IOPRP, AFS y video SFD.

Uso:  python tools/re/inventory.py [--iso RUTA] [--out build/inventory.json]

Lee directamente de la imagen (no necesita extracted/). El JSON de salida contiene nombres internos de archivos del
juego, por eso va a build/ (ignorado por git). Lo que se versiona es el resumen en docs/re/INVENTORY.md.
Todo lo que no se pudo medir queda como null; no se rellena con suposiciones.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "iso"))
from iso9660 import Iso, SECTOR  # noqa: E402

SHT_IOPMOD = 0x70000080


def find_iso(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    found = sorted((ROOT / "iso").glob("*.iso"))
    if len(found) != 1:
        sys.exit(f"Indicá la imagen con --iso (en iso/ hay {len(found)} archivos .iso).")
    return found[0]


# ---------------------------------------------------------------- ELF
def elf_sections(b: bytes) -> list[dict]:
    e_shoff = struct.unpack_from("<I", b, 32)[0]
    shentsize, shnum, shstrndx = struct.unpack_from("<HHH", b, 46)
    if not e_shoff or not shnum:
        return []
    raw = [struct.unpack_from("<10I", b, e_shoff + i * shentsize) for i in range(shnum)]
    stroff = raw[shstrndx][4]
    out = []
    for name, typ, flags, addr, off, size, *_ in raw:
        end = b.index(b"\0", stroff + name)
        out.append({"name": b[stroff + name : end].decode("latin-1"), "type": typ, "addr": addr, "offset": off, "size": size})
    return out


def analyze_elf(b: bytes) -> dict:
    entry, phoff = struct.unpack_from("<II", b, 24)
    flags = struct.unpack_from("<I", b, 36)[0]
    phentsize, phnum = struct.unpack_from("<HH", b, 42)
    phdrs = []
    for i in range(phnum):
        t, off, va, pa, fsz, msz, fl, al = struct.unpack_from("<8I", b, phoff + i * phentsize)
        phdrs.append({"type": t, "offset": off, "vaddr": va, "filesz": fsz, "memsz": msz, "flags": fl})
    secs = elf_sections(b)
    comment = next((s for s in secs if s["name"] == ".comment"), None)
    comment_text = b[comment["offset"] : comment["offset"] + comment["size"]].decode("latin-1", "replace") if comment else None
    # Palabras del primer segmento de carga que decodifican como cada tipo de instrucción.
    # Es una COTA SUPERIOR: el segmento mezcla código y datos y no hay secciones que los separen.
    load = next(p for p in phdrs if p["type"] == 1 and p["filesz"])
    seg = b[load["offset"] : load["offset"] + load["filesz"]]
    words = [w for (w,) in struct.iter_unpack("<I", seg[: len(seg) // 4 * 4])]
    counts = collections.Counter()
    for w in words:
        op = w >> 26
        if w == 0x03E00008:
            counts["jr_ra"] += 1
        if (w & 0xFC00003F) == 0x0000000C:  # SYSCALL con cualquier código de 20 bits
            counts["syscall"] += 1
        if (w >> 16) == 0x27BD and (w & 0x8000):
            counts["addiu_sp_negativo"] += 1
        counts[{0x11: "cop1_fpu", 0x12: "cop2_vu0_macro", 0x1C: "mmi", 0x1E: "lq", 0x1F: "sq"}.get(op, "otros")] += 1
    counts.pop("otros", None)
    return {
        "sha256": hashlib.sha256(b).hexdigest(),
        "size": len(b),
        "entry": entry,
        "flags": flags,
        "program_headers": phdrs,
        "sections": secs,
        "has_symbols": any(s["name"] == ".symtab" and s["size"] for s in secs),
        "comment": comment_text,
        "word_counts_upper_bound": dict(counts),
    }


def strings(b: bytes, minlen: int = 5) -> list[str]:
    return [m.group().decode("latin-1") for m in re.finditer(rb"[ -~]{%d,}" % minlen, b)]


def ordered_paths(b: bytes, rx: re.Pattern, minlen: int = 5) -> list[tuple[int, str]]:
    """Rutas de archivo (según `rx` y con '\\' o '/') en el orden en que aparecen en el ELF, con su offset de archivo."""
    out = []
    for m in re.finditer(rb"[ -~]{%d,}" % minlen, b):
        s = m.group().decode("latin-1")
        if rx.fullmatch(s) and ("\\" in s or "/" in s):
            out.append((m.start(), s))
    return out


# ---------------------------------------------------------------- IRX / IOPRP
def analyze_irx(b: bytes) -> dict:
    if b[:4] != b"\x7fELF":
        return {"error": "no es ELF"}
    for s in elf_sections(b):
        if s["type"] == SHT_IOPMOD:
            blob = b[s["offset"] : s["offset"] + s["size"]]
            # struct: moduleinfo, entry, gp, text_size, data_size, bss_size (6 x u32), version u16, nombre
            version = struct.unpack_from("<H", blob, 24)[0]
            name = blob[26:].split(b"\0")[0].decode("latin-1")
            # "version" = mayor.menor en decimal (0x0301 -> "3.1"); "version_raw" conserva el valor sin interpretar.
            return {"module": name, "version": f"{version >> 8}.{version & 0xFF}", "version_raw": f"0x{version:04x}"}
    return {"module": None, "version": None}


def analyze_romdir(b: bytes) -> list[dict]:
    """Formato ROMDIR de IOPRP: entradas de 16 B (nombre[10], extinfo u16, tamaño u32) hasta una entrada vacía."""
    out, i = [], 0
    while i + 16 <= len(b):
        name = b[i : i + 10].split(b"\0")[0]
        if not name:
            break
        out.append({"name": name.decode("latin-1"), "size": struct.unpack_from("<I", b, i + 12)[0]})
        i += 16
    return out


# ---------------------------------------------------------------- AFS
def analyze_afs(iso: Iso, entry) -> dict:
    base = entry.lba * SECTOR
    head = iso.read(base, 8)
    if head[:4] != b"AFS\x00":
        return {"error": "sin firma AFS"}
    count = struct.unpack_from("<I", head, 4)[0]
    toc = iso.read(base + 8, count * 8 + 8)
    items = [struct.unpack_from("<II", toc, i * 8) for i in range(count)]
    nt_off, nt_size = struct.unpack_from("<II", toc, count * 8)
    names: list[str] | None = None
    if nt_off and nt_size == count * 48 and nt_off + nt_size <= entry.size:
        nt = iso.read(base + nt_off, nt_size)
        names = [nt[i * 48 : i * 48 + 32].split(b"\0")[0].decode("latin-1") for i in range(count)]
    in_range = all(o + s <= entry.size for o, s in items)
    dup_counts = collections.Counter(n.lower() for n in names) if names else collections.Counter()
    duplicated = {n: c for n, c in dup_counts.items() if c > 1}
    magic = collections.Counter()
    ext = collections.Counter()
    cross: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for i, (o, s) in enumerate(items):
        key = None
        if s >= 4:
            m = iso.read(base + o, 4)
            key = m.hex() + (" " + m.decode("ascii") if all(32 <= c < 127 for c in m) else "")
            magic[key] += 1
        if names:
            e = names[i].rsplit(".", 1)[-1].upper() if "." in names[i] else "(sin extensión)"
            ext[e] += 1
            if key:
                cross[e][key] += 1
    sizes = sorted(s for _, s in items)
    mid = len(sizes) // 2
    median = sizes[mid] if len(sizes) % 2 else (sizes[mid - 1] + sizes[mid]) / 2
    return {
        "entries": count,
        "all_entries_inside_file": in_range,
        "has_name_table": names is not None,
        "name_table_offset": nt_off,
        "name_table_size": nt_size,
        "duplicate_names": len(duplicated),
        "duplicate_name_entries": sum(duplicated.values()),
        "toc_end": 8 + count * 8 + 8,
        "first_data_offset": min((o for o, s in items if s), default=None),
        "size_min": sizes[0], "size_median": median, "size_max": sizes[-1],
        "empty_entries": sum(1 for _, s in items if s == 0),
        "magic_top": magic.most_common(30),
        "extensions": ext.most_common(),
        "magic_by_extension": {e: c.most_common() for e, c in cross.items()},  # completo, sin truncar
        "names": names,
    }


# ---------------------------------------------------------------- SFD
def analyze_sfd(iso: Iso, entry) -> dict:
    head = iso.read(entry.lba * SECTOR, min(entry.size, 8 * 1024 * 1024))
    out = {"size": entry.size, "starts_with_pack_header": head[:4] == b"\x00\x00\x01\xba",
           "sequence_headers_in_first_8mb": head.count(b"\x00\x00\x01\xb3")}
    i = head.find(b"\x00\x00\x01\xb3")
    if i >= 0:
        b0, b1, b2, b3 = head[i + 4 : i + 8]
        out.update({"width": (b0 << 4) | (b1 >> 4), "height": ((b1 & 0xF) << 8) | b2,
                    "aspect_code": b3 >> 4, "frame_rate_code": b3 & 0xF})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--iso")
    ap.add_argument("--out", default=str(ROOT / "build" / "inventory.json"))
    args = ap.parse_args()

    result: dict = {}
    with Iso(find_iso(args.iso)) as iso:
        files = {e.path: e for e in iso.files()}
        result["volume_id"] = iso.volume_id
        result["files"] = [{"path": p, "size": e.size} for p, e in files.items()]
        result["system_cnf"] = iso.read_all(files["SYSTEM.CNF"]).decode("latin-1")

        elf = iso.read_all(files["SLES_532.01"])
        result["elf"] = analyze_elf(elf)

        strs = strings(elf)
        result["elf"]["version_strings"] = sorted({s[:90] for s in strs if re.search(r"Ver[. ]|Version|Build:", s)})[:80]
        # Marcadores buscados como texto en el ELF (cuenta de cadenas que coinciden, no de referencias en el código).
        marker_patterns = {
            "loadexec_o_sifload": r"(?i)loadexec|sifloadmodule|sifloadelf|sifexecpro|loadelf",
            "gcc2096": r"GCC2096",
        }
        for fn in ("mwPlyCreateSofdec", "mwPlySfdInit", "sceCdSearchFile", "dvCiOpen", "htCiOpen", "htCiGetFileSize"):
            marker_patterns["fn:" + fn] = re.escape(fn)
        result["elf_markers"] = {
            label: {"strings_matching": sum(1 for s in strs if re.search(p, s)),
                    "distinct": sorted({s[:90] for s in strs if re.search(p, s)})[:12]}
            for label, p in marker_patterns.items()
        }
        path_regex = r"[A-Za-z0-9_\-\\/.]+\.[A-Za-z0-9]{2,4}"  # cadena completa; además debe contener "\" o "/"
        result["elf_paths_regex"] = path_regex + "  (y contener '\\' o '/'; cadenas de >= 5 caracteres)"
        paths = [s for s in strs if re.fullmatch(path_regex, s) and ("\\" in s or "/" in s)]
        result["elf_paths"] = {
            "count": len(paths), "unique": len(set(paths)),
            "extensions": collections.Counter(p.rsplit(".", 1)[-1].upper() for p in set(paths)).most_common(),
            "top_dirs": collections.Counter(re.split(r"[\\/]", p)[0].upper() for p in set(paths)).most_common(25),
            "cdrom_modules": sorted({s for s in strs if s.lower().startswith("cdrom0:")}),
            "list": sorted(set(paths)),
        }

        mods = {}
        for p, e in files.items():
            if p.startswith("MODULES/") and p.upper().endswith(".IRX"):
                mods[p] = {"size": e.size, **analyze_irx(iso.read_all(e))}
        result["irx"] = mods
        result["ioprp"] = analyze_romdir(iso.read_all(files["MODULES/IOPRP280.IMG"]))

        afs = analyze_afs(iso, files["DATA/AFSDATA.AFS"])
        names = afs.get("names")
        if names:
            lower = {n.lower() for n in names}
            base = {re.split(r"[\\/]", p)[-1].lower() for p in result["elf_paths"]["list"]}
            afs["elf_path_basenames_found_in_afs"] = len(base & lower)
            afs["elf_path_basenames_total"] = len(base)
            afs["elf_path_basenames_missing_in_afs"] = sorted(base - lower)  # solo en el JSON (build/)
            # Cruce por ENTRADA (no por nombre distinto): cuántas entradas del AFS tienen un nombre que el ELF menciona.
            afs["entries_whose_name_is_in_elf_paths"] = sum(1 for n in names if n.lower() in base)
            # ¿El ORDEN de las rutas dentro del ELF coincide con el orden (índice) de la tabla de nombres del AFS?
            op = ordered_paths(elf, re.compile(path_regex))
            in_afs = [(o, re.split(r"[\\/]", s)[-1].lower()) for o, s in op if re.split(r"[\\/]", s)[-1].lower() in lower]
            first_diff = next((i for i, ((o, b), nm) in enumerate(zip(in_afs, names)) if b != nm.lower()), None)
            afs["elf_path_order"] = {
                "ordered_paths_in_elf": len(op),
                "of_which_name_in_afs": len(in_afs),
                "compared_positions": min(len(in_afs), len(names)),
                "positions_equal": sum(1 for (o, b), nm in zip(in_afs, names) if b == nm.lower()),
                "first_difference_index": first_diff,
                "elf_offset_first": op[0][0] if op else None,
                "elf_offset_last": op[-1][0] if op else None,
            }
        result["afs"] = afs
        result["sfd"] = analyze_sfd(iso, files["DATA/GX_JP.SFD"])
        result["adxcache_dir"] = iso.read_all(files["DATA/ADXCACHE.DIR"]).decode("latin-1")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
    print(f"Escrito {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
