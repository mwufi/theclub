#!/bin/bash
# final previews: view res spp detail EV
cd "$(dirname "$0")/.."
P=/opt/bvenv/bin/python
run(){ M20_EV=$5 $P tools/render_m20.py $1 previews/$1.png $2 $3 $4 2>&1 | grep -E "built|done|rror" | sed "s/^/$1 /"; }
run ledge_context 1400 96 1 -1.2
run crown_context 1100 96 1 -1.0
run box_context 1100 96 2 -1.0
run buffet 1200 128 2 -1.0
run ledge_hero 1300 128 2 -1.0
run macro 1100 160 2 -1.0
