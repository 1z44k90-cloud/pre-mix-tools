#!/bin/bash
set -eu
cd "$(dirname "$0")"
shasum -a 256 -c SHA256SUMS
[[ "$(uname -m)" == x86_64 && "$(sw_vers -productVersion)" == 13.* ]] || { echo 'Se requiere Ventura Intel'; exit 3; }
on_ac() { pmset -g batt | grep -q 'AC Power'; }
on_ac || { echo 'Conecta el cargador'; exit 3; }
out=$(mktemp -d ./HAL-sostenido-XXXXXX)
cp REVISION.txt "$out/"
{ sw_vers; sysctl -n machdep.cpu.brand_string; pmset -g batt; } > "$out/sistema.txt"
rc=0
for sec in 2 600; do
  echo "ABBA, cuatro segmentos de $sec s. Mantén el Mac abierto y conectado."
  on_ac || { rc=3; break; }
  caffeinate -i ./nacf_hal --qualify 44100 64 32 "$sec" > "$out/bloques-$sec.csv" 2> "$out/informe-$sec.txt" || rc=$?
  echo "$rc" > "$out/codigo-$sec.txt"
  pmset -g batt >> "$out/sistema.txt"
  [[ "$rc" == 0 ]] || break
  on_ac || { rc=3; break; }
done
echo "$rc" > "$out/codigo-final.txt"
tar -czf "$out.tar.gz" "$out"
echo "Resultado $rc. Adjunta $out.tar.gz al Issue 15."
exit "$rc"
