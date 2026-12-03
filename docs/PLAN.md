# Plan: port nativo de Saint Seiya: The Sanctuary (SLES-53201) por recompilación estática

## Contexto
Port de la versión PAL a Windows/Linux/macOS (x86-64 + arm64), después Android y al final online, generado
siempre desde el volcado del disco propio del usuario. El repo es GPL-3.0 y no contiene datos del juego.
Este plan se guarda en `docs/PLAN.md` al aprobarse, y `docs/STATUS.md` se actualiza al cerrar cada fase.

### Lo que ya se sabía al aprobar el plan (HISTÓRICO)
> **Nota:** esta sección describe la inspección de la ISO "[60hz]", que resultó estar modificada y fue descartada
> (su ELF tenía otro sha256: `66422b36…`). Los datos vigentes, medidos sobre el volcado limpio verificado, están en
> `docs/re/INVENTORY.md` y `docs/re/FINDINGS.md`. Se conserva como registro de cómo se planificó; no usarla como referencia.
- Volumen `SLES_53201`; `SYSTEM.CNF`: `BOOT2 = cdrom0:\SLES_532.01;1`, `VMODE = PAL`, `VER = 1.00`.
- ELF de 4.121.136 B, sha256 `66422b36…ce19` (de la ISO "[60hz]", que **no se usa como referencia**).
  Entrada en 0x100008, un solo PT_LOAD en 0x100000–0x528380 (filesz 0x3EE000). **Sin símbolos.**
  Hay unos 11.400 `jr ra`, así que se esperan entre 8.000 y 10.000 funciones. No hay `LoadExec` ni overlays a la vista.
- Compilador: **Metrowerks CodeWarrior** ("MW MIPS C Compiler") más libs SCE `GCC2096 SCE2810`. Es distinto
  de los juegos de referencia (GCC), así que habrá patrones de prólogo y switch tables diferentes.
- Middleware CRI (enero de 2005): ADX/ADXF/ADXT, CVFS, Sofdec (SFD/M2V/MPV, o sea video por **IPU**) y AFS.
  Las cadenas de error de CRI nombran sus funciones (`mwPlyCreateSofdec`, `htCiOpen`…), así que
  podemos tener símbolos de alta confianza gratis.
- Disco: `DATA\AFSDATA.AFS` (1,6 GB, **8310 entradas**), `DATA\GX_JP.SFD`, `DATA\DBGFNT\*.RAW` y `ADXCACHE.DIR`.
  Las rutas internas (unas 7000, como `BATTLE\SKILLLIST00.BIN`, `.TM2`, `.ADX`) están dentro del ELF, así que la tabla
  nombre→índice del AFS se puede reconstruir.
- IRX: CRI_ADXI, LIBSD, SSD, RSSD (sonido), PADMAN, DBCMAN, SIO2MAN, SIO2D (pad), MC2_D (memory card) e IOPRP280.IMG.
- Encontré 83 palabras que parecen VIF MPG en el ELF: hay microprogramas VU embebidos. La cantidad real se confirma en runtime.
- Entorno: Windows 10 LTSC, i7-7500U, 12 GB, GeForce 940MX (Maxwell, 2 GB) + HD 620. **Faltan** Ghidra, JDK,
  PCSX2, git, CMake, Ninja, un compilador C++, Docker y el Vulkan SDK (solo están Python 3.15, 7-Zip y VulkanRT).
- El kit está en `saint-seiya-kit/` y no hay git, así que los hooks no están activos desde la carpeta actual.
- `Unk0wnD3m0n/Budokai3Recomp` no existe (404). Se descarta esa referencia.

### Decisiones del usuario
- Referencia: **volcado propio y limpio del disco**, comparado con los valores de Redump (de segunda mano: redump.org no era accesible; ver `config/reference.json`). El 60 Hz lo hacemos nosotros.
- Base: **`ps2-native-recomp`** (exoteric33, MIT; decisión del usuario el 2026-11-28, tras el experimento de la Fase 0). De **BT3-Recomp** se toman ideas útiles (builds reproducibles en Docker, scripts por plataforma, paraLLEl-GS, asistente de instalación, packs de texturas), no el código base. *El plan original decía fork de BT3-Recomp; ya no aplica.* Se trabaja sobre una versión congelada del proyecto con parches propios en `patches/`.
- Pruebas: esta PC con Windows (principal), Linux (nativo o WSL2) y un Android arm64. **No hay Mac**: macOS se
  valida solo en CI.
