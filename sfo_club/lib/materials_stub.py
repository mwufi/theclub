"""Fallback flat-colour materials so other workers can build before materials.py is done.
assets.py / architecture.py should do:  try: import materials as M  except ImportError: import materials_stub as M"""
import bpy
_C = {"stone_tile_sculpted":(.86,.83,.77),"wood_slat_oak":(.55,.36,.18),"wood_lattice_teak":(.62,.36,.18),
"wood_desk_walnut":(.32,.21,.14),"wood_cabinet_oak":(.55,.37,.2),"lvp_floor_oak":(.5,.32,.2),"carpet_grey":(.45,.45,.45),
"carpet_edge_black":(.03,.03,.03),"quartz_white":(.9,.9,.9),"acoustic_ceiling":(.85,.85,.85),"drywall_white":(.85,.85,.85),
"metal_black":(.03,.03,.03),"metal_chrome":(.9,.9,.9),"leather_black":(.02,.02,.02),"glass_clear":(1,1,1),"glass_frosted":(.9,.9,.9),
"moss_preserved":(.05,.2,.05),"print_tree_ring":(.9,.9,.9),"ceramic_white":(.85,.85,.82),"plastic_white":(.85,.85,.85),
"plastic_black":(.02,.02,.02),"fabric_black":(.02,.02,.02),"plant_leaf":(.1,.35,.08),"led_warm_emission":(1,.7,.4)}
NAMES=list(_C)
def get(name):
    m=bpy.data.materials.get(name)
    if m: return m
    m=bpy.data.materials.new(name); m.use_nodes=True
    b=m.node_tree.nodes.get("Principled BSDF"); b.inputs["Base Color"].default_value=(*_C.get(name,(.8,0,.8)),1)
    if name.startswith("metal"): b.inputs["Metallic"].default_value=1; b.inputs["Roughness"].default_value=.15
    if name.startswith("glass"): b.inputs["Transmission Weight"].default_value=1; b.inputs["Roughness"].default_value=0 if name=="glass_clear" else .35
    if name=="led_warm_emission": b.inputs["Emission Color"].default_value=(1,.7,.4,1); b.inputs["Emission Strength"].default_value=20
    return m
def build_all():
    return [get(n) for n in NAMES]
