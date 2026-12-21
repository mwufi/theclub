"""Look-dev / preview renders for M18. Usage:
/opt/bvenv/bin/python tools/render_m18.py <view> <out.png> [res_x] [samples] [seed]
views: hero (whole mobile), macro (strand close-up), ctx4978 (M0 camera of IMG_4978), down (stair-top view like
IMG_5039). The room around the mobile is a quick stand-in (void walls, concourse glass, rail, fern ledge)."""
import sys, os, math, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import bpy
import numpy as np
from mathutils import Vector, Matrix
import main_stone_mobile as SM

view, out = sys.argv[1], sys.argv[2]
res = int(sys.argv[3]) if len(sys.argv) > 3 else 640
spp = int(sys.argv[4]) if len(sys.argv) > 4 else 64
seed = int(sys.argv[5]) if len(sys.argv) > 5 else 0
M0 = os.environ.get("M0", "/mnt/project-files/sfo_club_main/contrib/m0-plan-measure")

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
coll = sc.collection
LOC = (14.5, 1.6, 3.0)       # ceiling point above the ring (plan: stair void x 12..16, y -5..5)
GROUND = -4.6                 # ground-floor level (double-height void; guess)

def mat(name, col, rough=0.6, emit=None, es=0.0, metal=0.0, alpha=None):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = es
    if alpha is not None:
        b.inputs["Alpha"].default_value = alpha
    return m

def box(name, c, s, m):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c)
    o = bpy.context.active_object; o.name = name; o.scale = s
    bpy.ops.object.transform_apply(scale=True); o.data.materials.append(m); return o

def cam_look(loc, look, lens=35):
    c = bpy.data.cameras.new("cam"); c.lens = lens; c.sensor_width = 36
    o = bpy.data.objects.new("cam", c); coll.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.camera = o
    return o

def cam_m0(name, W=2576, H=1932, f=1787):
    R = np.load(f"{M0}/cams/{name}_R.npy"); C = np.load(f"{M0}/cams/{name}_C.npy")
    c = bpy.data.cameras.new("cam"); c.sensor_fit = "HORIZONTAL"; c.sensor_width = 36; c.lens = 36 * f / W
    o = bpy.data.objects.new("cam", c); coll.objects.link(o)
    # OpenCV (x right, y down, z fwd) -> Blender camera (x right, y up, -z fwd)
    Rb = R @ np.diag([1, -1, -1])
    o.matrix_world = Matrix(((*Rb[0], C[0]), (*Rb[1], C[1]), (*Rb[2], C[2]), (0, 0, 0, 1)))
    sc.camera = o
    return o, W, H

root = SM.build_stone_mobile(LOC, 0.0, coll, seed=seed)

# ---- stand-in room: void between x 12..16; concourse glass + bright hall beyond x 17.5; upper floor west of x 12
wall = mat("wall", (0.50, 0.48, 0.45), 0.85)
floor = mat("floor", (0.35, 0.34, 0.33), 0.5)
ceil = mat("ceil", (0.85, 0.84, 0.82), 0.9)
box("ceil", (12, 0, 3.05), (16, 16, 0.1), ceil)
box("upper_floor", (6, 0, -0.1), (12, 14, 0.2), floor)
box("slab_edge", (12.0, 0, -0.3), (0.08, 14, 0.6), wall)
box("ground", (14, 0, GROUND - 0.05), (12, 16, 0.1), mat("ground", (0.62, 0.60, 0.57), 0.35))
box("void_wall_s", (14, -5.2, -0.8), (8, 0.1, 7.8), wall)
wood = mat("wood", (0.30, 0.17, 0.09), 0.45)
box("void_wall_n", (14, 5.2, -0.8), (8, 0.1, 7.8), wood)
box("hall", (19.5, 0, -0.8), (0.1, 20, 7.8), mat("hall", (1, 1, 1), 1.0, (0.92, 0.95, 1.0), 1.2))
box("mullion_band", (17.4, 0, -0.75), (0.12, 14, 0.5), mat("band", (0.3, 0.18, 0.1), 0.5))
# glass rail + fern ledge at the nook edge
box("ledge", (11.75, 0.3, 0.45), (0.45, 6.5, 0.9), mat("marble", (0.88, 0.87, 0.85), 0.25))
box("fern_mass", (11.75, 0.3, 1.05), (0.4, 6.3, 0.3), mat("fern", (0.06, 0.12, 0.04), 0.7))
g = mat("glass", (0.9, 0.95, 0.95), 0.02, alpha=0.12)
box("rail_glass", (11.98, 0.3, 1.0), (0.012, 6.5, 1.0), g)
# light: daylight through the concourse glass, ceiling downlights in the void, warm fill
L = bpy.data.lights.new("day", "AREA"); L.energy = 2500; L.size = 8; L.color = (0.95, 0.97, 1.0)
lo = bpy.data.objects.new("day", L); coll.objects.link(lo); lo.location = (18.8, 0, 0.0)
lo.rotation_euler = (0, -math.pi / 2, 0)
for x, y in ((13.2, -1.2), (15.6, -1.0), (13.4, 3.4), (15.8, 3.6), (14.5, 1.6)):
    d = bpy.data.lights.new("dl", "SPOT"); d.energy = 160; d.spot_size = math.radians(60); d.spot_blend = 0.6
    d.color = (1.0, 0.82, 0.62)
    o = bpy.data.objects.new("dl", d); coll.objects.link(o); o.location = (x, y, 2.98)
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.9, 0.85, 0.8, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.05

