import sys, math; sys.path.insert(0, "/home/claude/w/lib")
import bpy, numpy as np
from mathutils import Vector
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
import plants_real as PR, lighting as L
side = sys.argv[-1]
acc = PR.Acc()
P = 3
p = np.array([[0, y, 0] for y in (-0.012, 0, 0.012)], float)
dv = np.tile([1.0, 0, 0], (P, 1)); nrm = np.tile([0, 0, 1.0], (P, 1)); T = np.tile([0, 1.0, 0], (P, 1))
PR.pinnae(acc, p, dv, nrm, T, np.full(P, 0.035), np.full(P, 0.008), np.array([0.2, 0.6, 0.9]), np.full(P, 0.5),
          sag=np.zeros(P), fold=np.full(P, 0.2))
root = bpy.data.objects.new("r", None); bpy.context.scene.collection.objects.link(root)
acc.finish("pinna", root)
scn = bpy.context.scene
z = 0.06 if side == "top" else -0.06
cd = bpy.data.cameras.new("c"); cd.lens = 50; cd.clip_start = 0.001
co = bpy.data.objects.new("c", cd); scn.collection.objects.link(co); co.location = (0.018, 0, z)
co.rotation_euler = (Vector((0.018, 0, 0)) - co.location).to_track_quat("-Z", "Y").to_euler(); scn.camera = co
ld = bpy.data.lights.new("l", "AREA"); ld.energy = 0.25; ld.size = 0.1
lo = bpy.data.objects.new("l", ld); scn.collection.objects.link(lo); lo.location = (0.018, 0.02, z * 1.5)
lo.rotation_euler = (Vector((0.018, 0, 0)) - lo.location).to_track_quat("-Z", "Y").to_euler()
L.setup_render(scn, resolution=(600, 450), samples=32, exposure=0, white_balance_k=None)
scn.render.filepath = f"/home/claude/w/out/pinna_{side}.png"
bpy.ops.render.render(write_still=True)
