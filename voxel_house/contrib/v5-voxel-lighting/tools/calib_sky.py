"""Measure horizontal irradiance of the Blender 5.3 MULTIPLE_SCATTERING sky (disc off) and of its sun disc,
per sun elevation. Output: JSON table used by voxel_lighting.SKY_TABLE."""
import bpy, math, json, os, sys, numpy as np
sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
me = bpy.data.meshes.new("p"); S=50
me.from_pydata([(-S,-S,0),(S,-S,0),(S,S,0),(-S,S,0)],[],[(0,1,2,3)])
ob = bpy.data.objects.new("p", me); sc.collection.objects.link(ob)
m = bpy.data.materials.new("w"); nt=m.node_tree
for n in list(nt.nodes): nt.nodes.remove(n)
d=nt.nodes.new("ShaderNodeBsdfDiffuse"); d.inputs[0].default_value=(1,1,1,1)
o=nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(d.outputs[0],o.inputs[0]); me.materials.append(m)
cd=bpy.data.cameras.new("c"); cd.type="ORTHO"; cd.ortho_scale=1
cam=bpy.data.objects.new("c",cd); cam.location=(0,0,5); sc.collection.objects.link(cam); sc.camera=cam
w=bpy.data.worlds.new("sky"); sc.world=w; nt=w.node_tree
for n in list(nt.nodes): nt.nodes.remove(n)
sky=nt.nodes.new("ShaderNodeTexSky"); bg=nt.nodes.new("ShaderNodeBackground"); wo=nt.nodes.new("ShaderNodeOutputWorld")
nt.links.new(sky.outputs[0],bg.inputs[0]); nt.links.new(bg.outputs[0],wo.inputs[0])
sky.sky_type="MULTIPLE_SCATTERING"
r=sc.render; r.engine="CYCLES"; cy=sc.cycles; cy.device="CPU"; cy.use_denoising=False; cy.use_adaptive_sampling=False
r.resolution_x=r.resolution_y=8; r.image_settings.file_format="OPEN_EXR"; sc.view_settings.view_transform="Standard"
cy.max_bounces=0
def meas(spp):
    cy.samples=spp; r.filepath="/tmp/cal.exr"; bpy.ops.render.render(write_still=True)
    img=bpy.data.images.load("/tmp/cal.exr"); px=np.array(img.pixels[:]).reshape(-1,4)[:,:3]; bpy.data.images.remove(img)
    return px.mean(0)*math.pi
out={}
for el in [1,2,4,6,8,10,15,20,30,45,60,90]:
    sky.sun_elevation=math.radians(el)
    sky.sun_disc=False; e_sky=meas(64)
    sky.sun_disc=True; e_all=meas(2048)
    e_sun=(e_all-e_sky)/max(math.sin(math.radians(el)),1e-3)  # normal irradiance of disc
    out[el]=dict(sky=e_sky.tolist(), sun_normal=e_sun.tolist())
    print(el, e_sky, e_sun, flush=True)
json.dump(out, open(sys.argv[-1],"w"), indent=1)
