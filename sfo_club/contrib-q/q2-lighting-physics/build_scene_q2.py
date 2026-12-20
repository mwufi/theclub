"""Assemble the SFO Club work room (measured plan) from the library and optionally render photo-matched views.

usage: /opt/bvenv/bin/python build_scene.py [--lib DIR] [--save out.blend] [--render 4964,4965,...|all]
                                             [--res 800] [--samples 64] [--out DIR] [--tag _x] [--photo-look 1]
Room plan + camera solves: contrib/p7-room-measure (vanishing-point calibration of the photos, f = 24 mm equiv).
"""
import sys, os, math, argparse, time, json

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("--lib", default=os.path.join(os.path.dirname(HERE), "lib"))
ap.add_argument("--save", default="")
ap.add_argument("--render", default="")
ap.add_argument("--res", type=int, default=800)
ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--exposure", type=float, default=1.4)
ap.add_argument("--out", default=os.path.join(os.path.dirname(HERE), "renders"))
ap.add_argument("--tag", default="")
ap.add_argument("--photo-look", type=int, default=1)
ap.add_argument("--wb", type=float, default=3500.0, help="white balance K")
ap.add_argument("--disp", type=float, default=1.5, help="true stone displacement pixel size (0 = bump only)")
ap.add_argument("--graze", type=float, default=1500.0, help="wall-grazer lm/m (0 = off)")
ap.add_argument("--tint", type=float, default=-12.0)
ap.add_argument("--key", type=float, default=0.16, help="phone auto-exposure key (log-avg luminance)")
ap.add_argument("--lighting", default="physical", help="physical (Q2) | legacy (lighting.py presets + grazers)")
ap.add_argument("--quality", default="preview", help="physical render preset: preview | final | hero")
ap.add_argument("--cove-lm", type=float, default=0.0, help="cove delivered lm/m (0 = lighting_physical default)")
ap.add_argument("--dl-lm", type=float, default=0.0, help="downlight lumens (0 = default)")
ap.add_argument("--calibrate", default="", help="cameras to solve exposure/WB on, e.g. 4964,4969")
ap.add_argument("--fit", default="", help="inverse-fit light balance on these cameras, e.g. 4964,4969")
ap.add_argument("--cove-k", type=float, default=0.0)
ap.add_argument("--dl-k", type=float, default=0.0)
ap.add_argument("--lux", default="", help="write horizontal illuminance map (.npy + .json) to this path")
ap.add_argument("--q2", default=os.path.dirname(os.path.abspath(__file__)), help="dir of lighting_physical.py")
ap.add_argument("--dof", type=int, default=1)
ap.add_argument("--grazers", type=int, default=0, help="1 = add the optional soffit grazing slots")
args = ap.parse_args(sys.argv[1:])
sys.path.insert(0, args.lib)
sys.path.insert(0, args.q2)
PHYS = args.lighting == "physical"

import bpy
import numpy as np
from mathutils import Vector, Matrix

bpy.ops.wm.read_factory_settings(use_empty=True)
import architecture as ARCH
import lighting as L
import assets as A
import chair as CHAIR
import decor as DECOR
import backdrop as BD
import materials as MAT
CHAIR.install()   # office_chair_sling v2 (P4)
DECOR.install()   # plants / decor v2 (P5)

R = ARCH.ROOM_MEASURED
W, D = R["width"], R["depth"]
scn = bpy.context.scene
SLAT_T = R["slat_d"] + R["backing_t"]


def coll(name):
    c = bpy.data.collections.new(name)
    scn.collection.children.link(c)
    return c


# ---------------------------------------------------------------- shell + lighting
room = ARCH.build_room_measured(json.loads(os.environ.get("SFO_ROOM_OVERRIDES", "{}")))
for nm in ("arch.storefront", "arch.storefront_return"):
    BD.apply_storefront_frost(bpy.data.objects[nm])            # gradient frost (P6)
lit = L.preset_lounge_night_warm(room, with_fixtures=True, exterior=False, ies_profile="downlight_medium",
                                 downlights=ARCH.DOWNLIGHTS_MEASURED, exposure=args.exposure)   # P8
