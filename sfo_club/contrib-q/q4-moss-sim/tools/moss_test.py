import sys, time, math
sys.path.insert(0, "/home/claude/work/lib")
import bpy
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
import moss
t=time.time()
c = moss.build_prototypes(0)
print("protos", len(c.objects), [ (o.name, len(o.data.polygons)) for o in c.objects], time.time()-t)
ng = moss._scatter_group(c)
print([ (s.name, s.identifier) for s in ng.interface.items_tree])
# vertical triangle in XZ plane facing -Y
tri=[(-0.4,0,0.0),(0.4,0,0.0),(0.0,0,0.7)]
t=time.time()
ob = moss.build_moss_panel(tri, depth=0.045, density=float(sys.argv[-2]) if len(sys.argv)>2 else 1.0, seed=3, normal=(0,-1,0))
print("panel", ob["moss_instances"], ob["moss_area_m2"], time.time()-t)
dg = bpy.context.evaluated_depsgraph_get()
n=0
for inst in dg.object_instances:
    if inst.is_instance: n+=1
print("instances", n)
# wall + light + cam
bpy.ops.mesh.primitive_plane_add(size=3, location=(0,0.001,0.35), rotation=(math.pi/2,0,0))
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); bpy.context.scene.collection.objects.link(cam)
cam.data.lens=24; cam.data.sensor_width=34.6
cam.location=(0.15,-0.55,-0.05)
cam.rotation_euler=(Vector((0,0,0.33))-cam.location).to_track_quat("-Z","Y").to_euler()
bpy.context.scene.camera=cam
L = bpy.data.objects.new("L", bpy.data.lights.new("L","AREA")); bpy.context.scene.collection.objects.link(L)
L.data.energy=150; L.data.size=0.6; L.location=(0.0,-0.9,1.6); L.rotation_euler=(Vector((0,0,0.3))-L.location).to_track_quat("-Z","Y").to_euler()
L.data.color=(1,0.85,0.7)
w=bpy.data.worlds.new("w"); bpy.context.scene.world=w; w.use_nodes=True
w.node_tree.nodes["Background"].inputs[1].default_value=0.3
s=bpy.context.scene; s.render.engine="CYCLES"; s.cycles.device="CPU"; s.cycles.samples=int(sys.argv[-1]) if len(sys.argv)>3 else 32
s.render.resolution_x=800; s.render.resolution_y=600; s.cycles.use_denoising=True
s.view_settings.view_transform="AgX"
s.render.filepath="/tmp/moss_test.png"
t=time.time(); bpy.ops.render.render(write_still=True); print("render", time.time()-t)
cam.location=(0.05,-0.18,0.25); cam.data.lens=50
cam.rotation_euler=(Vector((0.0,0,0.33))-cam.location).to_track_quat("-Z","Y").to_euler()
s.render.filepath="/tmp/moss_macro.png"; bpy.ops.render.render(write_still=True)
