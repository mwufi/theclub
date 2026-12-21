"""Preview renders for M20. /opt/bvenv/bin/python tools/render_m20.py <view> <out.png> [res_x] [spp] [detail]
views: ledge_hero, ledge_context, crown_context, crown_hero, box_context, buffet, macro"""
import sys, os, math, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import bpy
from mathutils import Vector
import main_fern_planters as M
import assets as A

view, out = sys.argv[1], sys.argv[2]
res = int(sys.argv[3]) if len(sys.argv) > 3 else 900
spp = int(sys.argv[4]) if len(sys.argv) > 4 else 96
detail = int(sys.argv[5]) if len(sys.argv) > 5 else 2

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
coll = sc.collection
t0 = time.time()

def pm(name, col, rough=0.6, emit=None, es=0.0, trans=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
    if trans: b.inputs["Transmission Weight"].default_value = trans
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = es
    return m

def box(name, c, s, m, rz=0.0):
    me = bpy.data.meshes.new(name)
    import bmesh
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); coll.objects.link(o)
    for v in me.vertices:
        v.co = Vector((v.co.x * s[0], v.co.y * s[1], v.co.z * s[2]))
    o.location = c; o.rotation_euler = (0, 0, rz); me.materials.append(m); return o

def cam(loc, look, lens=26, shift_y=0.0):
    c = bpy.data.cameras.new("cam"); c.lens = lens; c.sensor_width = 36; c.shift_y = shift_y
    o = bpy.data.objects.new("cam", c); coll.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.camera = o; return o

def area(loc, look, energy, size, col=(1, 0.86, 0.7), shape="RECTANGLE", sy=None):
    l = bpy.data.lights.new("a", "AREA"); l.energy = energy; l.size = size; l.color = col
    l.shape = shape
    if sy: l.size_y = sy
    o = bpy.data.objects.new("a", l); coll.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); return o

def world(strength=0.08, col=(0.9, 0.85, 0.8)):
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (*col, 1); bg.inputs[1].default_value = strength

floor_m = pm("floor", (0.17, 0.17, 0.165), 0.4)
ceil_m = pm("ceil", (0.75, 0.73, 0.70), 0.9)
banq_m = pm("banquette", (0.035, 0.034, 0.033), 0.85)
glass_m = pm("glass", (0.95, 0.97, 0.96), 0.02, trans=1.0)
wall_m = pm("wall", (0.62, 0.60, 0.57), 0.85)
asp = (16, 9)

if view in ("ledge_hero", "ledge_context", "macro"):
    world(0.15, (0.8, 0.85, 0.95))
    L = 6.8 if view == "ledge_context" else 3.0
    r = M.ledge_trough((0, 0, 0), 0.0, coll, seed=20, length=L, detail=detail, back_d=0.45)
    box("floor", (L / 2, 0, -0.05), (L + 8, 10, 0.1), floor_m)
    box("banq_back", (L / 2, -0.36, 0.5), (L + 0.2, 0.30, 1.0), banq_m)
    box("banq_seat", (L / 2, -0.78, 0.22), (L + 0.2, 0.6, 0.44), banq_m)
    box("rail", (L / 2, 0.47, 1.6), (L + 0.2, 0.012, 1.1), glass_m)
    box("void_wall", (L / 2, 4.5, 1.5), (L + 8, 0.1, 6), wall_m)
    box("window", (L / 2, 8.0, 1.5), (L + 8, 0.05, 3), pm("win", (1, 1, 1), 1, (0.85, 0.9, 1.0), 1.2))
    box("ceil", (L / 2, 0, 3.05), (L + 8, 10, 0.1), ceil_m)
    area((L / 2, -2.0, 2.95), (L / 2, 0, 1.2), 350 * L / 3, 1.0, sy=L, shape="RECTANGLE")
    area((L / 2, 3.5, 2.6), (L / 2, 0, 1.3), 200 * L / 3, 2.0, col=(0.85, 0.9, 1.0), sy=L)
    for x in [0.6 + i * 1.6 for i in range(int(L / 1.6) + 1)]:
        l = bpy.data.lights.new("dl", "SPOT"); l.energy = 60; l.spot_size = math.radians(80); l.color = (1, 0.82, 0.62)
        o = bpy.data.objects.new("dl", l); coll.objects.link(o); o.location = (x, -0.4, 2.98)
    if view == "ledge_hero":
        cam((0.6, -2.1, 1.35), (1.6, 0.0, 1.15), lens=30)
    elif view == "macro":
        cam((1.25, -0.75, 1.30), (1.45, -0.05, 1.12), lens=45)
        asp = (4, 3)
    else:
        cam((L / 2 + 0.3, -4.2, 1.15), (L / 2, 0.0, 1.25), lens=24)
        asp = (2, 1)
