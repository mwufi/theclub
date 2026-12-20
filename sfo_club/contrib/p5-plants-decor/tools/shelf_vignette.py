"""Shelf vignette (back-right nook shelves, video_0.5 view). usage: shelf_vignette.py v1|v2 out.png [res] [samples]"""
import sys, math
sys.path.insert(0, "/home/claude/sfo_club/lib")
import bpy
from mathutils import Vector
import assets as A, materials as M
ver, out = sys.argv[1], sys.argv[2]
res = int(sys.argv[3]) if len(sys.argv) > 3 else 600
spp = int(sys.argv[4]) if len(sys.argv) > 4 else 48
if ver == "v2":
    import decor as D
    D.install()
sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = spp; sc.cycles.use_denoising = True
sc.render.resolution_x = int(res * 0.9); sc.render.resolution_y = res
sc.view_settings.view_transform = "AgX"; sc.view_settings.exposure = -0.8
w = bpy.data.worlds.new("w"); w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.02, 0.018, 0.015, 1); sc.world = w

def plane(name, size, loc, rot, m):
    me = bpy.data.meshes.new(name)
    sx, sy = size
    me.from_pydata([(-sx/2, -sy/2, 0), (sx/2, -sy/2, 0), (sx/2, sy/2, 0), (-sx/2, sy/2, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(m); ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    ob.location = loc; ob.rotation_euler = rot; return ob
# slat backdrop: real slats (4 cm, 2 cm gap) on black felt
plane("felt", (2.0, 1.6), (0, 0.0, 1.7), (math.pi/2, 0, 0), M.get("fabric_black"))
slat = M.get("wood_slat_oak")
for i in range(-17, 18):
    b = bpy.data.meshes.new("slat"); import bmesh
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bm.to_mesh(b); bm.free()
    b.materials.append(slat); o = bpy.data.objects.new("slat", b); sc.collection.objects.link(o)
    o.location = (i * 0.06, -0.01, 1.7); o.scale = (0.04, 0.02, 1.6)
    bpy.context.view_layer.update(); o.data.transform(o.matrix_basis); o.matrix_basis.identity()
SH = -0.02  # shelves mount on slat face
for z in (1.55, 1.88):
    A.build("floating_shelf", location=(0, SH, z))
top, low = 1.92, 1.59
y = SH - 0.12
A.build("small_framed_art", location=(-0.42, SH - 0.05, top))
A.build("glass_votive_smoke", location=(-0.24, y, top)); A.build("glass_votive_smoke", location=(-0.17, y + 0.03, top))
if ver == "v2":
    A.build("potted_fern", location=(0.08, y, top), habit="upright", seed=4, trailers=7)
    A.build("potted_fern", location=(-0.42, y, low), habit="boston", seed=21, trailers=6)
else:
    A.build("potted_fern", location=(0.08, y, top))
    A.build("potted_fern", location=(-0.42, y, low), seed=21)
A.build("stacked_stones_decor", location=(0.36, y, top))
A.build("book_stack", location=(0.02, y, low))
A.build("decor_bowl_amber", location=(0.45, y, low))
# light: warm cove glow from the soffit above/front + soft fill
def area(name, loc, rot, size, power, col):
    l = bpy.data.lights.new(name, "AREA"); l.size = size; l.energy = power; l.color = col
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = rot
area("cove", (0.0, -0.6, 2.75), (math.radians(25), 0, 0), 1.5, 70, (1.0, 0.82, 0.6))
area("fill", (-0.8, -2.2, 1.4), (math.radians(80), 0, math.radians(-25)), 2.0, 30, (1.0, 0.9, 0.8))
s = bpy.data.lights.new("down", "SPOT"); s.energy = 25; s.spot_size = math.radians(90); s.color = (1, 0.85, 0.7)
so = bpy.data.objects.new("down", s); sc.collection.objects.link(so); so.location = (0.3, -0.5, 2.9)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = 40
cam.location = (-0.35, -1.55, 1.40)
d = Vector((0.0, -0.1, 1.76)) - cam.location
cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
sc.render.filepath = out
bpy.ops.render.render(write_still=True)
