#!/bin/bash
# Run from the extracted artifact. System utilities only.
set -u
cd "$(dirname "$0")" || exit 2
if [[ $# != 1 ]]; then
  echo "Uso: bash nacf-diagnose.sh 1|2|3|4"
  echo "1: 44100/64/32; 2: 48000/64/32; 3: 48000/64/24; 4: 48000/128/24"
  exit 2
fi
case "$1" in
  1) rate=44100; block=64; window=32 ;;
  2) rate=48000; block=64; window=32 ;;
  3) rate=48000; block=64; window=24 ;;
  4) rate=48000; block=128; window=24 ;;
  *) echo "Selecciona 1, 2, 3 o 4."; exit 2 ;;
esac
shasum -a 256 -c SHA256SUMS || exit 2
if [[ "$(uname -m)" != x86_64 || "$(sw_vers -productVersion)" != 13.* ]]; then
  echo "Esta repetición requiere Intel con macOS Ventura 13."; exit 2
fi
power="$(pmset -g batt)" || exit 2
if ! printf '%s\n' "$power" | grep -q "AC Power"; then
  echo "Conecta el cargador y verifica que el Mac recibe corriente."; exit 2
fi
folder="diagnostico-$rate-$block-$window-$(date +%Y%m%d-%H%M%S)"
mkdir "$folder" || exit 2
{
  sw_vers
  sysctl -n machdep.cpu.brand_string
  printf '%s\n' "$power"
  pmset -g custom
  cat REVISION.txt
} > "$folder/sistema.txt"
echo "Prueba de 10 minutos. Deja el Mac conectado, abierto y sin iniciar otras tareas."
caffeinate -i ./nacf_benchmark --diagnose "$rate" "$block" "$window" 600 > "$folder/mediciones.csv" 2> "$folder/resumen.txt"
result=$?
printf '%s\n' "$result" > "$folder/exit-status.txt"
pmset -g batt >> "$folder/sistema.txt"
cp REVISION.txt SHA256SUMS "$folder/"
tar -czf "$folder.tar.gz" "$folder"
echo "Resultado $result. Adjunta $folder.tar.gz al Issue 15."
echo "Si macOS bloqueó la ejecución, adjunta también el mensaje exacto."
exit "$result"
