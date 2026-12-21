#!/bin/bash
# S16 QA round: sync core/modules/scenes from the share, render every photo camera, build sheets.
# usage: tools/qa/round.sh [tag]
# env: PREV_W (300) PT_W (300) PT_SPP (16) PT_CAMS CAMS NOSYNC=1 PAR (3 parallel previews; SwiftShader = 1 core/process)
set -u
ROOT=/home/claude/sfo_sdf; SHARE=/mnt/project-files/sfo_club_sdf
cd $ROOT
TAG=${1:-$(date -u +%m%d_%H%M)}
OUT=$ROOT/renders/qa_$TAG; mkdir -p $OUT/raw
if [ -z "${NOSYNC:-}" ]; then for d in core modules scenes; do cp -r $SHARE/$d/. $ROOT/$d/; done; cp -r $SHARE/tools/oidn $ROOT/tools/ 2>/dev/null; fi
export PREV_W=${PREV_W:-300} OUT TAG; PT_W=${PT_W:-300}; PT_SPP=${PT_SPP:-32}; PAR=${PAR:-3}
PT_CAMS=${PT_CAMS-"IMG_4964 IMG_4965 IMG_4963 IMG_4973 IMG_4974 IMG_4969"}
CAMS=${CAMS-"IMG_4963 IMG_4964 IMG_4965 IMG_4966 IMG_4967 IMG_4968 IMG_4969 IMG_4970 IMG_4971 IMG_4972 IMG_4973 IMG_4974"}
(cd $SHARE && ls -l --time-style=+%H:%M modules/*.glsl scenes/*.json core/*) > $OUT/inputs.txt
scene_for(){ [ "$1" = IMG_4963 ] && echo tools/qa/room_4963.json || echo scenes/room.json; }
export -f scene_for
prev(){ c=$1; t0=$(date +%s)
  node core/render.mjs $(scene_for $c) --cam $c --w $PREV_W --mode 1 --out $OUT/raw/${c}_prev.png > $OUT/raw/${c}_prev.log 2>&1 \
    && python3 tools/qa/sheet.py $OUT/raw/${c}_prev.png $c $OUT/${c}_prev.jpg --label "preview $TAG" >> $OUT/stats.jsonl
  echo "$c prev $(( $(date +%s)-t0 ))s" >> $OUT/timing.txt; }
export -f prev
[ -n "$CAMS" ] && printf "%s\n" $CAMS | xargs -P $PAR -I{} bash -c 'prev {}'
for c in $PT_CAMS; do t0=$(date +%s)
  node core/render.mjs $(scene_for $c) --cam $c --w $PT_W --spp $PT_SPP --out $OUT/raw/${c}_pt.png --raw $OUT/raw/${c}_ptnoisy.png > $OUT/raw/${c}_pt.log 2>&1 \
    && python3 tools/qa/sheet.py $OUT/raw/${c}_pt.png $c $OUT/${c}_pt.jpg --label "pt ${PT_SPP}spp $TAG" >> $OUT/stats.jsonl
  echo "$c pt $(( $(date +%s)-t0 ))s" >> $OUT/timing.txt
done
# zoomed material crops (tools/qa/crops.json): long side = the crop's share of the photo
for c in ${CROP_CAMS-"C4965_stone C4964_ceiling C4973_oak"}; do t0=$(date +%s)
  node core/render.mjs tools/qa/crops.json --cam $c --w 360 --spp $PT_SPP --out $OUT/raw/${c}.png > $OUT/raw/${c}.log 2>&1
  echo "$c crop $(( $(date +%s)-t0 ))s" >> $OUT/timing.txt
done
python3 tools/qa/cropsheet.py $OUT >> $OUT/timing.txt 2>&1
echo done > $OUT/DONE
