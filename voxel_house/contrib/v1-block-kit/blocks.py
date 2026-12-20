"""V1 block-kit: turn a voxel layout (voxel_house SPEC layout format) into clean Blender geometry.

    import sys; sys.path[:0] = [LIB, V1_DIR]
    import blocks as B
    objs = B.build_layout("house.json", seed=0)          # or a dict in the SPEC format
    B.build_block("oak_planks", (2, 3, 1))               # one block, e.g. for a swatch

What it builds (one collection per layout):
  * VOX_shell     all opaque full blocks as ONE welded multi-material mesh. Faces between two opaque blocks are
                  culled; faces toward air / glass / leaves / lantern are kept. One quad per exposed block face on the
                  integer lattice (watertight, no T-junctions) + a Bevel modifier (default 4 mm, 2 segments, angle
                  limited) so every convex AND concave block edge gets a real rounded chamfer. Coplanar neighbours stay
                  flat: block joints are a shader job (VOX_BlockInfo -> seams), so materials decide if a 1 m joint shows.
  * VOX_sub       sub-blocks (slab, stair, post, pane, fence) as one multi-material mesh, each piece with <=0.3 deg
                  tilt + tiny offset jitter, bevelled the same way. Faces lying flat against an opaque block are culled.
  * VOX_glass     window units for 'glass' cells: one continuous pane (real 2 x 3 mm thick glass sheet) per connected
                  window, with a timber frame only on the window perimeter.
  * VOX_leaves    leaf cells: dense clusters of real leaf cards (no alpha) around a dark twig core.
  * VOX_lantern_* lantern cells: blackened iron cage + glass + candle/LED with a real point light; hangs from a solid
                  block above, else stands on the floor.
  * VOX_hearth_*  hearth cells: stone firebox open toward the room, sooty cavity, logs, ember bed (emissive).

Per-block variation: every shell/sub face carries attributes the materials can read with an Attribute node
  block_rand  (float 0..1, hash of cell + seed)      block_cell (vector, integer cell coords)
  block_type  (int, index into BLOCK_TYPES)
and the node group VOX_BlockInfo recomputes the same values from position alone (so it also works on any mesh, merged or
not) plus Local (0..1 position inside the block) and Seam (0 at a block joint -> 1 one seam-width away).
add_block_variation(mat, ...) injects tone/roughness jitter and optional joint grooves into ANY Principled material.

Materials: BLOCK_MATERIALS maps block id -> material name / callable. If V2's block_materials.py is importable its
get(block_id) wins; otherwise library stand-ins (materials.py) are used.
"""
import json
import math
import os
import random
import sys
import time

import bpy
import bmesh
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
LIB_CANDIDATES = [os.environ.get("SFO_LIB", ""), "/home/claude/lib", "/mnt/project-files/sfo_club/lib"]
for _p in LIB_CANDIDATES:
    if _p and os.path.exists(os.path.join(_p, "materials.py")):
        if _p not in sys.path:
            sys.path.insert(0, _p)
        break
import materials as M  # noqa: E402

# ----------------------------------------------------------------------------------------------- block table
BLOCK_TYPES = ["air", "oak_planks", "dark_planks", "oak_log", "stone_rough", "stone_smooth", "stone_carved", "brick",
               "clay_tile", "quartz", "wool_white", "wool_grey", "glass", "moss_block", "leaves", "packed_earth",
               "iron", "lantern", "hearth"]
# cells that do NOT hide their neighbours' faces (you can see past them)
NON_CULLING = {"air", "glass", "leaves", "lantern"}
# cells built by a special builder instead of the shell
SPECIAL = {"glass", "leaves", "lantern", "hearth"}

BEVEL_WIDTH = 0.004      # m (SPEC: 3-6 mm)
BEVEL_SEGMENTS = 2
TILT_JITTER_DEG = 0.3


def _register_type(block_id):
    if block_id not in BLOCK_TYPES:
        BLOCK_TYPES.append(block_id)
    return BLOCK_TYPES.index(block_id)


# ----------------------------------------------------------------------------------------------- materials
def _copy_lib(name, new_name, **params):
    """Library material copy with param:* overrides (RGB as hex str)."""
    m = bpy.data.materials.get(new_name)
    if m:
        return m
    m = M.get(name).copy()
    m.name = new_name
    for k, v in params.items():
        nd = m.node_tree.nodes.get("param:" + k)
        if nd is None:
            continue
        if isinstance(v, str):
            nd.outputs[0].default_value = M.srgb(v)
        else:
            nd.outputs[0].default_value = v
    return m


def _simple(name, color, rough=0.6, noise_scale=6.0, noise_amt=0.15, bump=0.3, metal=0.0, brick=None):
    """Quick procedural stand-in (Principled + noise tone + bump; optional brick pattern)."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = noise_scale
    nz.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    col = M.srgb(color)
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = noise_amt
    mix.inputs["A"].default_value = col
    nt.links.new(nz.outputs["Color"], mix.inputs["B"])
    out_col = mix.outputs["Result"]
    height = nz.outputs["Fac"]
    if brick:
        br = nt.nodes.new("ShaderNodeTexBrick")
        br.inputs["Scale"].default_value = 1.0
        br.inputs["Brick Width"].default_value = brick[0]
        br.inputs["Row Height"].default_value = brick[1]
        br.inputs["Mortar Size"].default_value = 0.01
        br.inputs["Color1"].default_value = col
        br.inputs["Color2"].default_value = tuple(c * 0.8 for c in col[:3]) + (1,)
        br.inputs["Mortar"].default_value = M.srgb("b8b0a2")
        box = nt.nodes.new("ShaderNodeGroup")
        M._groups()
        box.node_tree = bpy.data.node_groups["SFO_BoxCoords"]
        nt.links.new(box.outputs["UVW"], br.inputs["Vector"])
        mix2 = nt.nodes.new("ShaderNodeMix")
        mix2.data_type = "RGBA"
        mix2.blend_type = "MULTIPLY"
        mix2.inputs["Factor"].default_value = 1.0
        nt.links.new(br.outputs["Color"], mix2.inputs["A"])
        nt.links.new(out_col, mix2.inputs["B"])
        out_col = mix2.outputs["Result"]
        height = br.outputs["Fac"]
    nt.links.new(out_col, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = bump
    bp.inputs["Distance"].default_value = 0.002
    nt.links.new(height, bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    m.diffuse_color = col
    return m


def _emission(name, kelvin=1900.0, strength=4.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    bb = nt.nodes.new("ShaderNodeBlackbody")
    bb.inputs[0].default_value = kelvin
    nt.links.new(bb.outputs[0], em.inputs["Color"])
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return m


def _embers(name="vox_embers"):
    """Ember bed: dark char with glowing cracks (blackbody 1100-1500 K)."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.02, 0.018, 0.016, 1)
    b.inputs["Roughness"].default_value = 0.9
    tc = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 30.0
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.inputs["From Min"].default_value = 0.0
    ramp.inputs["From Max"].default_value = 0.06
    ramp.inputs["To Min"].default_value = 1.0
    ramp.inputs["To Max"].default_value = 0.0
    nt.links.new(vor.outputs["Distance"], ramp.inputs["Value"])
    bb = nt.nodes.new("ShaderNodeBlackbody")
    bb.inputs[0].default_value = 1300.0
    b.inputs["Emission Color"].default_value = (1, 1, 1, 1)
    nt.links.new(bb.outputs[0], b.inputs["Emission Color"])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = 6.0
    nt.links.new(ramp.outputs["Result"], mul.inputs[0])
    nt.links.new(mul.outputs[0], b.inputs["Emission Strength"])
    return m


