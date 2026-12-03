# Opciones de juego: modo gráfico y límite de cuadros

El ejecutable (`ps2run`) tiene dos opciones independientes. Al arrancar, el log dice cuál combinación está activa:
`[play] Modo: normal | FPS: native`.

| Opción | Valores | Por defecto | Qué hace |
|---|---|---|---|
| `--mode` | `normal`, `fast` | `normal` | `normal`: imagen idéntica bit a bit a la referencia (si no hay variables `PS2_FAST_*` sueltas en el entorno: con alguna, el log dice `Modo: custom`). `fast`: perfil rápido (`PS2_FAST_GFX=1`), **no exacto**: texturas sin mipmaps ni filtro y sin lectura de la GPU para el punto del sol (el destello de lente se ve siempre). |
| `--fps` | `native`, `50`, `60`, `120`, `180`, `240`, `unlimited` | `native` | Límite de cuadros. Solo cambia algo con ventana. Ver abajo. |

Una opción dada en la línea de comandos manda sobre la variable de entorno equivalente (`PS2_FAST_GFX`, `PS2_NO_LIMIT`, `PS2_FPS_CAP`) y sobre `switches.txt`. Sin la opción valen las variables, como antes. `ps2run --help` muestra este resumen.

## Niveles de `--fps`

| Valor | Qué hace | Variable que fija |
|---|---|---|
| `native` | El reloj nativo de la PS2 (50 o 60 Hz) con el sonido que lo ajusta. Es lo que pasa al abrirlo sin opciones. | `PS2_NO_LIMIT=0`, `PS2_FPS_CAP=0` |
| `50`, `60`, `120`, `180`, `240` | Tope fijo a ese valor, con el reloj como único ritmo: un cuadro cada 1/n s. Un tope igual al nativo del juego (50 en PAL, 60 en NTSC) cuenta como `native`. Con otro valor el sonido sale desfasado (como en `unlimited`). Si el equipo no llega al tope, el tope no sube nada. | `PS2_NO_LIMIT=0`, `PS2_FPS_CAP=<n>` |
| `unlimited` | Sin límite. También se acepta `unlocked`. El sonido sale desfasado. | `PS2_NO_LIMIT=1`, `PS2_FPS_CAP=0` |

Con un tope por encima de 60 la presentación pasa a modo inmediato en Direct3D 12 (como con `unlimited`), porque en modo buzón la ventana puede esperar al refresco del monitor. En un monitor de 60 Hz eso puede dar cortes en la imagen (tearing; no se comprobó).

**Lo medido en la PC de desarrollo (i7-7500U, ventana, pantalla de título, 1500 cuadros, F-0089; una consulta WMI informó 60 Hz de refresco):** `native` 50,0 a 50,2 f/s; `50` 50,0 a 50,1 (igual al nativo de ese juego PAL: usa el camino nativo); `60` **60,0** (el tope aplicado por el reloj); `120`, `180`, `240` y `unlimited` dieron todos **60,0 en régimen**: el hilo de ventana queda ocupado el 100 % del tiempo y la emulación espera por él, así que en esa PC el techo con ventana no es el tope (el hilo de ventana está saturado; la causa no se comprobó: ¿la presentación a 60 Hz?, ¿el límite de la GPU?). Por eso **los topes de 120, 180 y 240 no se pudieron verificar** (necesitan un monitor de más de 60 Hz); la lógica es la misma que la del tope de 60, que sí se midió exacto. Sin ventana (`PS2_THREADS=1`) `unlimited` pasa de 100 f/s: ese techo es solo de la ventana. La causa del techo de 60 con ventana (¿el refresco del monitor?) no se comprobó.

## Las cuatro combinaciones habituales

