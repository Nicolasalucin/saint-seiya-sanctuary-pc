#!/usr/bin/env python3
"""Stop: si hubo cambios de código más nuevos que docs/STATUS.md, pide actualizarlo antes de terminar.
Respeta stop_hook_active para no entrar en bucle."""
import json
import os
import sys

WATCH = ("src", "patches", "config", "tools", "tests")

data = json.load(sys.stdin)
if data.get("stop_hook_active"):
    sys.exit(0)

root = os.environ.get("CLAUDE_PROJECT_DIR", os.getcwd())
status = os.path.join(root, "docs", "STATUS.md")
status_mtime = os.path.getmtime(status) if os.path.isfile(status) else 0.0

newest, newest_file = 0.0, None
for d in WATCH:
    for dirpath, dirnames, files in os.walk(os.path.join(root, d)):
        dirnames[:] = [x for x in dirnames if x != "__pycache__"]  # los .pyc se regeneran solos al correr pruebas: no son cambios de código
        for f in files:
            if f.endswith((".pyc", ".tmp")):
                continue
            m = os.path.getmtime(os.path.join(dirpath, f))
            if m > newest:
                newest, newest_file = m, os.path.join(dirpath, f)

if newest > status_mtime + 1:
    rel = os.path.relpath(newest_file, root)
    print(
        f"Antes de terminar: cambiaste código ({rel}) después de la última actualización de docs/STATUS.md. "
        "Anotá en STATUS.md qué se hizo, cómo se verificó y cuál es el próximo paso. "
        "Si hubo hallazgos de RE, agregalos a docs/re/FINDINGS.md.",
        file=sys.stderr,
    )
    sys.exit(2)
sys.exit(0)
