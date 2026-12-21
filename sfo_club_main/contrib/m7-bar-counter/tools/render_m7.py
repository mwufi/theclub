"""Preview renders for M7.  /opt/bvenv/bin/python render_m7.py <view> <out.png> [res] [spp] [k=v ...]
views: hero (close, along the die like IMG_4992), context (wide like IMG_4989), end (curved return like IMG_4991),
macro (a few tiles), top (nose + outlets + hook)"""
import sys, os, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import bpy
import numpy as np
import main_bar_counter as BC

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


root = BC.build_bar_counter(location=(0, 0, 0), rotation_z=0.0, collection=coll, seed=7, **kw)
p = dict(BC.DEFAULTS); p.update(kw)
L = p["length"]

# ---- context ----
floor_m = mat("floor", (0.16, 0.16, 0.165), 0.35)
penny_m = mat("penny", (0.55, 0.54, 0.52), 0.3)
box("floor", (L / 2, 0, -0.01), (L + 12, 14, 0.02), floor_m)
# penny strip (proxy for M5) in front of the bar, 1.1 m deep
box("penny", (L / 2 - 0.4, -0.55, 0.0005), (L + 0.8, 1.1, 0.002), penny_m)
wall_m = mat("greenwall", (0.035, 0.07, 0.06), 0.6)
box("backwall", (L / 2, 2.3, 1.6), (L + 6, 0.1, 3.4), wall_m)
# back bar counter + shelves (proxy for M9)
bb_m = mat("backbar", (0.02, 0.02, 0.02), 0.4)
box("bbcounter", (L / 2, 1.95, 0.47), (L - 0.4, 0.5, 0.94), bb_m)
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
        o = bpy.context.object
        o.data.materials.append(mat("b", bottle_cols[rng.integers(5)], 0.1))
        x += rng.uniform(0.08, 0.12)
# ceiling: warm coffer glow above
ceil_m = mat("ceil", (0.5, 0.25, 0.12), 0.6, emit=(1.0, 0.55, 0.25), es=0.35)
box("ceiling", (L / 2, 0, 3.05), (L + 12, 14, 0.02), ceil_m)
soffit_m = mat("soffit", (0.02, 0.02, 0.02), 0.5)
box("soffit", (L / 2, 1.4, 2.65), (L + 0.6, 1.6, 0.25), soffit_m)
# a few stool proxies (M10 replaces): tan shell + black legs
tan = mat("tan", (0.36, 0.17, 0.08), 0.45)
blk = mat("blk", (0.01, 0.01, 0.01), 0.4)
for (x, y, hd) in BC.stool_positions(root)[::1]:
    if view in ("macro", "hero", "top"):
        break
    bpy.ops.mesh.primitive_cylinder_add(radius=0.22, depth=0.07, location=(x, y, 0.70), vertices=32)
    o = bpy.context.object; o.data.materials.append(tan)
    for a in range(4):
        aa = a * math.pi / 2 + math.pi / 4
        bpy.ops.mesh.primitive_cylinder_add(radius=0.011, depth=0.68, location=(x + 0.16 * math.cos(aa), y + 0.16 * math.sin(aa), 0.34), vertices=8)
        bpy.context.object.data.materials.append(blk)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.19, minor_radius=0.008, location=(x, y, 0.30))
    bpy.context.object.data.materials.append(blk)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.23, depth=0.30, location=(x - 0.0, y - 0.18, 0.88), vertices=32)
    o = bpy.context.object; o.scale = (1, 0.25, 1); o.data.materials.append(tan)

# white plaster column at end A (the curve dies into it, IMG_4991)
col_m = mat("plaster", (0.75, 0.73, 0.70), 0.8)
if p["end_a"] == "curve":
    ra = p["radius_a"]
    box("column", (-ra - 0.2, ra + p["tail_a"] + 0.35, 1.5), (0.9, 0.7, 3.0), col_m)
# downlights (2700 K spots) over guest side
for x in np.arange(0.5, L, 1.6):
    bpy.ops.object.light_add(type="SPOT", location=(x, -1.6, 3.0))
    l = bpy.context.object; l.data.energy = 35; l.data.spot_size = math.radians(60)
    l.data.color = (1.0, 0.78, 0.55)
# fill from the room
bpy.ops.object.light_add(type="AREA", location=(L / 2, -5, 2.5))
l = bpy.context.object; l.data.energy = float(kw.get("_fill", 25)); l.data.size = 8; l.data.size_y = 1.0; l.data.shape = "RECTANGLE"
l.rotation_euler = (math.radians(70), 0, 0); l.data.color = (1.0, 0.85, 0.7)
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.02, 0.018, 0.016, 1)

# ---- camera ----
cams = {
    # (location, look-at, focal mm)
    "hero": ((L * 0.45, -1.05, 1.15), (L * 0.62, 0.0, 0.50), 28),
    "context": ((L * 0.58, -3.9, 1.25), (L * 0.52, 0.6, 1.15), 20),
    "end": ((1.6, -2.6, 1.45), (-0.2, 0.3, 0.6), 24),
    "macro": ((3.0, -0.55, 0.78), (3.15, 0.0, 0.62), 50),
    "top": ((1.72, -0.60, 0.76), (2.08, 0.0, 0.98), 30),
    "endb": ((L + 1.5, -1.6, 1.2), (L - 0.2, 0.2, 0.55), 26),
}
loc, tgt, f = cams[view]
cd = bpy.data.cameras.new("cam"); cd.lens = f; cd.sensor_width = 36
cam = bpy.data.objects.new("cam", cd); coll.objects.link(cam); sc.camera = cam
cam.location = loc
d = np.subtract(tgt, loc)
import mathutils
cam.rotation_euler = mathutils.Vector(d).to_track_quat("-Z", "Y").to_euler()
if view == "macro":
    cd.dof.use_dof = True; cd.dof.focus_distance = float(np.linalg.norm(d)); cd.dof.aperture_fstop = 4.0

r = sc.render
r.engine = "CYCLES"; sc.cycles.device = "CPU"
sc.cycles.samples = spp; sc.cycles.use_denoising = True
sc.cycles.use_light_tree = True
r.resolution_x = res; r.resolution_y = int(res * 0.75)
r.filepath = out
sc.view_settings.view_transform = "AgX"
sc.view_settings.use_white_balance = True
sc.view_settings.white_balance_temperature = float(kw.get("_wb", 4300))
sc.view_settings.exposure = float(kw.get("_exp", 0.0)) if "_exp" in kw else 0.0
import time
t = time.time()
bpy.ops.render.render(write_still=True)
print("RENDER_SECONDS", round(time.time() - t, 1))
nf = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("bar_counter"))
print("BAR_FACES", nf)
