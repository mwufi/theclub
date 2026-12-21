"""Studio and vignette renders for M11 (olive tub chair).

usage: /opt/bvenv/bin/python render_m11.py LIBDIR MODULEDIR OUTDIR [views,comma] [res] [spp]
views: front34 rear34 side top macro_nose macro_seat vignette (default: front34)
"""
import math
import os
import sys

LIB, MOD, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
VIEWS = (sys.argv[4] if len(sys.argv) > 4 else "front34").split(",")
RES = int(sys.argv[5]) if len(sys.argv) > 5 else 800
SPP = int(sys.argv[6]) if len(sys.argv) > 6 else 48
WB = float(os.environ.get("M11_WB", "4300"))
sys.path[:0] = [LIB, MOD]

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import materials as M  # noqa: E402
import main_olive_tub_chair as OTC  # noqa: E402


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


def matte(name, hexcol, rough=0.8):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = M.srgb(hexcol)
    b.inputs["Roughness"].default_value = rough
    return m


def cyc(sc):
    bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 0, 0))
    fl = bpy.context.object
    fl.data.materials.append(matte("cyc", "6e6e6c", 0.7))
    bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 4.0, 3), rotation=(math.radians(90), 0, 0))
    bpy.context.object.data.materials.append(bpy.data.materials["cyc"])


def area(name, loc, target, size, energy, kelvin=5000, shape="RECTANGLE", sx=None):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = shape
    ld.size = size
    if sx:
        ld.size_y = sx
    ld.energy = energy
    ld.use_nodes = False
    ld.color = kelvin_rgb(kelvin)
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    d = Vector(target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return ob


def kelvin_rgb(k):
    t = k / 100.0
    r = 255 if t <= 66 else 329.698727446 * ((t - 60) ** -0.1332047592)
    g = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * ((t - 60) ** -0.0755148492)
    b = 255 if t >= 66 else (0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    c = [max(0, min(255, x)) / 255 for x in (r, g, b)]
    return tuple(cc ** 2.2 for cc in c)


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


def studio(view):
    sc = reset()
    cyc(sc)
    OTC.olive_tub_chair((0, 0, 0), 0.0, seed=None if view.startswith("macro") else 3)
    area("key", (-2.2, -2.4, 2.8), (0, 0, 0.5), 1.6, 330, 4800)
    area("fill", (2.6, -1.6, 1.4), (0, 0, 0.5), 2.0, 90, 5200)
    area("rim", (1.2, 2.6, 2.4), (0, 0, 0.6), 1.2, 200, 4500)
    area("top", (0, 0, 3.2), (0, 0, 0), 2.5, 90, 5000)
    cams = {
        "front34": ((-1.55, -2.35, 1.25), (0, 0, 0.48), 50),
        "rear34": ((1.35, 2.5, 1.55), (0, 0, 0.45), 50),
        "side": ((-2.9, -0.05, 0.75), (0, 0, 0.47), 50),
        "front": ((0, -2.9, 0.80), (0, 0, 0.47), 50),
        "top": ((0, -0.6, 3.0), (0, 0, 0.4), 40),
        "macro_nose": ((-0.62, -0.75, 0.78), (-0.26, -0.22, 0.56), 70),
        "macro_seat": ((0.15, -0.95, 0.95), (0, -0.05, 0.42), 60),
        "macro_base": ((-0.75, -0.85, 0.45), (0, 0, 0.12), 60),
    }
    loc, tgt, lens = cams[view]
    camera(sc, loc, tgt, lens)


def vignette():
    """A group like IMG_4975: four chairs round a drum table on a dark green rug, under warm overhead light."""
    sc = reset()
    bpy.ops.mesh.primitive_plane_add(size=30)
    fl = bpy.context.object
    fl.data.materials.append(matte("porcelain", "9b968e", 0.35))
    # round rug: cut pile, dark green, with a slightly lighter bound edge
    bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=2.4, depth=0.012, location=(0, 0, 0.006))
    rug = bpy.context.object
    rm = bpy.data.materials.new("rug")
    rm.use_nodes = True
    nt = rm.node_tree
    b = nt.nodes["Principled BSDF"]
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 3.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = M.srgb("2c3a2a")
    ramp.color_ramp.elements[1].color = M.srgb("3d4c37")
    nt.links.new(nz.outputs["Fac"], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.95
    b.inputs["Sheen Weight"].default_value = 0.6
    rug.data.materials.append(rm)
    # drum table (placeholder for M15): walnut-ish cylinder
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.23, depth=0.5, location=(0, 0, 0.262))
    dt = bpy.context.object
    dt.data.materials.append(M.get("wood_desk_walnut"))
    bpy.ops.object.shade_smooth()
    # four chairs facing the table, plus two more beyond
    OTC.chair_group((0, 0, 0), 0.95, 4, start_angle=math.radians(20), seed=5)
    OTC.olive_tub_chair((1.9, 2.3, 0), math.radians(200), seed=77, subdiv=1)
    OTC.olive_tub_chair((-1.6, 2.6, 0), math.radians(150), seed=78, subdiv=1)
    # warm "star ceiling": big soft area light + a few spots
    area("ceil", (0, 0.5, 3.6), (0, 0.5, 0), 6.0, 650, 3200)
    area("cove", (0, 4.0, 3.1), (0, 0, 0.5), 5.0, 250, 3000, sx=0.4)
    area("fill", (-3, -4, 2.0), (0, 0, 0.5), 3.0, 90, 3500)
    camera(sc, (-0.6, -4.6, 1.45), (0.25, 0.2, 0.42), 40)
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.use_white_balance = True
    sc.view_settings.white_balance_temperature = WB
    sc.view_settings.white_balance_tint = -12


os.makedirs(OUT, exist_ok=True)
for v in VIEWS:
    if v == "vignette":
        vignette()
    else:
        studio(v)
    sc = bpy.context.scene
    if v == "vignette":
        sc.render.resolution_x = int(RES * 1.33)
    sc.render.filepath = os.path.join(OUT, f"m11_{v}.png")
    import time
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED {v} in {time.time() - t0:.1f}s")
