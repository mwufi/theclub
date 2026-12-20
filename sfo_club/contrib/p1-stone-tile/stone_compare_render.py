"""render stone look-dev with a given materials module file. usage: python stone_cmp.py <materials.py> <outprefix> [res] [tags] [disp]"""
import sys, os, math, time, importlib.util
import bpy
from mathutils import Vector
mp, outp = sys.argv[1], sys.argv[2]
res = int(sys.argv[3]) if len(sys.argv) > 3 else 520
TAGS = sys.argv[4].split(",") if len(sys.argv) > 4 else ["macro", "close", "room"]
DISP = len(sys.argv) > 5 and sys.argv[5] == "disp"
sys.path.insert(0, "/home/claude/lib")
spec = importlib.util.spec_from_file_location("materials", mp); M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 32
sc.cycles.use_denoising = True; sc.render.threads_mode = "FIXED"; sc.render.threads = 4
sc.view_settings.view_transform = "AgX"
world = bpy.data.worlds.new("w"); sc.world = world; world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (1, .85, .68, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.15
bpy.ops.mesh.primitive_plane_add(size=1, location=(3.2, 4.8, 1.3), rotation=(math.radians(90), 0, 0))
wall = bpy.context.active_object; wall.scale = (6.4, 2.6, 1); bpy.ops.object.transform_apply(location=True, scale=True, rotation=True)
wall.data.materials.append(M.get("stone_tile_sculpted"))
if os.environ.get("DEBUG"):
    mt = wall.data.materials[0].node_tree; gn = mt.nodes["Stone Tile (params)"]
    em = mt.nodes.new("ShaderNodeEmission"); mt.links.new(gn.outputs[os.environ["DEBUG"]], em.inputs[0])
    mt.links.new(em.outputs[0], mt.nodes["Material Output"].inputs["Surface"])
if DISP: M.stone_tile_true_displacement(wall, pixel_size=1.0)
bpy.ops.mesh.primitive_plane_add(size=12, location=(3.2, 2, 0)); bpy.context.active_object.data.materials.append(M.get("lvp_floor_oak"))
ld = bpy.data.lights.new("cove", "AREA"); ld.shape = "RECTANGLE"; ld.size = 6.4; ld.size_y = 0.06
ld.energy = 350; ld.color = (1, .87, .72)
ob = bpy.data.objects.new("cove", ld); ob.location = (3.2, 4.45, 2.62); ob.rotation_euler = (math.radians(-20), 0, 0)
sc.collection.objects.link(ob)
for x in (1.5, 4.5):
    sd = bpy.data.lights.new("dl", "SPOT"); sd.energy = 120; sd.spot_size = math.radians(90); sd.color = (1, .9, .8); sd.shadow_soft_size = 0.05
    so = bpy.data.objects.new("dl", sd); so.location = (x, 3.3, 2.9); sc.collection.objects.link(so)
cd = bpy.data.cameras.new("c"); cam = bpy.data.objects.new("c", cd); sc.collection.objects.link(cam); sc.camera = cam
def look(loc, tgt, lens):
    cam.location = loc; cd.lens = lens
    cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
for tag, loc, tgt, lens, rx, ry in (("macro", (2.55, 4.35, 1.5), (2.95, 4.8, 1.45), 35, res, int(res * .75)),
                                     ("close", (2.2, 4.25, 1.75), (2.9, 4.8, 1.55), 30, res, int(res * .75)),
                                     ("front", (2.9, 4.45, 1.5), (2.9, 4.8, 1.5), 35, res, int(res * .75)),
                                     ("room", (3.2, 0.3, 1.5), (3.2, 4.8, 1.3), 24, res, int(res * .62))):
    if tag not in TAGS: continue
    look(loc, tgt, lens); sc.render.resolution_x = rx; sc.render.resolution_y = ry
    sc.render.filepath = f"{outp}_{tag}.png"
    t0 = time.time(); bpy.ops.render.render(write_still=True); print(tag, round(time.time() - t0, 1), "s")
