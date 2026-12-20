"""Lookdev close-ups of the woodcraft pieces. usage: python wc_lookdev.py OUTDIR [res] [samples] [views]"""
import sys, os, math
sys.path.insert(0, "/home/claude/work/lib")
out = sys.argv[1]; res = int(sys.argv[2]) if len(sys.argv) > 2 else 640
spp = int(sys.argv[3]) if len(sys.argv) > 3 else 64
views = sys.argv[4].split(",") if len(sys.argv) > 4 else None
legacy = os.environ.get("WC_LEGACY") == "1"
import bpy
from mathutils import Vector
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
import architecture as ARCH, assets as A, materials as M
if not legacy:
    import woodcraft as WC; WC.install()
scn = bpy.context.scene
# floor + stone back wall
mb = ARCH.MB(); mb.box(-2, 7, -2, 5, -0.01, 0, "lvp_floor_oak"); mb.finish("floor")
ARCH.tiled_wall((6, 3.2), (-1, 3.2), 2.9, name="wall")
ARCH.slat_wall([(5.2, 0.5), (5.2, 3.2)], 2.9, joint_z=1.10, name="sw")
ARCH.lattice_wall((-0.6, 3.2), (-0.6, 0.0), z0=0.1, z1=2.98, seed=5, pitch=1.5, drop_prob=0.3,
                  moss_fill_ratio=0.6, name="lat")
A.build("desk_workstation", location=(1.6, 3.2 - 0.33, 0), w=1.55, d=0.66)
A.build("credenza_counter", location=(5.2 - 0.039 - 0.275, 0.9, 0), rotation_z=-math.pi / 2, w=1.94, d=0.55,
        h=0.87, angled_end=0.22)
# light: warm ceiling area + cool fill world
L1 = bpy.data.lights.new("key", "AREA"); L1.size = 3.0; L1.energy = 900; L1.color = (1.0, 0.82, 0.62)
o = bpy.data.objects.new("key", L1); scn.collection.objects.link(o); o.location = (2.3, 1.6, 2.95)
L2 = bpy.data.lights.new("graze", "AREA"); L2.shape = "RECTANGLE"; L2.size = 3.0; L2.size_y = 0.05; L2.energy = 300
L2.color = (1.0, 0.8, 0.6)
o = bpy.data.objects.new("graze", L2); scn.collection.objects.link(o); o.location = (-0.3, 1.6, 2.85)
o.rotation_euler = (0, math.radians(-20), math.radians(90))
w = bpy.data.worlds.new("w"); w.use_nodes = True; scn.world = w
w.node_tree.nodes["Background"].inputs[0].default_value = (0.5, 0.45, 0.4, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.25
V = {  # name: (loc, target, lens)
    "lattice": ((0.55, 1.15, 1.45), (-0.55, 1.75, 1.15), 35),
    "lattice_macro": ((-0.25, 1.20, 1.25), (-0.56, 1.45, 1.05), 50),
    "slats": ((4.30, 2.20, 1.30), (5.18, 2.75, 1.05), 35),
    "slats_macro": ((4.85, 2.55, 1.16), (5.17, 2.80, 1.10), 50),
    "desk": ((0.25, 2.05, 1.05), (0.95, 2.95, 0.62), 30),
    "desk_corner": ((0.55, 2.35, 0.95), (0.83, 2.6, 0.62), 40),
    "credenza": ((3.3, 1.0, 1.25), (4.95, 1.6, 0.5), 28),
}
c = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", c); scn.collection.objects.link(cam)
scn.camera = cam; c.clip_start = 0.02
scn.render.engine = "CYCLES"; scn.cycles.device = "CPU"; scn.cycles.samples = spp
scn.cycles.use_denoising = True; scn.cycles.use_guiding = True
scn.render.resolution_x = res; scn.render.resolution_y = int(res * 3 / 4)
scn.view_settings.view_transform = "AgX"; scn.view_settings.exposure = 0.3
os.makedirs(out, exist_ok=True)
for k, (loc, tgt, lens) in V.items():
    if views and k not in views: continue
    cam.location = loc; c.lens = lens
    cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scn.render.filepath = os.path.join(out, f"{k}.png")
    bpy.ops.render.render(write_still=True)
    print("done", k, flush=True)
