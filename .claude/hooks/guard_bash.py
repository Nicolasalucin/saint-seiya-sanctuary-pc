#!/usr/bin/env python3
"""PreToolUse (Bash): frena comandos peligrosos y commits con datos del juego."""
import json
import os
import re
import subprocess
import sys

GAME_EXTS = (".iso", ".bin", ".elf", ".irx", ".afs", ".pss", ".vag", ".tm2", ".img", ".ps2", ".mcd")
PS2_EXEC = re.compile(r"(^|/)(sles|slus|slps|scus|sces|slpm)_\d{3}\.\d{2}$", re.I)
BLOCKED_DIRS = ("iso/", "extracted/", "ghidra_project/", "build/")   # generated/ ya no: publicar la decompilación es decisión del usuario
MAX_BYTES = 5 * 1024 * 1024


def block(msg: str) -> int:
    print("BLOQUEADO: " + msg, file=sys.stderr)
    return 2


def staged_files(root: str) -> list[str]:
    try:
        out = subprocess.run(
            ["git", "diff", "--cached", "--name-only"], cwd=root, capture_output=True, text=True, timeout=30
        )
        return [l.strip() for l in out.stdout.splitlines() if l.strip()]
    except Exception:
        return []


def main() -> int:
    data = json.load(sys.stdin)
    cmd = (data.get("tool_input") or {}).get("command", "")
    root = os.environ.get("CLAUDE_PROJECT_DIR", os.getcwd())

    if re.search(r"git\s+push\b.*(--force|-f\b)", cmd):
        return block("nada de force push. Pedile permiso al usuario si de verdad hace falta.")
    if re.search(r"rm\s+-[a-zA-Z]*r[a-zA-Z]*f?\s+.*(ghidra_project|iso|\.git)(/|\s|$)", cmd):
        return block("no borres el proyecto Ghidra, la ISO ni .git. Eso tarda horas en rehacerse.")
    if re.search(r"git\s+add\s+(-f|--force)", cmd):
        return block("git add --force saltea .gitignore, que es lo que protege los datos del juego.")

    if re.search(r"git\s+commit\b", cmd):
        problems = []
        for f in staged_files(root):
            low = f.lower()
            if low.endswith(GAME_EXTS) or PS2_EXEC.search(low) or low.startswith(BLOCKED_DIRS):
                problems.append(f"{f} (archivo del juego o salida de build)")
                continue
            p = os.path.join(root, f)
            if os.path.isfile(p) and os.path.getsize(p) > MAX_BYTES:
                problems.append(f"{f} (más de 5 MB, sospechoso)")
        if problems:
            return block(
                "el commit incluye archivos que no pueden ir al repo:\n  - "
                + "\n  - ".join(problems)
                + "\nSacalos con `git restore --staged <archivo>` y agregá la regla a .gitignore."
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