- 60 fps **después** de tener 50 Hz idéntico a PCSX2.

### Convenciones
- 1 UT (unidad de trabajo) es una sesión enfocada (~2–4 h). Las estimaciones son rangos honestos; la Fase 3 es la más incierta.
- Modelos: el principal (Opus) para arquitectura, FPU/VU/GS, determinismo y netcode. `re-scribe` y `log-summarizer`
  (Haiku) para lo mecánico. `verifier` (Sonnet) antes de marcar cualquier tarea importante como hecha.
- Cada fase cierra con: verifier APROBADO, STATUS.md actualizado y las pruebas nombradas corriendo desde un comando.

---

## Fase 0: entorno, inventario y viabilidad (6–9 UT)
**Objetivo:** tener el entorno funcionando, la referencia verificada y una medición barata de cuánto avanza el juego sin código específico.

Entregables:
1. **Repo:** `saint-seiya-kit/` pasa a ser la raíz (abrir Claude Code ahí), con `git init`, `LICENSE` (GPL-3.0),
   `NOTICE` y `docs/CONTRIBUTORS.md` (PS2Recomp/ran-j, BT3-Recomp/z3xox, paraLLEl-GS (LGPL-3.0+), SDL2, ImGui, y
   gitaroo-man-native y ps2-native-recomp como inspiración/MIT). *(Obsoleto: ya no hay fork de BT3-Recomp; la base es ps2-native-recomp,
   fuera del repo en `C:\ss-exp` y con parches en `patches/`.)* Chequear con `/hooks` que los 5 hooks están activos.
2. **Toolchain:** `tools/setup/install-deps-windows.ps1`, basado en el de BT3, instala Git, CMake, Ninja,
   LLVM/clang o MSVC Build Tools, el Vulkan SDK, JDK 25, Ghidra 12.1.x con las extensiones y PCSX2. A eso se suma
   `tools/setup/doctor.py`, que verifica versiones y el PATH. WSL2 Ubuntu 22.04 queda para Linux.
3. **Referencia:** volcás tu disco y `tools/iso/verify.py` compara tamaño, CRC32, MD5 y SHA-1 de la ISO con los de Redump SLES-53201 (`config/reference.json`).
   `tools/iso/extract.py` (ISO9660 en Python puro, ya validado en esta inspección) extrae a `extracted/` y
   escribe `config/manifest.sha256`, que tiene solo hashes y se versiona. La ISO "[60hz]" no se usa.
4. **`docs/re/INVENTORY.md`:** SYSTEM.CNF, el ELF (segmentos, compilador, libs), IRX y su función, contenedores
   (AFS: cabecera, cantidad y tabla de nombres en el ELF) y formatos encontrados (ADX, TM2, SFD, BIN, RAW),
   cada uno con una entrada en FINDINGS.md.
5. **Línea base en PCSX2:** registrar la entrada de GameIndex para SLES-53201 (clamping de FPU/VU y gamefixes son
   pistas directas), cuántos frames tarda en llegar al menú, una traza de PCs ejecutadas (boot, menú y una pelea)
   y un GS dump del menú. Fijar el formato de entrada scriptada que comparten PCSX2 (por PINE) y el port: `tests/inputs/*.txt`.
6. **Experimento barato:** correr **ps2-native-recomp** (genérico) *(el fork de BT3 quedó descartado como requisito al decidirse la base)*
   sobre el volcado limpio. Registrar hasta dónde llega cada uno (logos, intro SFD, menú, pelea) y dónde se rompe.
7. **Comandos de CLAUDE.md completos:** extraer, recompilar, compilar, correr y probar.

**Terminado cuando:** `doctor.py` sale en verde; `verify.py` coincide con Redump; `extract.py` reproduce el manifiesto
en dos corridas; INVENTORY.md y las primeras entradas de FINDINGS.md tienen evidencia; el resultado del experimento está
documentado con números (frame alcanzado, primer fallo).
**Riesgos:** que el volcado no coincida con Redump (por la lectora; se reintenta con otra herramienta); que ps2-native-recomp
no corra en Windows 10 (avisa que no está probado ahí, así que se prueba en WSL2); que la RAM (12 GB) no alcance para compilar
el código generado (usar el modo low-memory de PS2Recomp y `--jobs 2`).
**Subagentes:** `re-scribe` para INVENTORY.md y las tablas de IRX/formatos; `log-summarizer` para los logs del experimento;
`verifier` para revisar la extracción y el manifiesto.

