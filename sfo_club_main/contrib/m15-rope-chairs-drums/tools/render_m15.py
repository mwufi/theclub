"""Studio and vignette renders for M15 (rope armchair + drum table).

usage: /opt/bvenv/bin/python render_m15.py LIBDIR MODULEDIR OUTDIR [views,comma] [res] [spp]
views: front34 rear34 side front top macro_rail macro_weave drum drum_macro vignette
env: M15_WB (vignette white balance, default 4300)
"""
import math
import os
import sys
import time

LIB, MOD, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
VIEWS = (sys.argv[4] if len(sys.argv) > 4 else "front34").split(",")
RES = int(sys.argv[5]) if len(sys.argv) > 5 else 800
SPP = int(sys.argv[6]) if len(sys.argv) > 6 else 48
WB = float(os.environ.get("M15_WB", "4300"))
sys.path[:0] = [LIB, MOD]

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import materials as M  # noqa: E402
import main_rope_chairs_drums as RC  # noqa: E402


def reset():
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
    return sc


def matte(name, hexcol, rough=0.8, sheen=0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = M.srgb(hexcol)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Sheen Weight"].default_value = sheen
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


def spot(name, loc, target, energy, kelvin=3000, angle=60, blend=0.6, radius=0.03):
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
    bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 0, 0))
    bpy.context.object.data.materials.append(matte("cyc", "6e6c69", 0.7))
    bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 4.0, 3), rotation=(math.radians(90), 0, 0))
    bpy.context.object.data.materials.append(bpy.data.materials["cyc"])


def studio(view):
    sc = reset()
    cyc()
    if view.startswith("drum"):
        RC.drum_table((0, 0, 0), 0.3, seed=2)
    else:
        RC.rope_armchair((0, 0, 0), 0.0, seed=3)
    area("key", (-2.2, -2.4, 2.8), (0, 0, 0.5), 1.6, 330, 4800)
    area("fill", (2.6, -1.6, 1.4), (0, 0, 0.5), 2.0, 90, 5200)
    area("rim", (1.2, 2.6, 2.4), (0, 0, 0.6), 1.2, 220, 4500)
    area("top", (0, 0, 3.2), (0, 0, 0), 2.5, 90, 5000)
    cams = {
        "front34": ((-1.6, -2.4, 1.25), (0, 0, 0.42), 50),
        "rear34": ((1.5, 2.45, 1.5), (0, 0, 0.42), 50),
        "side": ((-2.9, -0.05, 0.70), (0, 0, 0.40), 50),
        "front": ((0, -2.9, 0.75), (0, 0, 0.40), 50),
        "top": ((0, -0.4, 3.0), (0, 0, 0.4), 40),
        "macro_rail": ((-0.62, 0.05, 0.92), (-0.30, 0.25, 0.60), 60),
        "macro_weave": ((-0.95, 0.55, 0.62), (-0.30, 0.25, 0.50), 70),
        "drum": ((-1.1, -1.5, 1.0), (0, 0, 0.27), 55),
        "drum_macro": ((-0.45, -0.55, 0.62), (0.05, 0.05, 0.42), 60),
    }
    loc, tgt, lens = cams[view]
    camera(sc, loc, tgt, lens)


def fireplace_standin(c):
    """Grey stand-ins for M16 (hanging fireplace) so the vignette reads like IMG_4976."""
    blk = matte("fp_black", "121212", 0.5)
    cx, cy = c
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.55, depth=0.08, location=(cx, cy, 0.40))
    bpy.context.object.data.materials.append(blk)
    bpy.ops.mesh.primitive_cone_add(vertices=64, radius1=0.18, radius2=0.45, depth=0.32, location=(cx, cy, 0.20))
    bpy.context.object.data.materials.append(blk)
    bpy.ops.mesh.primitive_cone_add(vertices=64, radius1=0.62, radius2=0.12, depth=0.55, location=(cx, cy, 1.35))
    bpy.context.object.data.materials.append(blk)
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.11, depth=1.7, location=(cx, cy, 2.45))
    bpy.context.object.data.materials.append(blk)
    fire = bpy.data.materials.new("fire")
    fire.use_nodes = True
    nt = fire.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs[0].default_value = kelvin_rgb(1500) + (1,)
    em.inputs[1].default_value = 30.0
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(em.outputs[0], o.inputs[0])
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.2, location=(cx, cy, 0.55))
    ob = bpy.context.object
    ob.scale = (1.4, 0.5, 0.5)
    ob.data.materials.append(fire)
    pl = bpy.data.lights.new("firelight", "POINT")
    pl.energy = 120
    pl.color = kelvin_rgb(1900)
    pl.shadow_soft_size = 0.2
    po = bpy.data.objects.new("firelight", pl)
    bpy.context.scene.collection.objects.link(po)
    po.location = (cx, cy, 0.65)


