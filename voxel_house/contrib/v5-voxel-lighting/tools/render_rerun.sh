#!/bin/bash
cd "$(dirname "$0")/.."
H=/mnt/project-files/voxel_house/contrib/v3-house-design/layout/house.json
run() { echo "== $*"; LAYOUT=$1 /opt/bvenv/bin/python tools/house_v1.py -- $2 $3 previews/$4.png 960 64 "$5" 2>&1 | grep "RIG\|RENDER_S\|rror" | grep -v CUEW | cut -c1-70; }
run "$H" day cam_great_wide house_day_great_wide "{}"
run "$H" golden cam_great_wide house_golden_great_wide "{}"
run "$H" day cam_loft_down house_day_loft_down "{}"
run "$H" golden cam_nook house_golden_nook "{}"
