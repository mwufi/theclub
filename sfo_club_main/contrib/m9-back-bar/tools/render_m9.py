"""render_m9.py - M9 back bar previews (hero close-ups + in-context view in the spirit of IMG_4989).

usage: /opt/bvenv/bin/python render_m9.py --lib <lib dir> --tex <tex dir> --out <dir> [--views hero,context,...]
       [--res 1024] [--samples 64] [--save-blend path]
The stage around the back bar (floor, coffer glow, black soffit, the bar die, neon loops) is a simple
PLACEHOLDER so the back bar is lit and framed like the photos; M2/M7/M8 own the real pieces.
"""
import argparse
import math
import os
import sys
import time

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
ap = argparse.ArgumentParser()
ap.add_argument("--lib", required=True)
ap.add_argument("--tex", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--views", default="hero,context")
ap.add_argument("--res", type=int, default=1024)
ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--save-blend", default="")
ap.add_argument("--exposure", type=float, default=0.0)
a = ap.parse_args(argv)
sys.path.insert(0, a.lib)
os.environ["M9_TEX_DIR"] = a.tex

import bpy  # noqa: E402
from mathutils import Vector, Matrix  # noqa: E402
import main_back_bar as BB  # noqa: E402

BB.TEX_DIR = a.tex
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
coll = sc.collection

t0 = time.time()
root = BB.back_bar(location=(0, 0, 0), rotation_z=0.0, collection=coll, seed=9, tex_dir=a.tex)
L = root["bb_length"]
print("back bar built in %.1fs, length %.2f m, objects %d" % (time.time() - t0, L, len(bpy.data.objects)))


def plain(name, col, rough=0.5, emit=None, strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = col
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = emit
        b.inputs["Emission Strength"].default_value = strength
    return m


def boxob(name, x0, x1, y0, y1, z0, z1, m):
    bm = BB.box(x0, x1, y0, y1, z0, z1)
    acc = BB.Acc()
    acc.mats.append(m)
    bm.verts.index_update()
    import bmesh
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


# ---- placeholder stage
floor = plain("stage_floor", (0.05, 0.05, 0.05, 1), 0.35)
boxob("stage_floor", -4, L + 4, -1, 12, -0.02, 0.0, floor)
wall = plain("stage_wall", (0.06, 0.08, 0.07, 1), 0.8)
boxob("stage_wall", -4, L + 4, -0.05, -0.0, 0, 3.4, wall)
soffit = plain("stage_soffit_black", (0.02, 0.02, 0.02, 1), 0.6)
boxob("stage_soffit", -0.2, L + 0.2, -0.05, 2.1, 2.98, 3.25, soffit)
wood = plain("stage_soffit_wood", (0.30, 0.12, 0.05, 1), 0.45)
boxob("stage_soffit_fascia", -0.2, L + 0.2, 2.1, 2.16, 2.98, 3.35, wood)
# coffer field (warm glowing ceiling) beyond the soffit
coffer = plain("stage_coffer", (0.25, 0.10, 0.04, 1), 0.5, (1.0, 0.45, 0.16, 1), 0.6)
boxob("stage_coffer", -4, L + 4, 2.16, 12, 3.3, 3.32, coffer)
# bar die + top (placeholder for M7) at 1.0 m from the back counter
die = plain("stage_die", (0.35, 0.35, 0.36, 1), 0.5)
top = plain("stage_bartop", (0.01, 0.01, 0.012, 1), 0.15)
boxob("stage_bar_die", 0.3, L - 0.2, 1.62, 2.12, 0.0, 1.03, die)
boxob("stage_bar_top", 0.25, L - 0.15, 1.55, 2.22, 1.03, 1.07, top)

# neon loops placeholder (M8): white glowing catenary loops hanging from the soffit
neon = plain("stage_neon", (0.9, 0.9, 0.9, 1), 0.4, (1.0, 0.93, 0.85, 1), 9.0)
import bmesh  # noqa: E402
import random  # noqa: E402
rng = random.Random(3)
acc = BB.Acc()
acc.mats.append(neon)
x = 0.4
while x < L - 0.6:
    span = rng.uniform(0.35, 0.8)
    sag = rng.uniform(0.35, 0.75)
    y = rng.uniform(0.9, 1.9)
    pts = []
    for i in range(25):
        u = i / 24
        xx = x + span * u
        zz = 2.98 - sag * (1 - (2 * u - 1) ** 2) - 0.08
        pts.append((xx, y + 0.05 * math.sin(u * math.pi), zz))
    pts = [(pts[0][0], pts[0][1], 2.98)] + pts + [(pts[-1][0], pts[-1][1], 2.98)]
    tb = BB.tube(pts, 0.015, 10)
    me = bpy.data.meshes.new("t")
    tb.to_mesh(me)
    tb.free()
    ob = bpy.data.objects.new("stage_neon", me)
    ob.data.materials.append(neon)
    coll.objects.link(ob)
    x += span * rng.uniform(0.45, 0.8)

# world: faint warm ambient (daylight from the far windows is not modelled here)
w = bpy.data.worlds.new("w")
sc.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.20, 0.17, 0.14, 1)
w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.25
# soft fill from the room (big area light behind camera, like the coffers + window)
ld = bpy.data.lights.new("fill", "AREA")
ld.size = 6.0
ld.energy = 900.0
ld.color = (1.0, 0.78, 0.55)
lo = bpy.data.objects.new("fill", ld)
lo.location = (L / 2, 6.5, 3.2)
lo.rotation_euler = (math.radians(-60), 0, 0)
lo.rotation_euler = (Vector((0, -1, -0.5)).to_track_quat("-Z", "Y")).to_euler()
coll.objects.link(lo)
ld2 = bpy.data.lights.new("window", "AREA")
ld2.size = 3.0
ld2.energy = 600.0
ld2.color = (0.85, 0.92, 1.0)
lo2 = bpy.data.objects.new("window", ld2)
lo2.location = (-3.0, 3.0, 1.6)
lo2.rotation_euler = (Vector((1, -0.2, 0)).to_track_quat("-Z", "Y")).to_euler()
coll.objects.link(lo2)

# ---- render settings
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = a.samples
sc.cycles.use_denoising = True
try:
    sc.cycles.use_light_tree = True
    sc.cycles.use_guiding = True
except Exception:
    pass
sc.cycles.max_bounces = 12
sc.cycles.transmission_bounces = 12
sc.cycles.glossy_bounces = 6
sc.cycles.transparent_max_bounces = 12
sc.cycles.caustics_reflective = False
sc.cycles.caustics_refractive = False
sc.cycles.blur_glossy = 1.0
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.view_settings.exposure = a.exposure
sc.render.compositor_device = "CPU" if hasattr(sc.render, "compositor_device") else None


def cam(name, loc, target, lens=24.0, shift_y=0.0):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_width = 36.0
    cd.shift_y = shift_y
    co = bpy.data.objects.new(name, cd)
    co.location = loc
    co.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    coll.objects.link(co)
    return co


VIEWS = {
    # in-context: from the lounge, ~8 m out, chest height, like IMG_4989
    "context": (lambda: cam("cam_context", (L * 0.52, 8.2, 1.15), (L * 0.52, 0.0, 1.95), 26.0), (4, 3)),
    # hero: bay A/B liquor + books close-up, from the bar top
    "hero": (lambda: cam("cam_hero", (L - 1.75, 2.15, 1.55), (L - 1.95, 0.0, 1.70), 30.0), (4, 3)),
    # hero2: stemware rack, taps and dispensers
    "hero2": (lambda: cam("cam_hero2", (L - 4.30, 2.1, 1.50), (L - 4.30, 0.0, 1.55), 28.0), (4, 3)),
    # macro: bottles on the riser
    "macro": (lambda: cam("cam_macro", (L - 2.75, 1.05, 1.22), (L - 2.65, 0.0, 1.12), 40.0), (4, 3)),
    # books: spine detail on bay D
    "books": (lambda: cam("cam_books", (3.30, 1.05, 2.05), (3.45, 0.0, 2.12), 35.0), (4, 3)),
    # right end: POS, jars, wine shelf, pilaster
    "right": (lambda: cam("cam_right", (1.20, 2.1, 1.45), (1.00, 0.0, 1.55), 28.0), (4, 3)),
}
os.makedirs(a.out, exist_ok=True)
if a.save_blend:
    bpy.ops.wm.save_as_mainfile(filepath=a.save_blend)
for v in a.views.split(","):
    mk, (ax, ay) = VIEWS[v]
    sc.camera = mk()
    sc.render.resolution_x = a.res
    sc.render.resolution_y = int(a.res * ay / ax)
    sc.render.filepath = os.path.join(a.out, "render_%s.png" % v)
    t1 = time.time()
    bpy.ops.render.render(write_still=True)
    print("VIEW %s rendered in %.1fs" % (v, time.time() - t1), flush=True)
