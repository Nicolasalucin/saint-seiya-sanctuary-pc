# Experimento de la Fase 0: ¿cuánto avanza el juego con un recompilador genérico?

Objetivo (docs/PLAN.md, Fase 0, punto 6): medir hasta dónde llega SLES-53201 con `ps2-native-recomp` sin código
específico del juego. El otro candidato del plan, el fork de BT3-Recomp, **no se probó** (ver "Qué falta").

## Entorno
- PC: i7-7500U (2 núcleos / 4 hilos), 12 GB de RAM, Windows 10 LTSC 21H2. GPU usada por el runtime: Intel HD 620 vía Direct3D 12
  (en esas corridas de `port.sh`, que fija `PS2_GPU_LOW_POWER=1`; con `ps2run` directo y sin esa variable el runtime usa la GeForce 940MX).
- `ps2-native-recomp` (exoteric33, licencia MIT), commit `998cbc1` del 2026-11-28, clonado en `C:\ss-exp` (fuera del repo del proyecto).
- Compilador: llvm-mingw 20261117 UCRT (clang 23.1.6); CMake 4.4.4; Ninja; Git Bash 5.3. No hace falta Visual Studio.
- Imagen: el volcado verificado (`config/reference.json`). No se usó `bootstrap.ps1` del proyecto (toca la configuración de git del autor).
- Comandos: `scripts/setup.sh --native-only` y `scripts/port.sh saintseiya <imagen> --native-only [--rounds N]`, lanzados con un
  contenedor `.sh` porque PowerShell 5.1 elimina las comillas dobles al llamar a programas nativos y partía la ruta con espacios.

## Resultados
| Corrida | Qué se cambió | Duración | Resultado |
|---|---|---|---|
| A | Nada (8 rondas de exploración, 3600 fotogramas por ronda) | 9 min 59 s | Traduce (178 unidades, luego 203) y compila. **0 fotogramas**: la ejecución se detiene en `0x00492750` (dirección de retorno `0x00102834`; la llamada es el `jalr` de `0x00102830`). Cada ronda descubre 1 punto de entrada nuevo (8 en total) y se acaba el límite. |
| B | Se agregaron a `entries.txt` las 56 entradas de la tabla F-0012 (48 nuevas) | 4 min 17 s | 215 unidades. **3600 fotogramas sin código faltante**, 325 205 primitivas dibujadas, 5660 envíos a la GPU. 1 sola ronda. |

- Procedencia de los datos: las **duraciones** son las del cronómetro del comando que lanzó `port.sh` (no están en los logs). De la corrida A solo se conservan las líneas de `port-saintseiya.log` (rondas y direcciones); su `explore.log` (con "0 fotogramas" y el volcado de registros) se sobrescribió con la corrida B. De la corrida B hay copia en `C:\ss-exp\explore-corrida-B.log`.
- Causa de la corrida A: ver F-0012 en `docs/re/FINDINGS.md` (tabla de punteros a función que recorre un bucle; solo se llega a ellas por la tabla).
- Lo que se vio en B (F-0013): selección de idioma (fotograma 300), aviso de tarjeta de memoria sin datos, y desde el fotograma 1200 un
  ciclo exacto de 900 fotogramas. Con la entrada simple del explorador (`start` en 300, luego `cross` cada 300) **no se llegó al menú principal**.
- Gráficos (F-0014): casi todo el tráfico fue por GIF PATH2 (VIF1 DIRECT); PATH1 = 0 y PATH3 solo trajo 16 + 16 etiquetas. Se registraron 2 microprogramas de VU distintos.
- IOP: el juego reinicia el IOP con `IOPRP280.IMG` (el runtime reemplaza sus 16 módulos) y carga 9 IRX que el runtime ejecuta en el IOP emulado (F-0013).
- Los números de la corrida B salen de `games/saintseiya/explore.log` (fuera del repo). Las capturas no se versionan.

## Conclusiones (con su alcance)
1. Un recompilador genérico, sin ingeniería inversa previa, **traduce y compila** este ejecutable en menos de 15 minutos en esta PC.
2. Hace falta **una ayuda específica del juego**: la tabla de 56 entradas (F-0012). Las rondas solo vieron necesarias 8; las otras 48 salen de leer
   la tabla. Con las 56 el juego pasó de 0 a 3600 fotogramas en una corrida, en pantallas de menú; no se probó que 56 sea el mínimo ni que alcance
   más allá. Es justo lo que debe producir la Fase 1 con Ghidra.
3. El juego **dibuja escenas que reconozco a ojo** (idioma, aviso de memory card). No hay comparación de píxeles con PCSX2, así que no prueba que GS, DMA e IOP sean correctos.
4. **No se sabe** todavía: si llega al menú principal, si se puede jugar, la velocidad en ventana, si hay diferencias contra PCSX2, ni qué pasa en una pelea (VU1, FPU).

## Qué falta (Fase 0 y siguientes)
- Contrastar con PCSX2: línea base (traza del arranque, GS dump del menú). Requiere PCSX2 con una BIOS de PS2 del usuario; no se hizo.
- Averiguar por qué la entrada simple no sale del ciclo de 900 fotogramas (¿pad, tarjeta sin formatear?) y probar `ps2run --window` con teclado.
- Probar el fork de BT3-Recomp. Su `ps2xRecomp` necesita un mapa de funciones del ejecutable (en BT3 está hecho para el ejecutable de EE. UU. de su juego): tiene más sentido
  probarlo después de la Fase 1, cuando haya `functions.csv`. Hasta entonces la comparación entre bases es parcial.
- Decisión de base pendiente (ver docs/STATUS.md): el plan eligió BT3 antes de tener estos datos.

## Reproducir
```
python tools/re/ctor_table.py --elf extracted/SLES_532.01 --start 0x4B9530 --end 0x4B9610 --entries-out <ps2-native-recomp>/games/saintseiya/entries.txt
```
(Los extremos están escritos en las instrucciones del ejecutable en `0x00101F54`–`0x00101F74`; ver F-0012.)
