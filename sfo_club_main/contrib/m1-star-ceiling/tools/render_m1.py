"""M1 preview scene: both star ovals at the provisional layout in a simple stand-in room (floor, walls, olive
chairs, round tables, people in colourful clothes so the mirror discs have something to reflect), lit only by the
ovals' coves + plenum + soffit downlights.  Renders photo-matched-ish cameras.

/opt/bvenv/bin/python tools/render_m1.py --lib <sfo_club/lib> --cams 4983,hero --res 900 --samples 64 --out renders/
"""
import argparse
import math
import os
import random
import sys
import time

ap = argparse.ArgumentParser()
ap.add_argument("--lib", default="/home/claude/work/lib")
ap.add_argument("--m1", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ap.add_argument("--cams", default="4983")
ap.add_argument("--res", type=int, default=900)
ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--out", default="/home/claude/work/m1/renders")
ap.add_argument("--exposure", type=float, default=0.0)
ap.add_argument("--wb", type=float, default=3900.0)
ap.add_argument("--save", default="")
ap.add_argument("--people", type=int, default=1)
args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
sys.path[:0] = [args.lib, args.m1]

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
import lighting as L  # noqa: E402
import main_star_ceiling as SC  # noqa: E402

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
scene = bpy.context.scene
coll = scene.collection
rng = random.Random(4)

# ---------------- room stand-in ----------------
X0, X1, Y0, Y1 = -9.5, 10.0, 0.2, 17.6
r1, r2, sp = SC.build_main_ovals(coll, seed=11, outline=[(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)])


def box(name, c, s, mat, rz=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=c, rotation=(0, 0, rz))
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = s
    bpy.ops.object.transform_apply(scale=True)
    ob.data.materials.append(mat)
    return ob


floor_m = SC._simple("m1_prev_floor", (0.42, 0.41, 0.40), 0.35, coat=0.2)
wall_m = SC._lib("drywall_white", (0.9, 0.9, 0.88))
wood_m = SC._simple("m1_prev_wood", (0.55, 0.33, 0.18), 0.45, emit=(1.0, 0.55, 0.25), emit_strength=0.6)
rug_m = SC._simple("m1_prev_rug", (0.10, 0.20, 0.15), 0.95)
red_m = SC._simple("m1_prev_red", (0.70, 0.08, 0.06), 0.7)
green_m = SC._simple("m1_prev_green", (0.42, 0.47, 0.20), 0.8)
marble_m = SC._simple("m1_prev_marble", (0.9, 0.89, 0.86), 0.2)
dark_m = SC._simple("m1_prev_dark", (0.05, 0.05, 0.05), 0.5)
box("floor", ((X0 + X1) / 2, (Y0 + Y1) / 2, -0.05), (X1 - X0, Y1 - Y0, 0.1), floor_m)
H = 3.2
box("wall_s", ((X0 + X1) / 2, Y0 - 0.05, H / 2), (X1 - X0, 0.1, H), wall_m)
box("wall_n", ((X0 + X1) / 2, Y1 + 0.05, H / 2), (X1 - X0, 0.1, H), wall_m)
box("wall_w", (X0 - 0.05, (Y0 + Y1) / 2, H / 2), (0.1, Y1 - Y0, H), wall_m)
box("wall_e", (X1 + 0.05, (Y0 + Y1) / 2, H / 2), (0.1, Y1 - Y0, H), wall_m)
# buffet: glowing wood front along the east wall + counter
box("buffet_front", (X1 - 0.9, 8.0, 0.45), (0.05, 9.0, 0.9), wood_m)
box("buffet_top", (X1 - 0.6, 8.0, 0.92), (0.7, 9.2, 0.04), marble_m)
box("bulkhead", (X1 - 0.5, 8.0, 3.0), (1.0, 11.0, 0.4), SC._simple("m1_prev_wood2", (0.55, 0.33, 0.18), 0.5))
# dark columns / bar zone stand-in at the west
for y in (4.0, 10.0, 16.0):
    box(f"col_{y}", (-7.0, y, H / 2), (0.8, 0.8, H), dark_m)
# rugs, tables and chairs under the big oval
bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=2.6, depth=0.01, location=(1.0, 6.4, 0.005))
bpy.context.active_object.data.materials.append(rug_m)
try:
    import lounge_v2 as LV
