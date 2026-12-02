#!/bin/bash
# Ejecutar con bash desde Descargas. Reutiliza el ZIP del ensayo ya aprobado.
set -eu
cd ~/Downloads
out=$(mktemp -d ./HAL-48k-XXXXXX)
cd "$out"
if [[ -f ../nacf-hal-sostenido-intel.zip ]]; then
  unzip -q ../nacf-hal-sostenido-intel.zip HAL.tar.gz
else
  cp ../nacf-hal-sostenido-intel/HAL.tar.gz .
fi
echo '50c1301c4899ab3ea13634215f2bb79bc0a8fc347d936f343253b19260d300a1  HAL.tar.gz' | shasum -a 256 -c -
tar -xzf HAL.tar.gz
shasum -a 256 -c SHA256SUMS
[[ "$(uname -m)" == x86_64 && "$(sw_vers -productVersion)" == 13.* ]] || exit 3
mkdir evidencia
cp REVISION.txt evidencia/
{ sw_vers; sysctl -n machdep.cpu.brand_string; } > evidencia/sistema.txt
trial() {
  local n=$1 w=$2 sec=$3 tag="48000-$1-$2-$3" status=0
  pmset -g batt > "evidencia/$tag-inicio.txt"
  if grep -q 'AC Power' "evidencia/$tag-inicio.txt"; then
    echo "48000 Hz / $n / $w ms: cuatro segmentos de $sec s"
    caffeinate -i ./nacf_hal --qualify 48000 "$n" "$w" "$sec" > "evidencia/$tag.csv" 2> "evidencia/$tag.log" || status=$?
    echo "$status" > "evidencia/$tag-exit.txt"
    if [[ $status == 0 ]]; then
      grep -Fxq 'device=Built-in Output' "evidencia/$tag.log" || status=2
    fi
  else
    status=3
  fi
  pmset -g batt > "evidencia/$tag-fin.txt"
  grep -q 'AC Power' "evidencia/$tag-fin.txt" || status=3
  echo "$status" > "evidencia/$tag-estado.txt"
  return "$status"
}
prod=0
trial 64 32 2 || prod=$?
for b in 64 128; do trial "$b" 24 2 || echo "Referencia experimental pendiente ($b)."; done
if [[ $prod == 0 ]]; then trial 64 32 600 || prod=$?; fi
echo "$prod" > evidencia/produccion.txt
tar -czf "../${PWD##*/}-evidencia.tar.gz" evidencia
echo "Producción: $prod. Adjunta ${PWD##*/}-evidencia.tar.gz al Issue 15."
exit "$prod"