elif view in ("crown_context", "crown_hero"):
    world(0.2, (0.9, 0.85, 0.75))
    r = M.bookcase_crown((0, 0, 0), 0.0, coll, seed=21, box=True, detail=detail)
    rim = M.CROWN_DEFAULTS["rim_z"]
    box("floor", (2, -2, -0.05), (12, 12, 0.1), floor_m)
    wood = M._mat_veneer()
    box("bookcase", (2.08, 0.0, (rim - 0.62) / 2), (4.16, 0.36, rim - 0.62), wood)
    box("ceil", (2, -2, 3.25), (12, 12, 0.1), pm("ceilg", (0.8, 0.78, 0.74), 0.3, (1, 0.8, 0.55), 0.8))
    area((2.0, -2.0, 3.0), (2.0, 0, 1.6), 1300, 3.0, sy=5)
    area((2.0, 2.5, 2.9), (2.0, 0, 1.9), 600, 2.0, col=(1, 0.8, 0.6), sy=5)
    if view == "crown_context":
        cam((2.4, -3.3, 1.45), (2.2, 0, 1.75), lens=24)
        asp = (4, 3)
    else:
        cam((1.3, -1.25, 1.65), (1.9, 0, 1.75), lens=32)
elif view == "box_context":
    world(0.2, (0.9, 0.85, 0.8))
    r = M.tall_planter_box((0, 0, 0), 0.0, coll, seed=22, detail=detail)
    box("floor", (0, -2, -0.05), (14, 14, 0.1), floor_m)
    box("backwall", (0, 4.0, 1.6), (14, 0.1, 3.2), wall_m)
    box("ceil", (0, -2, 3.2), (14, 14, 0.1), ceil_m)
    area((0, -2.5, 3.0), (0, 0, 0.8), 1200, 3.0, sy=3)
    area((-3.0, 1.0, 2.6), (0, 0, 1.0), 400, 2.0, col=(1, 0.85, 0.7))
    cam((-1.9, -3.0, 1.55), (0.0, 0, 0.85), lens=30)
    asp = (4, 3)
elif view == "buffet":
    world(0.25, (0.95, 0.9, 0.85))
    rr = M.buffet_greens((-0.34, 0.0, 0.9), 0.0, coll, seed=26)
    qm = pm("quartz", (0.85, 0.84, 0.82), 0.15)
    box("counter", (0, 0.1, 0.45), (2.0, 0.7, 0.9), qm)
    box("floor", (0, -2, -0.05), (10, 10, 0.1), floor_m)
    box("backwall", (0, 0.9, 1.6), (10, 0.1, 3.2), pm("shimmer", (0.7, 0.72, 0.72), 0.3))
    area((0, -1.4, 2.6), (0, 0.1, 1.0), 500, 1.5)
    area((1.6, -0.2, 1.8), (0, 0.1, 1.0), 120, 0.8, col=(1, 0.9, 0.8))
    cam((0.15, -1.25, 1.32), (0.0, 0.1, 1.02), lens=40)
    asp = (16, 10)
print("built", f"{time.time()-t0:.1f}s")
sc.render.engine = "CYCLES"
cy = sc.cycles
cy.device = "CPU"; cy.samples = spp; cy.use_denoising = True; cy.use_light_tree = True
try:
    cy.use_guiding = True
except Exception:
    pass
cy.max_bounces = 8; cy.transparent_max_bounces = 16
sc.render.resolution_x = res; sc.render.resolution_y = int(res * asp[1] / asp[0])
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Base Contrast"
sc.view_settings.exposure = float(os.environ.get("M20_EV", "0"))
sc.render.filepath = out
bpy.ops.render.render(write_still=True)
print("done", f"{time.time()-t0:.1f}s")
