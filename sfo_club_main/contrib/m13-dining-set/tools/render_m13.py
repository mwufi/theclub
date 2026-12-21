"""Studio and vignette renders for M13 (dining set).

usage: /opt/bvenv/bin/python render_m13.py LIBDIR MODULEDIR OUTDIR views res spp
views: hero chair34 chair_side chair_rear table_bistro macro_edge macro_card macro_leg vig4986 vig4996 vig006
"""
import math
import os
import sys
import time

LIB, MOD, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
VIEWS = (sys.argv[4] if len(sys.argv) > 4 else "hero").split(",")
RES = int(sys.argv[5]) if len(sys.argv) > 5 else 800
SPP = int(sys.argv[6]) if len(sys.argv) > 6 else 48
sys.path[:0] = [LIB, MOD]

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import materials as M  # noqa: E402
import main_dining_set as DS  # noqa: E402


def reset(wb=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = SPP
    sc.cycles.use_denoising = True
    sc.cycles.use_light_tree = True
    try:
        sc.cycles.use_guiding = True
    except Exception:
        pass
    sc.render.resolution_x = RES
    sc.render.resolution_y = RES
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Base Contrast"
    sc.render.compositor_device = "CPU"
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.0
    sc.world = w
    if wb:
        sc.view_settings.use_white_balance = True
        sc.view_settings.white_balance_temperature = wb
    return sc


def matte(name, hexcol, rough=0.8):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = M.srgb(hexcol)
    b.inputs["Roughness"].default_value = rough
    return m


def plane(size, loc, rot, mat):
    bpy.ops.mesh.primitive_plane_add(size=size, location=loc, rotation=rot)
    ob = bpy.context.object
    ob.data.materials.append(mat)
    return ob


def box(loc, dims, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    ob = bpy.context.object
    ob.scale = dims
    bpy.ops.object.transform_apply(scale=True)
    ob.data.materials.append(mat)
    return ob


def kelvin_rgb(k):
    t = k / 100.0
    r = 255 if t <= 66 else 329.698727446 * ((t - 60) ** -0.1332047592)
    g = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * ((t - 60) ** -0.0755148492)
    b = 255 if t >= 66 else (0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    return tuple((max(0, min(255, x)) / 255) ** 2.2 for x in (r, g, b))


def area(name, loc, target, size, energy, kelvin=5000, sx=None, shape="RECTANGLE"):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = shape
    ld.size = size
    if sx:
        ld.size_y = sx
    ld.energy = energy
    ld.color = kelvin_rgb(kelvin)
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


def spot(name, loc, target, energy, kelvin=3000, angle=50, blend=0.6, radius=0.03):
    ld = bpy.data.lights.new(name, "SPOT")
    ld.energy = energy
    ld.spot_size = math.radians(angle)
    ld.spot_blend = blend
    ld.shadow_soft_size = radius
    ld.color = kelvin_rgb(kelvin)
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


def camera(sc, loc, target, lens=50):
    cd = bpy.data.cameras.new("cam")
    cd.lens = lens
    cd.sensor_width = 36
    ob = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.camera = ob
    return ob


def cyc():
    plane(30, (0, 0, 0), (0, 0, 0), matte("cyc", "6e6c69", 0.6))
    plane(30, (0, 4.0, 3), (math.radians(90), 0, 0), matte("cyc", "6e6c69", 0.6))


def studio_lights():
    area("key", (-2.2, -2.4, 2.8), (0, 0, 0.5), 1.6, 330, 4800)
    area("fill", (2.6, -1.6, 1.4), (0, 0, 0.5), 2.0, 90, 5200)
    area("rim", (1.2, 2.6, 2.4), (0, 0, 0.6), 1.2, 200, 4500)
    area("top", (0, 0, 3.2), (0, 0, 0), 2.5, 120, 5000)


def studio(view):
    sc = reset()
    cyc()
    studio_lights()
    if view == "hero":
        DS.table_set((0, 0), 0.25, kind="bistro", seed=4)
        camera(sc, (-1.9, -2.6, 1.45), (0, 0, 0.45), 42)
        sc.render.resolution_x = int(RES * 1.33)
    elif view.startswith("chair"):
        DS.dining_chair((0, 0, 0), 0.0, seed=3)
        cams = {"chair34": ((-1.45, -2.05, 1.15), (0, 0, 0.45), 50),
                "chair_side": ((-2.6, -0.02, 0.62), (0, 0.0, 0.43), 50),
                "chair_rear": ((1.3, 2.1, 1.3), (0, 0, 0.45), 50),
                "chair_front": ((0, -2.6, 0.75), (0, 0, 0.43), 50)}
        loc, tgt, lens = cams[view]
        camera(sc, loc, tgt, lens)
    elif view == "table_bistro":
        DS.marble_table((0, 0, 0), 0, kind="bistro", seed=2)
        DS.tent_card((0.12, -0.05, 0.75), 0.3, seed=12)
        camera(sc, (-1.4, -2.0, 1.55), (0, 0, 0.40), 45)
    elif view == "table_bronze":
        DS.marble_table((0, 0, 0), 0, kind="bistro", seed=8, base_finish="bronze", finish="honed")
        camera(sc, (-1.4, -2.0, 1.25), (0, 0, 0.38), 45)
    elif view == "macro_edge":
        DS.marble_table((0, 0, 0), 0, kind="dining", seed=5)
        camera(sc, (-0.25, -0.95, 0.86), (0.0, -0.45, 0.735), 70)
        spot("glint", (0.6, 0.8, 2.0), (0, -0.4, 0.75), 120, 4000, radius=0.15)
    elif view == "macro_card":
        DS.marble_table((0, 0, 0), 0, kind="bistro", seed=6)
        DS.tent_card((0.0, 0.0, 0.75), 0.25, seed=21)
        camera(sc, (-0.18, -0.38, 0.90), (0.0, 0.0, 0.80), 70)
    elif view == "macro_leg":
        DS.dining_chair((0, 0, 0), 0.0, seed=3)
        camera(sc, (-0.75, -0.75, 0.30), (0.0, -0.05, 0.30), 55)


def room_floor():
    """Large-format grey porcelain with thin joints (stand-in for the floor brief)."""
    m = bpy.data.materials.new("porcelain")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Mortar Size"].default_value = 0.002
    br.inputs["Brick Width"].default_value = 1.2
    br.inputs["Row Height"].default_value = 0.6
    br.offset = 0.5
    br.inputs["Color1"].default_value = M.srgb("8e8a84")
    br.inputs["Color2"].default_value = M.srgb("85817b")
    br.inputs["Mortar"].default_value = M.srgb("5e5a55")
    nt.links.new(tc.outputs["Object"], br.inputs["Vector"])
    nt.links.new(br.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.32
    plane(40, (0, 0, 0), (0, 0, 0), m)


def vig4986():
    """IMG_4986: dining sets near the buffet's white wall and lit wood counter front, under a warm star ceiling."""
    sc = reset(wb=3900)
    room_floor()
    wall = matte("wall", "eeeae3", 0.85)
    box((1.6, 3.2, 1.6), (0.2, 8, 3.2), wall)
    wood = M.get("wood_cabinet_oak")
    box((1.3, 2.2, 0.45), (0.35, 2.4, 0.9), wood)
    box((1.3, 2.2, 0.91), (0.45, 2.45, 0.025), matte("ctr", "e8e6e2", 0.2))
    area("counter_glow", (1.05, 2.2, 0.08), (0.5, 2.2, 0.45), 2.3, 60, 2700, sx=0.1)
    DS.table_set((0.0, 1.4), 0.4, kind="dining", seed=11)
    DS.table_set((-1.4, 3.0), 1.2, kind="bistro", seed=12)
    DS.table_set((-1.8, 0.2), 2.0, kind="bistro", seed=13, n_chairs=3)
    DS.table_set((0.2, 3.6), 0.2, kind="bistro", seed=14)
    area("ceil", (-0.8, 1.6, 3.4), (-0.8, 1.6, 0), 6.0, 900, 3000)
    area("cove", (-3.5, 1.5, 3.0), (0, 1.5, 0.5), 5.0, 180, 2900, sx=0.4)
    for i, (x, y) in enumerate(((0.0, 1.4), (-1.4, 3.0), (-1.8, 0.2), (0.2, 3.6))):
        spot(f"dl{i}", (x + 0.2, y, 3.0), (x, y, 0.75), 160, 3000, angle=45)
    camera(sc, (-2.1, -2.6, 1.55), (0.0, 1.6, 0.6), 32)
    sc.render.resolution_x = int(RES * 1.33)
    sc.view_settings.look = "AgX - Medium High Contrast"


def vig4996():
    """IMG_4996: bistro tables in front of a dark green channel banquette (stand-in) with tan tub chairs (stand-ins)."""
    sc = reset(wb=3700)
    room_floor()
    box((0, 1.2, 1.6), (8, 0.1, 3.2), matte("mural", "c8b48a", 0.9))
    green = matte("banq", "2c3a30", 0.55)
    for i in range(14):
        box((-3.5 + i * 0.5, 0.88, 0.72), (0.46, 0.18, 0.56), green)
    box((0, 0.75, 0.23), (8, 0.55, 0.46), green)
    tan = matte("tan", "8c6a4e", 0.45)
    for k, x in enumerate((-1.6, 0.0, 1.6)):
        DS.marble_table((x, 0.05, 0), 0.0, kind="small", seed=30 + k, finish="honed")
        DS.tent_card((x + 0.1, 0.0, 0.75), 0.4 * k, seed=40 + k)
    for x in (-0.85, 0.95):        # tub-chair stand-ins (M12's job), kept out of the way
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.33, depth=0.6, location=(x, -0.85, 0.3))
        ob = bpy.context.object
        ob.data.materials.append(tan)
        bv = ob.modifiers.new("bv", "BEVEL")
        bv.width = 0.06
        bv.segments = 4
        bpy.ops.object.shade_smooth()
    area("ceil", (0, -0.6, 3.1), (0, -0.2, 0), 6.0, 500, 3000)
    for i, x in enumerate((-2.4, -0.8, 0.8, 2.4)):
        spot(f"dl{i}", (x, 0.6, 3.0), (x, 1.15, 1.6), 140, 2900, angle=60)
    camera(sc, (0.2, -2.9, 1.40), (0.0, 0.4, 0.60), 32)
    sc.render.resolution_x = int(RES * 1.33)
    sc.view_settings.look = "AgX - Medium High Contrast"


def vig006():
    """Public photo 006: a bistro table with two green chairs in front of a counter, neutral light."""
    sc = reset(wb=5200)
    room_floor()
    box((0, 1.5, 1.6), (8, 0.2, 3.2), matte("wall", "dedad4", 0.85))
    box((0, 1.05, 0.5), (5, 0.5, 1.0), matte("ctr_front", "2b2622", 0.6))
    box((0, 1.05, 1.02), (5.1, 0.6, 0.04), matte("ctr_top", "ece9e4", 0.2))
    DS.table_set((0.0, 0.0), 0.0, kind="bistro", seed=21, jitter=0.6)
    area("ceil", (0, -0.5, 3.2), (0, 0, 0), 5.0, 650, 4300)
    area("key", (-2.5, -2.5, 2.2), (0, 0, 0.5), 2.5, 200, 5000)
    camera(sc, (-0.9, -2.7, 1.25), (0.05, 0.1, 0.55), 40)
    sc.render.resolution_x = int(RES * 1.33)


os.makedirs(OUT, exist_ok=True)
for v in VIEWS:
    if v.startswith("vig"):
        globals()[v]()
    else:
        studio(v)
    sc = bpy.context.scene
    sc.render.filepath = os.path.join(OUT, f"m13_{v}.png")
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED {v} in {time.time() - t0:.1f}s", flush=True)
