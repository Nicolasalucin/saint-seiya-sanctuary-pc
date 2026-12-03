---
name: ps2recomp-workflow
description: Flujo de trabajo con PS2Recomp (ps2xAnalyzer, ps2xRecomp, ps2xRuntime, ps2xIOP) para este port; TOML de configuración, stubs, skips, overrides y regeneración. Usar al recompilar, al agregar un override o cuando el código generado cae en lookupFunction o en TODO_NAMED.
---

# PS2Recomp en este proyecto

## Pipeline
1. `extracted/` ← archivos de la ISO (verificar sha256 contra `config/manifest.sha256`).
2. Ghidra (skill `ghidra-headless`) → `config/functions.csv` y `build/functions.toml` (el CSV versionado se genera desde cero con `tools/ghidra/rebuild.ps1`).
3. `ps2_recomp config/game.toml` → `generated/` (nunca se edita a mano).
4. CMake compila generated/ + src/ + runtime → binario.

## Cuando algo falla en el código generado
- **Cae en `runtime->lookupFunction(0x...)`** con una dirección desconocida: falta una función en el
  export (salto indirecto, tabla de punteros, overlay). Agregala a config/ y regenerá.
- **`ps2_stubs::TODO_NAMED(...)`**: es una función marcada como `skip`. Hay que implementarla como override.
- **Comportamiento distinto a PCSX2**: primero sospechá de FPU/VU/delay slots (skill `ps2-hardware`),
  después del runtime y recién al final del juego.

## Overrides
- Van en `src/overrides/<direccion>_<nombre>.cpp`, uno por función.
- Encabezado obligatorio:
  ```cpp
  // Override de 0xXXXXXXXX  nombre_tentativo
  // Por qué: <qué hace el original y por qué se reemplaza>
  // Evidencia: <FINDINGS.md#id o captura/traza>
  // Verificación: <prueba en tests/ que lo cubre>
  ```
- Preferí arreglar el recompilador o el runtime cuando el problema se repite en muchas funciones.
  Un override por síntoma es deuda.

## Overlays y módulos
- Listá en la Fase 0 todos los ELF/overlays que el juego carga en runtime (no solo el de SYSTEM.CNF).
- Los .IRX del IOP se manejan con ps2xIOP (HLE). Anotá cuáles usa el juego y cuáles faltan.

## Regenerar
Siempre después de cambiar config/ o patches/. Si un cambio no sobrevive a una regeneración limpia,
no está hecho.
