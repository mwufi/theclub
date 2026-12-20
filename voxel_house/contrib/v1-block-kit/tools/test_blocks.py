"""Geometry checks: culling counts, watertight shell (0 boundary edges), stair facing, sub-block culling.
   /opt/bvenv/bin/python tools/test_blocks.py"""
import sys, os
sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
import bpy, bmesh
import blocks as B

def reset():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)

def boundary_edges(ob, evaluated=False):
    me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh() if evaluated else ob.data
    bm = bmesh.new(); bm.from_mesh(me)
    n = sum(1 for e in bm.edges if e.is_boundary)
    bm.free()
    return n

fails = 0
def check(name, cond, info=""):
    global fails
    print(("PASS " if cond else "FAIL ") + name, info)
    fails += (not cond)

# 1. two adjacent blocks -> 10 faces; 2x2x2 -> 24
reset()
c = B._collection("t")
ob = B.build_shell({(0, 0, 0): "brick", (1, 0, 0): "brick"}, c)
check("cull 2 blocks = 10 faces", len(ob.data.polygons) == 10, len(ob.data.polygons))
ob = B.build_shell({(x, y, z): "stone_smooth" for x in (0, 1) for y in (0, 1) for z in (0, 1)}, c)
check("cull 2x2x2 = 24 faces", len(ob.data.polygons) == 24, len(ob.data.polygons))
# glass / leaves don't cull
ob = B.build_shell({(0, 0, 0): "brick", (1, 0, 0): "glass"}, c)
check("glass neighbour keeps face (6)", len(ob.data.polygons) == 6, len(ob.data.polygons))

# 2. watertight: a hollow 5x5x4 room with a doorway + window, mixed materials
cells = {}
for x in range(5):
    for y in range(5):
        for z in range(4):
            if x in (0, 4) or y in (0, 4) or z in (0, 3):
                cells[(x, y, z)] = ["brick", "oak_planks", "stone_rough"][(x + y + z) % 3]
del cells[(2, 0, 1)]; del cells[(2, 0, 2)]           # door
cells[(0, 2, 2)] = "glass"                           # window
reset(); c = B._collection("t")
ob = B.build_shell(cells, c)
check("hollow room shell watertight (base)", boundary_edges(ob) == 0, boundary_edges(ob))
check("hollow room shell watertight (bevelled)", boundary_edges(ob, True) == 0, boundary_edges(ob, True))
obm = B.build_shell(cells, c, merge=True, name="merged")
check("merged shell watertight", boundary_edges(obm) == 0, "%d faces vs %d" % (len(obm.data.polygons), len(ob.data.polygons)))
check("material per face kept", len(ob.data.materials) == 3)
check("block_rand attribute", "block_rand" in ob.data.attributes and "block_cell" in ob.data.attributes)

# 3. stair facing: highest tread centroid lies toward the facing direction
for f, d in (("+x", (1, 0)), ("-x", (-1, 0)), ("+y", (0, 1)), ("-y", (0, -1))):
    parts = B.subblock_parts({"type": "stair", "at": [0, 0, 0], "facing": f})
    vs, fs = parts[0]
    top = [v for v in vs if abs(v[2] - 1) < 1e-6]
    cx = sum(v[0] for v in top) / len(top) - 0.5; cy = sum(v[1] for v in top) / len(top) - 0.5
    check("stair facing " + f, cx * d[0] + cy * d[1] > 0.2, (round(cx, 2), round(cy, 2)))
# stair is closed & outward
reset(); c = B._collection("t")
ob = B.build_subblocks([{"type": "stair", "at": [0, 0, 0], "facing": "+y"}], {}, c, jitter=False)
bm = bmesh.new(); bm.from_mesh(ob.data); vol = bm.calc_volume(signed=True); bm.free()
check("stair closed, outward, volume 0.75", abs(vol - 0.75) < 1e-4 and boundary_edges(ob) == 0, round(vol, 4))

# 4. sub-block faces against a solid are culled: slab on a block loses its bottom
reset(); c = B._collection("t")
ob = B.build_subblocks([{"type": "slab", "at": [0, 0, 1]}], {(0, 0, 0): "brick"}, c, jitter=False)
check("slab on block: 5 faces", len(ob.data.polygons) == 5, len(ob.data.polygons))

# 5. window: 2x2 glass -> one pane group + perimeter frame only
reset(); c = B._collection("t")
w = B.build_glass({(0, 0, z): "glass" for z in (0, 1)} | {(1, 0, z): "glass" for z in (0, 1)}, c)
check("2x2 window = 1 object", len(w) == 1)

# 6. tilt jitter bound
reset(); c = B._collection("t")
ob = B.build_subblocks([{"type": "post", "at": [0, 0, 0]}], {}, c)
import math
vs = [v.co for v in ob.data.vertices]
top = [v for v in vs if v.z > 0.5]; bot = [v for v in vs if v.z < 0.5]
dx = sum(v.x for v in top) / 4 - sum(v.x for v in bot) / 4; dy = sum(v.y for v in top) / 4 - sum(v.y for v in bot) / 4
ang = math.degrees(math.atan2(math.hypot(dx, dy), 1))
check("post tilt <= 0.3 deg", ang <= 0.3, round(ang, 3))
print("FAILS", fails)
# 7. merge on a single-material room actually reduces faces and stays watertight
reset(); c = B._collection("t")
one = {k: "brick" for k in cells if cells[k] != "glass"}
a = B.build_shell(one, c); b = B.build_shell(one, c, merge=True, name="m")
check("merge reduces faces", len(b.data.polygons) < len(a.data.polygons) and boundary_edges(b) == 0,
      "%d -> %d faces, tris %d -> %d" % (len(a.data.polygons), len(b.data.polygons),
      B.stats(c)["objects"][a.name]["tris"], B.stats(c)["objects"][b.name]["tris"]))
print("FAILS", fails)
