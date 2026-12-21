#!/bin/bash
cd /home/claude/m16
P=/opt/bvenv/bin/python
$P tools/render_m16.py hero previews/hero.png 768 96 0 1 2>&1 | grep RENDER_TIME
$P tools/render_m16.py fire previews/fire_macro.png 960 96 0 1 2>&1 | grep RENDER_TIME
$P tools/render_m16.py rim previews/rim_macro.png 800 80 0 1 2>&1 | grep RENDER_TIME
$P tools/render_m16.py context previews/context.png 712 96 0 1 2>&1 | grep RENDER_TIME
for sf in "0 1" "0 12" "3 1" "7 30"; do set -- $sf
$P tools/render_m16.py fire previews/var_s$1_f$2.png 400 40 $1 $2 2>&1 | grep RENDER_TIME; done
echo BATCH_DONE
