"""V6 exterior: what the window wall of the voxel house sees.

Block terrain on the SPEC 1 m grid (grass / packed earth / rough limestone, stepping away from the house), block
trees with real leaf geometry (instanced leaf clusters near, alpha leaf boxes far), real lawn grass (hair) close to
the house, a ring of distant stepped hills (cylindrical cards at 150-700 m), a physical sky (Blender
"Multiple Scattering" sky) with a matching sun lamp, and cheap aerial perspective (sky radiance in-scatter by
view distance) on everything outdoors.

    import sys; sys.path.insert(0, LIB); sys.path.insert(0, V6)
    import exterior as X
    info = X.build_exterior("layout/house.json", radius=60, seed=0)         # or a dict, or None
    X.set_sun(elevation_deg=28, azimuth_deg=215)                            # re-aims sky + sun + haze together
    X.match_sky_to_sun()                                                    # or: follow a SUN lamp V5 already made

Conventions: house occupies blocks 0..X-1, 0..Y-1 (SPEC); ground top next to the house is z = 1.0 (top of k=0).
Compass azimuth: 0 = +Y (north), 90 = +X (east). Everything goes in collection "VX_Exterior".
"""
import json
import math
import os
import sys
import time

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

LIB = os.environ.get("SFO_LIB", "/home/claude/lib")
if LIB not in sys.path:
    sys.path.insert(0, LIB)
import materials as M          # noqa: E402  (DSL T, srgb, _new_material, wood grain group)
import lighting as L           # noqa: E402  (kelvin_to_rgb, setup_render)

COLL = "VX_Exterior"
SKY_NODE = "vx_sky"
HAZE_GROUP = "VX_AerialHaze"
STATE = {"elevation": 28.0, "azimuth": 215.0, "sky_strength": 1.0, "visibility": 1800.0}

# Measured: horizontal illuminance from the Multiple-Scattering sky (sun disc off, strength 1, render units),
# by sun elevation. Used to set the sun lamp so the direct/diffuse ratio matches a clear day.
_SKY_E = {2: 2.88, 5: 5.12, 10: 8.15, 20: 11.55, 35: 14.37, 50: 16.24, 70: 17.79, 90: 18.31}
# clear-sky ratio direct-horizontal / diffuse-horizontal (rough fit to clear-sky models)
_DIRECT_RATIO = {2: 0.3, 5: 0.9, 10: 1.8, 20: 3.2, 35: 4.8, 50: 5.8, 70: 6.5, 90: 6.8}


def _interp(table, x):
    ks = sorted(table)
    x = min(max(x, ks[0]), ks[-1])
    for a, b in zip(ks, ks[1:]):
        if a <= x <= b:
            t = (x - a) / (b - a)
            return table[a] * (1 - t) + table[b] * t
    return table[ks[-1]]


def _coll(name=COLL, parent=None):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(c)
    return c


# ================================================================================================ sky + sun
def _sky_params(node, elevation, azimuth):
    node.sky_type = "MULTIPLE_SCATTERING"
    node.sun_disc = False                       # the sun is a SUN lamp (sharper, far less noise)
    node.sun_elevation = math.radians(elevation)
    node.sun_rotation = -math.radians(azimuth)  # Blender: rot 0 = sun toward +Y; compass az clockwise
    node.altitude = 50.0
    node.air_density = 1.0
    node.aerosol_density = 1.2
    node.ozone_density = 1.0


def sun_direction(elevation=None, azimuth=None):
    """Unit vector from the ground TOWARD the sun."""
    el = math.radians(STATE["elevation"] if elevation is None else elevation)
    az = math.radians(STATE["azimuth"] if azimuth is None else azimuth)
    return Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))


def sun_kelvin(elevation):
    """Approximate colour of the direct beam after the atmosphere."""
    return float(np.interp(elevation, [0, 3, 8, 15, 25, 40, 60, 90], [1800, 2300, 3200, 4300, 5000, 5500, 5800, 5900]))


def ensure_sky(scene=None, elevation=None, azimuth=None, strength=None, world_name="VX_Sky"):
    """Physical sky world (Multiple Scattering, sun disc off) + 'vx_sun' SUN lamp, aimed together."""
    scene = scene or bpy.context.scene
    w = bpy.data.worlds.get(world_name) or bpy.data.worlds.new(world_name)
    nt = w.node_tree
    sky = nt.nodes.get(SKY_NODE)
    if sky is None:
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        out = nt.nodes.new("ShaderNodeOutputWorld")
        bg = nt.nodes.new("ShaderNodeBackground")
        bg.name = "vx_bg"
        sky = nt.nodes.new("ShaderNodeTexSky")
        sky.name = SKY_NODE
        nt.links.new(sky.outputs[0], bg.inputs["Color"])
        nt.links.new(bg.outputs[0], out.inputs["Surface"])
    scene.world = w
    if hasattr(scene.world, "cycles"):
        try:
            scene.world.cycles.sampling_method = "AUTOMATIC"
        except Exception:
            pass
    sun = bpy.data.objects.get("vx_sun")
    if sun is None:
        ld = bpy.data.lights.new("vx_sun", "SUN")
        sun = bpy.data.objects.new("vx_sun", ld)
        _coll().objects.link(sun)
    set_sun(elevation, azimuth, strength)
    return w, sun


def set_sun(elevation=None, azimuth=None, strength=None, visibility=None):
    """Re-aim sky, sun lamp and aerial-haze sky radiance together. Degrees; compass azimuth."""
    if elevation is not None:
        STATE["elevation"] = float(elevation)
    if azimuth is not None:
        STATE["azimuth"] = float(azimuth)
    if strength is not None:
        STATE["sky_strength"] = float(strength)
    if visibility is not None:
        STATE["visibility"] = float(visibility)
    el, az, s = STATE["elevation"], STATE["azimuth"], STATE["sky_strength"]
    trees = [w.node_tree for w in bpy.data.worlds if w.node_tree] + [g for g in bpy.data.node_groups]
    for nt in trees:
        for n in nt.nodes:
            if n.bl_idname == "ShaderNodeTexSky" and n.name.startswith(SKY_NODE):
                _sky_params(n, el, az)
        bg = nt.nodes.get("vx_bg")
        if bg is not None:
            bg.inputs["Strength"].default_value = s
        st = nt.nodes.get("vx_sky_strength")
        if st is not None:
            st.outputs[0].default_value = s
        vis = nt.nodes.get("vx_visibility")
        if vis is not None:
            vis.outputs[0].default_value = STATE["visibility"]
    sun = bpy.data.objects.get("vx_sun")
    if sun is not None:
        d = sun_direction(el, az)
        sun.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        e_sky = _interp(_SKY_E, el) * s
        direct_h = _interp(_DIRECT_RATIO, el) * e_sky
        sun.data.energy = direct_h / max(math.sin(math.radians(max(el, 1.0))), 0.02)
        sun.data.angle = math.radians(0.53)
        sun.data.color = L.kelvin_to_rgb(sun_kelvin(el))
    return STATE


