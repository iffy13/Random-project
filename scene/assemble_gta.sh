#!/usr/bin/env bash
# Assemble the 'Real Life vs GTA 6' test from rendered frames (50 fps, every 2nd frame of the 100 fps animation).
#   scene/assemble_gta.sh <work_dir>        (expects <work_dir>/<gag>/f_*.png and events_<gag>.json)
# Writes <work_dir>/gta_test_clean.mp4 and <work_dir>/gta_test_SAMPLE_watermarked.mp4
set -euo pipefail
OUT=${1:?work dir}
DUR=${GTA_DUR:-9.0}; SPLIT=${GTA_SPLIT:-4.5}         # per situation: real life 0-SPLIT, GTA SPLIT-DUR
cd "$(dirname "$0")/.."
SANS=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf
H=$(python3 -c "from PIL import Image; import glob; print(Image.open(sorted(glob.glob('$OUT/taxi/f_*.png'))[0]).size[1])")
FS=$((H * 46 / 1280)); BW=$((H * 4 / 1280)); Y=$((H * 70 / 1280))
LIST=$OUT/list.txt; : > "$LIST"
for G in taxi shop roof traffic; do
  D=$OUT/$G
  if [ "${GTA_AUDIO:-5}" -ge 3 ]; then
    python3 -c "import wave; w=wave.open('$D/audio.wav','wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100); w.writeframes(bytes(2*int(44100*$DUR)))"
  elif [ -f "$D/faces_$G.json" ] && [ "${GTA_AUDIO:-5}" = "2" ]; then
    python3 scene/make_audio_gta2.py "$D/events_$G.json" "$D/faces_$G.json" "$D/audio.wav" "$DUR" "$SPLIT"
  else
    python3 scene/make_audio_gta.py "$D/events_$G.json" "$D/audio.wav" "$DUR" "$SPLIT"
  fi
  CAP="drawtext=fontfile=$SANS:text='Situations in Real Life':fontsize=$FS:fontcolor=white:borderw=$BW:bordercolor=black:x=(w-text_w)/2:y=$Y:enable='lt(t,$SPLIT)',drawtext=fontfile=$SANS:text='Situations in GTA 6':fontsize=$FS:fontcolor=white:borderw=$BW:bordercolor=black:x=(w-text_w)/2:y=$Y:enable='gte(t,$SPLIT)'"
  ffmpeg -y -loglevel error -framerate 50 -pattern_type glob -i "$D/f_*.png" -i "$D/audio.wav" \
    -vf "$CAP,format=yuv420p" -c:v libx264 -crf 15 -preset slow -r 50 -c:a pcm_s16le -shortest "$D/seg.mkv"
  echo "file '$D/seg.mkv'" >> "$LIST"
done
if [ "${GTA_AUDIO:-5}" -ge 3 ]; then         # one continuous track under the whole video
  if [ "${GTA_AUDIO:-5}" = "5" ]; then
    python3 scene/make_audio_gta5.py "$OUT" "$OUT/audio_full.wav" "$DUR" "$SPLIT" "${GTA_MELODY:-A}"
  elif [ "${GTA_AUDIO:-5}" = "4" ]; then
    python3 scene/make_audio_gta4.py "$OUT" "$OUT/audio_full.wav" "$DUR" "$SPLIT" "${GTA_MELODY:-A}"
  else
    python3 scene/make_audio_gta3.py "$OUT" "$OUT/audio_full.wav" "$DUR" "$SPLIT"
  fi
  ffmpeg -y -loglevel error -f concat -safe 0 -i "$LIST" -i "$OUT/audio_full.wav" -map 0:v -map 1:a \
    -c:v libx264 -crf 15 -preset slow -pix_fmt yuv420p -c:a aac -b:a 192k -shortest "$OUT/gta_test_clean.mp4"
else
ffmpeg -y -loglevel error -f concat -safe 0 -i "$LIST" -c:v libx264 -crf 15 -preset slow -pix_fmt yuv420p \
  -c:a aac -b:a 192k "$OUT/gta_test_clean.mp4"
fi
# watermarked sample: big see-through IFFY STUDIO tiles drifting diagonally across the frame
W=$(python3 -c "from PIL import Image; import glob; print(Image.open(sorted(glob.glob('$OUT/taxi/f_*.png'))[0]).size[0])")
python3 - "$W" "$H" "$OUT/wm.png" <<'EOF'
import sys
from PIL import Image, ImageDraw, ImageFont
W, H, path = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
big = Image.new('RGBA', (W * 3, H * 3), (0, 0, 0, 0)); d = ImageDraw.Draw(big)
f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', int(58 * W / 360))
txt = "IFFY STUDIO"; tw = d.textlength(txt, font=f)
y, row = 0, 0
while y < H * 3:
    x = -tw * (row % 2) / 2
    while x < W * 3:
        d.text((x, y), txt, font=f, fill=(255, 255, 255, 80), stroke_width=int(2 * W / 360), stroke_fill=(0, 0, 0, 55))
        x += tw + 90 * W / 360
    y += int(210 * H / 640); row += 1
big.rotate(30, resample=Image.BICUBIC).save(path)
EOF
ffmpeg -y -loglevel error -i "$OUT/gta_test_clean.mp4" -loop 1 -i "$OUT/wm.png" -filter_complex \
  "[1:v]format=rgba[w];[0:v][w]overlay=x='-$W-mod(t*60\,$W)':y='-$H+mod(t*36\,$((H*210/640)))':shortest=1,format=yuv420p" \
  -c:v libx264 -crf 18 -c:a copy "$OUT/gta_test_SAMPLE_watermarked.mp4"
ls -la "$OUT"/gta_test_*.mp4
