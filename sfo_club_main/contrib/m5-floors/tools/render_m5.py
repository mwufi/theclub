"""render_m5.py <view> <out.png> [res_x] [spp] [key=value ...]
Look-dev / matched-camera renders of M5 floors with a neutral room shell.
Views: hex_close hex_macro mosaic_end mosaic_macro porcelain rug_edge overview  + photo cams: 4975 4976 4986 4991 4992"""
import sys, os, math, json, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import bpy, numpy as np
from mathutils import Matrix, Vector
import main_floors as FL

PLAN = os.environ.get("M0_DIR", "/mnt/project-files/sfo_club_main/contrib/m0-plan-measure")
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
view, out = argv[0], argv[1]
resx = int(argv[2]) if len(argv) > 2 else 1000
spp = int(argv[3]) if len(argv) > 3 else 64
kw = {}
for a in argv[4:]:
    k, v = a.split("="); kw[k] = eval(v)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
t0 = time.time()
FL.build_floors(**kw)
if view in ('rug_edge', 'rug_macro'):
    rg = bpy.data.objects['rug_star']; L0 = FL.LAYOUT['rugs'][0]
    FL.build_rug_pile(rg, 'ellipse', L0['size'], L0['band'], focus=(0.35, -3.45), radius=0.75 if view=='rug_edge' else 0.35)
tb = time.time() - t0

def mat(name, col, rough=0.8, emit=None):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*emit[0], 1); b.inputs["Emission Strength"].default_value = emit[1]
    return m

def box(name, c, s, m):
    me = bpy.data.meshes.new(name)
    x, y, z = c; a, b_, h = [v / 2 for v in s]
    V = [(x+i*a, y+j*b_, z+k*h) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]
    F = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me.from_pydata(V, [], F); me.materials.append(m)
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob); return ob

# --- neutral shell: walls along the floor outline, ceiling at 3.0, columns, a bar-die proxy, buffet toe
wall = mat("shell_wall", (0.62, 0.60, 0.57), 0.85)
dark = mat("shell_dark", (0.03, 0.03, 0.035), 0.5)
wood = mat("shell_wood", (0.30, 0.14, 0.06), 0.5)
L = FL.LAYOUT
P = L["floor_outline"]
for i in range(len(P)):
    a = np.array(P[i]); b = np.array(P[(i + 1) % len(P)]); d = b - a; n = np.linalg.norm(d)
    if abs(a[1]) < 1e-6 and abs(b[1]) < 1e-6:
        continue   # storefront / open side along y = 0
    ob = box(f"wall{i}", (0, 0, 0), (n, 0.12, 3.0), wall)
    ob.location = (*(a + b) / 2, 1.5); ob.rotation_euler = (0, 0, math.atan2(d[1], d[0]))
    # push outward a bit (outline is CCW?) -> walls straddle the line; fine for renders
ceil = box("ceiling", (-4.5, 11.75, 3.05), (34, 26, 0.1), mat("shell_ceil", (0.75, 0.74, 0.72), 0.9))
if view == "overview": ceil.visible_camera = False
for (x, y) in L["columns"]:
    box("col", (x, y, 1.5), (0.8, 0.8, 3.0), dark)
y0 = L["bar_front_y"]; x0, x1 = L["bar_x"]
box("bar_die", ((x0 + x1 - 0.7) / 2, y0 + 0.3, 0.53), (x1 - x0 - 0.7, 0.6, 1.07), dark)
box("bar_top", ((x0 + x1) / 2, y0 + 0.2, 1.08), (x1 - x0, 0.8, 0.05), dark)
box("buffet", (L["buffet_toe_x"] + 0.45, 13.5, 0.45), (0.9, 9.0, 0.9), wood)
# work-room storefront line (dark frame stub) so the door view reads
box("store_L", (-0.47, 0, 1.45), (0.05, 0.05, 2.9), dark); box("store_R", (0.47, 0, 1.45), (0.05, 0.05, 2.9), dark)