def match_sky_to_sun(scene=None, sun_obj=None):
    """If V5 (or anyone) already made a SUN lamp, aim the sky + haze at it instead of ours."""
    scene = scene or bpy.context.scene
    if sun_obj is None:
        cands = [o for o in scene.objects if o.type == "LIGHT" and o.data.type == "SUN" and o.name != "vx_sun"]
        sun_obj = cands[0] if cands else None
    if sun_obj is None:
        return None
    bpy.context.view_layer.update()            # matrix_world is stale right after a script sets rotation
    d = -(sun_obj.matrix_world.to_3x3() @ Vector((0, 0, -1)))
    w = scene.world
    if w is not None and w.node_tree:
        for n in w.node_tree.nodes:
            if n.bl_idname == "ShaderNodeBackground":
                STATE["sky_strength"] = float(n.inputs["Strength"].default_value)
                break
    el = math.degrees(math.asin(max(-1, min(1, d.z))))
    az = math.degrees(math.atan2(d.x, d.y)) % 360
    own = bpy.data.objects.get("vx_sun")
    if own is not None and own is not sun_obj:
        bpy.data.objects.remove(own)
    set_sun(el, az)
    return el, az


def _foreign_sky(scene):
    """True if the scene world was set by someone else (has a sky texture that is not ours). Syncs the haze
    strength to that world's Background strength."""
    w = scene.world
    if w is None or not w.node_tree or w.name.startswith("VX_Sky"):
        return False
    nodes = w.node_tree.nodes
    if not any(n.bl_idname == "ShaderNodeTexSky" for n in nodes):
        return False
    for n in nodes:
        if n.bl_idname == "ShaderNodeBackground":
            STATE["sky_strength"] = float(n.inputs["Strength"].default_value)
            break
    for n in nodes:
        if n.bl_idname == "ShaderNodeTexSky":
            STATE["elevation"] = math.degrees(n.sun_elevation)
            STATE["azimuth"] = (-math.degrees(n.sun_rotation)) % 360
            break
    set_sun()
    return True


# ================================================================================================ materials
def _haze_group():
    """Shader-in/shader-out: mixes in sky radiance along the view direction by 1-exp(-d/visibility).
    Cheap aerial perspective (no volume). Holds its own copy of the sky node, kept in sync by set_sun()."""
    g = bpy.data.node_groups.get(HAZE_GROUP)
    if g is not None:
        return g
    g = bpy.data.node_groups.new(HAZE_GROUP, "ShaderNodeTree")
    g.interface.new_socket("Shader", in_out="INPUT", socket_type="NodeSocketShader")
    s = g.interface.new_socket("Amount", in_out="INPUT", socket_type="NodeSocketFloat")
    s.default_value = 1.0
    g.interface.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader")
    t = M.T(g)
    gi = t.node("NodeGroupInput")
    go = t.node("NodeGroupOutput")
    cam = t.node("ShaderNodeCameraData")
    vis = t.node("ShaderNodeValue")
    vis.name = "vx_visibility"
    vis.outputs[0].default_value = STATE["visibility"]
    st = t.node("ShaderNodeValue")
    st.name = "vx_sky_strength"
    st.outputs[0].default_value = STATE["sky_strength"]
    # fac = (1 - exp(-d / vis)) * amount
    e = t.math("EXPONENT", t.mul(t.div(cam.outputs["View Distance"], vis.outputs[0]), -1.0))
    fac = t.mul(t.sub(1.0, e), gi.outputs[1])
    geo = t.node("ShaderNodeNewGeometry")
    d = t.vmath("SCALE", geo.outputs["Incoming"], scale=-1.0)
    dx, dy, dz = t.sep(d)
    d = t.comb(dx, dy, t.mx(dz, 0.01))          # in-scatter colour of the near-horizon sky
    sky = t.node("ShaderNodeTexSky")
    sky.name = SKY_NODE + "_haze"
    _sky_params(sky, STATE["elevation"], STATE["azimuth"])
    t.link(d, sky.inputs["Vector"])
    em = t.node("ShaderNodeEmission")
    t.link(sky.outputs[0], em.inputs["Color"])
    t.link(st.outputs[0], em.inputs["Strength"])
    mix = t.node("ShaderNodeMixShader")
    t.link(fac, mix.inputs[0])
    t.link(gi.outputs[0], mix.inputs[1])
    t.link(em.outputs[0], mix.inputs[2])
    t.link(mix.outputs[0], go.inputs[0])
    return g


def _finish(m, t, bsdf, out, haze=1.0):
    """Route the BSDF through the aerial-haze group."""
    hz = t.node("ShaderNodeGroup")
    hz.node_tree = _haze_group()
    hz.inputs["Amount"].default_value = haze
    t.link(bsdf.outputs[0], hz.inputs[0])
    t.link(hz.outputs[0], out.inputs["Surface"])
    return m


def _attr(t, name, kind="GEOMETRY"):
    a = t.node("ShaderNodeAttribute", attribute_name=name, attribute_type=kind)
    return a.outputs["Fac"]


def _block_rand(t):
    """per-block random 0..1: face attribute 'block_rand' (terrain) + Object Info random (instances)."""
    oi = t.node("ShaderNodeObjectInfo")
    return t.fract(t.add(_attr(t, "block_rand"), oi.outputs["Random"]))


def _bevel_normal(t, radius=0.005):
    bv = t.node("ShaderNodeBevel", samples=6)
    bv.inputs["Radius"].default_value = radius
    return bv.outputs[0]


def _earth_color(t, p, br):
    n1, _ = t.noise(p, scale=3.0, detail=4.0)
    n2, _ = t.noise(p, scale=24.0, detail=3.0)
    v = t.voronoi(p, scale=30.0)
    peb = t.smooth(v.outputs["Distance"], 0.28, 0.12)            # small pebbles
    pr, _, _ = t.rand3(v.outputs["Color"])
    base = t.ramp(t.add(t.mul(n1, 0.7), t.mul(n2, 0.3)), [(0.3, M.srgb("4a3624")), (0.55, M.srgb("6b4f35")),
                                                           (0.8, M.srgb("7e6347"))])
    pebc = t.ramp(pr, [(0.0, M.srgb("6f6a60")), (1.0, M.srgb("a39a88"))])
    col = t.mixc(t.mul(peb, 0.85), base, pebc)
    col = t.mixc(t.mul(t.sub(br, 0.5), 0.25), col, (0.0, 0.0, 0.0, 1.0), blend="MIX")
    h = t.add(t.mul(n2, 0.6), t.mul(peb, 0.6))
    return col, h


def _grass_color(t, p, br):
    n1, _ = t.noise(p, scale=0.35, detail=3.0)                    # broad lawn mottling
    n2, _ = t.noise(p, scale=9.0, detail=4.0)
    n3, _ = t.noise(p, scale=60.0, detail=2.0)                    # blade-scale speckle
    dry = t.smooth(t.add(n1, t.mul(t.sub(br, 0.5), 0.08)), 0.60, 0.74)
    g = t.ramp(t.add(t.mul(n2, 0.5), t.mul(n3, 0.5)), [(0.25, M.srgb("2c4a17")), (0.55, M.srgb("4d7326")),
                                                       (0.8, M.srgb("6f8f37"))])
    dryc = t.ramp(n3, [(0.3, M.srgb("6b6a30")), (0.8, M.srgb("857c45"))])
    col = t.mixc(t.mul(dry, 0.35), g, dryc)
    h = t.add(t.mul(n3, 0.7), t.mul(n2, 0.3))
    return col, h


