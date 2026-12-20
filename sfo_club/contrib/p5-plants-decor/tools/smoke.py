import sys, time
sys.path.insert(0, "/home/claude/sfo_club/lib")
import bpy, assets as A, decor as D
D.install()
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
def tris(root):
    dg = bpy.context.evaluated_depsgraph_get(); n = 0
    for c in root.children_recursive:
        if c.type == "MESH":
            me = c.evaluated_get(dg).to_mesh(); me.calc_loop_triangles(); n += len(me.loop_triangles); c.evaluated_get(dg).to_mesh_clear()
    return n
for name, kw in [("potted_fern", {}), ("potted_fern", dict(habit="upright", seed=4)), ("vase_ceramic", {}),
                 ("stacked_stones_decor", {}), ("book_stack", {}), ("small_framed_art", {})]:
    t = time.time(); r = A.build(name, **kw); dt = time.time() - t
    bb = [c.matrix_world @ __import__("mathutils").Vector(v) for c in r.children_recursive if c.type=="MESH" for v in c.bound_box]
    mn = [min(v[i] for v in bb) for i in range(3)]; mx = [max(v[i] for v in bb) for i in range(3)]
    print(f"{name} {kw}: {dt:.2f}s tris={tris(r)} size={[round(b-a,3) for a,b in zip(mn,mx)]} zmin={mn[2]:.3f}")
print([m.name for m in bpy.data.materials])
