"""render_m6.py - M6 walls previews: hero close-ups of each element + in-context views from the M0 photo cameras.

usage: /opt/bvenv/bin/python render_m6.py --lib <dir with materials.py, woodcraft.py, lighting_physical.py,
       main_walls.py[, main_back_bar.py]> --out <dir> [--views shimmer,shimmer_macro,phone,phone_macro,kitchen,
       fixtures,ctx_4979,ctx_4985,ctx_4991] [--res 1024] [--samples 96] [--plan <m0 plan.json>] [--cams <m0 cams dir>]
The stage (floor, ceiling, buffet counter, booths) is a PLACEHOLDER so the walls are lit and framed like the
photos; other briefs own those pieces.
"""
import argparse
import json
import math
import os
import sys
import time

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
ap = argparse.ArgumentParser()
ap.add_argument("--lib", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--views", default="shimmer,phone,kitchen,fixtures")
ap.add_argument("--res", type=int, default=1024)
ap.add_argument("--samples", type=int, default=96)
ap.add_argument("--plan", default="")
ap.add_argument("--cams", default="")
ap.add_argument("--exposure", type=float, default=0.0)
ap.add_argument("--light-scale", type=float, default=3.0)
ap.add_argument("--save-blend", default="")
a = ap.parse_args(argv)
for p in a.lib.split(","):
    sys.path.insert(0, p)

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector, Matrix  # noqa: E402
import main_walls as W  # noqa: E402
import lighting_physical as LP  # noqa: E402
try:
    import main_back_bar as BB  # noqa: E402
except Exception:
    BB = None

os.makedirs(a.out, exist_ok=True)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    LP.setup_render_physical(sc, quality=dict(samples=a.samples, threshold=0.02, min_samples=16, training=64),
                             resolution=(a.res, int(a.res * 0.75)))
    sc.view_settings.exposure = a.exposure
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.25, 0.21, 0.17, 1)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.08
    return sc


def plain(name, col, rough=0.5, metal=0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m


def slab(name, x0, x1, y0, y1, z0, z1, mat):
    acc = W.Acc()
    acc.add(W.box(x0, x1, y0, y1, z0, z1), mat)
    return acc.finish(name, bpy.context.scene.collection)


def area(name, loc, size, lm, kelvin=3200, target=None, shape="RECTANGLE", size_y=None, spread=180):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = shape
    ld.size = size
    if size_y:
        ld.size_y = size_y
    ld.energy = lm * a.light_scale / W.EFFICACY
    ld.color = W._cct(kelvin)[0]
    ld.spread = math.radians(spread)
    ob = bpy.data.objects.new(name, ld)
    ob.location = loc
    if target is not None:
        ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(ob)
    return ob


def camera(loc, target, lens=26.0, aspect=(4, 3), shift_y=0.0):
    sc = bpy.context.scene
    cd = bpy.data.cameras.new("cam")
    cd.lens = lens
    cd.sensor_width = 36.0
    cd.sensor_fit = "HORIZONTAL"
    cd.shift_y = shift_y
    co = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(co)
    co.location = loc
    co.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.camera = co
    sc.render.resolution_x = a.res
    sc.render.resolution_y = int(a.res * aspect[1] / aspect[0])
    return co


def photo_camera(img):
    plan = json.load(open(a.plan))
    c = plan["cameras"][img]
    R = np.load(os.path.join(a.cams, f"{img}_R.npy"))
    C = np.load(os.path.join(a.cams, f"{img}_C.npy"))
    w, h = c["image_size"]
    sc = bpy.context.scene
    cd = bpy.data.cameras.new("cam")
    cd.sensor_fit = "HORIZONTAL" if w >= h else "VERTICAL"
    cd.sensor_width = 36.0
    cd.sensor_height = 36.0
    cd.lens = c["f_px"] / max(w, h) * 36.0
    co = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(co)
    M3 = Matrix([[R[0, 0], -R[0, 1], -R[0, 2]], [R[1, 0], -R[1, 1], -R[1, 2]], [R[2, 0], -R[2, 1], -R[2, 2]]])
    co.matrix_world = Matrix.Translation(Vector(C.tolist())) @ M3.to_4x4()
    sc.camera = co
    s = a.res / max(w, h)
    sc.render.resolution_x = int(round(w * s))
    sc.render.resolution_y = int(round(h * s))
    return co


def render(name):
    sc = bpy.context.scene
    sc.render.filepath = os.path.join(a.out, f"render_{name}.png")
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"[m6] {name}: {time.time() - t:.0f}s", flush=True)
    if a.save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=a.save_blend.replace(".blend", f"_{name}.blend"), compress=True)


