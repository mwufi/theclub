"""Preview renders for M8 (neon loops + bar soffit) in a minimal bar context.
usage: python render_m8.py <view|all> [res_x] [samples] [--off]
views: hero (IMG_4991-like), context (IMG_4989-like), macro (ferrules + plumes), side (IMG_4992-like)"""
import sys, os, math, time
HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.environ.get("SFO_LIB", "/home/claude/m8/lib")
sys.path[:0] = [os.path.dirname(HERE), LIB]
import bpy
from mathutils import Vector
args = [a for a in sys.argv[sys.argv.index("--") + 1:]] if "--" in sys.argv else sys.argv[1:]
view = args[0] if args else "hero"
resx = int(args[1]) if len(args) > 1 else 1200
spp = int(args[2]) if len(args) > 2 else 128
lit = "--off" not in args
OUT = os.environ.get("M8_OUT", "/home/claude/m8/out")

bpy.ops.wm.read_factory_settings(use_empty=True)
import main_neon_loops as NL
import lighting_physical as LP

sc = bpy.context.scene
L, D = NL.SOFFIT["length"], NL.SOFFIT["depth"]
zc = NL.SOFFIT["z_under"] + NL.SOFFIT["fascia_h"] + 0.16
t = time.time()
root = NL.build(seed=8, lit=lit)
print("build %.1fs" % (time.time() - t), "loops", root["sfo_total_lumens"])


def box(name, x0, x1, y0, y1, z0, z1, mat):
    import bmesh
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = x0 + (v.co.x + 0.5) * (x1 - x0)
        v.co.y = y0 + (v.co.y + 0.5) * (y1 - y0)
        v.co.z = z0 + (v.co.z + 0.5) * (z1 - z0)
    bm.to_mesh(me)
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    return ob


M = NL.mat_matte
green = M("ctx_green_tile", (0.035, 0.07, 0.055), 0.35)
floor = M("ctx_floor", (0.06, 0.06, 0.065), 0.45)
white = M("ctx_ceiling", (0.78, 0.76, 0.72), 0.9)
plaster = M("ctx_plaster", (0.7, 0.68, 0.64), 0.85)
stone = M("ctx_bar_top", (0.015, 0.015, 0.016), 0.15)
hexf = M("ctx_bar_front", (0.35, 0.35, 0.36), 0.5)
shelf = NL.mat_fascia()
mirror = M("ctx_antique_mirror", (0.08, 0.1, 0.07), 0.12)
books = M("ctx_books", (0.25, 0.12, 0.08), 0.7)
coffer = NL._cct_rgb(2300)

box("floor", -4, L + 4, -0.2, 20, -0.05, 0.0, floor)
box("ceiling", -4, L + 4, -0.2, 20, zc, zc + 0.05, white)
box("back_wall", -4, L + 4, -0.25, 0.0, 0, zc, green)
box("end_wall", -0.6, -0.0, 0.0, 3.2, 0, zc, green)
box("end_pier", -0.2, 0.0, 3.2, 4.0, 0, zc, plaster)
# back bar: shelves + antique mirror + books, bar die + top
box("bb_mirror", 0.4, L - 0.4, 0.0, 0.02, 1.0, 2.6, mirror)
for z in (1.05, 1.45, 1.85, 2.25):
    box("bb_shelf_%.2f" % z, 0.4, L - 0.4, 0.02, 0.34, z, z + 0.035, shelf)
import random
rr = random.Random(3)
x = 0.5
while x < L - 0.6:
    if rr.random() < 0.55:
        w = rr.uniform(0.3, 0.9)
        h = rr.uniform(0.18, 0.28)
        z = rr.choice((1.085, 1.485, 1.885, 2.285))
        bm_ = M("ctx_book_%d" % rr.randrange(6), (rr.uniform(.05, .35), rr.uniform(.05, .2), rr.uniform(.04, .15)), .6)
        box("books", x, x + w, 0.05, 0.27, z, z + h, bm_)
        x += w + rr.uniform(0.2, 0.8)
    else:
        x += 0.5
box("bb_counter", 0.4, L - 0.4, 0.0, 0.62, 0.0, 0.95, M("ctx_dark_wood", (0.05, 0.03, 0.02), 0.5))
box("bar_die", 0.6, L - 0.3, 1.35, 1.95, 0.0, 1.03, hexf)
box("bar_top", 0.55, L - 0.25, 1.3, 2.05, 1.03, 1.07, stone)
# coffered-ceiling glow beyond the soffit (stand-in for M2): a warm emissive panel field
em = bpy.data.materials.new("ctx_coffer_glow")
em.use_nodes = True
nt = em.node_tree
bs = nt.nodes["Principled BSDF"]
bs.inputs["Base Color"].default_value = (0.45, 0.2, 0.08, 1)
bs.inputs["Emission Color"].default_value = (*coffer[0], 1)
bs.inputs["Emission Strength"].default_value = 0.30
box("coffer_field", -4, L + 4, D + 1.2, 20, zc - 0.25, zc - 0.2, em)
# white-ceiling downlights in the strip between soffit and coffers (IMG_4991)
for i in range(6):
    xx = 1.0 + i * 2.2
    li = bpy.data.lights.new("dl", "SPOT")
    li.energy = 900 / LP.EFFICACY
    li.spot_size = math.radians(70)
    li.spot_blend = 0.6
    li.shadow_soft_size = 0.03
    li.color = LP._rgb_max1(LP.cct_rgb(3000))[0]
    o = bpy.data.objects.new("dl", li)
    o.location = (xx, D + 0.8, zc - 0.01)
    sc.collection.objects.link(o)
