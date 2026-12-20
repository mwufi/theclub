"""Render the 5 IES profiles side by side on a white wall + floor (each fixture 0.45 m off the wall, 2.7 m up).
usage: /opt/bvenv/bin/python ies_demo.py OUT.png"""
import sys, math
sys.path.insert(0, "/home/claude/work/lib")
import bpy, lighting as L
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
m = bpy.data.materials.new("white"); m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.75, 0.75, 0.75, 1)
m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
names = list(L.IES_PROFILES)
W = 1.6 * len(names)
for loc, rot, size in (((W / 2, 0, 0), (0, 0, 0), (W, 3)), ((W / 2, 0, 1.5), (math.pi / 2, 0, 0), (W, 3))):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object; o.scale = (size[0], size[1], 1); o.data.materials.append(m)
for i, n in enumerate(names):
    x = 0.8 + 1.6 * i
    L.ies_light((x, -0.45, 2.7), profile=n, lumens=900, kelvin=3000, rotation_z=math.pi / 2, name=n)
L.world_fill(strength=0.0)
cd = bpy.data.cameras.new("c"); cd.lens = 24
c = bpy.data.objects.new("c", cd); s.collection.objects.link(c); s.camera = c
c.location = (W / 2, -6.2, 1.4); c.rotation_euler = (math.radians(88), 0, 0)
L.setup_render(s, resolution=(960, 360), samples=32, exposure=1.0, white_balance_k=None)
s.render.filepath = sys.argv[-1]
bpy.ops.render.render(write_still=True)
