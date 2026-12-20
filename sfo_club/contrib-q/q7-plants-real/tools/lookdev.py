"""Isolated look-dev: both habits on a black shelf in front of a warm wall. args: out.png res spp [cam]"""
import sys, math
sys.path.insert(0, "/home/claude/w/lib")
import bpy
from mathutils import Vector
out, res, spp = sys.argv[-4], int(sys.argv[-3]), int(sys.argv[-2]); camk = sys.argv[-1]
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
import plants_real as PR, assets as A, lighting as L
PR.install()
scn = bpy.context.scene
A.build("potted_fern", location=(-0.28, 0, 0), habit="upright", seed=4)
A.build("potted_fern", location=(0.30, 0, 0), habit="boston", seed=21)
def plane(name, size, loc, rot, col, rough=0.6):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name; o.scale = (*size, 1)
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
    o.data.materials.append(m)
plane("shelf", (1.6, 0.30), (0, -0.03, -0.0005), (0, 0, 0), (0.02, 0.02, 0.02), 0.4)
plane("wall", (2.0, 1.2), (0, 0.13, 0.4), (math.pi / 2, 0, 0), (0.30, 0.17, 0.08))
plane("under", (1.6, 0.30), (0, -0.03, -0.035), (math.pi, 0, 0), (0.02, 0.02, 0.02), 0.4)
# warm cove from above-front, cool-ish fill, rim from the side
def area(name, loc, tgt, size, W, K):
    ld = bpy.data.lights.new(name, "AREA"); ld.size = size; ld.energy = W
    ld.color = L.kelvin_to_rgb(K)[:3]
    o = bpy.data.objects.new(name, ld); scn.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
area("key", (0.2, -0.6, 1.2), (0, 0, 0.25), 1.2, 260, 2900)
area("fill", (-1.0, -1.4, 0.3), (0, 0, 0.25), 1.5, 60, 3500)
area("rim", (1.0, 0.05, 0.9), (0, 0, 0.3), 0.4, 60, 2700)
w = bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[1].default_value = 0.05; scn.world = w
cams = {"front": ((0.0, -1.25, 0.05), (0.0, 0, 0.30), 40),
        "close": ((-0.18, -0.45, 0.20), (-0.27, 0, 0.30), 50),
        "under": ((0.25, -0.40, 0.02), (0.30, 0, 0.26), 35),
        "macro": ((-0.02, -0.26, 0.17), (-0.10, -0.05, 0.21), 50),
        "macro_under": ((-0.40, -0.22, 0.12), (-0.38, -0.05, 0.22), 50),
        "top": ((0.3, -0.35, 0.55), (0.30, 0, 0.22), 45)}
loc, tgt, lens = cams[camk]
cd = bpy.data.cameras.new("c"); cd.lens = lens; cd.sensor_width = 36
co = bpy.data.objects.new("c", cd); scn.collection.objects.link(co); co.location = loc
co.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); scn.camera = co
L.setup_render(scn, resolution=(res, int(res * 0.75)), samples=spp, exposure=0.0, white_balance_k=3600)
scn.cycles.use_guiding = True
scn.render.filepath = out
bpy.ops.render.render(write_still=True)
