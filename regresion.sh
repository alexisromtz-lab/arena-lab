#!/bin/sh
# Regresión canónica de atcoder.py: diez rutas, un código por ruta.
#
# Hasta el 28-nov-2026 esta lista vivía en la prosa del README y en la memoria de quien
# la corrió: una secuencia publicada que nadie podía volver a producir. Es el mismo
# defecto que el sello sin lector, en su tercera instancia. Aquí queda el lector.
#
# Hermética: caché y log en un desechable, así que no toca la red ni el registro vivo.
# El manifiesto de custodia sella el log REAL, de modo que las dos escrituras del
# desechable pasan por la rama NO_MEDIDO (avisa y anexa) — que es justo lo que hay que
# ejercitar: el registro vivo no se contamina y el código no cambia por ello.
set -u
AQUI=$(cd "$(dirname "$0")" && pwd)
ESPERADO="2 0 3 0 4 5 0 6 2 0"
VIVO="$AQUI/predicciones.jsonl"
TMP=$(mktemp -d "${TMPDIR:-/tmp}/arena-reg.XXXXXX")
trap 'rm -rf "$TMP"' EXIT INT TERM

mkdir -p "$TMP/cache"
if [ -d "$HOME/.cache/arena-lab" ]; then
  cp -R "$HOME/.cache/arena-lab/." "$TMP/cache/"
  touch "$TMP"/cache/*.json            # TTL vencido = descarga: se refresca la copia
else
  echo "sin caché en ~/.cache/arena-lab: la primera ruta pediría red" >&2
fi
ARENA_CACHE="$TMP/cache"
ARENA_LOG="$TMP/predicciones.jsonl"
export ARENA_CACHE ARENA_LOG

antes=""
[ -f "$VIVO" ] && antes=$(head -1 "$VIVO" | shasum -a 256 | cut -c1-8)

seq=""
n=0
caso() {
  n=$((n + 1))
  descripcion=$1
  shift
  ( cd "$AQUI" && python3 atcoder.py "$@" ) >"$TMP/salida.$n" 2>&1
  rc=$?
  seq="$seq $rc"
  printf '  %2d  RC %d  %s\n' "$n" "$rc" "$descripcion"
}

echo "regresión · $AQUI · log y caché en $TMP"
caso "predecir sin --minutos (uso)"                     predecir abc486_d
caso "predecir abc486_d (escritura 1)"                  predecir abc486_d --minutos 25 --cota 10 --complejidad implementacion
caso "predecir problema inexistente (sin terreno)"      predecir abc486_z --minutos 10
caso "listar terreno (solo lectura)"                    listar --n 1
caso "predecir de nuevo el mismo (ya abierta)"          predecir abc486_d --minutos 30
caso "veredicto de algo nunca predicho (sin prediccion)" veredicto abc486_e --resultado AC --minutos 10
caso "veredicto abc486_d (escritura 2)"                 veredicto abc486_d --resultado AC --minutos 38
caso "veredicto repetido (ya cerrada)"                  veredicto abc486_d --resultado AC --minutos 40
caso "cota sin --universo (uso)"                        cota 35 1010
caso "estado (solo lectura)"                            estado

echo
echo "secuencia   :$seq"
echo "publicada   : $ESPERADO"

fallo=0
if [ "$seq" != " $ESPERADO" ]; then
  echo "DIFERENCIA · se imprime la salida de cada ruta que no cuadra" >&2
  fallo=1
  i=0
  for esperado in $ESPERADO; do
    i=$((i + 1))
    obtenido=$(echo "$seq" | cut -d' ' -f$((i + 1)))
    if [ "$obtenido" != "$esperado" ]; then
      echo "--- ruta $i: esperado RC $esperado, obtenido RC $obtenido" >&2
      sed 's/^/    /' "$TMP/salida.$i" >&2
    fi
  done
fi

despues=""
[ -f "$VIVO" ] && despues=$(head -1 "$VIVO" | shasum -a 256 | cut -c1-8)
filas=$(wc -l < "$ARENA_LOG" | tr -d ' ')
echo "desechable  : $filas filas (esperado 2: una predicción y su veredicto)"
[ "$filas" = "2" ] || { echo "DIFERENCIA · el desechable no tiene 2 filas" >&2; fallo=1; }
echo "registro vivo: línea 1 ${antes:-NO_MEDIDO} → ${despues:-NO_MEDIDO}"
[ "$antes" = "$despues" ] || { echo "ROJO · la regresión escribió en el registro vivo" >&2; fallo=1; }

[ "$fallo" = "0" ] && echo "VERDE · 10/10 · registro vivo intacto"
exit "$fallo"