def m_grass_block(name="vx_grass_block"):
    """Grass-topped earth block: lawn top, earth sides with a ragged turf fringe in the top ~15 cm."""
    m, t, bsdf, out = M._new_material(name)
    p = t.texco().outputs["Object"]
    geo = t.node("ShaderNodeNewGeometry")
    _, _, nz = t.sep(geo.outputs["Normal"])
    br = _block_rand(t)
    gcol, gh = _grass_color(t, p, br)
    ecol, eh = _earth_color(t, p, br)
    _, _, z = t.sep(p)
    fz = t.fract(z)
    fr, _ = t.noise(p, scale=18.0, detail=3.0)
    fringe = t.smooth(fz, t.add(0.80, t.mul(fr, 0.14)), t.add(0.86, t.mul(fr, 0.14)))
    top = t.smooth(nz, 0.5, 0.7)
    isg = t.mx(top, fringe)
    col = t.mixc(isg, ecol, gcol)
    h = t.lerp(eh, gh, isg)
    M.P(bsdf, Base_Color=col, Roughness=0.88, Specular_IOR_Level=0.35)
    t.link(t.lerp(0.95, 0.85, isg), bsdf.inputs["Roughness"])
    t.link(t.bump(h, 0.45, 0.004, normal=_bevel_normal(t)), bsdf.inputs["Normal"])
    # thin-leaf translucency on the lawn top
    t.link(t.mul(isg, 0.08), bsdf.inputs["Subsurface Weight"])
    return _finish(m, t, bsdf, out)


def m_packed_earth(name="vx_packed_earth"):
    m, t, bsdf, out = M._new_material(name)
    p = t.texco().outputs["Object"]
    col, h = _earth_color(t, p, _block_rand(t))
    M.P(bsdf, Base_Color=col, Roughness=0.95, Specular_IOR_Level=0.3)
    t.link(t.bump(h, 0.5, 0.004, normal=_bevel_normal(t)), bsdf.inputs["Normal"])
    return _finish(m, t, bsdf, out)


def m_stone_rough(name="vx_stone_rough"):
    """Weathered limestone block: fractured rubble faces, cracks, lichen dots, darker damp base."""
    m, t, bsdf, out = M._new_material(name)
    p = t.texco().outputs["Object"]
    br = _block_rand(t)
    v = t.voronoi(p, scale=4.0, feature="DISTANCE_TO_EDGE")
    crack = t.smooth(v.outputs["Distance"], 0.035, 0.0)
    v2 = t.voronoi(p, scale=4.0)
    r1, r2, _ = t.rand3(v2.outputs["Color"])
    n1, _ = t.noise(p, scale=6.0, detail=6.0, rough=0.6)
    n2, _ = t.noise(p, scale=40.0, detail=3.0)
    base = t.ramp(t.add(t.mul(n1, 0.6), t.mul(r1, 0.4)),
                  [(0.2, M.srgb("6f6a62")), (0.5, M.srgb("948d80")), (0.8, M.srgb("b3ab9a"))])
    base = t.mixc(t.mul(t.sub(br, 0.5), 0.3), base, (0.0, 0.0, 0.0, 1.0))
    lich_n, _ = t.noise(p, scale=14.0, detail=2.0)
    lich = t.mul(t.smooth(lich_n, 0.66, 0.70), t.smooth(r2, 0.4, 0.7))
    col = t.mixc(t.mul(lich, 0.7), base, M.srgb("a8a46a"))
    col = t.mixc(t.mul(crack, 0.8), col, M.srgb("2e2b27"))
    h = t.sub(t.add(t.mul(n1, 0.5), t.mul(n2, 0.25)), t.mul(crack, 0.8))
    h = t.add(h, t.mul(r2, 0.6))                                  # each fracture plane at its own depth
    M.P(bsdf, Base_Color=col, Roughness=0.9, Specular_IOR_Level=0.4)
    t.link(t.bump(h, 0.7, 0.01, normal=_bevel_normal(t, 0.008)), bsdf.inputs["Normal"])
    return _finish(m, t, bsdf, out)


def m_log(name="vx_oak_log", bark=("3a2d22", "5c4a39", "7a6852"), birch=False):
    """Log block: bark on the sides (vertical fissures / birch lenticels), end grain rings from the library
    SFO_WoodGrain group on the top/bottom faces."""
    m, t, bsdf, out = M._new_material(name)
    p = t.texco().outputs["Object"]
    px, py, pz = t.sep(p)
    geo = t.node("ShaderNodeNewGeometry")
    _, _, nz = t.sep(geo.outputs["Normal"])
    isend = t.smooth(t.absv(nz), 0.6, 0.8)
    br = _block_rand(t)
    # ---- bark: coordinate around the block perimeter (u) and up (z)
    u = t.add(px, py)
    if birch:
        n1, _ = t.noise(t.comb(t.mul(u, 1.0), t.mul(pz, 9.0), 0.0), scale=6.0, detail=3.0)
        dash = t.smooth(n1, 0.68, 0.72)
        n2, _ = t.noise(p, scale=3.0, detail=3.0)
        bc = t.ramp(n2, [(0.2, M.srgb("8f877a")), (0.75, M.srgb("c2baa9"))])
        bc = t.mixc(dash, bc, M.srgb("2b2622"))
        bh = t.sub(0.0, dash)
    else:
        n1, _ = t.noise(t.comb(t.mul(u, 7.0), t.mul(pz, 0.9), 0.0), scale=3.0, detail=5.0, dist=0.6)
        ridge = t.absv(t.sub(t.mul(n1, 2.0), 1.0))
        ridge = t.smooth(ridge, 0.05, 0.5)
        n2, _ = t.noise(p, scale=25.0, detail=3.0)
        bc = t.ramp(t.add(t.mul(ridge, 0.75), t.mul(n2, 0.25)),
                    [(0.0, M.srgb(bark[0])), (0.55, M.srgb(bark[1])), (1.0, M.srgb(bark[2]))])
        bh = t.add(ridge, t.mul(n2, 0.2))
    # ---- end grain: group grain along X of its vector -> feed (z, x-cx, y-cy) so rings lie in the XY plane
    cx = t.add(t.floor(px), 0.5)
    cy = t.add(t.floor(py), 0.5)
    rx, ry = t.sub(px, cx), t.sub(py, cy)
    wg = t.group("SFO_WoodGrain", Vector=t.comb(pz, rx, ry), Light_Color=M.srgb("c9a57a"),
                 Dark_Color=M.srgb("8a6444"), Ring_Density=28.0, Ring_Contrast=0.7, Seed=t.mul(br, 50.0))
    rad = t.vmath("LENGTH", t.comb(rx, ry, 0.0))
    barkring = t.smooth(rad, 0.40, 0.44)          # bark rim around the end face
    endc = t.mixc(barkring, wg.outputs["Color"], M.srgb(bark[0] if not birch else "d8d2c4"))
    col = t.mixc(isend, bc, endc)
    h = t.lerp(bh, wg.outputs["Height"], isend)
    M.P(bsdf, Base_Color=col, Roughness=0.85, Specular_IOR_Level=0.35)
    t.link(t.bump(h, 0.6, 0.006, normal=_bevel_normal(t, 0.006)), bsdf.inputs["Normal"])
    return _finish(m, t, bsdf, out)


