"""Preview renders for M10.
/opt/bvenv/bin/python render_m10.py <view> <out.png> [res] [spp] [k=v ...]
studio views: front34, rear34, side, front, top, macro_welt, macro_seat, macro_base, handle
context views (with M7's bar if importable, else proxies): ctx_4992 (along the stools), ctx_4989 (wide, from the
club chairs), ctx_4991 (the curved kitchen end with the handle stool)
Env: M7_DIR = path to contrib/m7-bar-counter (default: ../../m7-bar-counter)."""
import sys, os, math, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.environ.get("M7_DIR", os.path.join(HERE, "..", "..", "m7-bar-counter")))
import bpy, mathutils
import numpy as np
import main_bar_stools as BS

view = sys.argv[1]; out = sys.argv[2]
res = int(sys.argv[3]) if len(sys.argv) > 3 else 900
spp = int(sys.argv[4]) if len(sys.argv) > 4 else 64
kw = {}
for a in sys.argv[5:]:
    k, v = a.split("=")
    try:
        v = eval(v)
    except Exception:
        pass
    kw[k] = v
opts = {k: kw.pop(k) for k in list(kw) if k.startswith("_")}

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
coll = sc.collection


def mat(name, col, rough=0.5, metal=0.0, emit=None, es=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = es
    return m


def box(name, c, s, m, rot=0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c)
    o = bpy.context.object; o.name = name; o.scale = s; o.rotation_euler[2] = rot
    bpy.ops.object.transform_apply(scale=True)
    o.data.materials.append(m)
    return o


def area(loc, tgt, energy, size, color=(1, 0.82, 0.62), sy=None):
    bpy.ops.object.light_add(type="AREA", location=loc)
    l = bpy.context.object; l.data.energy = energy; l.data.size = size
    if sy:
        l.data.shape = "RECTANGLE"; l.data.size_y = sy
    l.data.color = color
    d = mathutils.Vector(tgt) - mathutils.Vector(loc)
    l.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return l


studio = not view.startswith("ctx")
cams = {
    # location, look-at, focal (mm)
    "front34": ((-1.05, -1.55, 1.15), (0.0, 0.0, 0.62), 50),
    "rear34": ((1.10, 1.50, 1.30), (0.0, 0.02, 0.66), 50),
    "side": ((2.0, 0.0, 0.78), (0.0, 0.0, 0.62), 50),
    "front": ((0.0, -2.0, 0.80), (0.0, 0.0, 0.62), 50),
    "rear": ((0.0, 2.2, 1.05), (0.0, 0.0, 0.62), 50),
    "top": ((-0.35, -0.75, 1.55), (0.0, 0.0, 0.80), 40),
    "macro_welt": ((0.33, 0.42, 1.12), (0.12, 0.20, 1.04), 60),
    "macro_seat": ((-0.30, -0.55, 0.95), (0.0, -0.12, 0.74), 60),
    "macro_base": ((0.45, -0.55, 0.38), (0.15, -0.15, 0.25), 55),
    "handle": ((0.9, 1.45, 1.35), (0.0, 0.1, 0.85), 45),
}

if studio:
    root = BS.bar_stool(location=(0, 0, 0), rotation_z=0.0, collection=coll, seed=int(opts.get("_seed", 3)), **kw)
    # cyclorama
    bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 0, 0))
    fl = bpy.context.object
    fl.data.materials.append(mat("floor", (0.11, 0.105, 0.10), 0.45))
    bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 4.5, 3), rotation=(math.radians(90), 0, 0))
    bpy.context.object.data.materials.append(mat("bg", (0.24, 0.22, 0.20), 0.8))
    bpy.ops.mesh.primitive_plane_add(size=12, location=(0, -6, 3), rotation=(math.radians(90), 0, 0))
    bpy.context.object.data.materials.append(mat("bg2", (0.24, 0.22, 0.20), 0.8))
    area((-1.6, -1.8, 2.6), (0, 0, 0.7), 260, 1.6)                       # warm key
    area((2.2, -0.6, 1.4), (0, 0, 0.7), 70, 2.0, (0.95, 0.9, 0.85))     # cool fill
    area((0.6, 2.4, 2.4), (0, 0, 0.9), 160, 1.0)                         # rim
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.05, 0.045, 0.04, 1)
    if view == "handle" and not kw.get("handle"):
        pass
    loc, tgt, f = cams[view]
    wb = 4300
