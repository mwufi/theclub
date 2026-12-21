"""Studio, macro and in-context renders for M14 (banquettes).

usage: /opt/bvenv/bin/python render_m14.py LIBDIR MODULEDIR OUTDIR views res spp
views: green_hero green_macro green_ctx grey_hero grey_ctx pillow_macro sofa_hero sofa_ctx
"""
import math
import os
import sys
import time

LIB, MOD, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
VIEWS = (sys.argv[4] if len(sys.argv) > 4 else "green_hero").split(",")
RES = int(sys.argv[5]) if len(sys.argv) > 5 else 800
SPP = int(sys.argv[6]) if len(sys.argv) > 6 else 48
SUB = int(os.environ.get("M14_SUBDIV", "2"))
sys.path[:0] = [LIB, MOD]

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import materials as M  # noqa: E402
import main_banquettes as BQ  # noqa: E402


def reset(aspect=1.0):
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
    sc.render.resolution_x = int(RES * aspect)
    sc.render.resolution_y = RES
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Base Contrast"
    sc.render.compositor_device = "CPU"
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.0
    sc.world = w
    return sc


def matte(name, hexcol, rough=0.8, emit=0.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = M.srgb(hexcol)
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = M.srgb(hexcol)
        b.inputs["Emission Strength"].default_value = emit
    return m


def kelvin_rgb(k):
    t = k / 100.0
    r = 255 if t <= 66 else 329.698727446 * ((t - 60) ** -0.1332047592)
    g = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * ((t - 60) ** -0.0755148492)
    b = 255 if t >= 66 else (0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    c = [max(0, min(255, x)) / 255 for x in (r, g, b)]
    return tuple(cc ** 2.2 for cc in c)


def area(name, loc, target, size, energy, kelvin=5000, sy=None):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = "RECTANGLE"
    ld.size = size
    ld.size_y = sy or size
    ld.energy = energy
    ld.color = kelvin_rgb(kelvin)
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


def spot(name, loc, energy, kelvin=3000, angle=50, blend=0.6, target=None):
    ld = bpy.data.lights.new(name, "SPOT")
    ld.energy = energy
    ld.spot_size = math.radians(angle)
    ld.spot_blend = blend
    ld.shadow_soft_size = 0.03
    ld.color = kelvin_rgb(kelvin)
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    tgt = target or (loc[0], loc[1], 0)
    ob.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


def camera(sc, loc, target, lens=35):
    cd = bpy.data.cameras.new("cam")
    cd.lens = lens
    cd.sensor_width = 36
    ob = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.camera = ob
    return ob


def box(name, size, loc, mat, rot_z=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=(0, 0, rot_z))
    o = bpy.context.object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    o.data.materials.append(mat)
    return o


def studio_floor():
    bpy.ops.mesh.primitive_plane_add(size=30)
    bpy.context.object.data.materials.append(matte("floor", "77746f", 0.45))


def bistro(x, y, r=0.32):
    """placeholder marble bistro table (M13 builds the real one)"""
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=r, depth=0.03, location=(x, y, 0.735))
    bpy.context.object.data.materials.append(matte("marble", "e8e3dc", 0.25))
    bpy.ops.object.shade_smooth()
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.03, depth=0.72, location=(x, y, 0.36))
    bpy.context.object.data.materials.append(matte("blk", "151515", 0.4))
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.22, depth=0.02, location=(x, y, 0.01))
    bpy.context.object.data.materials.append(matte("blk", "151515", 0.4))


def wb(sc, k, tint=-8, look="AgX - Medium High Contrast", exposure=0.0):
    sc.view_settings.look = look
    sc.view_settings.use_white_balance = True
    sc.view_settings.white_balance_temperature = k
    sc.view_settings.white_balance_tint = tint
    sc.view_settings.exposure = exposure


def green_scene(full=False):
    """A stretch of the mural wall (y = 0 wall, banquette facing +y) with the dark soffit and downlights."""
    studio_floor()
    path = [(-0.6, 1.2), (-0.6, 0.0), (6.0, 0.0)] if full else [(0, 0), (3.0, 0)]
    BQ.channel_banquette((0, 0, 0), 0.0, None, 5, path=path, fillet=0.6, subdiv=SUB)
    # parchment mural placeholder wall (M19 paints the real one) + soffit
    wall = box("wall", (9, 0.1, 3.0), (2.5, -0.05, 1.5), matte("parch", "cdbb98", 0.85))
    box("wallL", (0.1, 4, 3.0), (-0.65 - 0.05, 1.5, 1.5), matte("parch", "cdbb98", 0.85))
    box("soffit", (9, 1.3, 0.25), (2.5, 0.65, 2.68), matte("plaster", "2a2622", 0.55))
    return path


