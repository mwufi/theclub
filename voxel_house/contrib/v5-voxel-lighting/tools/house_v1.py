"""V3 house built with V1's blocks.build_layout(), lit by a V5 preset.
Usage: python house_v1.py -- day|evening|golden <camera name> out.png [res] [spp] [kw-dict]"""
import sys, os, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.environ.get("SFO_LIB", "/home/claude/lib"))
sys.path.insert(0, os.environ.get("V1_DIR", "/mnt/project-files/voxel_house/contrib/v1-block-kit"))
import bpy
import blocks as B
import voxel_lighting as VL
from testroom import camera
HOUSE = os.environ.get("LAYOUT", "/mnt/project-files/voxel_house/contrib/v3-house-design/layout/house.json")
argv = sys.argv[sys.argv.index("--") + 1:]
preset, cam, out = argv[0], argv[1], argv[2]
res = int(argv[3]) if len(argv) > 3 else 960; spp = int(argv[4]) if len(argv) > 4 else 64
kw = eval(argv[5]) if len(argv) > 5 else {}
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc = bpy.context.scene
t0 = time.time()
r = B.build_layout(HOUSE, seed=0, lights=True, cameras=False)
lay = VL.load_layout(HOUSE)
# stand-in exterior ground until V6
gm = VL._principled("stand_ground", (0.10, 0.12, 0.06), rough=0.95)
coll = r["collection"]; S = 150
VL._mesh("ground", [(-S, -S, 0.995), (S, -S, 0.995), (S, S, 0.995), (-S, S, 0.995)], [(0, 1, 2, 3)], gm, coll)
camera(lay, cam)
VL.render_config(sc, "preview", (res, int(res * 2 / 3)), samples=spp)
rig = VL.apply_preset("voxel_" + preset, sc, lay, **kw)
print("RIG", rig.get("exposure"), rig.get("sun_azimuth"), "build", round(time.time() - t0, 1), r["stats"])
sc.render.filepath = out; sc.render.image_settings.file_format = "PNG"
t1 = time.time(); bpy.ops.render.render(write_still=True); print("RENDER_S", round(time.time() - t1, 1))
