"""Exterior seen through V3's real window wall: V3's greybox house + V6 exterior.
/opt/bvenv/bin/python tools/v3_window.py /path/house.json /path/greybox_render.py out.png [res] [spp] [exposure]"""
import os, sys, math
import bpy
from mathutils import Vector
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, "/home/claude/lib"); sys.path.insert(0, HERE)
src, gb, outp = sys.argv[1], sys.argv[2], sys.argv[3]
RES = int(sys.argv[4]) if len(sys.argv) > 4 else 960
SPP = int(sys.argv[5]) if len(sys.argv) > 5 else 64
EXPO = float(sys.argv[6]) if len(sys.argv) > 6 else -3.0
code = open(gb).read().split("# daylight")[0]
sys.argv = [gb, src, "/tmp", str(RES), str(SPP)]
exec(compile(code, gb, "exec"))                     # V3's stand-in house geometry + its lanterns/hearth
import exterior as XT, lighting as L
XT.build_exterior(src, radius=60, seed=0, elevation=24, azimuth=200,
                  keep_clear=[(4.5, -8.0, 6.0)])
sc = bpy.context.scene
L.setup_render(sc, "preview", resolution=(RES, int(RES * 9 / 16)), samples=SPP, exposure=EXPO, white_balance_k=None)
sc.cycles.use_light_tree = True
sc.cycles.use_guiding = True
sc.cycles.sample_clamp_indirect = 10.0
cd = bpy.data.cameras.new("cam_out"); cd.lens = 18; cd.sensor_width = 36; cd.clip_end = 3000
co = bpy.data.objects.new("cam_out", cd); sc.collection.objects.link(co)
co.location = (6.2, 6.6, 2.5)
co.rotation_euler = (Vector((3.6, -20.0, 4.6)) - co.location).to_track_quat("-Z", "Y").to_euler()
sc.camera = co
sc.render.filepath = outp
bpy.ops.render.render(write_still=True)
