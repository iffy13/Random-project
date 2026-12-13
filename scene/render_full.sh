#!/usr/bin/env bash
# Build, render and assemble the full cut (2000 -> 2026 -> 2050) at preview quality.
#   scene/render_full.sh <work_dir> [W H samples]
# Output: <work_dir>/full_100fps.mp4 and full_30fps.mp4 (synced sound, year labels, title, end hold).
set -euo pipefail
OUT=${1:?work dir}; W=${2:-360}; H=${3:-640}; SPP=${4:-8}
cd "$(dirname "$0")/.."
FONT=/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf
SANS=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf
declare -A DUR=([2000]=7.3 [2026]=8.3 [2050]=4.6)
for Y in 2000 2026 2050; do
  D=$OUT/s$Y; mkdir -p "$D"
  echo "== build $Y"; python3 scene/scene$Y.py build "$D" "$W" "$H" "$SPP" | grep -E "saved|Error" || true
  N=$(python3 -c "print(int(round(${DUR[$Y]}*100)))")
  echo "== render $Y ($N frames)"; rm -f "$D"/f_*.png
  python3 scene/scene$Y.py render "$D" 1 "$N" "$W" "$H" "$SPP" > "$D/render.log" 2>&1
  echo "== frames $Y: $(ls "$D"/f_*.png | wc -l)"
  python3 scene/make_audio_2000.py "$D/events_$Y.json" "$D/audio.wav" "${DUR[$Y]}"
  LBL="drawtext=fontfile=$FONT:text='$Y':fontsize=$((H/10)):fontcolor=white:borderw=$((H/128)):bordercolor=black:x=(w-text_w)/2:y=$((H/16))"
  ffmpeg -y -loglevel error -framerate 100 -i "$D/f_%04d.png" -i "$D/audio.wav" -vf "$LBL,format=yuv420p" \
    -c:v libx264 -crf 16 -r 100 -c:a pcm_s16le -shortest "$D/seg.mkv"
done
# title over the start of 2000, 1 s hold on the very last frame, then join
TITLE="drawtext=fontfile=$SANS:text='ONE LAST KERNEL':fontsize=$((H/22)):fontcolor=yellow:borderw=$((H/160)):bordercolor=black:x=(w-text_w)/2:y=h*0.80:enable='lt(t,1.2)'"
ffmpeg -y -loglevel error -i "$OUT/s2000/seg.mkv" -vf "$TITLE" -c:v libx264 -crf 16 -c:a copy "$OUT/s2000/seg_t.mkv"
ffmpeg -y -loglevel error -i "$OUT/s2050/seg.mkv" -vf "tpad=stop_mode=clone:stop_duration=1" -af "apad=pad_dur=1" -c:v libx264 -crf 16 -c:a pcm_s16le "$OUT/s2050/seg_t.mkv"
printf "file '%s'\nfile '%s'\nfile '%s'\n" "$OUT/s2000/seg_t.mkv" "$OUT/s2026/seg.mkv" "$OUT/s2050/seg_t.mkv" > "$OUT/list.txt"
ffmpeg -y -loglevel error -f concat -safe 0 -i "$OUT/list.txt" -c:v libx264 -crf 16 -pix_fmt yuv420p -c:a aac -b:a 160k "$OUT/full_100fps.mp4"
ffmpeg -y -loglevel error -i "$OUT/full_100fps.mp4" -vf fps=30 -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a copy "$OUT/full_30fps.mp4"
ls -la "$OUT"/full_*.mp4
echo "== done"
