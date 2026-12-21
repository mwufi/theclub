"""Look-dev / preview renders for M16. Usage:
/opt/bvenv/bin/python tools/render_m16.py <view> <out.png> [res_x] [samples] [seed] [frame]
views: hero, fire, rim, full, context"""
import sys, os, math
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.environ.get("SFO_LIB", "/home/claude/sfo_club/lib"))
import bpy
from mathutils import Vector
import main_hanging_fireplace as HF

view, out = sys.argv[1], sys.argv[2]
res = int(sys.argv[3]) if len(sys.argv) > 3 else 640
spp = int(sys.argv[4]) if len(sys.argv) > 4 else 64
seed = int(sys.argv[5]) if len(sys.argv) > 5 else 0
frame = int(sys.argv[6]) if len(sys.argv) > 6 else 1

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.frame_set(frame)
coll = sc.collection

def mat(name, col, rough=0.6, emit=None, es=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = es
    return m

def box(name, c, s, m):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c)
    o = bpy.context.active_object; o.name = name; o.scale = s
    bpy.ops.object.transform_apply(scale=True); o.data.materials.append(m); return o

def cam(loc, look, lens=35, sx=1.0):
    c = bpy.data.cameras.new("cam"); c.lens = lens; c.sensor_width = 36
    o = bpy.data.objects.new("cam", c); coll.objects.link(o)
    o.location = loc
    d = Vector(look) - Vector(loc)
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    sc.camera = o
    return o

root = HF.build_hanging_fireplace((0, 0, 0), 0.0, coll, seed=seed)
CEIL = HF.DEFAULTS["ceiling_z"]

# simple nook: tile floor, cove ceiling disc with LED edge, planked back wall, banquette blocks, window glow
try:
    import materials as M
    floor_m = M.get("drywall_white"); floor_m = None
except Exception:
    M = None
fm = mat("floor", (0.16, 0.16, 0.16), 0.45)
box("floor", (0, 0, -0.05), (14, 14, 0.1), fm)
cm = mat("ceil", (0.8, 0.79, 0.77), 0.9)
box("ceil_main", (0, 0, CEIL + 0.25), (14, 14, 0.1), cm)
# oval cove: recessed oval with a glowing edge strip
bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=1.0, depth=0.02, location=(0, 0.3, CEIL + 0.19))
ov = bpy.context.active_object; ov.scale = (2.1, 1.3, 1); bpy.ops.object.transform_apply(scale=True)
ov.data.materials.append(cm)
box("ceil_low", (0, -3.5, CEIL - 0.0 + 0.05), (14, 4.6, 0.1), cm)
bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.012, location=(0, 0.3, CEIL + 0.02))
led = bpy.context.active_object; led.scale = (2.05, 1.25, 1); bpy.ops.object.transform_apply(scale=True)
led.data.materials.append(mat("led", (1, 1, 1), 0.5, (1.0, 0.72, 0.42), 40.0))
wm = M.get("wood_slat_oak") if M else mat("wood", (0.4, 0.28, 0.18), 0.5)
box("backwall", (0, 3.2, 1.7), (8, 0.1, 3.4), wm)
box("banq_back", (0, 2.6, 0.45), (5, 0.35, 0.9), mat("banq", (0.12, 0.12, 0.12), 0.8))
box("banq_seat", (0, 2.2, 0.22), (5, 0.6, 0.44), mat("banq2", (0.14, 0.14, 0.14), 0.8))
box("ledge", (0, 2.95, 0.98), (5, 0.25, 0.08), mat("marble", (0.85, 0.84, 0.82), 0.3))
box("window", (-4.5, 1.0, 1.7), (0.05, 6, 3.4), mat("win", (1, 1, 1), 1.0, (0.85, 0.9, 1.0), 2.5))
# downlights from the cove + general fill
for x, y in ((1.5, -1.5), (-1.5, -1.5), (1.5, 1.8), (-1.5, 1.8)):
    ld = bpy.data.lights.new("dl", "SPOT"); ld.energy = 120; ld.spot_size = math.radians(70); ld.color = (1, 0.85, 0.7)
    lo = bpy.data.objects.new("dl", ld); coll.objects.link(lo); lo.location = (x, y, CEIL - 0.05)
ld = bpy.data.lights.new("fill", "AREA"); ld.energy = 250; ld.size = 4; ld.color = (1, 0.9, 0.8)
lo = bpy.data.objects.new("fill", ld); coll.objects.link(lo); lo.location = (0, -2.5, CEIL - 0.1)
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[1].default_value = 0.05

R = HF.DEFAULTS["rim_z"]
if os.environ.get("DARK"):
    for o in list(sc.objects):
        if o.type == "LIGHT" and not o.name.startswith("M16"):
            o.hide_render = True
    led.hide_render = True
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.002
if view == "hero":
    cam((0.45, -2.5, 1.30), (0, 0, 1.45), lens=30); asp = (3, 4)
elif view == "fire":
    cam((0.10, -0.95, 1.12), (0, 0, 0.98), lens=50); asp = (4, 3)
elif view == "rim":       # under the hood rim, looking up at the cooked inner flare, the bead and the bracket ring
    cam((0.62, -0.78, 1.02), (0.18, -0.22, 1.30), lens=40); asp = (4, 3)
elif view == "full":
    cam((0.6, -5.2, 1.5), (0, 0, 1.8), lens=30); asp = (3, 4)
elif view == "context":   # roughly the IMG_4976 crop framing
    cam((-0.75, -4.6, 1.30), (0, 0, 1.55), lens=48); asp = (712, 1000)
sc.render.resolution_x = res
sc.render.resolution_y = int(res * asp[1] / asp[0])
sc.render.engine = "CYCLES"
cy = sc.cycles; cy.device = "CPU"; cy.samples = spp; cy.use_denoising = True
cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.02
cy.max_bounces = 8; cy.transmission_bounces = 8; cy.volume_bounces = 0
cy.caustics_reflective = False; cy.caustics_refractive = False
cy.sample_clamp_indirect = 6.0
try:
    cy.use_light_tree = True; cy.use_guiding = True
except Exception: pass
sc.render.compositor_device = "CPU"
sc.render.threads_mode = "FIXED"; sc.render.threads = 4
vs = sc.view_settings; vs.view_transform = "AgX"; vs.look = "AgX - Base Contrast"; vs.exposure = float(os.environ.get("EXPO", "0.0"))
sc.render.filepath = out
import time; t0 = time.time()
bpy.ops.render.render(write_still=True)
print("RENDER_TIME", view, round(time.time() - t0, 1))
