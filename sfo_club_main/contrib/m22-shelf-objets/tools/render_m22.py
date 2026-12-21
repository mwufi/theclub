"""M22 previews: the cube bookcase dressed as in IMG_4990, close-ups, and a curved-shelf-wall run.
/opt/bvenv/bin/python tools/render_m22.py <out_dir> <view> [res] [spp]
views: case (IMG_4990-like 3/4 view), sfo, mid, low, shelf
Uses M21's module (contrib/m21-cube-bookcase/main_cube_bookcase.py) when it exists and M21=1 is set,
else the stand-in boxes from stage.py.
"""
import json
import math
import os
import sys
import time

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, ".."), HERE]
import main_shelf_objets as SO  # noqa: E402
import stage  # noqa: E402

out = sys.argv[1]
view = sys.argv[2]
res = int(sys.argv[3]) if len(sys.argv) > 3 else 1200
spp = int(sys.argv[4]) if len(sys.argv) > 4 else 64
os.makedirs(out, exist_ok=True)
t0 = time.time()
stage.reset()
C = bpy.context.scene.collection

if view != "shelf":
    m21 = os.environ.get("M21")
    if m21:
        sys.path.insert(0, m21)
        import main_cube_bookcase as BC  # noqa: E402
        case = BC.build(location=(0, 0, 0), rotation_z=0.0, collection=C, seed=21)
        cells = json.loads(case["cells"]) if isinstance(case["cells"], str) else list(case["cells"])
        floor = bpy.data.materials.new("floor")
        stage._box("floor", -3, 8, -5, 2, -0.02, 0.0, floor)
    else:
        cells = stage.standin_cells()
        case = stage.standin_bookcase(cells)
    xmax = max(c["x1"] for c in cells)
    objets = SO.dress_bookcase(case, layout="4990", seed=22, collection=C)
    print("plan:", objets["so_plan"])
    stage.lights_bookcase(xmax)
    cams = {
        "case": ((-0.15, -1.65, 1.12), (1.45, 0.30, 0.86), 25),
        "sfo": ((1.25, -1.05, 1.25), (1.25, 0.2, 1.02), 32),
        "mid": ((1.05, -1.05, 0.80), (1.05, 0.2, 0.66), 32),
        "low": ((1.6, -1.15, 0.45), (1.6, 0.2, 0.22), 30),
    }
    loc, tgt, lens = cams[view]
    stage.camera(loc, tgt, lens)
    aspect = 0.75
else:
    stage.shelf_board(-0.05, 2.65, 0.0, depth=0.30, back=True, height=0.42)
    stage.shelf_board(-0.05, 2.65, 0.44, depth=0.30, back=False)
    SO.dress_shelf(0.0, 2.6, 0.0, 0.0, 0.30, 0.40, collection=C, seed=7, style="greige")
    SO.dress_shelf(0.0, 2.6, 0.44, 0.0, 0.30, 0.40, collection=C, seed=8, style="greige",
                   pattern=("books_flat", "vase_dried", "bookends_greige", "sphere", "amber_bowl_on_books"))
    stage.lights_shelf(0.0, 2.6)
    stage.camera((1.3, -1.55, 0.75), (1.3, 0.2, 0.38), 32)
    aspect = 0.62
print("build %.1fs" % (time.time() - t0))
stage.render(os.path.join(out, "render_%s.png" % view), res, int(res * aspect), spp, exposure=-0.35)
print("total %.1fs" % (time.time() - t0))
