"""Build the current room (scene/build_scene.py), optionally swap in ceiling.py (Q8), render cameras.
usage: python render_ceiling.py --q8 1 --cams 4964,4968,ceil_up --res 800 --samples 64 --out DIR --tag _q8"""
import sys, os, runpy, argparse, time, math
ap = argparse.ArgumentParser()
ap.add_argument("--q8", type=int, default=1)
ap.add_argument("--cams", default="4964,4968,ceil_up")
ap.add_argument("--res", type=int, default=800)
ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--out", default="/root/work/out")
ap.add_argument("--tag", default="")
ap.add_argument("--texture", default="fine")
ap.add_argument("--disp", type=int, default=1)
ap.add_argument("--pix", type=float, default=1.5)
ap.add_argument("--stone-disp", type=float, default=1.5)
ap.add_argument("--save", default="")
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
WORK = "/root/work"
sys.argv = ["build_scene.py", "--lib", WORK + "/lib", "--disp", str(a.stone_disp)]
g = runpy.run_path(WORK + "/scene/build_scene.py", run_name="__main__")
import bpy
from mathutils import Vector
import lighting as L
sys.path.insert(0, WORK + "/lib")
scn = bpy.context.scene
if a.q8:
    import ceiling as C
    t = time.time()
    room = bpy.data.collections["SFO_Room_Shell"]
    out = C.install_measured(room, texture=a.texture, true_disp=bool(a.disp), pixel_size=a.pix)
    print("Q8 ceiling built in", round(time.time() - t, 2), "s; lights seated:", out.get("seated_lights"))
# extra ceiling cameras
cams = bpy.data.collections["SFO_Cameras"]
def add_cam(key, loc, tgt, lens):
    cd = bpy.data.cameras.new("cam_" + key); cd.lens = lens; cd.sensor_width = 34.6; cd.clip_start = 0.03
    co = bpy.data.objects.new("cam_" + key, cd); cams.objects.link(co); co.location = loc
    co.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); co["portrait"] = False
add_cam("ceil_up", (1.25, 3.05, 1.62), (1.95, 4.95, 3.14), 26.0)       # like the IMG_4964 top-left crop
add_cam("ceil_macro", (1.62, 4.30, 2.55), (1.59, 4.02, 3.14), 30.0)    # speaker-strobe + tile texture
add_cam("ceil_diffuser", (2.20, 4.95, 2.30), (2.05, 5.80, 3.14), 30.0)  # diffuser / smoke / soffit edge
add_cam("spk", (1.80, 4.55, 2.75), (1.846, 4.71, 3.13), 35.0)
add_cam("strobe", (1.55, 4.25, 2.80), (1.588, 4.02, 3.13), 35.0)
add_cam("dl", (3.55, 5.05, 2.65), (3.65, 5.36, 3.13), 35.0)
if a.save:
    bpy.ops.wm.save_as_mainfile(filepath=a.save, compress=True)
os.makedirs(a.out, exist_ok=True)
for key in a.cams.split(","):
    co = bpy.data.objects["cam_" + key]
    r = a.res
    res = (int(r * 3 / 4), r) if co.get("portrait") else (r, int(r * 3 / 4))
    L.setup_render(scn, resolution=res, samples=a.samples, exposure=1.4, white_balance_k=3500.0)
    scn.view_settings.white_balance_tint = -12.0
    scn.cycles.use_guiding = True
    scn.camera = co
    scn.render.filepath = os.path.join(a.out, f"{key}{a.tag}.png")
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print("rendered", key, round(time.time() - t, 1), flush=True)
