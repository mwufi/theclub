"""Stone tile look-dev: close-up oblique (like IMG_4966) + room-scale wall with cove grazing light.
usage: /opt/bvenv/bin/python stone_test.py [material_name] -> previews/test_<name>_close.png / _room.png"""
import sys, os, math, time
LIB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, LIB)
import bpy
from mathutils import Vector
import materials as M

name = sys.argv[1] if len(sys.argv) > 1 else "stone_tile_sculpted"
res = int(sys.argv[2]) if len(sys.argv) > 2 else 520
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 32
sc.cycles.use_denoising = True; sc.render.threads_mode = "FIXED"; sc.render.threads = 3
sc.view_settings.view_transform = "AgX"
world = bpy.data.worlds.new("w"); sc.world = world
world.node_tree.nodes["Background"].inputs[0].default_value = (1, .85, .68, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.15

bpy.ops.mesh.primitive_plane_add(size=1, location=(3.2, 4.8, 1.3), rotation=(math.radians(90), 0, 0))
wall = bpy.context.active_object; wall.scale = (6.4, 2.6, 1); bpy.ops.object.transform_apply(location=True, scale=True, rotation=True)
wall.data.materials.append(M.get(name))
bpy.ops.mesh.primitive_plane_add(size=12, location=(3.2, 2, 0)); bpy.context.active_object.data.materials.append(M.get("lvp_floor_oak"))
# cove strip light along top of wall + downlights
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


out = os.path.join(LIB, "previews")
TAGS = sys.argv[3].split(",") if len(sys.argv) > 3 else None
for tag, loc, tgt, lens, rx, ry in (("macro", (2.55, 4.35, 1.5), (2.95, 4.8, 1.45), 35, res, int(res * .75)),
                                     ("close", (2.2, 4.25, 1.75), (2.9, 4.8, 1.55), 30, res, int(res * .75)),
                                     ("room", (3.2, 0.3, 1.5), (3.2, 4.8, 1.3), 24, res, int(res * .62))):
    if TAGS and tag not in TAGS: continue
    look(loc, tgt, lens); sc.render.resolution_x = rx; sc.render.resolution_y = ry
    sc.render.filepath = os.path.join(out, f"test_{name}_{tag}.png")
    t0 = time.time(); bpy.ops.render.render(write_still=True); print(tag, round(time.time() - t0, 1), "s")
