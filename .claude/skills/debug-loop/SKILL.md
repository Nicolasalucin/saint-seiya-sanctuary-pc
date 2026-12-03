---
name: debug-loop
description: Método sistemático para depurar crashes, cuelgues y diferencias gráficas o de lógica en el port (reproducir, aislar, bisectar contra PCSX2, registrar hipótesis). Usar cuando algo falla y la causa no es obvia, o después de dos intentos de arreglo que no funcionaron.
---

# Bucle de depuración

Si probaste dos arreglos y ninguno funcionó, **pará de adivinar** y seguí este método.

1. **Reproducir** con entrada scriptada y un comando exacto. Si no se reproduce siempre, eso es el primer bug.
2. **Primera divergencia**: compará con PCSX2 (traza, memoria o frame, skill `verify-pcsx2`) y encontrá
   el primer punto donde difieren. El síntoma visible casi nunca es la causa.
3. **Bisectar** dentro de ese tramo hasta llegar a una función o una instrucción.
4. **Hipótesis escrita** en `docs/re/DEBUG-LOG.md` antes de tocar código:
   ```markdown
   ## 2026-11-28 · cuelgue al entrar a la Casa de Aries
   - Síntoma / comando de repro:
   - Primera divergencia:
   - H1: ... → prueba: ... → resultado: descartada / confirmada
   ```
5. **Arreglo mínimo**, y la prueba que lo cubre pasa a `tests/`.
6. Si la causa es general (FPU, delay slot, runtime), arreglá la raíz y buscá otras funciones afectadas.

## Sospechosos habituales en PS2
- FPU no-IEEE (clamping, redondeo hacia cero).
- Branch-likely y delay slots mal traducidos.
- Saltos indirectos a funciones que no están en el export (overlays, tablas de punteros).
- Registros de hardware que el juego espera en un bucle y el runtime nunca cambia.
- Diferencias de temporización (VSync, timers, 50 vs 60 Hz).

Para logs de más de ~200 líneas, mandalos al subagente `log-summarizer` en lugar de leerlos enteros.
