#!/usr/bin/env bash
# Final render of the 'Real Life vs GTA 6' test: 4 gags x 4 s, 720x1280, every 2nd frame (50 fps).
#   scene/render_gta.sh <work_dir> [W H samples step]
set -euo pipefail
OUT=${1:?work dir}; W=${2:-720}; H=${3:-1280}; SPP=${4:-16}; STEP=${5:-2}
cd "$(dirname "$0")/.."
for G in taxi shop roof traffic; do
  D=$OUT/$G; mkdir -p "$D"
  echo "== build $G"; python3 scene/gta_short.py build $G "$D" | grep -E "saved|Error" || true
  rm -f "$D"/f_*.png
  echo "== render $G"; python3 scene/gta_short.py render $G "$D" 1 400 "$W" "$H" "$SPP" "$STEP" > "$D/render.log" 2>&1
  echo "== frames $G: $(ls "$D"/f_*.png | wc -l)"
done
echo "== done"
