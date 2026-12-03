# Kit de Claude Code para el port de Saint Seiya

## Instalación
1. Creá el repo vacío y descomprimí este ZIP en la raíz (incluye la carpeta oculta `.claude/`).
2. Reemplazá `[SERIAL]` en CLAUDE.md, docs/STATUS.md y PROMPT-MODO-PLAN.md (SLES-53201 para EU o SLPS-25476 para JP).
3. **Windows:** si `python3` no existe, cambiá `python3` por `python` (o `py`) en `.claude/settings.json`.
4. Abrí Claude Code en la carpeta y revisá:
   - `/hooks` → deberías ver SessionStart, PreToolUse (2), PostToolUse y Stop.
   - `/agents` → re-scribe, log-summarizer, verifier.
   - Las skills se cargan solas desde `.claude/skills/`.
5. Instalá REA si lo querés: `npx rea-agents@latest setup --client claude_code`.
6. `/model opusplan`, `/effort high`, entrá en modo plan (Shift+Tab) y pegá PROMPT-MODO-PLAN.md.

## Qué hace cada cosa
| Pieza | Para qué |
|---|---|
| CLAUDE.md | Reglas y estructura que Claude lee siempre |
| hooks/session_context.py | Al iniciar y después de compactar le muestra STATUS, hallazgos e hipótesis: no pierde el hilo |
| hooks/protect_paths.py | No deja editar código generado ni archivos del juego |
| hooks/guard_bash.py | Frena commits con datos del juego, force push y borrar el proyecto Ghidra |
| hooks/post_edit_build.py | Compila tras cada edición de C/C++ y le devuelve los errores (desactivar: `SS_AUTOBUILD=0`) |
| hooks/stop_status_check.py | No lo deja terminar sin actualizar STATUS.md si tocó código |
| skills/ | Conocimiento de PS2 y métodos de trabajo que carga cuando hacen falta |
| agents/ | Subagentes baratos (Haiku) y un revisor independiente (Sonnet) |

## Ajustes
- Si la compilación tarda mucho, poné `SS_AUTOBUILD=0` mientras investiga y reactivalo al programar.
- Para agregar reglas, editá CLAUDE.md. Para conocimiento nuevo que se repite, creá otra skill.
