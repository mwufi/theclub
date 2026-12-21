"""Build the dressed buffet run in a minimal context room and render the preview cameras.
usage: python render_run.py -- <cams comma> <res_x> <samples> [save.blend]"""
import sys, time, math
sys.path[:0] = ["/home/claude/m23/work", "/home/claude/m23/lib"]
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
import main_buffet as B, lighting as LG, architecture as ARCH
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]
cams = a[0].split(",")
resx = int(a[1]); spp = int(a[2])
sc = bpy.context.scene
t0 = time.time()
path = B.default_path()
root = B.buffet_run(path)
print("build", round(time.time() - t0, 1), "path L", round(root["path_length"], 2))
# --- minimal context: floor, wall behind, wood soffit band with cove, ceiling
ctx = bpy.data.collections.new("context"); sc.collection.children.link(ctx)
acc = B.Acc()
acc.add(*B.box(-4, 10, -2, 22, -0.02, 0.0), "floor_grey")
B._BF["floor_grey"] = lambda n: B._food(n, "9d9a95", "a8a59f", rough=0.28, nscale=3, rand_amt=0, sss=0, bump=0.02)
B._BF["wall_white"] = lambda n: B._m_simple(n, "e8e6e1", rough=0.6)
acc.add(*B.prism(B._band(B._extend(path, 1.5, 1.5), -2.0, -2.15), 0, 3.2), "wall_white")
acc.add(*B.prism(B._band(B._extend(path, 1.5, 1.5), 1.2, -2.15), 2.78, 2.80), "wall_white")
acc.finish("ctx_shell", ctx)
sacc = B.Acc()
sacc.add(*B.prism(B._band(B._extend(path, 1.5, 1.5), 1.2, -2.0), 2.74, 2.78), "wood_cabinet_oak")
sacc.finish("ctx_wood_soffit", ctx)
LG.world_fill(color=(1.0, 0.78, 0.55), strength=0.05)
L = root["path_length"]
for i in range(8):
    q, t2, n2 = B.path_frame(path, (i + 0.5) * L / 8, -0.3)
    LG.downlight((q.x, q.y, 2.73), lumens=1100, kelvin=3000, beam=70)
for i in range(4):
    q, t2, n2 = B.path_frame(path, (i + 0.5) * L / 4, 2.5)
    LG.downlight((q.x, q.y, 2.73), lumens=1500, kelvin=3200, beam=90)
LG.setup_render(sc, resolution=(resx, int(resx * 0.75)), samples=spp, exposure=1.1, white_balance_k=4600)
sc.cycles.use_light_tree = True
try:
    sc.cycles.use_guiding = True
except Exception:
    pass
def obj_center(prefix):
    for o in bpy.data.objects:
        if o.name.startswith(prefix) and o.type == "EMPTY":
            return Vector(o.location)
CAMS = {
    # in-context, like IMG_4986: standing in the room, the run receding to the right
    "ctx": dict(loc=lambda: (6.0, 1.6, 1.55), aim=lambda: (7.9, 8.0, 0.95), lens=26),
    # in-context wide, straight on
    "front": dict(loc=lambda: (1.2, 12.5, 1.6), aim=lambda: (5.5, 12.8, 1.0), lens=22),
    # hero close-up: chafers under the guard
    "hero": dict(loc=lambda: tuple(obj_center("chafer.001") + Vector((-1.05, -0.35, 0.62))),
                 aim=lambda: tuple(obj_center("chafer.001") + Vector((0.0, 0.25, 0.08))), lens=35),
    # hero close-up: salads + fruit
    "salads": dict(loc=lambda: tuple(obj_center("fruit_salad_bowl") + Vector((-0.85, -0.15, 0.55))),
                   aim=lambda: tuple(obj_center("fruit_salad_bowl") + Vector((0.0, 0.0, 0.0))), lens=35),
    # coffee station
    "coffee": dict(loc=lambda: tuple(obj_center("coffee_machine.001") + Vector((-1.4, -0.4, 0.55))),
                   aim=lambda: tuple(obj_center("coffee_machine.001") + Vector((0.0, 0.3, 0.25))), lens=30),
}
import numpy as np
from mathutils import Matrix
M0CAM = {"4986": ((-0.14, 2.23, 1.61), "IMG_4986_R.npy", (2576, 1932)),
         "4979": ((1.0, 3.5, 1.6), "IMG_4979_R.npy", (1932, 2576))}
def matched(cam, key):
    C, rf, (W, H) = M0CAM[key]
    R = np.load("/home/claude/m23/cams/" + rf)          # rows: world axes in OpenCV cam coords
    X, Y, Z = R[:, 0], -R[:, 1], -R[:, 2]
    cam.matrix_world = Matrix(((X[0], Y[0], Z[0], C[0]), (X[1], Y[1], Z[1], C[1]), (X[2], Y[2], Z[2], C[2]), (0, 0, 0, 1)))
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.sensor_width = 36.0
    cam.data.lens = 1787.0 / W * 36.0
    sc.render.resolution_x = resx if W > H else int(resx * W / H)
    sc.render.resolution_y = int(resx * H / W) if W > H else resx
print("prep", round(time.time() - t0, 1))
for c in cams:
    cam = bpy.data.objects.new("cam_" + c, bpy.data.cameras.new("cam_" + c)); sc.collection.objects.link(cam)
    if c in M0CAM:
        matched(cam, c)
    else:
        cd = CAMS[c]
        sc.render.resolution_x, sc.render.resolution_y = resx, int(resx * 0.75)
        cam.data.lens = cd["lens"]
        cam.data.sensor_width = 36
        cam.location = cd["loc"]()
        cam.rotation_euler = (Vector(cd["aim"]()) - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    sc.render.filepath = f"/home/claude/m23/out/run_{c}.png"
    t1 = time.time()
    bpy.ops.render.render(write_still=True)
    print("render", c, round(time.time() - t1, 1))
if len(a) > 3:
    bpy.ops.wm.save_as_mainfile(filepath=a[3])
