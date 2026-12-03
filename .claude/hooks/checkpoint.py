#!/usr/bin/env python3
"""Checkpoint automático: guarda HECHOS OBJETIVOS del estado del trabajo en .claude/checkpoint.auto.md.

Se dispara en PreCompact (antes de que se compacte el contexto), en Stop y, con límite de frecuencia, después de usar herramientas
(PostToolUse). El hook SessionStart (session_context.py) lo muestra al iniciar, retomar o compactar, para no empezar de cero.
No decide nada ni bloquea nunca (siempre sale con 0). Lo que el hook NO puede saber (qué se quería hacer, qué sigue) está en
docs/HANDOFF.md, que escribe el asistente en cada hito.

Contenido: hora, últimos commits, cambios sin commitear, procesos relevantes en marcha, últimas líneas de logs/*.log y
archivos modificados hace poco. Solo rutas relativas al repo y texto de logs propios (en logs/, ignorado por git).
"""
import json
import os
import shutil
import subprocess
import sys
import time

ROOT = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
OUT = os.path.join(ROOT, ".claude", "checkpoint.auto.md")
THROTTLE_SECONDS = 90
SKIP_DIRS = {".git", "extracted", "ghidra_project", "build", "logs", "generated", "iso", "__pycache__", ".claude"}
WATCH_PROCS = ("java.exe", "pcsx2-qt.exe", "ps2run.exe", "ninja.exe", "clang.exe", "clang++.exe", "cmake.exe")


def run(cmd, timeout=8):  # 3 llamadas x 8 s = 24 s < timeout de 30 s del hook
    try:
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        return (r.stdout or "").rstrip()  # rstrip: git status --short empieza con un espacio significativo
    except Exception as e:  # noqa: BLE001
        return f"(no disponible: {e})"


def find_git():
    g = shutil.which("git")
    if g:
        return g
    for p in (r"C:\Program Files\Git\cmd\git.exe", r"C:\Program Files (x86)\Git\cmd\git.exe"):
        if os.path.isfile(p):
            return p
    return None


def tail_lines(path, n=5, width=200):
    try:
        with open(path, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            fh.seek(max(0, size - 8192))
            data = fh.read().decode("utf-8", errors="replace")
        lines = [l.rstrip()[:width] for l in data.splitlines() if l.strip()]
        return lines[-n:]
    except Exception as e:  # noqa: BLE001
        return [f"(no se pudo leer: {e})"]


def recent_files(limit=12):
    found = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for f in filenames:
            p = os.path.join(dirpath, f)
            try:
                found.append((os.path.getmtime(p), os.path.relpath(p, ROOT)))
            except OSError:
                pass
    found.sort(reverse=True)
    return found[:limit]


def main():
    event = ""
    data = {}
    if not sys.stdin.isatty():  # a mano en una terminal no hay JSON por stdin: no esperar
        try:
            data = json.load(sys.stdin)
            event = data.get("hook_event_name", "")
        except Exception:  # noqa: BLE001
            data = {}
    now = time.time()
    if event == "PostToolUse" and os.path.isfile(OUT) and now - os.path.getmtime(OUT) < THROTTLE_SECONDS:
        return

    lines = [
        "# Checkpoint automático (hechos objetivos; lo escribe un hook, no el asistente)",
        f"- Generado: {time.strftime('%Y-%m-%d %H:%M:%S')}  (evento: {event or 'manual'})",
        "- Para el QUÉ y el SIGUIENTE PASO leer `docs/HANDOFF.md`; este archivo solo trae estado verificable.",
        "",
    ]

    git = find_git()
    if git and os.path.isdir(os.path.join(ROOT, ".git")):
        lines += ["## Git: últimos commits", "```", run([git, "log", "-n", "6", "--format=%h %ad %s", "--date=format:%m-%d %H:%M"]), "```"]
        status = run([git, "status", "--short"])
        lines += ["## Git: cambios sin commitear", "```", status if status else "(ninguno)", "```"]
    else:
        lines += ["## Git", "(sin repositorio o git no disponible)"]

    tasks = run(["tasklist", "/FO", "CSV", "/NH"])
    running = {}
    for row in tasks.splitlines():
        name = row.split('","')[0].strip('"').lower()
        if name in WATCH_PROCS:
            running[name] = running.get(name, 0) + 1
    lines += ["## Procesos relevantes en marcha", ", ".join(f"{k} x{v}" for k, v in sorted(running.items())) or "(ninguno)"]

    logs_dir = os.path.join(ROOT, "logs")
    if os.path.isdir(logs_dir):
        logs = sorted((os.path.join(logs_dir, f) for f in os.listdir(logs_dir) if f.lower().endswith(".log")),
                      key=os.path.getmtime, reverse=True)[:3]
        for p in logs:
            age = int(now - os.path.getmtime(p))
            lines += [f"## Log `logs/{os.path.basename(p)}` (modificado hace {age} s, {os.path.getsize(p)} B), últimas líneas", "```"]
            lines += tail_lines(p) + ["```"]

    lines += ["## Archivos modificados hace poco (sin datos del juego)"]
    for mt, rel in recent_files():
        lines.append(f"- {time.strftime('%m-%d %H:%M', time.localtime(mt))}  {rel}")

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    os.replace(tmp, OUT)


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001  nunca bloquear al asistente
        pass
    sys.exit(0)
