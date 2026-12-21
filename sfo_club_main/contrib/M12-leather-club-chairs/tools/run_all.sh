#!/bin/bash
cd /home/claude/m12
P=/opt/bvenv/bin/python
for v in "tub_macro 1000 48" "tub_rear 1000 48" "tub_hero 1200 48" "tub4996 1300 48" "lineup 1400 48" "hero 1200 48" "macro_arm 1000 48" "macro_seat 1000 48" "rear 1000 40" "row4987 1300 48"; do
  set -- $v
  $P tools/render_m12.py $1 out/render_$1.png $2 $3 2>&1 | grep -E "Error|render " | sed "s/^/$1 /"
done
echo ALLDONE
