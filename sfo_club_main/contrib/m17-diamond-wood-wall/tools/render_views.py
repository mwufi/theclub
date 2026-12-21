"""Render M17 previews. usage: python render_views.py <view> [res_x] [samples] [exposure]
views: context (IMG_4978-like), hero (pocket close-up), elev (front elevation, ortho), macro"""
import sys, math, time
sys.path[:0] = ["/home/claude/m17", "/home/claude/m17/lib"]
import bpy
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
import materials as M
import lighting_physical as LP
import main_diamond_wood_wall as DW

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
view = argv[0] if argv else "context"
resx = int(argv[1]) if len(argv) > 1 else 1200
spp = int(argv[2]) if len(argv) > 2 else 128
expo = float(argv[3]) if len(argv) > 3 else None
sc = bpy.context.scene
root = DW.build(seed=17, ceiling=False)
# floor + room context (simple): floor plane, white marble ledge with a low dark trough in front of the wall
def box(name, x0, x1, y0, y1, z0, z1, mat):
    import bmesh
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = x0 + (v.co.x + 0.5) * (x1 - x0); v.co.y = y0 + (v.co.y + 0.5) * (y1 - y0); v.co.z = z0 + (v.co.z + 0.5) * (z1 - z0)
    bm.to_mesh(me); bm.free(); me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob); return ob
floor = box("floor", -6, 16, -8, 3, -0.05, 0.0, DW._flat("floor_grey", "5a5650", 0.5, 0.0))
L = root["developed_length"]
cz = 3.05
ceil = box("ceiling", -6, 16, -1.2, 9, cz, cz + 0.05, M.get("drywall_white"))
LP.physical_world(strength=0.0) if hasattr(LP, "physical_world") else None
w = bpy.data.worlds.get("SFO_World_Physical") or bpy.data.worlds.new("w")
sc.world = w
w.use_nodes = True
bg = w.node_tree.nodes.get("Background")
if bg: bg.inputs[0].default_value = (0.9, 0.85, 0.8, 1); bg.inputs[1].default_value = 0.02
# a dim warm room fill (the rest of the room, oval cove etc.)
ld = bpy.data.lights.new("fill", "AREA"); ld.size = 4; ld.energy = 40; ld.color = LP.cct_rgb(2700) if False else (1.0, 0.75, 0.5)
fo = bpy.data.objects.new("fill", ld); sc.collection.objects.link(fo); fo.location = (L / 2, 3.5, 2.9)
fo.rotation_euler = (0, 0, 0)

cam = bpy.data.cameras.new("cam"); co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
def look(loc, tgt, lens):
    co.location = loc
    d = Vector(tgt) - Vector(loc)
    co.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam.lens = lens
    cam.sensor_width = 34.6
resy = int(resx * 0.75)
if view == "context":
    # IMG_4978: seated on the banquette, wall receding to the left, looking up along it
    look((L * 0.86, 2.7, 1.2), (L * 0.42, 0.2, 2.25), 24.0)
elif view == "hero":
    look((L * 0.62 + 0.5, 0.95, 2.35), (L * 0.62 - 0.1, 0.0, 2.6), 50.0)
elif view == "macro":
    look((L * 0.62 + 0.15, 0.40, 2.25), (L * 0.62 - 0.05, 0.0, 2.38), 60.0)
elif view == "elev":
    look((L / 2, 12.0, 1.6), (L / 2, 0.0, 1.6), 50.0)
    cam.type = "ORTHO"; cam.ortho_scale = L + 0.4; resy = int(resx * 3.3 / (L + 0.4))
    fo.data.energy = 600
LP.setup_render_physical(sc, dict(samples=spp, threshold=0.02, min_samples=16, training=64), resolution=(resx, resy))
if view != "elev":
    LP.physical_camera(co, focus="auto")
vs = sc.view_settings
vs.use_white_balance = True
vs.white_balance_temperature = 4300.0
vs.white_balance_tint = -14.0
vs.exposure = expo if expo is not None else 1.0
sc.render.image_settings.file_format = "PNG"
sc.render.filepath = f"/home/claude/m17/out/render_{view}.png"
t = time.time()
bpy.ops.render.render(write_still=True)
print("render s", time.time() - t)
