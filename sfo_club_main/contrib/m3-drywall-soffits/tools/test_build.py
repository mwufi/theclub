import sys, time
sys.path[:0] = ["/home/user/m3", "/home/user/m3/lib"]
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
import main_drywall_soffits as DS
t = time.time()
out = DS.install()
print("install s", round(time.time() - t, 1))
from collections import Counter
c = Counter(); polys = 0
for o in bpy.data.objects:
    c[o.type] += 1
    if o.type == "MESH": polys += len(o.data.polygons)
print(c, "polys", polys)
for k, r in out.items():
    print(k, {kk: r[kk] for kk in r.keys() if kk in ("downlights", "led_total_lm", "count")})
bpy.ops.wm.save_as_mainfile(filepath="/home/user/m3/out/test.blend")
