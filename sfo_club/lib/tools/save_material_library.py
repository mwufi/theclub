"""Build every material, asset-mark it, save lib/blend/sfo_materials.blend.
usage: /opt/bvenv/bin/python save_material_library.py"""
import os, sys
LIB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, LIB)
import bpy
import materials as M

bpy.ops.wm.read_factory_settings(use_empty=True)
M.build_all()
M.mark_assets()
path = os.path.join(LIB, "blend", "sfo_materials.blend")
os.makedirs(os.path.dirname(path), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
print("saved", path, len(bpy.data.materials), "materials", len(bpy.data.node_groups), "groups")
for m in bpy.data.materials:
    print(" ", m.name, bool(m.asset_data), len(m.asset_data.tags) if m.asset_data else 0)
