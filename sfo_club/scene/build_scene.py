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
ap.add_argument("--lighting", default="physical", help="physical (Q2: cove geometry + simulated downlights) | legacy")
ap.add_argument("--quality", default="preview", help="physical render preset: preview | final | hero")
ap.add_argument("--grazers", type=float, default=600.0, help="Q2 concealed soffit grazing slot lm/m (photo fit = 0; 600 = better-than-reality relief)")
ap.add_argument("--dof", type=int, default=1)
ap.add_argument("--props-life", type=int, default=1, help="Q10: v2 props, cable sim, backpack cloth, wear")
ap.add_argument("--wear", type=float, default=1.0, help="Q10 wear strength (0 = off)")
ap.add_argument("--floors", type=int, default=1, help="1 = floors.py v2 (plank geometry + loop pile), 0 = v1")
ap.add_argument("--woodcraft", type=int, default=1, help="Q3 wood craft (0 = v1 wood)")
ap.add_argument("--moss", type=float, default=1.0, help="Q4 real moss density (0 = old box infill)")
ap.add_argument("--q9", type=int, default=1, help="1 = Q9 real glazing + lounge v2, 0 = P6 baseline")
ap.add_argument("--guiding", type=int, default=1)
ap.add_argument("--ceiling-geo", type=int, default=1, help="1 = as-built ceiling geometry (ceiling.py, Q8)")
ap.add_argument("--stone-geo", type=int, default=1, help="1 = real carved tile geometry (stone_wall.py, Q1)")
ap.add_argument("--disp", type=float, default=1.5, help="true stone displacement pixel size (0 = bump only)")
ap.add_argument("--graze", type=float, default=1500.0, help="wall-grazer lm/m (0 = off)")
ap.add_argument("--tint", type=float, default=-12.0)
ap.add_argument("--key", type=float, default=0.16, help="phone auto-exposure key (log-avg luminance)")
args = ap.parse_args(sys.argv[1:])
sys.path.insert(0, args.lib)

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
import lounge_v2 as LV
import materials as MAT
CHAIR.install()   # office_chair_sling v2 (P4)
if os.environ.get("SFO_CHAIR_HERO", "1") == "1":
    import chair_hero
    chair_hero.install()   # Q6 hero chair: simulated sling, real leather/aluminium/rubber, per-chair seeds
DECOR.install()   # plants / decor v2 (P5)
if args.props_life:
    import props_life as PL
    PL.install()  # Q10: laptop/glass/sign/plates/thermostat/luggage v2
import plants_real; plants_real.install()   # botanical ferns / maidenhair / string-of-pearls (Q7)
if args.woodcraft:   # Q3: real joinery, grain-frame wood shaders for slats, lattice, bench, desks, credenza
    import woodcraft as WC
    WC.install()
if args.floors:   # Q5: individual LVP planks + loop-pile carpet tiles + swept reducer (floors.py)
    import floors as FLOORS
    FLOORS.FLOOR_DEFAULTS.update(json.loads(os.environ.get("SFO_FLOOR_OVERRIDES", "{}")))
    FLOORS.install()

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
    if args.q9:
        LV.upgrade_storefront(bpy.data.objects[nm], frosted_h=R["frosted_h"])   # Q9 real glass + hardware
    else:
        BD.apply_storefront_frost(bpy.data.objects[nm])            # gradient frost (P6)
PHYS = args.lighting == "physical"
if PHYS:   # Q2: physically calibrated rig (replaces the P8 preset + wall grazers)
    import lighting_physical as LP
    _gzk = dict(grazers="auto", graze_lm_per_m=args.grazers) if args.grazers > 0 else {}
    # fixtures flush with the tegular tile face (Q8 tiles hang 6.5 mm below the grid)
    rig = LP.install(room, field_z=R["field_z"] - (0.0065 if args.ceiling_geo else 0.0), **_gzk)
    print("PHYSICAL RIG", json.dumps(rig["report"]), flush=True)
