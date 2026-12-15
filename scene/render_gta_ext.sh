#!/usr/bin/env bash
# Long cut (9 s per situation): reuse the frames of the 4 s render, render only the two new aftermath windows.
#   scene/render_gta_ext.sh <old_work_dir> <new_work_dir> [W H samples]
#   old frame n (1-200) -> new n; old frame n (201-400) -> new n+250; render new 201-450 and 651-900 (every 2nd frame).
set -uo pipefail
OLD=${1:?old work dir}; NEW=${2:?new work dir}; W=${3:-720}; H=${4:-1280}; SPP=${5:-16}
cd "$(dirname "$0")/.."
for G in taxi shop roof traffic; do
  D=$NEW/$G; mkdir -p "$D"
  [ -f "$D/gta_$G.blend" ] || { echo "== build $G"; python3 scene/gta_short.py build $G "$D" "$W" "$H" "$SPP" | grep -E "saved|deviation|Error"; }
  for f in "$OLD/$G"/f_*.png; do
    n=$((10#$(basename "$f" .png | cut -d_ -f2)))
    m=$n; [ "$n" -gt 200 ] && m=$((n + 250))
    t=$(printf "%s/f_%04d.png" "$D" "$m"); [ -f "$t" ] || cp "$f" "$t"
  done
  find "$D" -name "f_*.png" -size -2k -delete
  echo "== render $G aftermaths (have $(ls "$D"/f_*.png | wc -l)/450)"
  python3 scene/gta_short.py render $G "$D" 201 450 "$W" "$H" "$SPP" 2 >> "$D/render.log" 2>&1
  python3 scene/gta_short.py render $G "$D" 651 900 "$W" "$H" "$SPP" 2 >> "$D/render.log" 2>&1
  echo "== frames $G: $(ls "$D"/f_*.png | wc -l)/450"
done
scene/assemble_gta.sh "$NEW" > "$NEW/assemble.log" 2>&1
mkdir -p renders
cp "$NEW/gta_test_clean.mp4" renders/gta_test_long_clean.mp4
cp "$NEW/gta_test_SAMPLE_watermarked.mp4" renders/gta_test_long_SAMPLE_watermarked.mp4
echo "== done"
