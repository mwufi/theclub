import sys,os,json; sys.argv=['x','--lib','/root/work/lib','--q2','/root/q2','--render','','--lighting','legacy']
exec(open('/root/q2/build_scene_q2.py').read())
import mathutils
def ray(cam, u, v, W, H):
    # u,v pixel in photo (top-left)
    fr=[cam.matrix_world @ c for c in cam.data.view_frame(scene=scn)]  # tr, br, bl, tl
    scn.render.resolution_x, scn.render.resolution_y = W, H
    fr=[cam.matrix_world @ c for c in cam.data.view_frame(scene=scn)]
    tr,br,bl,tl=fr; x=u/W; y=v/H
    p=tl.lerp(tr,x).lerp(bl.lerp(br,x),y)
    o=cam.matrix_world.translation; d=(p-o).normalized(); t=(3.14-o.z)/d.z; return o+d*t
bpy.context.view_layer.update(); cam=bpy.data.objects['cam_4964']
for (u,v) in [(400,355),(493,415),(627,420),(213,240)]:
    print('FIX', u,v, [round(c,2) for c in ray(cam,u,v,900,1200)])
for (u,v) in [(0,0),(580,0),(0,290),(580,290),(290,150)]:
    print('CORNER', u,v, [round(c,2) for c in ray(cam,u,v,900,1200)])
