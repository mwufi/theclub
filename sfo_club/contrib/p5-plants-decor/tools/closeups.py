"""v2 per-asset close-ups. usage: closeups.py outdir [res] [samples] [names...]"""
import sys, math, os
sys.path.insert(0, "/home/claude/sfo_club/lib")
import bpy
from mathutils import Vector
import assets as A, decor as D
D.install()
outdir = sys.argv[1]; res = int(sys.argv[2]); spp = int(sys.argv[3]); only = sys.argv[4:]
JOBS = {
  "fern_boston": ("potted_fern", dict(habit="boston", seed=21, trailers=6), (25, 18, 0.36)),
  "fern_macro": ("potted_fern", dict(habit="boston", seed=21, trailers=6), (35, 30, 0.13)),
  "fern_upright": ("potted_fern", dict(habit="upright", seed=4, trailers=7), (25, 12, 0.40)),
  "fern_seed_b": ("potted_fern", dict(habit="boston", seed=5, trailers=4, fronds=60), (25, 18, 0.36)),
  "vase_stacked": ("vase_ceramic", {}, (20, 12, 0.36)),
  "stones": ("stacked_stones_decor", {}, (20, 12, 0.22)),
  "books": ("book_stack", {}, (25, 15, 0.42)),
  "framed_art": ("small_framed_art", {}, (15, 6, 0.46)),
}
sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = spp; sc.cycles.use_denoising = os.environ.get("NODN") is None
sc.render.resolution_x = sc.render.resolution_y = res
sc.view_settings.view_transform = "AgX"
w = bpy.data.worlds.new("w"); w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.05, 0.048, 0.045, 1); sc.world = w
fm = bpy.data.materials.new("floor"); fm.use_nodes = True
fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.03, 0.03, 0.03, 1)
me = bpy.data.meshes.new("floor"); me.from_pydata([(-5,-5,0),(5,-5,0),(5,5,0),(-5,5,0)], [], [(0,1,2,3)]); me.materials.append(fm)
fl = bpy.data.objects.new("floor", me); sc.collection.objects.link(fl)
wl = bpy.data.objects.new("wall", me.copy()); sc.collection.objects.link(wl); wl.rotation_euler = (math.pi/2, 0, 0); wl.location = (0, 0.12, 0)
wm = bpy.data.materials.new("wallm"); wm.use_nodes = True
wm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.12, 0.08, 0.05, 1); wl.data.materials[0] = wm
def area(loc, size, power, col):
    l = bpy.data.lights.new("a", "AREA"); l.size = size; l.energy = power; l.color = col
    o = bpy.data.objects.new("a", l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector((0, 0, 0.15)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
area((-0.8, -1.0, 1.2), 1.0, 60, (1, 0.88, 0.75)); area((0.9, -0.6, 0.6), 0.8, 18, (0.9, 0.95, 1))
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = 50; cam.data.clip_start = 0.01
prev = None
for key, (name, kw, (az, el, dist)) in JOBS.items():
    if only and key not in only: continue
    if prev: 
        for c in [prev] + list(prev.children_recursive): bpy.data.objects.remove(c)
    r = A.build(name, cache=False, **kw); prev = r
    bpy.context.view_layer.update()
    pts = [c.matrix_world @ Vector(v) for c in r.children_recursive if c.type == "MESH" for v in c.bound_box]
    ctr = sum(pts, Vector()) / len(pts)
    a, e = math.radians(az), math.radians(el)
    cam.location = ctr + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * dist * 2.2
    cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()

    sc.render.filepath = os.path.join(outdir, key + ".png")
    bpy.ops.render.render(write_still=True)
