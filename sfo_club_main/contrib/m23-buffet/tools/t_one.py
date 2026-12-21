import sys, time, math
sys.path[:0] = ["/home/claude/m23/work", "/home/claude/m23/lib"]
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
import main_buffet as B, lighting as LG
from mathutils import Vector
sc = bpy.context.scene
a = sys.argv[sys.argv.index("--")+1:]
spec, out = a[0], a[1]
dist = float(a[2]) if len(a) > 2 else 0.9
elev = float(a[3]) if len(a) > 3 else 0.5
items = spec.split(",")
n = len(items)
for i, w in enumerate(items):
    fn, _, arg = w.partition(":")
    kw = {}
    if arg:
        k, _, v = arg.partition("=")
        kw = {k: (eval(v) if v[:1] in "0123456789([-T" or v in ("True","False") else v)}
    getattr(B, fn)(location=(i * 0.75 - (n - 1) * 0.375, 0, 0), **kw)
acc = B.Acc(); acc.add(*B.box(-3, 3, -2, 3, -0.03, 0), "quartz_white"); acc.finish("floor")
LG.world_fill(color=(0.92, 0.88, 0.84), strength=0.35)
LG.downlight((0.2, -0.5, 1.8), lumens=2500, beam=80)
LG.downlight((-0.3, 0.6, 2.0), lumens=1200, beam=80)
LG.setup_render(sc, resolution=(900, 640), samples=48, exposure=0.4, white_balance_k=3600)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = 50
cam.location = (0.0, -dist * max(1, n * 0.8), elev)
d = Vector((0, 0, 0.12)) - cam.location
cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
sc.render.filepath = out
t0 = time.time()
bpy.ops.render.render(write_still=True)
print("render", time.time() - t0)
