"""Swatch sheet / close-ups / 8 m wall for block_materials.

/opt/bvenv/bin/python tools/swatches.py sheet [res] [spp]     -> previews/swatch_sheet_raw.png + labels json
/opt/bvenv/bin/python tools/swatches.py close [res] [spp] [ids]-> previews/close/<id>.png  (~0.5 m wide view)
/opt/bvenv/bin/python tools/swatches.py wall  [res] [spp]     -> previews/wall_8m.png (8 m block room corner)
One lighting rig everywhere: sun 40 deg + blue sky world + nothing else.
"""
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(HERE)
sys.path.insert(0, "/home/claude/lib")
sys.path.insert(0, V2)
import bpy  # noqa: E402
import bmesh  # noqa: E402
from mathutils import Vector  # noqa: E402
from bpy_extras.object_utils import world_to_camera_view  # noqa: E402
import block_materials as BM  # noqa: E402

OUT = os.path.join(V2, "previews")
SHEET_IDS = ["oak_planks", "dark_planks", "oak_log", "oak_log_x", "plaster", "quartz",
             "stone_rough", "stone_smooth", "stone_carved", "brick", "clay_tile", "packed_earth",
             "wool_white", "wool_grey", "moss_block", "leaves", "glass", "iron",
             "hearth", "embers", "lantern", "window_frame"]


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    cy.device = "CPU"
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.02
    cy.use_denoising = True
    cy.denoiser = "OPENIMAGEDENOISE"
    cy.use_light_tree = True
    try:
        cy.use_guiding = True
    except Exception:
        pass
    cy.max_bounces = 8
    cy.transparent_max_bounces = 16
    cy.sample_clamp_indirect = 10.0
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "None"
    sc.render.threads_mode = "FIXED"
    sc.render.threads = 4
    world = bpy.data.worlds.new("sky")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.42, 0.55, 0.8, 1.0)
    bg.inputs[1].default_value = 1.2
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 3.5
    sun.angle = math.radians(1.0)
    sun.color = (1.0, 0.93, 0.84)
    so = bpy.data.objects.new("sun", sun)
    so.rotation_euler = (math.radians(50), 0, math.radians(-35))
    sc.collection.objects.link(so)
    return sc


def cube(at, mat, name, bevel=0.005):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(at) + Vector((0.5, 0.5, 0.5)))
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if mat is not None:
        me.materials.append(mat)
    if bevel:
        bv = ob.modifiers.new("bevel", "BEVEL")
        bv.width = bevel; bv.segments = 3; bv.limit_method = "NONE"
    return ob


