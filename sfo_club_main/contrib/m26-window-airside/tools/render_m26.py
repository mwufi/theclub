"""Preview renders for M26. Usage:
  /opt/bvenv/bin/python tools/render_m26.py <view> <out.png> [resx] [spp]
views: 4992, 4987 (M0-matched cameras, in context), hero_guard, hero_head, airside, rail
Context (in-context views only): M2 coffered ceiling, M4 tile columns, M12 club chairs, a dark bar stand-in.
Paths: LIB = SFO library, CTX = folder with the M2/M4/M12 modules, M0 = m0-plan-measure.
"""
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.environ.get("SFO_LIB", "/mnt/project-files/sfo_club/lib")
CTX = os.environ.get("M26_CTX", "/mnt/project-files/sfo_club_main/contrib")
M0 = os.environ.get("M0_DIR", "/mnt/project-files/sfo_club_main/contrib/m0-plan-measure")
sys.path[:0] = [HERE, LIB, CTX, os.path.join(CTX, "m2-coffered-ceiling"), os.path.join(CTX, "m4-columns"),
                os.path.join(CTX, "M12-leather-club-chairs")]

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import main_window_airside as W  # noqa: E402

view = sys.argv[1]
out = sys.argv[2]
resx = int(sys.argv[3]) if len(sys.argv) > 3 else 960
spp = int(sys.argv[4]) if len(sys.argv) > 4 else 64
t0 = time.time()

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
ctx = bpy.data.collections.new("context")
sc.collection.children.link(ctx)
in_context = view in ("4992", "4987", "hero_guard", "airside")


def simple(name, rgb, rough=0.5, metal=0.0):
    return W._simple(name, rgb, rough=rough, metal=metal)


def add_box(name, x0, x1, y0, y1, z0, z1, mat):
    import bmesh
    bm = bmesh.new()
    W._box(bm, x0, x1, y0, y1, z0, z1)
    return W._finish(bm, name, [mat], None, ctx)


# ---------------------------------------------------------------- M26 itself
roots = W.place_in_room(collection=None, seed=26, sky_strength=4.0, fill=False, view=(view != "rail"))

# ---------------------------------------------------------------- context
if in_context:
    floor = simple("ctx_porcelain", (0.23, 0.22, 0.21), rough=0.35)
    add_box("ctx_floor", -21.0, 6.0, -2.0, 24.0, -0.3, 0.0, floor)
    ceil = W.mat_white_wall()
    add_box("ctx_ceiling", -21.0, 6.0, -2.0, 24.0, 3.45, 3.50, ceil)
    add_box("ctx_soffit", -20.88, -20.37, 5.7, 22.0, 2.95, 3.45, ceil)
    add_box("ctx_mural_wall", -21.0, -5.6, 5.7, 6.0, 0.0, 3.2, simple("ctx_mural", (0.35, 0.36, 0.30), 0.8))
    add_box("ctx_back_wall", -21.0, -8.0, 22.0, 22.3, 0.0, 3.2, simple("ctx_tile_green", (0.025, 0.04, 0.035), 0.3))
    add_box("ctx_bar", -19.6, -10.2, 21.0, 21.7, 0.0, 1.07, simple("ctx_bar_dark", (0.08, 0.08, 0.08), 0.4))
    try:
        import main_coffered_ceiling as CC
        CC.coffered_ceiling(location=(-15.0, 14.25, 0.0), rotation_z=0.0, collection=ctx, seed=7, nx=5, ny=13,
                            pitch=(2.15, 1.15), z0=2.9, ceiling_z=3.45, fascia_sides="SNWE",
                            column_cells=[(1, 4), (1, 9)], column_stubs=False)
    except Exception as e:
        print("M2 context skipped:", e)
    try:
        import main_columns as MC
        for (x, y) in ((-18.5, 13.7), (-18.5, 19.5)):
            MC.build_tile_column(location=(x, y, 0.0), rotation_z=0.0, collection=ctx, seed=3, height=3.0,
                                 rib_res=4)
    except Exception as e:
        print("M4 context skipped:", e)
    try:
        import main_leather_club_chairs as LC
        k = 0
        for yy in (8.0, 9.6, 11.2, 15.8, 17.4):
            for xx, rz in ((-19.7, -math.pi / 2), (-17.0, math.pi / 2)):
                LC.club_chair(location=(xx, yy, 0.0), rotation_z=rz, collection=ctx, seed=k, color="cream", res=0.5)
                k += 1
    except Exception as e:
        print("M12 context skipped:", e)
    # downlights in the white band
    import lighting as Lt
    for y in range(7, 22, 3):
        Lt.downlight((-20.6, y + 0.5, 2.93), lumens=900, kelvin=3000, beam=70, name=f"ctx_dl{y}", collection=ctx)
    for xx in range(-8, 6, 3):
        for yy in range(0, 23, 3):
            Lt.downlight((xx, yy, 3.43), lumens=1100, kelvin=3000, beam=70, name=f"ctx_dlg{xx}_{yy}", collection=ctx)

