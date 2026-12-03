#!/usr/bin/env python3
"""Vigila el tamaño del contexto y, al pasar un límite, pide guardar el estado y hacer /clear (pedido del usuario: gastar menos tokens).

Se registra en PostToolUse y en Stop (settings.json). Lee el transcript (`transcript_path` de la entrada del hook) y toma el uso del
último mensaje del asistente que no sea de un subagente: contexto = input_tokens + cache_read_input_tokens + cache_creation_input_tokens.

Al pasar el límite (SS_CONTEXT_LIMIT; por defecto 0 = apagado desde 2026-11-30, antes 120000 tokens), UNA vez por sesión y por evento:
  - PostToolUse: le inyecta a Claude la orden de actualizar docs/HANDOFF.md ("RETOMAR ACÁ") y docs/STATUS.md y avisa al usuario.
  - Stop: bloquea el cierre (exit 2) con la misma orden, si todavía no se avisó en esta sesión con el Stop.
El hook no escribe los documentos (no sabe qué se hizo); los hechos objetivos ya los guarda checkpoint.py.
Estado en .claude/context_guard.state (ignorado por git). SS_CONTEXT_LIMIT=0 lo desactiva. Nunca falla de forma ruidosa: ante
cualquier error de lectura sale con 0 sin decir nada.
"""
from __future__ import annotations

import json
import os
import sys

# Apagado por defecto (decisión del usuario, 2026-11-30): los /clear frecuentes se llevaban ~la mitad del uso de tokens (cada sesión
# nueva relee todo sin caché). Claude Code compacta solo cuando hace falta; el estado se anota en HANDOFF tras cada paso.
# Para volver a usarlo: SS_CONTEXT_LIMIT=<tokens> en el entorno.
DEFAULT_LIMIT = 0

ORDER = (
    "CONTEXTO GRANDE ({tokens} tokens, límite {limit}). Antes de seguir: (1) reescribí la sección 'RETOMAR ACÁ' de docs/HANDOFF.md "
    "con lo hecho, lo medido y los pasos que faltan; (2) actualizá docs/STATUS.md (y docs/re/FINDINGS.md si hubo hallazgos); "
    "(3) decile al usuario, en una línea simple, que ya puede escribir /clear para seguir gastando menos tokens, y dale un prompt "
    "corto en un bloque de código para pegar en la sesión nueva, del estilo: 'Leé docs/HANDOFF.md (sección RETOMAR ACÁ), "
    "docs/STATUS.md y docs/ERRORES.md, y seguí con el primer paso pendiente de la fase actual.' (adaptá el paso concreto). "
    "No lances trabajo largo nuevo antes de eso. Si hay una corrida en segundo plano o un subagente en marcha, NO cortes: esperá a "
    "que termine, anotá su resultado y recién entonces pedí /clear."
)


def context_tokens(transcript: str) -> int | None:
    """Uso de contexto del último mensaje del asistente de la conversación principal, o None si no hay."""
    last = None
    with open(transcript, encoding="utf-8-sig", errors="replace") as fh:
        for line in fh:
            if '"usage"' not in line:
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("type") != "assistant" or d.get("isSidechain"):
                continue
            u = (d.get("message") or {}).get("usage")
            if isinstance(u, dict):
                last = u
    if last is None:
        return None
    return sum(int(last.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))


def load_state(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as fh:
            s = json.load(fh)
        return s if isinstance(s, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(path: str, state: dict) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(state, fh)
    os.replace(tmp, path)


def main() -> int:
    try:
        limit = int(os.environ.get("SS_CONTEXT_LIMIT", DEFAULT_LIMIT))
    except ValueError:
        limit = DEFAULT_LIMIT
    if limit <= 0:
        return 0
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig") or "{}")
    except ValueError:
        return 0
    event = data.get("hook_event_name", "")
    transcript = data.get("transcript_path") or ""
    session = data.get("session_id") or ""
    if event not in ("PostToolUse", "Stop") or not transcript or not os.path.isfile(transcript):
        return 0
    if event == "Stop" and data.get("stop_hook_active"):
        return 0
    try:
        tokens = context_tokens(transcript)
    except OSError:
        return 0
    if tokens is None or tokens < limit:
        return 0

    root = os.environ.get("CLAUDE_PROJECT_DIR", os.getcwd())
    state_path = os.path.join(root, ".claude", "context_guard.state")
    state = load_state(state_path)
    if state.get("session") != session:
        state = {"session": session}
    if state.get(event):
        return 0
    state[event] = tokens
    try:
        save_state(state_path, state)
    except OSError:
        pass  # sin estado se repetiría el aviso; mejor eso que callarlo

    msg = ORDER.format(tokens=tokens, limit=limit)
    if event == "Stop":
        print(msg, file=sys.stderr)
        return 2
    print(json.dumps({
        "systemMessage": f"Contexto en {tokens} tokens: Claude va a guardar el estado en HANDOFF/STATUS y te va a pedir /clear.",
        "hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": msg},
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
