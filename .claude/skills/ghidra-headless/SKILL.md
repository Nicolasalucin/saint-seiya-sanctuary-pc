---
name: ghidra-headless
description: Usar Ghidra sin interfaz (analyzeHeadless) con ghidra-emotionengine-reloaded y ghidra-ps2sdk para importar el ELF de PS2, analizarlo, aplicar símbolos y exportar funciones para PS2Recomp. Usar al crear el proyecto Ghidra, al reexportar funciones o al consultar el binario por script o por REA.
---

# Ghidra headless para el ELF de PS2

## Requisitos
- Ghidra 12.1.x, JDK 25, extensiones ghidra-emotionengine-reloaded y ghidra-ps2sdk instaladas.
- Variables: `GHIDRA_INSTALL_DIR`, `JAVA_HOME`.

## Importar y analizar (una sola vez, es lento)
```bash
"$GHIDRA_INSTALL_DIR/support/analyzeHeadless" ghidra_project SaintSeiya \
  -import extracted/<ELF_PRINCIPAL> \
  -processor "r5900:LE:32:default" \
  -analysisTimeoutPerFile 7200
```
El id del procesador es `r5900:LE:32:default` (confirmado en `Ghidra/Extensions/ghidra-emotionengine-reloaded/data/languages/emotionengine.ldefs`
con Ghidra 12.1.4 y la extensión v2.1.39). En este repo se usan `tools/ghidra/import.ps1` (una sola vez), `tools/ghidra/export.ps1` (para explorar sobre el proyecto actual) y `tools/ghidra/rebuild.ps1` (desde cero: el ÚNICO que produce el `config/functions.csv` versionado),
con rutas relativas a la raíz (el lanzador de Ghidra se lleva mal con rutas con espacios).

## Reprocesar sin reimportar
```bash
"$GHIDRA_INSTALL_DIR/support/analyzeHeadless" ghidra_project SaintSeiya \
  -process <ELF_PRINCIPAL> -noanalysis \
  -scriptPath tools/ghidra -postScript ExportPS2Functions.java
```
(ExportPS2Functions.java viene en `ps2xRecomp/tools/ghidra/` de PS2Recomp; copialo a tools/ghidra.)

## Buenas prácticas
- **Nunca** borres ni reimportes ghidra_project sin necesidad: se pierden horas de análisis y renombres.
- Los renombres y tipos nuevos se guardan también como script o CSV en `config/symbols/`, para que el
  proyecto se pueda reconstruir desde cero.
- Para consultas puntuales (xrefs, pseudocódigo de una función) usá el MCP de REA si está conectado;
  para cambios masivos, scripts headless.
- Si el pseudocódigo se ve raro en loads desalineados o en MMI, revisá el desensamblado: el decompilador
  no siempre lo representa bien.