else:
  lit = L.preset_lounge_night_warm(room, with_fixtures=True, exterior=False, ies_profile="downlight_medium",
                                 downlights=ARCH.DOWNLIGHTS_MEASURED, exposure=args.exposure)   # P8
  gz = lit["collection"] if isinstance(lit, dict) and "collection" in lit else None
  GZ_Z = R["soffit_z"] - 0.03
  for nm, a, b in (("grazer.desk", (W, D), (0.0, D)), ("grazer.lattice", (0.0, D), (0.0, 0.3)),
                   ("grazer.end", (W - SLAT_T, 4.70), (W - SLAT_T, D))):
      L.wall_grazer(a, b, GZ_Z, offset=R["soffit_w"] - 0.05, lumens_per_m=args.graze, kelvin=2700.0,
                    name=nm, collection=gz)
if args.q9:
    LV.build_lounge_v2(None, center_x=1.0)                      # Q9 lounge v2
else:
    BD.build_lounge_backdrop(None, center_x=1.0)                # lounge seen through the glass (P6)
if args.moss > 0:                                                # Q4: preserved moss as real geometry
    import moss as MOSS
    MOSS.upgrade_lattice_moss(density=args.moss)
_st = MAT.get("stone_tile_sculpted")
_st.node_tree.nodes["param:displacement_scale (Scale)"].inputs["Scale"].default_value = 1.25
if args.stone_geo:   # Q1: every tile a real carved mesh, GN-instanced, real joints + grout
    import stone_wall as SW
    SW.build_room_stone_walls(R)
elif args.disp:   # old path: bump + true displacement on flat walls
    for wn in ("arch.wall_back", "arch.wall_left"):
        MAT.stone_tile_true_displacement(bpy.data.objects[wn], pixel_size=args.disp, depth_scale=0.7)

fx = coll("SFO_Ceiling_Fixtures")
for (nm, x, y, rz) in ARCH.CEILING_FIXTURES_MEASURED:
    A.build(nm, collection=fx, location=(x, y, R["field_z"]), rotation_z=rz)
if args.ceiling_geo:   # Q8: as-built 2x4 tegular ceiling, T-bar grid, real devices (replaces the flat ceiling above)
    import ceiling as CEIL
    CEIL.install_measured(room, downlight_trims=not PHYS)   # with Q2 the rig brings its own downlights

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


import inkprint as IP
PRINTS = os.path.join(args.lib, "prints")


def ink_print(root, name):
    """Replace the procedural artwork with the ink-brush painting print_<name>.png (lib/prints, inkprint.py)."""
    mat = IP.blender_material(f"print_ink_{name}", os.path.join(PRINTS, f"print_{name}.png"))
    for ob in root.children_recursive:
        if ob.type != "MESH":
            continue
        for slot in ob.material_slots:                 # object-linked: meshes are shared by the asset cache
            if slot.material and slot.material.name.startswith(("print_tree_ring", "print_ink_")):
                slot.link = "OBJECT"
                slot.material = mat


# photo mat window is ~0.59 m of the 0.72 m frame opening -> mat border 0.062 m
for px, nm in zip((0.89, 2.49, 4.02), ("left", "middle", "right")):
    pr = A.build("framed_print", collection=art, location=(px, D, 1.59 - 0.385), size=0.77, glass=False,
                 mat_border=0.062)
    ink_print(pr, nm)
for x, n in ((0.30, "outlet_plate"), (1.62, "data_plate"), (1.74, "outlet_plate"), (3.20, "data_plate"),
             (3.32, "outlet_plate"), (4.70, "outlet_plate")):
    A.build(n, collection=art, location=(x, D, 0.95 - 0.062), h=0.124, w=0.079)
A.build("thermostat", collection=art, location=(0.16, D, 1.40 - 0.06))

props = coll("SFO_Props")
if args.props_life:
    CHAIR_XY = [(x, front - dy) for (x, dy, yaw) in CHAIRS]
    PL.dress_room(DESK_X, D - DD / 2, desk_d=DD, desk_w=DW, chairs_xy=CHAIR_XY, suitcase=(2.30, front - 0.95, 0.25),
                  collection=props, wear=args.wear > 0)
