"""Preview renders for M12. usage: python render_m12.py <view> <out.png> [res_x] [spp]
views: lineup, hero, macro_arm, macro_seat, rear, tub_hero, tub_macro, row4987, tub4996"""
import sys, math, os, time
sys.path.insert(0, "/home/claude/m12/lib"); sys.path.insert(0, "/home/claude/m12")
import bpy
from mathutils import Vector
import main_leather_club_chairs as M

view, out = sys.argv[1], sys.argv[2]
rx = int(sys.argv[3]) if len(sys.argv) > 3 else 800
spp = int(sys.argv[4]) if len(sys.argv) > 4 else 48
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = spp
sc.cycles.use_denoising = True
sc.cycles.use_light_tree = True
try: sc.cycles.use_guiding = True
except Exception: pass
sc.render.compositor_device = "CPU"
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Base Contrast"
sc.view_settings.exposure = -1.3
sc.render.resolution_x = rx
sc.render.resolution_y = int(rx * 0.75)
sc.render.image_settings.file_format = "PNG"

def mat(name, col, rough, metal=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = M.srgb(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m

def plane(name, size, loc, rot, m):
    me = bpy.data.meshes.new(name)
    s = size / 2
    me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(m)
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    ob.location = loc; ob.rotation_euler = rot
    return ob

def area(name, loc, target, power, size, K=4200, shape="RECTANGLE", sy=None):
    L = bpy.data.lights.new(name, "AREA"); L.energy = power; L.size = size
    if sy: L.shape = shape; L.size_y = sy
    try:
        L.use_temperature = True; L.temperature = K
    except Exception:
        pass
    ob = bpy.data.objects.new(name, L); sc.collection.objects.link(ob)
    ob.location = loc
    d = Vector(target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return ob

def cam(loc, target, lens=35):
    c = bpy.data.cameras.new("cam"); c.lens = lens
    ob = bpy.data.objects.new("cam", c); sc.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.camera = ob
    return ob

world = bpy.data.worlds.new("w"); sc.world = world; world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs[0].default_value = M.srgb("a8a39c"); bg.inputs[1].default_value = 0.25

floor_m = mat("floor", "3a3733", 0.35)
plane("floor", 40, (0, 0, 0), (0, 0, 0), floor_m)

t0 = time.time()
if view == "lineup":
    M.club_chair(location=(-1.45, 0, 0), seed=1)
    M.club_chair(location=(-0.5, 0, 0), seed=2, color="camel", base="legs")
    M.club_chair(location=(0.45, 0, 0), seed=6, color="cream")
    M.tub_chair(location=(1.4, 0, 0), seed=3)
    area("key", (-2.0, -3.0, 3.2), (0, 0, 0.4), 900, 2.5)
    area("fill", (3.0, -2.0, 2.0), (0, 0, 0.4), 250, 3.0, K=4200)
    area("top", (0, 0.5, 3.4), (0, 0.5, 0), 500, 4.0)
    cam((0.5, -4.6, 1.6), (0.0, 0, 0.40), lens=40)
elif view in ("hero", "macro_arm", "macro_seat", "rear"):
    M.club_chair(location=(0, 0, 0), seed=4)
    area("key", (-1.8, -2.4, 2.6), (0, 0, 0.45), 650, 2.0)
    area("fill", (2.6, -1.6, 1.6), (0, 0, 0.4), 160, 2.5, K=4300)
    area("top", (0, 0.3, 3.2), (0, 0.3, 0), 400, 3.0)
    area("rim", (1.2, 2.5, 1.8), (0, 0, 0.5), 300, 1.5, K=3500)
    if view == "hero":
        cam((1.35, -2.05, 1.12), (0, 0, 0.42), lens=40)
    elif view == "macro_arm":
        bpy.data.objects["key"].data.size = 0.5
        cam((0.62, -0.78, 0.86), (0.36, -0.38, 0.57), lens=50)
    elif view == "macro_seat":
        bpy.data.objects["key"].data.size = 0.5
        cam((0.12, -0.92, 0.82), (0.0, -0.28, 0.44), lens=45)
    else:
        cam((-1.4, 2.1, 1.25), (0, 0, 0.45), lens=40)
elif view in ("tub_hero", "tub_macro", "tub_rear"):
    M.tub_chair(location=(0, 0, 0), seed=5)
    area("key", (-1.8, -2.4, 2.6), (0, 0, 0.45), 650, 2.0)
    area("fill", (2.6, -1.6, 1.6), (0, 0, 0.4), 160, 2.5, K=4300)
    area("top", (0, 0.3, 3.2), (0, 0.3, 0), 400, 3.0)
    area("rim", (1.2, 2.5, 1.8), (0, 0, 0.5), 300, 1.5, K=3500)
    if view == "tub_hero":
        cam((1.3, -1.9, 1.15), (0, 0, 0.38), lens=40)
    elif view == "tub_rear":
        bpy.data.objects["rim"].data.energy = 700
        cam((-1.1, 1.75, 1.1), (0, 0.05, 0.38), lens=40)
    else:
        bpy.data.objects["key"].data.size = 0.5
        cam((0.62, -0.55, 0.98), (0.27, -0.05, 0.62), lens=50)
elif view == "row4987":
    import math as _m
    sc.view_settings.exposure = -0.6
    bg.inputs[1].default_value = 0.05
    floor_m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = M.srgb("2d2a27")
    floor_m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.45
    M.club_chair_row(location=(0.0, 3.2, 0), rotation_z=-_m.pi / 2, n=6, back_to_back=True, seed=3, variants=3)
    M.club_chair_row(location=(2.4, 3.6, 0), rotation_z=-_m.pi / 2, n=4, back_to_back=False, seed=5, variants=2)
    ceil = mat("ceil", "6b4a33", 0.6)
    plane("ceiling", 40, (0, 0, 3.1), (_m.pi, 0, 0), ceil)
    win = bpy.data.materials.new("win"); win.use_nodes = True
    nt = win.node_tree; nt.nodes.remove(nt.nodes["Principled BSDF"])
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs[0].default_value = M.srgb("dfe6ee"); em.inputs[1].default_value = 2.2
    nt.links.new(em.outputs[0], nt.nodes["Material Output"].inputs[0])
    plane("window", 30, (0, 9.5, 1.5), (_m.pi / 2, 0, 0), win)
    for i, y in enumerate((0.5, 2.5, 4.5, 6.5)):
        area("cof%d" % i, (1.2, y, 3.0), (1.2, y, 0), 300, 1.8, K=3500)
    area("win_fill", (0.8, 9.0, 1.6), (0.8, 2.0, 0.4), 900, 6.0, K=6000)
    cam((1.75, -2.6, 1.55), (1.0, 4.0, 0.35), lens=28)
elif view == "tub4996":
    import math as _m
    sc.view_settings.exposure = -0.7
    bg.inputs[1].default_value = 0.05
    wall = mat("wall", "c9b99a", 0.8)
    plane("wall", 20, (0, 2.0, 2.0), (_m.pi / 2, 0, 0), wall)
    green = mat("bench", "1f2a22", 0.5)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 1.72, 0.45)); b_ = bpy.context.object
    b_.scale = (6, 0.55, 0.9); b_.data.materials.append(green)
    tm = mat("marble", "e6e1da", 0.2)
    for x in (-0.95, 0.95):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.33, depth=0.03, location=(x, 1.05, 0.72)); bpy.context.object.data.materials.append(tm)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.03, depth=0.71, location=(x, 1.05, 0.355)); bpy.context.object.data.materials.append(mat("blk", "111111", 0.4))
    # as in 4996: the tub chairs face the banquette (+y here), seen from behind across the aisle
    M.tub_chair(location=(-1.35, 0.35, 0), rotation_z=math.pi + 0.35, seed=1)
    M.tub_chair(location=(-0.1, 0.25, 0), rotation_z=math.pi - 0.2, seed=2)
    M.tub_chair(location=(1.05, 0.4, 0), rotation_z=math.pi + 0.15, seed=3)
    for i, x in enumerate((-2.0, -0.5, 1.0, 2.5)):
        area("dl%d" % i, (x, 1.2, 3.0), (x, 1.2, 0), 220, 0.5, K=3400)
    area("wash", (0, 1.9, 3.0), (0, 2.0, 1.0), 300, 5.0, K=3500)
    area("fill", (0.5, -3.5, 2.0), (0, 0.5, 0.5), 220, 4.0, K=3600)
    cam((-1.0, -2.2, 1.5), (0.1, 0.9, 0.55), lens=32)
print("build", time.time() - t0)
sc.render.filepath = out
t1 = time.time()
bpy.ops.render.render(write_still=True)
print("render", time.time() - t1)
