#!/usr/bin/env python3
"""PostToolUse (Edit/Write): si se editó C/C++ y existe build/, compila y le devuelve los errores a Claude.
Así ve el error al instante en vez de acumular cambios rotos.
Desactivar con la variable de entorno SS_AUTOBUILD=0 (útil en fases de solo investigación)."""
import json
import os
import subprocess
import sys

CODE_EXTS = (".c", ".cc", ".cpp", ".cxx", ".h", ".hpp", ".inl", ".glsl", ".hlsl", ".comp", ".vert", ".frag")


def main() -> int:
    if os.environ.get("SS_AUTOBUILD", "1") == "0":
        return 0
    data = json.load(sys.stdin)
    path = (data.get("tool_input") or {}).get("file_path", "")
    if not path.lower().endswith(CODE_EXTS):
        return 0
    root = os.environ.get("CLAUDE_PROJECT_DIR", os.getcwd())
    build = os.path.join(root, "build")
    if not os.path.isfile(os.path.join(build, "CMakeCache.txt")):
        return 0
    try:
        r = subprocess.run(
            ["cmake", "--build", build, "--parallel"], cwd=root, capture_output=True, text=True, timeout=840
        )
    except subprocess.TimeoutExpired:
        print("AVISO: la compilación tardó más de 14 min; se cortó el chequeo automático.", file=sys.stderr)
        return 0
    if r.returncode != 0:
        out = (r.stdout + r.stderr).splitlines()
        errors = [l for l in out if "error" in l.lower()][:25] or out[-40:]
        print(
            "LA COMPILACIÓN FALLÓ después de tu edición. Arreglá esto antes de seguir:\n" + "\n".join(errors),
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
