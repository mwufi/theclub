"""M3 previews. usage: python render_views.py <view> [res_x] [samples]
views: plan | 4978 | 4987 | 4986 | cove_hero | plaster_hero | devices"""
import sys, math, time, json
import numpy as np
sys.path[:0] = ["/home/user/m3", "/home/user/m3/lib"]
import bpy, bmesh
from mathutils import Vector, Matrix
bpy.ops.wm.read_factory_settings(use_empty=True)
import materials as Mt
import lighting_physical as LP
import main_drywall_soffits as DS
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
view = argv[0] if argv else "plan"
resx = int(argv[1]) if len(argv) > 1 else 900
spp = int(argv[2]) if len(argv) > 2 else 64
expo = float(argv[3]) if len(argv) > 3 else 0.0
OUT = "/home/user/m3/out"
CAMS = "/mnt/project-files/sfo_club_main/contrib/m0-plan-measure"
sc = bpy.context.scene
t0 = time.time()
out = DS.install(lights=(view != "plan"))
print("build", round(time.time() - t0, 1))
ctx = bpy.data.collections.new("context"); sc.collection.children.link(ctx)
def flat(name, hexc, rough=0.8):
    return DS._plain("ctx_" + name, hexc, rough)
def box(name, x0, x1, y0, y1, z0, z1, mat):
    me = bpy.data.meshes.new(name); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((x0 + (v.co.x + .5) * (x1 - x0), y0 + (v.co.y + .5) * (y1 - y0), z0 + (v.co.z + .5) * (z1 - z0)))
    bm.to_mesh(me); bm.free(); me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); ctx.objects.link(ob); return ob
if view != "plan":
    box("floor", -22, 17, -8, 25, -0.05, 0.0, flat("floor", "6a655e", 0.45))
    wall = flat("wall", "d8d4cc", 0.85)
    box("mural_wall", -21, -5.6, 5.7, 6.0, 0, 3.0, flat("mural", "3e4a3a", 0.9))
    box("buffet_wall", 7.5, 7.8, 5, 23.5, 0, 3.0, flat("shimmer", "c9c6bd", 0.35))
    box("back_wall", -9, 7.5, 23.5, 23.8, 0, 3.0, wall)
    box("nook_wall", 7.0, 12, -1.1, -0.8, 0, 3.0, flat("dwood", "7a5434", 0.6))
    box("window_wall", -21.3, -21, 6, 22.5, 0, 3.0, flat("glass", "dfe6ea", 0.1))
    box("coffers", -21, -9, 10.6, 22.5, 3.2, 3.25, flat("coffer", "8a4a25", 0.6))
    box("oval1", -7, 3.5, 0, 11.5, 3.45, 3.5, flat("perf", "b8b2a8", 0.4))
    box("oval2", -9.5, 2, 15, 24, 3.45, 3.5, flat("perf2", "b8b2a8", 0.4))
    box("counter", 5.6, 7.5, 8.6, 18, 0, 0.9, flat("counter", "a8743f", 0.5))
    box("banquette", -21, -5.6, 6.0, 6.7, 0, 0.9, flat("banq", "2c3d2e", 0.8))
    # warm daylight-ish fill from the window + room fill
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.8, 0.85, 0.9, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 0.0
    for (x, y, e) in ((-1.8, 5.6, 900), (-3.8, 19.5, 900), (-15, 15, 600)):
        ld = bpy.data.lights.new("fill", "AREA"); ld.size = 6; ld.energy = e; ld.color = (1.0, 0.86, 0.72)
        o = bpy.data.objects.new("fill", ld); ctx.objects.link(o); o.location = (x, y, 3.4); o.rotation_euler = (0, 0, 0)
        o.rotation_euler = (math.pi, 0, 0)   # face down
    ld = bpy.data.lights.new("win", "AREA"); ld.shape = "RECTANGLE"; ld.size = 16; ld.size_y = 2.4; ld.energy = 900; ld.color = (0.85, 0.9, 1.0)
    o = bpy.data.objects.new("win", ld); ctx.objects.link(o); o.location = (-20.9, 14, 1.4); o.rotation_euler = (0, math.pi / 2, 0)
    o.rotation_euler = (math.pi / 2, 0, -math.pi / 2)
cam = bpy.data.cameras.new("cam"); co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
cam.sensor_fit = "HORIZONTAL"; cam.sensor_width = 36.0
def photo_cam(img, dC=(0, 0, 0)):
    p = json.load(open(CAMS + "/plan.json"))["cameras"][img]
    R = np.load(CAMS + f"/cams/{img}_R.npy")
    C = np.array(p["C"]) + np.array(dC)
    W, H = p["image_size"]
    M3 = Matrix(((R[0, 0], -R[0, 1], -R[0, 2]), (R[1, 0], -R[1, 1], -R[1, 2]), (R[2, 0], -R[2, 1], -R[2, 2])))
    co.matrix_world = Matrix.Translation(Vector(C)) @ M3.to_4x4()
    cam.lens = p["f_px"] / W * 36.0
    return W, H
def look(loc, tgt, lens):
    co.location = loc; co.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); cam.lens = lens
resy = int(resx * 0.75)
if view == "plan":
    co.location = (-4.5, 11.5, -1.0); co.rotation_euler = (math.pi, 0, 0); cam.type = "ORTHO"; cam.ortho_scale = 36
    resy = int(resx * 26 / 36)
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.0
    ld = bpy.data.lights.new("sun", "SUN"); ld.energy = 3.0; o = bpy.data.objects.new("sun", ld); ctx.objects.link(o); o.rotation_euler = (math.pi * 0.9, 0.2, 0)
elif view in ("4978", "4987", "4986", "4979"):
    # M0 placed 4978/4987/4979 by eye; these shifts put the camera where the photo's framing says it stood
    dC = {"4987": (6.6, 0.2, 0.0), "4978": (0.0, 0.0, 0.0)}.get(view, (0, 0, 0))
    W, H = photo_cam("IMG_" + view, dC)
    if H > W: resy = int(resx * H / W)
elif view == "cove_hero":
    look((7.2, 0.9, 1.5), (9.0, 2.3, 3.1), 30)
elif view == "plaster_hero":
    look((-8.2, 9.6, 1.4), (-7.3, 7.6, 2.5), 30)
elif view == "devices":
    look((-8.0, 8.4, 1.6), (-8.3, 8.6, 3.0), 50)
elif view == "buffet_hero":
    look((2.6, 10.5, 1.6), (5.3, 11.5, 2.75), 28)
sc.render.resolution_x = resx; sc.render.resolution_y = resy
LP.setup_render_physical(sc, "preview", resolution=(resx, resy))
sc.cycles.samples = spp
sc.render.resolution_x = resx; sc.render.resolution_y = resy
sc.view_settings.exposure = expo
sc.render.filepath = f"{OUT}/render_{view}.png"
t1 = time.time()
bpy.ops.render.render(write_still=True)
print("render", view, round(time.time() - t1, 1), "s")