def window_glass(base=None, shadow_tint=(0.86, 0.9, 0.88)):
    """Architectural-pane version of a glass material: camera/glossy rays see the real refractive glass, shadow rays
    pass through with ~88 % transmittance (Fresnel + absorption of 6 mm float glass). Without it Cycles (caustics
    off) blocks ALL direct sun/sky light behind a window. Works on any glass material (library or V2): returns a copy
    named '<name>_pane'."""
    base = base or M.get("glass_clear")
    if base.get("vox_pane"):
        return base
    name = base.name + "_pane"
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = base.copy()
    m.name = name
    m["vox_pane"] = 1
    nt = m.node_tree
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
    src = out.inputs["Surface"].links[0].from_socket
    lp = nt.nodes.new("ShaderNodeLightPath")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (*shadow_tint, 1.0)
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Shadow Ray"], mx.inputs["Fac"])
    nt.links.new(src, mx.inputs[1])
    nt.links.new(tr.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    return m


def _standin(block_id):
    """Library-based stand-ins until V2 delivers block materials."""
    S = {
        "oak_planks": lambda: _copy_lib("lvp_floor_oak", "vox_oak_planks", plank_width=0.2, plank_length=1.0, roughness=0.5),
        "dark_planks": lambda: _copy_lib("wood_desk_walnut", "vox_dark_planks"),
        "oak_log": lambda: _copy_lib("wood_lattice_teak", "vox_oak_log"),
        "stone_rough": lambda: _simple("vox_stone_rough", "a39d90", rough=0.85, noise_scale=9, noise_amt=0.35, bump=0.8),
        "stone_smooth": lambda: _simple("vox_stone_smooth", "cfc6b4", rough=0.6, noise_scale=4, noise_amt=0.12, bump=0.15),
        "stone_carved": lambda: M.get("stone_tile_sculpted"),
        "brick": lambda: _simple("vox_brick", "8a4a34", rough=0.8, noise_amt=0.25, bump=0.6, brick=(0.25, 0.0625)),
        "clay_tile": lambda: _simple("vox_clay_tile", "b5653d", rough=0.55, noise_amt=0.2, bump=0.4, brick=(0.25, 0.25)),
        "quartz": lambda: M.get("quartz_white"),
        "wool_white": lambda: _copy_lib("carpet_grey", "vox_wool_white", light_color="eae6dc", dark_color="cfc8b8"),
        "wool_grey": lambda: M.get("carpet_grey"),
        "moss_block": lambda: M.get("moss_preserved"),
        "leaves": lambda: M.get("plant_leaf"),
        "packed_earth": lambda: _simple("vox_packed_earth", "6b5238", rough=0.95, noise_scale=14, noise_amt=0.4, bump=1.0),
        "iron": lambda: M.get("metal_black"),
        "glass": lambda: M.get("glass_clear"),
        "hearth": lambda: _simple("vox_hearth_stone", "9b9385", rough=0.85, noise_amt=0.3, bump=0.6, brick=(0.5, 0.25)),
        "window_frame": lambda: _copy_lib("wood_desk_walnut", "vox_window_frame"),
        "soot": lambda: _simple("vox_soot", "1b1917", rough=0.95, noise_amt=0.5, bump=0.5),
        "embers": _embers,
        "candle_flame": lambda: _emission("vox_candle_flame", 1900.0, 30.0),
        "wax": lambda: _simple("vox_wax", "efe6d2", rough=0.4, noise_amt=0.03, bump=0.05),
    }
    if block_id in S:
        return S[block_id]()
    return _simple("vox_" + block_id, "808080")


BLOCK_MATERIALS = {}     # block id -> material name or callable returning a material (V2 fills / overrides)
_V2 = None


def _v2():
    """Import V2's block_materials if delivered (contrib/v2-block-materials/block_materials.py)."""
    global _V2
    if _V2 is None:
        _V2 = False
        for d in [os.environ.get("VOX_V2", ""), os.path.join(HERE, "..", "v2-block-materials"),
                  "/mnt/project-files/voxel_house/contrib/v2-block-materials"]:
            if d and os.path.exists(os.path.join(d, "block_materials.py")):
                sys.path.insert(0, os.path.abspath(d))
                try:
                    import block_materials
                    _V2 = block_materials
                except Exception as e:     # don't let a half-finished V2 break the build
                    print("[blocks] V2 block_materials import failed, using stand-ins:", e)
                break
    return _V2


def material_for(block_id, use_v2=True):
    v = BLOCK_MATERIALS.get(block_id)
    if v is not None:
        return v() if callable(v) else (bpy.data.materials.get(v) or M.get(v))
    v2 = _v2() if use_v2 else False
    if v2:
        try:
            m = v2.get(block_id)
            if m is not None:
                return m
        except Exception:
            pass
    m = _standin(block_id)
    if block_id in BLOCK_TYPES or block_id in ("window_frame",):
        add_block_variation(m, **VARIATION.get(block_id, {}))
    return m


# per-block jitter / joint settings used on stand-ins (V2 materials can call add_block_variation themselves)
VARIATION = {
    "stone_rough": dict(tone=0.10, seam_depth=0.003, seam_width=0.006, seam_darken=0.35),
    "stone_smooth": dict(tone=0.05, seam_depth=0.0015, seam_width=0.003),
    "quartz": dict(tone=0.02, rough=0.02, seam_depth=0.0008, seam_width=0.0015),
    "wool_white": dict(tone=0.03, seam_depth=0.002, seam_width=0.008, seam_darken=0.15),
    "wool_grey": dict(tone=0.04, seam_depth=0.002, seam_width=0.008, seam_darken=0.15),
    "packed_earth": dict(tone=0.12),
    "oak_planks": dict(tone=0.05),
    "dark_planks": dict(tone=0.05),
}


# ----------------------------------------------------------------------------------------------- shader helpers
def block_info_group():
    """VOX_BlockInfo: per-block values from position (works on merged or unmerged meshes).
    Outputs: Cell (integer block coords), Rand (0..1 hash of cell + Seed), Local (0..1 inside the block),
    Seam (0 on a block joint in the face plane, 1 at >= Seam Width away)."""
    g = bpy.data.node_groups.get("VOX_BlockInfo")
    if g:
        return g
    g = bpy.data.node_groups.new("VOX_BlockInfo", "ShaderNodeTree")
    g.description = "Per-voxel cell, random value, local coords and joint distance (1 block = 1 m)."
    M._iface(g, "Seed", "INPUT", "NodeSocketFloat", 0.0)
    M._iface(g, "Seam Width", "INPUT", "NodeSocketFloat", 0.003)
    for n, t in (("Cell", "NodeSocketVector"), ("Rand", "NodeSocketFloat"), ("Local", "NodeSocketVector"),
                 ("Seam", "NodeSocketFloat")):
        M._iface(g, n, "OUTPUT", t)
    nt = g.nodes
    L = g.links.new
    gin, gout = nt.new("NodeGroupInput"), nt.new("NodeGroupOutput")
    tc = nt.new("ShaderNodeTexCoord")
    geo = nt.new("ShaderNodeNewGeometry")
    # true normal -> object space; step half a block inward to find the owning cell
    vt = nt.new("ShaderNodeVectorTransform")
    vt.vector_type = "NORMAL"
    vt.convert_from, vt.convert_to = "WORLD", "OBJECT"
    L(geo.outputs["True Normal"], vt.inputs[0])
    sc = nt.new("ShaderNodeVectorMath"); sc.operation = "SCALE"; sc.inputs["Scale"].default_value = -0.02
    L(vt.outputs[0], sc.inputs[0])
    inside = nt.new("ShaderNodeVectorMath"); inside.operation = "ADD"
    L(tc.outputs["Object"], inside.inputs[0]); L(sc.outputs[0], inside.inputs[1])
    cell = nt.new("ShaderNodeVectorMath"); cell.operation = "FLOOR"
    L(inside.outputs[0], cell.inputs[0])
    loc = nt.new("ShaderNodeVectorMath"); loc.operation = "SUBTRACT"
    L(tc.outputs["Object"], loc.inputs[0]); L(cell.outputs[0], loc.inputs[1])
    wn = nt.new("ShaderNodeTexWhiteNoise"); wn.noise_dimensions = "4D"
    L(cell.outputs[0], wn.inputs["Vector"]); L(gin.outputs["Seed"], wn.inputs["W"])
    # seam: distance to the nearest block boundary along the two in-plane axes
    absn = nt.new("ShaderNodeVectorMath"); absn.operation = "ABSOLUTE"
    L(vt.outputs[0], absn.inputs[0])
    fr = nt.new("ShaderNodeVectorMath"); fr.operation = "FRACTION"
    L(tc.outputs["Object"], fr.inputs[0])
    sep_f = nt.new("ShaderNodeSeparateXYZ"); L(fr.outputs[0], sep_f.inputs[0])
    sep_n = nt.new("ShaderNodeSeparateXYZ"); L(absn.outputs[0], sep_n.inputs[0])
    dists = []
    for ax in ("X", "Y", "Z"):
        one_m = nt.new("ShaderNodeMath"); one_m.operation = "SUBTRACT"; one_m.inputs[0].default_value = 1.0
        L(sep_f.outputs[ax], one_m.inputs[1])
        mn = nt.new("ShaderNodeMath"); mn.operation = "MINIMUM"
        L(sep_f.outputs[ax], mn.inputs[0]); L(one_m.outputs[0], mn.inputs[1])
        # axes along the normal don't count: add |n|*10
        pen = nt.new("ShaderNodeMath"); pen.operation = "MULTIPLY_ADD"
        L(sep_n.outputs[ax], pen.inputs[0]); pen.inputs[1].default_value = 10.0
        L(mn.outputs[0], pen.inputs[2])
        dists.append(pen.outputs[0])
    m1 = nt.new("ShaderNodeMath"); m1.operation = "MINIMUM"; L(dists[0], m1.inputs[0]); L(dists[1], m1.inputs[1])
    m2 = nt.new("ShaderNodeMath"); m2.operation = "MINIMUM"; L(m1.outputs[0], m2.inputs[0]); L(dists[2], m2.inputs[1])
    dv = nt.new("ShaderNodeMath"); dv.operation = "DIVIDE"; dv.use_clamp = True
    L(m2.outputs[0], dv.inputs[0]); L(gin.outputs["Seam Width"], dv.inputs[1])
    L(cell.outputs[0], gout.inputs["Cell"]); L(wn.outputs["Value"], gout.inputs["Rand"])
    L(loc.outputs[0], gout.inputs["Local"]); L(dv.outputs[0], gout.inputs["Seam"])
    return g


def add_block_variation(mat, tone=0.06, hue=0.008, rough=0.06, seam_depth=0.0, seam_width=0.003, seam_darken=0.25,
                        seed=0.0):
    """Insert per-block tone/hue/roughness jitter (and optional joint grooves) in front of the Principled BSDF.
    Idempotent (marks the material with ['vox_variation']). seam_depth > 0 (m) adds a V-groove bump on block joints.
    Params live on Value nodes named vox:tone, vox:rough, vox:seam_depth, vox:seed for later tweaking."""
    if mat is None or not mat.use_nodes or mat.get("vox_variation"):
        return mat
    nt = mat.node_tree
    b = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b is None:
        return mat
    mat["vox_variation"] = 1
    L = nt.links.new
    info = nt.nodes.new("ShaderNodeGroup"); info.node_tree = block_info_group(); info.location = (-900, 700)
    info.inputs["Seam Width"].default_value = seam_width

    def val(name, v):
        n = nt.nodes.new("ShaderNodeValue"); n.name = n.label = name; n.outputs[0].default_value = v
        return n.outputs[0]
    L(val("vox:seed", seed), info.inputs["Seed"])
    centered = nt.nodes.new("ShaderNodeMath"); centered.operation = "SUBTRACT"
    L(info.outputs["Rand"], centered.inputs[0]); centered.inputs[1].default_value = 0.5
    # tone: value multiplier 1 + (r-.5)*2*tone
    tm = nt.nodes.new("ShaderNodeMath"); tm.operation = "MULTIPLY_ADD"
    L(centered.outputs[0], tm.inputs[0])
    t2 = nt.nodes.new("ShaderNodeMath"); t2.operation = "MULTIPLY"; L(val("vox:tone", tone), t2.inputs[0])
    t2.inputs[1].default_value = 2.0
    L(t2.outputs[0], tm.inputs[1]); tm.inputs[2].default_value = 1.0
    # seam darkening
    sd = nt.nodes.new("ShaderNodeMapRange")
    L(info.outputs["Seam"], sd.inputs["Value"])
    sd.inputs["To Min"].default_value = 1.0 - (seam_darken if seam_depth > 0 else 0.0)
    sd.inputs["To Max"].default_value = 1.0
    vm = nt.nodes.new("ShaderNodeMath"); vm.operation = "MULTIPLY"
    L(tm.outputs[0], vm.inputs[0]); L(sd.outputs["Result"], vm.inputs[1])
    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    hu = nt.nodes.new("ShaderNodeMath"); hu.operation = "MULTIPLY_ADD"
    L(centered.outputs[0], hu.inputs[0]); hu.inputs[1].default_value = 2 * hue; hu.inputs[2].default_value = 0.5
    L(hu.outputs[0], hsv.inputs["Hue"])
    L(vm.outputs[0], hsv.inputs["Value"])
    bc = b.inputs["Base Color"]
    if bc.is_linked:
        L(bc.links[0].from_socket, hsv.inputs["Color"])
    else:
        hsv.inputs["Color"].default_value = bc.default_value
    L(hsv.outputs[0], bc)
    # roughness jitter
    rs = b.inputs["Roughness"]
    ra = nt.nodes.new("ShaderNodeMath"); ra.operation = "MULTIPLY_ADD"; ra.use_clamp = True
    L(centered.outputs[0], ra.inputs[0])
    r2 = nt.nodes.new("ShaderNodeMath"); r2.operation = "MULTIPLY"; L(val("vox:rough", rough), r2.inputs[0])
    r2.inputs[1].default_value = 2.0
    L(r2.outputs[0], ra.inputs[1])
    if rs.is_linked:
        L(rs.links[0].from_socket, ra.inputs[2])
    else:
        ra.inputs[2].default_value = rs.default_value
    L(ra.outputs[0], rs)
    # joint groove: bump from Seam, chained onto the existing normal
    if seam_depth > 0:
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Distance"].default_value = 1.0
        hm = nt.nodes.new("ShaderNodeMath"); hm.operation = "MULTIPLY"
        L(info.outputs["Seam"], hm.inputs[0]); L(val("vox:seam_depth", seam_depth), hm.inputs[1])
        L(hm.outputs[0], bp.inputs["Height"])
        ns = b.inputs["Normal"]
        if ns.is_linked:
            L(ns.links[0].from_socket, bp.inputs["Normal"])
        L(bp.outputs[0], ns)
    return mat


# ----------------------------------------------------------------------------------------------- layout io
def load_layout(path_or_dict):
    if isinstance(path_or_dict, dict):
        return path_or_dict
    with open(path_or_dict) as f:
        return json.load(f)


def grid_from_layout(lay):
    """-> dict {(i,j,k): block_id} for non-air cells."""
    pal = lay["palette"]
    cells = {}
    for k, layer in enumerate(lay["layers"]):
        for j, row in enumerate(layer):
            for i, ch in enumerate(row):
                bid = pal.get(ch, "air")
                if bid != "air":
                    cells[(i, j, k)] = bid
    return cells


def _hash01(cell, seed, salt=0):
    i, j, k = cell
    h = (i * 73856093) ^ (j * 19349663) ^ (k * 83492791) ^ (int(seed) * 2654435761) ^ (salt * 97531)
    h &= 0xFFFFFFFF
    h = ((h >> 16) ^ h) * 0x45d9f3b & 0xFFFFFFFF
    h = ((h >> 16) ^ h) * 0x45d9f3b & 0xFFFFFFFF
    h = (h >> 16) ^ h
    return (h & 0xFFFFFF) / float(0xFFFFFF)


# ----------------------------------------------------------------------------------------------- helpers
DIRS = [((1, 0, 0), "+x"), ((-1, 0, 0), "-x"), ((0, 1, 0), "+y"), ((0, -1, 0), "-y"), ((0, 0, 1), "+z"),
        ((0, 0, -1), "-z")]
# CCW quad corners (unit cube) seen from outside, per face direction
FACE_CORNERS = {
    (1, 0, 0): [(1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)],
    (-1, 0, 0): [(0, 1, 0), (0, 0, 0), (0, 0, 1), (0, 1, 1)],
    (0, 1, 0): [(1, 1, 0), (0, 1, 0), (0, 1, 1), (1, 1, 1)],
    (0, -1, 0): [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)],
    (0, 0, 1): [(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)],
    (0, 0, -1): [(0, 1, 0), (1, 1, 0), (1, 0, 0), (0, 0, 0)],
}
FACING = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0), "-y": (0, -1, 0)}


