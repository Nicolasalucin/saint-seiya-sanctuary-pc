# Contribuyentes y créditos

Este proyecto existe gracias al trabajo previo de otras personas. Los créditos de terceros se mantienen acá y en `NOTICE`.

## Proyecto
- Autor y mantenedor: (completar)

## Trabajo de terceros del que depende o que estudiamos
| Proyecto | Autor/a | Licencia | Relación |
|---|---|---|---|
| PS2Recomp | ran-j | GPL-3.0 | Ideas estudiadas. Origen de la licencia de este repo. |
| BT3-Recomp | z3xox | GPL-3.0 | Ideas estudiadas (estructura del repo, etapas de preparación). No se usa su código como base. |
| paraLLEl-GS | Arntzen Software (Themaister) | LGPL-3.0-or-later | Estudiado; no se usa. |
| gitaroo-man-native | erinxocon | MIT (usa PS2Recomp) | Referencia del flujo Ghidra → export → recomp → run, entrada scriptada y lifter VU1. |
| ps2-native-recomp | exoteric33 (base: Samir Nuri) | MIT | **Base del runtime y del recompilador** desde 2026-11-28; los parches de `patches/` se aplican sobre él. |
| dbz-bt4-recomp | recomp-code | GPL-3.0 | Referencia de Android, launcher y online con lockstep. |
| SDL2, Dear ImGui | sus autores | zlib / MIT | Dependencias del front-end. |
| Ghidra, ghidra-emotionengine-reloaded, ghidra-ps2sdk | sus autores | varias | Ingeniería inversa (herramientas externas). |
| PCSX2 | equipo PCSX2 | GPL-3.0 | Referencia de comportamiento (herramienta externa). |

## Cómo agregar un crédito
Al incorporar código o datos de terceros, agregá una fila acá y una línea en `NOTICE` con autor, licencia y qué se tomó.
Antes de copiar código, verificá que la licencia sea compatible con GPL-3.0.
