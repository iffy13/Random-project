#!/usr/bin/env bash
# Render all five segments. Usage: scene/render_all.sh <work_dir> [W H SAMPLES]
# Resumable: frames already on disk are skipped. 2050 must be baked first:
#   python3 scene/shot_2050.py bake <work_dir>/2050 3000
set -u
W=${1:?work dir}; RW=${2:-540}; RH=${3:-960}; SP=${4:-12}
cd "$(dirname "$0")/.."
mkdir -p "$W"
run() { echo "[$(date +%T)] $*"; "$@" 2>&1 | grep -E "^rendered|Error|Traceback"; }
for seg in hook 2000 2026 end; do
  [ -f "$W/seg_$seg.blend" ] || python3 scene/segments.py build $seg "$W" >/dev/null 2>&1
done
n_hook=60; n_2000=150; n_2026=120; n_end=120
for seg in hook 2000 2026; do eval n=\$n_$seg; run python3 scene/segments.py render $seg "$W" 1 $n $RW $RH $SP; done
run python3 scene/shot_2050.py render "$W/2050" 1 150 $RW $RH $SP
run python3 scene/segments.py render end "$W" 1 $n_end $RW $RH $SP
echo "[$(date +%T)] ALL DONE"
