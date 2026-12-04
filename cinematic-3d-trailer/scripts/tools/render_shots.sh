#!/bin/bash
# Render shots ONE AFTER ANOTHER (two Blender instances at once run the GPU out of memory).
# Run it in the background; it logs to renders/render.log and skips shots that are already complete.
#
#   BLENDER=".../blender.exe" VID_ROOT=<project> SHOTS="logo_reveal ui_slam" VID_SAMPLES=64 \
#     bash render_shots.sh <project>/shots.py
#
# Each shot goes to <project>/renders/<shot>/f_0000.png ...  Expected frame count = frame_end+1 of the shot.
set -u
SCRIPT="$1"
ROOT="${VID_ROOT:?set VID_ROOT}"
B="${BLENDER:-blender}"
LOG="$ROOT/renders/render.log"
mkdir -p "$ROOT/renders"
for s in ${SHOTS:?set SHOTS}; do
  echo "=== $s start $(date +%T) samples=${VID_SAMPLES:-64}" >> "$LOG"
  VID_SHOT=$s "$B" -b --factory-startup -P "$SCRIPT" -- anim "$ROOT/renders/$s" > "$ROOT/renders/$s.log" 2>&1
  n=$(ls "$ROOT/renders/$s" 2>/dev/null | wc -l)
  err=$(grep -c -E "Traceback|Error:" "$ROOT/renders/$s.log")
  echo "    done $s: $n frames, $err errors $(date +%T)" >> "$LOG"
done
echo "ALL DONE $(date +%T)" >> "$LOG"
