import sys, time
sys.path[:0] = ["/home/user/m21", "/home/user/m21/lib"]
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
import main_cube_bookcase as CB
for s in range(int(sys.argv[-2]), int(sys.argv[-1])):
    r = CB.layout_boxes(4.162, 0.05, 1.30, seed=s)
    print(s, len(r), [ (round(b-a,2), round(d-c,2)) for a,b,c,d in r])
t=time.time()
root = CB.build()
print("build s", time.time()-t, root["n_boxes"])
for c in root.children: print(c.name, len(c.data.polygons) if c.data else 0)
print(CB.trough_info(root))
print(CB.shelf_slots(root)[0])