def m_leaf(name="vx_leaf", hue=("2d5a1a", "4f7d26", "7a9a35"), translucent=0.35, rough=0.45):
    """Real leaf blades (geometry): per-leaf colour from face attribute 'leaf_rand', per-block from object random,
    thin-sheet translucency, waxy top sheen."""
    m, t, bsdf, out = M._new_material(name)
    lr = _attr(t, "leaf_rand")
    oi = t.node("ShaderNodeObjectInfo")
    v = t.fract(t.add(t.mul(lr, 0.8), t.mul(oi.outputs["Random"], 0.35)))
    col = t.ramp(v, [(0.0, M.srgb(hue[0])), (0.55, M.srgb(hue[1])), (1.0, M.srgb(hue[2]))])
    p = t.texco().outputs["UV"]
    pu, pv, _ = t.sep(p)
    vein = t.smooth(t.absv(t.sub(pu, 0.5)), 0.03, 0.0)            # midrib
    col = t.mixc(t.mul(vein, 0.25), col, M.srgb("b7c46a"))
    M.P(bsdf, Base_Color=col, Roughness=rough, Specular_IOR_Level=0.5)
    tr = t.node("ShaderNodeBsdfTranslucent")
    t.link(t.mixc(0.0, col, col, blend="MIX"), tr.inputs["Color"])
    mix = t.node("ShaderNodeMixShader")
    mix.inputs[0].default_value = translucent
    t.link(bsdf.outputs[0], mix.inputs[1])
    t.link(tr.outputs[0], mix.inputs[2])
    hz = t.node("ShaderNodeGroup")
    hz.node_tree = _haze_group()
    t.link(mix.outputs[0], hz.inputs[0])
    t.link(hz.outputs[0], out.inputs["Surface"])
    m.use_backface_culling = False
    return m


def m_leaf_box(name="vx_leaf_box", hue=("26491a", "47722a", "6c903a"), coverage=0.62, cell=11.0):
    """Cheap leaf block for distant trees and the dense core of near ones: alpha-cut leaf blobs on box faces."""
    m, t, bsdf, out = M._new_material(name)
    p = t.texco().outputs["Object"]
    v = t.voronoi(p, scale=cell)
    r1, r2, _ = t.rand3(v.outputs["Color"])
    d = v.outputs["Distance"]
    leaf = t.smooth(d, t.add(0.25, t.mul(r2, 0.25 * coverage)), 0.12)
    oi = t.node("ShaderNodeObjectInfo")
    col = t.ramp(t.fract(t.add(r1, t.mul(oi.outputs["Random"], 0.3))),
                 [(0.0, M.srgb(hue[0])), (0.6, M.srgb(hue[1])), (1.0, M.srgb(hue[2]))])
    shade = t.lerp(0.45, 1.0, t.smooth(d, 0.45, 0.0))
    col = t.scalec(col, shade)
    M.P(bsdf, Base_Color=col, Roughness=0.55, Specular_IOR_Level=0.4)
    t.link(t.clamp01(t.add(leaf, coverage - 0.55)), bsdf.inputs["Alpha"])
    t.link(t.bump(leaf, 0.5, 0.01), bsdf.inputs["Normal"])
    tr = t.node("ShaderNodeBsdfTranslucent")
    t.link(col, tr.inputs["Color"])
    tp = t.node("ShaderNodeBsdfTransparent")
    mix = t.node("ShaderNodeMixShader")
    mix.inputs[0].default_value = 0.12
    t.link(bsdf.outputs[0], mix.inputs[1])
    t.link(tr.outputs[0], mix.inputs[2])
    # alpha through Principled Alpha only covers the principled part; mix translucent part with transparent too
    mix2 = t.node("ShaderNodeMixShader")
    t.link(t.clamp01(t.add(leaf, coverage + 0.25)), mix2.inputs[0])    # near-opaque: a dense crown
    t.link(tp.outputs[0], mix2.inputs[1])
    t.link(mix.outputs[0], mix2.inputs[2])
    bsdf.inputs["Alpha"].default_value = 1.0
    for l in list(bsdf.inputs["Alpha"].links):
        t.nt.links.remove(l)
    hz = t.node("ShaderNodeGroup")
    hz.node_tree = _haze_group()
    t.link(mix2.outputs[0], hz.inputs[0])
    t.link(hz.outputs[0], out.inputs["Surface"])
    return m


def m_grass_hair(name="vx_grass_hair"):
    """Lawn blades on the hair particle system: root-to-tip gradient, per-strand hue, translucent."""
    m, t, bsdf, out = M._new_material(name)
    hi = t.node("ShaderNodeHairInfo")
    r = hi.outputs["Random"]
    it = hi.outputs["Intercept"]
    col = t.ramp(r, [(0.0, M.srgb("2a4a15")), (0.5, M.srgb("4f7a24")), (0.85, M.srgb("6f9233")),
                     (1.0, M.srgb("a39a52"))])
    col = t.scalec(col, t.lerp(0.35, 1.05, t.powr(it, 0.6)))      # dark at the roots (self-shadowed thatch)
    M.P(bsdf, Base_Color=col, Roughness=0.5, Specular_IOR_Level=0.45)
    tr = t.node("ShaderNodeBsdfTranslucent")
    t.link(col, tr.inputs["Color"])
    mix = t.node("ShaderNodeMixShader")
    mix.inputs[0].default_value = 0.3
    t.link(bsdf.outputs[0], mix.inputs[1])
    t.link(tr.outputs[0], mix.inputs[2])
    hz = t.node("ShaderNodeGroup")
    hz.node_tree = _haze_group()
    t.link(mix.outputs[0], hz.inputs[0])
    t.link(hz.outputs[0], out.inputs["Surface"])
    return m


def m_far_hills(name="vx_far_hills", band=0):
    """Distant stepped hills: forest blobs, grass terraces, rock + snow on the high band; strong haze."""
    m, t, bsdf, out = M._new_material(name)
    p = t.texco().outputs["Object"]
    _, _, z = t.sep(p)
    v = t.voronoi(p, scale=0.35 / (1 + band), feature="F1")
    r1, _, _ = t.rand3(v.outputs["Color"])
    tree = t.smooth(v.outputs["Distance"], 0.5, 0.2)
    n1, _ = t.noise(p, scale=0.05, detail=3.0)
    grass = t.ramp(n1, [(0.3, M.srgb("3f6224")), (0.7, M.srgb("5f7f33"))])
    forest = t.ramp(r1, [(0.0, M.srgb("1e3514")), (1.0, M.srgb("2f4a1c"))])
    col = t.mixc(t.mul(tree, 0.85), grass, forest)
    rock = t.smooth(z, 35.0, 60.0)
    col = t.mixc(rock, col, M.srgb("7a776e"))
    snow = t.smooth(t.add(z, t.mul(n1, 30.0)), 105.0, 115.0)
    col = t.mixc(snow, col, M.srgb("e8ecef"))
    M.P(bsdf, Base_Color=col, Roughness=0.9, Specular_IOR_Level=0.3)
    return _finish(m, t, bsdf, out)


def m_far_ground(name="vx_far_ground"):
    m, t, bsdf, out = M._new_material(name)
    p = t.texco().outputs["Object"]
    col, _ = _grass_color(t, p, 0.5)
    v = t.voronoi(p, scale=0.12)
    tree = t.smooth(v.outputs["Distance"], 0.35, 0.15)
    col = t.mixc(t.mul(tree, 0.7), col, M.srgb("22391a"))
    M.P(bsdf, Base_Color=col, Roughness=0.9)
    return _finish(m, t, bsdf, out)


