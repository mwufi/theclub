"""6x6x4 test vignette with every block and sub-block type. Usage:
   /opt/bvenv/bin/python tools/vignette.py [out.png] [res] [samples] [cam=wide|close] [merge=0|1]"""
import sys, os, time, json, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.dirname(HERE)]
import bpy
import blocks as B
from mathutils import Vector

out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/vig.png"
res = int(sys.argv[2]) if len(sys.argv) > 2 else 960
spp = int(sys.argv[3]) if len(sys.argv) > 3 else 64
cam = sys.argv[4] if len(sys.argv) > 4 else "wide"
merge = len(sys.argv) > 5 and sys.argv[5] == "1"

# palette chars -> block ids
pal = {".": "air", "P": "oak_planks", "D": "dark_planks", "L": "oak_log", "R": "stone_rough", "S": "stone_smooth",
       "C": "stone_carved", "B": "brick", "T": "clay_tile", "Q": "quartz", "W": "wool_white", "G": "wool_grey",
       "g": "glass", "M": "moss_block", "l": "leaves", "E": "packed_earth", "I": "iron", "a": "lantern", "H": "hearth"}
# rows are y = 0..5 (front -> back), chars x = 0..5 (left -> right); back wall y=5, left wall x=0
layers = [
    ["SSPPPT", "SSPPPT", "EEPPDD", "EEGGDD", "SSGGDD", "RRRRRR"],      # k=0 floor
    ["L....Q", "R.....", "R....M", "H....l", "B.....", "LBggBL"],      # k=1
    ["L....a", "R.....", "C.....", "C.....", "B.....", "LBggBL"],      # k=2
    ["L.....", "R.....", "C.....", "I.....", "I...L.", "LWWGGL"],      # k=3
]
lay = {"size": [6, 6, 4], "palette": pal, "layers": layers,
       "subblocks": [
           {"type": "stair", "at": [1, 1, 1], "facing": "-x", "block": "oak_planks"},
           {"type": "stair", "at": [1, 0, 1], "facing": "-x", "block": "oak_planks"},
           {"type": "slab", "at": [2, 3, 1], "block": "stone_smooth"},
           {"type": "slab", "at": [3, 3, 1], "block": "stone_smooth"},
           {"type": "slab", "at": [4, 1, 1], "half": "top", "block": "dark_planks"},
           {"type": "post", "at": [4, 1, 1], "height": 0.5, "width": 0.18, "block": "oak_log"},
           {"type": "post", "at": [4, 4, 1], "block": "oak_log"},
           {"type": "post", "at": [4, 4, 2], "block": "oak_log"},
           {"type": "pane", "at": [3, 1, 1], "facing": "+x", "block": "glass"},
           {"type": "fence", "at": [2, 0, 1], "block": "dark_planks"},
           {"type": "fence", "at": [3, 0, 1], "block": "dark_planks"},
           {"type": "fence", "at": [4, 0, 1], "block": "dark_planks"},
           {"type": "slab", "at": [5, 0, 1], "block": "iron"},
       ],
       "hearths": [{"at": [0, 3, 1], "facing": "+x"}],
       "cameras": [{"name": "cam_wide", "loc": [7.4, -2.6, 4.6], "look_at": [2.4, 2.9, 1.5], "lens_mm": 28},
                   {"name": "cam_close", "loc": [6.25, -0.75, 2.75], "look_at": [5.05, 0.45, 2.05], "lens_mm": 40}]}
json.dump(lay, open(os.path.join(os.path.dirname(HERE), "vignette_layout.json"), "w"), indent=1)

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene
t0 = time.time()
r = B.build_layout(lay, seed=1, merge=merge)
print("BUILD", json.dumps({k: v for k, v in r["stats"].items() if k != "objects"}), "s", round(time.time() - t0, 2))
for k, v in r["stats"]["objects"].items():
    print("  ", k, v)

# lighting: sky gradient + low sun through the back window + soft fill from camera side
sys.path.insert(0, "/home/claude/lib")
import lighting as Lg
Lg.sky_world(strength=0.6)
sd = bpy.data.lights.new("sun", "SUN"); sd.energy = 3.5; sd.angle = math.radians(1.0)
sd.color = Lg.kelvin_to_rgb(5200)
sun = bpy.data.objects.new("sun", sd); sc.collection.objects.link(sun)
sun.rotation_euler = (math.radians(58), 0, math.radians(200))
Lg.setup_render(sc, "preview", resolution=(res, int(res * 0.72)), samples=spp, exposure=0.0, white_balance_k=5000)
sc.cycles.use_light_tree = True
try:
    sc.cycles.use_guiding = True
except Exception:
    pass
sc.camera = bpy.data.objects["cam_" + cam]
sc.render.filepath = out
t1 = time.time()
bpy.ops.render.render(write_still=True)
print("RENDER", round(time.time() - t1, 1), "s ->", out)
