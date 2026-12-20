"""Render the storefront view (IMG_4963) with the lounge backdrop + gradient frost.
usage: /opt/bvenv/bin/python tools/lounge_test.py [--out DIR] [--res 480] [--samples 32] [--views a,b]
       [--no-backdrop] [--save file.blend]"""
import sys, os, math, time, argparse
LIB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, LIB)
import bpy
from mathutils import Euler

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="/home/claude/out")
ap.add_argument("--res", type=int, default=480)
ap.add_argument("--samples", type=int, default=32)
ap.add_argument("--views", default="4963")
ap.add_argument("--exposure", type=float, default=1.3)
ap.add_argument("--no-backdrop", action="store_true")
ap.add_argument("--door", type=float, default=80.0)
ap.add_argument("--tag", default="")
ap.add_argument("--save", default="")
args = ap.parse_args(sys.argv[1:])

bpy.ops.wm.read_factory_settings(use_empty=True)
import architecture as A, lighting as L, backdrop as B

t0 = time.time()
room = A.build_room({"door_open_deg": args.door})
if not args.no_backdrop:
    n = B.apply_storefront_frost(bpy.data.objects["arch.storefront"])
    print("frost slots", n)
L.apply_room_lighting(room, exposure=args.exposure, exterior=args.no_backdrop)
if not args.no_backdrop:
    B.build_lounge_backdrop(None, lights=os.environ.get("NOLIGHT") is None)
print("build %.1fs" % (time.time() - t0))

CAMS = {
    "4963": dict(loc=(1.45, 1.85, 1.45), rot=(92.0, 0.0, 170.0), lens=26.0, portrait=True),
    "v65": dict(loc=(4.9, 2.6, 1.45), rot=(90.0, 0.0, 160.0), lens=26.0, portrait=True),
    "wide": dict(loc=(1.2, 0.6, 1.6), rot=(88.0, 0.0, 180.0), lens=18.0, portrait=False),
}
scn = bpy.context.scene
for key in args.views.split(","):
    c = CAMS[key]
    cd = bpy.data.cameras.new("cam_" + key)
    cd.lens, cd.sensor_width, cd.clip_start = c["lens"], 34.6, 0.05
    co = bpy.data.objects.new("cam_" + key, cd)
    scn.collection.objects.link(co)
    co.location = c["loc"]
    co.rotation_euler = Euler([math.radians(v) for v in c["rot"]])
    r = args.res
    res = (int(r * 3 / 4), r) if c["portrait"] else (r, int(r * 3 / 4))
    L.setup_render(scn, resolution=res, samples=args.samples, exposure=args.exposure)
    scn.camera = co
    scn.render.filepath = os.path.join(args.out, f"lounge_{key}{args.tag}.png")
    t1 = time.time()
    bpy.ops.render.render(write_still=True)
    print("rendered", key, round(time.time() - t1, 1))
if args.save:
    bpy.ops.wm.save_as_mainfile(filepath=args.save, compress=True)
