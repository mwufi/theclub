import sys, time, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
import main_fern_planters as M
c = bpy.context.scene.collection
for fn, kw in ((M.ledge_trough, dict(length=1.2)), (M.bookcase_crown, dict(length=1.2, box=True)),
               (M.tall_planter_box, dict(length=1.0)), (M.buffet_palm, {}), (M.succulent_bowl, {}), (M.buffet_fern, {})):
    t = time.time()
    r = fn((0, 0, 0), 0.0, c, **kw)
    nv = sum(len(o.data.vertices) for o in bpy.data.objects if o.parent == r and o.type == "MESH")
    print(fn.__name__, f"{time.time()-t:.1f}s", nv, "verts")
