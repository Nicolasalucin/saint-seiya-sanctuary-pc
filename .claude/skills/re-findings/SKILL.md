---
name: re-findings
description: Cómo registrar hallazgos de ingeniería inversa (funciones, structs, formatos de archivo, variables globales) con evidencia y nivel de confianza en docs/re/FINDINGS.md. Usar cada vez que identifiques qué hace una función, un formato o una dirección, y antes de nombrar algo.
---

# Registro de hallazgos

El objetivo es que nada se "sepa" solo en tu contexto: si no está escrito con evidencia, no existe.

## Formato de cada entrada en docs/re/FINDINGS.md
```markdown
### F-0042 · 0x0012A3F0 · `Battle_UpdateCosmoGauge` (confianza: media)
- Qué hace: actualiza la barra de cosmos de ambos jugadores cada frame.
- Evidencia: lee 0x003F2C10 (valor que cambia al cargar cosmos en PCSX2); la llama Battle_Main una vez por frame;
  referencia a la cadena "COSMO".
- Pendiente: confirmar el máximo (¿0x3E8?).
- Relacionado: F-0040, docs/formats/battle-state.md
```

## Niveles de confianza
- **alta**: confirmado por traza o por memoria en PCSX2, o por símbolo/string inequívoco.
- **media**: varias pistas consistentes, sin prueba directa.
- **baja**: hipótesis. Se nombra con prefijo `maybe_` en Ghidra.

## Reglas
- No subas la confianza sin nueva evidencia.
- Si una entrada resulta falsa, no la borres: tachala y explicá por qué, así nadie vuelve a caer.
- Formatos de archivo del disco: un documento por formato en `docs/formats/`, con tabla de campos,
  offsets, tamaños y una herramienta de lectura en `tools/formats/` que lo valide contra los archivos reales.
- Los renombres en lote los puede hacer el subagente `re-scribe` a partir de estas entradas.