except Exception as e:  # pragma: no cover
    LV = None
    print("no lounge_v2", e)
spots = []
for gx in range(-3, 4):
    for gy in range(-2, 3):
        x, y = 1.0 + gx * 2.1 + rng.uniform(-0.3, 0.3), 6.6 + gy * 2.0 + rng.uniform(-0.3, 0.3)
        spots.append((x, y))
for i, (x, y) in enumerate(spots):
    if rng.random() < 0.5 and LV is not None:
        try:
            LV.lounge_chair_v2((x, y, 0), rng.uniform(0, 6.28), coll, name=f"chair{i}", color="8a8f5a", subdiv=1)
        except Exception as e:
            print("chair fail", e)
            box(f"chair{i}", (x, y, 0.4), (0.7, 0.7, 0.8), green_m)
    else:
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.45, depth=0.03, location=(x, y, 0.75))
        bpy.context.active_object.data.materials.append(marble_m)
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.04, depth=0.75, location=(x, y, 0.375))
        bpy.context.active_object.data.materials.append(dark_m)
if args.people and LV is not None:
    for i in range(26):
        x, y = rng.uniform(-6, 9), rng.uniform(1.5, 16.5)
        try:
            obs = LV.figure((x, y, 0), rng.uniform(0, 6.28), pose=rng.choice(["stand", "phone", "walk"]),
                            height=rng.uniform(1.55, 1.85), rng=rng, collection=coll, name=f"fig{i}")
            if rng.random() < 0.3 and obs:
                obs[0].data.materials[0] = red_m
        except Exception as e:
            print("figure fail", e)
            break

# ---------------- light ----------------
L.world_fill(strength=0.02)
for x in range(-8, 10, 3):
    for y in (0.9, 16.9):
        L.downlight((x + 0.5, y, 3.2), lumens=900, kelvin=3000, beam=60, collection=coll)
for y in range(2, 17, 3):
    L.downlight((-8.8, y, 3.2), lumens=900, kelvin=3000, beam=60, collection=coll)
    L.downlight((9.0, y, 3.18), lumens=1200, kelvin=3000, beam=50, collection=coll)

# ---------------- cameras ----------------
# (location, pitch above horizontal deg, yaw deg (0 = +y, 90 = -x), portrait?)
CAMS = {
    "4983": ((-2.6, 6.2, 1.5), 48.0, -78.0, True),
    "4979": ((-1.8, 3.0, 1.55), 30.0, -50.0, True),
    "4986": ((5.6, 0.9, 1.45), 13.0, 22.0, False),
    "4985": ((3.5, 1.2, 1.5), 17.0, 8.0, False),
    "hero": ((5.2, 4.8, 1.7), 52.0, -62.0, False),
    "drum": ((-0.6, 10.6, 1.6), 24.0, 28.0, False),
    "macro": ((2.2, 6.4, 2.6), 89.0, 0.0, False),
    "edge": ((-2.0, 4.0, 1.6), 38.0, 150.0, False),
}
os.makedirs(args.out, exist_ok=True)
L.setup_render(scene, preset="preview", resolution=(args.res, args.res), samples=args.samples,
               exposure=args.exposure, white_balance_k=args.wb)
scene.cycles.use_light_tree = True
try:
    scene.cycles.use_guiding = True
except Exception:
    pass
scene.cycles.glossy_bounces = 4
if args.save:
    bpy.ops.wm.save_as_mainfile(filepath=args.save)
for name in args.cams.split(","):
    loc, pitch, yaw, portrait = CAMS[name]
    cd = bpy.data.cameras.new("cam_" + name)
    cd.lens = 25.0 if name != "macro" else 50.0
    cd.sensor_width = 36.0
    cd.sensor_fit = "AUTO"
    co = bpy.data.objects.new("cam_" + name, cd)
    coll.objects.link(co)
    co.location = loc
    co.rotation_euler = (math.radians(90 + pitch), 0, math.radians(yaw))
    scene.camera = co
    w = args.res
    scene.render.resolution_x, scene.render.resolution_y = ((w * 3) // 4, w) if portrait else (w, (w * 3) // 4)
    scene.render.filepath = os.path.join(args.out, f"render_{name}.png")
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"RENDER {name} {time.time() - t:.1f}s", flush=True)