def ground(size=40, z=0.0):
    me = bpy.data.meshes.new("ground")
    s = size / 2
    me.from_pydata([(-s, -s, z), (s, -s, z), (s, s, z), (-s, s, z)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new("ground", me)
    bpy.context.scene.collection.objects.link(ob)
    m = bpy.data.materials.new("ground_grey")
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.18, 0.18, 0.18, 1)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
    me.materials.append(m)
    return ob


def camera(loc, look, lens=35.0):
    cd = bpy.data.cameras.new("cam")
    cd.lens = lens
    co = bpy.data.objects.new("cam", cd)
    bpy.context.scene.collection.objects.link(co)
    co.location = loc
    co.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = co
    return co


def render(path, rx, ry, spp):
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = rx, ry
    sc.render.resolution_percentage = 100
    sc.cycles.samples = spp
    sc.render.filepath = path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    dt = time.time() - t0
    print(f"RENDER {path} {rx}x{ry} {spp}spp {dt:.1f}s", flush=True)
    return dt


def sheet(res=1800, spp=64):
    sc = reset()
    ground()
    cols = 7
    labels = []
    obs = []
    for i, bid in enumerate(SHEET_IDS):
        c, r = i % cols, i // cols
        at = (c * 2, -r * 2, 0)
        obs.append((bid, cube(at, BM.get(bid), bid)))
    cam = camera((6.5, -12.5, 8.0), (6.5, -2.2, 0.3), lens=30)
    rx, ry = res, int(res * 0.62)
    sc.render.resolution_x, sc.render.resolution_y = rx, ry
    bpy.context.view_layer.update()
    for bid, ob in obs:
        i = SHEET_IDS.index(bid)
        cen = Vector(((i % cols) * 2 + 0.5, -(i // cols) * 2 + 0.5, 0.5))
        p = world_to_camera_view(sc, cam, cen + Vector((0, -0.5, -0.5)))
        labels.append({"id": bid, "x": p.x * rx, "y": (1 - p.y) * ry})
    if os.environ.get("LABELS_ONLY"):
        old = json.load(open(os.path.join(OUT, "swatch_sheet_labels.json")))
        old["labels"] = labels
        json.dump(old, open(os.path.join(OUT, "swatch_sheet_labels.json"), "w"))
        return
    dt = render(os.path.join(OUT, "swatch_sheet_raw.png"), rx, ry, spp)
    json.dump({"labels": labels, "seconds": dt}, open(os.path.join(OUT, "swatch_sheet_labels.json"), "w"))


def close(res=480, spp=48, ids=None):
    ids = ids or SHEET_IDS
    times = {}
    for bid in ids:
        sc = reset()
        ground()
        # 2x1x2 cluster so block seams and per-block variation show, corner facing the camera
        for at in ((0, 0, 0), (1, 0, 0), (0, 0, 1), (1, 0, 1), (0, 1, 0), (0, 1, 1)):
            cube(at, BM.get(bid), f"{bid}_{at}")
        # ~0.5 m wide view on the vertical seam at x=1, centred on z=1 (block corner meeting)
        camera((1.25, -0.75, 1.25), (1.0, 0.0, 1.0), lens=50)
        times[bid] = render(os.path.join(OUT, "close", f"{bid}.png"), res, res, spp)
    jp = os.path.join(OUT, "close", "times.json")
    old = json.load(open(jp)) if os.path.exists(jp) else {}
    old.update(times)
    json.dump(old, open(jp, "w"), indent=1)


def wall(res=960, spp=64):
    """8 m block room corner: plank floor, brick back wall with a rubble plinth, ashlar side wall,
    log posts, a quartz-topped counter, wool + leaves + glass blocks. Single merged mesh per material."""
    sc = reset()
    ground()
    groups = {}

    def put(bid, i, j, k):
        groups.setdefault(bid, []).append((i, j, k))

    for i in range(10):
        for j in range(8):
            put("oak_planks" if (i + j) % 7 else "dark_planks", i, j, 0)
    for i in range(10):
        for k in range(1, 6):
            if k == 1:
                put("stone_rough", i, 8, k)
            elif i in (4, 5) and k in (2, 3, 4):
                put("glass", i, 8, k)
            else:
                put("brick", i, 8, k)
    for j in range(8):
        for k in range(1, 6):
            put("stone_smooth" if k > 1 else "stone_rough", -1, j, k)
    for k in range(1, 6):
        put("oak_log", 3, 7, k); put("oak_log", 7, 7, k)
    for i in range(0, 10):
        if i not in (3, 7):
            put("oak_log_x", i, 7, 5)
    for j in range(2, 5):
        put("dark_planks", 0, j, 1); put("quartz", 0, j, 2)
    for i, bid in ((5, "wool_white"), (6, "wool_grey"), (8, "moss_block"), (9, "leaves")):
        put(bid, i, 3, 1)
    put("clay_tile", 2, 1, 0); put("clay_tile", 3, 1, 0); put("clay_tile", 2, 2, 0); put("clay_tile", 3, 2, 0)
    groups["oak_planks"] = [p for p in groups["oak_planks"] if p not in groups["clay_tile"]]
    put("hearth", 1, 6, 1); put("embers", 1, 6, 0)
    put("iron", 6, 6, 1); put("lantern", 6, 6, 2)
    for bid, cells in groups.items():
        me = bpy.data.meshes.new(bid)
        bm = bmesh.new()
        for c in cells:
            r = bmesh.ops.create_cube(bm, size=1.0)
            bmesh.ops.translate(bm, verts=r["verts"], vec=Vector(c) + Vector((0.5, 0.5, 0.5)))
        bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new(bid, me)
        sc.collection.objects.link(ob)
        me.materials.append(BM.get(bid))
        bv = ob.modifiers.new("bevel", "BEVEL"); bv.width = 0.004; bv.segments = 2; bv.limit_method = "NONE"
    camera((8.6, -3.2, 3.6), (3.0, 6.0, 1.9), lens=20)
    render(os.path.join(OUT, "wall_8m.png"), res, int(res * 0.66), spp)


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    mode = argv[0]
    res = int(argv[1]) if len(argv) > 1 else None
    spp = int(argv[2]) if len(argv) > 2 else None
    kw = {}
    if res: kw["res"] = res
    if spp: kw["spp"] = spp
    if mode == "close" and len(argv) > 3:
        kw["ids"] = argv[3].split(",")
    {"sheet": sheet, "close": close, "wall": wall}[mode](**kw)
