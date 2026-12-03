#!/usr/bin/env python3
"""Revisa que el entorno de desarrollo esté completo. Solo lee; no instala ni cambia nada.

Uso:  python tools/setup/doctor.py
Sale con 0 si no falta nada obligatorio para la Fase 0 y con 1 si falta algo.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
results: list[tuple[str, str, str, bool]] = []  # (nombre, estado, detalle, obligatorio)


def run(cmd: list[str]) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return (r.stdout + r.stderr).strip()
    except Exception:
        return ""


def version_of(text: str) -> tuple[int, ...] | None:
    m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", text)
    return tuple(int(x) for x in m.groups() if x is not None) if m else None


def add(name: str, ok: bool, detail: str, required: bool = True) -> None:
    results.append((name, "OK" if ok else ("FALTA" if required else "opcional"), detail, required))


def check_tool(name: str, exe: str, args: list[str], minimum: tuple[int, ...] | None = None, required: bool = True) -> None:
    path = shutil.which(exe)
    if not path:
        add(name, False, f"no está en el PATH ({exe})", required)
        return
    out = run([path] + args).splitlines()
    first = out[0] if out else ""
    ver = version_of(first)
    if minimum and (not ver or ver < minimum):
        add(name, False, f"{first or path}: se necesita >= {'.'.join(map(str, minimum))}", required)
    else:
        add(name, True, first or path, required)


def check_wsl() -> None:
    """wsl.exe existe aunque WSL esté deshabilitado: hay que exigir código 0 y al menos una distribución."""
    if not shutil.which("wsl"):
        add("WSL2 (Linux)", False, "wsl.exe no está en el PATH", required=False)
        return
    try:
        r = subprocess.run(["wsl", "-l", "-q"], capture_output=True, timeout=30)
    except Exception as e:  # noqa: BLE001
        add("WSL2 (Linux)", False, f"no se pudo consultar: {e}", required=False)
        return
    names = [
        n.strip()
        for n in r.stdout.decode("utf-16-le", "ignore").replace("\x00", "").splitlines()
        if n.strip() and not n.strip().lower().startswith("docker-desktop")  # no son distros de uso general
    ]
    if r.returncode == 0 and names:
        add("WSL2 (Linux)", True, "distribuciones: " + ", ".join(names), required=False)
    else:
        add("WSL2 (Linux)", False, "WSL deshabilitado o sin distribuciones (wsl --install -d Ubuntu-22.04)", required=False)


def find_msvc() -> str | None:
    pf = os.environ.get("ProgramFiles(x86)")
    if not pf:
        return None
    vswhere = Path(pf) / "Microsoft Visual Studio" / "Installer" / "vswhere.exe"
    if not vswhere.exists():
        return None
    out = run([str(vswhere), "-latest", "-products", "*", "-requires", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property", "installationPath"])
    return out or None


def main() -> int:
    add("Python", sys.version_info >= (3, 10), sys.version.split()[0])
    check_tool("Git", "git", ["--version"])
    check_tool("CMake", "cmake", ["--version"], (3, 20))
    check_tool("Ninja", "ninja", ["--version"])

    msvc = find_msvc()
    if msvc:
        add("Compilador C++", True, f"MSVC Build Tools en {msvc}")
    elif shutil.which("clang++") or shutil.which("g++"):
        add("Compilador C++", True, shutil.which("clang++") or shutil.which("g++") or "")
    else:
        add("Compilador C++", False, "ni MSVC Build Tools (C++) ni clang++/g++")

    java_home = os.environ.get("JAVA_HOME")
    java = (Path(java_home) / "bin" / "java.exe") if java_home else None
    java_exe = str(java) if java and java.exists() else shutil.which("java")
    if java_exe:
        out = run([java_exe, "-version"]).splitlines()
        first = out[0] if out else ""
        ver = version_of(first.split('"')[1] if '"' in first else first)
        add("JDK (>= 21)", bool(ver and ver[0] >= 21), first or java_exe)
    else:
        add("JDK (>= 21)", False, "no hay java en JAVA_HOME ni en el PATH")

    gdir = os.environ.get("GHIDRA_INSTALL_DIR")
    headless = Path(gdir) / "support" / "analyzeHeadless.bat" if gdir else None
    add("Ghidra", bool(headless and headless.exists()), str(headless) if headless else "GHIDRA_INSTALL_DIR no está definida")

    pcsx2 = os.environ.get("PCSX2_DIR")
    candidates = [Path(pcsx2)] if pcsx2 else []
    for base in (os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        if base:
            candidates += [Path(base) / "PCSX2", Path(base) / "Programs" / "PCSX2"]
    found = next((c for c in candidates if c.exists() and any(c.glob("pcsx2*.exe"))), None)
    if found:
        add("PCSX2", True, str(found))
    elif "PCSX2Team.PCSX2" in run(["winget", "list", "--id", "PCSX2Team.PCSX2", "--exact"]):
        add("PCSX2", True, "instalado con winget (definí PCSX2_DIR con su carpeta para que los scripts lo encuentren)")
    else:
        add("PCSX2", False, "no encontrado (definí PCSX2_DIR si está en otra carpeta)")

    add("Vulkan SDK", bool(os.environ.get("VULKAN_SDK")), os.environ.get("VULKAN_SDK") or "VULKAN_SDK no está definida", required=False)
    check_tool("Node (para REA)", "node", ["--version"], required=False)
    check_wsl()
    check_tool("Docker", "docker", ["--version"], required=False)

    # Estado del proyecto
    # En Windows `python3` puede ser un alias de la Microsoft Store que no ejecuta nada: hay que probarlo de verdad.
    p3 = run(["python3", "--version"]) if shutil.which("python3") else ""
    add("Hooks (python3)", p3.startswith("Python "), p3 or "los hooks de .claude usan `python3` y no funciona", required=True)
    add("Imagen extraída", (ROOT / "extracted" / "SLES_532.01").exists(), "extracted/SLES_532.01", required=False)
    add("Manifiesto", (ROOT / "config" / "manifest.sha256").exists(), "config/manifest.sha256", required=False)

    width = max(len(r[0]) for r in results)
    for name, state, detail, _ in results:
        print(f"{name:<{width}}  {state:<8}  {detail}")
    missing = [r for r in results if r[1] == "FALTA"]
    print()
    print("RESULTADO: " + ("todo lo obligatorio está listo." if not missing else f"faltan {len(missing)} obligatorios: " + ", ".join(r[0] for r in missing)))
    return 0 if not missing else 1


if __name__ == "__main__":
    sys.exit(main())
