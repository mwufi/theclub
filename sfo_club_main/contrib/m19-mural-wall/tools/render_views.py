"""Render M19 previews. usage: /opt/bvenv/bin/python tools/render_views.py <view> [res_x] [samples] [exposure] [cam_z]
views: context (IMG_4996 matched camera), hero (bird + peaks with scallops), macro (print + emboss), elev (ortho)"""
import sys, os, math, time
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "lib"), "/mnt/project-files/sfo_club/contrib-q/q2-lighting-physics",
                "/mnt/project-files/sfo_club/lib"]   # copy these locally for speed
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix
bpy.ops.wm.read_factory_settings(use_empty=True)
import lighting_physical as LP
import main_mural_wall as MW

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
view = argv[0] if argv else "context"
resx = int(argv[1]) if len(argv) > 1 else 1288
spp = int(argv[2]) if len(argv) > 2 else 96
expo = float(argv[3]) if len(argv) > 3 else 0.0
CAMC = tuple(float(v) for v in argv[4].split(",")) if len(argv) > 4 else (-11.59, 9.22, 1.62)  # fitted to IMG_4996
sc = bpy.context.scene
X0, Y0 = -21.0, 6.0
root = MW.build(location=(X0, Y0, 0.0), soffit=True)
L = MW.DEFAULTS["length"]
Z1 = MW.DEFAULTS["z1"]
col = sc.collection


def box(name, x0, x1, y0, y1, z0, z1, mat):
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = x0 + (v.co.x + 0.5) * (x1 - x0); v.co.y = y0 + (v.co.y + 0.5) * (y1 - y0)
        v.co.z = z0 + (v.co.z + 0.5) * (z1 - z0)
    bm.to_mesh(me); bm.free(); me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); col.objects.link(ob); return ob


F = MW._flat
floor = box("floor", -22, -3, 0, 14, -0.05, 0.0, F("ctx_porcelain", (0.16, 0.15, 0.14), 0.35))
ceil = box("ceiling", -22, -3, 7.6, 14, 3.0, 3.05, F("ctx_ceiling", (0.70, 0.62, 0.52), 0.9))
# white east end block (carries the TV in the real room)
box("end_block", X0 + L, X0 + L + 0.45, Y0 - 0.1, Y0 + 0.75, 0.0, Z1 + 0.06, F("ctx_white", (0.80, 0.79, 0.76), 0.6))
# PROXY banquette (M? builds the real channel-tufted one): seat + channelled back, dark green
green = F("ctx_banquette_green", (0.010, 0.022, 0.016), 0.45)
box("banq_seat", X0, X0 + L, Y0 + 0.08, Y0 + 0.70, 0.0, 0.46, green)
ch = 0.16
n = int(L / ch)
for i in range(n):
    x = X0 + i * L / n
    box(f"banq_ch{i:03d}", x + 0.004, x + L / n - 0.004, Y0 + 0.02, Y0 + 0.24, 0.46, 0.96, green)
# amber cove on the soffit's north edge (photo: warm wash on the wood fascia / ceiling)
cov = LP.cove_strip([(X0, Y0 + 1.62, 2.62), (X0 + L, Y0 + 1.62, 2.62)], lumens_per_m=300, kelvin=2200,
                    closed=False) if hasattr(LP, "cove_strip") else None
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0.95, 0.85, 0.72, 1); bg.inputs[1].default_value = 0.08
# the rest of the bar zone: dim warm fill from the coffered ceiling
ld = bpy.data.lights.new("fill", "AREA"); ld.size = 8; ld.energy = 1400; ld.color = (1.0, 0.66, 0.38)
fo = bpy.data.objects.new("fill", ld); col.objects.link(fo); fo.location = (X0 + L / 2, Y0 + 5.5, 2.95)

cam = bpy.data.cameras.new("cam"); co = bpy.data.objects.new("cam", cam); col.objects.link(co); sc.camera = co
cam.sensor_width = 36.0
resy = int(resx * 0.75)


def look(loc, tgt, lens):
    co.location = loc
    d = Vector(tgt) - Vector(loc)
    co.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam.lens = lens


if view == "context":
    R = np.load(os.path.join(HERE, "..", "m0-plan-measure", "cams", "IMG_4996_R.npy"))     # world = R @ cam(OpenCV)
    Mx = Matrix(((R[0, 0], -R[0, 1], -R[0, 2]), (R[1, 0], -R[1, 1], -R[1, 2]), (R[2, 0], -R[2, 1], -R[2, 2])))
    co.matrix_world = Matrix.Translation(CAMC) @ Mx.to_4x4()
    cam.lens = 1787.0 / 2576.0 * 36.0
elif view == "hero":
    look((X0 + L - 13.6, Y0 + 2.6, 1.55), (X0 + L - 12.4, Y0, 1.85), 32.0)
elif view == "macro":
    look((X0 + L - 7.75, Y0 + 0.55, 1.62), (X0 + L - 7.55, Y0, 1.70), 50.0)
elif view == "elev":
    look((X0 + L / 2, Y0 + 14.0, 1.5), (X0 + L / 2, Y0, 1.5), 50.0)
    cam.type = "ORTHO"; cam.ortho_scale = L + 0.6; resy = int(resx * 2.9 / (L + 0.6))
LP.setup_render_physical(sc, dict(samples=spp, threshold=0.02, min_samples=16, training=64), resolution=(resx, resy))
if view in ("hero", "macro"):
    LP.physical_camera(co, focus="auto")
vs = sc.view_settings
vs.use_white_balance = True
vs.white_balance_temperature = 5200.0
vs.white_balance_tint = 0.0
vs.exposure = expo
if os.environ.get("M19_DLONLY"):
    fo.data.energy = 0; bg.inputs[1].default_value = 0
    for o in bpy.data.objects:
        if "cove" in o.name: o.hide_render = True
    view = view + "_dlonly"
sc.render.image_settings.file_format = "PNG"
os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
sc.render.filepath = os.path.join(HERE, "out", f"render_{view}.png")
t = time.time()
bpy.ops.render.render(write_still=True)
print("render s", time.time() - t)