_MAT_BUILDERS = {
    "grass_block": m_grass_block, "packed_earth": m_packed_earth, "stone_rough": m_stone_rough,
    "oak_log": lambda n: m_log(n), "birch_log": lambda n: m_log(n, birch=True),
    "spruce_log": lambda n: m_log(n, bark=("2a211b", "3e3128", "564538")),
    "leaves": lambda n: m_leaf(n), "leaves_birch": lambda n: m_leaf(n, hue=("4a7a22", "6e9a2e", "a3b64a")),
    "leaves_spruce": lambda n: m_leaf(n, hue=("16301a", "21402a", "335a33"), translucent=0.2, rough=0.4),
    "leaves_box": lambda n: m_leaf_box(n),
    "leaves_box_birch": lambda n: m_leaf_box(n, hue=("3e6a20", "62902c", "93ab44")),
    "leaves_box_spruce": lambda n: m_leaf_box(n, hue=("122816", "1d3a22", "2c4f2e"), coverage=0.75, cell=16.0),
    "grass_hair": m_grass_hair, "far_ground": m_far_ground,
    "far_hills0": lambda n: m_far_hills(n, 0), "far_hills1": lambda n: m_far_hills(n, 1),
    "far_hills2": lambda n: m_far_hills(n, 2),
}
OVERRIDES = {}      # block id -> bpy material (e.g. V2's block materials); filled by build_exterior(materials=)


def mat(key):
    if key in OVERRIDES:
        return OVERRIDES[key]
    name = "vx6_" + key
    m = bpy.data.materials.get(name)
    return m if m is not None else _MAT_BUILDERS[key](name)


def _try_v2():
    """Use V2's block materials for ids it provides, if that thread has delivered."""
    for d in ("/home/claude/v2", "/mnt/project-files/voxel_house/contrib/v2-block-materials"):
        f = os.path.join(d, "block_materials.py")
        if os.path.exists(f):
            if d not in sys.path:
                sys.path.insert(0, d)
            try:
                import block_materials as BM  # noqa
                out = {}
                for k in ("packed_earth", "stone_rough", "oak_log"):
                    try:
                        out[k] = BM.get(k)
                    except Exception:
                        pass
                return out
            except Exception as e:  # pragma: no cover
                print("[v6] V2 block_materials not usable:", e)
    return {}


# ================================================================================================ noise
def _value_noise(shape, cell, rng):
    """smooth value noise on a grid (bicubic-ish via smoothstep), values 0..1"""
    gx = int(math.ceil(shape[0] / cell)) + 2
    gy = int(math.ceil(shape[1] / cell)) + 2
    g = rng.random((gx, gy))
    xs = np.arange(shape[0]) / cell
    ys = np.arange(shape[1]) / cell
    x0 = xs.astype(int)
    y0 = ys.astype(int)
    fx = xs - x0
    fy = ys - y0
    fx = fx * fx * (3 - 2 * fx)
    fy = fy * fy * (3 - 2 * fy)
    a = g[x0][:, y0]
    b = g[x0 + 1][:, y0]
    c = g[x0][:, y0 + 1]
    d = g[x0 + 1][:, y0 + 1]
    fx = fx[:, None]
    fy = fy[None, :]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def _fbm(shape, rng, cells=(24, 11, 5)):
    out = np.zeros(shape)
    amp, tot = 1.0, 0.0
    for c in cells:
        out += amp * _value_noise(shape, c, rng)
        tot += amp
        amp *= 0.5
    return out / tot


# ================================================================================================ layout
def _load(layout):
    if isinstance(layout, str):
        with open(layout) as f:
            return json.load(f)
    return layout


def window_dirs(layout):
    """Plan directions of the walls that hold glass blocks (from the SPEC layout), most glass first."""
    layout = _load(layout)
    if not layout:
        return [(0.0, -1.0)]
    X, Y = layout["size"][0], layout["size"][1]
    glass = {k for k, v in layout.get("palette", {}).items() if v == "glass"}
    cnt = {(-1.0, 0.0): 0, (1.0, 0.0): 0, (0.0, -1.0): 0, (0.0, 1.0): 0}
    for layer in layout.get("layers", []):
        for j, row in enumerate(layer):
            for i, ch in enumerate(row):
                if ch in glass:
                    if i <= 1: cnt[(-1.0, 0.0)] += 1
                    if i >= X - 2: cnt[(1.0, 0.0)] += 1
                    if j <= 1: cnt[(0.0, -1.0)] += 1
                    if j >= Y - 2: cnt[(0.0, 1.0)] += 1
    best = sorted(cnt.items(), key=lambda kv: -kv[1])
    out = [d for d, c in best if c > 0 and c >= 0.3 * best[0][1]]
    return out or [(0.0, -1.0)]


def _layout_size(layout):
    if layout is None:
        return (14, 10, 10)
    if isinstance(layout, str):
        with open(layout) as f:
            layout = json.load(f)
    return tuple(layout.get("size", (14, 10, 10)))


# ================================================================================================ terrain
def plan_terrain(size, radius=60, seed=0, flat=4, rise=0.11, amp=4.0, cliff=3, vistas=((0.0, -1.0),),
                 vista_width_deg=70.0, vista_keep=0.25):
    """Integer heightfield (blocks above k=0) on the 1 m grid around the house footprint.
    vistas: plan directions the window walls face; terrain rise there is cut to vista_keep so the view opens
    onto the distant hills instead of a terrace wall.
    Returns dict with i0, j0, h (int array, -999 = outside), grid of distances, top material ids."""
    X, Y = size[0], size[1]
    rng = np.random.default_rng(seed)
    i0, j0 = -radius, -radius
    nx, ny = X + 2 * radius, Y + 2 * radius
    ii = np.arange(nx)[:, None] + i0 + 0.5
    jj = np.arange(ny)[None, :] + j0 + 0.5
    dx = np.maximum(np.maximum(-ii, ii - X), 0)
    dy = np.maximum(np.maximum(-jj, jj - Y), 0)
    dist = np.hypot(dx, dy)
    n = _fbm((nx, ny), rng)
    n2 = _fbm((nx, ny), rng, cells=(9, 4))
    ramp = np.clip(dist - flat, 0, None)
    ang = np.arctan2(jj - Y / 2, ii - X / 2) + 0 * ii
    open_ = np.zeros_like(ang)
    for vx, vy in vistas or ():
        da = np.abs((ang - math.atan2(vy, vx) + math.pi) % (2 * math.pi) - math.pi)
        open_ = np.maximum(open_, np.clip(1 - da / math.radians(vista_width_deg), 0, 1))
    open_ = open_ * open_ * (3 - 2 * open_)
    ramp = ramp * (1 - (1 - vista_keep) * open_)
    hf = ramp * rise * (0.6 + 0.8 * n) + amp * (n - 0.35) * np.clip(ramp / 12.0, 0, 1)
    hf += 2.5 * np.clip(n2 - 0.62, 0, None) / 0.38 * np.clip(ramp / 8.0, 0, 1)   # knolls/outcrops
    h = np.floor(np.maximum(hf, 0)).astype(int)
    h[dist <= flat] = 0
    # circle footprint (around the house centre)
    cxx, cyy = X / 2, Y / 2
    rr = np.hypot(ii - cxx, jj - cyy)
    outside = rr > radius + max(X, Y) / 2
    house = (ii > 0) & (ii < X) & (jj > 0) & (jj < Y)
    h[outside] = -999
    h[house] = -998
    # top type: 0 grass, 2 stone (steep drop to a neighbour)
    hp = np.pad(np.where(h < 0, 0, h), 1, mode="edge")
    drop = np.zeros_like(h)
    for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        drop = np.maximum(drop, h - hp[1 + sx:1 + sx + nx, 1 + sy:1 + sy + ny])
    top = np.where(drop >= cliff, 2, 0)
    return {"i0": i0, "j0": j0, "h": h, "dist": dist, "top": top, "size": size, "radius": radius}


