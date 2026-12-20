import bpy, numpy as np, math, sys
def run(mode):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene; s.render.engine='CYCLES'; s.cycles.samples=64; s.cycles.use_denoising=False
    s.cycles.max_bounces=0
    s.render.resolution_x=s.render.resolution_y=16
    bpy.ops.mesh.primitive_plane_add(size=20); fl=bpy.context.object
    m=bpy.data.materials.new('w'); m.use_nodes=True; m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(1,1,1,1)
    m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=1; fl.data.materials.append(m)
    if mode=='mesh':
        bpy.ops.mesh.primitive_plane_add(size=0.2, location=(0,0,1), rotation=(math.pi,0,0)); e=bpy.context.object
        em=bpy.data.materials.new('e'); em.use_nodes=True; nt=em.node_tree; nt.nodes.clear()
        o=nt.nodes.new('ShaderNodeOutputMaterial'); n=nt.nodes.new('ShaderNodeEmission'); n.inputs[1].default_value=100.0
        nt.links.new(n.outputs[0],o.inputs[0]); e.data.materials.append(em); e.visible_camera=False
    else:
        ld=bpy.data.lights.new('a','AREA'); ld.size=0.2; ld.energy=100*0.04; ob=bpy.data.objects.new('a',ld); s.collection.objects.link(ob); ob.location=(0,0,1)
    cd=bpy.data.cameras.new('c'); cd.type='ORTHO'; cd.ortho_scale=0.2; c=bpy.data.objects.new('c',cd); s.collection.objects.link(c); c.location=(0,0,0.5); s.camera=c
    s.view_settings.view_transform='Standard'
    s.render.image_settings.file_format='OPEN_EXR'; s.render.filepath=f'/tmp/cal_{mode}.exr'
    bpy.ops.render.render(write_still=True)
    im=bpy.data.images.load(f'/tmp/cal_{mode}.exr'); p=np.array(im.pixels[:]).reshape(-1,4)[:,0].mean(); return p
a=run('mesh'); b=run('area'); print('MESH',a,'AREA',b,'ratio',a/b, 'expected lambert E=S*A/(pi h^2)*... radiance', 100*0.04/math.pi/1/math.pi)
