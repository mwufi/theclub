"""Render the lighting presets on the room shell (blend/sfo_architecture.blend).
usage: python test_presets.py OUTDIR [variants] [--res 480 --samples 48 --views 4964]"""
import sys, os, time, json, argparse
LIB = "/home/claude/work/lib"; sys.path.insert(0, LIB)
import bpy
import lighting as L
ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("variants", nargs="?", default="legacy,night,night_ies,day")
ap.add_argument("--res", type=int, default=480); ap.add_argument("--samples", type=int, default=48)
ap.add_argument("--views", default="4964")
a = ap.parse_args(sys.argv[1:])
os.makedirs(a.out, exist_ok=True)
times = {}
for var in a.variants.split(","):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(LIB, "blend/sfo_architecture.blend"))
    scn = bpy.context.scene
    room = bpy.data.collections["SFO_Room_Shell"]
    if var == "legacy":
        pass                                     # lighting as saved in the blend (apply_room_lighting)
    else:
        L.clear_lighting(scn)
        if var == "night":
            L.preset_lounge_night_warm(room)
        elif var == "night_ies":
            L.preset_lounge_night_warm(room, ies_profile="downlight_wide")
        elif var == "day":
            L.preset_daylight_overcast(room)
        elif var == "generic":                   # no room hooks: derive from scene bounds
            L.preset_lounge_night_warm(None)
    for v in a.views.split(","):
        cam = bpy.data.objects["cam_" + v]
        r = a.res
        portrait = v != "4965"
        res = (int(r * 3 / 4), r) if portrait else (r, int(r * 3 / 4))
        wb = scn.view_settings.white_balance_temperature if scn.view_settings.use_white_balance else None
        L.setup_render(scn, resolution=res, samples=a.samples, exposure=scn.view_settings.exposure,
                       white_balance_k=wb, look=scn.view_settings.look)
        scn.camera = cam
        if var != "legacy":
            L.preset_photo_match_iphone(scn, cam)
        scn.render.filepath = os.path.join(a.out, f"{var}_{v}.png")
        t = time.time(); bpy.ops.render.render(write_still=True); times[f"{var}_{v}"] = round(time.time() - t, 1)
        print("done", var, v, times[f"{var}_{v}"], flush=True)
print(json.dumps(times))
