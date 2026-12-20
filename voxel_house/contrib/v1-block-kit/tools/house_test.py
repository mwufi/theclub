"""Build V3's house.json with blocks.py and render cameras (simple sun + sky; V5 owns real lighting).
   /opt/bvenv/bin/python tools/house_test.py <house.json> <outdir> [res] [spp] [cam,cam...]"""
import sys, os, time, json, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.dirname(HERE), "/home/claude/lib"]
import bpy
import blocks as B
import lighting as Lg
path, outdir = sys.argv[1], sys.argv[2]
res = int(sys.argv[3]) if len(sys.argv) > 3 else 960
spp = int(sys.argv[4]) if len(sys.argv) > 4 else 32
cams = sys.argv[5].split(",") if len(sys.argv) > 5 else None
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene
r = B.build_layout(path, seed=0)
st = r["stats"]
print("BUILD", json.dumps({k: v for k, v in st.items() if k != "objects"}))
for k, v in st["objects"].items():
    if not k.startswith("VOX_lantern"):
        print("  ", k, v)
Lg.sky_world(strength=1.0)
sd = bpy.data.lights.new("sun", "SUN"); sd.energy = 4.0; sd.angle = math.radians(0.8); sd.color = Lg.kelvin_to_rgb(5000)
sun = bpy.data.objects.new("sun", sd); sc.collection.objects.link(sun)
sun.rotation_euler = (math.radians(55), 0, math.radians(-25))      # light travels +y (from the south window wall)
Lg.setup_render(sc, "preview", resolution=(res, int(res * 0.625)), samples=spp, exposure=float(os.environ.get("EXPO", 2.0)), white_balance_k=4800)
sc.cycles.use_light_tree = True
try:
    sc.cycles.use_guiding = True
except Exception:
    pass
os.makedirs(outdir, exist_ok=True)
for c in r["cameras"]:
    if cams and c.name not in cams:
        continue
    sc.camera = c
    sc.render.filepath = os.path.join(outdir, "house_%s.png" % c.name)
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print("RENDER", c.name, round(time.time() - t, 1), "s")
