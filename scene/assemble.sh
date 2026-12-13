#!/usr/bin/env bash
# Assemble the cut: scene/assemble.sh <work_dir> <audio.wav> <out_dir> [W H]
# Writes one_last_kernel_clean.mp4 (kept private until paid) and one_last_kernel_watermarked.mp4 (the sample to send).
set -euo pipefail
W=${1:?work dir}; AUD=${2:?audio}; OUT=${3:?out dir}; RW=${4:-540}; RH=${5:-960}
mkdir -p "$OUT"
FONT=/usr/share/fonts/opentype/inter/Inter-Bold.otf
# on-screen text: hook question, year labels, and a phone-REC overlay during the 2026 POV shot
LABELS="
drawtext=fontfile=$FONT:text='How did we get here?':fontcolor=white:fontsize=h*0.055:borderw=h*0.004:bordercolor=black:x=(w-text_w)/2:y=h*0.10:enable='between(t,0,2)',
drawtext=fontfile=$FONT:text='2000':fontcolor=white:fontsize=h*0.075:borderw=h*0.005:bordercolor=black:x=w*0.06:y=h*0.045:enable='between(t,2,7)',
drawtext=fontfile=$FONT:text='2026':fontcolor=white:fontsize=h*0.075:borderw=h*0.005:bordercolor=black:x=w*0.06:y=h*0.045:enable='between(t,7,11)',
drawtext=fontfile=$FONT:text='2050':fontcolor=white:fontsize=h*0.075:borderw=h*0.005:bordercolor=black:x=w*0.06:y=h*0.045:enable='between(t,11,16)',
drawtext=fontfile=$FONT:text='2050':fontcolor=white:fontsize=h*0.075:borderw=h*0.005:bordercolor=black:x=w*0.06:y=h*0.045:enable='between(t,16,20)',
drawbox=x=w*0.03:y=h*0.13:w=w*0.94:h=h*0.74:color=white@0.85:t=3:enable='between(t,7,8.17)',
drawtext=fontfile=$FONT:text='REC':fontcolor=red:fontsize=h*0.032:x=w*0.12:y=h*0.145:enable='between(t,7,8.17)',
drawbox=x=w*0.07:y=h*0.153:w=w*0.03:h=w*0.03:color=red@0.9:t=fill:enable='between(t,7,8.17)*lt(mod(t,0.6),0.35)',
drawtext=fontfile=$FONT:text='00\\:%{eif\\:mod(floor((t-7)*8+3)\\,60)\\:d\\:2}':fontcolor=white:fontsize=h*0.032:x=w*0.78:y=h*0.145:enable='between(t,7,8.17)'
"
LABELS=$(echo "$LABELS" | tr -d '\n')
WM="drawtext=fontfile=$FONT:text='SAMPLE  PorkBlox':fontcolor=white@0.32:fontsize=h*0.06:borderw=2:bordercolor=black@0.25:x=(w-text_w)/2:y=h*0.30:rotate=0,drawtext=fontfile=$FONT:text='SAMPLE  PorkBlox':fontcolor=white@0.32:fontsize=h*0.06:borderw=2:bordercolor=black@0.25:x=(w-text_w)/2:y=h*0.62"
INPUTS=(-framerate 30 -i "$W/hook_%04d.png" -framerate 30 -i "$W/2000_%04d.png" -framerate 30 -i "$W/2026_%04d.png" -framerate 30 -i "$W/2050/f_%04d.png" -framerate 30 -i "$W/end_%04d.png" -i "$AUD")
CONCAT="[0:v][1:v][2:v][3:v][4:v]concat=n=5:v=1:a=0,scale=${RW}:${RH}:flags=lanczos,format=yuv420p[base]"
ffmpeg -y -loglevel error "${INPUTS[@]}" -filter_complex "$CONCAT;[base]${LABELS}[clean]" -map "[clean]" -map 5:a -c:v libx264 -crf 17 -preset medium -r 30 -c:a aac -b:a 160k -shortest "$OUT/one_last_kernel_clean.mp4"
ffmpeg -y -loglevel error "${INPUTS[@]}" -filter_complex "$CONCAT;[base]${LABELS},${WM}[wm]" -map "[wm]" -map 5:a -c:v libx264 -crf 20 -preset medium -r 30 -c:a aac -b:a 160k -shortest "$OUT/one_last_kernel_watermarked.mp4"
echo done
