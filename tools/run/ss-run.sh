#!/usr/bin/env bash
# Corre el port ya compilado (sin recompilar) con una entrada scriptada y registra las entradas del EE.
# Uso (Git Bash):  bash tools/run/ss-run.sh <etiqueta> <cuadros> <captura-cada-N> [--press cuadro:boton[:cuadros]]...
#   SS_ROOT (opcional) carpeta de ps2-native-recomp; por defecto /c/ss-exp/ps2-native-recomp.
#   SS_BIN  (opcional) ps2run a usar; por defecto $SS_ROOT/build/native-saintseiya/ps2run(.exe). Sirve para medir una compilacion aparte (build-thinlto, build-pgo).
#   SS_OUT  (opcional) carpeta de salida; por defecto /c/ss-exp/runs.
# Salida en $SS_OUT/<etiqueta>/: shots/*.ppm (capturas, NO versionar), trace.txt (entradas del EE por dispatch(); requiere el parche
# patches/ps2-native-recomp/trace-dispatch-entries.patch), run.log y card.ps2 (memory card nueva en cada corrida).
# Con ps2run directo, 3000 fotogramas tardan ~10 s (los minutos de port.sh son la compilacion).
# Receta que llega al titulo: ver docs/HANDOFF.md ("Cómo correr rápido").
set -euo pipefail
[ $# -ge 3 ] || { sed -n '2,10p' "$0" >&2; exit 2; }
TAG="$1"; FRAMES="$2"; EVERY="$3"; shift 3
SS_ROOT="${SS_ROOT:-/c/ss-exp/ps2-native-recomp}"
SS_OUT="${SS_OUT:-/c/ss-exp/runs}"
SS_BIN="${SS_BIN:-$SS_ROOT/build/native-saintseiya/ps2run}"
# La etiqueta nombra una carpeta que se BORRA y recrea: solo letras, digitos, '.', '_' y '-', sin empezar con punto (nada de "", "." ni "..").
[[ "$TAG" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || { echo "etiqueta invalida: '$TAG' (letras, digitos, . _ -; no vacia ni con '..' al inicio)" >&2; exit 2; }
case "$SS_OUT" in /?*) ;; *) echo "SS_OUT debe ser una ruta ABSOLUTA y no la raiz (recibi: '$SS_OUT')" >&2; exit 2 ;; esac   # (el script hace cd despues)
RUN="$SS_OUT/$TAG"
[ -x "$SS_BIN" ] || [ -x "$SS_BIN.exe" ] || { echo "falta compilar: ejecutá tools/run/ss-port.sh" >&2; exit 1; }
rm -rf "$RUN"; mkdir -p "$RUN/shots"
export PS2_TRACE_ENTRIES="$RUN/trace.txt"
cd "$SS_ROOT"
# SS_THREADS=1: solo quita --frames-dir (sin capturas); <captura-cada-N> se ignora. OJO: NO activa hilos. Sin ventana el juego corre en UN hilo
# salvo que se exporte PS2_THREADS=1 (host/main.cpp), que funciona con o sin --frames-dir. Para medir velocidad con hilos: PS2_THREADS=1 (F-0028).
if [ "${SS_THREADS:-0}" = "1" ]; then CAPTURE=(); else CAPTURE=(--frames-dir "$RUN/shots" --frame-every "$EVERY"); fi
exec "$SS_BIN" "$SS_ROOT/games/saintseiya/disc/SLES_532.01" \
  --disc "$SS_ROOT/games/saintseiya/disc.iso" --memcard "$RUN/card.ps2" \
  --frames "$FRAMES" "${CAPTURE[@]}" "$@" > "$RUN/run.log" 2>&1
