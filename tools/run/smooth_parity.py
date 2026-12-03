#!/usr/bin/env python3
"""Prueba de paridad 1x de --smooth-fps (F-0100): corre ps2run dos veces en ventana, nativo y `--fps 60 --smooth-fps`, y compara.

Uso:  python tools/run/smooth_parity.py [--root C:/ss-exp/ps2-native-recomp] [--bin <ps2run>] [--frames 1500] [--second "--fps 60 --smooth-fps"]
Necesita el juego preparado en <root>/games/saintseiya (disc/SLES_532.01 y disc.iso) y abre una ventana. Sale con 0 si pasa.
Exige: mismos ciclos del EE, mismo volcado de RAM (PS2_DUMP) y el mismo ritmo real que la consola (50 Hz). Los ciclos y la RAM solos NO
prueban la velocidad: `--fps 60` sin --smooth-fps los da iguales con el juego acelerado; por eso se mide el ritmo en el registro por cuadro.
Los volcados y registros van a una carpeta temporal (TEMP/TMP) que se borra al terminar: son datos del juego y no se versionan.
"""
from __future__ import annotations

import argparse
import filecmp
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

NATIVE_HZ = 50.0       # SLES-53201 es PAL
TOO_FAST = 1.015       # por encima de 50,75 f/s el juego va acelerado
TOO_SLOW = 0.97        # por debajo del 97 % de la corrida nativa, la opcion frena el juego
SKIP_FRAMES = 100      # el arranque no cuenta para el ritmo
PRESSES = ("300:start", "600:cross:8", "900:cross:8")


def parse_log(text: str) -> dict:
    """Lo que interesa del registro de una corrida. Lo que falte queda en None / False."""
    stop = re.search(r"^\[ee\] stopped after (\d+) frames, (\d+) cycles", text, re.M)
    dropped = re.search(r"^\[audio\] the device got .*?(\d+) samples dropped", text, re.M)
    return {
        "frames": int(stop.group(1)) if stop else None,
        "cycles": int(stop.group(2)) if stop else None,
        "dropped": int(dropped.group(1)) if dropped else None,
        "smooth_on": "[smooth] the game keeps its own clock" in text,
        "smooth_end": "[smooth] whole run" in text,
    }


def frame_rate(frame_log: str, skip: int = SKIP_FRAMES) -> float | None:
    """Fotogramas por segundo reales a partir de PS2_FRAME_LOG (columnas: frame wall_ms ...), sin los primeros `skip`."""
    walls = []
    for line in frame_log.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0].isdigit() and int(parts[0]) > skip:
            walls.append(float(parts[1]))
    total = sum(walls)
    return len(walls) / (total / 1000.0) if walls and total > 0 else None


def evaluate(native: dict, smooth: dict, ram_equal: bool, frames: int) -> list[str]:
    """Lista de fallos; vacia si pasa."""
    bad = []
    for name, r in (("nativo", native), ("smooth", smooth)):
        if r.get("returncode") != 0:
            bad.append(f"{name}: ps2run termino con codigo {r.get('returncode')}")
        if r.get("frames") != frames:
            bad.append(f"{name}: llego a {r.get('frames')} fotogramas, se pedian {frames}")
        if r.get("fps") is None:
            bad.append(f"{name}: sin registro por cuadro")
    if bad:
        return bad
    if native["cycles"] != smooth["cycles"]:
        bad.append(f"ciclos del EE distintos: nativo {native['cycles']}, smooth {smooth['cycles']}")
    if not ram_equal:
        bad.append("el volcado de RAM es distinto")
    if not smooth.get("smooth_on") or not smooth.get("smooth_end"):
        bad.append("la segunda corrida no activo --smooth-fps")
    if native.get("smooth_on"):
        bad.append("la corrida nativa activo --smooth-fps")
    if smooth["fps"] > NATIVE_HZ * TOO_FAST:
        bad.append(f"el juego va acelerado: {smooth['fps']:.2f} f/s (consola {NATIVE_HZ:g})")
    if smooth["fps"] < native["fps"] * TOO_SLOW:
        bad.append(f"el juego va mas lento que en nativo: {smooth['fps']:.2f} contra {native['fps']:.2f} f/s")
    if smooth.get("dropped"):
        bad.append(f"se descartaron {smooth['dropped']} muestras de audio")
    return bad


def resolve_binary(path: Path) -> Path:
    """SS_BIN suele venir sin extension (ss-run.sh); en Windows el archivo es ps2run.exe."""
    exe = path.with_name(path.name + ".exe")
    return exe if not path.is_file() and exe.is_file() else path


def run_once(binary: Path, root: Path, folder: Path, tag: str, frames: int, extra: list[str]) -> dict:
    game = root / "games" / "saintseiya"
    dump, flog, log = folder / f"{tag}.ram", folder / f"{tag}.frames", folder / f"{tag}.log"
    args = [str(binary), str(game / "disc" / "SLES_532.01"), "--disc", str(game / "disc.iso"), "--memcard", str(folder / f"{tag}.ps2"),
            "--frames", str(frames), "--window"]
    for p in PRESSES:
        args += ["--press", p]
    env = {k: v for k, v in os.environ.items() if not k.startswith("PS2_")}
    env.update(PS2_DUMP=str(dump), PS2_FRAME_LOG=str(flog))
    with open(log, "wb") as out:
        code = subprocess.run(args + extra, cwd=root, env=env, stdout=out, stderr=subprocess.STDOUT, timeout=600).returncode
    result = parse_log(log.read_text(errors="replace"))
    result.update(returncode=code, dump=dump, fps=frame_rate(flog.read_text(errors="replace")) if flog.is_file() else None)
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=os.environ.get("SS_ROOT", "C:/ss-exp/ps2-native-recomp"))
    ap.add_argument("--bin", default=os.environ.get("SS_BIN"))
    ap.add_argument("--frames", type=int, default=1500)
    ap.add_argument("--second", default="--fps 60 --smooth-fps", help="opciones de la segunda corrida (para probar que la prueba falla sin --smooth-fps)")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    binary = resolve_binary(Path(a.bin) if a.bin else root / "build-sse42" / "ps2run")
    game = root / "games" / "saintseiya"
    missing = [str(p) for p in (binary, game / "disc" / "SLES_532.01", game / "disc.iso") if not p.is_file()]
    if missing:
        print("falta:", ", ".join(missing), file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory(prefix="smooth_parity_") as tmp:
        native = run_once(binary, root, Path(tmp), "native", a.frames, ["--fps", "native"])
        smooth = run_once(binary, root, Path(tmp), "smooth", a.frames, shlex.split(a.second))
        equal = native["dump"].is_file() and smooth["dump"].is_file() and filecmp.cmp(native["dump"], smooth["dump"], shallow=False)
        bad = evaluate(native, smooth, equal, a.frames)
        for name, r in (("nativo", native), ("segunda", smooth)):
            rate = "-" if r["fps"] is None else f"{r['fps']:.2f}"
            print(f"{name}: {r['frames']} fotogramas, {r['cycles']} ciclos, {rate} f/s, muestras descartadas {r['dropped']}")
        print("RAM:", "identica" if equal else "distinta")
    for line in bad:
        print("FALLO:", line)
    print("PASA" if not bad else "NO PASA")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
