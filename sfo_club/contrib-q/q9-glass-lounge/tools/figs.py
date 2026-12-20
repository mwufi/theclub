import sys, math; sys.path.insert(0, "/home/claude/w/lib")
import bpy, random
bpy.ops.wm.read_factory_settings(use_empty=True)
import lounge_v2 as LV, lighting as L
from mathutils import Vector
c=bpy.context.scene.collection; rng=random.Random(4)
for i,p in enumerate(["stand","phone","walk","sit","stand","sit"]):
    x=i*0.9-2.2
    if p=="sit": LV.lounge_chair_v2((x,0,0),0,c)
    LV.figure((x,0,0),0 if i<5 else 0.6,p,1.75 if i!=4 else 1.15,rng,c,bag=["backpack",None,"suitcase",None,None,"backpack"][i])
fl=bpy.data.meshes.new("f"); fl.from_pydata([(-9,-9,0),(9,-9,0),(9,9,0),(-9,9,0)],[],[(0,1,2,3)])
c.objects.link(bpy.data.objects.new("f",fl))
w=bpy.data.worlds.new("w"); bpy.context.scene.world=w; w.use_nodes=True; w.node_tree.nodes["Background"].inputs[1].default_value=0.4
ld=bpy.data.lights.new("k","AREA"); ld.energy=800; ld.size=3; lo=bpy.data.objects.new("k",ld); lo.location=(2,-4,4); lo.rotation_euler=(0.8,0,0.4); c.objects.link(lo)
cd=bpy.data.cameras.new("c"); cd.lens=40; co=bpy.data.objects.new("c",cd); c.objects.link(co); co.location=(0.3,-5.5,1.5)
co.rotation_euler=(Vector((0,0,0.85))-co.location).to_track_quat("-Z","Y").to_euler(); bpy.context.scene.camera=co
L.setup_render(bpy.context.scene,resolution=(900,450),samples=32,exposure=0.0,white_balance_k=None)
bpy.context.scene.render.filepath="/home/claude/q9/out/figs.png"; bpy.ops.render.render(write_still=True)
