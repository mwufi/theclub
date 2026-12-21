"""V5 voxel-lighting: physically lit block-house interiors (Cycles, Blender 5.3).

    import voxel_lighting as VL
    VL.render_config(scene, quality="preview", resolution=(960, 640))
    rig = VL.preset_voxel_day(scene, layout)        # sun + physical sky through thin glass, portals, auto exposure
    rig = VL.preset_voxel_evening(scene, layout)    # hearth fire + lanterns + warm practicals, blue-hour sky
    rig = VL.preset_voxel_golden(scene, layout)     # low warm sun raking through the window wall
    VL.expose(scene, key=0.18)                       # (presets call it when scene.camera is set)

`layout` is the SPEC layout (path, dict or None). From it the presets read:
  * glass cells in the outer walls -> window rectangles -> sky portals (+ automatic sun azimuth),
  * lights[] -> fixtures: kind "hearth" (fire in a firebox), "lantern", "lantern_hanging", "candle",
    "lamp" (table lamp), "sconce", anything else -> a bare warm bulb.
Without a layout pass windows=[((cx,cy,cz),(w,h),(nx,ny)), ...] (same format as lighting.window_fill) and
build fixtures yourself with hearth_fire()/lantern()/table_lamp()/sconce().

Physical conventions (shared with the SFO lighting library, lighting.py):
  * photometric power via lighting.lumens_to_watts (683/4 lm per Blender W); colour from the light's native
    blackbody temperature (Blender 5 `use_temperature`) so W stays the photometric part.
  * Sky = Blender 5.3 MULTIPLE_SCATTERING sky without its disc; the sun is a Sun lamp whose irradiance and
    colour were measured from that same sky's disc (SKY_TABLE, tools/calib_sky.py), so sun:sky balance and the
    warm low-sun colour are physical, not hand-tuned. Angular size 0.53 deg (real sun) -> crisp but not razor
    shadows.
  * Window glass is a THIN dielectric: per-interface Fresnel reflection (IOR 1.52) + tinted transmission for
    every ray type. Unlike a solid Glass BSDF this lets sun shadow rays and diffuse sky bounce through the
    pane (no caustics needed), which is how a 4-6 mm pane behaves. Dust-free = roughness 0.
"""
import json
import math
import os
import sys

import bpy
import bmesh
from mathutils import Vector, Matrix

_HERE = os.path.dirname(os.path.abspath(__file__))
_LIB = os.environ.get("SFO_LIB", "/home/claude/lib")
if _LIB not in sys.path:
    sys.path.insert(0, _LIB)
try:
    import lighting as L
except Exception:                      # pragma: no cover - library missing
    L = None

EFFICACY = 683.0 / 4.0
COLL_TAG = "voxel_preset"

# Sun elevation (deg) -> (sky-only horizontal irradiance RGB, sun-disc normal irradiance RGB) for the 5.3
# MULTIPLE_SCATTERING sky at default air/aerosol/ozone, strength 1. Measured with tools/calib_sky.py.
SKY_TABLE = {
    1: ((1.725, 1.965, 2.744), (18.18, 4.08, 0)),
    2: ((2.187, 2.691, 3.725), (33.92, 10.64, 0.07)),
    4: ((2.975, 4.12, 5.936), (61.21, 27.92, 4.53)),
    6: ((3.614, 5.383, 8.181), (81.64, 45.2, 12.93)),
    8: ((4.137, 6.447, 10.228), (96.78, 60.04, 22.77)),
    10: ((4.573, 7.33, 11.977), (108.17, 72.2, 32.48)),
    15: ((5.405, 8.963, 15.176), (126.71, 93.66, 53.02)),
    20: ((6.014, 10.116, 17.367), (137.59, 107.14, 68.03)),
    30: ((6.906, 11.778, 20.504), (149.47, 122.57, 87.2)),
    45: ((7.844, 13.528, 23.825), (157.64, 133.59, 102.19)),
    60: ((8.486, 14.734, 26.125), (161.42, 138.81, 109.66)),
    90: ((9.005, 15.712, 27.995), (164.12, 142.35, 114.64)),
}

GLASS_MATERIAL_NAMES = ("glass", "glass_clear", "block_glass", "voxel_glass", "window_glass")


def lumens_to_watts(lm, kind="point"):
    if L is not None:
        return L.lumens_to_watts(lm, kind)
    return lm / EFFICACY


# ------------------------------------------------------------------------------------------------ helpers
def _coll(name, scene=None):
    scene = scene or bpy.context.scene
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    c[COLL_TAG] = name
    return c


def clear(scene=None):
    """Remove everything a voxel preset built (collections tagged voxel_preset) and the voxel world."""
    scene = scene or bpy.context.scene
    for c in list(bpy.data.collections):
        if c.get(COLL_TAG):
            for o in list(c.all_objects):
                data = o.data
                bpy.data.objects.remove(o, do_unlink=True)
                if data is not None and getattr(data, "users", 1) == 0:
                    if isinstance(data, bpy.types.Light):
                        bpy.data.lights.remove(data)
                    elif isinstance(data, bpy.types.Mesh):
                        bpy.data.meshes.remove(data)
            for ch in list(c.children):
                bpy.data.collections.remove(ch)
            bpy.data.collections.remove(c)
    if L is not None:
        L.clear_lighting(scene, keep_world=True)


def _link(ob, coll, parent=None):
    coll.objects.link(ob)
    if parent is not None:
        ob.parent = parent
    return ob


def _empty(name, coll, loc=(0, 0, 0), rot_z=0.0):
    e = bpy.data.objects.new(name, None)
    e.location = loc
    e.rotation_euler = (0, 0, rot_z)
    e.empty_display_size = 0.2
    return _link(e, coll)


def _nt(m):
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    return nt, nt.nodes.new("ShaderNodeOutputMaterial")


def _light(name, kind, coll, loc, lumens=None, watts=None, kelvin=2700.0, radius=0.02, parent=None, **kw):
    ld = bpy.data.lights.new(name, kind)
    if lumens is not None:
        ld.energy = lumens_to_watts(lumens, "area" if kind == "AREA" else "point")
    elif watts is not None:
        ld.energy = watts
    if kelvin:
        ld.use_temperature = True
        ld.temperature = kelvin
        ld.color = (1, 1, 1)
    if kind in ("POINT", "SPOT"):
        ld.shadow_soft_size = radius
    for k, v in kw.items():
        setattr(ld, k, v)
    ob = bpy.data.objects.new(name, ld)
    ob.location = loc
    return _link(ob, coll, parent)


def _mesh(name, verts, faces, mat, coll, parent=None, smooth=False, loc=(0, 0, 0)):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.validate()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    if mat is not None:
        me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    return _link(ob, coll, parent)


