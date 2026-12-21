"""Lookdev close-ups of the Q10 props. usage: python props_lookdev.py LIBDIR OUTDIR [names,...] [res] [spp]"""
import sys, os, math
LIB, OUT = sys.argv[1], sys.argv[2]
NAMES = sys.argv[3].split(",") if len(sys.argv) > 3 else ["all"]
RES = int(sys.argv[4]) if len(sys.argv) > 4 else 640
SPP = int(sys.argv[5]) if len(sys.argv) > 5 else 64
sys.path.insert(0, LIB)
import bpy
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
import assets as A, props_life as PL, materials as M
PL.install()
scn = bpy.context.scene
scn.render.engine = "CYCLES"; scn.cycles.device = "CPU"; scn.cycles.samples = SPP
scn.cycles.use_denoising = True; scn.cycles.use_guiding = True
scn.view_settings.view_transform = "AgX"
w = bpy.data.worlds.new("w"); scn.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.25, 0.22, 0.19, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.5

def plane(name, size, loc, rot, m):
    bpy.ops.mesh.primitive_plane_add(size=size, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name; o.data.materials.append(M.get(m)); return o

def light(loc, target, power, size=0.5, k=(1, 0.85, 0.7)):
    ld = bpy.data.lights.new("L", "AREA"); ld.energy = power; ld.size = size; ld.color = k
    o = bpy.data.objects.new("L", ld); scn.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

def cam(loc, target, lens=50, fstop=0):
    cd = bpy.data.cameras.new("C"); cd.lens = lens; cd.clip_start = 0.005
    if fstop: cd.dof.use_dof = True; cd.dof.aperture_fstop = fstop; cd.dof.focus_distance = (Vector(target) - Vector(loc)).length
    o = bpy.data.objects.new("C", cd); scn.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); scn.camera = o; return o

SHOTS = {  # name: (mount, build kwargs, cam loc, target, lens)
 "laptop_open": ("table", {}, (0.25, -0.42, 0.30), (0, 0.02, 0.08), 45),
 "laptop_keys": ("table", {}, (0.05, -0.18, 0.16), (0, 0.02, 0.0), 50),
 "water_glass": ("table", {}, (0.12, -0.22, 0.12), (0, 0, 0.05), 60),
 "bowl_spoon": ("table", {}, (0.12, -0.25, 0.20), (0, 0, 0.03), 55),
 "table_tent_sign": ("table", {}, (0.03, -0.32, 0.12), (0, 0, 0.07), 60),
 "outlet_plate": ("wall", {}, (0.06, -0.20, 0.08), (0.0, 0, 0.057), 60),
 "data_plate": ("wall", {}, (-0.05, -0.20, 0.07), (0.0, 0, 0.057), 60),
 "thermostat": ("wall", {}, (0.08, -0.25, 0.10), (0.0, 0, 0.06), 60),
 "rolling_suitcase": ("floor", {}, (0.9, -1.2, 0.75), (0, 0, 0.42), 45),
 "backpack": ("floor", {"lean_side_deg": 14.0, "cache": False}, (-0.55, -1.15, 0.65), (0.12, 0, 0.25), 40),
}
if NAMES == ["all"]:
    NAMES = list(SHOTS)
os.makedirs(OUT, exist_ok=True)
for nm in NAMES:
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    mount, kw, cl, tg, lens = SHOTS[nm]
    asset = {"laptop_keys": "laptop_open"}.get(nm, nm)
    if mount == "table":
        plane("top", 2, (0, 0, 0), (0, 0, 0), "wood_desk_walnut"); plane("wall", 2, (0, 0.25, 0), (math.pi / 2, 0, 0), "stone_tile_sculpted")
    elif mount == "wall":
        plane("wall", 2, (0, 0, 0), (math.pi / 2, 0, 0), "stone_tile_sculpted")
    else:
        plane("floor", 4, (0, 0, 0), (0, 0, 0), "carpet_grey")
    A.build(asset, location=(0, 0, 0), **kw)
    if nm == "backpack":
        bpy.context.view_layer.update()
        root = [o for o in bpy.data.objects if o.get("asset_name") == "backpack"][0]
        case = A.build("rolling_suitcase", location=(0.36, 0.02, 0), rotation_z=0.15)
        bpy.context.view_layer.update()
        shell = [o for o in case.children_recursive if o.name.startswith("case.shell")][0]
        print("settle", PL.settle_backpack(root, colliders=[shell], frames=46, pressure=1.0, verbose=True))
    if nm == "laptop_open":
        PL.charger_cable([o for o in bpy.data.objects if o.get("asset_name") == "laptop_open"][0], (0.24, 0.08), 0.0,
                         (-1, 1, -1, 1, 0.0), (-0.16, 0.16, -0.115, 0.115, 0.012), length=0.34, side_entry=(1, 0.3))
    s = max(1.0, (Vector(cl) - Vector(tg)).length)
    light((-0.6 * s, -0.5 * s, 1.2 * s), tg, 60 * s * s, 0.8 * s)
    light((0.8 * s, -0.9 * s, 0.6 * s), tg, 25 * s * s, 1.2 * s, (0.9, 0.9, 1.0))
    cam(cl, tg, lens)
    scn.render.resolution_x = RES; scn.render.resolution_y = int(RES * 0.75)
    scn.render.filepath = os.path.join(OUT, f"ld_{nm}.png")
    bpy.ops.render.render(write_still=True)
    print("done", nm, flush=True)
