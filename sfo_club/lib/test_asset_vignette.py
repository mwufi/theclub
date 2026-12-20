"""Integration check: desk-wall vignette using SPEC positions (compare with ref/IMG_4969 / IMG_4970).
/opt/bvenv/bin/python test_asset_vignette.py [--res 600] [--samples 48] -> previews/asset_vignette.png"""
import os
import sys
import math

LIB = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, LIB)
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
import assets as A  # noqa: E402

args = sys.argv[1:]
res = int(args[args.index("--res") + 1]) if "--res" in args else 600
samples = int(args[args.index("--samples") + 1]) if "--samples" in args else 48
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene
M = A.M


def plane(name, verts, m):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], [tuple(range(len(verts)))])
    me.materials.append(A.mat(m))
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    return ob


WY = 4.8
plane("wall", [(-0.5, WY, 0), (5.0, WY, 0), (5.0, WY, 2.6), (-0.5, WY, 2.6)], "stone_tile_sculpted")
plane("floor", [(-0.5, 1.5, 0), (5.0, 1.5, 0), (5.0, WY, 0), (-0.5, WY, 0)], "carpet_grey")
plane("ceiling", [(-0.5, 1.5, 2.6), (-0.5, WY, 2.6), (5.0, WY, 2.6), (5.0, 1.5, 2.6)], "acoustic_ceiling")

for i, cx in enumerate((0.75, 2.25, 3.75)):
    A.build("desk_workstation", location=(cx, WY - 0.31, 0))
    for dx in (-0.36, 0.36):
        A.build("office_chair_sling", location=(cx + dx, WY - 0.62 - 0.13, 0), rotation_z=math.pi + (0.08 if dx > 0 else -0.06),
                swivel=0.0)
for px in (0.85, 2.3, 3.75):
    A.build("framed_print", location=(px, WY, 1.72 - 0.375))
for x, n in ((1.55, "data_plate"), (1.68, "outlet_plate"), (3.0, "data_plate"), (3.13, "outlet_plate"),
             (0.1, "outlet_plate")):
    A.build(n, location=(x, WY, 1.02 - 0.0575))
A.build("laptop_open", location=(1.8, WY - 0.33, 0.74), rotation_z=-0.08)
A.build("water_glass", location=(1.58, WY - 0.45, 0.74))
A.build("table_tent_sign", location=(3.05, WY - 0.06, 0.74))
A.build("rolling_suitcase", location=(1.55, WY - 1.05, 0), rotation_z=0.3)
A.build("backpack", location=(1.15, WY - 1.2, 0), rotation_z=-0.5)
for x in (1.2, 3.3):
    A.build("recessed_downlight", location=(x, WY - 1.2, 2.6))
A.build("smoke_detector", location=(2.3, WY - 1.8, 2.6))

w = bpy.data.worlds.new("w")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.02, 0.018, 0.015, 1)
sc.world = w
ld = bpy.data.lights.new("cove", "AREA")
ld.shape = "RECTANGLE"; ld.size = 5.0; ld.size_y = 0.3; ld.energy = 220; ld.color = (1, 0.72, 0.45)
lo = bpy.data.objects.new("cove", ld); sc.collection.objects.link(lo)
lo.location = (2.2, WY - 0.3, 2.55)
ld2 = bpy.data.lights.new("fill", "AREA"); ld2.size = 3; ld2.energy = 70; ld2.color = (1, 0.85, 0.7)
lo2 = bpy.data.objects.new("fill", ld2); sc.collection.objects.link(lo2)
lo2.location = (2.3, 1.6, 2.4); lo2.rotation_euler = (math.radians(-60), 0, 0)

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.lens = 26
sc.collection.objects.link(cam)
sc.camera = cam
cam.location = (2.6, 1.75, 1.5)
d = Vector((2.25, WY, 1.05)) - cam.location
cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()

sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = samples
sc.cycles.use_denoising = True
sc.render.resolution_x = res
sc.render.resolution_y = int(res * 0.75)
sc.view_settings.view_transform = "AgX"
sc.render.filepath = os.path.join(LIB, "previews", "asset_vignette.png")
bpy.ops.render.render(write_still=True)
print("wrote", sc.render.filepath)
