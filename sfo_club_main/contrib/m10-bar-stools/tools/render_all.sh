#!/bin/bash
# Final preview set. Usage: render_all.sh OUTDIR [res] [spp]
HERE=$(cd "$(dirname "$0")" && pwd); OUT=${1:-previews}; RES=${2:-1000}; SPP=${3:-64}
PY=${PY:-/opt/bvenv/bin/python}
for v in front34 rear34 side macro_welt macro_seat macro_base; do
  $PY "$HERE/render_m10.py" $v "$OUT/m10_$v.png" $RES $SPP handle=True 2>&1 | grep RENDER_SECONDS | sed "s/^/$v /"
done
$PY "$HERE/render_m10.py" front "$OUT/m10_front_plain.png" $RES $SPP 2>&1 | grep RENDER_SECONDS | sed "s/^/front /"
for v in ctx_4992 ctx_4989 ctx_4991 ctx_close; do
  $PY "$HERE/render_m10.py" $v "$OUT/m10_$v.png" $RES $SPP 2>&1 | grep -E "RENDER_SECONDS|no M7" | sed "s/^/$v /"
done