def grey_scene():
    studio_floor()
    path = [(0, 0), (3.4, 0), (3.4, 4.0)]
    root = BQ.fireplace_banquette((0, 0, 0), 0.0, None, 4, path=path, fillet=1.5, subdiv=SUB)
    # white marble ledge behind (the fern trough is M20's): follow the path at d = -0.02 .. -0.30
    rp = BQ.RunPath(path, 1.5)
    import bmesh
    bm = bmesh.new()
    L = BQ._Layers(bm)
    prof = [(-0.30, 0.0), (-0.30, 0.98), (0.02, 0.98), (0.02, 0.0)]
    st = [rp.length * i / 300 for i in range(301)]
    BQ._sweep(bm, L, rp, st, prof, False)
    ob = BQ._obj("ledge", bm, [matte("marble", "e8e3dc", 0.25)], bpy.context.scene.collection, subdiv=0, smooth=False)
    # fern blobs placeholder
    bm = bmesh.new()
    L = BQ._Layers(bm)
    prof = [(-0.30, 0.98), (-0.20, 1.35), (-0.05, 1.32), (0.12, 1.05)]
    BQ._sweep(bm, L, rp, st, prof, False)
    BQ._obj("fern", bm, [matte("fern", "2f4a24", 0.8)], bpy.context.scene.collection, subdiv=1)
    return path, root


def sofa_scene(island=True):
    studio_floor()
    if island:
        BQ.sofa_island((0, 0, 0), 0.0, None, 6, "A S S S A", subdiv=SUB)
    else:
        BQ.modular_sofa((0, 0, 0), 0.0, None, 6, "A S S A", subdiv=SUB)


def render(name, sc):
    sc.render.filepath = os.path.join(OUT, f"m14_{name}.png")
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED {name} in {time.time() - t0:.1f}s", flush=True)


