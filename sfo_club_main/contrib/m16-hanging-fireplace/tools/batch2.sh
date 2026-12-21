#!/bin/bash
cd /home/claude/m16
P=/opt/bvenv/bin/python
$P tools/render_m16.py rim previews/rim_macro.png 800 80 0 1 2>&1 | grep RENDER_TIME
$P tools/render_m16.py context previews/context.png 712 96 0 1 2>&1 | grep RENDER_TIME
$P tools/render_m16.py hero previews/hero.png 768 96 0 1 2>&1 | grep RENDER_TIME
echo BATCH2_DONE
