# Experimento: decompilar 10 funciones gráficas (2026-11-29)

Pedido del usuario: probar a decompilar 10 funciones del renderizador y medir tiempo, dificultad y tokens, para decidir si una
decompilación vale la pena. **El código resultante no está en el repo** (regla 1: es código derivado del juego); vive en
`C:\ss-exp\decomp_clean\render10.c` (y el pseudocódigo de Ghidra en `C:\ss-exp\decomp3\`).

## Método
1. `tools/ghidra/FindRenderFunctions.java` (solo lectura) busca las funciones que tocan el hardware gráfico (por `lui` de 0x1000/0x1100/
   0x1200 y espejos; Ghidra no crea referencias al hardware porque no está en su mapa de memoria) y sus llamadoras, y exporta su
   pseudocódigo. Resultado: 103 funciones de nivel 0, 173 de nivel 1.
2. Se eligieron 10 por los registros que usan (GS, GIF, VIF1, canales DMA 1 y 2), mezclando tamaños (104 a 1676 bytes).
3. Reescritura a mano en C legible (nombres, constantes con significado, comentarios), comprobando nombres con las cadenas de error del
   SDK que hay en el ejecutable. Comprobación final: `clang -std=c11 -fsyntax-only -Wall` sin errores ni avisos.

## Resultado por función
| Dirección | Bytes | Qué es | Evidencia del nombre | Dificultad |
|---|---|---|---|---|
| 0x001044E0 | 104 | reinicio del VIF1, el VU1 y el GIF (`sceGsResetPath`) | forma (libgraph) | baja |
| 0x002C3A30 | 136 | bucle de un hilo de trabajo del juego con medidor de carga en BGCOLOR | juego | baja |
| 0x003136F0 | 140 | lectura de un rectángulo del GS a memoria (envuelve `sceGsExecStoreImage`) | juego | media (llamadas sin nombre) |
| 0x00324A80 | 160 | cambio de búfer por cuadro con medio píxel según el campo | juego | media |
| 0x00104970 | 188 | `sceGsPutDispEnv` | forma | baja |
| 0x003250B0 | 260 | borrado de los 4 MB de VRAM del GS al arrancar (16 subidas de 256 KB de ceros) | juego | baja |
| 0x001051E0 | 380 | `sceGsExecLoadImage` | **cadena** | baja |
| 0x00104340 | 400 | `sceGsResetGraph` | forma | baja-media |
| 0x00104CE0 | 788 | `sceGsSyncPath` | **cadena** | baja |
| 0x00105360 | 1676 | `sceGsExecStoreImage` | **cadena** | alta (el cálculo del relleno se simplificó) |

## Métricas
- **Tiempo de reloj activo:** ~11 minutos (búsqueda con Ghidra y elección ~3,5 min, incluidas dos pasadas fallidas; lectura y
  comprobación de nombres ~2 min; reescritura ~1–2 min; más ~4 min previos de escribir el script). No cuenta la espera de una medición
  en paralelo.
- **Tokens (estimación, no medida):** contenido nuevo leído ~30 000 caracteres (~8 500 tokens) y escrito ~25 000 caracteres (~7 000
  tokens). En esta sesión larga cada llamada vuelve a enviar todo el contexto acumulado (en caché), que pesa mucho más que eso; en una
  sesión dedicada el costo estaría dominado por el contenido nuevo.
- **Lo que NO se hizo:** verificar que el C se comporte igual (no hay compilador original para un decomp exacto, y estas funciones tocan
  hardware, así que una prueba de comportamiento exigiría el runtime); en 0x105360 el cálculo del relleno quedó simplificado; el
  ensamblador de COP2 se omitió.

## Lectura
- Fue fácil porque **7 de las 10 son de la biblioteca gráfica de Sony** (libgraph), con cadenas de error que dan el nombre y una forma
  conocida. Las del juego (4) dependen de variables y llamadas sin nombre: se entiende qué hacen, no por qué.
- **El renderizador de verdad no se alcanzó.** El juego llega a este núcleo por punteros a función o métodos virtuales que el grafo de
  llamadas estático no resuelve, y lo que pesa de verdad (armar los paquetes de vértices y los ~75 microprogramas de VU1) está más
  arriba. Ese es el trabajo caro de una decompilación del renderizador.
- Hallazgo útil para el port: 0x003136F0 lee un rectángulo del GS a memoria con `sceGsExecStoreImage`; es candidato a ser el origen de
  las lecturas 8×8 de cada 2 fotogramas (F-0028/F-0029). Sin comprobar.
