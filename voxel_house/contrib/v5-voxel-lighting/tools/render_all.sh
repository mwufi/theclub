#!/bin/bash
# V5 preview set: V3 house built by V1 blocks.build_layout(), lit by the V5 presets. 960 px, 64 spp + OIDN.
cd "$(dirname "$0")/.."
H=/mnt/project-files/voxel_house/contrib/v3-house-design/layout/house.json
run() { echo "== $*"; LAYOUT=$1 /opt/bvenv/bin/python tools/house_v1.py -- $2 $3 previews/$4.png 960 64 "$5" 2>&1 | grep "RIG\|RENDER_S\|rror" | grep -v CUEW | cut -c1-160; }
run "$H" day cam_great_wide house_day_great_wide "{}"
run "$H" golden cam_great_wide house_golden_great_wide "{}"
run "$H" evening cam_great_wide house_evening_great_wide "{}"
run "$H" evening cam_hearth house_evening_hearth "{}"
run "$H" evening cam_kitchen house_evening_kitchen "{}"
run "$H" day cam_loft_down house_day_loft_down "{}"
run "$H" golden cam_nook house_golden_nook "{}"
# fire close-up: test copy of the layout with the raised apron / mantel in front of the firebox removed
run tools/house_fire_close_test.json evening cam_fire_close fire_closeup "{'ev_bias': -2.5}"