else:
    # ---- context: M7 bar (if importable) with these stools along it ----
    L = 9.6
    try:
        import main_bar_counter as BC
        bar = BC.build_bar_counter(location=(0, 0, 0), rotation_z=0.0, collection=coll, seed=7)
        pos = BC.stool_positions(bar)
        have_bar = True
    except Exception as e:
        print("no M7:", e)
        have_bar = False
        pos = [(0.45 + 0.62 * i, -0.42, 0.0) for i in range(15)]
        box("barproxy", (L / 2, 0.3, 0.53), (L, 0.6, 1.07), mat("bp", (0.05, 0.05, 0.05), 0.3))
    roots = BS.stools_along_bar(positions=pos, collection=coll, seed=int(opts.get("_seed", 1)), **kw)
    floor_m = mat("floor", (0.16, 0.16, 0.165), 0.35)
    box("floor", (L / 2, 0, -0.01), (L + 12, 14, 0.02), floor_m)
    box("penny", (L / 2 - 0.4, -0.55, 0.0005), (L + 0.8, 1.1, 0.002), mat("penny", (0.55, 0.54, 0.52), 0.3))
    box("backwall", (L / 2, 2.3, 1.6), (L + 6, 0.1, 3.4), mat("greenwall", (0.035, 0.07, 0.06), 0.6))
    box("bbcounter", (L / 2, 1.95, 0.47), (L - 0.4, 0.5, 0.94), mat("backbar", (0.02, 0.02, 0.02), 0.4))
    shelf_m = mat("shelf", (0.30, 0.16, 0.07), 0.5)
    for z in (1.35, 1.75, 2.15):
        box("shelf", (L / 2, 2.1, z), (L - 0.4, 0.3, 0.03), shelf_m)
    rng = np.random.default_rng(3)
    bottle_cols = [(0.4, 0.2, 0.05), (0.08, 0.2, 0.08), (0.8, 0.8, 0.8), (0.5, 0.05, 0.05), (0.6, 0.45, 0.1)]
    for z in (1.365, 1.765):
        x = 0.4
        while x < L - 0.4:
            h = rng.uniform(0.22, 0.32)
            bpy.ops.mesh.primitive_cylinder_add(radius=0.035, depth=h, location=(x, 2.1, z + h / 2), vertices=12)
            bpy.context.object.data.materials.append(mat("b", bottle_cols[rng.integers(5)], 0.1))
            x += rng.uniform(0.08, 0.12)
    box("ceiling", (L / 2, 0, 3.05), (L + 12, 14, 0.02), mat("ceil", (0.5, 0.25, 0.12), 0.6, emit=(1.0, 0.55, 0.25), es=0.35))
    box("soffit", (L / 2, 1.4, 2.65), (L + 0.6, 1.6, 0.25), mat("soffit", (0.02, 0.02, 0.02), 0.5))
    box("column", (-0.9, 1.35, 1.5), (0.9, 0.7, 3.0), mat("plaster", (0.75, 0.73, 0.70), 0.8))
    for x in np.arange(0.5, L, 1.6):
        bpy.ops.object.light_add(type="SPOT", location=(x, -1.6, 3.0))
        l = bpy.context.object; l.data.energy = 35; l.data.spot_size = math.radians(60)
        l.data.color = (1.0, 0.78, 0.55)
    area((L / 2, -5, 2.5), (L / 2, 0, 0.8), float(opts.get("_fill", 25)), 8, (1.0, 0.85, 0.7), sy=1.0)
    # window light from the far (+x) end, as in IMG_4992
    area((L + 2.5, -1.0, 1.5), (L / 2, -0.5, 0.8), float(opts.get("_win", 120)), 3.0, (0.85, 0.9, 1.0), sy=2.0)
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.02, 0.018, 0.016, 1)
    cams_ctx = {
        # IMG_4992: standing behind the stools near the kitchen end, looking along the row toward the window
        "ctx_4992": ((1.35, -1.30, 1.45), (5.2, 0.0, 0.75), 24),
        # IMG_4989: wide, from the club chairs, a few metres out
        "ctx_4989": ((5.2, -5.4, 1.25), (4.8, 0.3, 1.1), 22),
        # IMG_4991: the kitchen end, from in front
        "ctx_4991": ((2.4, -2.9, 1.45), (0.3, 0.0, 0.8), 26),
        "ctx_close": ((2.3, -1.35, 1.05), (3.4, -0.35, 0.80), 30),
    }
    loc, tgt, f = cams_ctx[view]
    wb = 4300

cd = bpy.data.cameras.new("cam"); cd.lens = f; cd.sensor_width = 36
cam = bpy.data.objects.new("cam", cd); coll.objects.link(cam); sc.camera = cam
cam.location = loc
d = mathutils.Vector(tgt) - mathutils.Vector(loc)
cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
if view.startswith("macro"):
    cd.dof.use_dof = True; cd.dof.focus_distance = d.length; cd.dof.aperture_fstop = 5.6

r = sc.render
r.engine = "CYCLES"; sc.cycles.device = "CPU"
sc.cycles.samples = spp; sc.cycles.use_denoising = True
sc.cycles.use_light_tree = True
r.resolution_x = res; r.resolution_y = int(res * (0.75 if not view.startswith("ctx") else 0.75))
if view in ("front", "side", "rear", "handle"):
    r.resolution_y = int(res * 1.0)
r.filepath = out
sc.view_settings.view_transform = "AgX"
sc.view_settings.use_white_balance = True
sc.view_settings.white_balance_temperature = float(opts.get("_wb", wb))
sc.view_settings.exposure = float(opts.get("_exp", 0.0))
t = time.time()
bpy.ops.render.render(write_still=True)
print("RENDER_SECONDS", round(time.time() - t, 1))
