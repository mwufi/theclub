"""Preview renders for M4.  /opt/bvenv/bin/python render_m4.py <view> <out.png> [res] [spp] [k=v ...]
views:
  hero     tile column corner at ~1.6 m, like the IMG_4990 crop
  macro    a few tiles at 0.35 m, f/4
  context  the column under a coffer-ceiling proxy with a bookcase proxy, like IMG_4990
  side     the column face-on from the bar side, like the IMG_4991 right edge
  plaster  the white pier with base + guards, like the IMG_4991 pier
  pilaster a buffet pilaster (IMG_4979)
k=v pairs go to the builder (tile params for tile views, plaster params for plaster views); _wb, _exp tweak the view.
"""
import sys, os, math, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import bpy
import mathutils
import numpy as np
import main_columns as MC

view = sys.argv[1]; out = sys.argv[2]
res = int(sys.argv[3]) if len(sys.argv) > 3 else 900
spp = int(sys.argv[4]) if len(sys.argv) > 4 else 64
kw, vk = {}, {}
for a in sys.argv[5:]:
    k, v = a.split("=", 1)
    try:
        v = eval(v)
    except Exception:
        pass
    (vk if k.startswith("_") else kw)[k] = v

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
    me = bpy.data.meshes.new(name)
    v, f = MC._box(-s[0] / 2, s[0] / 2, -s[1] / 2, s[1] / 2, -s[2] / 2, s[2] / 2)
    me.from_pydata(v, [], f)
    o = bpy.data.objects.new(name, me); coll.objects.link(o)
    o.location = c; o.rotation_euler[2] = rot
    me.materials.append(m)
    return o


floor_m = mat("floor", (0.11, 0.105, 0.10), 0.35)
box("floor", (0, 0, -0.01), (30, 30, 0.02), floor_m)
warm = (1.0, 0.62, 0.32)

