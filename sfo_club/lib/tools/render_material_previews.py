"""Render a preview of every material in materials.py (Cycles CPU) -> lib/previews/mat_<name>.png
usage: /opt/bvenv/bin/python render_material_previews.py [name ...] [--res 360] [--samples 32]
"""
import sys, os, time, math, json
LIB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, LIB)
import bpy
import materials as M

args = [a for a in sys.argv[1:]]
res = 360; samples = 32; extra = False
if "--res" in args:
    i = args.index("--res"); res = int(args[i + 1]); del args[i:i + 2]
if "--samples" in args:
    i = args.index("--samples"); samples = int(args[i + 1]); del args[i:i + 2]
if "--extra" in args:
    args.remove("--extra"); extra = True
names = args or M.NAMES
OUT = os.path.join(LIB, "previews")
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = samples
sc.cycles.use_denoising = True
try:
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
except Exception:
    pass
sc.render.threads_mode = "FIXED"; sc.render.threads = 3
sc.render.resolution_x = res; sc.render.resolution_y = int(res * 0.8)
sc.render.film_transparent = False
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Base Contrast" if "AgX - Base Contrast" in [l for l in ["AgX - Base Contrast"]] else "None"
sc.cycles.max_bounces = 6
sc.view_settings.exposure = -0.4

world = bpy.data.worlds.new("w"); sc.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]; bg.inputs[0].default_value = (1.0, 0.85, 0.68, 1); bg.inputs[1].default_value = 0.25

WARM = (1.0, 0.87, 0.74)


def add_light(name, typ, loc, rot, energy, size=0.5, size_y=None, color=WARM):
    ld = bpy.data.lights.new(name, typ)
    ld.energy = energy; ld.color = color
    if typ == "AREA":
        ld.shape = "RECTANGLE"; ld.size = size; ld.size_y = size_y or size
    if typ == "SPOT":
        ld.spot_size = math.radians(70); ld.shadow_soft_size = 0.05
    ob = bpy.data.objects.new(name, ld); ob.location = loc; ob.rotation_euler = rot
    sc.collection.objects.link(ob)
    return ob


def mesh_plane(name, sx, sy, loc, rot, subdiv=0):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rot)
    ob = bpy.context.active_object; ob.name = name
    ob.scale = (sx, sy, 1); bpy.ops.object.transform_apply(scale=True)
    return ob


cam_d = bpy.data.cameras.new("cam"); cam_d.lens = 50
cam = bpy.data.objects.new("cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam


def look_at(ob, target):
    from mathutils import Vector
    d = Vector(target) - ob.location
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


neutral = bpy.data.materials.new("neutral"); neutral.use_nodes = True
neutral.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.25, 0.24, 0.23, 1)
neutral.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.7

FLOORS = {"lvp_floor_oak", "carpet_grey", "acoustic_ceiling"}
FLAT = {"print_tree_ring"}
GLASS = {"glass_clear", "glass_frosted"}


def clear_scene():
    for ob in list(sc.objects):
        if ob.type in ("MESH",) or ob.name.startswith("L_"):
            bpy.data.objects.remove(ob, do_unlink=True)


def setup(name):
    clear_scene()
    mat = M.get(name)
    cam_d.lens = 50
    from mathutils import Vector
    if name in FLOORS:
        p = mesh_plane("sample", 1.6, 1.6, (0, 0, 0), (0, 0, 0))
        p.data.materials.append(mat)
        s = None
        if name != "acoustic_ceiling":
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.12, location=(0.25, -0.1, 0.12), segments=48, ring_count=24)
            s = bpy.context.active_object; bpy.ops.object.shade_smooth(); s.data.materials.append(neutral)
        cam.location = (0, -1.15, 0.85); look_at(cam, (0, 0.05, 0))
        add_light("L_key", "AREA", (-0.6, 0.6, 1.2), (math.radians(35), math.radians(-25), 0), 120, 0.8)
        add_light("L_fill", "AREA", (0.8, -0.8, 1.0), (math.radians(-45), math.radians(35), 0), 30, 1.0)
        return
    if name in FLAT:
        p = mesh_plane("sample", 0.6, 0.6, (0, 0, 0.4), (math.radians(90), 0, 0))
        # Generated coords span the object's bbox; plane in XZ
        p.data.materials.append(mat)
        cam.location = (0, -1.25, 0.4); look_at(cam, (0, 0, 0.4)); cam_d.lens = 45
        add_light("L_key", "AREA", (0.3, -0.8, 1.0), (math.radians(45), 0, 0), 60, 0.8)
        return
    cam_d.lens = 50
    # wall panel + sphere + floor
    back = mesh_plane("sample", 0.9, 0.9, (0, 0.05, 0.45), (math.radians(90), 0, 0))
    floor = mesh_plane("floor", 3, 3, (0, 0, 0), (0, 0, 0)); floor.data.materials.append(neutral)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.16, location=(0.12, -0.3, 0.16), segments=64, ring_count=32)
    s = bpy.context.active_object; bpy.ops.object.shade_smooth()
    s.data.materials.append(mat)
    if name in GLASS:
        back.data.materials.append(M.get("stone_tile_sculpted"))
        g = mesh_plane("glass", 0.5, 0.6, (-0.12, -0.25, 0.3), (math.radians(90), 0, math.radians(10)))
        sol = g.modifiers.new("s", "SOLIDIFY"); sol.thickness = 0.01
        g.data.materials.append(mat)
    elif name == "led_warm_emission":
        back.data.materials.append(M.get("drywall_white"))
        st = mesh_plane("strip", 0.8, 0.012, (0, 0.0, 0.7), (math.radians(90), 0, 0)); st.data.materials.append(mat)
        s.data.materials[0] = M.get("drywall_white")
    else:
        back.data.materials.append(mat)
    cam.location = (0, -1.75, 0.55); look_at(cam, (0, 0, 0.4))
    # cove-like grazing warm light from above + soft front fill
    add_light("L_cove", "AREA", (0, -0.12, 1.05), (0, 0, 0), 50, 1.2, 0.1)
    add_light("L_key", "AREA", (-0.9, -1.0, 1.2), (math.radians(55), 0, math.radians(-40)), 60, 0.6)


times = {}
tpath = os.path.join(OUT, "render_times.json")
if os.path.exists(tpath):
    times = json.load(open(tpath))
for n in names:
    setup(n)
    sc.render.filepath = os.path.join(OUT, f"mat_{n}.png")
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    times[n] = round(time.time() - t0, 1)
    print(f"RENDERED {n} {times[n]}s", flush=True)
json.dump(times, open(tpath, "w"), indent=1)