def _mesh_from(name, verts, faces, mats, attrs, materials, coll):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for m in materials:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", np.asarray(mats, dtype=np.int32))
    for an, vals in attrs.items():
        a = me.attributes.new(an, "FLOAT", "FACE")
        a.data.foreach_set("value", np.asarray(vals, dtype=np.float32))
    me.update()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def build_terrain(plan, near=30.0, bottom=-3, coll=None):
    """Culled block faces: one object for <= near m (full shading), one for the outer ring.
    Face attribute block_rand = per-block random (shared by all faces of a block)."""
    coll = coll or _coll()
    h, i0, j0, top, dist = plan["h"], plan["i0"], plan["j0"], plan["top"], plan["dist"]
    nx, ny = h.shape
    rnd = np.random.default_rng(1234).random((nx, ny, 64))
    mats = [mat("grass_block"), mat("packed_earth"), mat("stone_rough")]
    groups = {"near": ([], [], [], []), "far": ([], [], [], [])}

    def quad(g, vs, mi, r):
        V, F, MI, R = groups[g]
        b = len(V)
        V.extend(vs)
        F.append((b, b + 1, b + 2, b + 3))
        MI.append(mi)
        R.append(r)

    def side_mat(d, topm):
        if d == 0:
            return 0 if topm == 0 else 2
        if d <= 2 and topm == 0:
            return 1
        return 2

    for a in range(nx):
        for b in range(ny):
            hh = h[a, b]
            if hh < 0:
                continue
            g = "near" if dist[a, b] <= near else "far"
            x, y = a + i0, b + j0
            zt = hh + 1
            tm = top[a, b]
            quad(g, [(x, y, zt), (x + 1, y, zt), (x + 1, y + 1, zt), (x, y + 1, zt)], tm, rnd[a, b, hh % 64])
            for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                aa, bb = a + sx, b + sy
                if 0 <= aa < nx and 0 <= bb < ny:
                    hn = h[aa, bb]
                    if hn == -998:       # house footprint: the house foundation fills it to z = 1
                        hn = 0
                    elif hn == -999:
                        hn = bottom - 1
                else:
                    hn = bottom - 1
                if hn >= hh:
                    continue
                for k in range(hh, hn, -1):      # block k spans z in [k, k+1]; visible ones k > hn
                    z0, z1 = k, k + 1
                    d = hh - k
                    mi = side_mat(d, tm)
                    r = rnd[a, b, k % 64]
                    if sx == 1:
                        vs = [(x + 1, y, z0), (x + 1, y + 1, z0), (x + 1, y + 1, z1), (x + 1, y, z1)]
                    elif sx == -1:
                        vs = [(x, y + 1, z0), (x, y, z0), (x, y, z1), (x, y + 1, z1)]
                    elif sy == 1:
                        vs = [(x + 1, y + 1, z0), (x, y + 1, z0), (x, y + 1, z1), (x + 1, y + 1, z1)]
                    else:
                        vs = [(x, y, z0), (x + 1, y, z0), (x + 1, y, z1), (x, y, z1)]
                    quad(g, vs, mi, r)
    obs = {}
    for g, (V, F, MI, R) in groups.items():
        if F:
            ob = _mesh_from(f"vx_terrain_{g}", V, F, MI, {"block_rand": R}, mats, coll)
            obs[g] = ob
    return obs


def build_grass_hair(plan, radius=15.0, density=70.0, length=0.075, children=24, coll=None, seed=0):
    """Real lawn: hair-particle blades on the grass tops within `radius` m of the house.
    density = parent strands per m2 (x `children` interpolated children; ~1700 blades/m2 by default)."""
    coll = coll or _coll()
    h, i0, j0, top, dist = plan["h"], plan["i0"], plan["j0"], plan["top"], plan["dist"]
    V, F = [], []
    for a, b in zip(*np.nonzero((h >= 0) & (dist <= radius) & (top == 0))):
        x, y, z = a + i0, b + j0, h[a, b] + 1
        n = len(V)
        V += [(x, y, z), (x + 1, y, z), (x + 1, y + 1, z), (x, y + 1, z)]
        F.append((n, n + 1, n + 2, n + 3))
    if not F:
        return None
    me = bpy.data.meshes.new("vx_grass_emitter")
    me.from_pydata(V, [], F)
    me.materials.append(mat("grass_hair"))
    ob = bpy.data.objects.new("vx_grass_emitter", me)
    coll.objects.link(ob)
    # density falls off over the last 5 m so the lawn blends into the textured block tops
    vg = ob.vertex_groups.new(name="density")
    X, Y = plan["size"][0], plan["size"][1]
    for vi, (vx, vy, _) in enumerate(V):
        d = math.hypot(max(-vx, vx - X, 0.0), max(-vy, vy - Y, 0.0))
        vg.add([vi], float(min(1.0, max(0.05, (radius - d) / 5.0))), "REPLACE")
    mod = ob.modifiers.new("grass", "PARTICLE_SYSTEM")
    ps = mod.particle_system
    ps.seed = seed
    st = ps.settings
    st.type = "HAIR"
    st.count = int(len(F) * density)
    st.use_advanced_hair = True
    st.emit_from = "FACE"
    st.use_emit_random = True
    st.use_even_distribution = True
    # with advanced hair the strand length is the emit velocity: normal_factor (m) + random velocity (m)
    st.normal_factor = length
    st.factor_random = 0.45 * length   # leaning blades
    st.length_random = 0.6 if hasattr(st, "length_random") else 0.0
    st.hair_step = 3
    st.display_step = 2
    st.render_step = 3
    st.child_type = "INTERPOLATED"
    st.child_percent = 2
    st.rendered_child_count = children
    st.child_radius = 0.025
    st.clump_factor = 0.3
    st.roughness_1 = 0.012
    st.roughness_1_size = 1.0
    st.roughness_endpoint = 0.01
    st.child_length = 1.0
    st.child_length_threshold = 0.45
    st.root_radius = 1.0
    st.tip_radius = 0.0
    st.radius_scale = 0.0024           # ~2.4 mm wide blades at the root
    st.use_close_tip = True
    st.material_slot = "vx6_grass_hair"
    ps.vertex_group_density = "density"
    ob.show_instancer_for_render = False    # render only the blades; the block tops are the terrain mesh
    return ob