gz = lit["collection"] if isinstance(lit, dict) and "collection" in lit else None
GZ_Z = R["soffit_z"] - 0.03
for nm, a, b in (("grazer.desk", (W, D), (0.0, D)), ("grazer.lattice", (0.0, D), (0.0, 0.3)),
                 ("grazer.end", (W - SLAT_T, 4.70), (W - SLAT_T, D))):
    L.wall_grazer(a, b, GZ_Z, offset=R["soffit_w"] - 0.05, lumens_per_m=args.graze, kelvin=2700.0,
                  name=nm, collection=gz)
BD.build_lounge_backdrop(None, center_x=1.0)                    # lounge seen through the glass (P6)
_st = MAT.get("stone_tile_sculpted")
_st.node_tree.nodes["param:displacement_scale (Scale)"].inputs["Scale"].default_value = 1.25
if args.disp:   # real carved relief on the stone walls (adaptive, camera-space dicing)
    for wn in ("arch.wall_back", "arch.wall_left"):
        MAT.stone_tile_true_displacement(bpy.data.objects[wn], pixel_size=args.disp, depth_scale=0.7)

fx = coll("SFO_Ceiling_Fixtures")
for (nm, x, y, rz) in ARCH.CEILING_FIXTURES_MEASURED:
    A.build(nm, collection=fx, location=(x, y, R["field_z"]), rotation_z=rz)

# ---------------------------------------------------------------- desk wall (y = D)
fur = coll("SFO_Furniture")
DW, DD = 1.55, 0.66
DESK_X = [0.18 + DW / 2 + i * DW for i in range(3)]
for cx in DESK_X:
    A.build("desk_workstation", collection=fur, location=(cx, D - DD / 2, 0), w=DW, d=DD)
front = D - DD
# chairs (x, distance from desk front, yaw): loosely as in IMG_4964/4965
CHAIRS = [(0.55, 0.14, -0.05), (1.32, 0.22, 0.10), (2.05, 0.62, -0.20), (2.95, 0.15, 0.06),
          (3.62, 0.16, -0.04), (4.42, 0.20, 0.09)]
for i, (x, dy, yaw) in enumerate(CHAIRS):
    A.build("office_chair_sling", collection=fur, location=(x, front - dy, 0), rotation_z=math.pi + yaw,
            swivel=0.12 * ((-1) ** i))

art = coll("SFO_Wall_Decor")


def vary_print(root, seed):
    """Own copy of print_tree_ring with a different seed for one framed print."""
    for ob in root.children_recursive:
        if ob.type != "MESH":
            continue
        for i, m in enumerate(ob.data.materials):
            if m and m.name.startswith("print_tree_ring"):
                m2 = m.copy()
                m2.name = f"print_tree_ring.seed{seed}"
                for n in m2.node_tree.nodes:
                    if n.name == "param:seed":
                        n.outputs[0].default_value = float(seed)
                ob.data = ob.data.copy()
                ob.data.materials[i] = m2


for i, px in enumerate((0.89, 2.49, 4.02)):
    pr = A.build("framed_print", collection=art, location=(px, D, 1.59 - 0.385), size=0.77, glass=False)
    vary_print(pr, 3 + 7 * i)
for x, n in ((0.30, "outlet_plate"), (1.62, "data_plate"), (1.74, "outlet_plate"), (3.20, "data_plate"),
             (3.32, "outlet_plate"), (4.70, "outlet_plate")):
    A.build(n, collection=art, location=(x, D, 0.95 - 0.062), h=0.124, w=0.079)
A.build("thermostat", collection=art, location=(0.16, D, 1.40 - 0.06))

props = coll("SFO_Props")
A.build("laptop_open", collection=props, location=(DESK_X[0] + 0.25, D - 0.38, 0.74), rotation_z=-0.06)
A.build("water_glass", collection=props, location=(DESK_X[0] - 0.05, D - 0.50, 0.74))
A.build("table_tent_sign", collection=props, location=(DESK_X[1] + 0.45, D - 0.07, 0.74))
A.build("rolling_suitcase", collection=props, location=(2.30, front - 0.95, 0), rotation_z=0.25)
A.build("backpack", collection=props, location=(1.95, front - 1.25, 0), rotation_z=-0.6)

