"""Render a preview of every asset (or the names given on the command line) into lib/previews/assets/<name>.png.
Usage:  /opt/bvenv/bin/python render_asset_previews.py [name ...] [--res 400] [--samples 32]
Then:   python3 make_contact_sheet.py   (PIL) -> previews/assets_sheet.png
"""
import sys
import os
import math
import time

LIB = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, LIB)
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
import assets as A  # noqa: E402

args = sys.argv[1:]
res, samples = 400, 32
if "--res" in args:
    i = args.index("--res"); res = int(args[i + 1]); del args[i:i + 2]
if "--samples" in args:
    i = args.index("--samples"); samples = int(args[i + 1]); del args[i:i + 2]
FORCE = None
if "--view" in args:   # --view az,el[,zoom]  (overrides per-asset view; output gets a suffix)
    i = args.index("--view"); FORCE = tuple(float(v) for v in args[i + 1].split(",")); del args[i:i + 2]
names = args or A.NAMES
OUT = os.path.join(LIB, "previews", "assets")
os.makedirs(OUT, exist_ok=True)

# per-asset camera tweaks: (azimuth deg from front, elevation deg, zoom)
VIEW = {
    "office_chair_sling": (35, 14, 1.0),
    "desk_workstation": (28, 22, 1.0),
    "credenza_counter": (25, 18, 1.0),
    "floating_shelf": (25, 30, 1.0),
    "framed_print": (20, 8, 1.0),
    "laptop_open": (25, 25, 1.0),
    "table_tent_sign": (20, 12, 1.0),
    "potted_fern": (25, 22, 1.0),
    "outlet_plate": (18, 10, 1.0),
    "data_plate": (18, 10, 1.0),
    "thermostat": (18, 10, 1.0),
}


def setup_scene():
    sc = bpy.context.scene
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 8
    sc.cycles.transmission_bounces = 8
    sc.render.resolution_x = res
    sc.render.resolution_y = res
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Base Contrast" if "AgX - Base Contrast" in [
        i.identifier for i in sc.view_settings.bl_rna.properties["look"].enum_items] else "None"
    w = bpy.data.worlds.new("pv_world")
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.045, 0.045, 0.05, 1)
    bg.inputs[1].default_value = 1.0
    sc.world = w
    fm = bpy.data.materials.new("pv_floor")
    fm.use_nodes = True
    b = fm.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (0.2, 0.2, 0.2, 1)
    b.inputs["Roughness"].default_value = 0.65
    me = bpy.data.meshes.new("pv_floor")
    s = 50
    me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(fm)
    fl = bpy.data.objects.new("pv_floor", me)
    sc.collection.objects.link(fl)
    cam = bpy.data.objects.new("pv_cam", bpy.data.cameras.new("pv_cam"))
    cam.data.lens = 50
    cam.data.clip_start = 0.005
    sc.collection.objects.link(cam)
    sc.camera = cam
    lights = {}
    for nm, col in (("key", (1.0, 0.86, 0.70)), ("fill", (0.85, 0.88, 1.0)), ("rim", (1.0, 0.9, 0.8))):
        ld = bpy.data.lights.new("pv_" + nm, "AREA")
        ld.color = col
        lo = bpy.data.objects.new("pv_" + nm, ld)
        sc.collection.objects.link(lo)
        lights[nm] = lo
    return sc, cam, lights


def aim(ob, target):
    d = (Vector(target) - ob.location)
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def bbox(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    lo = Vector((1e9, 1e9, 1e9)); hi = -lo
    for o in objs:
        if o.type not in ("MESH", "FONT"):
            continue
        e = o.evaluated_get(dg)
        for c in e.bound_box:
            p = o.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, p)); hi = Vector(map(max, hi, p))
    return lo, hi


def main():
    sc, cam, L = setup_scene()
    for name in names:
        t0 = time.time()
        coll = bpy.data.collections.new("pv_" + name)
        sc.collection.children.link(coll)
        root = A.build(name, collection=coll)
        mount = A.MOUNT[name]
        if mount == "ceiling":
            root.rotation_euler = (math.pi, 0, 0)          # face up, seen from above
        bpy.context.view_layer.update()
        objs = list(coll.all_objects)
        lo, hi = bbox(objs)
        root.location.z -= lo.z
        bpy.context.view_layer.update()
        lo, hi = bbox(objs)
        ctr = (lo + hi) / 2
        rad = max((hi - lo).length / 2, 0.02)
        az, el, zoom = VIEW.get(name, (30, 20, 1.0))
        if mount == "ceiling":
            el = 55
        if FORCE:
            az, el = FORCE[0], FORCE[1]
            zoom = FORCE[2] if len(FORCE) > 2 else zoom
        az, el = math.radians(az), math.radians(el)
        fov = 2 * math.atan(18 / cam.data.lens)
        dist = rad / math.sin(fov / 2) * 1.02 / zoom
        dvec = Vector((-math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
        cam.location = ctr + dvec * dist
        aim(cam, ctr)
        r = rad
        for nm, (vx, vy, vz, pw, sz) in {"key": (-2.0, -2.6, 3.0, 220, 1.6), "fill": (2.8, -1.6, 1.4, 50, 2.5),
                                          "rim": (0.8, 3.0, 2.6, 120, 1.2)}.items():
            lo_ = L[nm]
            lo_.location = ctr + Vector((vx, vy, vz)) * r
            aim(lo_, ctr)
            lo_.data.size = sz * r
            lo_.data.energy = pw * r * r
        sfx = "" if not FORCE else "_v%d_%d" % (FORCE[0], FORCE[1])
        sc.render.filepath = os.path.join(OUT if not FORCE else "/tmp", name + sfx + ".png")
        bpy.ops.render.render(write_still=True)
        coll.hide_render = True
        for o in objs:
            o.hide_render = True
        print(f"[preview] {name} {time.time() - t0:.1f}s", flush=True)


main()
