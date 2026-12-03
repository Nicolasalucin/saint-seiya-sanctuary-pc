#!/usr/bin/env bash
# Prepara el runtime (ps2-native-recomp en el commit base + patches/ps2-native-recomp/SERIES) en $SS_ROOT. Idempotente.
# Uso (Git Bash):  SS_ROOT=/c/ruta/ps2-native-recomp bash tools/run/setup-runtime.sh
#   SS_ROOT      carpeta destino; por defecto /c/ss-exp/ps2-native-recomp.
#   SS_UPSTREAM  origen del clon; por defecto https://github.com/exoteric33/ps2-native-recomp (MIT).
# Reglas: si $SS_ROOT ya tiene el runtime (scripts/port.sh) NO se toca (puede ser un arbol de trabajo con cambios); si existe y no
# esta vacio sin ser el runtime, se rechaza; si no existe, se clona, se pasa al commit base y se aplican los parches en el orden de SERIES.
set -euo pipefail
here="$(cd "$(dirname "$0")/../.." && pwd)"
SS_ROOT="${SS_ROOT:-/c/ss-exp/ps2-native-recomp}"
UPSTREAM="${SS_UPSTREAM:-https://github.com/exoteric33/ps2-native-recomp}"
BASE=998cbc1
SERIES="$here/patches/ps2-native-recomp/SERIES"
[ -f "$SERIES" ] || { echo "falta $SERIES" >&2; exit 1; }
if [ -f "$SS_ROOT/scripts/port.sh" ]; then
  echo "[setup-runtime] ya existe el runtime en $SS_ROOT: no se toca"
  exit 0
fi
if [ -e "$SS_ROOT" ] && [ -n "$(ls -A "$SS_ROOT" 2>/dev/null)" ]; then
  echo "[setup-runtime] $SS_ROOT existe, no esta vacio y no es el runtime: no lo piso" >&2
  exit 1
fi
command -v git >/dev/null || { echo "falta git" >&2; exit 1; }
command -v patch >/dev/null || { echo "falta patch (viene con Git for Windows en usr/bin)" >&2; exit 1; }
mkdir -p "$(dirname "$SS_ROOT")"
tmp="$SS_ROOT.parcial"
[ -e "$tmp" ] && { echo "[setup-runtime] quedo una carpeta a medias: $tmp (borrala a mano y repeti)" >&2; exit 1; }
cleanup() { [ "${ok:-0}" = 1 ] || { echo "[setup-runtime] fallo: borro mi carpeta a medias $tmp" >&2; rm -rf "$tmp"; }; }
trap cleanup EXIT
echo "[setup-runtime] clonando $UPSTREAM"
git -c core.autocrlf=false clone -q "$UPSTREAM" "$tmp"
git -C "$tmp" -c core.autocrlf=false checkout -q "$BASE"
n=0
while IFS= read -r line; do
  case "$line" in ''|'#'*) continue ;; esac
  p="$here/patches/ps2-native-recomp/$line"
  [ -f "$p" ] || { echo "[setup-runtime] falta el parche $line" >&2; exit 1; }
  patch -p1 -d "$tmp" --no-backup-if-mismatch -s < "$p" || { echo "[setup-runtime] fallo el parche $line" >&2; exit 1; }
  n=$((n + 1))
done < "$SERIES"
rmdir "$SS_ROOT" 2>/dev/null || true  # si el usuario creo la carpeta vacia, mv meteria la nueva ADENTRO
mv "$tmp" "$SS_ROOT"
ok=1
echo "[setup-runtime] listo: base $BASE y $n parches en $SS_ROOT"
