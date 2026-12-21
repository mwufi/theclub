#!/bin/bash
# path-traced pass over the video path with core/render.mjs (S1 v1: 4 processes + OIDN), every Nth frame
# usage: tools/video/render_pt.sh <every> <w> <spp> <outdir>
EVERY=${1:-4}; W=${2:-180}; SPP=${3:-16}; OUT=${4:-renders/video/pt}
mkdir -p $OUT
python3 tools/video/path_cams.py scenes/video.json scenes/video_cams.json room.json
for i in $(seq 0 $EVERY 85); do n=$(printf %03d $i); [ -f $OUT/r_$n.png ] && continue
  node core/render.mjs scenes/video_cams.json --cam v$n --w $W --spp $SPP --out $OUT/r_$n.png 2>&1 | grep -E "wrote|rror"
done