# --- light: warm grid of area lights under the ceiling + a soft fill; daylight window on -x
def area(loc, size, power, temp_rgb=(1.0, 0.87, 0.74)):
    l = bpy.data.lights.new("a", "AREA"); l.size = size; l.energy = power; l.color = temp_rgb
    o = bpy.data.objects.new("a", l); o.location = loc; sc.collection.objects.link(o); return o
for x in np.arange(-19, 11, 2.5):
    for y in np.arange(1, 23, 2.5):
        if FL.regions.__defaults__ is None:
            pass
        area((x, y, 2.95), 0.6, float(os.environ.get('GRID_W', '25')))
win = bpy.data.lights.new("win", "AREA"); win.shape = "RECTANGLE"; win.size = 16; win.size_y = 2.6
win.energy = 9000; win.color = (0.85, 0.92, 1.0)
wo = bpy.data.objects.new("win", win); wo.location = (-20.8, 14, 1.4); wo.rotation_euler = (0, math.radians(-90), 0)
sc.collection.objects.link(wo)
sc.world = bpy.data.worlds.new("w"); sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.02, 0.02, 0.025, 1)

# --- camera
cam = bpy.data.cameras.new("cam"); co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
VIEWS = dict(
    hex_close=((0.55, -0.55, 1.05), (1.0, 1.2, 0.0), 35),
    hex_macro=((1.05, 0.35, 0.30), (1.25, 0.95, 0.0), 50),
    mosaic_end=((-9.3, 18.7, 1.35), (-10.5, 20.5, 0.0), 30),
    mosaic_macro=((-12.0, 19.75, 0.32), (-12.25, 20.35, 0.0), 50),
    porcelain=((-3.2, 0.6, 1.5), (-3.0, 3.6, 0.0), 30),
    rug_edge=((-0.6, 0.75, 0.55), (-1.1, 1.95, 0.0), 40),
    rug_macro=((-0.95, 1.55, 0.22), (-1.15, 2.05, 0.0), 50),
    overview=((-3.0, -2.0, 14.0), (-3.0, 10.0, 0.0), 18),
)
W, H = resx, int(resx * 0.75)
sc.render.resolution_x, sc.render.resolution_y = W, H
if view in VIEWS:
    loc, tgt, lens = VIEWS[view]
    co.location = loc
    d = Vector(tgt) - Vector(loc); co.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam.lens = lens; cam.sensor_width = 36
    if view.endswith("macro"):
        cam.dof.use_dof = True; cam.dof.focus_distance = d.length; cam.dof.aperture_fstop = 5.6
else:
    img = "IMG_" + view
    pl = json.load(open(os.path.join(PLAN, "plan.json")))["cameras"][img]
    R = np.load(os.path.join(PLAN, "cams", img + "_R.npy")); C = np.array(pl["C"])
    # R columns = camera axes (x right, y down, z fwd) in world
    Mrot = np.c_[R[:, 0], -R[:, 1], -R[:, 2]]
    co.matrix_world = Matrix.Translation(C) @ Matrix(Mrot.tolist()).to_4x4()
    cam.sensor_fit = "HORIZONTAL"; cam.sensor_width = 36; cam.lens = 1787 / 2576 * 36
    sc.render.resolution_x, sc.render.resolution_y = W, int(W * 1932 / 2576)

sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = spp
sc.cycles.use_denoising = True; sc.cycles.use_light_tree = True
try:
    sc.cycles.use_guiding = True
except Exception:
    pass
sc.cycles.max_bounces = 6
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Base Contrast" if False else "None"
sc.view_settings.exposure = kw.get("exposure", 0.0) if False else float(os.environ.get("EXPO", "0"))
sc.render.filepath = out
t1 = time.time()
bpy.ops.render.render(write_still=True)
print(f"VIEW {view} build {tb:.1f}s render {time.time()-t1:.1f}s -> {out}")
