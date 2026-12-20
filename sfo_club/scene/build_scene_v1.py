"""Assemble the SFO Club work room from the library and (optionally) render camera-matched views.

usage: /opt/bvenv/bin/python build_scene.py [--lib DIR] [--save out.blend] [--render 4964,4965,...|all]
                                             [--res 800] [--samples 64] [--out DIR]
"""
import sys, os, math, argparse, time, json

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("--lib", default=os.path.join(os.path.dirname(HERE), "lib"))
ap.add_argument("--save", default="")
ap.add_argument("--render", default="")
ap.add_argument("--res", type=int, default=800)
ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--exposure", type=float, default=1.3)
ap.add_argument("--out", default=os.path.join(os.path.dirname(HERE), "renders"))
ap.add_argument("--tag", default="")
ap.add_argument("--photo-look", type=int, default=1)
args = ap.parse_args(sys.argv[1:])
sys.path.insert(0, args.lib)

import bpy
from mathutils import Vector, Euler

bpy.ops.wm.read_factory_settings(use_empty=True)
import architecture as ARCH
import lighting as L
import assets as A
import chair as CHAIR
import backdrop as BD
CHAIR.install()   # office_chair_sling v2 (P4)
import decor as DECOR
DECOR.install()   # plants/decor v2 (P5)

R = ARCH.ROOM
WY = R["depth"]  # desk wall plane
scn = bpy.context.scene


def coll(name):
    c = bpy.data.collections.new(name)
    scn.collection.children.link(c)
    return c


# ---------------------------------------------------------------- shell + lighting
room = ARCH.build_room({"door_open_deg": 80})
BD.apply_storefront_frost(bpy.data.objects["arch.storefront"])   # gradient frost (P6)
lit = L.preset_lounge_night_warm(room, with_fixtures=True, exterior=False, ies_profile="downlight_medium",
                                 exposure=args.exposure)   # P8 preset
BD.build_lounge_backdrop(None)   # lounge seen through the glass (P6)
import materials as MAT
_st = MAT.get("stone_tile_sculpted")
_st.node_tree.nodes["param:displacement_scale (Scale)"].inputs["Scale"].default_value = 1.8  # read relief at room scale

fx = coll("SFO_Ceiling_Fixtures")
for (nm, x, y, rz) in ARCH.CEILING_FIXTURES:
    if nm == "recessed_downlight":
        continue  # lighting.py adds trims + lights
    A.build(nm, collection=fx, location=(x, y, R["field_z"]), rotation_z=rz)

# ---------------------------------------------------------------- desk wall
fur = coll("SFO_Furniture")
DESK_Y = WY - 0.31
for cx in (0.75, 2.25, 3.75):
    A.build("desk_workstation", collection=fur, location=(cx, DESK_Y, 0))

# chairs: (x, y-offset from desk front, extra yaw) — a little disorder like the photos
CHAIRS = [(0.38, 0.13, -0.05), (1.10, 0.20, 0.10), (1.62, 0.55, -0.18), (2.62, 0.16, 0.06),
          (3.38, 0.14, -0.04), (4.12, 0.18, 0.09)]
for i, (x, dy, yaw) in enumerate(CHAIRS):
    A.build("office_chair_sling", collection=fur, location=(x, WY - 0.62 - dy, 0),
            rotation_z=math.pi + yaw, swivel=0.12 * ((-1) ** i))

art = coll("SFO_Wall_Decor")
def vary_print(root, seed):
    """Give one framed print its own copy of print_tree_ring with a different seed."""
    for ob in root.children_recursive:
        for slot in getattr(ob, "material_slots", []):
            if slot.material and slot.material.name.startswith("print_tree_ring"):
                m = slot.material.copy()
                m.name = f"print_tree_ring.seed{seed}"
                for n in m.node_tree.nodes:
                    if n.name == "param:seed":
                        n.outputs[0].default_value = float(seed)
                ob.data = ob.data.copy()
                ob.data.materials[slot.slot_index] = m


for i, px in enumerate((0.85, 2.3, 3.75)):
    pr = A.build("framed_print", collection=art, location=(px, WY, 1.72 - 0.375), glass=False)
    vary_print(pr, 3 + 7 * i)
for x, n in ((0.12, "outlet_plate"), (1.50, "data_plate"), (1.62, "outlet_plate"), (2.98, "data_plate"),
             (3.10, "outlet_plate"), (4.45, "outlet_plate")):
    A.build(n, collection=art, location=(x, WY, 1.02 - 0.0575))
A.build("thermostat", collection=art, location=(0.32, WY, 1.40 - 0.06))

props = coll("SFO_Props")
A.build("laptop_open", collection=props, location=(1.82, WY - 0.36, 0.74), rotation_z=-0.06)
A.build("water_glass", collection=props, location=(1.55, WY - 0.47, 0.74))
A.build("table_tent_sign", collection=props, location=(3.05, WY - 0.07, 0.74))
A.build("rolling_suitcase", collection=props, location=(2.05, WY - 1.12, 0), rotation_z=0.25)
A.build("backpack", collection=props, location=(1.72, WY - 1.30, 0), rotation_z=-0.6)