def stage_room(x0, x1, y0, y1, ceil=3.0, floor_col=(0.16, 0.16, 0.155)):
    slab("floor", x0, x1, y0, y1, -0.02, 0.0, plain("st_floor", floor_col, 0.35))
    slab("ceiling", x0, x1, y0, y1, ceil, ceil + 0.02, W.get_mat("m6_paint_white"))


def buffet_counter(x0, x1, y_front, y_back):
    """placeholder buffet run: lit wood front, white quartz top (M-buffet brief owns it)"""
    slab("counter_front", x0, x1, y_front - 0.02, y_front, 0.1, 0.88, plain("st_counter_wood", (0.55, 0.25, 0.08), 0.4))
    slab("counter_top", x0 - 0.02, x1 + 0.02, y_back, y_front + 0.03, 0.88, 0.92, W.get_mat("quartz_white"))
    slab("counter_toe", x0, x1, y_front - 0.08, y_front - 0.02, 0.0, 0.1, W.get_mat("m6_base_dark"))
    slab("counter_body", x0, x1, y_back, y_front - 0.02, 0.0, 0.88, plain("st_dark", (0.05, 0.05, 0.05), 0.6))


# ----------------------------------------------------------------------------------------------------- views
def v_shimmer(macro=False):
    sc = reset()
    c = sc.collection
    root = W.buffet_back_wall((0, 0, 0), 0.0, c, 31, length=9.4)
    L = root["m6_length"]
    stage_room(-1, L + 1, -0.3, 8, 3.0)
    buffet_counter(0.2, L - 1.6, 1.15, 0.45)
    area("room_fill", (L / 2, 5.5, 2.95), 6.0, 2500, 3300, (L / 2, 5.5, 0), size_y=4.0)
    area("bounce", (L / 2, 8.0, 1.6), 5.0, 600, 3000, (L / 2, 0, 1.4), size_y=2.0)
    if macro:
        camera((7.3, 1.1, 1.75), (6.5, 0.0, 1.95), lens=35)
        render("shimmer_macro")
    else:
        camera((1.2, 6.2, 1.62), (5.4, 0.0, 1.45), lens=24)
        render("shimmer")


def v_phone(macro=False):
    sc = reset()
    c = sc.collection
    root = W.phone_room_front((0, 0, 0), 0.0, c, 21, tex_dir=os.path.join(a.out, "tex"))
    L = root["m6_length"]
    stage_room(-2, L + 2, -2.0, 7, 3.0)
    W.painted_wall((-1.0, 0.0, 0), 0.0, c, 0, width=1.0, height=3.0, name="col_l")
    W.painted_wall((L, 0.0, 0), 0.0, c, 0, width=1.0, height=3.0, name="col_r")
    area("room_fill", (L / 2, 3.5, 2.95), 5.0, 1800, 3300, (L / 2, 3.5, 0), size_y=3.0)
    area("cove", (L / 2, 0.4, 2.95), 0.1, 900, 2700, (L / 2, 0.4, 0), size_y=L)
    if macro:
        camera((4.6, 1.25, 1.45), (5.0, 0.0, 1.35), lens=32)
        render("phone_macro")
    else:
        camera((1.0, 5.2, 1.6), (3.6, 0.0, 1.35), lens=24)
        render("phone")


def v_kitchen():
    sc = reset()
    c = sc.collection
    W.kitchen_doors((0, 0, 0), 0.0, c, 11, width=1.0, height=2.15)
    if BB is not None:
        BB.tile_wall((-1.6, 0.0, 0), 0.0, c, 3, width=1.55, height=3.0)
        BB.tile_wall((1.05, 0.0, 0), 0.0, c, 4, width=1.6, height=3.0)
        BB.tile_wall((-0.05, 0.0, 0), 0.0, c, 5, width=1.1, height=3.0, z0=2.2)
        slab("tile_core", -1.6, 2.65, -0.15, -0.01, 0.0, 3.0, W.get_mat("m6_tile_green"))
        cut = W._bm_object("cut", W.box(-0.05, 1.05, -0.2, 0.05, -0.1, 2.2), "m6_cavity", c)
        W._boolean_cut(bpy.data.objects["tile_core"], [cut])
    else:
        W.painted_wall((-1.6, 0, 0), 0.0, c, 0, width=4.25, height=3.0, openings=[(1.55, 2.65, 0, 2.2)])
    stage_room(-3, 4, -3, 6, 3.0)
    area("room_fill", (0.5, 3.0, 2.95), 4.0, 1500, 3000, (0.5, 3.0, 0), size_y=3.0)
    area("bar_glow", (0.5, 1.5, 2.6), 3.0, 500, 2500, (0.5, 0.0, 1.2), size_y=0.3)
    camera((1.9, 3.3, 1.55), (0.45, 0.0, 1.25), lens=28)
    render("kitchen")