def vignette():
    """IMG_4976: rope chairs on an arc round the hanging fireplace with drum tables between, on the green rug,
    with a grey banquette behind."""
    sc = reset()
    bpy.ops.mesh.primitive_plane_add(size=30)
    bpy.context.object.data.materials.append(matte("porcelain", "6d6a66", 0.35))
    bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=3.0, depth=0.012, location=(0, 0.3, 0.006))
    rug = bpy.context.object
    rm = bpy.data.materials.new("rug")
    rm.use_nodes = True
    nt = rm.node_tree
    b = nt.nodes["Principled BSDF"]
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 3.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = M.srgb("26321f")
    ramp.color_ramp.elements[1].color = M.srgb("3a4a2c")
    nt.links.new(nz.outputs["Fac"], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.95
    b.inputs["Sheen Weight"].default_value = 0.6
    rug.data.materials.append(rm)
    fireplace_standin((0.0, 0.9))
    # banquette stand-in behind
    grey = matte("banq", "57534e", 0.8, 0.4)
    bpy.ops.mesh.primitive_cube_add(location=(0, 2.55, 0.23))
    o = bpy.context.object
    o.scale = (3.5, 0.33, 0.23)
    o.data.materials.append(grey)
    bpy.ops.mesh.primitive_cube_add(location=(0, 2.85, 0.55))
    o = bpy.context.object
    o.scale = (3.5, 0.1, 0.55)
    o.data.materials.append(grey)
    # warm wood wall behind the banquette (stand-in for M17)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 2.95, 2.0), rotation=(math.radians(90), 0, 0))
    o = bpy.context.object
    o.scale = (8, 2.2, 1)
    o.data.materials.append(matte("wallwood", "6b4a30", 0.6))
    # chairs on the near side of the fireplace, facing it, drums between (as in 4976)
    RC.fireplace_ring(center=(0.0, 0.9, 0), radius=1.35, angles_deg=(200, 237, 303, 340), seed=4)
    # warm downlights + cove + grazers on the wall
    for x in (-1.6, 0.0, 1.6):
        for y in (-1.0, 0.9):
            spot(f"dl{x}{y}", (x, y, 3.0), (x, y, 0), 380, 3000, 70, 0.7)
    for x in (-2.4, -0.8, 0.8, 2.4):
        spot(f"gr{x}", (x, 2.75, 3.0), (x, 2.95, 1.0), 200, 2900, 50, 0.6)
    area("cove", (0, 0.9, 3.0), (0, 0.9, 0), 3.5, 300, 3000)
    area("fill", (-1.0, -6, 2.0), (0, 0.5, 0.5), 4.0, 260, 3400)
    camera(sc, (-0.9, -4.6, 1.45), (0.15, 0.9, 0.55), 40)
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.use_white_balance = True
    sc.view_settings.white_balance_temperature = WB
    sc.view_settings.white_balance_tint = -10


os.makedirs(OUT, exist_ok=True)
for v in VIEWS:
    t0 = time.time()
    if v == "vignette":
        vignette()
    else:
        studio(v)
    print(f"BUILT {v} in {time.time() - t0:.1f}s")
    sc = bpy.context.scene
    if v == "vignette":
        sc.render.resolution_x = int(RES * 1.5)
    sc.render.filepath = os.path.join(OUT, f"m15_{v}.png")
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED {v} in {time.time() - t0:.1f}s")