| Combinación | Para quién |
|---|---|
| `normal` + `native` | El juego tal cual, a su velocidad original. Es lo que pasa al abrirlo sin opciones. |
| `normal` + `unlimited` | Equipo moderno que sobra velocidad: medido más de 100 cuadros por segundo sin perder exactitud en una i7-7500U sin ventana (headless); en otros equipos puede variar. |
| `fast` + `native` | Pensado para PC modestas: el perfil rápido rindió +25 % en la i7-7500U, pero **no se probó en una PC modesta real** (2 núcleos, Intel HD 4000). |
| `fast` + `unlimited` | La máxima velocidad; pruebas de rendimiento. |

## Variables sueltas del perfil rápido (para pruebas)

`PS2_FAST_GFX=1` activa las cuatro piezas. Cada una se puede forzar aparte (`1` enciende, `0` apaga):
`PS2_FAST_LVL0` (solo el nivel 0 de mipmap), `PS2_FAST_NOWRAP` (sin modo de borde de textura),
`PS2_FAST_NEAREST` (`0` apagado, `1` texel bajo el punto, `2` primer tap) y `PS2_FAST_SKIP8X8` (no leer el rectángulo 8×8 de profundidad del sol).
Con alguna de ellas en `1` y sin `--mode fast`, el log dice `Modo: custom`: no es exacto.

Cifras medidas y límites: `docs/re/FINDINGS.md`, F-0086 a F-0089.

## Opciones de imagen y sonido (F-0098)

Todas están **apagadas por defecto en `ps2run`**: sin ellas, el juego es idéntico a lo de siempre (450/450 capturas, mismos ciclos, mismo sonido bit a bit; ver `docs/re/FINDINGS.md` F-0098).

| Opción | Valores | Variable | Qué hace |
|---|---|---|---|
| `--widescreen` | (sin valor) | | Pantalla ancha 16:9. El propio juego dibuja en ancho (el runtime se lo anuncia en la configuración de la consola): fondos, marcadores y menús ocupan todo el ancho y los personajes no se estiran. No cambia nada del cálculo del juego. |
| `--res-scale` | `1`, `2`, `3`, `4` | `PS2_SCALE` | Resolución interna: 1x es la de la PS2. Más alto da bordes más finos y cuesta mucha GPU. **En la GeForce 940MX de pruebas, 2x y 3x perdieron el dispositivo gráfico en la pelea de Hyoga (fotograma ~6380 y ~6840) y la imagen se quedó negra**: pensado para una GPU potente. |
| `--audio-hd` | (sin valor) | `PS2_AUDIO_HD=1` | Audio HD: lo que llega al altavoz se mezcla en `float32` con interpolación Catmull-Rom (en vez de la línea recta del chip) y un limitador suave en lugar del recorte de 16 bits. El chip de sonido de la consola (voces, envolventes, reverb, memoria de sonido, avisos al juego) no se toca: el juego ve lo mismo. **No es idéntico a la PS2.** |
| `--fps-counter` | (sin valor) | `PS2_FPS_COUNTER=1` | Contador de cuadros por segundo arriba a la izquierda de la ventana, una vez por segundo. Por lectura del código (no probado en pantalla), se esconde mientras el menú rápido (F1) o un aviso están abiertos. |

**El launcher trae el contador de FPS ENCENDIDO por defecto** (a pedido del usuario): como se dibuja encima de la imagen, lo que sale por el launcher no es idéntico en píxeles a la referencia mientras esté marcado; para capturas exactas se desmarca. Los perfiles no guardan el contador. El launcher tiene los cuatro (casillas y selector de resolución en la pestaña Jugar) y un perfil «HD (GPU potente)» con 16:9, 2x y audio HD. Con `--res-scale` mayor que 1 el launcher avisa del riesgo.

## Texturas HD y vista nítida (F-0099)