tile_views = ("hero", "macro", "context", "side")
if view in tile_views:
    root = MC.build_tile_column(location=(0, 0, 0), rotation_z=0.0, collection=coll, seed=4, **kw)
    p = dict(MC.TILE_DEFAULTS); p.update(kw)
    Hc = p["height"]
    # coffer ceiling proxy: beams at 2.9, lids at 3.2 glowing warm (cove LEDs), running bond ~2.15 x 1.15
    wood = mat("wood", (0.20, 0.07, 0.025), 0.45)
    beam_dark = mat("beamdark", (0.03, 0.025, 0.02), 0.5)
    lid = mat("lid", (0.35, 0.15, 0.06), 0.6, emit=warm, es=float(vk.get("_lid", 0.5)))
    box("lid", (0, 0, 3.2), (30, 30, 0.02), lid)
    for i, yy in enumerate(np.arange(-8, 8, 1.15)):
        box("beamx", (0, yy, Hc + 0.15), (30, 0.12, 0.30), wood)
        box("beamxb", (0, yy, Hc - 0.004), (30, 0.04, 0.01), beam_dark)
        off = 1.075 if i % 2 else 0.0
        for xx in np.arange(-10, 10, 2.15):
            box("beamy", (xx + off, yy + 0.575, Hc + 0.15), (0.12, 1.15, 0.30), wood)
    # star-ceiling glow away from the bar zone (+X side of the column, as in 4990's background)
    star = mat("star", (0.8, 0.8, 0.8), 0.5, emit=(1.0, 0.86, 0.7), es=1.2)
    box("starfield", (6.5, 0, 3.3), (8, 14, 0.02), star)
    # cube bookcase proxy on the column's -Y side face... in 4990 it sits to the right of the column, facing the camera
    oak = mat("oak", (0.42, 0.24, 0.12), 0.55)
    if view in ("context",):
        bc = box("bookcase", (1.9, -0.05, 0.9), (3.0, 0.40, 1.8), oak)
        dark = mat("cubby", (0.05, 0.03, 0.02), 0.8)
        for ix in range(5):
            for iz in range(3):
                box("cub", (0.6 + ix * 0.58, -0.27, 0.32 + iz * 0.42), (0.5, 0.06, 0.36), dark)
        fern = mat("fern", (0.05, 0.12, 0.03), 0.6)
        for k in range(40):
            rng = np.random.default_rng(k)
            box("fern", (0.5 + rng.random() * 2.8, -0.05 + rng.normal(0, 0.1), 1.9 + rng.random() * 0.1),
                (0.25, 0.06, 0.04), fern, rot=rng.uniform(-1, 1))
    # downlights / cove spill
    for (x, y) in ((-1.3, -1.6), (1.2, -1.8), (-1.5, 1.5)):
        bpy.ops.object.light_add(type="SPOT", location=(x, y, Hc - 0.02))
        l = bpy.context.object; l.data.energy = 60; l.data.spot_size = math.radians(55)
        l.data.spot_blend = 0.6; l.data.color = (1.0, 0.8, 0.6)
    # window light far to -X (bar zone window wall)
    bpy.ops.object.light_add(type="AREA", location=(-9, -2, 1.6))
    l = bpy.context.object; l.data.shape = "RECTANGLE"; l.data.size = 14; l.data.size_y = 2.6
    l.data.energy = float(vk.get("_win", 900)); l.data.color = (0.85, 0.92, 1.0)
    l.rotation_euler = (0, math.radians(-90), math.radians(90))
    l.rotation_euler = mathutils.Vector((1, 0, 0)).to_track_quat("-Z", "Z").to_euler()
    # the room around: warm walls / seating / bar glow that the gloss glaze reflects
    roomm = mat("room", (0.35, 0.28, 0.22), 0.7, emit=(1.0, 0.75, 0.5), es=float(vk.get("_room", 0.25)))
    box("roomN", (0, 7.5, 1.4), (20, 0.1, 2.8), roomm)
    box("roomS", (0, -7.5, 1.4), (20, 0.1, 2.8), roomm)
    box("roomE", (8.0, 0, 1.4), (0.1, 16, 2.8), roomm)
    leather = mat("leather", (0.45, 0.25, 0.12), 0.5)
    for (x, y) in ((-2.5, -2.2), (-1.8, 2.5), (2.6, -2.8)):
        box("chair", (x, y, 0.4), (0.9, 0.9, 0.8), leather)
    # bright window plane visible in reflections
    winm = mat("win", (0.6, 0.65, 0.7), 0.5, emit=(0.9, 0.94, 1.0), es=1.5)
    w = box("window", (-9.2, 0, 1.5), (0.02, 16, 2.6), winm)
    w2 = None
    if view == "macro":   # the star-ceiling edge glow that rakes the ribs in 4991's close view
        sb = mat("softbox", (0.8, 0.8, 0.8), 0.5, emit=(0.85, 0.9, 1.0), es=4.0)
        box("softbox", (0.9, -1.7, 1.4), (1.4, 0.02, 1.4), sb, rot=0.69)
    cams = {
        "hero": ((-1.35, -1.25, 1.55), (0.0, 0.0, 1.45), 35),
        "macro": ((-0.55, -0.80, 1.42), (-0.18, -0.40, 1.33), 50),
        "context": ((-3.2, -3.0, 1.6), (0.6, 0.0, 1.65), 24),
        "side": ((-2.2, -1.9, 1.55), (0.1, 0.1, 1.7), 30),
    }