os.makedirs(OUT, exist_ok=True)
for v in VIEWS:
    if v == "green_hero":
        sc = reset(1.4)
        green_scene()
        area("key", (-1.0, 3.2, 2.6), (1.2, 0.3, 0.6), 1.6, 380, 4600)
        area("fill", (3.8, 3.0, 1.2), (1.5, 0.3, 0.6), 2.0, 110, 5200)
        area("top", (1.5, 0.8, 2.45), (1.5, 0.5, 0), 2.5, 160, 4000, sy=0.6)
        camera(sc, (-0.35, 2.85, 1.25), (1.45, 0.25, 0.55), 35)
        wb(sc, 4600, 0)
    elif v == "green_macro":
        sc = reset(1.4)
        green_scene()
        area("key", (0.2, 1.5, 2.0), (1.0, 0.2, 0.6), 1.2, 70, 4600)
        area("fill", (2.6, 1.6, 1.0), (1.0, 0.2, 0.6), 1.5, 22, 5200)
        area("graze", (0.95, 0.5, 1.6), (0.95, 0.15, 0.6), 0.6, 40, 4000)
        camera(sc, (0.42, 1.05, 0.95), (0.95, 0.15, 0.55), 50)
        wb(sc, 4600, 0)
    elif v == "green_ctx":
        sc = reset(1.4)
        green_scene(full=True)
        for x in (0.8, 2.3):
            bistro(x, 0.95)
        bistro(4.0, 1.0)
        for i, x in enumerate([0.3 + 0.9 * k for k in range(7)]):
            spot(f"dl{i}", (x, 0.55, 2.55), 95, 3000, 60, 0.7, target=(x, 0.0, 1.4))
        area("cove", (2.5, 1.4, 2.9), (2.5, 2.2, 3.2), 6.0, 300, 2700, sy=0.2)
        area("room", (2.0, 6.0, 2.6), (2.0, 0.0, 0.8), 6.0, 520, 3400, sy=2.0)
        camera(sc, (3.6, 4.3, 1.55), (1.6, 0.2, 0.75), 30)
        wb(sc, 3500, -6, exposure=0.2)
    elif v == "grey_hero":
        sc = reset(1.4)
        grey_scene()
        area("key", (0.5, 3.2, 2.4), (2.4, 0.8, 0.5), 1.6, 380, 4600)
        area("fill", (1.5, 2.5, 1.2), (3.0, 1.0, 0.5), 2.0, 120, 5200)
        area("top", (2.0, 1.5, 2.6), (2.0, 1.0, 0.0), 3.0, 200, 4000)
        camera(sc, (0.2, 3.3, 1.35), (2.6, 0.6, 0.45), 30)
        wb(sc, 4600, 0)
    elif v == "grey_ctx":
        sc = reset(1.4)
        grey_scene()
        # oval cove glow overhead + downlights + window daylight behind the ledge
        area("cove", (1.8, 2.0, 2.95), (1.8, 2.0, 0.0), 3.4, 900, 2900, sy=2.2)
        for i, (x, y) in enumerate([(0.6, 0.5), (1.8, 0.45), (3.0, 1.2), (2.9, 2.6)]):
            spot(f"dl{i}", (x, y, 2.9), 120, 3000, 55, 0.7)
        area("window", (5.0, 1.5, 1.6), (2.0, 1.5, 0.8), 4.0, 1500, 6000, sy=2.0)
        area("room", (-1.5, 4.5, 2.2), (2.5, 1.0, 0.5), 5.0, 300, 3500, sy=2.0)
        camera(sc, (-0.5, 3.9, 1.35), (2.6, 0.7, 0.55), 28)
        wb(sc, 3600, -6, exposure=-0.5)
    elif v == "pillow_macro":
        sc = reset(1.4)
        grey_scene()
        area("key", (1.0, 2.0, 1.8), (2.4, 0.5, 0.6), 1.0, 160, 4600)
        area("fill", (3.0, 2.2, 1.0), (2.4, 0.5, 0.6), 1.5, 60, 5200)
        camera(sc, (1.25, 1.75, 1.05), (2.3, 0.4, 0.6), 45)
        wb(sc, 4600, 0)
    elif v == "pillow_studio":
        sc = reset(1.4)
        studio_floor()
        a = BQ.throw_pillow(None, "velvet", 0.5, 0.5, 0.17, seed=3)
        a.location = (-0.33, 0, 0.30); a.rotation_euler = (math.radians(70), 0, math.radians(8))
        b = BQ.throw_pillow(None, "knit", 0.55, 0.55, 0.19, seed=4)
        b.location = (0.33, 0.05, 0.32); b.rotation_euler = (math.radians(72), 0, math.radians(-10))
        area("key", (-1.0, -1.6, 1.6), (0, 0, 0.3), 1.0, 160, 4600)
        area("fill", (1.4, -1.2, 0.8), (0, 0, 0.3), 1.5, 60, 5200)
        area("rim", (0.5, 1.2, 1.2), (0, 0, 0.3), 1.0, 80, 4500)
        camera(sc, (0.9, -1.3, 0.85), (0, 0, 0.28), 50)
        wb(sc, 4600, 0)
    elif v == "sofa_hero":
        sc = reset(1.4)
        sofa_scene(False)
        area("key", (-0.5, 3.5, 2.6), (1.5, 0.5, 0.4), 1.6, 380, 4600)
        area("fill", (4.0, 3.0, 1.2), (1.5, 0.5, 0.4), 2.0, 120, 5200)
        area("top", (1.5, 0.8, 2.6), (1.5, 0.5, 0), 3.0, 160, 4000)
        camera(sc, (-0.4, 3.3, 1.35), (1.5, 0.4, 0.4), 32)
        wb(sc, 4600, 0)
    elif v == "sofa_ctx":
        sc = reset(1.4)
        sofa_scene(True)
        # bright window wall behind (IMG_4992), coffered warm light above
        box("window", (12, 0.05, 2.6), (0, -3.4, 1.3), matte("sky", "dfe6ee", 1.0, emit=2.2))
        area("cof", (0.0, 0.0, 2.9), (0, 0, 0), 4.0, 300, 3200, sy=3.0)
        area("front", (1.5, 4.5, 1.8), (0, 0, 0.4), 3.0, 200, 3500)
        camera(sc, (2.0, 3.0, 1.35), (-0.2, -0.1, 0.42), 30)
        wb(sc, 4600, -4)
    render(v, sc)