# ================================================================================================ trees
def _leaf_cluster_mesh(name, n_leaves=2600, leaf_len=0.10, seed=0, needle=False):
    """One 1 m leaf block: real leaf blades (7-vertex blades with a folded midrib, random tilt), 70 % of them
    within 0.18 m of the block surface so the block outline reads; plus a dense alpha-cut core.
    Mesh spans [0,1]^3 (its object origin is the block corner)."""
    rng = np.random.default_rng(seed)
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.new("UVMap")
    lr_l = bm.faces.layers.float.new("leaf_rand")
    if needle:
        n_leaves = int(n_leaves * 1.6)
        leaf_len *= 0.7
    for _ in range(n_leaves):
        p = rng.random(3)
        if rng.random() < 0.7:                    # push toward the nearest face of the block
            ax = rng.integers(3)
            p[ax] = rng.choice([rng.uniform(0.0, 0.16), rng.uniform(0.84, 1.0)])
        L = leaf_len * rng.uniform(0.7, 1.25)
        W = L * (0.18 if needle else rng.uniform(0.42, 0.55))
        fold = rng.uniform(0.15, 0.4) * W
        # blade in local (u along length, v across); midrib raised -> V fold; tip droop
        prof = [(0.0, 0.0, 0.0), (0.3 * L, -0.5 * W, 0.0), (0.7 * L, -0.38 * W, -0.15 * L),
                (L, 0.0, -0.3 * L * rng.uniform(0.2, 1.0)), (0.7 * L, 0.38 * W, -0.15 * L), (0.3 * L, 0.5 * W, 0.0),
                (0.45 * L, 0.0, fold)]
        # random orientation, mostly facing up/out
        q = rng.normal(size=3)
        q /= np.linalg.norm(q)
        up = np.array([0.0, 0.0, 1.0]) * 0.6 + (p - 0.5) * 1.2 + rng.normal(size=3) * 0.5
        up /= np.linalg.norm(up)
        u = np.cross(up, q)
        if np.linalg.norm(u) < 1e-3:
            continue
        u /= np.linalg.norm(u)
        v = np.cross(up, u)
        vs = [bm.verts.new(p + a * u + b * v + c * up) for a, b, c in prof]
        r = rng.random()
        uvs = [(0.5, 0.0), (0.0, 0.3), (0.1, 0.7), (0.5, 1.0), (0.9, 0.7), (1.0, 0.3), (0.5, 0.45)]
        mid = vs[6]
        for tri in ((0, 1, 6), (1, 2, 6), (2, 3, 6), (3, 4, 6), (4, 5, 6), (5, 0, 6)):
            f = bm.faces.new([vs[tri[0]], vs[tri[1]], mid] if tri[2] == 6 else [vs[i] for i in tri])
            f[lr_l] = r
            for lp, idx in zip(f.loops, (tri[0], tri[1], 6)):
                lp[uv_l].uv = uvs[idx]
    bm.faces.layers.float  # noqa
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    # copy the bmesh float layer to a named FACE attribute (bmesh layers become attributes automatically)
    return me


def _cube_mesh(name, inset=0.0):
    me = bpy.data.meshes.get(name)
    if me:
        return me
    a, b = inset, 1 - inset
    V = [(a, a, a), (b, a, a), (b, b, a), (a, b, a), (a, a, b), (b, a, b), (b, b, b), (a, b, b)]
    F = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], F)
    return me


_SPECIES = {
    "oak": dict(log="oak_log", leaves="leaves", box="leaves_box", trunk=(4, 6), shape="round"),
    "birch": dict(log="birch_log", leaves="leaves_birch", box="leaves_box_birch", trunk=(5, 7), shape="narrow"),
    "spruce": dict(log="spruce_log", leaves="leaves_spruce", box="leaves_box_spruce", trunk=(6, 9), shape="cone"),
}


def tree_blocks(species, rng):
    """Block plan of one tree: list of (di, dj, dk, kind) relative to the trunk base block, kind log/leaf."""
    sp = _SPECIES[species]
    th = int(rng.integers(sp["trunk"][0], sp["trunk"][1] + 1))
    out = [(0, 0, k, "log") for k in range(th)]
    if sp["shape"] == "round":
        layers = [(th - 3, 2), (th - 2, 2), (th - 1, 1), (th, 1)]
    elif sp["shape"] == "narrow":
        layers = [(th - 3, 1), (th - 2, 2), (th - 1, 1), (th, 1), (th + 1, 0)]
    else:
        layers = [(k, r) for k, r in zip(range(2, th + 2), [3, 2, 2, 2, 1, 1, 1, 1, 0, 0][-(th):])]
        layers = [(2 + i, max(0, int(round(2.6 * (1 - i / (th - 1)))))) for i in range(th)]
        layers.append((th + 1, 0))
    for k, r in layers:
        for di in range(-r, r + 1):
            for dj in range(-r, r + 1):
                if (di, dj) == (0, 0) and k < th:
                    continue
                if r >= 2 and abs(di) == r and abs(dj) == r and rng.random() < 0.5:
                    continue                         # knock off most corners
                if r >= 1 and abs(di) == r and abs(dj) == r and rng.random() < 0.2:
                    continue
                if sp["shape"] == "cone" and r >= 1 and abs(di) + abs(dj) > r + 1:
                    continue
                out.append((di, dj, k, "leaf"))
    return out


def build_trees(plan, count=None, near=45.0, seed=0, coll=None, min_dist=9.0, spacing=7.0, leaf_detail=1.0, keep_clear=(),
                species_mix=(("oak", 0.5), ("birch", 0.3), ("spruce", 0.2))):
    """Scatter block trees on grass tops. Logs and leaves are linked-duplicate 1 m block instances.
    Near trees (<= near m from the house) get real-leaf clusters + dark core; far trees get alpha leaf boxes."""
    coll = coll or _coll()
    tcoll = _coll("VX_Trees", coll)
    rng = np.random.default_rng(seed + 7)
    h, i0, j0, top, dist = plan["h"], plan["i0"], plan["j0"], plan["top"], plan["dist"]
    R = plan["radius"]
    cand = np.argwhere((h >= 0) & (top == 0) & (dist >= min_dist) & (dist <= R - 3))
    rng.shuffle(cand)
    if count is None:
        count = int(len(cand) / 380)
    placed = []
    for a, b in cand:
        if len(placed) >= count:
            break
        if any((a - pa) ** 2 + (b - pb) ** 2 < spacing ** 2 for pa, pb, _ in placed):
            continue
        if any((a + i0 + 0.5 - px) ** 2 + (b + j0 + 0.5 - py) ** 2 < pr ** 2 for px, py, pr in keep_clear):
            continue
        r = rng.random()
        acc, sp = 0.0, species_mix[-1][0]
        for name, w in species_mix:
            acc += w
            if r < acc:
                sp = name
                break
        placed.append((a, b, sp))
    # shared meshes
    clusters = {}
    for sp in _SPECIES:
        clusters[sp] = [None] * 3
    log_me = _cube_mesh("vx_block_cube")
    core_me = _cube_mesh("vx_leaf_core", inset=0.14)
    nobj = 0
    for a, b, sp in placed:
        spec = _SPECIES[sp]
        x0, y0, z0 = a + i0, b + j0, h[a, b] + 1
        isnear = dist[a, b] <= near
        for di, dj, dk, kind in tree_blocks(sp, rng):
            loc = (x0 + di, y0 + dj, z0 + dk)
            if kind == "log":
                ob = bpy.data.objects.new(f"vx_{sp}_log", log_me)
                ob.material_slots and None
                ob.data.materials.clear() if False else None
                ob.location = loc
                _set_obj_mat(ob, mat(spec["log"]))
                tcoll.objects.link(ob)
                nobj += 1
                continue
            if isnear:
                vi = int(rng.integers(3))
                if clusters[sp][vi] is None:
                    me = _leaf_cluster_mesh(f"vx_leafcluster_{sp}_{vi}", n_leaves=int(2600 * leaf_detail),
                                            seed=vi + 10 * list(_SPECIES).index(sp), needle=(sp == "spruce"))
                    me.materials.append(mat(spec["leaves"]))
                    clusters[sp][vi] = me
                ob = bpy.data.objects.new(f"vx_{sp}_leaves", clusters[sp][vi])
                rot = int(rng.integers(4)) * (math.pi / 2)
                ob.matrix_world = (Matrix.Translation(Vector(loc) + Vector((0.5, 0.5, 0.0)))
                                   @ Matrix.Rotation(rot, 4, "Z") @ Matrix.Translation((-0.5, -0.5, 0.0)))
                tcoll.objects.link(ob)
                core = bpy.data.objects.new(f"vx_{sp}_leafcore", core_me)
                core.location = loc
                _set_obj_mat(core, mat(spec["box"]))
                tcoll.objects.link(core)
                nobj += 2
            else:
                ob = bpy.data.objects.new(f"vx_{sp}_leafbox", log_me)
                ob.location = loc
                _set_obj_mat(ob, mat(spec["box"]))
                tcoll.objects.link(ob)
                nobj += 1
    return {"trees": placed, "objects": nobj}