## Fase 1: Ghidra, funciones y símbolos reproducibles (8–12 UT)
**Objetivo:** tener un mapa de funciones completo y reproducible desde cero, que es lo que alimenta al recompilador.

Entregables:
- Chequear que la extensión reconoce el R5900 (nombre exacto del procesador, MMI, COP2). Si REA (MCP) lo lee bien,
  se usa para consultas puntuales; si no, scripts headless. Esto requiere instalar Node para `npx rea-agents`.
- `tools/ghidra/import.ps1|.sh` (una sola vez) y `tools/ghidra/export.ps1|.sh` (aplica `config/symbols/`
  y corre `ExportPS2Functions.java`; sirve para explorar sobre el proyecto actual). `tools/ghidra/rebuild.ps1` reconstruye todo desde cero y es **el único procedimiento que produce el `config/functions.csv` versionado** (un proyecto con símbolos aplicados en tandas puede diferir). Salida: `config/functions.csv` y `build/functions.toml` (el TOML no se versiona: trae rutas absolutas de la máquina).
- Símbolos en `config/symbols/`, como CSV: dirección, nombre, confianza y referencia a FINDINGS:
  - Libs SCE: identificadas con ghidra-ps2sdk o por firma (libgraph, libdma, libpad, libmc, libsd, sif, kernel).
  - CRI: identificadas por sus cadenas de error.
  - Código del juego: solo con evidencia y prefijo `maybe_` si la confianza es baja.
- Saltos indirectos: switch tables de CodeWarrior, tablas de punteros y callbacks. Se cubren con el orquestador
  por cobertura de BT3 *(en la práctica: con la traza de entradas dinámicas del runtime, ver F-0018)* y con la traza de PCs de la Fase 0.

**Terminado cuando:** reconstruir el proyecto Ghidra desde cero y re-exportar da un `functions.csv` con el mismo hash;
el 100 % de las direcciones de inicio de función de la traza de PCSX2 (boot→menú→pelea) está en el export.
**Riesgos:** el análisis de CodeWarrior parte mal funciones o se pierde las tablas (mitigación: la traza de PCSX2
manda); que el análisis lleve horas (nunca reimportar sin motivo).
**Subagentes:** `re-scribe` para los renombres en lote a partir de FINDINGS y los CSV de símbolos; `verifier` para la reproducibilidad.

## Fase 2: recompilar y llegar al menú principal (15–30 UT)
**Objetivo:** que el binario nativo arranque, cargue los IRX y llegue al menú principal a 50 Hz.

Entregables:
- `config/game.toml` (stubs, skips, parches). Overrides en `src/overrides/<addr>_<nombre>.cpp` con el encabezado obligatorio.
- Carga de módulos: IOPRP280.IMG y los IRX van por el servicio IOP del fork (intérprete R3000) con HLE donde haga
  falta. Hay que documentar cuáles corren de verdad y cuáles son HLE.
- CDVD: `sceCdSearchFile`/`sceCdRead` y CVFS/ADXF leen de la ISO verificada (en el lugar, sin copiar).
- La intro Sofdec (`GX_JP.SFD`) se saltea con un override documentado hasta la Fase 3.

**Terminado cuando:** con una entrada scriptada se llega al menú principal; la secuencia de llamadas de los primeros N frames
coincide con la traza de PCSX2 (nivel 2 de verify-pcsx2); un volcado de RAM en el menú coincide con PCSX2 en las regiones de estado
de juego acordadas (nivel 3); hay un hash del frame del menú registrado con su tolerancia escrita.
**Riesgos:** esperas activas sobre registros de hardware (cuelgues); bugs de FPU que todavía no se ven; patrones de CodeWarrior que
el recompilador traduce mal (se arregla en el recompilador, no a fuerza de overrides).
**Subagentes:** `log-summarizer` para logs de runtime y de build; `re-scribe` para documentar stubs y overrides; `verifier` para cada override.
Después de dos intentos fallidos en un bug, se aplica `debug-loop`.