def _collection(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


def _mesh_obj(name, verts, faces, mats, face_mat, coll, face_attrs=None, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for m in mats:
        me.materials.append(m)
    if face_mat:
        me.polygons.foreach_set("material_index", face_mat)
    for aname, (atype, vals) in (face_attrs or {}).items():
        a = me.attributes.new(aname, atype, "FACE")
        key = "vector" if atype == "FLOAT_VECTOR" else "value"
        flat = [c for v in vals for c in v] if atype == "FLOAT_VECTOR" else vals
        a.data.foreach_set(key, flat)
    me.validate(clean_customdata=False)
    me.update()
    if smooth:
        me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def _add_bevel(ob, width=BEVEL_WIDTH, segments=BEVEL_SEGMENTS):
    if width <= 0:
        return None
    md = ob.modifiers.new("vox_bevel", "BEVEL")
    md.width = width
    md.segments = segments
    md.limit_method = "ANGLE"
    md.angle_limit = math.radians(30)
    md.harden_normals = True
    md.miter_outer = "MITER_ARC"
    md.use_clamp_overlap = True
    return md


class _MatTable:
    def __init__(self, use_v2=True):
        self.mats, self.idx, self.use_v2 = [], {}, use_v2

    def __call__(self, block_id):
        if block_id not in self.idx:
            self.idx[block_id] = len(self.mats)
            m = material_for(block_id, self.use_v2)
            self.mats.append(window_glass(m) if block_id == "glass" else m)
        return self.idx[block_id]


# ----------------------------------------------------------------------------------------------- shell
def build_shell(cells, coll, seed=0, bevel=BEVEL_WIDTH, merge=False, use_v2=True, name="VOX_shell"):
    """All opaque full blocks -> one welded mesh with culled shared faces. merge=True dissolves coplanar faces of
    the same material into n-gons (keeps lattice vertices on their borders, so it stays watertight)."""
    solid = {c for c, b in cells.items() if b not in NON_CULLING}
    shell_cells = [c for c in cells if c in solid and cells[c] not in SPECIAL]
    vidx, verts, faces, fmat = {}, [], [], []
    a_rand, a_cell, a_type = [], [], []
    mt = _MatTable(use_v2)

    def V(p):
        i = vidx.get(p)
        if i is None:
            i = vidx[p] = len(verts)
            verts.append(p)
        return i
    for c in sorted(shell_cells):
        bid = cells[c]
        r = _hash01(c, seed)
        for d, _ in DIRS:
            n = (c[0] + d[0], c[1] + d[1], c[2] + d[2])
            if n in solid:
                continue
            faces.append([V((c[0] + q[0], c[1] + q[1], c[2] + q[2])) for q in FACE_CORNERS[d]])
            fmat.append(mt(bid))
            a_rand.append(r)
            a_cell.append(c)
            a_type.append(_register_type(bid))
    if not faces:
        return None
    ob = _mesh_obj(name, [tuple(float(x) for x in v) for v in verts], faces, mt.mats, fmat, coll,
                   {"block_rand": ("FLOAT", a_rand), "block_cell": ("FLOAT_VECTOR", a_cell),
                    "block_type": ("INT", a_type)})
    if merge:
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(0.5), use_dissolve_boundaries=False,
                                 verts=[], edges=bm.edges[:], delimit={"MATERIAL"})
        bm.to_mesh(ob.data)
        bm.free()
    _add_bevel(ob, bevel)
    return ob


# ----------------------------------------------------------------------------------------------- sub-blocks
def _box(v0, v1):
    (x0, y0, z0), (x1, y1, z1) = v0, v1
    vs = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    fs = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return vs, fs


def _prism_x(profile, x0, x1):
    """Extrude a CCW (y, z) polygon along X from x0 to x1."""
    n = len(profile)
    vs = [(x0, y, z) for y, z in profile] + [(x1, y, z) for y, z in profile]
    fs = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    for a in range(n):
        b = (a + 1) % n
        fs.append((a, b, n + b, n + a))
    return vs, fs


def _orient(vs, fs):
    """Flip a closed, consistently wound piece so its normals point outward (signed volume > 0)."""
    vol = 0.0
    for f in fs:
        a = Vector(vs[f[0]])
        for q in range(1, len(f) - 1):
            vol += a.dot(Vector(vs[f[q]]).cross(Vector(vs[f[q + 1]])))
    if vol < 0:
        fs = [tuple(reversed(f)) for f in fs]
    return vs, fs


def _rotz_about(vs, deg, cx, cy):
    """Rotate verts about Z (multiples of 90 deg exact)."""
    t = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[deg % 360]
    c, s = t
    return [(cx + (x - cx) * c - (y - cy) * s, cy + (x - cx) * s + (y - cy) * c, z) for x, y, z in vs]


FACING_DEG = {"+x": 0, "+y": 90, "-x": 180, "-y": 270}


def subblock_parts(sb, cells=None):
    """-> list of (verts, faces) in world meters for one sub-block entry.
    stair 'facing' = direction you walk UP toward (the high step is on that side). pane/fence 'facing' = normal
    of the pane / along which the fence does NOT run; fence auto-connects to neighbouring fences and solids."""
    t = sb["type"]
    i, j, k = sb["at"]
    facing = sb.get("facing", "+x")
    half = sb.get("half", "bottom")
    parts = []
    cx, cy = i + 0.5, j + 0.5
    if t == "slab":
        z0 = k + (0.5 if half == "top" else 0.0)
        parts.append(_box((i, j, z0), (i + 1, j + 1, z0 + 0.5)))
    elif t == "stair":
        # profile in a local frame where 'up' direction is +x: low tread at x in [0, .5], high at [.5, 1]
        prof_xz = [(0, 0), (1, 0), (1, 1), (0.5, 1), (0.5, 0.5), (0, 0.5)]
        if half == "top":
            prof_xz = [(0, 1), (0, 0.5), (0.5, 0.5), (0.5, 0), (1, 0), (1, 1)]
        vs, fs = _prism_x(prof_xz, 0, 1)                       # x=extrude, (y,z)=profile
        vs = [(i + y, j + x, k + z) for x, y, z in vs]         # profile x -> world x, extrude -> world y
        vs, fs = _orient(vs, fs)
        vs = _rotz_about(vs, FACING_DEG[facing], cx, cy)
        parts.append((vs, fs))
    elif t == "post":
        # V3 extension: axis x|y|z, length in blocks (from the cell's min face), align "-x,-z" pushes the section
        # to those faces of the cell. Legacy: base/height (z only).
        w = sb.get("width", 0.25)
        ax = "xyz".index(sb.get("axis", "z"))
        L = sb.get("length", sb.get("height", 1.0))
        lo = [i + 0.5 - w / 2, j + 0.5 - w / 2, k + 0.5 - w / 2]
        hi = [i + 0.5 + w / 2, j + 0.5 + w / 2, k + 0.5 + w / 2]
        base = [i, j, k]
        lo[ax] = base[ax] + (sb.get("base", 0.0) if ax == 2 else 0.0)
        hi[ax] = lo[ax] + L
        for al in [x for x in sb.get("align", "").split(",") if len(x) == 2]:
            q = "xyz".index(al[1])
            if q == ax:
                continue
            lo[q], hi[q] = (base[q], base[q] + w) if al[0] == "-" else (base[q] + 1 - w, base[q] + 1)
        parts.append(_box(tuple(lo), tuple(hi)))
    elif t == "pane":
        # facing = pane normal (+-x, +-y, +-z); align "+x"/"-z"... pushes the pane to that face, else centred
        th = sb.get("thickness", 0.0625)
        ax = "xyz".index(facing[1])
        al = sb.get("align", "")
        lo, hi = [i, j, k], [i + 1, j + 1, k + 1]
        if al.startswith("-"):
            hi[ax] = lo[ax] + th
        elif al.startswith("+"):
            lo[ax] = hi[ax] - th
        else:
            lo[ax] += 0.5 - th / 2
            hi[ax] = lo[ax] + th
        parts.append(_box(tuple(lo), tuple(hi)))
    elif t == "fence" and "axis" in sb:
        # V3 railing: runs along `axis` through the cell; newel post at the cell's min end (+ one at the run's end),
        # hand rail + mid rail; align "-y"/"+x"... pushes it to that side of the cell.
        ax = "xyz".index(sb["axis"])
        ox = 1 - ax                                       # across-axis (x<->y)
        base = [i, j, k]
        c = base[ox] + 0.5
        al = sb.get("align", "")
        if len(al) == 2 and "xyz".index(al[1]) == ox:
            c = base[ox] + (0.06 if al[0] == "-" else 0.94)

        def bx(a0, a1, half_w, z0, z1):
            lo, hi = [0, 0, z0], [0, 0, z1]
            lo[ax], hi[ax] = a0, a1
            lo[ox], hi[ox] = c - half_w, c + half_w
            return _box(tuple(lo), tuple(hi))
        a0 = base[ax]
        parts.append(bx(a0, a0 + 1, 0.045, k + 0.88, k + 1.0))       # hand rail
        parts.append(bx(a0, a0 + 1, 0.025, k + 0.45, k + 0.52))      # mid rail
        parts.append(bx(a0, a0 + 0.1, 0.05, k, k + 0.88))            # newel at min end
        nxt = list(base); nxt[ax] += 1
        if tuple(nxt) not in sb.get("_fences", ()):
            parts.append(bx(a0 + 0.9, a0 + 1, 0.05, k, k + 0.88))    # closing newel
        for q in range(1, 4):                                        # balusters
            p = a0 + q * 0.25
            parts.append(bx(p - 0.015, p + 0.015, 0.015, k + 0.52, k + 0.88))
    elif t == "fence":
        w = 0.25
        parts.append(_box((cx - w / 2, cy - w / 2, k), (cx + w / 2, cy + w / 2, k + 1)))
        conn = []
        for d, nm in DIRS[:4]:
            n = (i + d[0], j + d[1], k)
            if cells is not None and (n in cells and cells[n] not in NON_CULLING or n in sb.get("_fences", ())):
                conn.append(nm)
        if not conn:      # free-standing: connect along the axis perpendicular to facing
            conn = ["+y", "-y"] if facing in ("+x", "-x") else ["+x", "-x"]
        for nm in conn:
            for z0, z1 in ((k + 0.3, k + 0.42), (k + 0.72, k + 0.84)):
                vs, fs = _box((cx + w / 2 - 0.001, cy - 0.04, z0), (i + 1.0, cy + 0.04, z1))
                parts.append((_rotz_about(vs, FACING_DEG[nm], cx, cy), fs))
    else:
        raise ValueError("unknown sub-block type %r" % t)
    return parts


def _cull_box_faces(vs, fs, solid):
    """Drop faces lying exactly on a block boundary plane with a solid block behind them."""
    keep = []
    for f in fs:
        P = [Vector(vs[q]) for q in f]
        nrm = (P[1] - P[0]).cross(P[2] - P[1])
        if nrm.length < 1e-9:
            keep.append(f); continue
        nrm.normalize()
        ax = max(range(3), key=lambda a: abs(nrm[a]))
        if abs(abs(nrm[ax]) - 1) > 1e-6:
            keep.append(f); continue
        coord = P[0][ax]
        if abs(coord - round(coord)) > 1e-6:
            keep.append(f); continue
        ctr = sum(P, Vector()) / len(P)
        probe = ctr + nrm * 0.01
        cell = (math.floor(probe.x), math.floor(probe.y), math.floor(probe.z))
        # face must lie fully within that cell's face to be hidden
        lo = [min(p[a] for p in P) for a in range(3)]
        hi = [max(p[a] for p in P) for a in range(3)]
        inside = all(lo[a] >= cell[a] - 1e-6 and hi[a] <= cell[a] + 1 + 1e-6 for a in range(3) if a != ax)
        if inside and cell in solid:
            continue
        keep.append(f)
    return keep


def build_subblocks(subs, cells, coll, seed=0, bevel=BEVEL_WIDTH, use_v2=True, jitter=True, name="VOX_sub"):
    if not subs:
        return None
    solid = {c for c, b in cells.items() if b not in NON_CULLING}
    fences = {tuple(s["at"]) for s in subs if s["type"] == "fence"}
    verts, faces, fmat, a_rand, a_cell, a_type = [], [], [], [], [], []
    mt = _MatTable(use_v2)
    for n, sb in enumerate(subs):
        sb = dict(sb, _fences=fences)
        c = tuple(sb["at"])
        bid = sb.get("block", "oak_planks")
        r = _hash01(c, seed, salt=17 + n)
        rng = random.Random(int(r * 1e9))
        # <=0.3 deg tilt + <=1 mm shift per piece about its own centre; the tilt is reduced on long pieces so no
        # point moves more than ~2 mm (a 4 m post must not poke into the ceiling). Fences/panes stay true so rails
        # and worktops line up across cells.
        parts = subblock_parts(sb, cells)
        xf = None
        if jitter and sb["type"] in ("slab", "post", "stair"):
            allv = [Vector(v) for vs, _ in parts for v in vs]
            lo = Vector([min(v[a] for v in allv) for a in range(3)]); hi = Vector([max(v[a] for v in allv) for a in range(3)])
            ctr = (lo + hi) / 2
            rad = max((hi - lo).length / 2, 1e-3)
            amax = min(math.radians(TILT_JITTER_DEG), math.atan(0.002 / rad))
            rot = (Matrix.Rotation(rng.uniform(-1, 1) * amax * 0.7, 4, "X") @
                   Matrix.Rotation(rng.uniform(-1, 1) * amax * 0.7, 4, "Y") @
                   Matrix.Rotation(rng.uniform(-1, 1) * amax, 4, "Z"))
            sh = Vector((rng.uniform(-1, 1) * 0.001, rng.uniform(-1, 1) * 0.001, 0))
            xf = Matrix.Translation(ctr + sh) @ rot @ Matrix.Translation(-ctr)
        for vs, fs in parts:
            vs, fs = _orient(vs, fs)
            fs = _cull_box_faces(vs, fs, solid)
            if xf is not None:
                vs = [tuple(xf @ Vector(v)) for v in vs]
            base = len(verts)
            verts.extend(vs)
            for f in fs:
                faces.append([base + q for q in f])
                fmat.append(mt(bid))
                a_rand.append(r); a_cell.append(c); a_type.append(_register_type(bid))
    ob = _mesh_obj(name, verts, faces, mt.mats, fmat, coll,
                   {"block_rand": ("FLOAT", a_rand), "block_cell": ("FLOAT_VECTOR", a_cell),
                    "block_type": ("INT", a_type)})
    _add_bevel(ob, bevel)
    return ob


# ----------------------------------------------------------------------------------------------- glass / windows
def _components(cells_set):
    seen, comps = set(), []
    for c in sorted(cells_set):
        if c in seen:
            continue
        stack, comp = [c], []
        seen.add(c)
        while stack:
            p = stack.pop()
            comp.append(p)
            for d, _ in DIRS:
                n = (p[0] + d[0], p[1] + d[1], p[2] + d[2])
                if n in cells_set and n not in seen:
                    seen.add(n); stack.append(n)
        comps.append(comp)
    return comps


def build_glass(cells, coll, seed=0, frame_w=0.06, frame_d=0.10, glass_t=0.006, use_v2=True):
    """Each connected group of glass cells -> one window: a single real-thickness pane on the group's mid plane and a
    timber frame around its perimeter. Pane plane: the axis (x or y) along which the group is one cell thick and has
    air on at least one side."""
    glass = {c for c, b in cells.items() if b == "glass"}
    out = []
    gm, fm = window_glass(material_for("glass", use_v2)), material_for("window_frame", use_v2)
    for comp in _components(glass):
        xs = sorted({c[0] for c in comp}); ys = sorted({c[1] for c in comp}); zs = sorted({c[2] for c in comp})
        # normal axis: the thinner horizontal extent; tie -> pick the axis with more air neighbours
        if len(xs) < len(ys):
            ax = 0
        elif len(ys) < len(xs):
            ax = 1
        else:
            def air(a):
                d = [0, 0, 0]; d[a] = 1
                return sum((tuple(c[q] + d[q] for q in range(3)) not in cells) +
                           (tuple(c[q] - d[q] for q in range(3)) not in cells) for c in comp)
            ax = 0 if air(0) >= air(1) else 1
        ua = 1 - ax                       # in-plane horizontal axis
        compset = set(comp)
        mid = (min(c[ax] for c in comp) + max(c[ax] for c in comp) + 1) / 2.0
        verts, faces, fmat = [], [], []

        def add_box(lo, hi, mi):
            vs, fs = _box(lo, hi)
            b = len(verts); verts.extend(vs)
            for f in fs:
                faces.append([b + q for q in f]); fmat.append(mi)

        def P(u, w, z):     # (in-plane u, normal offset w, z) -> world
            p = [0.0, 0.0, z]; p[ua] = u; p[ax] = mid + w
            return p
        # pane per cell row, inset so it sits in the frame rebate; continuous across glass neighbours
        for c in comp:
            u0, z0 = c[ua], c[2]
            nb = lambda du, dz: tuple(c[q] + (du if q == ua else 0) + (dz if q == 2 else 0) for q in range(3)) in compset
            ul = u0 + (0 if nb(-1, 0) else frame_w * 0.6)
            ur = u0 + 1 - (0 if nb(1, 0) else frame_w * 0.6)
            zl = z0 + (0 if nb(0, -1) else frame_w * 0.6)
            zh = z0 + 1 - (0 if nb(0, 1) else frame_w * 0.6)
            lo, hi = P(ul, -glass_t / 2, zl), P(ur, glass_t / 2, zh)
            add_box([min(a, b) for a, b in zip(lo, hi)], [max(a, b) for a, b in zip(lo, hi)], 0)
            # frame members on edges without a glass neighbour
            for du, dz in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                if nb(du, dz):
                    continue
                if du:
                    uu = u0 if du < 0 else u0 + 1 - frame_w
                    lo, hi = P(uu, -frame_d / 2, z0), P(uu + frame_w, frame_d / 2, z0 + 1)
                else:
                    zz = z0 if dz < 0 else z0 + 1 - frame_w
                    lo, hi = P(u0, -frame_d / 2, zz), P(u0 + 1, frame_d / 2, zz + frame_w)
                add_box([min(a, b) for a, b in zip(lo, hi)], [max(a, b) for a, b in zip(lo, hi)], 1)
        ob = _mesh_obj("VOX_window", verts, faces, [gm, fm], fmat, coll)
        bm = bmesh.new(); bm.from_mesh(ob.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        bm.to_mesh(ob.data); bm.free()
        _add_bevel(ob, 0.002, 1)
        out.append(ob)
    return out


# ----------------------------------------------------------------------------------------------- leaves
def _leaf_card(rng, ctr, size):
    """Leaf: 7-vertex pointed ellipse with a slight fold along the midrib, random orientation."""
    L, W = size, size * rng.uniform(0.38, 0.5)
    fold = rng.uniform(0.05, 0.2) * W
    pts = [(0, 0, 0), (0.25 * L, -W / 2, fold), (0.6 * L, -W / 2.2, fold), (L, 0, 0),
           (0.6 * L, W / 2.2, fold), (0.25 * L, W / 2, fold), (0.5 * L, 0, -0.02 * L)]
    rot = (Matrix.Rotation(rng.uniform(0, 2 * math.pi), 3, "Z") @
           Matrix.Rotation(rng.uniform(-1.2, 1.2), 3, "Y") @ Matrix.Rotation(rng.uniform(0, 2 * math.pi), 3, "X"))
    vs = [tuple(ctr + rot @ Vector(p)) for p in pts]
    fs = [(0, 1, 6), (1, 2, 6), (2, 3, 6), (3, 4, 6), (4, 5, 6), (5, 0, 6)]
    return vs, fs


def build_leaves(cells, coll, seed=0, density=220, use_v2=True):
    """Leaf cells -> real leaf geometry: `density` leaves per cell concentrated in the outer shell (no alpha cards),
    plus a dark twig core that stops light leaking straight through."""
    leaves = sorted(c for c, b in cells.items() if b == "leaves")
    if not leaves:
        return None
    verts, faces, fmat = [], [], []
    for c in leaves:
        rng = random.Random(int(_hash01(c, seed, 5) * 1e9))
        exposed = [d for d, _ in DIRS if (c[0] + d[0], c[1] + d[1], c[2] + d[2]) not in cells]
        for _ in range(density):
            # sample near an exposed face (or anywhere if fully enclosed)
            p = Vector((rng.random(), rng.random(), rng.random()))
            if exposed:
                d = rng.choice(exposed)
                for a in range(3):
                    if d[a]:
                        p[a] = (1.0 - rng.random() ** 2 * 0.35) if d[a] > 0 else rng.random() ** 2 * 0.35
            p = Vector(c) + p
            vs, fs = _leaf_card(rng, p, rng.uniform(0.07, 0.12))
            b = len(verts); verts.extend(vs)
            for f in fs:
                faces.append([b + q for q in f]); fmat.append(0)
        vs, fs = _box(tuple(x + 0.22 for x in c), tuple(x + 0.78 for x in c))
        b = len(verts); verts.extend(vs)
        for f in fs:
            faces.append([b + q for q in f]); fmat.append(1)
    lm = material_for("leaves", use_v2)
    core = _simple("vox_twig_core", "2a2218", rough=0.9, noise_amt=0.3)
    return _mesh_obj("VOX_leaves", verts, faces, [lm, core], fmat, coll, smooth=True)


# ----------------------------------------------------------------------------------------------- lantern
def build_lantern(cell, cells, coll, use_v2=True, light=True, lumens=180.0, kelvin=1900.0, size=0.26):
    """Lantern block: hangs on a 0.28 m chain from a solid block above, otherwise stands on the cell floor."""
    i, j, k = cell
    above = (i, j, k + 1) in cells and cells[(i, j, k + 1)] not in NON_CULLING
    below = (i, j, k - 1) in cells and cells[(i, j, k - 1)] not in NON_CULLING
    hang = above and not below
    h = size * 1.35
    z0 = (k + 1 - 0.28 - h) if hang else k
    return lantern_at((i + 0.5, j + 0.5, z0), coll, hang_from_z=(k + 1) if hang else None, use_v2=use_v2,
                      light=light, lumens=lumens, kelvin=kelvin, size=size, name="VOX_lantern_%d_%d_%d" % cell)


def lantern_at(base, coll, hang_from_z=None, use_v2=True, light=True, lumens=180.0, kelvin=1900.0, size=0.26,
               name="VOX_lantern"):
    """Blackened-iron lantern with its base plate centred at `base` (x, y, z): cage (corner posts + top/bottom
    plates + cap), 4 glass panes, candle + flame and a real point light. hang_from_z: add a chain up to that height
    (for layout lights[] entries such as {"kind": "lantern", "at": [...], "hang_from_z": 8.0})."""
    cx, cy, z0 = base
    h = size * 1.35
    hang = hang_from_z is not None
    iron, glass = material_for("iron", use_v2), window_glass(material_for("glass", use_v2))
    wax, flame = _standin("wax"), _standin("candle_flame")
    verts, faces, fmat = [], [], []

    def add(vs, fs, mi):
        b = len(verts); verts.extend(vs)
        for f in fs:
            faces.append([b + q for q in f]); fmat.append(mi)
    s, p = size / 2, 0.018
    add(*_box((cx - s, cy - s, z0), (cx + s, cy + s, z0 + 0.03)), 0)                # base plate
    add(*_box((cx - s, cy - s, z0 + h - 0.025), (cx + s, cy + s, z0 + h)), 0)       # top plate
    add(*_box((cx - s * 0.55, cy - s * 0.55, z0 + h), (cx + s * 0.55, cy + s * 0.55, z0 + h + 0.05)), 0)   # cap
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = cx + sx * (s - p / 2), cy + sy * (s - p / 2)
            add(*_box((x - p / 2, y - p / 2, z0), (x + p / 2, y + p / 2, z0 + h)), 0)
    # handle / chain
    if hang:
        for n in range(max(1, int((hang_from_z - (z0 + h + 0.05)) / 0.045))):
            zc = z0 + h + 0.05 + n * 0.045
            w = 0.006 if n % 2 else 0.016
            add(*_box((cx - w, cy - 0.016 + w, zc), (cx + w, cy + 0.016 - w, zc + 0.05)), 0)
    else:
        add(*_box((cx - 0.06, cy - 0.006, z0 + h + 0.05), (cx + 0.06, cy + 0.006, z0 + h + 0.07)), 0)
    # glass panes, 3 mm, inset 4 mm inside the posts
    g = 0.003
    for a, sgn in ((0, -1), (0, 1), (1, -1), (1, 1)):
        off = sgn * (s - p - 0.002)
        if a == 0:
            lo, hi = (cx + off - g / 2, cy - s + p, z0 + 0.03), (cx + off + g / 2, cy + s - p, z0 + h - 0.025)
        else:
            lo, hi = (cx - s + p, cy + off - g / 2, z0 + 0.03), (cx + s - p, cy + off + g / 2, z0 + h - 0.025)
        add(*_box(lo, hi), 1)
    # candle (octagonal prism) + flame
    r, ch = 0.035, 0.12
    n8 = 10
    ring = [(cx + r * math.cos(2 * math.pi * q / n8), cy + r * math.sin(2 * math.pi * q / n8)) for q in range(n8)]
    vs = [(x, y, z0 + 0.03) for x, y in ring] + [(x, y, z0 + 0.03 + ch) for x, y in ring]
    fs = [tuple(reversed(range(n8))), tuple(range(n8, 2 * n8))] + [(q, (q + 1) % n8, n8 + (q + 1) % n8, n8 + q) for q in range(n8)]
    add(vs, fs, 2)
    fz = z0 + 0.03 + ch + 0.008
    fv = [(cx, cy, fz)] + [(cx + 0.008 * math.cos(2 * math.pi * q / 6), cy + 0.008 * math.sin(2 * math.pi * q / 6), fz + 0.012) for q in range(6)] + [(cx, cy, fz + 0.04)]
    ff = [(0, 1 + (q + 1) % 6, 1 + q) for q in range(6)] + [(7, 1 + q, 1 + (q + 1) % 6) for q in range(6)]
    add(fv, ff, 3)
    ob = _mesh_obj(name, verts, faces, [iron, glass, wax, flame], fmat, coll)
    _add_bevel(ob, 0.0015, 1)
    lt = None
    if light:
        ld = bpy.data.lights.new("VOX_lantern_light", "POINT")
        ld.shadow_soft_size = 0.012
        ld.color = _kelvin_rgb(kelvin)
        ld.energy = lumens / 15.0           # pragmatic lm -> Cycles point W for a warm candle-LED (V5 owns photometry)
        lt = bpy.data.objects.new("VOX_lantern_light", ld)
        lt.location = (cx, cy, fz + 0.02)
        coll.objects.link(lt)
        lt.parent = ob
    return ob


def _kelvin_rgb(k):
    try:
        import lighting as Lg
        return Lg.kelvin_to_rgb(k)
    except Exception:
        return (1.0, 0.6, 0.3)


# ----------------------------------------------------------------------------------------------- hearth
def build_hearth(cell, cells, coll, facing=None, use_v2=True, light=True):
    """Stone firebox block: outer faces (culled against opaque neighbours), an opening 0.72 x 0.62 m toward
    `facing` (default: the horizontal side with air in front), sooty cavity 0.75 m deep, two logs + ember bed and a
    warm area light low in the box (the fire itself is V5's)."""
    i, j, k = cell
    solid = {c for c, b in cells.items() if b not in NON_CULLING and c != cell}
    if facing is None:
        facing = next((nm for d, nm in DIRS[:4] if (i + d[0], j + d[1], k) not in cells), "-y")
    deg = FACING_DEG[facing]
    stone, soot, emb, log = (material_for("hearth", use_v2), _standin("soot"), _standin("embers"),
                             material_for("oak_log", use_v2))
    verts, faces, fmat = [], [], []
    vid = {}

    def V(p):
        p = tuple(round(x, 6) for x in p)
        if p not in vid:
            vid[p] = len(verts); verts.append(p)
        return vid[p]
    # local frame: opening faces +x (rotated afterwards). cell local coords 0..1
    ow, oh, oz, depth = 0.72, 0.62, 0.0, 0.75
    y0, y1 = 0.5 - ow / 2, 0.5 + ow / 2
    xb = 1.0 - depth
    loc_faces = []    # (verts, mat)
    # outer faces except +x (front): use unit cube corners, culled later
    for d, _ in DIRS:
        if d == (1, 0, 0):
            continue
        loc_faces.append(([tuple(q) for q in FACE_CORNERS[d]], 0, d))
    # front face with opening (bottom-aligned): ring of 3 quads (left, right, top)
    loc_faces += [
        ([(1, 0, 0), (1, y0, 0), (1, y0, oz + oh), (1, 0, oz + oh)], 0, None),
        ([(1, y1, 0), (1, 1, 0), (1, 1, oz + oh), (1, y1, oz + oh)], 0, None),
        ([(1, 0, oz + oh), (1, 1, oz + oh), (1, 1, 1), (1, 0, 1)], 0, None),
        # cavity (normals point into the opening)
        ([(xb, y0, 0), (xb, y1, 0), (xb, y1, oh), (xb, y0, oh)], 1, None),            # back wall
        ([(xb, y0, 0), (xb, y0, oh), (1, y0, oh), (1, y0, 0)], 1, None),               # left
        ([(xb, y1, 0), (1, y1, 0), (1, y1, oh), (xb, y1, oh)], 1, None),               # right
        ([(xb, y0, oh), (xb, y1, oh), (1, y1, oh), (1, y0, oh)], 1, None),             # roof
        ([(xb, y0, 0.0), (1, y0, 0.0), (1, y1, 0.0), (xb, y1, 0.0)], 1, None),         # hearth floor
        ([(xb + 0.05, y0 + 0.05, 0.03), (0.96, y0 + 0.05, 0.03), (0.96, y1 - 0.05, 0.03), (xb + 0.05, y1 - 0.05, 0.03)], 2, None),
    ]

    def to_world(p):
        x, y, z = p
        vs = _rotz_about([(i + x, j + y, k + z)], deg, i + 0.5, j + 0.5)
        return vs[0]
    for vs, mi, d in loc_faces:
        if d is not None:
            wd = _rotz_about([d], deg, 0, 0)[0]
            n = (i + round(wd[0]), j + round(wd[1]), k + round(wd[2]))
            if n in solid:
                continue
        faces.append([V(to_world(p)) for p in vs]); fmat.append(mi)
    # logs: two 8-sided cylinders across the box
    for (lx, lz, r) in ((xb + 0.22, 0.09, 0.055), (xb + 0.42, 0.085, 0.05)):
        n8 = 8
        b = len(verts)
        ring = [(lz + r * math.cos(2 * math.pi * q / n8), r * math.sin(2 * math.pi * q / n8)) for q in range(n8)]
        for yy in (y0 + 0.08, y1 - 0.08):
            for z, xo in ring:
                verts.append(to_world((lx + xo, yy, z)))
        for q in range(n8):
            faces.append([b + q, b + (q + 1) % n8, b + n8 + (q + 1) % n8, b + n8 + q]); fmat.append(3)
        faces.append([b + q for q in range(n8)]); fmat.append(3)
        faces.append([b + n8 + q for q in reversed(range(n8))]); fmat.append(3)
    ob = _mesh_obj("VOX_hearth_%d_%d_%d" % cell, verts, faces, [stone, soot, emb, log], fmat, coll)
    me = ob.data
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me); bm.free()
    _add_bevel(ob, BEVEL_WIDTH, BEVEL_SEGMENTS)
    if light:
        ld = bpy.data.lights.new("VOX_hearth_glow", "AREA")
        ld.shape = "RECTANGLE"; ld.size, ld.size_y = ow * 0.8, 0.3
        ld.energy = 35.0
        ld.color = _kelvin_rgb(1700.0)
        lt = bpy.data.objects.new("VOX_hearth_glow", ld)
        lt.location = to_world((xb + 0.35, 0.5, 0.12))
        # area light points -Z by default: aim it up and out of the box
        lt.rotation_euler = (0, math.radians(-120), math.radians(deg))
        coll.objects.link(lt)
        lt.parent = ob
    return ob


# ----------------------------------------------------------------------------------------------- public API
def build_layout(path_or_dict, collection=None, seed=0, bevel=BEVEL_WIDTH, merge=False, use_v2=True,
                 lights=True, cameras=True, leaves_density=220, layout_lanterns=True):
    """Build every block + sub-block of a SPEC layout. Returns a dict of created objects and stats.
    `collection`: parent collection (default: scene). layout lights[] of kind "lantern" become lantern objects
    (centre at `at`, optional hang_from_z chain) when layout_lanterns=True; other light kinds and props[] are left
    to V5 / the integrator. Cameras from layout['cameras'] are created when cameras=True."""
    t0 = time.time()
    lay = load_layout(path_or_dict)
    cells = grid_from_layout(lay)
    coll = _collection("VOX_blocks", collection)
    res = {"collection": coll}
    res["shell"] = build_shell(cells, coll, seed, bevel, merge, use_v2)
    res["sub"] = build_subblocks(lay.get("subblocks", []), cells, coll, seed, bevel, use_v2)
    res["windows"] = build_glass(cells, coll, seed, use_v2=use_v2)
    res["leaves"] = build_leaves(cells, coll, seed, leaves_density, use_v2)
    res["lanterns"] = [build_lantern(c, cells, coll, use_v2, light=lights) for c, b in sorted(cells.items()) if b == "lantern"]
    for n, L in enumerate(lay.get("lights", [])):
        if L.get("kind") == "lantern" and layout_lanterns:
            x, y, z = L["at"]
            res["lanterns"].append(lantern_at((x, y, z - 0.18), coll, L.get("hang_from_z"), use_v2, light=lights,
                                              kelvin=L.get("kelvin", 1900.0), name="VOX_lantern_L%d" % n))
    hf = {tuple(h["at"]): h.get("facing") for h in lay.get("hearths", [])}
    res["hearths"] = [build_hearth(c, cells, coll, hf.get(c), use_v2, light=lights)
                      for c, b in sorted(cells.items()) if b == "hearth"]
    if cameras:
        res["cameras"] = [make_camera(c, coll) for c in lay.get("cameras", [])]
    res["stats"] = stats(coll)
    res["stats"]["build_s"] = round(time.time() - t0, 3)
    return res


def build_block(block_type, at=(0, 0, 0), collection=None, seed=0, bevel=BEVEL_WIDTH, use_v2=True, **sub):
    """One block (any id) or one sub-block (block_type in slab/stair/post/pane/fence; pass block=<material id>,
    facing=, half=) at integer cell `at`. Fully exposed (no neighbours)."""
    coll = collection or bpy.context.scene.collection
    at = tuple(at)
    if block_type in ("slab", "stair", "post", "pane", "fence"):
        return build_subblocks([dict(sub, type=block_type, at=list(at))], {}, coll, seed, bevel, use_v2,
                               name="VOX_%s_%d_%d_%d" % ((block_type,) + at))
    cells = {at: block_type}
    if block_type == "glass":
        return build_glass(cells, coll, seed, use_v2=use_v2)[0]
    if block_type == "leaves":
        return build_leaves(cells, coll, seed, use_v2=use_v2)
    if block_type == "lantern":
        return build_lantern(at, cells, coll, use_v2)
    if block_type == "hearth":
        return build_hearth(at, cells, coll, sub.get("facing"), use_v2)
    return build_shell(cells, coll, seed, bevel, False, use_v2, name="VOX_%s_%d_%d_%d" % ((block_type,) + at))


def make_camera(c, coll):
    cd = bpy.data.cameras.new(c["name"])
    cd.lens = c.get("lens_mm", 24)
    cd.sensor_width = 36
    ob = bpy.data.objects.new(c["name"], cd)
    ob.location = c["loc"]
    d = Vector(c["look_at"]) - Vector(c["loc"])
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    coll.objects.link(ob)
    return ob


def stats(coll):
    """Polycount of evaluated (bevelled) meshes in a collection."""
    dg = bpy.context.evaluated_depsgraph_get()
    tris = faces = 0
    per = {}
    for ob in coll.all_objects:
        if ob.type != "MESH":
            continue
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        t = len(me.loop_triangles)
        per[ob.name] = {"base_faces": len(ob.data.polygons), "tris": t}
        tris += t; faces += len(ob.data.polygons)
        ev.to_mesh_clear()
    return {"base_faces": faces, "tris": tris, "objects": per}
