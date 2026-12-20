#!/bin/bash
# Final V5 preview set: 960 px, 64 spp + OIDN. House = V3 layout with the stand-in block builder.
cd "$(dirname "$0")/.."
H=/mnt/project-files/voxel_house/contrib/v3-house-design/layout/house.json
run() { echo "== $*"; LAYOUT=$1 /opt/bvenv/bin/python tools/testroom.py -- $2 $3 previews/$4.png 960 64 2>&1 | grep "RIG\|RENDER_S\|rror" | grep -v CUEW; }
run "$H" day cam_great_wide house_day_great_wide
run "$H" evening cam_hearth house_evening_hearth
run "$H" golden cam_great_wide house_golden_great_wide
run "$H" evening cam_great_wide house_evening_great_wide
run "$H" day cam_loft_down house_day_loft_down
run "$H" golden cam_nook house_golden_nook
run "" evening hearth testroom_evening_hearth
run "" day wide testroom_day_wide
