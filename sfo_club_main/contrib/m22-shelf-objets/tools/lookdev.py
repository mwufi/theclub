"""M22 lookdev: every objet in a row on a warm oak shelf, plus optional close-ups.
/opt/bvenv/bin/python tools/lookdev.py <out_dir> [res] [spp] [view]
views: row (all objets), tiles, books, plants, glass
"""
import math
import os
import sys
import time

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..")]
import main_shelf_objets as SO  # noqa: E402
import stage  # noqa: E402

out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/m22"
res = int(sys.argv[2]) if len(sys.argv) > 2 else 800
spp = int(sys.argv[3]) if len(sys.argv) > 3 else 32
view = sys.argv[4] if len(sys.argv) > 4 else "row"
os.makedirs(out, exist_ok=True)

stage.reset()
C = bpy.context.scene.collection
t0 = time.time()
stage.shelf_board(-0.1, 3.1, 0.0, depth=0.36, back=True, height=0.45)
x = 0.0
items = [
    (SO.letter_tiles, dict(word="SFO", values=(1, 4, 1)), 0.6),
    (SO.puzzle_piece, dict(sides=(0, -1, 1, 1)), 0.2),
    (SO.puzzle_piece, dict(sides=(0, 1, 1, -1), seed=3), 0.2),
    (SO.block_tower, dict(), 0.16),
    (SO.wire_bridge, dict(), 0.34),
    (SO.ring_vase, dict(rings=3, r_base=0.04, ring_h=0.034, bulge=0.3, taper=-0.12), 0.12),
    (SO.stone_sphere, dict(stand=True), 0.13),
    (SO.stone_sphere, dict(material="so_marble_nero", r=0.05), 0.12),
    (SO.air_plant, dict(base="stone", purple=False), 0.13),
    (SO.air_plant, dict(base="orb"), 0.12),
    (SO.snake_plant, dict(), 0.16),
    (SO.amber_jar, dict(), 0.12),
    (SO.amber_bowl, dict(), 0.25),
    (SO.marble_bookend, dict(), 0.12),
]
for fn, kw, w in items:
    r = fn(location=(x + w / 2, 0.16, 0.0), collection=C, **kw)
    if fn is SO.ring_vase:
        SO.dried_bunch(location=(0, 0, r["so_top"]), collection=C, parent=r, seed=4)
    x += w + 0.03
SO.book_run_obj(location=(x + 0.25, 0.10, 0), length=0.5, collection=C, seed=3)
SO.book_stack_obj(location=(x + 0.75, 0.10, 0), count=5, collection=C, seed=5)
print("build %.1fs, x end %.2f" % (time.time() - t0, x + 1.0))

cams = {
    "row": ((1.55, -2.3, 0.55), (1.55, 0.2, 0.12), 32),
    "tiles": ((0.45, -0.75, 0.22), (0.45, 0.2, 0.09), 50),
    "left": ((0.55, -1.0, 0.30), (0.55, 0.2, 0.1), 32),
    "mid": ((1.50, -1.0, 0.30), (1.50, 0.2, 0.1), 32),
    "right": ((2.55, -1.0, 0.30), (2.55, 0.2, 0.1), 32),
    "books": ((3.85, -0.75, 0.32), (3.85, 0.2, 0.08), 35),
}
loc, tgt, lens = cams[view]
stage.camera(loc, tgt, lens)
stage.lights_shelf(0.0, 3.0)
stage.render(os.path.join(out, "lookdev_%s.png" % view), res, int(res * 0.62), spp)
print("total %.1fs" % (time.time() - t0))