def v_fixtures():
    sc = reset()
    c = sc.collection
    W.painted_wall((0, 0, 0), 0.0, c, 0, width=4.0, height=3.0, corner_guards=(4.0,))
    W.wall_tv((2.9, 0.0, 1.65), 0.0, c, 4, size_in=50, frame="white")
    W.thermostat((1.35, 0.0, 1.42), 0.0, c, 0)
    W.outlet((1.35, 0.0, 1.12), 0.0, c, 0, kind="switch")
    W.outlet((2.2, 0.0, 0.32), 0.0, c, 0, kind="duplex")
    W.outlet((3.4, 0.0, 0.32), 0.0, c, 0, kind="usb")
    W.menu_totem((0.55, 0.5, 0.0), 0.35, c, 6)
    stage_room(-2, 6, -1, 6, 3.0)
    area("room_fill", (2.0, 3.0, 2.95), 4.0, 1400, 3300, (2.0, 3.0, 0), size_y=3.0)
    area("graze", (2.0, 0.4, 2.95), 0.1, 500, 3000, (2.0, 0.6, 0), size_y=4.0)
    camera((1.0, 3.8, 1.5), (2.05, 0.0, 1.2), lens=26)
    render("fixtures")
    camera((1.1, 0.6, 1.35), (1.35, 0.0, 1.3), lens=45)
    render("fixtures_macro")


def v_context(img):
    sc = reset()
    c = sc.collection
    W.place_in_main_room(c, seed=1)
    # placeholder shell: floor, flat ceiling 3.0 with the two star ovals as warm glowing fields at 3.45
    slab("floor", -22, 16, -1, 25, -0.02, 0.0, plain("st_floor", (0.16, 0.16, 0.155), 0.35))
    acc = W.Acc()
    ceil = W.box(-22, 16, -1, 25, 3.0, 3.02)
    acc.add(ceil, "m6_paint_white")
    ob = acc.finish("ceiling", c)
    import bmesh
    cuts = []
    for (cx, cy, ax, ay) in ((-1.8, 5.6, 4.2, 5.3), (-3.8, 19.5, 5.0, 3.8)):
        bm = bmesh.new()
        bmesh.ops.create_circle(bm, cap_ends=True, segments=96, radius=1.0)
        for v in bm.verts:
            v.co = Vector((cx + v.co.x * ax, cy + v.co.y * ay, 0))
        f = bm.faces[:]
        r = bmesh.ops.extrude_face_region(bm, geom=f)
        for v in [e for e in r["geom"] if isinstance(e, bmesh.types.BMVert)]:
            v.co.z = 3.5
        for v in bm.verts:
            if v.co.z < 1:
                v.co.z = 2.9
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        cuts.append(W._bm_object("cut", bm, "m6_cavity", c))
        em = W.m_emit(f"st_star_{cx}", 3000, 0.25)
        acc2 = W.Acc()
        bm2 = bmesh.new()
        bmesh.ops.create_circle(bm2, cap_ends=True, segments=96, radius=1.0)
        for v in bm2.verts:
            v.co = Vector((cx + v.co.x * ax, cy + v.co.y * ay, 3.45))
        bmesh.ops.reverse_faces(bm2, faces=bm2.faces)
        acc2.add(bm2, em)
        acc2.finish(f"star_{cx}", c)
        area(f"star_down_{cx}", (cx, cy, 3.4), 2 * ax * 0.7, 9000, 3200, (cx, cy, 0), size_y=2 * ay * 0.7)
    W._boolean_cut(ob, cuts)
    # coffer glow over the bar zone, buffet counter, generic walls closing the room
    area("coffers", (-15, 14, 3.15), 10, 6000, 2400, (-15, 14, 0), size_y=14)
    area("buffet_bulkhead", (6.8, 13.3, 2.9), 0.3, 4000, 2800, (6.8, 13.3, 0), size_y=9.0)
    area("back_wall", (-3.0, 22.5, 2.95), 8.0, 2500, 3000, (-3.0, 22.5, 0), size_y=1.5)
    acc3 = W.Acc()
    acc3.add(W.box(5.65, 7.0, 8.6, 18.0, 0.0, 0.92), "quartz_white")
    acc3.finish("buffet_placeholder", c)
    photo_camera(img)
    render(f"ctx_{img[4:]}")


views = a.views.split(",")
for v in views:
    if v == "shimmer":
        v_shimmer()
    elif v == "shimmer_macro":
        v_shimmer(True)
    elif v == "phone":
        v_phone()
    elif v == "phone_macro":
        v_phone(True)
    elif v == "kitchen":
        v_kitchen()
    elif v == "fixtures":
        v_fixtures()
    elif v.startswith("ctx_"):
        v_context("IMG_" + v[4:])
