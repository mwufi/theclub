"""Preview stage for M22 renders: reset, a stand-in oak shelf / cube bookcase, cameras, lights, render.
The stand-in bookcase here is only for framing until M21's module is used (see render_m22.py)."""
import math
import random

import bpy
from mathutils import Vector


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.use_light_tree = True
    sc.cycles.use_guiding = True
    sc.cycles.transmission_bounces = 12
    sc.cycles.max_bounces = 12
    sc.cycles.caustics_reflective = False
    sc.cycles.caustics_refractive = False
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Base Contrast"
    sc.render.compositor_device = "CPU"
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.35, 0.30, 0.25, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.25
    sc.world = w


def _oak():
    m = bpy.data.materials.get("stage_oak")
    if m:
        return m
    m = bpy.data.materials.new("stage_oak")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.08, 1.0, 1.0)
    nt.links.new(tc.outputs["Object"], mp.inputs[0])
    wv = nt.nodes.new("ShaderNodeTexWave")
    wv.bands_direction = "Y"
    wv.inputs["Scale"].default_value = 40
    wv.inputs["Distortion"].default_value = 8
    nt.links.new(mp.outputs[0], wv.inputs[0])
    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].color = (0.42, 0.20, 0.08, 1)
    cr.color_ramp.elements[1].color = (0.30, 0.13, 0.05, 1)
    nt.links.new(wv.outputs["Fac"], cr.inputs[0])
    nt.links.new(cr.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.45
    b.inputs["Coat Weight"].default_value = 0.3
    return m


def _box(name, x0, x1, y0, y1, z0, z1, m):
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    o = bpy.context.object
    o.name = name
    o.scale = (x1 - x0, y1 - y0, z1 - z0)
    bpy.ops.object.transform_apply(scale=True)
    o.data.materials.append(m)
    return o


def shelf_board(x0, x1, z, depth=0.35, back=True, height=0.45, t=0.03):
    m = _oak()
    _box("shelf", x0, x1, 0, depth, z - t, z, m)
    if back:
        _box("back", x0, x1, depth, depth + 0.02, z - t, z + height, m)


def standin_cells(seed=3):
    """Cell list in the M21 contract (front = -Y at y=0, back at +y) approximating IMG_4990's run."""
    rng = random.Random(seed)
    tiers = [(0.06, 0.40), (0.48, 0.40), (0.90, 0.40)]
    widths = {
        0: [0.36, 0.62, 0.34, 0.40, 0.66, 0.40, 0.45, 0.42, 0.45],
        1: [0.62, 0.34, 0.34, 0.62, 0.40, 0.45, 0.42, 0.45, 0.40],
        2: [0.40, 0.40, 1.24, 0.45, 0.42, 0.50, 0.45, 0.40],
    }
    cells = []
    for ti, (z, h) in enumerate(tiers):
        x = 0.0
        for k, w in enumerate(widths[ti]):
            hh = h
            if ti == 1 and k == 2:
                hh = h  # tower cell
            cells.append(dict(id="t%d_%d" % (ti, k), x0=x + 0.02, x1=x + w - 0.02, z=z + 0.02, h=hh - 0.04,
                              y_front=0.0, y_back=0.30))
            x += w
    return cells


def standin_bookcase(cells, collection=None):
    """Veneer boxes around the cells (only for previews)."""
    m = _oak()
    for c in cells:
        x0, x1, z0, z1 = c["x0"] - 0.02, c["x1"] + 0.02, c["z"] - 0.02, c["z"] + c["h"] + 0.02
        _box("bx_b", x0, x1, 0, 0.32, z0, z0 + 0.02, m)
        _box("bx_t", x0, x1, 0, 0.32, z1 - 0.02, z1, m)
        _box("bx_l", x0, x0 + 0.02, 0, 0.32, z0, z1, m)
        _box("bx_r", x1 - 0.02, x1, 0, 0.32, z0, z1, m)
        _box("bx_k", x0, x1, 0.30, 0.32, z0, z1, m)
    xmax = max(c["x1"] for c in cells) + 0.02
    _box("plinth", 0, xmax, 0, 0.34, 1.32, 1.62, m)
    floor = bpy.data.materials.new("floor")
    floor.use_nodes = True
    floor.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.05, 0.06, 0.05, 1)
    _box("floor", -2, xmax + 2, -4, 1, -0.02, 0.0, floor)
    bpy.ops.object.empty_add(location=(0, 0, 0))
    root = bpy.context.object
    root.name = "standin_bookcase"
    import json
    root["cells"] = json.dumps(cells)
    return root


def camera(loc, tgt, lens=35, sensor=36):
    cd = bpy.data.cameras.new("cam")
    cd.lens = lens
    cd.sensor_width = sensor
    co = bpy.data.objects.new("cam", cd)
    bpy.context.scene.collection.objects.link(co)
    co.location = loc
    d = Vector(tgt) - Vector(loc)
    co.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = co
    return co


def area(loc, tgt, size, power, color=(1.0, 0.85, 0.65), name="area"):
    ld = bpy.data.lights.new(name, "AREA")
    ld.size = size
    ld.energy = power
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(lo)
    lo.location = loc
    d = Vector(tgt) - Vector(loc)
    lo.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return lo


def lights_shelf(x0, x1):
    cx = (x0 + x1) / 2
    area((cx, -1.6, 1.6), (cx, 0.2, 0.1), 2.5, 260, (1.0, 0.86, 0.70), "key")
    area((cx - 2.0, -0.8, 0.6), (cx, 0.2, 0.1), 1.5, 70, (1.0, 0.9, 0.8), "fill")
    area((cx, 0.15, 1.2), (cx, 0.15, 0.0), 1.2, 40, (1.0, 0.8, 0.6), "top")


def lights_bookcase(xmax):
    cx = xmax / 2
    area((cx, -3.0, 2.8), (cx, 0.2, 0.6), 4.0, 900, (1.0, 0.80, 0.58), "key")
    area((cx - 3, -2.0, 1.2), (cx, 0.2, 0.6), 2.0, 200, (1.0, 0.85, 0.7), "fill")
    for i in range(int(xmax / 1.2) + 1):
        area((0.6 + i * 1.2, -0.5, 3.0), (0.6 + i * 1.2, 0.0, 0.0), 0.6, 120, (1.0, 0.78, 0.55), "coffer%d" % i)


def render(path, w, h, spp, exposure=0.0):
    sc = bpy.context.scene
    sc.render.resolution_x = w
    sc.render.resolution_y = h
    sc.cycles.samples = spp
    sc.cycles.use_denoising = True
    sc.view_settings.exposure = exposure
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