def _set_obj_mat(ob, m):
    """Per-object material on a shared mesh (object-linked slot)."""
    if len(ob.data.materials) == 0:
        ob.data.materials.append(m)
    ob.material_slots[0].link = "OBJECT"
    ob.material_slots[0].material = m


# ================================================================================================ far ring
def build_far(plan, coll=None, seed=0, bands=((160.0, 2.0, (6, 22)), (320.0, 4.0, (14, 48)),
                                               (700.0, 8.0, (30, 90)))):
    """Distant stepped hills as cylindrical bands (no top faces), each step = `step` m wide/high so the
    silhouette stays blocky; plus a flat ground disc from the terrain edge out to the first band."""
    coll = coll or _coll()
    rng = np.random.default_rng(seed + 99)
    size = plan["size"]
    cx, cy = size[0] / 2, size[1] / 2
    hv = plan["h"][plan["h"] >= 0]
    rim = int(np.percentile(hv, 60)) + 1 if hv.size else 1
    obs = []
    for bi, (r, step, (hlo, hhi)) in enumerate(bands):
        nseg = int(2 * math.pi * r / step)
        prof = _value_noise((nseg + 16, 1), max(4, nseg // 28), rng)[:, 0]
        prof2 = _value_noise((nseg + 16, 1), max(2, nseg // 110), rng)[:, 0]
        V, F = [], []
        zb = rim - 30.0
        for s in range(nseg):
            a0 = 2 * math.pi * s / nseg
            a1 = 2 * math.pi * (s + 1) / nseg
            hh = hlo + (hhi - hlo) * (0.65 * prof[s] + 0.35 * prof2[s]) ** 1.3
            zt = rim + math.floor(hh / step) * step
            rr = r + rng.uniform(-0.3, 0.3) * step
            p0 = (cx + rr * math.cos(a0), cy + rr * math.sin(a0))
            p1 = (cx + rr * math.cos(a1), cy + rr * math.sin(a1))
            n = len(V)
            V += [(p0[0], p0[1], zb), (p1[0], p1[1], zb), (p1[0], p1[1], zt), (p0[0], p0[1], zt)]
            F.append((n + 1, n, n + 3, n + 2))          # faces inward (toward the house)
            # top face strip (seen from high cameras), 1.5 steps deep
            q0 = (cx + (rr + 1.5 * step) * math.cos(a0), cy + (rr + 1.5 * step) * math.sin(a0))
            q1 = (cx + (rr + 1.5 * step) * math.cos(a1), cy + (rr + 1.5 * step) * math.sin(a1))
            V += [(q0[0], q0[1], zt), (q1[0], q1[1], zt)]
            F.append((n + 3, n + 2, n + 5, n + 4))
        me = bpy.data.meshes.new(f"vx_far_hills{bi}")
        me.from_pydata(V, [], F)
        me.materials.append(mat(f"far_hills{bi}"))
        ob = bpy.data.objects.new(f"vx_far_hills{bi}", me)
        ob.visible_shadow = False
        coll.objects.link(ob)
        obs.append(ob)
    # ground disc from just inside the terrain edge to beyond the first band
    R = plan["radius"] + max(size) / 2 - 2
    R2 = bands[0][0] + 10
    n = 96
    V, F = [], []
    for s in range(n):
        a = 2 * math.pi * s / n
        V += [(cx + R * math.cos(a), cy + R * math.sin(a), rim - 0.02), (cx + R2 * math.cos(a), cy + R2 * math.sin(a), rim - 0.02)]
    for s in range(n):
        a, b = 2 * s, 2 * ((s + 1) % n)
        F.append((a, b, b + 1, a + 1))
    me = bpy.data.meshes.new("vx_far_ground")
    me.from_pydata(V, [], F)
    me.materials.append(mat("far_ground"))
    ob = bpy.data.objects.new("vx_far_ground", me)
    coll.objects.link(ob)
    obs.append(ob)
    return obs


# ================================================================================================ entry point
def build_exterior(layout=None, radius=60, seed=0, near=45.0, grass_hair=True, grass_radius=15.0,
                   trees=None, sky=True, elevation=None, azimuth=None, sky_strength=None, materials=None,
                   use_v2=True, far=True, leaf_detail=1.0, keep_clear=(), scene=None):
    """Build everything outside the house. layout: SPEC house.json path / dict / None (14x10x10 stand-in).
    materials: optional {key: bpy.types.Material} overrides (keys: grass_block, packed_earth, stone_rough,
    oak_log, birch_log, spruce_log, leaves*, leaves_box*, grass_hair, far_ground, far_hills0..2).
    keep_clear: [(x, y, r), ...] plan circles where no tree trunk may stand (camera spots, view corridors).
    Returns a dict of what was made + timings."""
    t0 = time.time()
    scene = scene or bpy.context.scene
    OVERRIDES.clear()
    if use_v2:
        OVERRIDES.update(_try_v2())
    if materials:
        OVERRIDES.update(materials)
    coll = _coll()
    info = {}
    if sky:
        if match_sky_to_sun(scene):
            pass                                   # V5 (or someone) owns the sun: follow it
        elif _foreign_sky(scene):
            pass                                   # a lighting preset already set a sky world (e.g. night): keep it
        else:
            ensure_sky(scene, elevation, azimuth, sky_strength)
    size = _layout_size(layout)
    plan = plan_terrain(size, radius=radius, seed=seed, vistas=window_dirs(layout))
    info["terrain"] = build_terrain(plan, near=min(near, 30.0), coll=coll)
    t1 = time.time()
    if grass_hair:
        info["grass"] = build_grass_hair(plan, radius=grass_radius, coll=coll, seed=seed)
    info["trees"] = build_trees(plan, count=trees, near=near, seed=seed, coll=coll, leaf_detail=leaf_detail,
                                keep_clear=keep_clear)
    if far:
        info["far"] = build_far(plan, coll=coll, seed=seed)
    info["plan"] = plan
    info["time_s"] = round(time.time() - t0, 2)
    info["terrain_faces"] = sum(len(o.data.polygons) for o in info["terrain"].values())
    print(f"[v6] exterior built in {info['time_s']} s (terrain {t1 - t0:.1f} s): "
          f"{info['terrain_faces']} terrain faces, {len(info['trees']['trees'])} trees, "
          f"{info['trees']['objects']} tree block instances")
    return info