## Fase 3: runtime completo (40–80 UT; cada subsistema es un hito con su prueba)
Orden: FPU → VU1/VIF/GIF → GS → IOP/audio → IPU/Sofdec → pad → memory card.
- **FPU/VU (no IEEE):** truncado, saturación y denormales a cero según la skill `ps2-hardware`, con clamping
  calibrado con la GameIndex de PCSX2. Prueba: tests por instrucción contra el intérprete (bit a bit) más una traza de física en pelea.
- **VU0:** macro mode lo cubre el recompilador; los microprogramas VU0 (si los hay) se interpretan.
- **VU1:** primero un censo de microprogramas en runtime (dirección de carga, hash, entradas). Después se usa el intérprete y se
  lifta a C++ al estilo vu1lift de gitaroo, con un modo `VERIFY` en lockstep contra el intérprete (bit a bit, millones de corridas).
- **VIF/DMA/GIF:** PATH1/2/3 y scratchpad, con su ordenamiento. Prueba: comparar los paquetes GIF contra un GS dump de PCSX2.
- **GS:** paraLLEl-GS (exacto en VRAM) como referencia y default, GL como fallback, y en Windows se mide el rendimiento en la 940MX
  frente a lavapipe. Prueba: replay de GS dumps de PCSX2 y hashes de frames con tolerancia escrita. Renderer nativo: solo se diseña
  acá (documento `docs/renderer-native.md`) y se implementa en la Fase 5.
- **Audio:** CRI_ADXI, LIBSD, SSD y RSSD en el IOP más emulación SPU2 (del fork o de ps2-native-recomp, MIT, compatible). Prueba:
  captura de PCM en una escena fija comparada con la de PCSX2 (correlación o hash si es exacto).
- **IPU/Sofdec:** IPU emulado para reproducir los SFD, con un HLE opcional (decodificar MPEG-PS y ADX en el host) solo si la IPU es
  demasiado lenta. Prueba: hashes de frames del video y sincronía con el audio.
- **Pad:** SDL2 GameController → PADMAN/DBCMAN (incluida la presión si el juego la usa).
- **Memory card:** MC2_D → archivos en el directorio del usuario, importables y exportables con las memcards de PCSX2.
  Prueba: guardar en el port, cargar en PCSX2 y al revés.

**Terminado cuando:** con entrada scriptada se completa el capítulo 1 de historia y una pelea VS, guardando y cargando partida, sin
divergencias de traza contra PCSX2, con todas las pruebas de subsistema en `tests/` en verde.
**Riesgos:** paraLLEl-GS lento o con bugs en la 940MX (fallback GL); efectos con feedback de framebuffer; timing de la
IPU; aplicar el clamping de FPU a todo el juego cuesta rendimiento.
**Subagentes:** `log-summarizer` para los logs; `re-scribe` para documentar formatos y microprogramas (`docs/formats/`); `verifier`
**obligatorio** en FPU, VU y GS.

## Fase 4: builds reproducibles, CI y front-end (10–15 UT)
- Scripts: `scripts/build-windows.ps1`, `build-linux.sh`, `build-linux-portable.sh` (Docker con ubuntu:22.04,
  glibc 2.35) y `build-macos.sh` (arm64 y x86-64), todos sobre un mismo `setup.py` en etapas (detect, deps, build, package),
  como en BT3.
- **arm64:** los paths SSE4/AVX del recompilador y del runtime pasan por SIMDe o un equivalente NEON. Esto además prepara Android.
- CI con GitHub Actions (Windows, Ubuntu y macOS-14 arm64): compila el recompilador, el runtime y las herramientas y corre los
  tests unitarios **sin datos del juego** (instrucciones sintéticas, microprogramas de prueba propios). Las pruebas con el juego
  corren en local con `tools/test/local.*`.
- Front-end con ImGui y SDL2: asistente para importar la ISO (con verificación), video (backend, resolución, vsync), controles
  (remapeo, perfiles) y rutas de saves.

**Terminado cuando:** CI en verde en los 3 SO; desde una máquina limpia, un comando por plataforma va de ISO a binario jugable
(probado en esta PC y en WSL2/Linux; macOS solo en CI); dos builds en Docker dan el mismo hash.
**Riesgos:** no tener Mac para probar en hardware real (se acepta y se anota); cambios de ABI o de compilador entre plataformas.
**Subagentes:** `re-scribe` para la documentación de build y usuario; `log-summarizer` para los logs de CI; `verifier` para la reproducibilidad.