asp = (3, 4)
if view == "hero":
    cam_look((14.3, -4.9, 0.1), (14.5, 1.6, -0.65), lens=30); asp = (3, 5)
elif view == "macro":
    cam_look((14.5 - 1.05, 1.6 - 0.45, 1.75), (14.5 - 0.35, 1.6 - 0.05, 1.35), lens=55); asp = (4, 5)
elif view == "macro2":
    cam_look((14.5 + 0.2, 1.6 - 1.25, 0.3), (14.5 + 0.2, 1.6 - 0.3, 0.05), lens=60); asp = (4, 5)
elif view == "studio":   # material look-dev: dark backdrop, key + rim, everything else hidden
    for o in list(sc.objects):
        if o.type in ("MESH", "LIGHT") and not o.name.startswith("M18"):
            o.hide_render = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.5, 0.5, 0.5, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.08
    for nm, loc, e, sz, col in (("key", (12.6, -0.4, 2.6), 900, 1.2, (1, 0.9, 0.8)),
                                ("rim", (16.2, 3.2, 2.2), 700, 0.8, (0.85, 0.9, 1.0)),
                                ("fill", (13.0, 3.0, 0.8), 150, 2.0, (1, 1, 1))):
        L2 = bpy.data.lights.new(nm, "AREA"); L2.energy = e; L2.size = sz; L2.color = col
        o2 = bpy.data.objects.new(nm, L2); coll.objects.link(o2); o2.location = loc
        o2.rotation_euler = (Vector((14.5, 1.6, 1.4)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cam_look((14.5 - 1.05, 1.6 - 0.45, 1.75), (14.5 - 0.35, 1.6 - 0.05, 1.35), lens=55); asp = (4, 5)
elif view == "ring":
    cam_look((14.5 - 1.6, 1.6 - 0.9, 2.2), (14.5, 1.6, 2.65), lens=40); asp = (4, 3)
elif view == "down":   # IMG_5039-like: from the stair top, looking steeply down through the mobile
    cam_look((11.6, -3.2, 2.2), (14.8, 1.8, -1.5), lens=24); asp = (3, 4)
elif view == "ctx4978":
    _, W, H = cam_m0("IMG_4978"); asp = (W, H)
sc.render.resolution_x = res
sc.render.resolution_y = int(res * asp[1] / asp[0])
sc.render.engine = "CYCLES"
cy = sc.cycles; cy.device = "CPU"; cy.samples = spp; cy.use_denoising = True
cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.02
cy.max_bounces = 6; cy.transmission_bounces = 6
cy.caustics_reflective = False; cy.caustics_refractive = False
cy.sample_clamp_indirect = 6.0
try:
    cy.use_light_tree = True; cy.use_guiding = True
except Exception:
    pass
sc.render.compositor_device = "CPU"
sc.render.threads_mode = "FIXED"; sc.render.threads = 4
vs = sc.view_settings; vs.view_transform = "AgX"; vs.look = "AgX - Base Contrast"
vs.exposure = float(os.environ.get("EXPO", "0.0"))
sc.render.filepath = out
t0 = time.time()
bpy.ops.render.render(write_still=True)
print("RENDER_TIME", view, round(time.time() - t0, 1))
