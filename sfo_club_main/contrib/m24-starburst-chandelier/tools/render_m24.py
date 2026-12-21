"""Look-dev / preview renders for M24. Usage:
/opt/bvenv/bin/python tools/render_m24.py <view> <out.png> [res_x] [samples] [seed]
views: hero, macro, context (IMG_4991 direction), far (IMG_4985 direction, telephoto), under
Env: EXPO (view exposure, default 0), LUMENS (override), SFO_LIB (library path for lighting_physical)."""
import sys, os, math, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.environ.get("SFO_LIB", "/mnt/project-files/sfo_club/lib"))
import bpy
from mathutils import Vector
import main_starburst_chandelier as C

view, out = sys.argv[1], sys.argv[2]
res = int(sys.argv[3]) if len(sys.argv) > 3 else 800
spp = int(sys.argv[4]) if len(sys.argv) > 4 else 96
seed = int(sys.argv[5]) if len(sys.argv) > 5 else 0

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
coll = sc.collection
H = 2.4      # cluster centre height (M0)
CEIL = 3.45


def mat(name, col, rough=0.6, emit=None, es=0.0, metal=0.0, trans=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Transmission Weight"].default_value = trans
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = es
    return m


def box(name, c, s, m):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c)
    o = bpy.context.active_object; o.name = name; o.scale = s
    bpy.ops.object.transform_apply(scale=True); o.data.materials.append(m); return o


def cam(loc, look, lens=35):
    c = bpy.data.cameras.new("cam"); c.lens = lens; c.sensor_width = 36
    o = bpy.data.objects.new("cam", c); coll.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.camera = o


kw = {}
if os.environ.get("LUMENS"):
    kw["lumens"] = float(os.environ["LUMENS"])
root = C.build_starburst_chandelier((0, 0, H), 0.0, coll, seed, ceiling_z=CEIL, **kw)

# --- a small stand-in of the 2nd-oval corner around it (back wall 3.3 m behind, y+) ---
wall = mat("wall", (0.78, 0.74, 0.68), 0.8)
box("floor", (0, 0, -0.05), (20, 20, 0.1), mat("floor", (0.20, 0.19, 0.18), 0.45))
box("ceil", (0, 0, CEIL + 0.05), (20, 20, 0.1), mat("ceil", (0.30, 0.26, 0.22), 0.7))
# oval drum soffit band + cove
bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.02, location=(0, -1.0, CEIL - 0.25))
led = bpy.context.active_object; led.scale = (4.6, 3.4, 1); bpy.ops.object.transform_apply(scale=True)
led.data.materials.append(mat("cove", (1, 1, 1), 0.5, (1.0, 0.74, 0.48), 30.0))
bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=1.0, depth=0.22, location=(0, -1.0, CEIL - 0.13))
band = bpy.context.active_object; band.scale = (4.75, 3.55, 1); bpy.ops.object.transform_apply(scale=True)
band.data.materials.append(mat("band", (0.85, 0.83, 0.80), 0.85))
bm = band.data
import bmesh
b = bmesh.new(); b.from_mesh(bm)
inner = bmesh.ops.inset_region(b, faces=[f for f in b.faces if abs(f.normal.z) > 0.9], thickness=0.5)
bmesh.ops.delete(b, geom=[f for f in b.faces if abs(f.normal.z) > 0.9 and f.calc_center_median().xy.length < 3.0], context="FACES")
b.to_mesh(bm); b.free()
# back wall: phone-room glass in dark frames, a white column, beige wall
by = 3.3
box("backwall", (0, by + 0.15, 1.7), (16, 0.1, 3.4), wall)
frost = mat("frost", (0.92, 0.95, 0.92), 0.35, (0.95, 0.85, 0.7), 0.6, trans=0.0)
dark = mat("mull", (0.04, 0.04, 0.045), 0.4, metal=0.6)
for i in range(-4, 5):
    x = i * 1.05
    box(f"glass{i}", (x, by, 1.25), (0.98, 0.02, 2.5), frost)
    box(f"mull{i}", (x + 0.525, by - 0.02, 1.3), (0.06, 0.06, 2.6), dark)
box("head", (0, by - 0.02, 2.58), (10, 0.08, 0.14), dark)
box("column", (-5.0, by - 0.6, 1.7), (0.6, 0.6, 3.4), mat("col", (0.86, 0.84, 0.80), 0.7))
for x, y in ((2.5, -1.0), (-2.5, -1.0), (0, -3.5), (2.5, 2.0), (-2.5, 2.0)):
    ld = bpy.data.lights.new("dl", "SPOT"); ld.energy = 60; ld.spot_size = math.radians(60); ld.color = (1, 0.84, 0.66)
    lo = bpy.data.objects.new("dl", ld); coll.objects.link(lo); lo.location = (x, y, CEIL - 0.3)
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (1.0, 0.85, 0.7, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.03

asp = (4, 3)
if view == "hero":
    cam((1.55, -1.65, 1.75), (0, 0, H - 0.05), lens=30); asp = (4, 3)
elif view == "macro":     # a fork with its seed-leaves and the solder beads
    cam((0.55, -0.62, 1.95), (0.18, -0.20, 2.18), lens=50); asp = (4, 3)
elif view == "under":
    cam((0.35, -0.9, 1.15), (0, 0, H), lens=24); asp = (4, 3)
elif view == "context":   # the IMG_4991 bearing (camera ~7.4 m away, low, looking up slightly)
    cam((-6.25, -4.0, 1.6), (0, 0, H - 0.05), lens=105); asp = (4, 3)
elif view == "far":       # the IMG_4985 bearing, telephoto crop
    d = Vector((-4.15, -18.86, 1.62 - H)).normalized() * 9.0
    cam((d.x, d.y, H + d.z), (0, 0, H - 0.05), lens=110); asp = (4, 3)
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
except Exception:
    pass
sc.render.compositor_device = "CPU"
sc.render.threads_mode = "FIXED"; sc.render.threads = 4
vs = sc.view_settings; vs.view_transform = "AgX"; vs.look = "AgX - Base Contrast"
vs.exposure = float(os.environ.get("EXPO", "0.0"))
sc.render.filepath = out
t0 = time.time()
bpy.ops.render.render(write_still=True)
print("RENDER_TIME", view, round(time.time() - t0, 1), "diffusers", root["m24_n_diffusers"])
