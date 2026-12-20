"""Context render: 2 desks + chairs pushed in, seen from behind like IMG_4965, plus a stitch close-up.
/opt/bvenv/bin/python tools_render_chair_context.py OUTDIR v1|v2 [--res 700] [--samples 48]"""
import sys, os, math
LIB = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, LIB)
import bpy
from mathutils import Vector
import assets as A
import materials as MAT

out, ver = sys.argv[1], sys.argv[2]
res = int(sys.argv[sys.argv.index("--res") + 1]) if "--res" in sys.argv else 700
samples = int(sys.argv[sys.argv.index("--samples") + 1]) if "--samples" in sys.argv else 48
if ver == "v2":
    import chair
    chair.install()
sc = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = samples; sc.cycles.use_denoising = True
sc.render.resolution_x = res; sc.render.resolution_y = int(res * 0.75)
sc.view_settings.view_transform = "AgX"
w = bpy.data.worlds.new("w"); w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.08, 0.07, 0.06, 1); sc.world = w


def plane(name, verts, m):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], [(0, 1, 2, 3)]); me.materials.append(MAT.get(m))
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob); return ob


plane("floor", [(-3, -4, 0), (4, -4, 0), (4, 0.62, 0), (-3, 0.62, 0)], "carpet_grey")
plane("wall", [(-3, 0.62, 0), (4, 0.62, 0), (4, 0.62, 3), (-3, 0.62, 3)], "stone_tile_sculpted")
for i in range(2):
    A.build("desk_workstation", location=(0.75 + 1.5 * i, 0.31, 0))
    for j, dx in enumerate((-0.37, 0.37)):
        A.build("office_chair_sling", location=(0.75 + 1.5 * i + dx, -0.14 - 0.05 * ((i + j) % 2), 0),
                rotation_z=math.pi + (0.12 if (i + j) % 2 else -0.06))
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); cam.data.lens = 32; sc.collection.objects.link(cam)
sc.camera = cam


def aim(ob, t):
    ob.rotation_euler = (Vector(t) - ob.location).to_track_quat("-Z", "Y").to_euler()


for nm, loc, e, s in (("a", (1.5, -1.2, 2.7), 260, 2.0), ("b", (-1.5, -2.5, 2.4), 120, 2.5)):
    lo = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "AREA")); lo.data.color = (1, 0.85, 0.68)
    lo.data.energy = e; lo.data.size = s; lo.location = loc; sc.collection.objects.link(lo); aim(lo, (1.5, 0, 0.5))
cam.location = (1.0, -2.7, 1.45); aim(cam, (1.3, 0.0, 0.5))
sc.render.filepath = os.path.join(out, f"{ver}_context.png")
bpy.ops.render.render(write_still=True)
# stitch close-up of the back of chair 2
cam.data.lens = 60
cam.location = (2.2, -0.75, 0.95); aim(cam, (1.88, -0.35, 0.72))
sc.render.resolution_y = res
sc.render.filepath = os.path.join(out, f"{ver}_closeup.png")
bpy.ops.render.render(write_still=True)
print("ok", flush=True)
