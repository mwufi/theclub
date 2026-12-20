import sys, time, math; sys.path.insert(0, "/home/claude/w/lib")
import bpy
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
import stone_wall as SW
out = sys.argv[sys.argv.index("--")+1]; res=int(sys.argv[sys.argv.index("--")+2]); spp=int(sys.argv[sys.argv.index("--")+3])
r = SW.build_stone_wall((0, 0), (1.2, 0), 1.0, base_height=0.0, name="w")
scn = bpy.context.scene
cd = bpy.data.cameras.new("c"); cd.lens = 24; cd.sensor_width = 34.6
cam = bpy.data.objects.new("c", cd); scn.collection.objects.link(cam)
cam.location = (0.35, 0.22, 0.52)
cam.rotation_euler = (Vector((0.62, 0, 0.48)) - cam.location).to_track_quat("-Z","Y").to_euler()
scn.camera = cam
ld = bpy.data.lights.new("a", "AREA"); ld.size = 1.2; ld.size_y = 0.05; ld.energy = 22; ld.color=(1,0.85,0.68)
lo = bpy.data.objects.new("a", ld); scn.collection.objects.link(lo); lo.location = (0.6, 0.3, 1.3)
lo.rotation_euler = (math.radians(-25), 0, 0)
w = bpy.data.worlds.new("w"); scn.world = w; w.use_nodes=True; w.node_tree.nodes["Background"].inputs[1].default_value=0.25
w.node_tree.nodes["Background"].inputs[0].default_value=(0.9,0.8,0.7,1)
scn.render.engine="CYCLES"; scn.cycles.samples=spp; scn.cycles.use_denoising=True; scn.cycles.device="CPU"
scn.cycles.use_guiding=True
scn.render.resolution_x=res; scn.render.resolution_y=int(res*0.75)
scn.view_settings.view_transform="AgX"; scn.view_settings.exposure=-0.3
scn.render.filepath=out; t=time.time()
bpy.ops.render.render(write_still=True); print("time", time.time()-t)
