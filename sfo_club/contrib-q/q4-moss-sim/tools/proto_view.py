import sys, math
sys.path.insert(0, "/home/claude/work/lib")
import bpy
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
import moss
c = moss.build_prototypes(0)
obs = sorted(c.objects, key=lambda o:o.name)
picks=[0,1,4,8]
sc=bpy.context.scene
for k,i in enumerate(picks):
    o=obs[i].copy(); sc.collection.objects.link(o); o.location=(k*0.05,0,0)
    o2=obs[i].copy(); sc.collection.objects.link(o2); o2.location=(k*0.05,0.06,0)
    for ob in (o,o2):
        ob.hide_render=False
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam)
cam.data.type='ORTHO'; cam.data.ortho_scale=0.22
cam.location=(0.075,-0.25,0.12); cam.rotation_euler=(Vector((0.075,0.03,0.0))-cam.location).to_track_quat("-Z","Y").to_euler()
sc.camera=cam
L = bpy.data.objects.new("L", bpy.data.lights.new("L","SUN")); sc.collection.objects.link(L); L.data.energy=4; L.rotation_euler=(0.5,0.3,0)
w=bpy.data.worlds.new("w"); sc.world=w; w.use_nodes=True; w.node_tree.nodes["Background"].inputs[1].default_value=0.6
sc.render.engine="CYCLES"; sc.cycles.samples=16; sc.render.resolution_x=900; sc.render.resolution_y=500
sc.view_settings.view_transform="AgX"; sc.render.filepath="/tmp/protos.png"
bpy.ops.render.render(write_still=True)
