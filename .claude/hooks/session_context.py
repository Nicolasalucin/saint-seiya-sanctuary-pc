#!/usr/bin/env python3
"""SessionStart: inyecta el estado actual del proyecto en el contexto.
Corre al iniciar, al retomar y después de compactar, que es cuando Claude más se pierde.

Versión corta (2026-11-30, pedido del usuario: la versión anterior inyectaba ~54 KB en cada sesión y los /clear se llevaban
~la mitad del uso de tokens). Solo va lo que hace falta para retomar: la lista corta de ERRORES, el encabezado de HANDOFF y su
sección "RETOMAR ACÁ", y el final del checkpoint automático. El resto (STATUS, FINDINGS, DEBUG-LOG) se lee a pedido.
"""
import os
import sys

root = os.environ.get("CLAUDE_PROJECT_DIR", os.getcwd())


def lines_of(rel: str):
    p = os.path.join(root, rel)
    if not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8", errors="replace") as fh:
        return fh.read().splitlines()


def errores_short() -> str:
    """De docs/ERRORES.md, desde el comienzo hasta antes de '## Errores cometidos' (la lista corta de comprobaciones)."""
    lines = lines_of("docs/ERRORES.md")
    if lines is None:
        return "(docs/ERRORES.md todavía no existe)"
    end = next((i for i, l in enumerate(lines) if l.startswith("## Errores cometidos")), min(len(lines), 40))
    return "\n".join(lines[:end]).rstrip()


def handoff_resume() -> str:
    """De docs/HANDOFF.md: el encabezado (hasta '## ') y el bloque de la sesión marcada 'RETOMAR ACÁ' (hasta la sesión siguiente)."""
    lines = lines_of("docs/HANDOFF.md")
    if lines is None:
        return "(docs/HANDOFF.md todavía no existe)"
    head_end = next((i for i, l in enumerate(lines) if l.startswith("## ")), min(len(lines), 10))
    out = lines[:head_end]
    start = next((i for i, l in enumerate(lines) if "RETOMAR ACÁ" in l and l.lstrip().startswith("- **")), None)
    if start is None:
        out += ["", "(no hay sección 'RETOMAR ACÁ'; primeras 40 líneas)"] + lines[head_end:head_end + 40]
    else:
        end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("- **Sesión") or lines[i].startswith("## ")), len(lines))
        out += ["", "(sección RETOMAR ACÁ, líneas %d–%d)" % (start + 1, end)] + lines[start:end]
    return "\n".join(out).rstrip()


def tail(rel: str, n: int) -> str:
    lines = lines_of(rel)
    if lines is None:
        return f"({rel} todavía no existe)"
    return "\n".join(lines[-n:])


print("=== CONTEXTO DEL PROYECTO (inyectado por hook, versión corta) ===")
print("Reglas clave: no hay datos del juego en el repo; no se edita generated/; nada está arreglado sin prueba;")
print("los hallazgos de RE van a docs/re/FINDINGS.md con evidencia; consultá la skill ps2-hardware antes de suponer.")
print("La fase y el siguiente paso salen de HANDOFF (abajo). STATUS, FINDINGS (lo nuevo está antes de F-0049, no al final)")
print("y DEBUG-LOG se leen solo si hacen falta.\n")
print("--- docs/ERRORES.md (lista corta) ---")
print(errores_short())
print("\n--- docs/HANDOFF.md ---")
print(handoff_resume())
print("\n--- .claude/checkpoint.auto.md (final) ---")
print(tail(".claude/checkpoint.auto.md", 15))
sys.exit(0)
