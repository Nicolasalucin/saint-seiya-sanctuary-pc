#!/usr/bin/env python3
"""PreToolUse (Edit/Write): impide editar código generado y archivos del juego.
Exit 2 = bloquea la herramienta y le pasa el mensaje de stderr a Claude."""
import json
import os
import sys

PROTECTED_DIRS = ("generated", "iso", "extracted", "ghidra_project", "build")
GAME_EXTS = (".iso", ".bin", ".elf", ".irx", ".afs", ".pss", ".vag", ".tm2", ".img")
# Los nombres de ejecutable PS2 se ven como SLES_532.01, SLPS_254.76, etc.
PS2_EXEC_PREFIXES = ("sles_", "slus_", "slps_", "scus_", "sces_", "slpm_")


def main() -> int:
    data = json.load(sys.stdin)
    path = (data.get("tool_input") or {}).get("file_path") or (data.get("tool_input") or {}).get("notebook_path")
    if not path:
        return 0
    root = os.environ.get("CLAUDE_PROJECT_DIR", os.getcwd())
    rel = os.path.relpath(os.path.abspath(path), os.path.abspath(root)).replace("\\", "/")
    first = rel.split("/", 1)[0]
    name = os.path.basename(rel).lower()

    if first in PROTECTED_DIRS:
        print(
            f"BLOQUEADO: '{rel}' está en {first}/, que es salida generada o datos del usuario. "
            "No edites código generado: creá un override en src/overrides/ o un parche en patches/, "
            "y regenerá. Si necesitás cambiar cómo se genera, cambiá config/ o el recompilador.",
            file=sys.stderr,
        )
        return 2
    if name.endswith(GAME_EXTS) or name.startswith(PS2_EXEC_PREFIXES):
        print(
            f"BLOQUEADO: '{rel}' parece un archivo del juego. El repo no puede contener datos del juego.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