# ---------------------------------------------------------------- end wall (x = W, y 4.64..6.64): credenza + shelves
ex = W - SLAT_T                         # slat face of the end wall
CY = (4.70 + D) / 2
FACE_W = -math.pi / 2                   # asset front (-Y) -> world -X
A.build("credenza_counter", collection=fur, location=(ex - 0.275, CY, 0), rotation_z=FACE_W,
        w=1.94, d=0.55, h=0.87, angled_end=0.22)
SH_W = 1.80
for z in (1.50, 1.84):
    A.build("floating_shelf", collection=fur, location=(ex, CY + 0.05, z), rotation_z=FACE_W, w=SH_W)


def on_shelf(name, along, z, depth=0.12, **kw):
    """Tabletop asset on the end-wall shelves: `along` = offset along the shelf (+ = toward the desk wall)."""
    return A.build(name, collection=props, location=(ex - depth, CY + 0.05 + along, z), rotation_z=FACE_W, **kw)


top, low = 1.84 + 0.04, 1.50 + 0.04
A.build("small_framed_art", collection=props, location=(ex - 0.06, CY + 0.05 + 0.55, top), rotation_z=FACE_W)
on_shelf("glass_votive_smoke", 0.32, top)
on_shelf("glass_votive_smoke", 0.24, top, depth=0.08)
on_shelf("potted_fern", 0.0, top, habit="upright", seed=4)
on_shelf("stacked_stones_decor", -0.40, top)
on_shelf("potted_fern", 0.50, low, habit="boston", seed=21)
on_shelf("book_stack", -0.05, low, seed=7)
on_shelf("decor_bowl_amber", -0.45, low)

# ---------------------------------------------------------------- cameras
# Photo cameras solved from vanishing points (P7): R rows = world axes in OpenCV camera coords; f = 1787 px
# on the 2576 px long side => 24.0 mm on a 34.6 mm sensor. Positions from plan.json.
CAMDIR = os.path.join(args.lib, "cams")
SOLVED = {"4963": ((0.40, 2.43, 1.60), "l63"), "4964": ((0.68, 1.71, 1.62), "l64"),
          "4965": ((1.38, 1.68, 1.60), "l65"), "4974": ((3.35, 4.85, 1.62), "l74"),
          "4973": ((4.75, 5.30, 1.55), "l73")}   # 4973 position estimated (rotation solved)
LOOKAT = {  # close-ups: hand-placed, aimed at the same subject as the photo
    "4966": ((0.95, 3.30, 1.45), (0.0, 3.75, 1.35), 24.0),
    "4967": ((1.30, 4.30, 1.60), (0.0, 4.25, 2.15), 24.0),
    "4968": ((1.40, 5.30, 1.60), (0.10, 6.55, 2.75), 24.0),
    "4969": ((2.45, 3.70, 1.55), (2.45, D, 1.25), 24.0),
    "4970": ((3.15, 5.25, 1.55), (3.20, D - 0.15, 0.80), 24.0),
    "4971": ((4.00, 5.35, 1.60), (4.02, D, 1.62), 24.0),
    "4972": ((4.05, 5.20, 1.50), (6.10, 5.75, 2.10), 24.0),
    "overview": ((0.45, 0.75, 2.45), (3.6, 5.4, 0.7), 14.0),
}
PORTRAIT = {"4963", "4964"}
cams = coll("SFO_Cameras")


def add_cam(key, loc, mat3=None, target=None, lens=24.0):
    cd = bpy.data.cameras.new("cam_" + key)
    cd.lens = lens; cd.sensor_width = 34.6; cd.sensor_fit = "AUTO"; cd.clip_start = 0.03
    co = bpy.data.objects.new("cam_" + key, cd)
    cams.objects.link(co)
    co.location = loc
    if mat3 is not None:
        co.rotation_euler = Matrix(mat3).to_euler()
    else:
        co.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    co["portrait"] = key in PORTRAIT
    return co


