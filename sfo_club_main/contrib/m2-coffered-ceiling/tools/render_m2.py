"""Preview renders for M2. /opt/bvenv/bin/python tools/render_m2.py --views hero,context,column --res 1000
--samples 64 --out previews/"""
import argparse
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.environ.get("SFO_LIB", os.path.join(ROOT, "lib")))

import bpy
from mathutils import Vector, Euler

import lighting as L
import main_coffered_ceiling as CC

ap = argparse.ArgumentParser()
ap.add_argument("--views", default="hero,context,column")
ap.add_argument("--res", type=int, default=1000)
ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--out", default=os.path.join(ROOT, "previews"))
ap.add_argument("--exposure", type=float, default=0.6)
ap.add_argument("--wb", type=float, default=3600.0)
ap.add_argument("--save", default="")
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
os.makedirs(a.out, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
t0 = time.time()
root = CC.coffered_ceiling(location=(0, 0, 0), nx=4, ny=9, pitch=(2.15, 1.15), bond="running", z0=3.0, ceiling_z=3.45,
                           fascia_sides="SNWE", column_cells=[(1, 4)], column_stubs=True, seed=7)
print("built", time.time() - t0, "s; coffers", root["sfo_coffers"], "lights", root["sfo_lights"])
CC.context_stub(root, ceiling_z=3.45)
# soft ambient: overcast window light + floor bounce (the real room is bright)
L.world_fill(color=(0.80, 0.84, 0.90), strength=0.05)
ld = bpy.data.lights.new("floor_bounce", "AREA")
ld.shape = "RECTANGLE"; ld.size = 9.0; ld.size_y = 10.5
ld.energy = float(os.environ.get("M2_BOUNCE", "150"))
ld.color = L.kelvin_to_rgb(3000)
ob = bpy.data.objects.new("floor_bounce", ld)
ob.location = (0, 0, 0.6); ob.rotation_euler = (math.pi, 0, 0)       # facing up
ob.visible_camera = False
sc.collection.objects.link(ob)

L.setup_render(sc, preset="preview", resolution=(a.res, int(a.res * 0.75)), samples=a.samples,
               exposure=a.exposure, white_balance_k=a.wb)
sc.cycles.use_light_tree = True
sc.view_settings.white_balance_tint = float(os.environ.get("M2_TINT", "-12"))
try:
    sc.cycles.use_guiding = True
except Exception:
    pass
sc.view_settings.look = "AgX - Medium High Contrast" if "AgX - Medium High Contrast" in [
    i.identifier for i in sc.view_settings.bl_rna.properties["look"].enum_items] else sc.view_settings.look

VIEWS = {
    # name: (location, look-at, focal mm)
    "hero": ((0.55, -1.2, 1.55), (0.9, 1.0, 3.2), 30.0),            # close-up up at a crossing (like 4988 crop)
    "context": ((2.6, -6.2, 1.45), (-0.2, 2.5, 3.1), 20.0),         # wide, field receding (like 4989)
    "match4988": ((-3.9, -6.3, 1.5), (0.2, 1.0, 3.55), 22.0),       # fascia upper-left, field receding (4988)
    "leds": ((0.80, 0.56, 3.395), (0.86, 0.664, 3.326), 30.0),       # cutaway inspection: dots in the cove
    "macro": ((0.62, -0.18, 2.55), (0.10, -0.64, 3.36), 45.0),      # coffer corner: LED dots, lip, mitres
    "column": ((-0.6, -0.9, 1.35), (-2.3, 0.9, 2.75), 24.0),       # column cell + fascia (like 4990)
}
cam_d = bpy.data.cameras.new("cam")
cam = bpy.data.objects.new("cam", cam_d)
sc.collection.objects.link(cam)
sc.camera = cam
cam_d.sensor_width = 36.0
cam_d.clip_start = 0.004
for v in a.views.split(","):
    loc, tgt, f = VIEWS[v]
    cam.location = loc
    d = Vector(tgt) - Vector(loc)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam_d.lens = f
    sc.render.filepath = os.path.join(a.out, f"m2_{v}.png")
    t1 = time.time()
    bpy.ops.render.render(write_still=True)
    print("rendered", v, round(time.time() - t1, 1), "s")
if a.save:
    bpy.ops.wm.save_as_mainfile(filepath=a.save)
