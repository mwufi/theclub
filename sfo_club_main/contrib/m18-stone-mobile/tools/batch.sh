#!/bin/bash
# Preview batch for M18 (4 CPU cores, ~10 min). Run from anywhere.
cd "$(dirname "$0")/.."
P=/opt/bvenv/bin/python
export EXPO=-1.5
$P tools/render_m18.py hero previews/hero.png 640 64 0 2>&1 | grep RENDER_TIME
$P tools/render_m18.py macro previews/macro.png 800 64 0 2>&1 | grep RENDER_TIME
$P tools/render_m18.py ring previews/ring.png 800 48 0 2>&1 | grep RENDER_TIME
$P tools/render_m18.py ctx4978 previews/ctx4978.png 1200 48 0 2>&1 | grep RENDER_TIME
$P tools/render_m18.py down previews/down.png 720 48 0 2>&1 | grep RENDER_TIME
EXPO=-2 $P tools/render_m18.py studio previews/studio.png 800 64 0 2>&1 | grep RENDER_TIME
for s in 1 2 3; do $P tools/render_m18.py hero previews/var_seed$s.png 300 24 $s 2>&1 | grep RENDER_TIME; done
echo BATCH_DONE
