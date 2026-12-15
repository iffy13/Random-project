#!/usr/bin/env bash
# Resume an interrupted scene/render_gta.sh run: keeps finished frames, renders only what's missing, then assembles.
#   scene/resume_gta.sh <work_dir> [W H samples step]
set -uo pipefail
OUT=${1:?work dir}; W=${2:-720}; H=${3:-1280}; SPP=${4:-16}; STEP=${5:-2}
cd "$(dirname "$0")/.."
for G in taxi shop roof traffic; do
  D=$OUT/$G; mkdir -p "$D"
  [ -f "$D/gta_$G.blend" ] || { echo "== build $G"; python3 scene/gta_short.py build $G "$D" | grep -E "saved|Error"; }
  find "$D" -name "f_*.png" -size -2k -delete
  n=$(ls "$D"/f_*.png 2>/dev/null | wc -l)
  if [ "$n" -lt 200 ]; then
    echo "== render $G (have $n/200)"
    python3 scene/gta_short.py render $G "$D" 1 400 "$W" "$H" "$SPP" "$STEP" >> "$D/render.log" 2>&1
  fi
  echo "== frames $G: $(ls "$D"/f_*.png | wc -l)"
done
scene/assemble_gta.sh "$OUT" > "$OUT/assemble.log" 2>&1
mkdir -p renders
cp "$OUT/gta_test_clean.mp4" renders/gta_test_clean.mp4
cp "$OUT/gta_test_SAMPLE_watermarked.mp4" renders/gta_test_SAMPLE_watermarked.mp4
echo "== done"
