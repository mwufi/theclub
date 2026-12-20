"""Studio hero renders of the Q6 chair. usage: python render_hero.py LIB OUTDIR [views] [res] [spp] [module]"""
import sys, os, math, time
LIB, OUT = sys.argv[1], sys.argv[2]
views = (sys.argv[3] if len(sys.argv) > 3 else "front,rear,macro_roll,macro_base").split(",")
RES = int(sys.argv[4]) if len(sys.argv) > 4 else 640
SPP = int(sys.argv[5]) if len(sys.argv) > 5 else 64
MOD = sys.argv[6] if len(sys.argv) > 6 else "chair_hero"
sys.path.insert(0, LIB)
import bpy
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
import assets as A, importlib
mod = importlib.import_module(MOD)
mod.install()
scn = bpy.context.scene
t = time.time()
kw = dict(seed=4) if MOD == "chair_hero" else {}
root = A.build("office_chair_sling", location=(0, 0, 0), rotation_z=0.0, **kw)
print("build s", round(time.time() - t, 1), flush=True)
tris = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
print("polys", tris)
# studio: carpet-grey floor, warm wall, big soft key, strip lights visible in reflections
me = bpy.data.meshes.new("floor"); import bmesh
bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=6); bm.to_mesh(me)
fl = bpy.data.objects.new("floor", me); scn.collection.objects.link(fl)
fm = bpy.data.materials.new("floorm"); fm.use_nodes = True
fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.16, 0.16, 0.165, 1)
fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
me.materials.append(fm)
wl = bpy.data.objects.new("wall", me.copy()); scn.collection.objects.link(wl)
wl.location = (0, 2.0, 0); wl.rotation_euler = (math.pi / 2, 0, 0)
wm = bpy.data.materials.new("wallm"); wm.use_nodes = True
wm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.55, 0.50, 0.44, 1)
wl.data.materials.clear(); wl.data.materials.append(wm)
def area(name, loc, rot, size, power, color=(1, 0.9, 0.8), shape="RECTANGLE", sy=None):
    l = bpy.data.lights.new(name, "AREA"); l.energy = power; l.size = size; l.color = color; l.shape = shape
    if sy: l.size_y = sy
    o = bpy.data.objects.new(name, l); scn.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector((0, 0, 0.5)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o
area("key", (-1.6, -1.8, 2.4), None, 1.6, 120, sy=1.0)
area("fill", (2.0, -1.0, 1.2), None, 2.0, 30, color=(0.9, 0.93, 1.0))
area("strip1", (1.2, 1.6, 2.2), None, 0.15, 60, shape="RECTANGLE", sy=1.8)
area("strip2", (-1.0, 1.4, 1.6), None, 0.15, 45, shape="RECTANGLE", sy=1.5)
area("top", (0, 0.2, 2.8), None, 1.2, 50)
w = scn.world = bpy.data.worlds.new("w"); w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.05, 0.045, 0.04, 1)
cd = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cd); scn.collection.objects.link(cam); scn.camera = cam
VIEWS = {  # loc, target, lens
    "front": ((-1.25, -1.75, 1.05), (0.0, 0.05, 0.5), 50),
    "rear": ((0.25, 1.15, 1.25), (0.0, 0.15, 0.62), 35),
    "side": ((-1.9, 0.05, 0.75), (0.0, 0.05, 0.52), 50),
    "macro_roll": ((-0.42, 0.62, 1.12), (-0.17, 0.26, 0.88), 60),
    "macro_seat": ((-0.25, -0.55, 0.78), (0.0, -0.05, 0.47), 50),
    "macro_base": ((-0.55, -0.62, 0.32), (-0.12, -0.20, 0.08), 50),
}
scn.render.engine = "CYCLES"; cy = scn.cycles; cy.device = "CPU"; cy.samples = SPP
cy.use_adaptive_sampling = True; cy.use_denoising = True; cy.glossy_bounces = 6; cy.max_bounces = 10
try: cy.use_guiding = True
except Exception: pass
scn.render.threads_mode = "FIXED"; scn.render.threads = 4
scn.view_settings.view_transform = "AgX"
try: scn.view_settings.look = "AgX - Base Contrast"
except Exception: pass
scn.view_settings.exposure = 0.3
os.makedirs(OUT, exist_ok=True)
for v in views:
    loc, tgt, lens = VIEWS[v]
    cam.location = loc; cd.lens = lens
    cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scn.render.resolution_x, scn.render.resolution_y = RES, int(RES * 0.75)
    scn.render.filepath = os.path.join(OUT, f"{MOD}_{v}.png")
    t = time.time(); bpy.ops.render.render(write_still=True); print("rendered", v, round(time.time() - t, 1), flush=True)