# daylight from the window end (far +x)
w = bpy.data.lights.new("window", "AREA")
w.shape = "RECTANGLE"; w.size = 6; w.size_y = 2.6; w.energy = 900; w.color = (0.85, 0.92, 1.0)
o = bpy.data.objects.new("window", w); o.location = (L + 3.5, 6, 1.6); o.rotation_euler = (0, math.radians(-90), 0)
sc.collection.objects.link(o)
# room bounce stand-in: a dim warm sheet behind the camera side (the lounge, coffers and people)
fl = bpy.data.lights.new("room_fill", "AREA"); fl.shape = "RECTANGLE"; fl.size = L; fl.size_y = 2.0
fl.energy = 160; fl.color = LP._rgb_max1(LP.cct_rgb(2600))[0]
o = bpy.data.objects.new("room_fill", fl); o.location = (L / 2, 7.5, 1.6); o.rotation_euler = (math.radians(-90), 0, 0)
o.visible_glossy = False  # fill is diffuse bounce only, not a mirror-visible panel
sc.collection.objects.link(o)
LP.physical_world(0.02) if hasattr(LP, "physical_world") else None

cams = {
    # name: (location, target, lens_mm)
    "hero": ((2.7, 4.3, 1.40), (0.55, 1.1, 2.40), 26),
    "context": ((L * 0.5, 13.0, 1.2), (L * 0.5, 0.0, 2.3), 24),
    "macro": ((2.1, 2.9, 1.95), (1.7, 1.2, 2.72), 40),
    "side": ((L + 1.5, 4.2, 1.5), (L * 0.45, 1.3, 2.35), 26),
}
setup = LP.setup_render_physical(sc, dict(samples=spp, threshold=0.02, min_samples=16, training=64),
                                 resolution=(resx, int(resx * 3 / 4)))
LP.apply_photo_calibration(sc, exposure=float(os.environ.get("M8_EXPOSURE", "1.2")),
                           white_balance_k=float(os.environ.get("M8_WB", "3300")), tint=-4.0)
if os.environ.get("M8_BLOOM", "1") == "1":
    # phone-lens veil around the over-exposed tubes (post effect only, no light added to the scene)
    ng = bpy.data.node_groups.new("m8_comp", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = ng.nodes.new("CompositorNodeRLayers")
    gl = ng.nodes.new("CompositorNodeGlare")
    try:
        gl.inputs["Type"].default_value = "Bloom"
    except Exception:
        pass
    gl.inputs["Threshold"].default_value = 1.5
    gl.inputs["Strength"].default_value = 0.35
    gl.inputs["Size"].default_value = 0.6
    go = ng.nodes.new("NodeGroupOutput")
    ng.links.new(rl.outputs["Image"], gl.inputs["Image"])
    ng.links.new(gl.outputs[0], go.inputs[0])
    sc.compositing_node_group = ng
# detail: one ferrule pair close up, from below and in front
hw = bpy.data.objects.get("m8_loop.06.hardware")
if hw:
    import numpy as _np
    vv = _np.array([hw.matrix_world @ v.co for v in hw.data.vertices])
    zu = NL.SOFFIT["z_under"]
    sel = vv[(vv[:, 2] < zu - 0.03) & (vv[:, 2] > zu - 0.2)]
    c = sel.mean(axis=0)
    cams["detail"] = ((c[0] + 0.25, c[1] + 0.75, c[2] - 0.42), (c[0], c[1], c[2] - 0.05), 55)
views = list(cams) if view == "all" else view.split(",")
for v in views:
    loc, tgt, lens = cams[v]
    cd = bpy.data.cameras.new(v)
    co = bpy.data.objects.new("cam_" + v, cd)
    sc.collection.objects.link(co)
    co.location = loc
    d = Vector(tgt) - Vector(loc)
    co.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cd.sensor_width = 34.6
    cd.lens = lens
    sc.camera = co
    sc.render.filepath = os.path.join(OUT, "render_%s%s.png" % (v, "" if lit else "_off"))
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print("rendered", v, "%.0fs" % (time.time() - t))
if os.environ.get("M8_SAVE"):
    bpy.ops.wm.save_as_mainfile(filepath=os.environ["M8_SAVE"])