| Opción | Variable | Qué hace |
|---|---|---|
| `--sharp-upscale` | `PS2_LOOK=sharp_edges` (`PS2_SHARP_UPSCALE` no la lee nadie) | Fuerza para la corrida la vista «Sharp + smooth edges» de la ventana (agranda con cúbica Catmull-Rom, afila bordes y suaviza escaleras). **Ya es la vista por defecto**; la opción solo sirve para fijarla por encima de `keys.ini`. F2 en el juego cambia de vista. |
| `--dump-textures <carpeta>` | `PS2_TEX_DUMP=<carpeta>` | Escribe cada textura la primera vez que se dibuja, como `<clave>.png` más `textures_index.tsv`. Seguro: no cambia la emulación. |
| `--load-textures <carpeta>` | `PS2_TEX_OVERRIDES=<carpeta>` | Carga los `.png` de esa carpeta **cuyo tamaño o fecha difieren de los del índice** (los que editaste), a 1x o agrandados 2x, 4x u 8x. `PS2_TEX_HOT_RELOAD=1` vuelve a mirar cada 120 cuadros. |

En el launcher: casillas «Nitidez de ventana», «Volcar texturas» y «Cargar texturas»; la carpeta es `textures` junto a la memory card.

**Pasos rápidos para mejorar texturas sin saber de 3D:**
1. Marca «Volcar texturas» (o `ps2run ... --dump-textures textures`), juega las escenas que quieras mejorar y cierra. Aparecen los `.png` (en las pruebas, 564 en una partida de 9000 cuadros).
2. Pasa los `.png` que quieras mejorar por Upscayl o chaiNNer (escala 2x o 4x; se acepta 2x, 4x u 8x). **Conserva el nombre del archivo** (la clave de contenido) y el formato PNG RGBA. Se probó la carga a 2x con un agrandado propio; no se probó ninguna de esas dos herramientas.
3. Deja en la carpeta **solo los archivos que editaste** además del `textures_index.tsv`: cargar un `.png` sin cambios no siempre reproduce la imagen original (en una prueba, 11 archivos sin editar cambiaron 70 de 180 capturas).
4. Marca «Cargar texturas» (o `--load-textures textures`). Se pueden usar las dos casillas a la vez.

**Límites:** los nombres son las claves de contenido de este runtime; **no sirven los packs de PCSX2** (otros hashes). Las capturas de pantalla y las páginas de texto dinámico no se deben editar. La música propia (`--custom-bgm`) **no está implementada** (queda para después de la v1.0.0; ver F-0099 en `docs/re/FINDINGS.md`).

## FPS suavizados: `--smooth-fps` (F-0100)

Sin esta opción, `--fps 60` (o más) **acelera el juego**: cada cuadro emulado es un VBlank. Medido con una pelea Hyoga contra Hyoga: la RAM completa del juego a los 6200 fotogramas es idéntica con `--fps native` y con `--fps 60`; solo cambia el tiempo de pared. Con `--fps 60` el sonido tuvo 97 cortes y 5,43 s de silencio.

| Opción | Variable | Qué hace |
|---|---|---|
| `--smooth-fps` | `PS2_SMOOTH_FPS=1` | Apagada por defecto. Con `--fps 60`, `120`, `180`, `240` o `unlimited`: el juego, el sonido y los controles siguen al reloj de la consola (1x). La ventana muestra los cuadros que hace el juego. **No sube los cuadros por segundo en pantalla.** Con `native` o `50` no hace nada (lo avisa en el registro). Solo en ventana. |

- Con `--fps-counter`, el contador muestra las imágenes nuevas por segundo y, entre paréntesis, los fotogramas del juego. En partes de la pelea el juego cambia la imagen menos de 50 veces por segundo.
- `PS2_SMOOTH_LOG=1` escribe una línea por segundo con esas dos cifras.
- **QTE:** en el de resurrección de Atena (pelea Hyoga contra Hyoga), con entrada scriptada, el juego responde igual con y sin la opción (RAM idéntica). No mide la reacción de una persona. No se probaron otros QTE.
- **Bajones que esta opción no arregla** (pasan igual en nativo en la PC de pruebas, GeForce 940MX; mejora pendiente, ver el roadmap del README): pilar destruido 27–35 f/s (con cuadros de hasta ~80–100 ms), menú principal 35–42, selección de personaje 40–42, título 36–38.
- **No verificado:** topes de 120 Hz o más en pantalla (el monitor de pruebas es de 60 Hz) y la combinación con `--res-scale 2` o más.