if view == "rail":
    # IMG_4978 stand-in: nook floor, the white marble ledge with a fern trough behind the banquette, the stair void
    # dropping to reception, the diamond wood wall (plain walnut) along y = -0.8, and the far concourse glass
    floor = simple("ctx_porcelain", (0.23, 0.22, 0.21), rough=0.35)
    add_box("ctx_nook_floor", 6.0, 12.0, -0.8, 5.5, -0.3, 0.0, floor)
    add_box("ctx_ledge", 11.3, 11.95, -0.8, 5.0, 0.0, 0.78, simple("ctx_marble", (0.80, 0.80, 0.78), 0.2))
    add_box("ctx_trough_soil", 11.35, 11.9, -0.8, 5.0, 0.78, 0.80, simple("ctx_soil", (0.05, 0.035, 0.02), 0.9))
    add_box("ctx_void_floor", 12.0, 16.0, -5.0, 5.5, -4.9, -4.6, simple("ctx_lobby_floor", (0.18, 0.18, 0.19), 0.3))
    add_box("ctx_wood_wall", 6.0, 16.0, -1.1, -0.8, -4.6, 3.2, simple("ctx_walnut", (0.30, 0.17, 0.09), 0.45))
    add_box("ctx_ceiling", 6.0, 16.0, -1.1, 5.5, 3.0, 3.05, W.mat_white_wall())
    add_box("ctx_void_ceiling", 12.0, 16.0, -5.0, 5.5, 3.2, 3.25, W.mat_white_wall())
    add_box("ctx_far_wall", 16.0, 16.3, -5.0, 5.5, -4.6, 3.2, simple("ctx_far_white", (0.75, 0.75, 0.73), 0.7))
    import lighting as Lt
    for yy in (0.5, 2.5, 4.5):
        Lt.downlight((9.5, yy, 2.98), lumens=900, kelvin=3000, beam=70, name=f"ctx_rdl{yy}", collection=ctx)
        Lt.downlight((14.0, yy, 3.18), lumens=1500, kelvin=3000, beam=70, name=f"ctx_vdl{yy}", collection=ctx)
    W.glass_guard(path=[(0.0, 0.0), (10.0, 0.0)], location=(16.0, -5.0, 0.0), rotation_z=math.pi / 2, height=3.2,
                  shoe=False, panel_w=1.5)   # stand-in for the window beyond the void

# ---------------------------------------------------------------- camera
cam = bpy.data.cameras.new("cam")
co = bpy.data.objects.new("cam", cam)
sc.collection.objects.link(co)
sc.camera = co
cam.sensor_fit = "HORIZONTAL"
cam.sensor_width = 36.0
resy = int(resx * 0.75)


def photo_cam(img, dC=(0, 0, 0)):
    p = json.load(open(M0 + "/plan.json"))["cameras"][img]
    R = np.load(M0 + f"/cams/{img}_R.npy")
    C = np.array(p["C"]) + np.array(dC)
    Wd, H = p["image_size"]
    M3 = Matrix(((R[0, 0], -R[0, 1], -R[0, 2]), (R[1, 0], -R[1, 1], -R[1, 2]), (R[2, 0], -R[2, 1], -R[2, 2])))
    co.matrix_world = Matrix.Translation(Vector(C)) @ M3.to_4x4()
    cam.lens = p["f_px"] / Wd * 36.0


def look(loc, tgt, lens):
    co.location = loc
    co.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cam.lens = lens


exposure = 0.0
if view == "4992":
    photo_cam("IMG_4992")
elif view == "4987":
    photo_cam("IMG_4987", (6.6, 0.2, 0.0))
elif view == "hero_guard":
    look((-19.75, 13.05, 1.30), (-21.0, 14.3, 0.95), 30)
    exposure = -0.8
elif view == "hero_head":
    look((-20.0, 15.0, 1.9), (-21.0, 15.9, 2.80), 40)
elif view == "airside":
    look((-20.6, 14.0, 1.6), (-40.0, 13.0, -2.5), 24)
    exposure = -2.2
elif view == "rail":
    look((8.3, 0.2, 1.45), (12.2, 3.2, 0.95), 30)
    W.overcast_sky(strength=0.6)
cam.clip_end = 8000

# ---------------------------------------------------------------- render
r = sc.render
r.engine = "CYCLES"
r.resolution_x, r.resolution_y = resx, resy
r.filepath = out
r.image_settings.file_format = "PNG"
cy = sc.cycles
cy.device = "CPU"
cy.samples = spp
cy.use_denoising = True
cy.use_light_tree = True
try:
    cy.use_guiding = True
except Exception:
    pass
cy.max_bounces = 8
cy.transmission_bounces = 8
cy.transparent_max_bounces = 16
cy.caustics_reflective = False
cy.caustics_refractive = False
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Base Contrast"
sc.view_settings.exposure = 1.6 + exposure
try:
    sc.view_settings.white_balance_temperature = 3450.0
    sc.view_settings.use_white_balance = True
except Exception:
    pass
print(f"build {time.time() - t0:.1f}s")
bpy.ops.render.render(write_still=True)
print(f"total {time.time() - t0:.1f}s -> {out}")
