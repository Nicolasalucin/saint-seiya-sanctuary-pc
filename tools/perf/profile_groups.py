"""Agrupa por categoria un perfil por muestreo de ps2run (PS2_PROFILE / PS2_PROFILE_VU / PS2_PROFILE_DRAW, host/profile_win.cpp).

El archivo trae, entre otras, la seccion
  # functions of ps2run.exe with the system library time they caused added in
con lineas "<pct>%  <muestras>  <funcion>" (la espera en ntdll queda sumada a la funcion de ps2run.exe que la causo).
Por defecto se usa esa seccion; --section elige otra por el comienzo de su titulo.
La primera linea dice el total: "# <N> samples of the <hilo> thread ...".

Las secciones solo listan las funciones con mas muestras, asi que cada categoria es una COTA INFERIOR; la fila
"(no listado)" es el total menos lo listado. Cada funcion cae en la primera categoria cuyo patron coincide (orden de CATEGORIES).

Uso:  python tools/perf/profile_groups.py <perfil.txt> [--section "<titulo>"] [--show N]
--show N imprime ademas las N funciones mas pesadas de cada categoria.
Sale con 1 si no encuentra el total, o si el titulo pedido no coincide con exactamente una seccion (un prefijo que coincide
con dos, p. ej. "where", juntaria secciones distintas).
"""
import argparse
import re
import sys

CATEGORIES = [
    ("espera (queue::wait)", r"ps2::gs::queue::wait\b"),
    ("programas VU1 compilados", r"\bgen::vu1_"),
    ("programas VU0 compilados", r"\bgen::vu0_"),
    ("EFU", r"efu"),
    ("codigo del juego (gen::unit)", r"\bgen::unit_"),
    ("IOP", r"\bps2::iop::"),
    ("VIF", r"\bps2::vif::"),
    ("VU (interprete y ayudantes)", r"\bps2::vu::|\bvuops::"),
    ("GS: cola y GIF", r"\bps2::gs::queue::|\bps2::gif::"),
    ("GS / GPU (resto)", r"\bps2::gs::"),
    ("DMAC", r"\bps2::dmac::"),
    ("FPU del EE", r"\bps2::fp::"),
    ("kernel / eventos del EE", r"\bps2::kernel::|\bps2::\(anonymous namespace\)::|\bps2::dispatch\b"),
]
DEFAULT_SECTION = "functions of ps2run.exe with the system library time they caused added in"
LINE = re.compile(r"^\s*([0-9.]+)%\s+(\d+)\s+(.+?)\s*$")
TOTAL = re.compile(r"^#\s*(\d+)\s+samples of the (\S+) thread")


def parse(lines, section):
    """found = how many section titles start with `section` (the caller asks for exactly one)."""
    total, thread, rows, inside, found = None, None, [], False, 0
    for line in lines:
        m = TOTAL.match(line)
        if m and total is None:
            total, thread = int(m.group(1)), m.group(2)
            continue
        if line.startswith("#"):
            inside = line.lstrip("# ").startswith(section)
            found += inside
            continue
        if inside:
            m = LINE.match(line)
            if m:
                rows.append((int(m.group(2)), m.group(3)))
    return total, thread, rows, found


def group(rows):
    out = {name: [] for name, _ in CATEGORIES}
    out["otros"] = []
    for n, fn in rows:
        for name, pat in CATEGORIES:
            if re.search(pat, fn):
                out[name].append((n, fn))
                break
        else:
            out["otros"].append((n, fn))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("profile")
    ap.add_argument("--section", default=DEFAULT_SECTION)
    ap.add_argument("--show", type=int, default=0)
    a = ap.parse_args(argv)
    with open(a.profile, encoding="utf-8", errors="replace") as f:
        total, thread, rows, found = parse(f.read().splitlines(), a.section)
    if total is None:
        print("no encuentro la linea '# <N> samples of the <hilo> thread'", file=sys.stderr)
        return 1
    if found != 1:
        what = "no encuentro la seccion" if not found else f"{found} secciones empiezan con"
        print(f"{what} '{a.section}': hace falta un titulo que coincida con una sola", file=sys.stderr)
        return 1
    groups = group(rows)
    listed = sum(n for n, _ in rows)
    print(f"hilo {thread}, {total} muestras, {len(rows)} funciones listadas con {listed} muestras")
    order = sorted(groups.items(), key=lambda kv: -sum(n for n, _ in kv[1]))
    for name, items in order:
        s = sum(n for n, _ in items)
        if not s:
            continue
        print(f"{name:32s} {s:7d}  {100.0 * s / total:5.1f} %")
        for n, fn in sorted(items, reverse=True)[: a.show]:
            print(f"    {n:7d}  {100.0 * n / total:5.1f} %  {fn[:110]}")
    rest = total - listed
    print(f"{'(no listado)':32s} {rest:7d}  {100.0 * rest / total:5.1f} %")
    return 0


if __name__ == "__main__":
    sys.exit(main())
