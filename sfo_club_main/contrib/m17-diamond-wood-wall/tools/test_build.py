import sys, time
sys.path[:0] = ["/home/claude/m17", "/home/claude/m17/lib"]
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
import main_diamond_wood_wall as DW
t=time.time()
root = DW.build(seed=17)
print("build s", time.time()-t, dict(root.items()))
for o in root.children:
    if o.type=="MESH": print(o.name, len(o.data.polygons))
bpy.ops.wm.save_as_mainfile(filepath="/home/claude/m17/out/test.blend")
