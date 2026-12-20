"""Context check: V4 furniture in a stand-in block room (1 m blocks), daylight through a window.
/opt/bvenv/bin/python tools/vignette.py [--res 960] [--spp 64] [--cam wide|table]"""
import sys, os, math, random
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import bpy, bmesh
from mathutils import Vector
import furniture as F, lighting as L, materials as M

a = sys.argv[1:]
res = int(a[a.index("--res") + 1]) if "--res" in a else 960
spp = int(a[a.index("--spp") + 1]) if "--spp" in a else 64
camn = a[a.index("--cam") + 1] if "--cam" in a else "wide"
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
L.setup_render(sc, resolution=(res, int(res * 0.75)), samples=spp, exposure=-0.6, white_balance_k=None)
sc.cycles.use_light_tree = True
try: sc.cycles.use_guiding = True
except Exception: pass

def limestone():
    m, t, b, out = M._new_material("vx_standin_limestone")
    co = t.texco().outputs["Object"]
    rnd = F._attr(t, "vx_rand")
    n, _ = t.noise(co, scale=8.0, detail=6.0, rough=0.6)
    pit = t.voronoi(co, scale=90.0, feature="F1")
    p = t.smooth(pit.outputs["Distance"], 0.0, 0.25)
    col = t.mixc(n, M.srgb("b9b1a2"), M.srgb("d6cfc0"))
    col = t.scalec(col, t.add(0.9, t.mul(rnd, 0.18)))
    M.P(b, Base_Color=col, Roughness=0.85)
    M.P(b, Normal=t.bump(t.add(t.mul(n, 0.002), t.mul(p, 0.0006))))
    return m

# stand-in blocks: floor of plank blocks, limestone walls with a 2x2 window, beam ceiling
vb = F.VB(1); wb = F.VB(2)
lime = limestone(); oak = F.vm("vx_oak")
X, Y, H = 6, 5, 4
for i in range(X):
    for j in range(Y):
        F._planks_x(vb, i, i + 1, j, j + 1, -0.12, 0.0, 6, oak)
def wall(i0, i1, j0, j1, k0, k1, skip=lambda i, j, k: False):
    for i in range(i0, i1):
        for j in range(j0, j1):
            for k in range(k0, k1):
                if not skip(i, j, k):
                    wb.plank(i + 0.002, i + 0.998, j + 0.002, j + 0.998, k - 1 + 0.002, k - 0.002, lime, gdir=0, jitter=0.2)
wall(-1, X + 1, Y, Y + 1, 1, H + 1)                                        # back
wall(-1, 0, 0, Y, 1, H + 1, skip=lambda i, j, k: 1 <= j <= 2 and 2 <= k <= 3)   # left, window
wall(-1, X + 1, -1, Y + 1, H + 1, H + 2)                                   # ceiling slab
vb.finish_wood("floor", None, bevel=0.002); wb.finish_wood("walls", None, bevel=0.005)
bm = F.VB(3)
for i in (1.5, 4.0):
    bm.plank(i - 0.125, i + 0.125, 0, Y, H - 0.25, H, F.vm("vx_oak_dark"), gdir=1)
bm.finish_wood("beams", None)
# window glass + frame
gm = F.MB()
gm.box2(-0.55, -0.53, 1.0, 3.0, 1.0, 3.0, M.get("glass_clear"))
for y in (1.0, 2.0, 2.96):
    gm.box2(-0.6, -0.48, y, y + 0.04, 1.0, 3.0, F.vm("vx_oak_dark"))
for z in (1.0, 2.0, 2.96):
    gm.box2(-0.6, -0.48, 1.0, 3.0, z, z + 0.04, F.vm("vx_oak_dark"))
wo = gm.finish("window", None, smooth=False)
wo.visible_shadow = False  # caustics are off: let the sun through the pane

B = F.build
B("block_rug", location=(2.8, 2.4, 0), w=2.0, l=3.0)
B("block_table", location=(2.8, 2.4, 0), rotation_z=math.pi / 2, w=2.0, d=1.0)
for k, (x, y, r) in enumerate([(2.15, 1.85, math.pi / 2), (2.15, 2.95, math.pi / 2), (3.45, 1.85, -math.pi / 2), (3.45, 2.95, -math.pi / 2)]):
    B("block_chair", location=(x, y, 0), rotation_z=r)
B("block_bookshelf", location=(1.0, Y - 0.19, 0), seed=6)
B("block_bookshelf", location=(2.0, Y - 0.19, 0), seed=11)
B("block_chest", location=(3.3, Y - 0.32, 0))
B("block_planter", location=(0.3, 0.45, 0))
B("block_planter", location=(4.45, Y - 0.5, 0), size=1.0, seed=3)
B("block_bench", location=(0.25, 2.0, 0), rotation_z=-math.pi / 2, w=1.75)
B("block_stool", location=(4.95, 3.0, 0), rotation_z=0.3)
B("block_workbench", location=(5.55, 3.2, 0), rotation_z=math.pi / 2, w=1.75)
B("block_bed", location=(5.45, 3.95, 0), rotation_z=math.pi / 2 + math.pi, w=1.0, l=2.0) if False else None

w = bpy.data.worlds.new("w"); sc.world = w
w.use_nodes = True
sky = w.node_tree.nodes.new("ShaderNodeTexSky")
try: sky.sky_type = "NISHITA"
except Exception: pass
w.node_tree.links.new(sky.outputs[0], w.node_tree.nodes["Background"].inputs[0])
w.node_tree.nodes["Background"].inputs[1].default_value = 0.25
sd = bpy.data.lights.new("sun", "SUN"); sd.energy = 6.0; sd.angle = math.radians(0.6)
if hasattr(sd, "temperature"): sd.use_temperature = True; sd.temperature = 5200
so = bpy.data.objects.new("sun", sd); sc.collection.objects.link(so)
d = Vector((1.0, 0.45, -0.5)).normalized()
so.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
try:
    sky.sun_direction = -d
except Exception: pass
# soft sky fill coming in the open front
fd = bpy.data.lights.new("fill", "AREA"); fd.energy = 160; fd.size = 5; fd.shape = "RECTANGLE"; fd.size_y = 3.5
if hasattr(fd, "temperature"): fd.use_temperature = True; fd.temperature = 7000
fo = bpy.data.objects.new("fill", fd); sc.collection.objects.link(fo)
fo.location = (3, -3.5, 2.2); fo.rotation_euler = (math.radians(80), 0, 0)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
if camn == "wide":
    cam.data.lens = 22; cam.location = (5.3, -1.6, 2.4); tgt = Vector((2.2, 3.4, 0.7))
else:
    cam.data.lens = 35; cam.location = (4.6, 0.2, 1.45); tgt = Vector((2.3, 3.9, 0.7))
cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
sc.render.filepath = os.path.join(HERE, "previews", f"vignette_{camn}.png")
L.auto_exposure(sc) if False else None
bpy.ops.render.render(write_still=True)
