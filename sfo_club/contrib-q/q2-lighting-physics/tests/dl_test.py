import sys, math; sys.path.insert(0,'/root/work/lib'); sys.path.insert(0,'/root/q2')
import bpy, numpy as np, lighting_physical as LP
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene; s.render.engine='CYCLES'; s.cycles.max_bounces=0
# floor + ceiling plane with hole
def plane(z, size, flip):
    v=[(-size,-size,z),(size,-size,z),(size,size,z),(-size,size,z)]
    f=[(0,1,2,3)] if not flip else [(3,2,1,0)]
    me=bpy.data.meshes.new('p'); me.from_pydata(v,[],f); ob=bpy.data.objects.new('p',me); s.collection.objects.link(ob)
    m=bpy.data.materials.new('w'); m.use_nodes=True; m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(0.8,0.8,0.8,1); me.materials.append(m)
    return ob
fl=plane(0,5,False)
ce=plane(3.0,5,True); ce.name='arch.ceiling'; ce['sfo_kind']='acoustic_ceiling'
r=LP.downlight_fixture((0,0,3.0))
mod=LP.cut_ceiling_holes([(0,0)],0.049)
dg=bpy.context.evaluated_depsgraph_get(); print('ceiling polys after boolean', len(ce.evaluated_get(dg).data.polygons))
lux,ext=LP.illuminance_map(s, z_cam=2.5, px_per_m=8, samples=64, bounds=(-2,2,-2,2))
c=lux.shape[0]//2; print('lux centre', lux[c-1:c+1,c-1:c+1].mean(), 'expected', r['ies']['peak_cd']/9)
print('lux at 1m', lux[c, c+8], 'row', np.round(lux[c, c::2]))
