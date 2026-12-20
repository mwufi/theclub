"""V6 previews: stand-in block room with a window wall looking out at the exterior.
/opt/bvenv/bin/python tools/preview.py [--res 960] [--samples 64] [--cams window,wide,detail] [--out previews]"""
import argparse, math, os, sys, time
import bpy
from mathutils import Vector
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, "/home/claude/lib"); sys.path.insert(0, HERE)
import materials as M, lighting as L, exterior as X

ap = argparse.ArgumentParser()
ap.add_argument("--res", type=int, default=960); ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--cams", default="window,wide,detail"); ap.add_argument("--out", default=os.path.join(HERE, "previews"))
ap.add_argument("--elev", type=float, default=28); ap.add_argument("--az", type=float, default=215)
ap.add_argument("--exposure", type=float, default=-4.0); ap.add_argument("--hair", type=int, default=1)
ap.add_argument("--layout", default=None); ap.add_argument("--tag", default=""); ap.add_argument("--blend", default=None)
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])

sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
SIZE = (14, 10, 10)

def box(name, p0, p1, m):
    me = X._cube_mesh("unit_cube_standin")
    ob = bpy.data.objects.new(name, me)
    ob.location = p0; ob.scale = [b - c for b, c in zip(p1, p0)]
    X._set_obj_mat(ob, m); sc.collection.objects.link(ob); return ob

# ---- stand-in house (V3 layout not delivered yet): 1-block limestone walls, window wall on y=0
stone = X.mat("stone_rough"); floor = M.get("wood_cabinet_oak"); plaster = M.get("drywall_white")
box("foundation", (0, 0, 0), (14, 10, 1), stone)
box("wall_n", (0, 9, 1), (14, 10, 6), stone)
box("wall_w", (0, 0, 1), (1, 10, 6), stone)
box("wall_e", (13, 0, 1), (14, 10, 6), stone)
box("wall_s_l", (1, 0, 1), (4, 1, 6), stone); box("wall_s_r", (10, 0, 1), (13, 1, 6), stone)
box("wall_s_top", (4, 0, 4), (10, 1, 6), stone)
box("roof", (0, 0, 6), (14, 10, 7), stone)
box("floor", (1, 1, 1), (13, 9, 1.02), floor)
box("ceiling", (1, 1, 5.0), (13, 9, 6), plaster)
dark = M.get("wood_desk_walnut")
for x in (4, 6, 8, 10):
    box(f"mullion{x}", (x - 0.125 if 4 < x < 10 else (x if x == 4 else x - 0.25), 0.375, 1), ((x + 0.125) if 4 < x < 10 else (x + 0.25 if x == 4 else x), 0.625, 4), dark)
box("transom_lo", (4, 0.375, 1), (10, 0.625, 1.12), dark)
box("transom_hi", (4, 0.375, 3.88), (10, 0.625, 4), dark)
glass = M.get("glass_clear")
for x0 in (4, 6, 8):
    box(f"pane{x0}", (x0 + 0.1, 0.47, 1.12), (x0 + 1.9, 0.53, 3.88), glass)

info = X.build_exterior(a.layout, radius=60, seed=0, elevation=a.elev, azimuth=a.az, grass_hair=bool(a.hair),
                         keep_clear=[(-16, -38, 8), (7, -9, 5)])
L.window_fill([((7, 1.0, 2.5), (6, 3), (0, 1))], watts_per_m2=0.0)  # placeholder rig hook (V5 owns interior light)

L.setup_render(sc, "preview", resolution=(a.res, int(a.res * 9 / 16)), samples=a.samples, exposure=a.exposure,
               white_balance_k=None)
sc.cycles.use_light_tree = True
try: sc.cycles.use_guiding = True
except Exception: pass
sc.cycles.sample_clamp_indirect = 10.0

def cam(name, loc, look, lens):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.clip_end = 3000
    ob = bpy.data.objects.new(name, cd); sc.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob

trees = info["trees"]["trees"]; plan = info["plan"]
# nearest tree in front of the window (y < 0) for the detail shot
front = [(t, (t[0] + plan["i0"] - 7) ** 2 + (t[1] + plan["j0"] + 4) ** 2) for t in trees if t[1] + plan["j0"] < -4]
ta, tb, tsp = min(front, key=lambda x: x[1])[0] if front else trees[0]
tx, ty, tz = ta + plan["i0"] + 0.5, tb + plan["j0"] + 0.5, plan["h"][ta, tb] + 1
cams = {
    "window": cam("cam_window", (7.0, 8.4, 2.65), (7.0, -30.0, 2.9), 24),
    "wide": cam("cam_wide", (-16.0, -38.0, 13.0), (7.0, 2.0, 3.0), 28),
    "detail": cam("cam_detail", (tx + 5.5, ty + 4.0, tz + 1.6), (tx, ty, tz + 2.6), 28),
    "edge": cam("cam_edge", (7.6, -0.9, 1.45), (6.2, -3.2, 0.9), 35),
}
if a.blend:
    bpy.ops.wm.save_as_mainfile(filepath=a.blend)
os.makedirs(a.out, exist_ok=True)
for n in a.cams.split(","):
    sc.camera = cams[n]
    sc.render.filepath = os.path.join(a.out, f"v6_{n}{a.tag}.png")
    t = time.time(); bpy.ops.render.render(write_still=True)
    print(f"[v6] rendered {n} in {time.time() - t:.0f} s")
