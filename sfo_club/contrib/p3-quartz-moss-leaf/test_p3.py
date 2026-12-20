"""P3 look-dev renders. usage: python test_p3.py LIBDIR OUTDIR [quartz|moss|moss_disp|leaf|fern ...] [--res N] [--samples N]"""
import sys, os, math
LIB, OUT = sys.argv[1], sys.argv[2]
args = sys.argv[3:]
res, samples = 640, 48
if "--res" in args: i = args.index("--res"); res = int(args[i+1]); del args[i:i+2]
if "--samples" in args: i = args.index("--samples"); samples = int(args[i+1]); del args[i:i+2]
sys.path.insert(0, LIB)
import bpy, bmesh
from mathutils import Vector
import materials as M
os.makedirs(OUT, exist_ok=True)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.threads_mode = "FIXED"; sc.render.threads = 4
    sc.render.resolution_x = res; sc.render.resolution_y = int(res * 0.75)
    sc.view_settings.view_transform = "AgX"; sc.view_settings.exposure = -0.3
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (1, .85, .68, 1); bg.inputs[1].default_value = 0.3
    cd = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
    return sc, cam


def look(ob, tgt):
    ob.rotation_euler = (Vector(tgt) - ob.location).to_track_quat("-Z", "Y").to_euler()


def light(sc, typ, loc, tgt, energy, size=0.5, sy=None, color=(1, .87, .74)):
    ld = bpy.data.lights.new("L", typ); ld.energy = energy; ld.color = color
    if typ == "AREA": ld.shape = "RECTANGLE"; ld.size = size; ld.size_y = sy or size
    ob = bpy.data.objects.new("L", ld); ob.location = loc; look(ob, tgt); sc.collection.objects.link(ob)


def box(name, sx, sy, sz, loc, mat, subdiv=0):
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); ob.location = loc; bpy.context.scene.collection.objects.link(ob)
    if mat: me.materials.append(mat)
    return ob


def plain(c):
    m = bpy.data.materials.new("plain"); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*c, 1); b.inputs["Roughness"].default_value = 0.6
    return m


def render(sc, name):
    sc.render.filepath = os.path.join(OUT, name + ".png")
    bpy.ops.render.render(write_still=True); print("RENDERED", name, flush=True)


def quartz():
    sc, cam = reset()
    q = M.get("quartz_white")
    box("top", 1.4, 0.62, 0.03, (0, 0, 0.905), q)
    box("cab", 1.38, 0.58, 0.89, (0, 0.02, 0.445), M.get("wood_cabinet_oak"))
    wall = box("wall", 3, 0.02, 2.5, (0, 0.33, 1.25), M.get("wood_slat_oak"))
    box("floor", 4, 4, 0.01, (0, 0, -0.005), M.get("lvp_floor_oak"))
    cam.location = (-0.15, -1.25, 1.75); look(cam, (0.05, 0.05, 0.9)); cam.data.lens = 28
    light(sc, "AREA", (0, -0.2, 2.6), (0, 0, 0.9), 220, 1.6, 0.15)
    light(sc, "AREA", (-1.0, -1.6, 2.0), (0, 0, 0.9), 120, 0.8)
    render(sc, "quartz_counter")
    cam.location = (0.0, -0.6, 1.45); look(cam, (0.0, 0.05, 0.9)); cam.data.lens = 30
    render(sc, "quartz_close")


def moss(disp=False):
    sc, cam = reset()
    mo = M.get("moss_preserved")
    me = bpy.data.meshes.new("panel")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new("panel", me); ob.rotation_euler = (math.radians(90), 0, 0)
    ob.location = (0, 0, 0.5); sc.collection.objects.link(ob); me.materials.append(mo)
    # rotation is fine for object-space coords; scale stays 1
    if disp:
        mo.displacement_method = "BOTH"
        sub = ob.modifiers.new("sub", "SUBSURF"); sub.subdivision_type = "SIMPLE"; sub.levels = sub.render_levels = 8
    teak = M.get("wood_lattice_teak")
    box("frameL", 0.06, 0.12, 1.0, (-0.5, -0.05, 0.5), teak); box("frameB", 1.0, 0.12, 0.06, (0, -0.05, 0.0), teak)
    cam.location = (0.25, -0.9, 0.85); look(cam, (0.0, 0, 0.45)); cam.data.lens = 40
    light(sc, "AREA", (0, -0.3, 1.4), (0, 0, 0.5), 80, 1.2, 0.1)
    light(sc, "AREA", (-1.0, -1.2, 1.0), (0, 0, 0.5), 50, 0.6)
    render(sc, "moss_disp" if disp else "moss")
    cam.location = (0.05, -0.3, 0.55); look(cam, (0.0, 0, 0.5)); cam.data.lens = 45
    render(sc, ("moss_disp" if disp else "moss") + "_close")


def leaf():
    sc, cam = reset()
    import assets as A
    lf = M.get("plant_leaf")
    root = A.build("potted_fern")
    root.location = (-0.12, 0, 0)
    # a single big leaf with leaf_uv to show UV veins
    me = bpy.data.meshes.new("leaf"); bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("leaf_uv")
    N = 16; L = 0.22; W = 0.07; vs = []
    for i in range(N + 1):
        u = i / N; w = W * math.sin(math.pi * u ** 0.8) * 0.5
        vs.append((bm.verts.new((u * L, -w, 0.004 * math.sin(math.pi * u))), bm.verts.new((u * L, 0, 0.006 * math.sin(math.pi*u))),
                   bm.verts.new((u * L, w, 0.004 * math.sin(math.pi * u))), u))
    for a, c in zip(vs, vs[1:]):
        for j in range(2):
            f = bm.faces.new((a[j], c[j], c[j + 1], a[j + 1]))
            for lp in f.loops:
                vi = [x for x in (a, c) if lp.vert in x[:3]][0]
                lp[uvl].uv = (vi[3], vi.index(lp.vert) / 2)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new("leaf", me); sc.collection.objects.link(ob); me.materials.append(lf)
    ob.location = (0.08, -0.08, 0.012); ob.rotation_euler = (0, 0, math.radians(10))
    lf.node_tree.nodes["param:use_uv"].outputs[0].default_value = 1.0
    box("wall", 2, 0.02, 1.2, (0, 0.3, 0.6), M.get("wood_slat_oak"))
    box("shelf", 1.2, 0.3, 0.04, (0, 0.15, -0.02), M.get("metal_black"))
    cam.location = (0.0, -0.75, 0.32); look(cam, (0.0, 0.05, 0.2)); cam.data.lens = 50
    light(sc, "AREA", (0, -0.1, 1.0), (0, 0.05, 0.2), 30, 0.8, 0.1)
    light(sc, "AREA", (-0.6, -0.8, 0.6), (0, 0, 0.2), 25, 0.5)
    light(sc, "AREA", (0.3, 0.25, 0.45), (0.0, -0.1, 0.2), 15, 0.2, color=(1, .95, .85))  # back light
    render(sc, "leaf_fern")
    cam.location = (0.19, -0.3, 0.25); look(cam, (0.19, -0.06, 0.012)); cam.data.lens = 50
    render(sc, "leaf_close")


for a in args or ["quartz", "moss", "leaf"]:
    {"quartz": quartz, "moss": moss, "moss_disp": lambda: moss(True), "leaf": leaf}[a]()
