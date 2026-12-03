#!/usr/bin/env bash
# Corre un script con la afinidad del PROCESO limitada a una mascara de procesadores logicos (emula una CPU con menos hilos).
# Uso (Git Bash en Windows):  bash tools/run/affinity-run.sh <mascara-hex> <script.sh> [argumentos...]
#   Ejemplo:  PS2_THREADS=1 SS_THREADS=1 bash tools/run/affinity-run.sh 0x3 /c/ss-exp/patchbase/shun_run.sh etiqueta 20
# Por que no PS2_AFFINITY: esa variable solo fija los tres hilos principales; los auxiliares (tiles, envio a la GPU) quedarian libres.
# `start /affinity` fija la mascara al crear el proceso y los hijos (ss-run.sh, ps2run) la heredan; las variables de entorno pasan.
# Mapa de ESTA PC (i7-7500U, GetLogicalProcessorInformationEx): nucleo 0 = 0x3, nucleo 1 = 0xC; 0xF = 2C/4T, 0x5 = 2C/2T sin SMT, 0x3 = 1C/2T.
# Ojo: std::thread::hardware_concurrency() sigue valiendo 4 con cualquier mascara (comprobado); solo GetProcessAffinityMask la refleja.
# `start /wait` NO devuelve el codigo de salida del programa: el modo interno (--inner) lo escribe en un archivo y este script lo lee,
# de modo que sale con el codigo del script (o 125 si no se pudo leer). Usa el bash que lo esta ejecutando (no el bash.exe de WSL).
set -uo pipefail
if [ "${1:-}" = "--inner" ]; then   # lo lanza `start`, ya con la afinidad aplicada
    RCFILE="$2"; SCRIPT="$3"; shift 3
    bash "$SCRIPT" "$@"; echo $? > "$RCFILE"
    exit 0
fi
[ $# -ge 2 ] || { sed -n '2,5p' "$0" >&2; exit 2; }
MASK="${1#0x}"; SCRIPT="$2"; shift 2
[[ "$MASK" =~ ^[0-9A-Fa-f]{1,16}$ ]] || { echo "mascara invalida: '$MASK' (hexadecimal)" >&2; exit 2; }
[ "$((16#$MASK))" -ne 0 ] || { echo "mascara invalida: 0 (ningun procesador)" >&2; exit 2; }
[ -f "$SCRIPT" ] || { echo "no existe el script: $SCRIPT" >&2; exit 2; }
RCFILE="$(mktemp)"; rm -f "$RCFILE"
SELF="$(cd "$(dirname "$0")" && pwd)/$(basename "$0")"
cmd.exe //c start //affinity "$MASK" //b //wait "" "$(cygpath -w "$BASH")" "$SELF" --inner "$(cygpath -m "$RCFILE")" "$SCRIPT" "$@"
[ -s "$RCFILE" ] || { echo "affinity-run: no se pudo leer el codigo de salida del script" >&2; exit 125; }
RC="$(tr -d '\r\n' < "$RCFILE")"; rm -f "$RCFILE"
exit "$RC"
