---
name: ps2-hardware
description: Referencia del hardware de PS2 (EE R5900, FPU, VU0/VU1, GS, VIF/DMA, IOP, mapa de memoria) y sus trampas para recompilación. Usar antes de suponer cómo se comporta una instrucción, un registro o una dirección, y al depurar diferencias con PCSX2.
---

# Hardware de PS2: lo que rompe recompilaciones

Si algo de acá contradice lo que ves en PCSX2, gana PCSX2: anotá la diferencia en docs/re/FINDINGS.md.

## Mapa de memoria del EE (direcciones físicas)
| Rango | Qué es |
|---|---|
| 0x00000000–0x01FFFFFF | RAM principal, 32 MB |
| 0x20000000 / 0x30000000 | Espejos de la RAM sin caché / sin caché acelerado |
| 0x70000000–0x70003FFF | Scratchpad, 16 KB (muy usado para buffers DMA) |
| 0x10000000 | Timers |
| 0x10002000 | IPU |
| 0x10003000 | GIF |
| 0x10003800 / 0x10003C00 | VIF0 / VIF1 |
| 0x10008000+ | Canales del DMAC |
| 0x11000000 / 0x11004000 | VU0: memoria de microprograma / datos (4 KB c/u) |
| 0x11008000 / 0x1100C000 | VU1: memoria de microprograma / datos (16 KB c/u) |
| 0x12000000 | Registros privilegiados del GS |
| 0x1FC00000 | BIOS |
El IOP tiene su propia RAM de 2 MB y corre módulos .IRX (audio, CD, pad, memory card).

## CPU R5900 (EE)
- **Delay slots**: la instrucción después de un salto se ejecuta siempre.
- **Branch-likely** (BEQL, BNEL…): el delay slot se **anula** si el salto NO se toma.
- **Registros de 128 bits** (MMI): LQ/SQ ignoran los 4 bits bajos de la dirección. Las operaciones paralelas
  (PADDW, PEXTLW, PCPYLD…) trabajan sobre los 128 bits.
- **HI1/LO1**: MULT1/DIV1/MADD1 usan un segundo par HI/LO, separado del normal.
- **Loads desalineados**: LWL/LWR, LDL/LDR combinan bytes; es fácil traducirlos mal.
- Código auto-modificable u overlays cargados en runtime: el recompilador no los ve si no los declarás.

## FPU (COP1) — la fuente nº 1 de bugs sutiles
- **No es IEEE 754**: no hay NaN ni infinito. Los desbordes se saturan a ±máximo float.
- Los denormales se tratan como cero.
- Redondeo **hacia cero** (truncado), no al más cercano.
- Física, cámaras y animaciones que "derivan" o explotan suelen venir de esto. En x86 hay que clampar
  y emular el redondeo donde importe (PCSX2 tiene opciones de clamping por juego: buen indicio).

## VU0 / VU1
- VU0 se usa como coprocesador (macro mode, COP2) desde el EE o con microprogramas propios.
- VU1 suele hacer la transformación de vértices y manda primitivas al GS por PATH1.
- Instrucciones en pares (upper/lower), con latencias y flags (MAC, status, clip) que el código puede leer.
- Misma aritmética no-IEEE que la FPU.
- Estrategia habitual: recompilar/lifear el microprograma y comparar bit a bit con un intérprete, o
  reemplazar VU1 por shaders del host una vez entendido el formato de los vértices.

## GS
- 4 MB de VRAM local con texturas, framebuffers y z-buffers compartiendo espacio; los juegos se aprovechan
  de eso (render-to-texture, aliasing de formatos, efectos de post-proceso con sprites).
- Llega por GIF desde tres caminos: PATH1 (VU1), PATH2 (VIF1), PATH3 (DMA directo).
- Los efectos de brillo, bloom y contornos suelen depender de leer el framebuffer como textura.
  Un renderer "exacto en VRAM" (paraLLEl-GS) evita casi todos esos problemas.

## Temporización
- PAL corre a 50 Hz y NTSC a 60 Hz. Mucha lógica de juego cuenta frames, no tiempo:
  subir a 60 fps en la versión PAL puede acelerar el juego entero. Verificalo antes de tocarlo.
- VSync e interrupciones (INTC) marcan el ritmo; las esperas activas sobre registros de hardware deben
  devolver valores plausibles o el juego se cuelga.
