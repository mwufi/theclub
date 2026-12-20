"""Wood look-dev scenes framed like the reference photos (P2 woods v2).
usage: /opt/bvenv/bin/python wood_lookdev.py OUTDIR [scene ...] [--res 520] [--samples 32]
scenes: floor (lvp_floor_oak + black curved bench, like IMG_4964), slats (wood_slat_oak geometry slats on black,
like IMG_4972), lattice (wood_lattice_teak members over stone, like IMG_4965), credenza (wood_cabinet_oak box +
quartz top, like video stills), desk (wood_desk_walnut top + front)
"""
import sys, os, math
LIB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, LIB)
import bpy, bmesh
from mathutils import Vector, Matrix
import materials as M

args = sys.argv[1:]
res, samples = 520, 32
if "--res" in args:
    i = args.index("--res"); res = int(args[i + 1]); del args[i:i + 2]
if "--samples" in args:
    i = args.index("--samples"); samples = int(args[i + 1]); del args[i:i + 2]
OUT = args[0]; scenes = args[1:] or ["floor", "slats", "lattice", "credenza", "desk"]
os.makedirs(OUT, exist_ok=True)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.threads_mode = "FIXED"; sc.render.threads = 3
    sc.view_settings.view_transform = "AgX"; sc.view_settings.exposure = -1.0
    sc.cycles.max_bounces = 6
    w = bpy.data.worlds.new("w"); sc.world = w
    w.node_tree.nodes["Background"].inputs[0].default_value = (1.0, 0.9, 0.78, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.35
    cd = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam); sc.camera = cam
    return sc, cam


def box(name, size, loc, mat, rot=(0, 0, 0)):
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); ob.location = loc; ob.rotation_euler = rot
    bpy.context.scene.collection.objects.link(ob); me.materials.append(mat)
    return ob


def light(name, typ, loc, energy, rot=(0, 0, 0), size=0.5, size_y=None, color=(1.0, 0.84, 0.66)):
    ld = bpy.data.lights.new(name, typ); ld.energy = energy; ld.color = color
    if typ == "AREA":
        ld.shape = "RECTANGLE"; ld.size = size; ld.size_y = size_y or size
    ob = bpy.data.objects.new(name, ld); ob.location = loc; ob.rotation_euler = rot
    bpy.context.scene.collection.objects.link(ob)
    return ob


def aim(cam, loc, target, lens=26):
    cam.location = loc; cam.data.lens = lens
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def scene_floor(sc, cam):
    sc.render.resolution_x, sc.render.resolution_y = res, int(res * 0.9)
    box("floor", (6, 6, 0.01), (0, 0, -0.005), M.get("lvp_floor_oak"))
    # dark curved bench (cylinder segment)
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=2.2, depth=0.45, location=(3.2, 0.6, 0.225))
    b = bpy.context.active_object; b.data.materials.append(M.get("leather_black"))
    aim(cam, (-0.8, -2.6, 1.55), (0.6, 0.6, 0.0), lens=26)
    light("cove", "AREA", (0, 1.0, 2.7), 900, size=4, size_y=3)
    light("down", "SPOT", (0.2, -0.5, 2.7), 300)


def scene_slats(sc, cam):
    import architecture as A
    sc.render.resolution_x, sc.render.resolution_y = int(res * 0.62), res
    box("floor", (6, 6, 0.01), (0, 0, -0.005), M.get("lvp_floor_oak"))
    path = A.arc_points((0.0, -1.6), (0.0, 1.6), sagitta=0.45, bulge="left")
    A.slat_wall(path, 2.6, joint_z=1.10)
    aim(cam, (-2.0, -1.6, 1.3), (0.2, 0.3, 1.2), lens=30)
    light("cove", "AREA", (-0.4, 0, 2.65), 260, size=0.2, size_y=3.4)
    light("fill", "AREA", (-2.5, -1.0, 1.4), 120, rot=(0, math.radians(-80), 0), size=1.5)


def scene_lattice(sc, cam):
    import architecture as A
    sc.render.resolution_x, sc.render.resolution_y = res, res
    A.tiled_wall((0.0, -1.6), (0.0, 1.6), 2.65)
    A.lattice_wall((0.0, -1.6), (0.0, 1.6), 0.10, 2.65, seed=29, moss_fill_ratio=0.45)
    aim(cam, (-1.6, -1.7, 1.5), (0.0, 0.2, 1.3), lens=30)
    light("cove", "AREA", (-0.3, 0, 2.65), 300, size=0.2, size_y=3.4)
    light("fill", "AREA", (-2.5, -1.0, 1.6), 140, rot=(0, math.radians(-80), 0), size=1.5)


def scene_credenza(sc, cam):
    sc.render.resolution_x, sc.render.resolution_y = res, int(res * 0.75)
    box("floor", (4, 4, 0.01), (0, 0, -0.005), M.get("lvp_floor_oak"))
    oak = M.get("wood_cabinet_oak")
    box("carc_l", (0.02, 0.6, 0.86), (-0.69, 0, 0.47), oak)
    box("carc_r", (0.02, 0.6, 0.86), (0.69, 0, 0.47), oak)
    box("mid", (0.02, 0.6, 0.86), (0.0, 0, 0.47), oak)
    for z in (0.35, 0.62):
        box(f"shelf{z}", (0.68, 0.58, 0.02), (-0.35, 0, z), oak)
    box("door", (0.68, 0.02, 0.8), (0.35, -0.3, 0.48), oak)
    box("back", (1.4, 0.02, 0.86), (0, 0.3, 0.47), oak)
    box("kick", (1.4, 0.55, 0.08), (0, 0.02, 0.04), M.get("metal_black"))
    box("top", (1.42, 0.62, 0.03), (0, 0, 0.915), M.get("quartz_white"))
    aim(cam, (-0.9, -2.0, 1.35), (0.0, 0.0, 0.5), lens=32)
    light("key", "AREA", (0, -0.6, 2.6), 400, size=2)
    light("fill", "AREA", (-1.5, -2.0, 1.3), 100, rot=(math.radians(75), 0, math.radians(-35)), size=1.2)


def scene_desk(sc, cam):
    sc.render.resolution_x, sc.render.resolution_y = res, int(res * 0.75)
    w = M.get("wood_desk_walnut")
    box("top", (1.5, 0.62, 0.03), (0, 0, 0.725), w)
    box("apron", (1.5, 0.02, 0.12), (0, -0.30, 0.65), w)
    box("leg_l", (0.03, 0.6, 0.71), (-0.73, 0, 0.355), w)
    box("leg_r", (0.03, 0.6, 0.71), (0.73, 0, 0.355), w)
    box("floor", (4, 4, 0.01), (0, 0, -0.005), M.get("carpet_grey"))
    aim(cam, (-0.7, -1.5, 1.45), (0.1, 0.1, 0.6), lens=30)
    light("key", "AREA", (0, -0.4, 2.6), 400, size=2)
    light("fill", "AREA", (-1.5, -2.0, 1.3), 100, rot=(math.radians(75), 0, math.radians(-35)), size=1.2)


for name in scenes:
    sc, cam = reset()
    globals()["scene_" + name](sc, cam)
    sc.render.filepath = os.path.join(OUT, f"lookdev_{name}.png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", name)