else:
    kind = "pilaster" if view == "pilaster" else "column"
    view_cam = view
    pk = dict(size_x=0.70, size_y=0.90) if kind == "column" else dict(kind="pilaster", size_x=0.55, size_y=0.45, chamfer=0.10)
    pk.update(kw)
    root = MC.build_plaster_column(location=(0, 0, 0), collection=coll, seed=3, **pk)
    green = mat("greenwall", (0.03, 0.06, 0.05), 0.6)
    ceil = mat("ceil", (0.75, 0.73, 0.7), 0.8)
    box("ceiling", (0, 0, 3.0), (20, 20, 0.02), ceil)
    if kind == "column":
        # bar soffit dying into the pier at -X (4991): black underside, wood fascia
        soff = mat("soffit", (0.02, 0.02, 0.02), 0.5)
        box("soffit", (-2.0, 0.1, 2.75), (3.3, 1.2, 0.3), soff)
        wood = mat("wood", (0.33, 0.13, 0.05), 0.45)
        box("fascia", (-2.0, -0.51, 2.75), (3.3, 0.02, 0.3), wood)
        box("greenwall", (-2.0, 0.65, 1.5), (3.3, 0.1, 3.0), green)
        # bar die proxy
        die = mat("die", (0.5, 0.5, 0.5), 0.4)
        box("bar", (-2.0, -0.6, 0.53), (3.0, 0.5, 1.07), die)
        MC.build_base_trim(points=[(-3.6, 0.6), (-0.36, 0.6)], collection=coll, side="right")
    else:
        shim = mat("shimmer", (0.55, 0.55, 0.52), 0.35, metal=0.3)
        box("wall", (0, 0.05, 1.5), (6, 0.1, 3.0), shim)
        MC.build_base_trim(points=[(-3, 0.0), (-0.28, 0.0)], collection=coll, side="right")
        MC.build_base_trim(points=[(0.28, 0.0), (3, 0.0)], collection=coll, side="right")
        # buffet counter proxy
        oakm = mat("oak", (0.42, 0.24, 0.12), 0.55)
        box("buffetL", (-1.6, -0.45, 0.45), (2.4, 0.7, 0.9), oakm)
        box("buffetR", (1.6, -0.45, 0.45), (2.4, 0.7, 0.9), oakm)
    for (x, y) in ((0.9, -1.5), (-1.0, -1.7), (2.0, 0.2)):
        bpy.ops.object.light_add(type="SPOT", location=(x, y, 2.96))
        l = bpy.context.object; l.data.energy = 70; l.data.spot_size = math.radians(60)
        l.data.spot_blend = 0.6; l.data.color = (1.0, 0.8, 0.6)
    bpy.ops.object.light_add(type="AREA", location=(1.5, -5, 2.0))
    l = bpy.context.object; l.data.size = 5; l.data.energy = 400; l.data.color = (1.0, 0.88, 0.75)
    l.rotation_euler = mathutils.Vector((-0.3, 1, -0.1)).to_track_quat("-Z", "Z").to_euler()
    cams = {
        "plaster": ((1.6, -2.6, 1.45), (0.0, 0.0, 1.2), 28),
        "plasterclose": ((0.95, -1.15, 0.95), (0.33, -0.45, 0.75), 35),
        "pilaster": ((1.2, -2.6, 1.4), (0.0, -0.2, 1.1), 28),
    }

w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.03, 0.026, 0.022, 1)

loc, tgt, f = cams[view]
cd = bpy.data.cameras.new("cam"); cd.lens = f; cd.sensor_width = 36
cam = bpy.data.objects.new("cam", cd); coll.objects.link(cam); sc.camera = cam
cam.location = loc
d = np.subtract(tgt, loc)
cam.rotation_euler = mathutils.Vector(d).to_track_quat("-Z", "Y").to_euler()
if view == "macro":
    cd.dof.use_dof = True; cd.dof.focus_distance = float(np.linalg.norm(d)); cd.dof.aperture_fstop = 4.0

r = sc.render
r.engine = "CYCLES"; sc.cycles.device = "CPU"
sc.cycles.samples = spp; sc.cycles.use_denoising = True
sc.cycles.use_light_tree = True
port = view in ("context", "side", "plaster", "pilaster", "hero")
if view == "plasterclose":
    cd.dof.use_dof = True; cd.dof.focus_distance = float(np.linalg.norm(d)); cd.dof.aperture_fstop = 5.6
r.resolution_x = int(res * 0.75) if port else res
r.resolution_y = res if port else int(res * 0.75)
r.filepath = out
sc.view_settings.view_transform = "AgX"
sc.view_settings.use_white_balance = True
sc.view_settings.white_balance_temperature = float(vk.get("_wb", 4600 if view in tile_views else 5200))
sc.view_settings.exposure = float(vk.get("_exp", 0.0))
t = time.time()
bpy.ops.render.render(write_still=True)
print("RENDER_SECONDS", round(time.time() - t, 1))
nf = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(("tile_column", "plaster")))
print("M4_FACES", nf)