## Fase 5: mejoras (15–30 UT)
- **60 fps:** primero investigar si la lógica cuenta frames de vsync (contador global, paso fijo por frame, timers de
  pelea, animaciones). Después elegir entre (a) simulación a 50 Hz con render interpolado o (b) simulación a 60 Hz con
  constantes reescaladas si el código lo permite. Prueba: el timer de pelea de 99 s dura 99 s reales (±1 frame) y la misma
  entrada da el mismo resultado de pelea que a 50 Hz.
- Widescreen (proyección y HUD), resolución interna configurable, packs de texturas con hashing compatible con PCSX2
  (como BT3) y renderer nativo según el diseño de la Fase 3.

**Terminado cuando:** cada mejora tiene un interruptor y una prueba, y con todo desactivado el juego sigue dando los mismos hashes que en la Fase 3.
**Riesgos:** lógica atada al framerate de formas sutiles (física, inputs de combos).
**Subagentes:** `verifier` para la prueba de tiempo real; `re-scribe` para documentar opciones.

## Fase 6: Android (20–35 UT)
- NDK con arm64, Vulkan (paraLLEl-GS; medir Adreno/Mali) y SDL2 para Android. Controles táctiles que se ocultan al conectar un
  gamepad. El APK importa la ISO con el SAF, la verifica y la lee en el lugar. La recompilación corre en la PC o en el
  dispositivo según cómo ande el rendimiento: se decide con datos.
- Prueba en tu dispositivo (pasame el modelo/GPU al empezar la fase).

**Terminado cuando:** con la misma entrada scriptada, Android llega al mismo estado que el desktop (mismo hash de RAM de juego
en el frame N) y una pelea completa se sostiene a 50 Hz en tu dispositivo.
**Riesgos:** rendimiento del GS por compute en móvil, drivers de Vulkan y memoria (32 MB de RAM emulada más VRAM).
**Subagentes:** `log-summarizer` para logcat; `verifier` para la equivalencia de estado.

## Fase 7: online (30–50 UT; se carga la skill `netcode-determinism`)
- **Determinismo cross-plataforma:** la lógica se compila con `-ffp-contract=off`, sin fast-math y con la misma emulación de FPU
  en SSE y en NEON; hay tests de equivalencia SSE↔NEON en CI. Se localizan el RNG y la región de estado de pelea (FINDINGS) y la
  semilla sale del estado sincronizado.
- **Prototipo:** delay/lockstep (como BT4) para validar el determinismo. **Objetivo:** rollback con GekkoNet o GGPO, usando un
  snapshot solo de la región de pelea (copiar los 32 MB enteros no entra en el presupuesto de frame en Android).
- **Infraestructura:** servidor liviano de salas y matchmaking, NAT traversal con relay de respaldo, handshake con
  versión, hash del build y hash del ELF, e intercambio de hashes de estado cada N frames con registro del primer frame distinto.

**Terminado cuando:** en CI, dos instancias headless con el mismo archivo de inputs dan el mismo hash por frame en Windows,
Linux, macOS y Android (emulador arm64); además hay una prueba real de 1 h Windows↔Android sin desync, con latencia simulada.
**Riesgos:** divergencias de float entre arquitecturas, estado de pelea que no se puede aislar y costo de re-simular en móvil.
**Subagentes:** `log-summarizer` para los logs de desync; `verifier` obligatorio en cada cambio de determinismo.

---

## Primeros pasos al aprobar
1. Abrir Claude Code en `saint-seiya-kit/` y hacer `git init` (los hooks se vuelven efectivos ahí).
2. Escribir `docs/PLAN.md` (este plan) y actualizar `docs/STATUS.md` (Fase 0, decisiones y bloqueo: volcado limpio pendiente).
3. Agregar LICENSE, NOTICE y CONTRIBUTORS.md, y escribir `tools/setup/install-deps-windows.ps1` y `doctor.py`. Vos lo corrés (instala software).
4. Con el volcado limpio: `verify.py` → `extract.py` → INVENTORY.md → experimento barato.

## Verificación general
Cada fase cierra con sus pruebas nombradas (`tests/`, comando en CLAUDE.md), el `verifier` en APROBADO y STATUS.md con la
prueba, el resultado antes y después y lo que se probó a mano. Nada se marca como hecho sin eso.
