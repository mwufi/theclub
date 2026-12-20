"""Render each V4 piece on a neutral studio set.  /opt/bvenv/bin/python tools/render_pieces.py [names] [--res N] [--spp N]"""
import sys, os, math, time, json
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import bpy
from mathutils import Vector
import furniture as F, lighting as L, materials as M

args = sys.argv[1:]
res = int(args[args.index("--res") + 1]) if "--res" in args else 720
spp = int(args[args.index("--spp") + 1]) if "--spp" in args else 48
view = args[args.index("--view") + 1] if "--view" in args else "35,20"
names = [a for a in args if a in F.NAMES] or F.NAMES
out = os.path.join(HERE, "previews")

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
L.setup_render(sc, resolution=(res, res), samples=spp, exposure=-0.4, white_balance_k=None)
sc.cycles.use_light_tree = True
try:
    sc.cycles.use_guiding = True
except Exception:
    pass
# studio: floor + back cove, warm grey
bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
fl = bpy.context.object
fm = bpy.data.materials.new("studio"); fm.use_nodes = True
fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.42, 0.40, 0.37, 1)
fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.8
fl.data.materials.append(fm)
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.62, 0.75, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.35

def area(name, loc, target, power, size, kelvin):
    d = bpy.data.lights.new(name, "AREA"); d.energy = power; d.size = size
    d.use_temperature = True if hasattr(d, "use_temperature") else False
    if hasattr(d, "temperature"): d.temperature = kelvin
    o = bpy.data.objects.new(name, d); sc.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = 50

def bounds(root):
    pts = []
    dg = bpy.context.evaluated_depsgraph_get()
    def rec(o):
        if o.type == "MESH":
            pts.extend(o.matrix_world @ Vector(c) for c in o.bound_box)
        for c in o.children: rec(c)
    rec(root)
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi

def descend(o):
    yield o
    for c in o.children: yield from descend(c)

times = {}
roots = {}
for n in names:
    t0 = time.time()
    roots[n] = F.build(n, location=(0, 0, 0))
    times[n] = {"build_s": round(time.time() - t0, 2)}
lights = []
az, el = (float(v) for v in view.split(","))
for n in names:
    for m, r in roots.items():
        for o in descend(r):
            o.hide_render = (m != n)
    lo, hi = bounds(roots[n])
    c = (lo + hi) / 2; rad = (hi - lo).length / 2
    for o in lights: bpy.data.objects.remove(o)
    lights = [area("key", c + Vector((-2.5 * rad - 1, -3 * rad - 1, 2.5 * rad + 1.5)), c, 220 * (rad + 0.6) ** 2, 2.5 * rad + 0.5, 4800),
              area("fill", c + Vector((3 * rad + 1, -2 * rad - 1, 1.2 * rad + 0.5)), c, 70 * (rad + 0.6) ** 2, 3 * rad + 1, 6500),
              area("rim", c + Vector((1.0 * rad, 3 * rad + 1, 2.5 * rad + 1)), c, 110 * (rad + 0.6) ** 2, 2 * rad, 5500)]
    a, e = math.radians(az), math.radians(el)
    dist = rad / math.sin(math.radians(18)) * float(os.environ.get("ZOOM", "0.9"))
    d = Vector((-math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    cam.location = c + d * dist
    cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(out, f"{n}.png")
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    tris = sum(len(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.loop_triangles) if False else 0 for o in [])
    times[n]["render_s"] = round(time.time() - t0, 1)
    # triangle count (evaluated, unique meshes counted per instance)
    dg = bpy.context.evaluated_depsgraph_get(); tri = 0; objs = 0
    for o in descend(roots[n]):
        if o.type == "MESH":
            ev = o.evaluated_get(dg); me = ev.to_mesh(); me.calc_loop_triangles(); tri += len(me.loop_triangles); ev.to_mesh_clear(); objs += 1
    times[n]["tris"] = tri; times[n]["objects"] = objs
    print(n, times[n], flush=True)
json.dump(times, open(os.path.join(out, "stats.json" if len(names) == len(F.NAMES) else f"stats_{'_'.join(names)}.json"), "w"), indent=1)