# ---------------------------------------------------------------- back-right nook
nook_face = WY - R["slat_d"] - R["backing_t"]          # slat backing face in the nook
cz = 4.9 + 1.4 / 2
A.build("credenza_counter", collection=fur, location=(cz, nook_face - 0.31, 0), angled_end=0.22)
SH_X = 5.60
for z in (1.55, 1.88):
    A.build("floating_shelf", collection=fur, location=(SH_X, nook_face, z), w=1.48)
top = 1.88 + 0.04
low = 1.55 + 0.04
sy = nook_face - 0.12
A.build("small_framed_art", collection=props, location=(SH_X - 0.50, nook_face - 0.06, top))
A.build("glass_votive_smoke", collection=props, location=(SH_X - 0.30, sy, top))
A.build("glass_votive_smoke", collection=props, location=(SH_X - 0.22, sy + 0.04, top))
A.build("potted_fern", collection=props, location=(SH_X + 0.02, sy, top), habit="upright", seed=4)
A.build("stacked_stones_decor", collection=props, location=(SH_X + 0.42, sy, top))
A.build("potted_fern", collection=props, location=(SH_X - 0.42, sy, low), habit="boston", seed=21)
A.build("book_stack", collection=props, location=(SH_X + 0.05, sy, low), seed=7)
A.build("decor_bowl_amber", collection=props, location=(SH_X + 0.42, sy, low))

# ---------------------------------------------------------------- cameras
# iPhone main camera ~26 mm equiv: lens 26 / sensor 34.6 (AUTO fit) on a 4:3 frame.
# (loc, look-at target OR euler deg, lens, portrait)
CAMS = {
    "4964": dict(loc=(5.65, 0.25, 1.45), rot=(92.0, 0.0, 20.0), lens=26.0, portrait=True),
    "4965": dict(loc=(2.10, 0.05, 1.45), rot=(90.0, 0.0, 23.0), lens=26.0, portrait=False),
    "4963": dict(loc=(1.90, 2.70, 1.50), rot=(90.0, 0.0, 168.0), lens=26.0, portrait=True),
    "4969": dict(loc=(2.40, 2.75, 1.50), target=(2.30, WY, 1.35), lens=26.0, portrait=False),
    "4970": dict(loc=(3.20, 3.55, 1.50), target=(3.15, WY - 0.1, 0.80), lens=26.0, portrait=False),
    "4971": dict(loc=(3.70, 3.75, 1.60), target=(3.75, WY, 1.70), lens=26.0, portrait=False),
    "4972": dict(loc=(4.05, 2.45, 1.45), target=(5.70, WY, 2.05), lens=26.0, portrait=False),
    "4973": dict(loc=(4.85, 3.55, 1.35), target=(5.65, WY - 0.3, 0.55), lens=26.0, portrait=False),
    "4974": dict(loc=(5.25, 3.95, 1.30), target=(5.55, 0.6, 0.75), lens=26.0, portrait=False),
    "4968": dict(loc=(1.30, 3.20, 1.60), target=(0.15, 4.65, 2.60), lens=26.0, portrait=False),
    "4967": dict(loc=(1.25, 2.40, 1.75), target=(0.0, 2.40, 2.05), lens=26.0, portrait=False),
    "4966": dict(loc=(0.55, 1.20, 1.50), target=(0.0, 1.70, 1.45), lens=26.0, portrait=False),
    "overview": dict(loc=(5.2, 0.45, 2.25), target=(1.6, 3.6, 0.9), lens=16.0, portrait=False),
}
cams = coll("SFO_Cameras")
for key, c in CAMS.items():
    cd = bpy.data.cameras.new("cam_" + key)
    cd.lens = c["lens"]; cd.sensor_width = 34.6; cd.sensor_fit = "AUTO"; cd.clip_start = 0.03
    co = bpy.data.objects.new("cam_" + key, cd)
    cams.objects.link(co)
    co.location = c["loc"]
    if "target" in c:
        d = Vector(c["target"]) - Vector(c["loc"])
        co.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    else:
        co.rotation_euler = Euler([math.radians(v) for v in c["rot"]])
    co["portrait"] = c["portrait"]
scn.camera = bpy.data.objects["cam_4964"]
L.setup_render(scn, resolution=(600, 800), samples=args.samples, exposure=args.exposure)

if args.save:
    bpy.ops.wm.save_as_mainfile(filepath=args.save, compress=True)
    print("saved", args.save)

times = {}
if args.render:
    keys = list(CAMS) if args.render == "all" else args.render.split(",")
    os.makedirs(args.out, exist_ok=True)
    for key in keys:
        co = bpy.data.objects["cam_" + key]
        r = args.res
        res = (int(r * 3 / 4), r) if co["portrait"] else (r, int(r * 3 / 4))
        L.setup_render(scn, resolution=res, samples=args.samples, exposure=args.exposure)
        scn.camera = co
        if args.photo_look:
            L.PHONE_KEY = 0.16
            L.preset_photo_match_iphone(scn, co, set_camera=False)
        scn.render.filepath = os.path.join(args.out, f"render_{key}{args.tag}.png")
        t = time.time()
        bpy.ops.render.render(write_still=True)
        times[key] = round(time.time() - t, 1)
        print("rendered", key, times[key], flush=True)
print(json.dumps(times))
