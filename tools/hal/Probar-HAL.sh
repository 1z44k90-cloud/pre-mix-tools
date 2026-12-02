#!/bin/bash
set -eu
cd "$(dirname "$0")"
shasum -a 256 -c SHA256SUMS
if [[ "$(uname -m)" != x86_64 || "$(sw_vers -productVersion)" != 13.* ]]; then
  echo "Para este ensayo usa el Mac Intel con Ventura."; exit 3
fi
if ! pmset -g batt | grep -q "AC Power"; then
  echo "Conecta el Mac a corriente y vuelve a ejecutar."; exit 3
fi
out=$(mktemp -d ./resultado-HAL-XXXXXX)
{ sw_vers; uname -m; sysctl -n machdep.cpu.brand_string; pmset -g batt; cat REVISION.txt; } > "$out/sistema.txt"
status=0
caffeinate -i ./nacf_hal > "$out/bloques.csv" 2> "$out/informe.txt" || status=$?
echo "$status" > "$out/codigo.txt"
pmset -g batt >> "$out/sistema.txt"
tar -czf "$out.tar.gz" "$out"
echo "Código $status. Adjunta $out.tar.gz al Issue 15."
exit "$status"
