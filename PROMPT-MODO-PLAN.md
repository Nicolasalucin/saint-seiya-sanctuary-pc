Estamos en MODO PLAN. No escribas código todavía: investigá, preguntame lo que haga falta y entregame un plan por fases que yo pueda aprobar.

## Antes que nada, cargá el contexto del proyecto
- Leé CLAUDE.md completo y docs/STATUS.md.
- Este repo ya trae configuración en .claude/. Usala durante todo el proyecto:
  - Skills (cargalas cuando apliquen, no de memoria):
    - `ps2-hardware`: mapa de memoria, R5900, FPU no-IEEE, VU, GS, temporización. Consultala antes de suponer nada del hardware.
    - `ps2recomp-workflow`: pipeline, TOML, stubs/skips, overrides, regeneración.
    - `ghidra-headless`: importar, analizar y exportar con analyzeHeadless.
    - `verify-pcsx2`: cómo demostrar que algo funciona. Nada está terminado sin esto.
    - `re-findings`: cómo registrar hallazgos con evidencia y confianza en docs/re/FINDINGS.md.
    - `debug-loop`: método para bugs; usalo después de dos intentos fallidos.
    - `netcode-determinism`: para la fase online.
  - Subagentes:
    - `re-scribe` (Haiku): renombres en lote, tablas, documentación. No decide qué hace una función.
    - `log-summarizer` (Haiku): logs de más de ~200 líneas.
    - `verifier` (Sonnet): revisión independiente antes de marcar algo como hecho.
  - Hooks activos (no intentes esquivarlos; si te bloquean, seguí la indicación del mensaje):
    - Bloquean editar generated/, iso/, extracted/, ghidra_project/, build/ y archivos del juego.
    - Bloquean commits con datos del juego o archivos grandes, force push y borrar el proyecto Ghidra.
    - Compilan después de cada edición de C/C++ y te devuelven los errores.
    - Al iniciar o después de compactar te muestran STATUS.md, los últimos hallazgos y las hipótesis abiertas.
    - Al terminar te piden actualizar STATUS.md si cambiaste código.

## Objetivo
Port nativo por recompilación estática de "Saint Seiya: The Sanctuary" (PS2, Dimps/Bandai 2005), versión exacta SLES-53201, a partir de MI PROPIA ISO.
Plataformas: Windows, Linux y macOS primero (x86-64 + Apple Silicon); Android (arm64, Vulkan) después; al final, online para jugar con gente de todo el mundo.

## Reglas no negociables
- El repo NUNCA incluye código, assets, ELF ni media del juego. Todo se genera al compilar desde la ISO del usuario, con verificación sha256 de los archivos extraídos.
- Licencia GPL-3.0 (derivamos de PS2Recomp). Agregá LICENSE, NOTICE y docs/CONTRIBUTORS.md con créditos de terceros.
- Cada reemplazo de hardware se verifica contra una referencia (intérprete, PCSX2, comparación bit a bit o por frame).
- Todo cambio sobre el código generado va como override en src/overrides/ o parche en patches/.
- No inventes nombres ni formatos: todo va a docs/re/FINDINGS.md con evidencia.

## Proyectos de referencia (estudialos antes de planificar)
- ran-j/PS2Recomp: recompilador base (ps2xAnalyzer, ps2xRecomp, ps2xRuntime, ps2xIOP).
- z3xox/BT3-Recomp: estructura del repo, setup.py en etapas, paraLLEl-GS/Vulkan, builds reproducibles en Docker ubuntu:22.04, scripts por plataforma.
- erinxocon/gitaroo-man-native: flujo Ghidra → export → recomp → run con entrada scriptada y volcado de frames; lifter de VU1.
- exoteric33/ps2-native-recomp: recompilador genérico. Primer experimento barato: ¿cuánto avanza Saint Seiya sin código específico?
- recomp-code/dbz-bt4-recomp: referencia para Android, launcher y online con lockstep entre plataformas.
- Unk0wnD3m0n/Budokai3Recomp: también es de Dimps; evaluar si el motor se parece.

## Herramientas disponibles
Ghidra 12.1.x + JDK 25 + ghidra-emotionengine-reloaded + ghidra-ps2sdk, PCSX2 (referencia, debugger y PINE IPC), CMake, Ninja, compilador C++20, SDL2, Vulkan SDK, Docker. MCP de REA (rea-agents) conectado a Ghidra: verificá primero si reconoce bien el R5900 con la extensión; si no, usá los scripts headless.

## Lo que quiero en el plan
Fase 0: inventario de la ISO (SYSTEM.CNF, ELF principal, overlays, módulos IRX, formatos y contenedores de archivos) y viabilidad: ¿hay símbolos? ¿cuántas funciones? ¿qué microprogramas VU1? Completá los comandos de CLAUDE.md.
Fase 1: proyecto Ghidra y export del TOML/CSV de funciones; símbolos reproducibles en config/symbols/.
Fase 2: recompilar y llegar al primer frame / menú principal.
Fase 3: runtime: GS (empezar con GL o paraLLEl-GS y planear un renderer nativo), VU0/VU1, VIF/DMA, audio SPU2, CDVD/lectura de archivos, pad, memory card → saves en el host.
Fase 4: builds reproducibles y CI para Windows/Linux/macOS, front-end (ImGui+SDL2), configuración de video/controles.
Fase 5: mejoras: 60 fps (la versión EU es 50 Hz: verificá si la lógica cuenta frames), widescreen, resolución interna, packs de texturas.
Fase 6: Android (NDK, Vulkan, controles táctiles y gamepad, APK con importación de la ISO).
Fase 7: online, siguiendo la skill netcode-determinism: determinismo cross-plataforma, rollback vs lockstep, matchmaking, relay/NAT, detección de desync.

Para cada fase: objetivo, entregables, criterio de "terminado" verificable (qué prueba), riesgos principales, unidades de trabajo estimadas y qué tareas van a qué subagente.

## Uso de modelos (plan Pro, cuidar el límite)
- Razonamiento difícil (arquitectura, GS/VU, FPU, determinismo, netcode): modelo principal.
- Mecánico (renombres, resúmenes de logs, tablas, docs): subagentes con Haiku.
- Antes de cerrar cada tarea importante: subagente verifier.

## Antes de planificar, preguntame
Versión exacta del disco, hardware/GPU de prueba, sistema operativo principal, prioridad entre plataformas, si apunto a 60 fps desde el principio, y cualquier ambigüedad que encuentres.

Guardá el plan aprobado en docs/PLAN.md y mantené docs/STATUS.md actualizado por fase.