def _box_geo(x0, x1, y0, y1, z0, z1, off=0):
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1),
         (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return v, [tuple(i + off for i in q) for q in f]


def _boxes(name, boxes, mat, coll, parent=None):
    V, F = [], []
    for b in boxes:
        v, f = _box_geo(*b, off=len(V))
        V += v
        F += f
    return _mesh(name, V, F, mat, coll, parent)


def _lathe(profile, segs=24, z_axis=True):
    """profile [(r, z), ...] bottom->top, revolved; returns verts, faces (caps where r == 0)."""
    V, F = [], []
    n = len(profile)
    for i in range(segs):
        a = 2 * math.pi * i / segs
        for r, z in profile:
            V.append((r * math.cos(a), r * math.sin(a), z))
    for i in range(segs):
        j = (i + 1) % segs
        for k in range(n - 1):
            F.append((i * n + k, j * n + k, j * n + k + 1, i * n + k + 1))
    return V, F


# ------------------------------------------------------------------------------------------------ materials
def _principled(name, color, rough=0.5, metal=0.0, sss=0.0, sss_radius=(0.1, 0.05, 0.02), coat=0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    nt, out = _nt(m)
    p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if sss:
        p.inputs["Subsurface Weight"].default_value = sss
        p.inputs["Subsurface Radius"].default_value = sss_radius
    if coat:
        p.inputs["Coat Weight"].default_value = coat
    nt.links.new(p.outputs[0], out.inputs["Surface"])
    return m


def thin_glass_material(name="voxel_glass_thin", tint=(0.94, 0.965, 0.95), ior=1.52, roughness=0.0):
    """Dust-free float glass as a THIN dielectric (use on window panes, either a single sheet or the two faces
    of a pane box). Per interface: Fresnel(IOR) specular reflection + (1-F) straight transmission with a faint
    green tint. Works for camera, shadow and diffuse rays, so sun and sky reach the room without caustics."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    nt, out = _nt(m)
    fr = nt.nodes.new("ShaderNodeFresnel")
    # thin sheet: every interface reflects like air->glass. The Fresnel node inverts IOR on back faces (and
    # then total-internal-reflects above 41 deg, making sun shadow rays opaque), so feed it 1/IOR there.
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    ior_mix = nt.nodes.new("ShaderNodeMath")
    ior_mix.operation = "MULTIPLY_ADD"                   # backfacing * (1/ior - ior) + ior
    nt.links.new(geo.outputs["Backfacing"], ior_mix.inputs[0])
    ior_mix.inputs[1].default_value = 1.0 / ior - ior
    ior_mix.inputs[2].default_value = ior
    nt.links.new(ior_mix.outputs[0], fr.inputs["IOR"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (*tint, 1)
    gl = nt.nodes.new("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = roughness
    gl.inputs["Color"].default_value = (1, 1, 1, 1)
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(fr.outputs[0], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(gl.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    m.diffuse_color = (*tint, 0.2)
    try:
        m.surface_render_method = "BLENDED"
    except Exception:
        pass
    return m


def glassify(objects=None, min_size=0.4):
    """Swap solid architectural glass on window-sized objects for the thin glass above. Matches material
    names in GLASS_MATERIAL_NAMES (or starting with 'glass'); small props (tumblers, votives) are left alone.
    Returns the objects changed."""
    thin = thin_glass_material()
    changed = []
    for ob in objects or bpy.context.scene.objects:
        if ob.type != "MESH" or max(ob.dimensions) < min_size:
            continue
        for slot in ob.material_slots:
            mn = (slot.material.name.lower() if slot.material else "")
            if mn != thin.name and (mn in GLASS_MATERIAL_NAMES or mn.startswith("glass")):
                slot.material = thin
                changed.append(ob)
    return changed


def _blackbody_emission(name, kelvin, strength):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    nt, out = _nt(m)
    bb = nt.nodes.new("ShaderNodeBlackbody")
    bb.inputs[0].default_value = kelvin
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = strength
    nt.links.new(bb.outputs[0], em.inputs["Color"])
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return m


def ember_material(name="fx_embers", glow=6.0):
    """Charred wood / charcoal with glowing cracks: voronoi crack network + noise hot spots drive a blackbody
    emission (1000-1450 K, i.e. deep orange) on top of a dark rough char. The glow is masked to the
    underside / interior of each piece (object-space -Z) like a real settled fire."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    nt, out = _nt(m)
    N, Lk = nt.nodes, nt.links
    tc = N.new("ShaderNodeTexCoord")
    vor = N.new("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 28.0
    Lk.new(tc.outputs["Object"], vor.inputs["Vector"])
    crack = N.new("ShaderNodeMapRange")                      # edge distance -> crack mask
    crack.inputs["From Min"].default_value = 0.0
    crack.inputs["From Max"].default_value = 0.06
    crack.inputs["To Min"].default_value = 1.0
    crack.inputs["To Max"].default_value = 0.0
    Lk.new(vor.outputs["Distance"], crack.inputs["Value"])
    nz = N.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 9.0
    nz.inputs["Detail"].default_value = 4.0
    Lk.new(tc.outputs["Object"], nz.inputs["Vector"])
    hot = N.new("ShaderNodeMapRange")
    hot.inputs["From Min"].default_value = 0.45
    hot.inputs["From Max"].default_value = 0.75
    Lk.new(nz.outputs["Fac"], hot.inputs["Value"])
    sep = N.new("ShaderNodeSeparateXYZ")
    Lk.new(tc.outputs["Object"], sep.inputs[0])
    low = N.new("ShaderNodeMapRange")                        # underside glows more
    low.inputs["From Min"].default_value = 0.04
    low.inputs["From Max"].default_value = -0.03
    low.inputs["To Min"].default_value = 0.25
    low.inputs["To Max"].default_value = 1.0
    Lk.new(sep.outputs["Z"], low.inputs["Value"])
    a = N.new("ShaderNodeMath"); a.operation = "MAXIMUM"
    Lk.new(crack.outputs[0], a.inputs[0]); Lk.new(hot.outputs[0], a.inputs[1])
    b = N.new("ShaderNodeMath"); b.operation = "MULTIPLY"
    Lk.new(a.outputs[0], b.inputs[0]); Lk.new(low.outputs[0], b.inputs[1])
    attr = N.new("ShaderNodeAttribute")                      # per-object 'glow' (custom prop) scales it
    attr.attribute_type = "OBJECT"
    attr.attribute_name = "glow"
    g = N.new("ShaderNodeMath"); g.operation = "MULTIPLY"
    Lk.new(b.outputs[0], g.inputs[0]); Lk.new(attr.outputs["Fac"], g.inputs[1])
    temp = N.new("ShaderNodeMapRange")
    temp.inputs["To Min"].default_value = 1000.0
    temp.inputs["To Max"].default_value = 1450.0
    Lk.new(b.outputs[0], temp.inputs["Value"])
    bb = N.new("ShaderNodeBlackbody")
    Lk.new(temp.outputs[0], bb.inputs[0])
    st = N.new("ShaderNodeMath"); st.operation = "POWER"
    Lk.new(g.outputs[0], st.inputs[0]); st.inputs[1].default_value = 2.0
    st2 = N.new("ShaderNodeMath"); st2.operation = "MULTIPLY"
    Lk.new(st.outputs[0], st2.inputs[0]); st2.inputs[1].default_value = glow
    p = N.new("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = (0.018, 0.015, 0.013, 1)
    p.inputs["Roughness"].default_value = 0.9
    Lk.new(bb.outputs[0], p.inputs["Emission Color"])
    Lk.new(st2.outputs[0], p.inputs["Emission Strength"])
    Lk.new(p.outputs[0], out.inputs["Surface"])
    return m


def flame_material(name="fx_flame", strength=18.0, base_k=2050.0, tip_k=1450.0):
    """Optically thin flame card: Transparent + blackbody Emission (additive, never occludes). Flame shape from
    Generated coords (u across, v up) with noise-distorted, tapering width; hotter/brighter near the base,
    dull orange at the tips."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    nt, out = _nt(m)
    N, Lk = nt.nodes, nt.links
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    Lk.new(tc.outputs["Generated"], sep.inputs[0])
    oi = N.new("ShaderNodeObjectInfo")                       # per-card random offset -> every card differs
    rnd = N.new("ShaderNodeVectorMath"); rnd.operation = "SCALE"
    Lk.new(oi.outputs["Random"], rnd.inputs["Scale"])
    rnd.inputs[0].default_value = (17.3, 31.1, 7.7)
    pv = N.new("ShaderNodeVectorMath"); pv.operation = "ADD"                # card-relative (0..1) + random
    Lk.new(tc.outputs["Generated"], pv.inputs[0]); Lk.new(rnd.outputs[0], pv.inputs[1])
    nz = N.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 1.6
    nz.inputs["Detail"].default_value = 4.0
    nz.inputs["Roughness"].default_value = 0.55
    Lk.new(pv.outputs[0], nz.inputs["Vector"])
    # card lies in local XZ: u = Generated X (across), v = Generated Z (up)
    # u' = u - 0.5 + (noise-0.5) * 0.55 * v       (sway grows with height)
    def math_(op, a, b):
        n = N.new("ShaderNodeMath"); n.operation = op
        for i, x in enumerate((a, b)):
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                Lk.new(x, n.inputs[i])
        return n.outputs[0]
    sway = math_("MULTIPLY", math_("SUBTRACT", nz.outputs["Fac"], 0.5), math_("MULTIPLY", sep.outputs["Z"], 0.9))
    du = math_("ABSOLUTE", math_("ADD", math_("SUBTRACT", sep.outputs["X"], 0.5), sway), 0.0)
    # half width(v) = 0.42 * (1-v)^0.7 * smoothstep(0, 0.08, v) + small noise
    onev = math_("SUBTRACT", 1.0, sep.outputs["Z"])
    w = math_("MULTIPLY", math_("POWER", math_("MAXIMUM", onev, 0.0), 0.55), 0.46)
    nz2 = N.new("ShaderNodeTexNoise")
    nz2.inputs["Scale"].default_value = 4.0
    Lk.new(pv.outputs[0], nz2.inputs["Vector"])
    w = math_("MULTIPLY", w, math_("ADD", math_("MULTIPLY", nz2.outputs["Fac"], 0.7), 0.65))
    edge = N.new("ShaderNodeMapRange")
    edge.interpolation_type = "SMOOTHSTEP"
    Lk.new(math_("DIVIDE", du, math_("MAXIMUM", w, 1e-3)), edge.inputs["Value"])
    edge.inputs["From Min"].default_value = 1.0
    edge.inputs["From Max"].default_value = 0.35
    base = N.new("ShaderNodeMapRange")
    base.interpolation_type = "SMOOTHSTEP"
    Lk.new(sep.outputs["Z"], base.inputs["Value"])
    base.inputs["From Min"].default_value = 0.0
    base.inputs["From Max"].default_value = 0.10
    mask = math_("MULTIPLY", edge.outputs[0], base.outputs[0])
    bright = math_("MULTIPLY", mask, math_("POWER", math_("MAXIMUM", onev, 0.0), 1.4))
    temp = N.new("ShaderNodeMapRange")
    Lk.new(sep.outputs["Z"], temp.inputs["Value"])
    temp.inputs["To Min"].default_value = base_k
    temp.inputs["To Max"].default_value = tip_k
    bb = N.new("ShaderNodeBlackbody")
    Lk.new(temp.outputs[0], bb.inputs[0])
    em = N.new("ShaderNodeEmission")
    Lk.new(bb.outputs[0], em.inputs["Color"])
    Lk.new(math_("MULTIPLY", bright, strength), em.inputs["Strength"])
    tr = N.new("ShaderNodeBsdfTransparent")
    add = N.new("ShaderNodeAddShader")
    Lk.new(tr.outputs[0], add.inputs[0])
    Lk.new(em.outputs[0], add.inputs[1])
    Lk.new(add.outputs[0], out.inputs["Surface"])
    try:
        m.surface_render_method = "BLENDED"
    except Exception:
        pass
    return m


def shade_material(name="fx_linen_shade", color=(0.86, 0.80, 0.68), transmission=0.45):
    """Linen lamp shade: diffuse + translucent (fraction `transmission` passes through, tinted)."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    nt, out = _nt(m)
    d = nt.nodes.new("ShaderNodeBsdfDiffuse")
    d.inputs["Color"].default_value = (*color, 1)
    t = nt.nodes.new("ShaderNodeBsdfTranslucent")
    t.inputs["Color"].default_value = (*color, 1)
    mx = nt.nodes.new("ShaderNodeMixShader")
    mx.inputs[0].default_value = transmission
    nt.links.new(d.outputs[0], mx.inputs[1])
    nt.links.new(t.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    return m


def soot_material(name="voxel_firebox_soot"):
    """Soot-blackened firebrick: near-black, very rough, faint brick courses showing through the soot toward the
    bottom (soot is heaviest at the top/back of a used firebox)."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    nt, out = _nt(m)
    N, Lk = nt.nodes, nt.links
    tc = N.new("ShaderNodeTexCoord")
    br = N.new("ShaderNodeTexBrick")
    br.inputs["Color1"].default_value = (0.12, 0.075, 0.05, 1)
    br.inputs["Color2"].default_value = (0.09, 0.055, 0.04, 1)
    br.inputs["Mortar"].default_value = (0.10, 0.09, 0.08, 1)
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Mortar Size"].default_value = 0.008
    br.inputs["Brick Width"].default_value = 0.23
    br.inputs["Row Height"].default_value = 0.075
    Lk.new(tc.outputs["Object"], br.inputs["Vector"])
    nz = N.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 5.0
    nz.inputs["Detail"].default_value = 6.0
    Lk.new(tc.outputs["Object"], nz.inputs["Vector"])
    sep = N.new("ShaderNodeSeparateXYZ")
    Lk.new(tc.outputs["Object"], sep.inputs[0])
    soot = N.new("ShaderNodeMapRange")                       # soot amount: 0.55 at the floor -> 1 above 0.5 m
    soot.inputs["From Min"].default_value = 0.0
    soot.inputs["From Max"].default_value = 0.5
    soot.inputs["To Min"].default_value = 0.7
    soot.inputs["To Max"].default_value = 1.0
    Lk.new(sep.outputs["Z"], soot.inputs["Value"])
    s2 = N.new("ShaderNodeMath"); s2.operation = "MULTIPLY_ADD"
    Lk.new(nz.outputs["Fac"], s2.inputs[0]); s2.inputs[1].default_value = 0.35
    Lk.new(soot.outputs[0], s2.inputs[2])
    mix = N.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.clamp_factor = True
    Lk.new(s2.outputs[0], mix.inputs[0])                    # RGBA mix: Factor=0, A=6, B=7, Result=out 2
    Lk.new(br.outputs["Color"], mix.inputs[6])
    mix.inputs[7].default_value = (0.011, 0.010, 0.009, 1)
    p = N.new("ShaderNodeBsdfPrincipled")
    p.inputs["Roughness"].default_value = 0.95
    Lk.new(mix.outputs[2], p.inputs["Base Color"])
    Lk.new(p.outputs[0], out.inputs["Surface"])
    return m


def _iron():
    return _principled("voxel_iron_blackened", (0.035, 0.033, 0.03), rough=0.55, metal=0.85)


def _wax():
    return _principled("voxel_candle_wax", (0.86, 0.80, 0.66), rough=0.45, sss=0.6, sss_radius=(0.12, 0.08, 0.04))


def _bark_char():
    return _principled("voxel_log_bark", (0.06, 0.045, 0.032), rough=0.85)


# ------------------------------------------------------------------------------------------------ sky + sun
def sky_values(elevation_deg):
    """Interpolated (sky irradiance rgb, sun normal irradiance rgb) from SKY_TABLE."""
    ks = sorted(SKY_TABLE)
    e = max(ks[0], min(ks[-1], elevation_deg))
    for a, b in zip(ks, ks[1:]):
        if a <= e <= b:
            t = (e - a) / (b - a)
            sa, sb = SKY_TABLE[a], SKY_TABLE[b]
            return (tuple(x + (y - x) * t for x, y in zip(sa[0], sb[0])),
                    tuple(x + (y - x) * t for x, y in zip(sa[1], sb[1])))
    return SKY_TABLE[ks[-1]]


def sky_sun(scene=None, elevation=38.0, azimuth=200.0, sun_strength=1.0, sky_strength=1.0, air=1.0,
            aerosol=1.0, ozone=1.0, angle_deg=0.53, collection=None, name="voxel_sky"):
    """Physical sky world (MULTIPLE_SCATTERING, disc off) + matching Sun lamp.
    azimuth: compass degrees with +Y = north (0) and +X = east (90), the direction you look to see the sun.
    The lamp's strength/colour come from SKY_TABLE (the sky's own disc), times sun_strength."""
    scene = scene or bpy.context.scene
    w = bpy.data.worlds.get(name) or bpy.data.worlds.new(name)
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = False
    sky.sun_elevation = math.radians(elevation)
    sky.sun_rotation = math.radians(azimuth)
    sky.air_density, sky.aerosol_density, sky.ozone_density = air, aerosol, ozone
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = sky_strength
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(sky.outputs[0], bg.inputs["Color"])
    nt.links.new(bg.outputs[0], out.inputs["Surface"])
    scene.world = w
    try:
        w.cycles.sampling_method = "MANUAL"
        w.cycles.sample_map_resolution = 1024
    except Exception:
        pass
    sun = None
    if elevation > 0.0 and sun_strength > 0:
        _, e_sun = sky_values(elevation)
        mx = max(e_sun)
        ld = bpy.data.lights.new("sun", "SUN")
        ld.energy = mx * sun_strength
        ld.color = tuple(max(c, 0.0) / mx for c in e_sun)
        ld.angle = math.radians(angle_deg)
        sun = bpy.data.objects.new("sun", ld)
        el, az = math.radians(elevation), math.radians(azimuth)
        d = Vector((math.cos(el) * math.sin(az), math.cos(el) * math.cos(az), math.sin(el)))  # toward the sun
        sun.rotation_euler = d.to_track_quat("Z", "Y").to_euler()      # lamp shines along -local Z
        _link(sun, collection or scene.collection)
    return dict(world=w, sky=sky, sun=sun)


def night_sky(scene=None, strength=0.012, elevation=-4.0, name="voxel_night_sky"):
    """Blue-hour / night sky: the same physical sky with the sun just below the horizon, scaled down."""
    scene = scene or bpy.context.scene
    w = bpy.data.worlds.get(name) or bpy.data.worlds.new(name)
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = False
    sky.sun_elevation = math.radians(elevation)
    sky.sun_rotation = math.radians(260)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(sky.outputs[0], bg.inputs["Color"])
    nt.links.new(bg.outputs[0], out.inputs["Surface"])
    scene.world = w
    return w


def sky_portals(windows, collection, margin=0.06, offset=0.08):
    """One Cycles light portal per window rect, just outside the glass, facing in. Guides sky sampling through
    the openings (cleaner interiors at the same spp). windows: [((cx,cy,cz),(w,h),(nx,ny)), ...]."""
    out = []
    for i, (c, (w, h), n) in enumerate(windows):
        ld = bpy.data.lights.new(f"portal.{i}", "AREA")
        ld.shape = "RECTANGLE"
        ld.size, ld.size_y = w + 2 * margin, h + 2 * margin
        ld.cycles.is_portal = True
        ob = bpy.data.objects.new(f"portal.{i}", ld)
        nn = Vector((n[0], n[1], 0.0)).normalized()
        Z = -nn
        X = Vector((0, 0, 1)).cross(Z).normalized()
        Y = Z.cross(X)
        p = Vector(c) - nn * offset
        ob.matrix_world = Matrix(((X.x, Y.x, Z.x, p.x), (X.y, Y.y, Z.y, p.y), (X.z, Y.z, Z.z, p.z), (0, 0, 0, 1)))
        _link(ob, collection)
        out.append(ob)
    return out


# ------------------------------------------------------------------------------------------------ layout
def load_layout(layout):
    if layout is None or isinstance(layout, dict):
        return layout
    with open(layout) as f:
        return json.load(f)


def _cells(layout):
    X, Y, Z = layout["size"]
    pal = layout["palette"]
    grid = {}
    for k, layer in enumerate(layout["layers"]):
        for j, row in enumerate(layer):
            for i, ch in enumerate(row):
                grid[(i, j, k)] = pal.get(ch, "air")
    return (X, Y, Z), grid


def analyse_layout(layout):
    """-> dict(windows=[...lighting.window_fill format...], interior=(x0,x1,y0,y1,z0,z1), window_normal=(nx,ny)).
    Exterior air = air reachable from outside the grid (glass counts as wall). Glass cells with exterior air on
    one side and interior air on the other are grouped per wall plane into connected rectangles."""
    layout = load_layout(layout)
    (X, Y, Z), g = _cells(layout)
    air = lambda c: g.get(c, "air") == "air"
    ext = set()
    stack = [c for c in g if (c[0] in (0, X - 1) or c[1] in (0, Y - 1) or c[2] == Z - 1) and air(c)]
    # out-of-grid counts as exterior: seed with boundary air cells
    ext.update(stack)
    while stack:
        i, j, k = stack.pop()
        for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            c = (i + d[0], j + d[1], k + d[2])
            if c in g and c not in ext and air(c):
                ext.add(c)
                stack.append(c)
    isext = lambda c: c not in g or c in ext
    interior = [c for c in g if air(c) and c not in ext]
    panes = {}
    for c, t in g.items():
        if t != "glass":
            continue
        for ax in (0, 1):
            for s in (1, -1):
                a = list(c); a[ax] += s
                b = list(c); b[ax] -= s
                a, b = tuple(a), tuple(b)
                if isext(a) and g.get(b) == "air" and b not in ext:
                    nrm = [0, 0]; nrm[ax] = -s            # inward plan normal
                    panes.setdefault((ax, s, c[ax]), set()).add(c)
    windows = []
    area_by_n = {}
    for (ax, s, plane), cells in panes.items():
        cells = set(cells)
        while cells:
            seed = cells.pop()
            comp, st = {seed}, [seed]
            while st:
                c = st.pop()
                for d in ((0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)):
                    n = (c[0] + d[0], c[1] + d[1], c[2] + d[2])
                    if n in cells:
                        cells.remove(n); comp.add(n); st.append(n)
            other = 1 - ax
            lo_o = min(c[other] for c in comp); hi_o = max(c[other] for c in comp) + 1
            lo_z = min(c[2] for c in comp); hi_z = max(c[2] for c in comp) + 1
            outer = plane + (1 if s > 0 else 0)                 # outer face coordinate along ax
            cen = [0.0, 0.0, 0.5 * (lo_z + hi_z)]
            cen[ax] = float(outer)
            cen[other] = 0.5 * (lo_o + hi_o)
            nrm = [0.0, 0.0]; nrm[ax] = -float(s)
            w, h = hi_o - lo_o, hi_z - lo_z
            windows.append((tuple(cen), (float(w), float(h)), tuple(nrm)))
            area_by_n[tuple(nrm)] = area_by_n.get(tuple(nrm), 0) + w * h
    if interior:
        box = (min(c[0] for c in interior), max(c[0] for c in interior) + 1,
               min(c[1] for c in interior), max(c[1] for c in interior) + 1,
               min(c[2] for c in interior), max(c[2] for c in interior) + 1)
    else:
        box = (0, X, 0, Y, 0, Z)
    main_n = max(area_by_n, key=area_by_n.get) if area_by_n else (0.0, 1.0)
    return dict(windows=windows, interior=box, window_normal=main_n, layout=layout)


def auto_azimuth(window_normal, off_deg=35.0):
    """Sun azimuth (compass, +Y north) so the sun stands outside the main window wall, `off_deg` off its normal."""
    nx, ny = window_normal
    out = math.degrees(math.atan2(-nx, -ny))        # azimuth of the outward normal (dir = (sin az, cos az))
    return (out + off_deg) % 360.0


# ------------------------------------------------------------------------------------------------ fixtures
def hearth_fire(at, facing="-y", collection=None, lumens=1800.0, kelvin=1900.0, width=1.0, depth=0.8, flames=True,
                flame_strength=9.0, ember_glow=2.5, seed=3, shell=True, shell_size=(1.0, 1.0, 1.0), logs=True,
                opening=None, name="hearth"):
    """A wood fire for a firebox whose floor centre is `at` and whose opening faces `facing` (+x/-x/+y/-y).
    Builds: 3 split logs on two iron fire-dogs, a bed of charcoal with glowing cracks (blackbody 1000-1450 K),
    7 flame tongues (crossed optically-thin card pairs) (2050 K base -> 1450 K tips; seen by camera/glossy/through glass but
    not by diffuse rays) and the light: 30 % of `lumens` from a soft point in the flames, 70 % from an invisible area light in the
    opening facing the room (see below).
    Flicker-free (static), deterministic by `seed`. Returns the root empty."""
    import random
    rnd = random.Random(seed)
    coll = collection or bpy.context.scene.collection
    rot = {"+y": 0.0, "-x": math.pi / 2, "-y": math.pi, "+x": -math.pi / 2}[facing]
    root = _empty(name, coll, at, rot)
    # local frame: opening faces +Y (toward the room) after rotation; we model with the room at -Y locally
    # (rot maps local -Y to `facing`)
    if shell:
        # soot-black firebrick liner filling the firebox cell (back, sides, roof, floor); open toward the room
        sw, sd, sh = shell_size
        x0, x1, y0, y1 = -sw / 2 + 0.005, sw / 2 - 0.005, -sd / 2 + 0.005, sd / 2
        t = 0.04
        _boxes(f"{name}.firebox", [(x0, x1, y0, y0 + t, 0.0, sh - 0.005), (x0, x0 + t, y0, y1, 0.0, sh - 0.005),
                                    (x1 - t, x1, y0, y1, 0.0, sh - 0.005), (x0, x1, y0, y1, sh - 0.005 - t, sh - 0.005),
                                    (x0, x1, y0, y1, 0.0, 0.004)], soot_material(), coll, root)
    em = ember_material(glow=ember_glow)
    iron = _iron()
    bark = _bark_char()
    s = min(width, 1.2)
    # fire dogs (andirons)
    for x in (-0.22 * s, 0.22 * s):
        _boxes(f"{name}.firedog", [(x - 0.015, x + 0.015, -0.25, 0.22, 0.0, 0.03),
                                    (x - 0.015, x + 0.015, 0.20, 0.23, 0.0, 0.16)], iron, coll, root)
    # charcoal bed: small irregular chunks
    V, F = [], []
    for _ in range(70):
        cx, cy = rnd.uniform(-0.3, 0.3) * s, rnd.uniform(-0.18, 0.2)
        r = rnd.uniform(0.018, 0.045)
        hz = r * rnd.uniform(0.5, 0.9)
        v, f = _box_geo(-r, r, -r * rnd.uniform(0.6, 1.0), r * rnd.uniform(0.6, 1.0), 0, hz, off=len(V))
        a = rnd.uniform(0, math.pi)
        ca, sa = math.cos(a), math.sin(a)
        V += [(cx + x * ca - y * sa, cy + x * sa + y * ca, z) for x, y, z in v]
        F += f
    bed = _mesh(f"{name}.embers", V, F, em, coll, root)
    bed["glow"] = 1.0
    # logs: 8-sided split logs, two on the dogs + one leaning across
    log_specs = [((-0.02, 0.05, 0.10), 0.62 * s, 0.055, (0, 0, 0.08)),
            ((0.0, -0.09, 0.13), 0.58 * s, 0.05, (0.0, 0.1, -0.12)),
            ((0.05, -0.01, 0.2), 0.5 * s, 0.045, (0.35, 0.0, 0.5))]
    for i, (c, ln, r, (rx, ry, rz)) in enumerate(log_specs if logs else []):
        prof = []
        V, F = [], []
        n = 9
        for e in (-0.5, 0.5):
            for q in range(n):
                a = 2 * math.pi * q / n
                rr = r * (1.0 + 0.12 * math.sin(3 * a + i))
                V.append((e * ln, rr * math.cos(a), rr * math.sin(a)))
        for q in range(n):
            F.append((q, (q + 1) % n, n + (q + 1) % n, n + q))
        F.append(tuple(range(n - 1, -1, -1)))
        F.append(tuple(range(n, 2 * n)))
        lg = _mesh(f"{name}.log{i}", V, F, em, coll, root)
        lg.location = c
        lg.rotation_euler = (rx, ry, rz)
        lg["glow"] = 0.3
    fl = []
    if flames:
        # 7 separate tongues: narrow crossed cards spread along the logs, tallest in the middle
        fm = flame_material(strength=flame_strength)
        n_t = 7
        for i in range(n_t):
            u = (i + rnd.uniform(0.15, 0.85)) / n_t - 0.5     # -0.5 .. 0.5 across the fire, jittered
            h = (0.55 - 0.5 * abs(u) * 1.6) * rnd.uniform(0.55, 1.15) * min(1.0, s + 0.2)
            w = rnd.uniform(0.12, 0.26) * s
            for rot in (0.0, 90.0):
                V = [(-w / 2, 0, 0), (w / 2, 0, 0), (w / 2, 0, h), (-w / 2, 0, h)]
                ob = _mesh(f"{name}.flame{i}_{int(rot)}", V, [(0, 1, 2, 3)], fm, coll, root)
                ob.location = (u * 0.62 * s + rnd.uniform(-0.03, 0.03), rnd.uniform(-0.07, 0.07),
                               rnd.uniform(0.06, 0.12))
                ob.rotation_euler = (rnd.uniform(-0.12, 0.12), rnd.uniform(-0.15, 0.15),
                                     math.radians(rot + rnd.uniform(-35, 35)))
                ob.visible_diffuse = False
                ob.visible_shadow = False
                ob.visible_volume_scatter = False
                fl.append(ob)
    # Light: `inner` of the flux from a soft point in the flames (lights logs, firebox, floor in front);
    # the rest from an invisible area light filling the opening, facing the room = the flux that leaves a
    # real firebox after bouncing off its walls. Keeps a sooty liner from blowing out while the room gets the
    # right amount of fire light.
    inner = 0.25
    key = _light(f"{name}.fire_light", "POINT", coll, (0.0, 0.03, 0.28), lumens=lumens * inner, kelvin=kelvin,
                 radius=0.2, parent=root)
    if shell or opening:
        sw, sd, sh = opening or shell_size
        ld = bpy.data.lights.new(f"{name}.opening_light", "AREA")
        ld.shape = "RECTANGLE"
        ld.size, ld.size_y = sw * 0.85, sh * 0.55
        ld.energy = lumens_to_watts(lumens * (1 - inner), "area")
        ld.use_temperature, ld.temperature, ld.color = True, kelvin + 100.0, (1, 1, 1)
        ld.spread = math.radians(170)
        op = bpy.data.objects.new(f"{name}.opening_light", ld)
        op.location = (0.0, sd / 2 + 0.03, sh * 0.33)
        op.rotation_euler = (math.pi / 2, 0.0, 0.0)        # local -Z (emit) -> +Y (room)
        op.visible_camera = op.visible_glossy = op.visible_transmission = False
        _link(op, coll, root)
    else:
        key.data.energy = lumens_to_watts(lumens, "point")
    root["kind"] = "hearth"
    return root


def lantern(at, collection=None, lumens=110.0, kelvin=2100.0, candle=True, size=0.2, hang_to_z=None, rot_z=0.0,
            anchor="base", name="lantern"):
    """Blackened-iron lantern with four thin-glass panes and a candle (wax + tiny flame) or LED-candle source.
    `at` = base centre. hang_to_z: ceiling height -> adds a chain up to it (hanging lantern).
    The source is a 6 mm point light in the flame (lumens default 110 lm: a warm LED candle; a real wax candle
    is ~12 lm, pass lumens=12 for that)."""
    coll = collection or bpy.context.scene.collection
    a = size / 2
    H = size * 1.4
    ch = size * 0.45
    if anchor == "light":                       # `at` is the light centre (SPEC/V3 layout convention)
        at = (at[0], at[1], at[2] - (0.018 + ch + 0.016))
    root = _empty(name, coll, at, rot_z)
    iron, glass = _iron(), thin_glass_material()
    t = 0.012
    bx = [(-a, a, -a, a, 0, 0.018), (-a, a, -a, a, H - 0.014, H)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            bx.append((sx * a - (t if sx > 0 else 0), sx * a + (0 if sx > 0 else t),
                       sy * a - (t if sy > 0 else 0), sy * a + (0 if sy > 0 else t), 0.0, H))
    # roof (stepped block cap) + handle loop as three bars
    bx += [(-a * 0.75, a * 0.75, -a * 0.75, a * 0.75, H, H + 0.03),
           (-a * 0.4, a * 0.4, -a * 0.4, a * 0.4, H + 0.03, H + 0.055),
           (-0.006, 0.006, -0.05, -0.04, H + 0.055, H + 0.11), (-0.006, 0.006, 0.04, 0.05, H + 0.055, H + 0.11),
           (-0.006, 0.006, -0.05, 0.05, H + 0.10, H + 0.112)]
    _boxes(f"{name}.frame", bx, iron, coll, root)
    g = 0.003
    panes = [(-a + t, a - t, -a + 0.004, -a + 0.004 + g, 0.018, H - 0.014),
             (-a + t, a - t, a - 0.004 - g, a - 0.004, 0.018, H - 0.014),
             (-a + 0.004, -a + 0.004 + g, -a + t, a - t, 0.018, H - 0.014),
             (a - 0.004 - g, a - 0.004, -a + t, a - t, 0.018, H - 0.014)]
    _boxes(f"{name}.glass", panes, glass, coll, root)
    V, F = _lathe([(0, 0.018), (0.024, 0.018), (0.024, 0.018 + ch), (0.021, 0.018 + ch + 0.004), (0, 0.018 + ch)], 20)
    _mesh(f"{name}.candle", V, F, _wax(), coll, root, smooth=True)
    fz = 0.018 + ch + 0.004
    V, F = _lathe([(0, 0), (0.005, 0.004), (0.0065, 0.012), (0.004, 0.022), (0.0, 0.034)], 12)
    fl = _mesh(f"{name}.flame", V, F, _blackbody_emission("fx_candle_flame", 1850.0, 60.0), coll, root,
               smooth=True)
    fl.location = (0, 0, fz)
    fl.visible_diffuse = False
    fl.visible_shadow = False
    _light(f"{name}.light", "POINT", coll, (0, 0, fz + 0.012), lumens=lumens, kelvin=kelvin, radius=0.006,
           parent=root)
    if hang_to_z is not None:
        top = at[2] + H + 0.11
        links = []
        zz, k = top, 0
        while zz < hang_to_z - 0.01:
            if k % 2:
                links.append((-0.004, 0.004, -0.014, 0.014, zz - at[2], zz - at[2] + 0.045))
            else:
                links.append((-0.014, 0.014, -0.004, 0.004, zz - at[2], zz - at[2] + 0.045))
            zz += 0.04
            k += 1
        if links:
            _boxes(f"{name}.chain", links, iron, coll, root)
    root["kind"] = "lantern"
    return root


def candle(at, collection=None, lumens=12.0, kelvin=1850.0, height=0.12, name="candle"):
    """Free-standing pillar candle with a real-candle 12 lm flame."""
    coll = collection or bpy.context.scene.collection
    root = _empty(name, coll, at)
    V, F = _lathe([(0, 0), (0.035, 0), (0.035, height), (0.03, height + 0.005), (0, height)], 24)
    _mesh(f"{name}.wax", V, F, _wax(), coll, root, smooth=True)
    V, F = _lathe([(0, 0), (0.005, 0.004), (0.0065, 0.012), (0.004, 0.022), (0.0, 0.034)], 12)
    fl = _mesh(f"{name}.flame", V, F, _blackbody_emission("fx_candle_flame", 1850.0, 60.0), coll, root, True)
    fl.location = (0, 0, height + 0.006)
    fl.visible_diffuse = False
    fl.visible_shadow = False
    _light(f"{name}.light", "POINT", coll, (0, 0, height + 0.018), lumens=lumens, kelvin=kelvin, radius=0.005,
           parent=root)
    return root


def table_lamp(at, collection=None, lumens=450.0, kelvin=2700.0, rot_z=0.0, name="table_lamp"):
    """Block-style table lamp: oak cube base, iron stem, translucent linen drum shade, warm bulb inside.
    The shade glows from transmitted light and throws pools up and down (physically, no fake)."""
    coll = collection or bpy.context.scene.collection
    root = _empty(name, coll, at, rot_z)
    oak = bpy.data.materials.get("wood_cabinet_oak") or _principled("voxel_oak_standin", (0.45, 0.30, 0.17), 0.5)
    _boxes(f"{name}.base", [(-0.08, 0.08, -0.08, 0.08, 0, 0.16)], oak, coll, root)
    _boxes(f"{name}.stem", [(-0.008, 0.008, -0.008, 0.008, 0.16, 0.42)], _iron(), coll, root)
    r0, r1, z0, z1 = 0.17, 0.15, 0.32, 0.54
    V, F = _lathe([(r0, z0), (r1, z1)], 40)
    _mesh(f"{name}.shade", V, F, shade_material(), coll, root, smooth=True)
    V, F = _lathe([(0, 0), (0.03, 0.02), (0.032, 0.05), (0.0, 0.08)], 16)
    b = _mesh(f"{name}.bulb", V, F, _blackbody_emission("fx_bulb_2700", 2700.0, 30.0), coll, root, True)
    b.location = (0, 0, 0.40)
    b.visible_diffuse = False
    b.visible_shadow = False
    _light(f"{name}.light", "POINT", coll, (0, 0, 0.44), lumens=lumens, kelvin=kelvin, radius=0.03, parent=root)
    return root


def sconce(at, facing="+x", collection=None, lumens=300.0, kelvin=2700.0, name="sconce"):
    """Wall sconce: iron back plate on the wall at `at` (wall-face point), short arm, open linen cylinder
    shade (up+down light), warm bulb. facing = direction into the room."""
    coll = collection or bpy.context.scene.collection
    rot = {"+y": 0.0, "-x": math.pi / 2, "-y": math.pi, "+x": -math.pi / 2}[facing]
    root = _empty(name, coll, at, rot)       # local +Y = into the room
    iron = _iron()
    _boxes(f"{name}.plate", [(-0.05, 0.05, 0.0, 0.012, -0.09, 0.09),
                             (-0.008, 0.008, 0.012, 0.16, -0.008, 0.008)], iron, coll, root)
    V, F = _lathe([(0.075, -0.09), (0.075, 0.09)], 32)
    sh = _mesh(f"{name}.shade", V, F, shade_material(), coll, root, smooth=True)
    sh.location = (0, 0.17, 0.0)
    _light(f"{name}.light", "POINT", coll, (0, 0.17, 0.0), lumens=lumens, kelvin=kelvin, radius=0.025,
           parent=root)
    return root


def _hearth_from_layout(e, coll, s, cells=None):
    at = e["at"]
    facing = e.get("facing")
    if facing is None and cells is not None:
        c = (int(math.floor(at[0])), int(math.floor(at[1])), int(math.floor(at[2])))
        best = 0
        for f, d in (("+x", (1, 0)), ("-x", (-1, 0)), ("+y", (0, 1)), ("-y", (0, -1))):
            run = 0                                  # opening = the side with the longest run of open air
            while run < 5 and cells.get((c[0] + d[0] * (run + 1), c[1] + d[1] * (run + 1), c[2])) == "air":
                run += 1
            if run > best:
                best, facing = run, f
    floor_z = math.floor(at[2] + 1e-6)
    p = dict(e.get("params", {}))
    if "kelvin" in e:
        p["kelvin"] = e["kelvin"]
    return hearth_fire((at[0], at[1], floor_z), facing or "-y", coll, lumens=1800 * s,
                       ember_glow=2.5 * max(s, 0.25), flames=s > 0.2, **p)


def _lantern_from_layout(e, coll, s, cells=None):
    p = dict(e.get("params", {}))
    hz = e.get("hang_from_z", p.pop("hang_from_z", None))
    if hz is not None:
        p["hang_to_z"] = hz
    if "kelvin" in e:
        p["kelvin"] = e["kelvin"]
    p.setdefault("anchor", e.get("anchor", "light"))
    return lantern(e["at"], coll, lumens=110 * s, **p)


FIXTURES = {
    "hearth": _hearth_from_layout,
    "lantern": _lantern_from_layout,
    "lantern_hanging": _lantern_from_layout,
}
_FIXTURES_SIMPLE = {
    "candle": lambda e, coll, s: candle(e["at"], coll, lumens=12 * s, **e.get("params", {})),
    "lamp": lambda e, coll, s: table_lamp(e["at"], coll, lumens=450 * s, **e.get("params", {})),
    "sconce": lambda e, coll, s: sconce(e["at"], e.get("facing", "+x"), coll, lumens=300 * s,
                                        **e.get("params", {})),
}


FIXTURES.update({k: (lambda f: (lambda e, coll, s, cells=None: f(e, coll, s)))(f) for k, f in _FIXTURES_SIMPLE.items()})


V1_HEARTH_CAVITY = (0.72, 0.75, 0.62)      # blocks.build_hearth: opening w x cavity depth x opening h


def _v1_objects(prefix):
    return [o for o in bpy.context.scene.objects if o.name.startswith(prefix)]


def adopt_v1(collection, layout=None, scale=1.0, lantern_lumens=110.0, lantern_kelvin=2100.0):
    """Take over the fixtures V1's blocks.build_layout() built (if any), so nothing is lit twice:
    * V1 lantern lights (VOX_lantern_light*) get this module's photometry (lumens x scale, kelvin) or are
      hidden at scale 0;
    * V1 hearth glow lights are hidden and this module's fire (flames, ember bed, point + opening light; no
      liner, no logs: V1 has both) goes into each VOX_hearth_i_j_k cavity.
    Returns dict(lanterns=[...], hearths=[...]) of what was adopted (empty lists if V1 isn't in the scene)."""
    lan = [o for o in _v1_objects("VOX_lantern") if o.type == "LIGHT"]
    for o in lan:
        o.data.energy = lumens_to_watts(lantern_lumens * scale, "point")
        o.data.use_temperature, o.data.temperature, o.data.color = True, lantern_kelvin, (1, 1, 1)
        o.hide_render = scale <= 0
    hearths = []
    cells = _cells(load_layout(layout))[1] if layout else {}
    for ob in _v1_objects("VOX_hearth_"):
        if ob.type == "LIGHT":
            ob.hide_render = True
            continue
        try:
            i, j, k = (int(v) for v in ob.name.split(".")[0].split("_")[-3:])
        except ValueError:
            continue
        for ch in ob.children:
            if ch.type == "LIGHT":
                ch.hide_render = True
        # V1 slots: 0 stone, 1 soot, 2 embers, 3 log -> sooty firebrick, charred glowing embers/logs
        ob["glow"] = 0.35 * min(scale, 1.0)                 # 0 = cold charcoal (daytime)
        for si, slot in enumerate(ob.material_slots):
            if si == 1:
                slot.material = soot_material()
            elif si in (2, 3):
                slot.material = ember_material()
        facing = None
        for h in ((load_layout(layout) or {}).get("hearths", []) if layout else []):
            if tuple(h.get("at", ())) == (i, j, k):
                facing = h.get("facing")
        if facing is None:                               # V1's rule: first horizontal side with air in front
            for f, d in (("+x", (1, 0)), ("-x", (-1, 0)), ("+y", (0, 1)), ("-y", (0, -1))):
                if cells.get((i + d[0], j + d[1], k), "air") == "air":
                    facing = f
                    break
        d = {"+x": (1, 0), "-x": (-1, 0), "+y": (0, 1), "-y": (0, -1)}[facing or "-y"]
        w, dep, h = V1_HEARTH_CAVITY
        off = 0.5 - dep / 2                               # cavity centre sits toward the opening
        at = (i + 0.5 + d[0] * off, j + 0.5 + d[1] * off, k + 0.03)
        if scale > 0:
            hearths.append(hearth_fire(at, facing or "-y", collection, lumens=1800 * scale, width=w, shell=False,
                                       logs=False, opening=(w, dep, h), ember_glow=2.5 * max(scale, 0.25),
                                       flames=scale > 0.2, name=f"hearth_{i}_{j}_{k}"))
    return dict(lanterns=lan, hearths=hearths)


def build_fixtures(layout, collection, scale=1.0, kinds=None):
    """Build every layout lights[] entry (or only `kinds`). scale multiplies all lumens (dimmer).
    If V1's block builder already built lanterns / hearths in the scene, those are adopted instead
    (see adopt_v1) and only the remaining kinds are built here."""
    layout = load_layout(layout)
    cells = _cells(layout)[1] if layout and "layers" in layout else None
    out = []
    v1 = adopt_v1(collection, layout, scale)
    skip = set()
    if v1["lanterns"] or _v1_objects("VOX_lantern"):
        skip |= {"lantern", "lantern_hanging"}
    if _v1_objects("VOX_hearth_"):
        skip.add("hearth")
    out += v1["hearths"]
    if not v1["lanterns"] and _v1_objects("VOX_lantern") and scale > 0:
        # V1 built lantern bodies with lights=False: light them at the layout light centres
        for i, e in enumerate((layout or {}).get("lights", [])):
            if e.get("kind") in ("lantern", "lantern_hanging"):
                out.append(_light(f"lantern_light.{i}", "POINT", collection, e["at"], lumens=110 * scale,
                                  kelvin=e.get("kelvin", 2100.0), radius=0.006))
    for i, e in enumerate((layout or {}).get("lights", [])):
        if e.get("kind") in skip:
            continue
        k = e.get("kind", "bulb")
        if kinds and k not in kinds:
            continue
        f = FIXTURES.get(k)
        if f is None:
            out.append(_light(f"bulb.{i}", "POINT", collection, e["at"], lumens=400 * scale, kelvin=2700,
                              radius=0.04))
        else:
            out.append(f(e, collection, scale, cells))
    return out


# ------------------------------------------------------------------------------------------------ render + tone
def render_config(scene=None, quality="preview", resolution=(960, 640), samples=None, threads=4):
    """Cycles settings for block interiors.
    preview: 64 spp, adaptive 0.02, guiding on. final: 768 spp, adaptive 0.006 (recommend 1920 px).
    Both: light tree (many small lights + emissive fire), surface path guiding (daylight bounce through
    windows), OIDN accurate prefilter (albedo+normal), 6 diffuse bounces (interiors live on bounce light),
    glossy blur 0.5 + caustics off (no fireflies from glass/metal), 0.53-deg sun, Blackman-Harris 1.5 px,
    AgX. Indirect clamp is set by expose() relative to the exposure (so it never eats real bounce light)."""
    scene = scene or bpy.context.scene
    scene.render.engine = "CYCLES"
    cy = scene.cycles
    cy.device = "CPU"
    final = quality == "final"
    cy.samples = samples or (768 if final else 64)
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.006 if final else 0.02
    cy.adaptive_min_samples = 0
    cy.use_light_tree = True
    cy.light_sampling_threshold = 0.0
    cy.use_guiding = True
    cy.use_surface_guiding = True
    cy.use_volume_guiding = False
    cy.guiding_training_samples = 128
    cy.use_denoising = True
    cy.denoiser = "OPENIMAGEDENOISE"
    cy.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    cy.denoising_prefilter = "ACCURATE"
    cy.max_bounces = 16
    cy.diffuse_bounces = 6
    cy.glossy_bounces = 4
    cy.transmission_bounces = 8
    cy.volume_bounces = 0
    cy.transparent_max_bounces = 32
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.blur_glossy = 0.5
    cy.sample_clamp_direct = 0.0
    cy.filter_width = 1.5
    r = scene.render
    r.threads_mode = "FIXED"
    r.threads = threads
    r.resolution_x, r.resolution_y = resolution
    r.resolution_percentage = 100
    r.film_transparent = False
    if hasattr(r, "compositor_device"):
        r.compositor_device = "CPU"
    scene.display_settings.display_device = "sRGB"
    return scene


def tone(scene=None, exposure=0.0, white_balance_k=None, look="AgX - Base Contrast", tint=0.0):
    scene = scene or bpy.context.scene
    vs = scene.view_settings
    vs.view_transform = "AgX"
    try:
        vs.look = look
    except Exception:
        pass
    vs.exposure = exposure
    vs.gamma = 1.0
    vs.use_white_balance = bool(white_balance_k)
    if white_balance_k:
        vs.white_balance_temperature = white_balance_k
        vs.white_balance_tint = tint            # negative removes the pink AgX gives saturated fire-light
    _scale_clamp(scene)
    return vs


def _scale_clamp(scene, k=12.0):
    """Indirect clamp in display-relative terms: k / 2^EV scene-linear (k=12 ~ 3 stops over display white)."""
    scene.cycles.sample_clamp_indirect = k * 2.0 ** (-scene.view_settings.exposure)


def measure_luminance(scene=None, size=128, samples=32):
    """Probe render (denoised, no compositor, exposure 0) -> (log-average, 99th percentile) scene-linear luminance.
    Denoising matters: an un-denoised low-spp probe of an interior is full of near-black pixels that drag the
    log-average down 1-3 stops (lighting.measure_log_luminance has that bias)."""
    import tempfile
    import numpy as np
    scene = scene or bpy.context.scene
    r, cy = scene.render, scene.cycles
    keep = (r.resolution_x, r.resolution_y, r.resolution_percentage, cy.samples, r.filepath,
            r.image_settings.file_format, r.use_compositing, scene.view_settings.exposure, cy.use_denoising,
            cy.use_guiding)
    try:
        k = size / max(r.resolution_x, r.resolution_y)
        r.resolution_x, r.resolution_y = max(8, int(r.resolution_x * k)), max(8, int(r.resolution_y * k))
        r.resolution_percentage = 100
        cy.samples, cy.use_denoising, cy.use_guiding = samples, True, False
        r.use_compositing = False
        r.image_settings.file_format = "OPEN_EXR"
        fd, path = tempfile.mkstemp(suffix=".exr")
        os.close(fd)
        r.filepath = path
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(path)
        px = np.array(img.pixels[:], dtype=np.float32).reshape(-1, 4)
        bpy.data.images.remove(img)
        os.remove(path)
    finally:
        (r.resolution_x, r.resolution_y, r.resolution_percentage, cy.samples, r.filepath,
         r.image_settings.file_format, r.use_compositing, scene.view_settings.exposure, cy.use_denoising,
         cy.use_guiding) = keep
    lum = 0.2126 * px[:, 0] + 0.7152 * px[:, 1] + 0.0722 * px[:, 2]
    lum = np.maximum(lum, 1e-5)
    return float(np.exp(np.mean(np.log(lum)))), float(np.percentile(lum, 99.0))


def expose(scene=None, key=0.18, bias_ev=0.0, highlight=16.0):
    """Auto exposure: log-average luminance -> `key`, but never so bright that the 99th-percentile pixel
    exceeds `highlight` (x display white; AgX rolls off to white around 16), then rescale the indirect clamp.
    Needs scene.camera. Returns the EV."""
    scene = scene or bpy.context.scene
    if scene.camera is None:
        return scene.view_settings.exposure
    lav, p99 = measure_luminance(scene)
    ev = math.log2(key / max(lav, 1e-6))
    ev = min(ev, math.log2(highlight / max(p99, 1e-6)))
    ev = max(-12.0, min(12.0, ev + bias_ev))
    scene.view_settings.exposure = ev
    _scale_clamp(scene)
    return ev


# ------------------------------------------------------------------------------------------------ presets
def _windows(info, windows):
    if windows is not None:
        return windows
    return info["windows"] if info else []


def preset_voxel_day(scene=None, layout=None, windows=None, sun_elevation=42.0, sun_azimuth=None, sun_off_deg=35.0,
                     sky_strength=1.0, sun_strength=1.0, interior_lights=0.0, key=0.2, ev_bias=0.0, highlight=16.0,
                     white_balance_k=6200.0, look="AgX - Base Contrast", auto_exposure=True, replace=True):
    """Daytime: clear physical sky + sun through dust-free thin glass, portals in every window, fixtures off
    (interior_lights=0..1 dims them in). The sun azimuth defaults to `sun_off_deg` off the main window wall's
    normal so sun patches land on the floor. Exposure: log-average key 0.2 (bright interior, windows clip
    softly through AgX like a real camera exposing for the room)."""
    scene = scene or bpy.context.scene
    if replace:
        clear(scene)
    info = analyse_layout(layout) if layout is not None else None
    coll = _coll("VOXEL_Lighting_day", scene)
    if sun_azimuth is None:
        sun_azimuth = auto_azimuth(info["window_normal"] if info else (0.0, 1.0), sun_off_deg)
    ss = sky_sun(scene, sun_elevation, sun_azimuth, sun_strength, sky_strength, collection=coll)
    wins = _windows(info, windows)
    portals = sky_portals(wins, coll)
    glassify()
    fx = build_fixtures(info["layout"], coll, scale=interior_lights) if (info and interior_lights > 0) else []
    if not fx:
        adopt_v1(coll, info["layout"] if info else None, 0.0)      # V1 lanterns / hearth glow off
    tone(scene, 0.0, white_balance_k, look)
    ev = expose(scene, key, ev_bias, highlight) if auto_exposure else None
    return dict(collection=coll, sun=ss["sun"], world=ss["world"], portals=portals, fixtures=fx, exposure=ev,
                sun_azimuth=sun_azimuth, preset="voxel_day")


def preset_voxel_evening(scene=None, layout=None, windows=None, fixtures=True, intensity=1.0, sky_strength=0.006,
                         key=0.05, ev_bias=0.0, highlight=16.0, white_balance_k=3400.0, tint=-10.0, look="AgX - Base Contrast",
                         auto_exposure=True, replace=True):
    """Evening (after dusk): hearth fire 1900 K (1800 lm key + glowing embers + thin flame cards), lanterns
    (LED candle 2100 K, 110 lm), table lamps / sconces 2700 K, and a dim blue-hour sky through the windows for
    the cool/warm contrast. Low key (0.05) so it reads as night; WB 3400 K / tint -10 keeps the fire orange, not neon
    or pink. For a close-up on the fire pass ev_bias=-2..-3 (the dark frame otherwise drives the exposure up
    until the flames clip)."""
    scene = scene or bpy.context.scene
    if replace:
        clear(scene)
    info = analyse_layout(layout) if layout is not None else None
    coll = _coll("VOXEL_Lighting_evening", scene)
    night_sky(scene, strength=sky_strength)
    portals = sky_portals(_windows(info, windows), coll)
    glassify()
    fx = build_fixtures(info["layout"], coll, scale=intensity) if (info and fixtures) else []
    tone(scene, 0.0, white_balance_k, look, tint)
    ev = expose(scene, key, ev_bias, highlight) if auto_exposure else None
    return dict(collection=coll, world=scene.world, portals=portals, fixtures=fx, exposure=ev,
                preset="voxel_evening")


def preset_voxel_golden(scene=None, layout=None, windows=None, sun_elevation=5.0, sun_azimuth=None,
                        sun_off_deg=20.0, sky_strength=1.0, sun_strength=1.0, interior_lights=0.3, key=0.3,
                        ev_bias=0.0, highlight=16.0, white_balance_k=5600.0, look="AgX - Base Contrast", auto_exposure=True,
                        replace=True):
    """Golden hour: sun 5 deg up, nearly square to the window wall, so long warm (measured ~2900 K-looking) light
    shafts reach the back wall; sky goes deep blue in the shadows; fixtures at 30 % as an early-evening glow."""
    scene = scene or bpy.context.scene
    if replace:
        clear(scene)
    info = analyse_layout(layout) if layout is not None else None
    coll = _coll("VOXEL_Lighting_golden", scene)
    if sun_azimuth is None:
        sun_azimuth = auto_azimuth(info["window_normal"] if info else (0.0, 1.0), sun_off_deg)
    ss = sky_sun(scene, sun_elevation, sun_azimuth, sun_strength, sky_strength, collection=coll)
    portals = sky_portals(_windows(info, windows), coll)
    glassify()
    fx = build_fixtures(info["layout"], coll, scale=interior_lights) if (info and interior_lights > 0) else []
    if not fx:
        adopt_v1(coll, info["layout"] if info else None, 0.0)      # V1 lanterns / hearth glow off
    tone(scene, 0.0, white_balance_k, look)
    ev = expose(scene, key, ev_bias, highlight) if auto_exposure else None
    return dict(collection=coll, sun=ss["sun"], world=ss["world"], portals=portals, fixtures=fx, exposure=ev,
                sun_azimuth=sun_azimuth, preset="voxel_golden")


PRESETS = {"voxel_day": preset_voxel_day, "voxel_evening": preset_voxel_evening, "voxel_golden": preset_voxel_golden}


def apply_preset(name, scene=None, layout=None, **kw):
    return PRESETS[name](scene, layout, **kw)
