"""Build the room shell + lighting, save sfo_architecture.blend, render the two test views.
usage: /opt/bvenv/bin/python tools/arch_preview.py [--no-render] [--views a,b] [--res 480] [--samples 48]
       [--exposure 1.0] [--fixtures]"""
import sys, os, time, math, argparse, json
LIB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, LIB)
import bpy
from mathutils import Euler

ap = argparse.ArgumentParser()
ap.add_argument("--no-render", action="store_true")
ap.add_argument("--views", default="4964,4965")
ap.add_argument("--res", type=int, default=480)
ap.add_argument("--samples", type=int, default=48)
ap.add_argument("--exposure", type=float, default=1.3)
ap.add_argument("--fixtures", action="store_true")
ap.add_argument("--save", default="")
ap.add_argument("--tag", default="")
ap.add_argument("--seed", type=int, default=None)
args = ap.parse_args(sys.argv[1:])

bpy.ops.wm.read_factory_settings(use_empty=True)
import architecture as A
import lighting as L

t0 = time.time()
room = A.build_room({"lattice_seed": args.seed} if args.seed is not None else None)
lit = L.apply_room_lighting(room, exposure=args.exposure, with_fixtures=args.fixtures)
if args.fixtures:
    import assets
    fx = bpy.data.collections.new("SFO_Ceiling_Fixtures")
    bpy.context.scene.collection.children.link(fx)
    for (nm, x, y, rz) in A.CEILING_FIXTURES:
        if nm == "recessed_downlight":
            continue
        try:
            assets.build(nm, collection=fx, location=(x, y, A.ROOM["field_z"]), rotation_z=rz)
        except Exception as e:
            print("fixture", nm, e)
print("build %.1fs" % (time.time() - t0))

# ---- cameras (fitted to the reference photos; 26 mm-equiv iPhone main camera: 4:3 sensor long side 34.6 mm)
CAMS = {
    # IMG_4964: portrait 3:4, from front-right beside the slat wall, toward desk wall + nook
    "4964": dict(loc=(5.65, 0.25, 1.45), rot=(92.0, 0.0, 20.0), lens=26.0, sensor=34.6, portrait=True),
    # IMG_4965: landscape 4:3, from front-middle toward lattice wall / desk wall corner
    # IMG_4963: looking at the storefront / door from mid-room (check view)
    "4963": dict(loc=(1.90, 2.70, 1.50), rot=(90.0, 0.0, 168.0), lens=26.0, sensor=34.6, portrait=True),
    "4965": dict(loc=(2.10, 0.05, 1.45), rot=(90.0, 0.0, 23.0), lens=26.0, sensor=34.6, portrait=False),
}
scn = bpy.context.scene
results = {}
for key in args.views.split(","):
    c = CAMS[key]
    cd = bpy.data.cameras.new("cam_" + key)
    cd.lens = c["lens"]
    cd.sensor_width = c["sensor"]
    cd.sensor_fit = "AUTO"
    cd.clip_start = 0.05
    co = bpy.data.objects.new("cam_" + key, cd)
    scn.collection.objects.link(co)
    co.location = c["loc"]
    co.rotation_euler = Euler([math.radians(v) for v in c["rot"]])
    if args.no_render:
        continue
    r = args.res
    res = (int(r * 3 / 4), r) if c["portrait"] else (r, int(r * 3 / 4))
    L.setup_render(scn, resolution=res, samples=args.samples, exposure=args.exposure)
    scn.camera = co
    out = os.path.join(LIB, "previews", f"arch_{key}{args.tag}.png")
    scn.render.filepath = out
    t1 = time.time()
    bpy.ops.render.render(write_still=True)
    results[key] = round(time.time() - t1, 1)
    print("rendered", out, results[key], "s")
if args.save:
    # ---- reusable sections as collection assets (not linked to the scene so they don't render here)
    def section(cname, desc, tags, fn):
        c = bpy.data.collections.new(cname)
        fn(c)
        c.asset_mark()
        c.asset_data.description = desc
        for t in tags:
            c.asset_data.tags.new(t)
        c.use_fake_user = True
        return c
    section("SFO_Sec_LatticeWall_3m", "Teak triangle lattice (3.0 x 2.55 m, seed 29, moss infills) over sculpted "
            "stone tile wall with black base. Wall face on local x=0 plane, room toward +X.",
            ["lattice", "wall", "moss", "teak", "stone"],
            lambda c: (A.tiled_wall((0, 3.0), (0, 0), 2.65, collection=c, name="sec.lat_wall"),
                       A.lattice_wall((0, 3.0), (0, 0), 0.10, 2.65, seed=29, collection=c, name="sec.lattice")))
    section("SFO_Sec_SlatWall_Straight_2m", "Oak acoustic slat wall 2.0 x 2.65 m (40 mm slats @ 60 mm on black "
            "backing, joint at 1.10 m). Face toward -Y.", ["slat", "wall", "oak", "acoustic"],
            lambda c: A.slat_wall([(2.0, 0.0), (0.0, 0.0)], 2.65, joint_z=1.10, collection=c,
                                  name="sec.slat_straight"))
    section("SFO_Sec_SlatWall_Curved_Bench", "Curved oak slat wall (3.6 m chord, 0.55 m sagitta) with black-topped "
            "oak bench plinth.", ["slat", "curved", "bench", "oak"],
            lambda c: (A.slat_wall(A.arc_points((0, 0), (0, 3.6), 0.55), 2.65, joint_z=1.10, collection=c,
                                   name="sec.slat_curved"),
                       A.curved_bench(A.sub_path(A.offset_polyline(A.arc_points((0, 0), (0, 3.6), 0.55), 0.039),
                                                 0.2, 3.0), round_start=True, collection=c, name="sec.bench")))
    section("SFO_Sec_Storefront_4m", "Black aluminium storefront 4.0 x 2.65 m with door (0.95 x 2.30), transom, "
            "frosted band to 1.10 m. Room side +Y.", ["storefront", "glass", "door", "frame"],
            lambda c: A.storefront((0, 0), (4.0, 0), 2.65, collection=c, name="sec.storefront"))
    def _soffit(c):
        poly = [(0, 0), (4, 0), (4, 3), (0, 3)]
        d = A.soffit_with_cove(poly, collection=c, name="sec.soffit",
                               outer=[(-0.15, -0.15), (4.15, -0.15), (4.15, 3.15), (-0.15, 3.15)])
        A.acoustic_ceiling(d["field_poly"], 2.95, collection=c, name="sec.ceiling")
        L.led_cove(d["led_path"], collection=c, name="sec.cove")
    section("SFO_Sec_SoffitCove_4x3", "4 x 3 m room ceiling: 0.5 m drywall soffit at 2.65 with concealed 2700 K LED "
            "cove (area-light segments) and 2x2 ft acoustic field at 2.95.", ["ceiling", "soffit", "cove", "led"],
            _soffit)
    for cn, desc, tags in (("SFO_Room_Shell", "Complete SFO Club work-room shell (architecture.build_room)",
                            ["room", "shell", "sfo"]),
                           ("SFO_Room_Lighting", "Lighting rig for the room: LED cove + 5 downlights + exterior glow",
                            ["lighting", "rig", "cove", "downlight"])):
        c = bpy.data.collections.get(cn)
        c.asset_mark(); c.asset_data.description = desc
        for t in tags:
            c.asset_data.tags.new(t)
    bpy.ops.wm.save_as_mainfile(filepath=args.save, compress=True)
    print("saved", args.save)
print(json.dumps(results))
