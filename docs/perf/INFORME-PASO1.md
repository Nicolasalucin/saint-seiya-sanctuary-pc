# Informe completo del Paso 1 (hilos auxiliares) y estado para retomar — 2026-11-30, noche

> Escrito para quien retome después de un `/clear`. Solo datos; lo que es cuenta mía o inferencia está rotulado.
> Detalle y evidencia: `docs/re/FINDINGS.md` (F-0069, F-0070, F-0071), `docs/ERRORES.md` (#47, #48, #49), `docs/perf/METODO.md`, `docs/HANDOFF.md`.

## 1. Objetivo y reglas del usuario (vigentes)

- Meta: más de 120 f/s en Saint Seiya (PS2 SLES-53201) sin cambiar la imagen por defecto. Hoy: **~92 f/s** en la pelea de Shun (referencia normal 92,04; control 92,59). No alcanzada.
- Todo cambio por defecto exige: **450/450 capturas con md5 idéntico** en Shun (`sfX`) y en Hyoga (`hyD`), ciclos y VU1 idénticos (Shun `53084172997 / 11169551`; Hyoga `53084172376 / 13496502`) y una corrida sin caídas de cada una. Antes de aplicarlo, **informe completo y sin sesgo** y esperar el visto bueno.
- Corridas de velocidad: al runner, en serie, con horas, `PS2_THREADS=1 SS_THREADS=1`, ABBA/palindrómico, media con todas las corridas y aparte sin las anómalas, cifras agrupadas recalculadas con un segundo agrupado. Corridas de exactitud: solo `PS2_THREADS=1` (con `SS_THREADS=1` no hay capturas, error #44).
- **Antes y después de cada tanda de velocidad, comprobar la PC** (error #47): `powershell.exe -NoProfile -Command '$ErrorActionPreference="SilentlyContinue"; Get-Process -Name find,grep,python,md5sum,xargs,sort,git,node; exit 0'` (sin salida = reposo). Los subagentes no lanzan `find /`.
- Verifier sobre cada entrada de FINDINGS y cada parche antes de commitear; no commitear con un rechazo abierto (regla 11). No commitear `.claude/agents/runner.md`. Commits con `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`; agregar archivos por nombre. No push sin orden. No tocar `CLAUDE.md` (dice «17 casos hoy»; hay 91 tests: decisión del usuario).
- Un limitador de cuadros con dos modos (50 Hz / liberado) y `nearest` (`comb3`, +17,0 %, no exacto) como opción explícita apagada por defecto: más adelante.

## 2. Estado del repositorio (rama `agents/runner`, sin push)

| commit | contenido |
|---|---|
| `4386c87` | parches 22–27 y `SERIES` (el 26 `setup-lazy` es el único por defecto; 22, 23, 24, 25, 27 son de diagnóstico, apagados) |
| `bba0686` | F-0056 a F-0068, `config/symbols/render.csv`, `docs/perf/METODO.md`, ERRORES #43–#46, STATUS, HANDOFF |
| `7f3ea16` | F-0069 y F-0070, ERRORES #47 y #48, METODO, STATUS, HANDOFF |

Sin commitear al escribir esto: este archivo, F-0071, la fila 49 de ERRORES, la fila nueva de METODO, y las viñetas de STATUS y HANDOFF que los apuntan; `.claude/agents/runner.md` queda fuera siempre. Mirar `git status` y `git log`: si el commit de F-0071 ya existe, esto está resuelto. El binario actual está en `C:\ss-exp\ps2-native-recomp\build\native-saintseiya\ps2run.exe` (parches hasta el 27). Fuera del repo: todo `C:\ss-exp\` (sombreadores de ablación, corridas `runs\<etiqueta>\run.log`, copias `patchbase\pre19…pre26`).

## 3. Paso 1, medido dos veces (hilos que en Windows vienen apagados)

Variables que ya existen: `PS2_TILE_THREAD=1` (hilo de listas de tiles; puede costar cientos de MB) y `PS2_GPU_SUBMIT_THREAD=1` (hilo de envío a la GPU), apagadas por defecto en Windows y encendidas en Linux. `PS2_GPU_SUBMIT_EVERY=2000` envía el lote cada 2000 grupos. Con la variable puesta el programa **no imprime** nada que confirme que el hilo se activó: la única evidencia es la diferencia de f/s.

### 3.1 F-0069 (base degradada, 20:03–20:21; diez corridas `R T S TS SE SE TS S T R`)

| corrida | extra | f/s | ms/fot. | descarga | real |
|---|---|---|---|---|---|
| hR1 | – | 83,86 | 11,93 | 2,81 | 105,5 s |
| hT1 | `PS2_TILE_THREAD=1` | 88,11 | 11,35 | 2,22 | 107,0 s |
| hS1 | `PS2_GPU_SUBMIT_THREAD=1` | 78,09 | 12,81 | 2,33 | 109,0 s |
| hTS1 | las dos | 88,39 | 11,31 | 2,19 | 104,2 s |
| hSE1 | `PS2_GPU_SUBMIT_THREAD=1 PS2_GPU_SUBMIT_EVERY=2000` | 95,08 | 10,52 | 1,19 | 100,3 s |
| hSE2 | igual | 94,60 | 10,57 | 1,11 | 100,7 s |
| hTS2 | las dos | 88,36 | 11,32 | 2,29 | 103,3 s |
| hS2 | `PS2_GPU_SUBMIT_THREAD=1` | 85,56 | 11,69 | 2,56 | 104,3 s |
| hT2 | `PS2_TILE_THREAD=1` | 86,82 | 11,52 | 2,52 | 105,4 s |
| hR2 | – | 85,06 | 11,76 | 2,35 | 106,8 s |

Medias (cuentas mías, 2.º agrupado): R 84,46; T 87,47 (+3,56 %); S 81,83 (−3,12 %, pares 9,13 %); TS 88,38 (+4,64 %); SE 94,84 (+12,29 %). «Pares» = diferencia entre las dos corridas dividida por su media. **Esta tanda no sirve para comparar con otras:** la referencia estaba 8,4 % por debajo de las doce de tandas anteriores (91,63–92,85) y la espera por descarga de las referencias era 2,81/2,35 contra ~3,9 normal.

### 3.2 La causa (probable, no probada)

Un `find / -name build.ninja -path *ss-exp*` (PID 1652, iniciado 19:52:50, ~2 282 s de CPU a ~20:30 = ≈ un hilo lógico de los 4 ocupado sin parar) estuvo vivo durante toda la tanda. Padre 1840, no identificado; mi inferencia (no verificada) es que lo lanzó el verifier que revisaba banderas de build. Lo detuve (~20:30; hora exacta no anotada). Después, todos los procesos consumieron 0,27 s de CPU en 4 s. No hubo corrida con el proceso vivo y otra sin él en la misma tanda. Tampoco se verificó si el verifier (42 min de duración) gastó CPU durante la tanda. Plan de energía «Máximo rendimiento», corriente conectada, i7-7500U 2 núcleos/4 hilos, 2 703 MHz actual y 2 904 MHz máximo según WMI (no sé si es la real); temperatura no disponible.

### 3.3 F-0070 (base normal, 20:34–20:46; control + `R TS SE SE TS R`)

| corrida | extra | f/s | ms/fot. | descarga | real | inicio-fin |
|---|---|---|---|---|---|---|
| nR0 (control) | – | 92,59 | 10,80 | 3,87 | 1:39,6 | 20:34:13-20:35:52 |
| nR1 | – | 91,93 | 10,88 | 3,89 | 1:41,6 | 20:35:57-20:37:39 |
| nTS1 | `PS2_TILE_THREAD=1 PS2_GPU_SUBMIT_THREAD=1` | 94,56 | 10,58 | 3,31 | 1:39,6 | 20:37:42-20:39:21 |
| nSE1 | `PS2_GPU_SUBMIT_THREAD=1 PS2_GPU_SUBMIT_EVERY=2000` | 100,11 | 9,99 | 2,22 | 1:37,7 | 20:39:25-20:41:02 |
| nSE2 | igual | 100,12 | 9,99 | 2,18 | 1:37,5 | 20:41:05-20:42:43 |
| nTS2 | las dos | 94,92 | 10,53 | 3,22 | 1:39,9 | 20:42:46-20:44:26 |
| nR2 | – | 92,14 | 10,85 | 3,96 | 1:41,9 | 20:44:29-20:46:11 |

Cuentas mías (f/s recalculados desde los ms; coinciden): R (nR1, nR2) 92,04, con el control 92,22; **TS 94,74 (+2,9 %)**, pares 0,38 %, peor TS contra mejor R (con control) +2,1 %; **SE 100,12 (+8,8 %)**, pares 0,01 %, peor SE contra mejor R +8,1 % (+8,65 % contra nR2), espera por descarga 2,20 contra 3,925. Ciclos `53084172997` y VU1 `11169551` en las siete; código 0; sin líneas de error, advertencia, `device lost` ni memoria. `PS2_TRACE_ENTRIES=trace.txt` aparece en todos los `[env]` (viene del script de corrida). Las ganancias de F-0069 y F-0070 **no se comparan** (T solo +3,6 % en la base degradada, TS +2,9 % en la normal).

**Lo que NO se concluye:** que TS o SE «ganen». Al cerrar F-0070 ninguna había pasado la puerta de exactitud ni se había medido su memoria (después, F-0071: `TS` pasó y `SE` no; ver sección 4). `PS2_GPU_SUBMIT_EVERY=2000` ya fue rechazado por defecto antes (F-0054, error #42: 450/450 en Shun pero 448/450 en Hyoga y `device lost` por memoria de GPU, sin hilo de envío); si el hilo de envío cambia eso, **no se sabe**.

## 4. Puerta de exactitud de TS y SE: HECHA (F-0071)

**Resultado:** `TS` 450/450 en Shun e Hyoga (ciclos y VU1 iguales, sin mensajes de error); `SE` 450/450 en Shun y **448/450 en Hyoga** (difieren `frame_08380.ppm` y `frame_08400.ppm`, los mismos que en F-0054; sin `device lost` esta vez): **`SE` rechazado por defecto**. Memoria (una corrida por caso, `mem_poll.ps1`, contadores del sistema): Shun, referencia 2 040,7 MB de working set y 2 361,6 MB privados, `TS` 2 048,5 y 2 375,4; Hyoga, referencia 3 363,9 y 3 749,5, `TS` 3 341,1 y 3 734,0; GPU dedicada por contador 317,7 / 317,7 (Shun) y 393,4 / 398,3 MB (Hyoga). Sin diferencia apreciable. `nvidia-smi` (51 MiB en las cuatro) no concuerda con el contador y no se usa. Error #49: el muestreador no corrió la primera vez (política de scripts de PowerShell). Detalle en F-0071. **Lo que sigue pendiente de esta sección es la decisión sobre `TS` por defecto (ver sección 5).** El resto de esta sección es el plan original, histórico:

Un runner (subagente) corre cuatro corridas en serie, con capturas cada 20 cuadros (450 `.ppm`) y un muestreador de memoria (`C:\ss-exp\patchbase\mem_poll.ps1`: pico de working set, pico privado y pico de GPU dedicada; el contador de GPU existe pero no se probó que devuelva datos para ese proceso: si sale 0, decirlo):

| etiqueta | escena | variables (además de `PS2_THREADS=1`) | referencia |
|---|---|---|---|
| `gTSs` | Shun | `PS2_TILE_THREAD=1 PS2_GPU_SUBMIT_THREAD=1` | `sfX` |
| `gSEs` | Shun | `PS2_GPU_SUBMIT_THREAD=1 PS2_GPU_SUBMIT_EVERY=2000` | `sfX` |
| `gTSh` | Hyoga | las de `gTSs` | `hyD` |
| `gSEh` | Hyoga | las de `gSEs` | `hyD` |

Resultados en `C:\ss-exp\runs\<etiqueta>\run.log`, `shots\`, y `C:\ss-exp\runs\<etiqueta>.mem.txt`. **Si el runner no terminó o se perdió el aviso por el `/clear`**, leer directamente esos archivos. Comparación byte a byte (sin tocar nada):

```
cd /c/ss-exp/runs; n=0; for f in sfX/shots/*.ppm; do b=$(basename "$f"); cmp -s "$f" gTSs/shots/$b || { n=$((n+1)); [ $n -le 10 ] && echo "DIFF $b"; }; done; echo "distintas=$n"
```
(cambiar `sfX`/`gTSs` por `hyD`/`gTSh`, etc.). Mirar también `[run] started with:` (debe llevar `--frames-dir`), `[ee] stopped after ...` (ciclos esperados arriba), `[vif1] ... programs started on VU1`, y buscar `error|warning|device lost|out of memory|panic|crash`. Si faltan `.ppm`, cuentan como distintas.

**Regla de decisión ya acordada con el usuario:** si `SE` vuelve a dar 448/450 o `device lost` en Hyoga (como F-0054), se rechaza `SE` como valor por defecto y se evalúa `TS` solo. Si alguna variante pasa 450/450 en Shun e Hyoga con ciclos iguales y sin caídas: **informe previo completo y esperar visto bueno** antes de activarla por defecto en Windows (cómo activarla: valor por defecto en el código del runtime; aún sin diseñar). Anotar el resultado como entrada nueva (F-0071), pasar un verifier y commitear.

## 5. Siguiente (aprobado por el usuario, en este orden)

1. ~~Cerrar la puerta (F-0071)~~ hecho. **Ahora:** informe previo al usuario y visto bueno para `TS` por defecto en Windows (hoy la ganancia medida es +2,9 % en una tanda de dos corridas, pares 0,38 %; conviene repetir con más corridas en base normal antes de decidir); `SE` rechazado.
2. **Paso 2A:** ThinLTO en `build-thinlto` aparte: `clang++` 23.1.6 + `lld`, `-O3 -mavx2 -ffp-contract=off -flto=thin` (conservar `-ffp-contract=off`). ABBA 4+4 en Shun 5601–7000 contra el binario actual; si gana, puerta completa.
3. **Paso 2B:** PGO + ThinLTO en `build-pgo`: instrumentar con `-fprofile-generate` (el runtime `libclang_rt.profile-x86_64.a` **sí existe** en `lib/clang/23/lib/windows`; F-0068 lo corrigió), correr ventanas de Shun e Hyoga para los `.profraw`, `llvm-profdata merge`, recompilar con `-fprofile-use`. ABBA 4+4 y puerta si gana. Fuera del repo (`C:\ss-exp`); el código generado (215 `unit_*`) no se edita a mano.
4. **Paso 3:** leer el C++ generado de `0x0031EBF0` (thunk a `FUN_0031E630`; `entry-heat` le atribuye 19,88 % en Shun y 33,23 % en Hyoga: es el tiempo hasta la siguiente entrada de `dispatch()`, no solo esa función) y de `0x00135BE0` (9,14 % / 16,65 %, dentro de `FUN_00135B00`).
5. **Paso 4:** limitador de cuadros con dos modos y `nearest` como opción explícita no exacta.

## 6. Lo que se sabe del límite de velocidad (resumen de F-0056 a F-0068)

- La rasterización en la GPU (940MX) limita la pelea: con el raster apagado, ~88,5 → ~126 f/s. El costo es ~91 % por entrada primitiva×tile; cinco pases de grilla completa ≈ 10 ms por imagen.
- Las ablaciones de `sample()` dan cotas altas: `comb2` +8,7 %, `comb3` +17,0 % (no exacto). No hay camino exacto probado a 120 f/s por la GPU. Las opciones exactas se agotaron en ≈ +3,2 % (parche 26).
- `PS2_THREADS=1` es el esquema de tres hilos (emulación, unidades vectoriales, dibujo), no un hilo. El binning ya recorta por bordes exactos; ya existe caché de `decode`/`load_clut`; el IOP corre interpretado (~8,9 % de las muestras del hilo de emulación, F-0051); sin LTO ni PGO.
- Sin explicar: el +2 % de F-0052 contra el +42,6 % actual en el ablador, y ~15 puntos entre `comb3`/`alphaonly` y `sample()` constante.

## 7. Errores propios de este tramo (detalle en `docs/ERRORES.md`)

- **#47:** `find` huérfano de un subagente ocupó un hilo lógico durante la tanda de F-0069; yo lo anoté «causa desconocida» sin mirar la carga de la PC. Contramedida: comprobación de procesos y CPU antes y después de cada tanda.
- **#48:** mi paso previo para el runner salía con código 1 y sin texto justo cuando no había procesos; el runner no corrió nada. Contramedida: `$ErrorActionPreference='SilentlyContinue'` y `exit 0`.
- **#49:** entregué al runner el muestreador de memoria sin probarlo de punta a punta; Windows tiene los scripts de PowerShell deshabilitados y la puerta salió sin memoria (se repitió con `-ExecutionPolicy Bypass`); además olvidé `PS2_WAIT_STATS=1` en la receta de memoria.
- **#46:** afirmé la ausencia de `libclang_rt.profile-x86_64.a` con un `ls | head` cortado; «221» en vez de 215 `unit_*`; «150 run.log» sin filtro.
- El commit `7f3ea16` salió **sin segunda pasada del verifier** tras corregir su reparo (un `|` literal en una fila de `ERRORES.md`, más tres menores); la corrección es mecánica y se comprobó con `awk`, pero la regla 11 pide la pasada.

## 8. Pendientes de decisión del usuario

- `CLAUDE.md` dice «17 casos hoy» y hay 91 tests (no lo toqué).
- Cuándo hacer push (nunca se hizo).
- Una ruta vieja de Windows en `docs/HANDOFF.md` línea ~41 (heredada de HEAD).
