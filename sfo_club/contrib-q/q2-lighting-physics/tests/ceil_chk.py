import sys,os,json; sys.argv=['x','--lib','/root/work/lib','--q2','/root/q2','--render','']
exec(open('/root/q2/build_scene_q2.py').read())
ce=bpy.data.objects['arch.ceiling']; dg=bpy.context.evaluated_depsgraph_get(); me=ce.evaluated_get(dg).data
zs=[(ce.matrix_world@v.co).z for v in me.vertices]; print('CEIL z', min(zs), max(zs), 'orig', ce.matrix_world.translation.z, [m.name for m in ce.modifiers])
for n in ('smoke_detector','ceiling_diffuser_square'):
    for o in bpy.data.objects:
        if o.name.startswith(n): print(n, o.location.z); break
orig=sum(p.area for p in ce.data.polygons)
down=sum(p.area for p in me.polygons if p.normal.z<-0.9)
print('CEIL area orig', orig, 'eval down', down, 'diff', orig-down, 'expected', 5*3.14159*0.049**2)
import mathutils
for i,(x,y) in enumerate(ARCH.DOWNLIGHTS_MEASURED):
    ok,loc,n,idx,ob,mat=scn.ray_cast(dg, mathutils.Vector((x,y,1.5)), mathutils.Vector((0,0,1)))
    print('ray up from', x,y,'hits', ob.name if ok else None, round(loc.z,3) if ok else None)
mod=ce.modifiers['downlight_holes']
print('SOLVERS', [e.identifier for e in mod.bl_rna.properties['solver'].enum_items])
for sv in [e.identifier for e in mod.bl_rna.properties['solver'].enum_items]:
    mod.solver=sv; dg=bpy.context.evaluated_depsgraph_get(); dg.update(); me=ce.evaluated_get(dg).data
    print('CEIL', sv, sum(p.area for p in me.polygons if p.normal.z<-0.9), len(me.polygons))
mod.show_viewport=False; dg.update(); me=ce.evaluated_get(dg).data
print('CEIL solid only: nonmanifold edges?', len(me.polygons))
import bmesh; bm=bmesh.new(); bm.from_mesh(me); print('CEIL nonmanifold', sum(1 for e in bm.edges if not e.is_manifold), 'boundary', sum(1 for e in bm.edges if e.is_boundary))
c=mod.object; print('CEIL cutter', c and c.name, c and [tuple(round(v,2) for v in (c.matrix_world@mathutils.Vector(b))) for b in c.bound_box][::6], c and len(c.data.polygons), c and c.users_collection)