else:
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
    "4971": ((3.92, 5.78, 1.55), (4.02, D, 1.60), 24.0),
    "4972": ((4.05, 5.20, 1.50), (6.10, 5.75, 2.10), 24.0),
    "stone_close": ((2.62, 6.16, 1.52), (3.10, 6.64, 1.42), 24.0),
    "q10_desk": ((1.10, 5.55, 1.05), (0.62, 6.25, 0.78), 35.0),      # Q10 detail views
    "q10_bags": ((1.45, 3.95, 0.90), (2.12, 5.00, 0.24), 32.0),
    "q10_wall": ((2.85, 5.85, 1.10), (3.10, 6.64, 0.86), 35.0),
    "chairs_rear": ((3.30, 4.80, 1.42), (3.30, D - 0.50, 0.60), 30.0),     # Q6: like IMG_4970, closer
    "chair_low": ((1.35, 4.62, 1.10), (2.05, D - 1.25, 0.52), 30.0),      # Q6: low hero 3/4 view
    "floor_edge": ((2.95, 3.50, 0.80), (2.40, 4.30, 0.0), 24.0),     # Q5 carpet/LVP transition
    "floor_macro": ((2.62, 4.02, 0.22), (2.40, 4.32, 0.0), 35.0),    # Q5 loop pile + reducer macro
    "overview": ((0.45, 0.75, 2.45), (3.6, 5.4, 0.7), 14.0),
}
EV_BY_CAM = {"4964": 1.05, "4969": 1.34}   # Q2 inverse fit; others use the default 1.2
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
def _moss_cam():
    """Pick the moss triangle nearest eye height on the lattice wall and frame it like IMG_4967."""
    best = None
    for o in bpy.data.objects:
        if o.type == "MESH" and o.name.endswith(".moss"):
            mw = o.matrix_world
            for f in o.data.polygons:
                if len(f.vertices) == 3:
                    P = [mw @ o.data.vertices[i].co for i in f.vertices]
                    c = sum(P, Vector()) / 3
                    n = (mw.to_3x3() @ f.normal).normalized()
                    size = max((P[i] - P[(i + 1) % 3]).length for i in range(3))
                    score = abs(c.z - 1.85) + 0.3 * abs(size - 0.9)
                    if best is None or score < best[0]:
                        best = (score, c, n, size)
    if best:
        _, c, n, size = best
        side = n.cross(Vector((0, 0, 1))).normalized()
        loc = c + n * 0.80 * max(size, 0.6) / 0.9 + side * 0.10 - Vector((0, 0, 0.40))
        LOOKAT["4967m"] = (tuple(loc), tuple(c + Vector((0, 0, -0.02))), 24.0)
        LOOKAT["4967macro"] = (tuple(c + n * 0.26 + side * 0.05 - Vector((0, 0, 0.12))),
                               tuple(c - Vector((0, 0, 0.06))), 35.0)


_moss_cam()
for key, (loc, tgt, lens) in LOOKAT.items():
    add_cam(key, loc, target=tgt, lens=lens)

scn.camera = bpy.data.objects["cam_4964"]
L.setup_render(scn, resolution=(600, 800), samples=args.samples, exposure=args.exposure)
if PHYS:
    LP.setup_render_physical(scn, args.quality, resolution=(600, 800))
    LP.apply_photo_calibration(scn)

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
            LP.apply_photo_calibration(scn, exposure=EV_BY_CAM.get(key))   # Q2 per-shot solved EV
            if args.dof:
                LP.physical_camera(co)
            else:
                co.data.dof.use_dof = False
        else:
            L.setup_render(scn, resolution=res, samples=args.samples, exposure=args.exposure, white_balance_k=args.wb)
            scn.view_settings.white_balance_tint = args.tint
        if args.photo_look and not PHYS:
            L.PHONE_KEY = args.key
            L.preset_photo_match_iphone(scn, co, set_camera=False)
        cy = scn.cycles                       # Q9 render settings (glass, crystal, deep joints)
        cy.use_light_tree = True
        if args.guiding:
            cy.use_guiding = True
            cy.guiding_training_samples = 128
        cy.blur_glossy = 0.5
        cy.transmission_bounces = 12
        cy.max_bounces = 16
        cy.volume_bounces = 2
        cy.transparent_max_bounces = 16
        cy.sample_clamp_indirect = 10.0
        scn.render.filepath = os.path.join(args.out, f"render_{key}{args.tag}.png")
        t = time.time()
        bpy.ops.render.render(write_still=True)
        times[key] = round(time.time() - t, 1)
        print("rendered", key, times[key], flush=True)
print(json.dumps(times))
