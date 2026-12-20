#!/bin/bash
# albedo (mode 3) close-ups of the three prints next to photo crops -> out/s8/prints_cmp.png
cd "$(dirname "$0")/../../.."
for k in 1 2 3; do node core/render.mjs contrib/s8-fixtures/test_fixtures.json --cam s8_print$k --w ${W:-360} --h ${W:-360} --mode ${MODE:-3} --spp ${SPP:-1} --out out/s8/p${k}.png 2>&1 | grep wrote & done; wait
python3 contrib/s8-fixtures/tools/print_sheet.py