for key, (loc, fn) in SOLVED.items():
    Rcv = np.load(os.path.join(CAMDIR, fn + "_R.npy"))
    Mb = Rcv @ np.diag([1.0, -1.0, -1.0])     # OpenCV cam (x right, y down, z fwd) -> Blender cam axes
    add_cam(key, loc, mat3=Mb.tolist())
for key, (loc, tgt, lens) in LOOKAT.items():
    add_cam(key, loc, target=tgt, lens=lens)

scn.camera = bpy.data.objects["cam_4964"]
L.setup_render(scn, resolution=(600, 800), samples=args.samples, exposure=args.exposure)
if PHYS:
    import lighting_physical as LP
    rig = LP.install(room, cove_lm_per_m=args.cove_lm or None, downlight_lm=args.dl_lm or None,
                     cove_kelvin=args.cove_k or None, downlight_kelvin=args.dl_k or None,
                     grazers="auto" if args.grazers else None)
    print("PHYSICAL RIG", json.dumps(rig["report"]), flush=True)
    LP.setup_render_physical(scn, args.quality, resolution=(600, 800))
    LP.apply_photo_calibration(scn)
    if args.calibrate:
        cal = {}
        for key in args.calibrate.split(","):
            co = bpy.data.objects["cam_" + key]
            r = args.res
            scn.render.resolution_x, scn.render.resolution_y = (int(r * 3 / 4), r) if co["portrait"] else (r, int(r * 3 / 4))
            LP.physical_camera(co)
            cal[key] = LP.calibrate(scn, co)
            print("CALIBRATION", key, json.dumps(cal[key]), flush=True)
        sols = [c["solution"] for c in cal.values()]
        LP.CALIBRATED.update(exposure=sum(s["exposure"] for s in sols) / len(sols),
                             white_balance_k=sum(s["white_balance_k"] for s in sols) / len(sols),
                             tint=sum(s["tint"] for s in sols) / len(sols))
        print("CALIBRATED", json.dumps(LP.CALIBRATED), flush=True)
        json.dump(dict(per_camera=cal, used=LP.CALIBRATED), open(os.path.join(args.out, "calibration%s.json" % args.tag), "w"), indent=1)
    if args.fit:
        fit = LP.fit_light_balance(scn, [bpy.data.objects["cam_" + k] for k in args.fit.split(",")])
        print("FIT", json.dumps(fit), flush=True)
        json.dump(fit, open(os.path.join(args.out, "fit%s.json" % args.tag), "w"), indent=1)
    if args.lux:
        import numpy as np
        lux, ext = LP.illuminance_map(scn)
        np.save(args.lux + ".npy", lux)
        json.dump(dict(extent=ext), open(args.lux + ".json", "w"))
        print("LUX saved", float(lux.mean()), flush=True)

if args.save:
    bpy.ops.wm.save_as_mainfile(filepath=args.save, compress=True)
    print("saved", args.save)

times = {}
if args.render:
    keys = [c.name[4:] for c in cams.objects] if args.render == "all" else args.render.split(",")
    os.makedirs(args.out, exist_ok=True)
    for key in keys:
        co = bpy.data.objects["cam_" + key]
        r = args.res
        res = (int(r * 3 / 4), r) if co["portrait"] else (r, int(r * 3 / 4))
        scn.camera = co
        if PHYS:
            LP.setup_render_physical(scn, args.quality, resolution=res)
            if args.samples:
                scn.cycles.samples = args.samples
            LP.apply_photo_calibration(scn)
            if args.dof:
                fd = LP.physical_camera(co)
                print("focus", key, round(fd, 2), flush=True)
            else:
                co.data.dof.use_dof = False
        else:
            L.setup_render(scn, resolution=res, samples=args.samples, exposure=args.exposure, white_balance_k=args.wb)
            scn.view_settings.white_balance_tint = args.tint
        if args.photo_look and not PHYS:
            L.PHONE_KEY = args.key
            L.preset_photo_match_iphone(scn, co, set_camera=False)
        scn.render.filepath = os.path.join(args.out, f"render_{key}{args.tag}.png")
        t = time.time()
        bpy.ops.render.render(write_still=True)
        times[key] = round(time.time() - t, 1)
        print("rendered", key, times[key], flush=True)
print(json.dumps(times))
