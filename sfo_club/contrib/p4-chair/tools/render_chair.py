"""Render chair previews.  /opt/bvenv/bin/python tools_render_chair.py OUTDIR v1|v2 [--res 400] [--samples 32]
Views: front 3/4, rear 3/4, side (v2 also renders a side view with tilt/recline)."""
import sys, os, math
LIB = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, LIB)
import bpy
from mathutils import Vector
import assets as A

out, ver = sys.argv[1], sys.argv[2]
res = int(sys.argv[sys.argv.index("--res") + 1]) if "--res" in sys.argv else 400
samples = int(sys.argv[sys.argv.index("--samples") + 1]) if "--samples" in sys.argv else 32
os.makedirs(out, exist_ok=True)
if ver == "v2":
    import chair
    chair.install()

sc = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = samples; sc.cycles.use_denoising = True
sc.render.resolution_x = res; sc.render.resolution_y = res
sc.view_settings.view_transform = "AgX"
w = bpy.data.worlds.new("w"); w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.045, 0.045, 0.05, 1); sc.world = w
fm = bpy.data.materials.new("floor"); fm.use_nodes = True
fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.2, 0.2, 0.2, 1)
me = bpy.data.meshes.new("floor"); s = 50
me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)]); me.materials.append(fm)
sc.collection.objects.link(bpy.data.objects.new("floor", me))
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); cam.data.lens = 50; sc.collection.objects.link(cam)
sc.camera = cam
L = {}
for nm, col in (("key", (1.0, 0.86, 0.70)), ("fill", (0.85, 0.88, 1.0)), ("rim", (1.0, 0.9, 0.8))):
    lo = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "AREA")); lo.data.color = col
    sc.collection.objects.link(lo); L[nm] = lo


def aim(ob, t):
    ob.rotation_euler = (Vector(t) - ob.location).to_track_quat("-Z", "Y").to_euler()


ctr = Vector((0, 0.02, 0.48)); r = 0.62
for nm, (vx, vy, vz, pw, sz) in {"key": (-2.0, -2.6, 3.0, 220, 1.6), "fill": (2.8, -1.6, 1.4, 50, 2.5),
                                  "rim": (0.8, 3.0, 2.6, 120, 1.2)}.items():
    L[nm].location = ctr + Vector((vx, vy, vz)) * r; aim(L[nm], ctr)
    L[nm].data.size = sz * r; L[nm].data.energy = pw * r * r

views = [("front", 35, 14, {}), ("rear", 200, 18, {}), ("side", 90, 4, {})]
if ver == "v2":
    views.append(("side_tilt", 90, 4, dict(tilt_deg=8, recline_deg=10)))
for tag, az, el, params in views:
    coll = bpy.data.collections.new(tag); sc.collection.children.link(coll)
    print("build", tag, flush=True)
    root = A.build("office_chair_sling", collection=coll, cache=False, **params)
    print("built", tag, flush=True)
    az_, el_ = math.radians(az), math.radians(el)
    fov = 2 * math.atan(18 / cam.data.lens)
    dist = r / math.sin(fov / 2) * 1.02
    cam.location = ctr + Vector((-math.sin(az_) * math.cos(el_), -math.cos(az_) * math.cos(el_), math.sin(el_))) * dist
    aim(cam, ctr)
    sc.render.filepath = os.path.join(out, f"{ver}_{tag}.png")
    bpy.ops.render.render(write_still=True)
    for o in coll.all_objects:
        o.hide_render = True
    print("done", tag, flush=True)
