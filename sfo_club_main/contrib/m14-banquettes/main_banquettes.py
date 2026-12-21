"""SFO Club main room, brief M14: the three upholstered runs.

1. `channel_banquette()`  the dark green leather channel-tufted banquette along the foot of the mural wall
   (IMG_4996). Fixed back with narrow vertical channels running up and over a rolled top, double topstitched seams,
   a leather-wrapped seat platform and long seat cushions with bullnose fronts and cushion breaks.
2. `fireplace_banquette()`  the charcoal-grey woven-wool banquette that rings the fireplace nook and backs onto the
   fern trough (IMG_4976, IMG_4978). Wide soft channels, a lower back, a continuous run around a large-radius corner,
   plus velvet and chunky-knit throw pillows.
3. `modular_sofa()` / `sofa_island()`  the low charcoal-brown modular sofas by the window (IMG_4992): recessed plinth,
   upholstered base, track arms, boxed seat cushions with self-welts, and loose leaning back cushions.

All three are ORIGINAL designs in the spirit of the room (no product is copied).

Every banquette is built along a plan curve (`RunPath`): a polyline with filleted corners. Local frame: real metres,
z up, the floor at z = 0. The SEAT IS ON THE LEFT of the direction of travel (the wall or the ledge is on the right),
so a run from (0,0) to (6,0) has its back against y = 0 and faces +y.

    import sys; sys.path[:0] = [".../sfo_club/lib", ".../sfo_club_main/contrib/m14-banquettes"]
    import main_banquettes as BQ
    BQ.channel_banquette(location=(0,0,0), rotation_z=0, collection=c, seed=3, path=[(0,0),(6,0)])
    BQ.fireplace_banquette(location=(0,0,0), rotation_z=0, collection=c, seed=4,
                           path=[(0,0),(3.2,0),(3.2,4.4)], fillet=1.4)
    BQ.modular_sofa(location=(0,0,0), rotation_z=0, collection=c, seed=5, modules="A S S S A")
    BQ.mural_banquette_world(c) / BQ.fireplace_banquette_world(c) / BQ.window_sofas_world(c)   # M0 placement

Geometry is real, not normal-mapped: channel puffs, sewn grooves, cushion crowns and seated dishes, corner slack
wrinkles, piping and welt cords, pillow dog-ear creases and chunky-knit stitches (true material displacement) are all
in the mesh. The leather grain, weave, velvet crush and topstitch thread are shader detail at sub-millimetre scale.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

import materials as M
import lounge_v2 as L2

GREEN = "17241d"        # mural banquette leather, balanced against the parchment mural under 3000 K light
GREY = "302e2b"         # fireplace banquette wool (the back reads a touch lighter than the seat)
GREY_SEAT = "2a2826"
SOFA = "4a403e"         # window sofas: warm charcoal-brown tweed
VELVET = "4d4c3b"       # sage-olive crushed velvet pillows
KNIT = "2c2b29"         # charcoal chunky knit pillows


# ======================================================================================================
# node helpers
# ======================================================================================================
def _mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for nd in list(nt.nodes):
        nt.nodes.remove(nd)
    h = L2._N(m)
    out = h.n("ShaderNodeOutputMaterial")
    return m, h, out


def _uv(h):
    nd = h.n("ShaderNodeUVMap")
    nd.uv_map = "UVMap"
    return nd.outputs["UV"]


def _sep(h, vec):
    s = h.n("ShaderNodeSeparateXYZ")
    h.link(vec, s.inputs[0])
    return s.outputs[0], s.outputs[1], s.outputs[2]


def _comb(h, x, y, z=0.0):
    c = h.n("ShaderNodeCombineXYZ")
    for i, v in enumerate((x, y, z)):
        if isinstance(v, bpy.types.NodeSocket):
            h.link(v, c.inputs[i])
        else:
            c.inputs[i].default_value = v
    return c.outputs[0]


def _mix(h, fac, a, b, blend="MIX"):
    nd = h.n("ShaderNodeMix", data_type="RGBA", blend_type=blend)
    for sock, v in ((nd.inputs[0], fac), (nd.inputs[6], a), (nd.inputs[7], b)):
        if isinstance(v, bpy.types.NodeSocket):
            h.link(v, sock)
        else:
            sock.default_value = v
    return nd.outputs[2]


def _mixf(h, fac, a, b):
    nd = h.n("ShaderNodeMix", data_type="FLOAT")
    for sock, v in ((nd.inputs[0], fac), (nd.inputs[2], a), (nd.inputs[3], b)):
        if isinstance(v, bpy.types.NodeSocket):
            h.link(v, sock)
        else:
            sock.default_value = v
    return nd.outputs[0]


def _noise(h, vec, scale, detail=4.0, rough=0.55, distort=0.0, dim="3D"):
    nd = h.n("ShaderNodeTexNoise", noise_dimensions=dim)
    if vec is not None:
        h.link(vec, nd.inputs["Vector"])
    nd.inputs["Scale"].default_value = scale
    nd.inputs["Detail"].default_value = detail
    nd.inputs["Roughness"].default_value = rough
    nd.inputs["Distortion"].default_value = distort
    return nd.outputs["Fac"]


def _vor(h, vec, scale, feature="F1", out="Distance"):
    nd = h.n("ShaderNodeTexVoronoi", feature=feature)
    if vec is not None:
        h.link(vec, nd.inputs["Vector"])
    nd.inputs["Scale"].default_value = scale
    return nd.outputs[out]


def _bump(h, height, dist, strength=1.0, normal=None):
    b = h.n("ShaderNodeBump")
    b.inputs["Strength"].default_value = strength
    b.inputs["Distance"].default_value = dist
    h.link(height, b.inputs["Height"])
    if normal is not None:
        h.link(normal, b.inputs["Normal"])
    return b.outputs["Normal"]


def _smooth(h, e0, e1, x):
    nd = h.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    h.link(x, nd.inputs["Value"])
    nd.inputs["From Min"].default_value = e0
    nd.inputs["From Max"].default_value = e1
    return nd.outputs["Result"]


def _ramp2(h, fac, c0, c1, p0=0.0, p1=1.0):
    r = h.n("ShaderNodeValToRGB")
    h.link(fac, r.inputs[0])
    r.color_ramp.elements[0].position = p0
    r.color_ramp.elements[1].position = p1
    r.color_ramp.elements[0].color = c0
    r.color_ramp.elements[1].color = c1
    return r.outputs[0]


def _col(hexcol, k=1.0):
    c = M.srgb(hexcol)
    return (min(1.0, c[0] * k), min(1.0, c[1] * k), min(1.0, c[2] * k), 1.0)


def _bsdf(h, out, **kw):
    b = L2._principled(h, **kw)
    h.link(b.outputs[0], out.inputs["Surface"])
    return b


# ======================================================================================================
# materials (prefix m14_; each is made once per colour and shared)
# ======================================================================================================
def leather_material(color=GREEN):
    """Semi-aniline leather with a fine pebble grain, panel-to-panel hide variation, a light finish coat, polished
    and paler wear where people sit and lean (point attribute 'wear'), and double-needle topstitching 5 mm either side
    of every channel seam (point attribute 'seamd' = signed distance to the nearest seam, in metres). UVs in metres."""
    name = f"m14_leather_{color}"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m, h, out = _mat(name)
    uv = _uv(h)
    u, v, _ = _sep(h, uv)
    wear = h.attr("wear")
    seamd = h.attr("seamd")
    pnl = h.attr("pnl")
    # grain: Voronoi cells ~1.2 mm (edges are the creases), plus a coarser pebble and long flow lines
    vor_e = _vor(h, uv, 820.0, feature="DISTANCE_TO_EDGE")
    grain = _smooth(h, 0.0, 0.12, vor_e)
    peb = _noise(h, uv, 260.0, 3.0, 0.6)
    flow = _noise(h, _comb(h, h.math("MULTIPLY", u, 0.3), v), 90.0, 2.0, 0.5)
    height = h.math("ADD", h.math("MULTIPLY", grain, 0.65), h.math("MULTIPLY", h.math("ADD", peb, flow), 0.25))
    flat = h.math("SUBTRACT", 1.0, h.math("MULTIPLY", wear, 0.55))            # worn leather is burnished flatter
    height = h.math("MULTIPLY", height, flat)
    # topstitch: two thread lines at |seamd| = 5 mm, dashed 4.5 mm with 72 % thread
    a = h.math("ABSOLUTE", seamd)
    line = h.math("SUBTRACT", 1.0, _smooth(h, 0.00045, 0.0009, h.math("ABSOLUTE", h.math("SUBTRACT", a, 0.005))))
    dash = h.math("LESS_THAN", h.math("FRACT", h.math("DIVIDE", v, 0.0045)), 0.72)
    thread = h.math("MULTIPLY", line, dash)
    hole = h.math("MULTIPLY", line, h.math("SUBTRACT", 1.0, dash))           # needle holes pull in between stitches
    groove = h.math("SUBTRACT", 1.0, _smooth(h, 0.0, 0.0022, a))              # the sewn seam itself goes dark
    # colour
    base = _col(color)
    mott = _noise(h, uv, 3.5, 3.0, 0.5)
    c = _ramp2(h, mott, _col(color, 0.86), _col(color, 1.12))
    hide = h.math("ADD", 0.93, h.math("MULTIPLY", pnl, 0.14))                  # each channel cut from a different spot
    hv = h.n("ShaderNodeHueSaturation")
    h.link(c, hv.inputs["Color"])
    h.link(hide, hv.inputs["Value"])
    c = hv.outputs[0]
    worn = _col(color, 1.38)
    worn = (worn[0] * 1.06, worn[1] * 1.0, worn[2] * 0.92, 1.0)
    c = _mix(h, h.math("MULTIPLY", wear, 0.55), c, worn)
    c = _mix(h, h.math("MULTIPLY", h.math("SUBTRACT", 1.0, grain), 0.18),
             c, _col(color, 0.55))
    c = _mix(h, h.math("MULTIPLY", groove, 0.6), c, _col(color, 0.35))
    c = _mix(h, thread, c, _col(color, 1.25))
    rough = h.math("ADD", 0.46, h.math("MULTIPLY", h.math("SUBTRACT", 1.0, grain), 0.10))
    rough = h.math("SUBTRACT", rough, h.math("MULTIPLY", wear, 0.16))
    rough = _mixf(h, thread, rough, 0.7)
    hgt = h.math("ADD", h.math("MULTIPLY", height, 0.35), h.math("MULTIPLY", thread, 0.9))
    hgt = h.math("SUBTRACT", hgt, h.math("ADD", h.math("MULTIPLY", hole, 0.5), h.math("MULTIPLY", groove, 1.5)))
    nrm = _bump(h, hgt, 0.0004, 1.0)
    _bsdf(h, out, Base_Color=c, Roughness=rough, Specular_IOR_Level=0.55, Coat_Weight=0.10, Coat_Roughness=0.35,
          Sheen_Weight=0.04, Normal=nrm, Coat_Normal=nrm)
    m.diffuse_color = base
    return m


def wool_material(color=GREY, pitch=0.0016, twill=True):
    """Woven wool upholstery: a 2/2 twill height field on UVs in metres, a heathered two-ply yarn colour, sheen,
    per-panel nap shading ('pnl'), seams that read darker ('seamd'), and soil + crushed pile where people sit ('wear')."""
    name = f"m14_wool_{color}_{int(twill)}"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m, h, out = _mat(name)
    uv = _uv(h)
    u, v, _ = _sep(h, uv)
    wear = h.attr("wear")
    pnl = h.attr("pnl")
    seamd = h.attr("seamd")
    k = 2 * math.pi / pitch
    if twill:
        tw = h.math("SINE", h.math("MULTIPLY", h.math("ADD", u, h.math("MULTIPLY", v, 0.5)), k))
    else:
        tw = h.math("MULTIPLY", h.math("SINE", h.math("MULTIPLY", u, k)), h.math("SINE", h.math("MULTIPLY", v, k)))
    yarn = _noise(h, _comb(h, h.math("MULTIPLY", u, 1.0), h.math("MULTIPLY", v, 0.15)), 900.0, 2.0, 0.6)
    slub = _noise(h, _comb(h, h.math("MULTIPLY", u, 0.08), v), 140.0, 2.0, 0.5)
    hgt = h.math("ADD", h.math("MULTIPLY", tw, 0.5), h.math("MULTIPLY", yarn, 0.6))
    heather = _noise(h, uv, 1500.0, 1.0, 0.5)
    ply = h.math("GREATER_THAN", heather, 0.56)
    c = _mix(h, ply, _col(color, 0.92), _col(color, 1.30))
    c = _mix(h, h.math("MULTIPLY", h.math("SUBTRACT", slub, 0.5), 0.6), c, _col(color, 1.15))
    mott = _noise(h, uv, 2.0, 2.0, 0.5)
    c = _mix(h, h.math("MULTIPLY", mott, 0.25), c, _col(color, 0.85))
    nap = h.math("ADD", 0.95, h.math("MULTIPLY", pnl, 0.10))
    hv = h.n("ShaderNodeHueSaturation")
    h.link(c, hv.inputs["Color"])
    h.link(nap, hv.inputs["Value"])
    c = hv.outputs[0]
    seam = h.math("SUBTRACT", 1.0, _smooth(h, 0.0, 0.004, h.math("ABSOLUTE", seamd)))
    c = _mix(h, h.math("MULTIPLY", seam, 0.5), c, _col(color, 0.4))
    c = _mix(h, h.math("MULTIPLY", wear, 0.22), c, _col(color, 0.78))     # soil
    sheen = h.math("ADD", 0.45, h.math("MULTIPLY", wear, 0.35))           # crushed pile reads shinier
    nrm = _bump(h, h.math("MULTIPLY", hgt, h.math("SUBTRACT", 1.0, h.math("MULTIPLY", wear, 0.4))), 0.00035)
    _bsdf(h, out, Base_Color=c, Roughness=0.82, Specular_IOR_Level=0.3, Sheen_Weight=sheen, Sheen_Roughness=0.4,
          Sheen_Tint=_col(color, 2.2), Normal=nrm)
    m.diffuse_color = _col(color)
    return m


def velvet_material(color=VELVET):
    """Crushed velvet: full sheen with a pale tint, the pile crushed into drifting marbled patches that flip between
    dark and silvery, as on the sage pillows in IMG_4978."""
    name = f"m14_velvet_{color}"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m, h, out = _mat(name)
    uv = _uv(h)
    w1 = _noise(h, uv, 11.0, 6.0, 0.6, distort=1.6)
    w2 = _noise(h, uv, 22.0, 4.0, 0.6, distort=1.0)
    crush = _smooth(h, 0.42, 0.62, h.math("ADD", h.math("MULTIPLY", w1, 0.8), h.math("MULTIPLY", w2, 0.25)))
    c = _mix(h, crush, _col(color, 0.78), _col(color, 1.0))
    pile = _noise(h, uv, 3000.0, 1.0, 0.5)
    nrm = _bump(h, h.math("ADD", h.math("MULTIPLY", crush, 0.6), h.math("MULTIPLY", pile, 0.2)), 0.0003)
    _bsdf(h, out, Base_Color=c, Roughness=0.6, Specular_IOR_Level=0.25, Sheen_Weight=1.0,
          Sheen_Roughness=_mixf(h, crush, 0.28, 0.45), Sheen_Tint=_mix(h, crush, _col(color, 1.6), _col(color, 2.4)), Normal=nrm)
    m.diffuse_color = _col(color)
    return m


def knit_material(color=KNIT, col_w=0.013, row_h=0.0095, depth=0.0042):
    """Chunky stockinette knit as TRUE displacement (method BOTH): every V stitch is two tilted yarn lobes; a fine
    fuzz on top. Needs a dense mesh (the pillow builder subdivides knit pillows 3 levels). UVs in metres."""
    name = f"m14_knit_{color}"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m, h, out = _mat(name)
    uv = _uv(h)
    u, v, _ = _sep(h, uv)
    x = h.math("DIVIDE", u, col_w)
    y = h.math("DIVIDE", v, row_h)
    fx = h.math("SUBTRACT", h.math("FRACT", x), 0.5)
    fy = h.math("SUBTRACT", h.math("FRACT", y), 0.5)

    def lobe(sign):
        xl = h.math("SUBTRACT", h.math("ADD", fx, -0.24 * sign), h.math("MULTIPLY", fy, 0.42 * sign))
        r2 = h.math("ADD", h.math("POWER", h.math("DIVIDE", xl, 0.21), 2.0),
                    h.math("POWER", h.math("DIVIDE", fy, 0.62), 2.0))
        return h.math("SQRT", h.math("MAXIMUM", h.math("SUBTRACT", 1.0, r2), 0.0))

    st = h.math("MAXIMUM", lobe(1.0), lobe(-1.0))
    fuzz = _noise(h, uv, 1400.0, 2.0, 0.6)
    ply = _noise(h, _comb(h, h.math("MULTIPLY", u, 3.0), v), 600.0, 1.0, 0.5)
    hgt = h.math("ADD", st, h.math("MULTIPLY", h.math("SUBTRACT", fuzz, 0.5), 0.12))
    d = h.n("ShaderNodeDisplacement")
    h.link(hgt, d.inputs["Height"])
    d.inputs["Midlevel"].default_value = 0.5
    d.inputs["Scale"].default_value = depth
    h.link(d.outputs[0], out.inputs["Displacement"])
    c = _mix(h, _smooth(h, 0.0, 0.7, st), _col(color, 0.35), _col(color, 1.15))
    c = _mix(h, h.math("MULTIPLY", h.math("GREATER_THAN", ply, 0.55), 0.35), c, _col(color, 1.45))
    _bsdf(h, out, Base_Color=c, Roughness=0.9, Specular_IOR_Level=0.25, Sheen_Weight=0.7, Sheen_Roughness=0.5,
          Sheen_Tint=_col(color, 3.0),
          Normal=_bump(h, h.math("MULTIPLY", ply, 0.3), 0.0004))
    try:
        m.displacement_method = "BOTH"
    except Exception:
        m.cycles.displacement_method = "BOTH"
    m.diffuse_color = _col(color)
    return m


def tweed_material(color=SOFA):
    """Sofa tweed: a basket weave with slubbed multi-colour yarns (warm grey, brown, a fleck of rust)."""
    name = f"m14_tweed_{color}"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m, h, out = _mat(name)
    uv = _uv(h)
    u, v, _ = _sep(h, uv)
    wear = h.attr("wear")
    pnl = h.attr("pnl")
    p = 0.0024
    k = 2 * math.pi / p
    su = h.math("SINE", h.math("MULTIPLY", u, k))
    sv = h.math("SINE", h.math("MULTIPLY", v, k))
    over = h.math("GREATER_THAN", h.math("MULTIPLY", h.math("SINE", h.math("MULTIPLY", u, k / 2)),
                                         h.math("SINE", h.math("MULTIPLY", v, k / 2))), 0.0)
    weave = _mixf(h, over, h.math("ABSOLUTE", sv), h.math("ABSOLUTE", su))
    fl = _noise(h, _comb(h, u, h.math("MULTIPLY", v, 0.12)), 700.0, 2.0, 0.5)
    fleck = h.math("GREATER_THAN", _noise(h, uv, 1800.0, 1.0, 0.5), 0.68)
    c = _mix(h, _smooth(h, 0.35, 0.65, fl), _col(color, 0.78), _col(color, 1.28))
    c = _mix(h, h.math("MULTIPLY", fleck, 0.5), c, _col("7a5a48"))
    c = _mix(h, h.math("MULTIPLY", h.math("SUBTRACT", 1.0, weave), 0.35), c, _col(color, 0.5))
    nap = h.math("ADD", 0.95, h.math("MULTIPLY", pnl, 0.10))
    hv = h.n("ShaderNodeHueSaturation")
    h.link(c, hv.inputs["Color"])
    h.link(nap, hv.inputs["Value"])
    c = _mix(h, h.math("MULTIPLY", wear, 0.2), hv.outputs[0], _col(color, 0.8))
    nrm = _bump(h, h.math("ADD", weave, h.math("MULTIPLY", fl, 0.4)), 0.0005)
    _bsdf(h, out, Base_Color=c, Roughness=0.85, Specular_IOR_Level=0.3, Sheen_Weight=0.5, Sheen_Roughness=0.45,
          Sheen_Tint=_col(color, 2.0), Normal=nrm)
    m.diffuse_color = _col(color)
    return m


def _simple(name, hexcol, rough, metallic=0.0, spec=0.5):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m, h, out = _mat(name)
    _bsdf(h, out, Base_Color=_col(hexcol), Roughness=rough, Metallic=metallic, Specular_IOR_Level=spec)
    m.diffuse_color = _col(hexcol)
    return m


def plinth_material():
    """Black satin powder-coated steel plinth / toe kick."""
    return _simple("m14_plinth_black", "141414", 0.5, 0.0, 0.4)


# ======================================================================================================
# plan curve
# ======================================================================================================
class RunPath:
    """A plan polyline with circular fillets at its corners. `fillet` is one radius or one per interior corner.
    frame(s) -> (point, tangent, left normal) as 3D vectors at z = 0. The seat lies on the LEFT of travel."""

    def __init__(self, pts, fillet=0.0, step=0.01):
        P = [Vector((p[0], p[1])) for p in pts]
        dense = [P[0]]
        for i in range(1, len(P) - 1):
            A, B, C = P[i - 1], P[i], P[i + 1]
            u1 = (B - A).normalized()
            u2 = (C - B).normalized()
            cr = u1.x * u2.y - u1.y * u2.x
            th = math.acos(max(-1.0, min(1.0, u1.dot(u2))))
            r = fillet if isinstance(fillet, (int, float)) else fillet[i - 1]
            if th < 1e-4 or r <= 0:
                dense.append(B)
                continue
            d = r * math.tan(th / 2)
            d = min(d, 0.499 * (B - A).length, 0.499 * (C - B).length)
            r = d / math.tan(th / 2)
            P0 = B - u1 * d
            sg = 1.0 if cr > 0 else -1.0
            c = P0 + Vector((-u1.y, u1.x)) * sg * r
            a0 = math.atan2(P0.y - c.y, P0.x - c.x)
            n = max(8, int(r * th / step))
            for k in range(n + 1):
                a = a0 + sg * th * k / n
                dense.append(c + Vector((math.cos(a), math.sin(a))) * r)
        dense.append(P[-1])
        pts2 = [dense[0]]
        for q in dense[1:]:
            if (q - pts2[-1]).length > 1e-6:
                pts2.append(q)
        self.P = pts2
        self.s = [0.0]
        for a, b in zip(pts2, pts2[1:]):
            self.s.append(self.s[-1] + (b - a).length)
        self.length = self.s[-1]
        segs = [(b - a).normalized() for a, b in zip(pts2, pts2[1:])]
        self.T = [segs[0]] + [(segs[i - 1] + segs[i]).normalized() for i in range(1, len(segs))] + [segs[-1]]

    def frame(self, s):
        s = max(0.0, min(self.length, s))
        lo, hi = 0, len(self.s) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if self.s[mid] <= s:
                lo = mid
            else:
                hi = mid
        L = self.s[hi] - self.s[lo]
        t = 0.0 if L <= 0 else (s - self.s[lo]) / L
        p = self.P[lo].lerp(self.P[hi], t)
        tg = self.T[lo].lerp(self.T[hi], t).normalized()
        return Vector((p.x, p.y, 0.0)), Vector((tg.x, tg.y, 0.0)), Vector((-tg.y, tg.x, 0.0))

    def point(self, s, d, z):
        p, t, n = self.frame(s)
        return p + n * d + Vector((0, 0, z))

    def length_at(self, d, s0=0.0, s1=None, n=None):
        """arc-length table of the offset curve at distance d: returns (s_list, u_list)."""
        s1 = self.length if s1 is None else s1
        n = n or max(2, int((s1 - s0) / 0.002))
        ss = [s0 + (s1 - s0) * i / n for i in range(n + 1)]
        uu = [0.0]
        prev = self.point(ss[0], d, 0)
        for s in ss[1:]:
            q = self.point(s, d, 0)
            uu.append(uu[-1] + (q - prev).length)
            prev = q
        return ss, uu


def _interp(xs, ys, x):
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    lo, hi = 0, len(xs) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if xs[mid] <= x:
            lo = mid
        else:
            hi = mid
    t = (x - xs[lo]) / max(1e-12, xs[hi] - xs[lo])
    return ys[lo] + (ys[hi] - ys[lo]) * t


# ======================================================================================================
# profiles and sweeps
# ======================================================================================================
def _arc(c, r, a0, a1, n):
    return [(c[0] + r * math.cos(a0 + (a1 - a0) * i / n), c[1] + r * math.sin(a0 + (a1 - a0) * i / n))
            for i in range(n + 1)]


def _rrect(d0, d1, z0, z1, r_fb, r_ft, r_bt, r_bb, n=6):
    """Closed CCW rounded rectangle in the (d, z) plane: radii front-bottom, front-top, back-top, back-bottom."""
    pts = []
    pts += _arc((d1 - r_fb, z0 + r_fb), r_fb, -math.pi / 2, 0, n)
    pts += _arc((d1 - r_ft, z1 - r_ft), r_ft, 0, math.pi / 2, n + 2)
    pts += _arc((d0 + r_bt, z1 - r_bt), r_bt, math.pi / 2, math.pi, n)
    pts += _arc((d0 + r_bb, z0 + r_bb), r_bb, math.pi, 1.5 * math.pi, n)
    return _resample_open(pts + [pts[0]], 0.012)[:-1]


def _resample_open(pts, step):
    """Resample a polyline to ~step spacing, keeping every input vertex that turns sharply."""
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, int(math.ceil(L / step)))
        for i in range(1, n + 1):
            out.append((a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n))
    return out


def _prof_normals(prof, closed):
    """Outward normals (dz, -dd) of a CCW profile (for an open profile: the right-hand side of travel)."""
    n = len(prof)
    out = []
    for k in range(n):
        if closed:
            a, b = prof[k - 1], prof[(k + 1) % n]
        else:
            a, b = prof[max(0, k - 1)], prof[min(n - 1, k + 1)]
        dd, dz = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dd, dz) or 1.0
        out.append((dz / L, -dd / L))
    return out


def _prof_len(prof, closed):
    v = [0.0]
    for a, b in zip(prof, prof[1:]):
        v.append(v[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    return v


class _Layers:
    def __init__(self, bm):
        self.uv = bm.loops.layers.uv.new("UVMap")
        self.wear = bm.verts.layers.float.new("wear")
        self.seamd = bm.verts.layers.float.new("seamd")
        self.pnl = bm.verts.layers.float.new("pnl")


def _sweep(bm, L, path, s_list, prof, closed, disp=None, attr=None, end_r=0.0, mi=0, flip=False, cap="fan"):
    """Sweep the (d, z) profile along the path at stations s_list. disp(s, k, d, z) -> metres along the profile's
    outward normal. attr(s, k, d, z) -> (wear, seamd, pnl). end_r > 0 closes both ends with rounded caps.
    UV u = true arc length along each offset ring, v = profile arc length (both metres)."""
    nrm = _prof_normals(prof, closed)
    vlen = _prof_len(prof + ([prof[0]] if closed else []), closed)
    K = len(prof)
    s0, s1 = s_list[0], s_list[-1]
    stations = list(s_list)
    # rounded ends: extra stations inside the end zones where the profile is pulled in along its normals
    if end_r > 0:
        def shrink(s):
            t = min(s - s0, s1 - s)
            if t >= end_r:
                return 0.0
            return end_r - math.sqrt(max(0.0, end_r * end_r - (end_r - t) ** 2))
        extra = [s0 + end_r * (1 - math.cos(a)) for a in (0.15, 0.35, 0.6, 0.9, 1.2)]
        extra += [s1 - (e - s0) for e in extra]
        stations = sorted(set([round(x, 6) for x in stations + extra if s0 <= x <= s1]))
    else:
        def shrink(s):
            return 0.0
    rings = []
    prev_pts = None
    ucum = [0.0] * K
    for s in stations:
        p, t, n = path.frame(s)
        e = shrink(s)
        ring = []
        pts = []
        for k, (d, z) in enumerate(prof):
            nd, nz = nrm[k]
            off = -e * 0.92
            if disp is not None:
                off += disp(s, k, d, z) * (1.0 - min(1.0, e / max(1e-6, end_r)) if end_r > 0 else 1.0)
            dd, zz = d + nd * off, z + nz * off
            q = p + n * dd + Vector((0, 0, zz))
            pts.append(q)
        if prev_pts is not None:
            for k in range(K):
                ucum[k] += (pts[k] - prev_pts[k]).length
        prev_pts = pts
        for k, q in enumerate(pts):
            vv = bm.verts.new(q)
            if attr is not None:
                w, sd, pn = attr(s, k, prof[k][0], prof[k][1])
                vv[L.wear] = w
                vv[L.seamd] = sd
                vv[L.pnl] = pn
            ring.append(vv)
        rings.append((ring, list(ucum)))
    faces = []
    kmax = K if closed else K - 1
    for (ra, ua), (rb, ub) in zip(rings, rings[1:]):
        for k in range(kmax):
            k2 = (k + 1) % K
            quad = (ra[k], ra[k2], rb[k2], rb[k]) if not flip else (ra[k], rb[k], rb[k2], ra[k2])
            uvq = ((ua[k], vlen[k]), (ua[k2], vlen[k + 1]), (ub[k2], vlen[k + 1]), (ub[k], vlen[k]))
            if flip:
                uvq = (uvq[0], uvq[3], uvq[2], uvq[1])
            f = bm.faces.new(quad)
            f.material_index = mi
            for lp, uvv in zip(f.loops, uvq):
                lp[L.uv].uv = uvv
            faces.append(f)
    if end_r > 0 and closed and cap == "ngon":
        # flat end panels: one planar polygon per end, ear-clipped (the body profile is concave)
        for ring, uu in (rings[0], rings[-1]):
            f = bm.faces.new(ring if ring is rings[-1][0] else ring[::-1])
            f.material_index = mi
            tri = bmesh.ops.triangulate(bm, faces=[f], quad_method="BEAUTY", ngon_method="EAR_CLIP")["faces"]
            for f2 in tri:
                for lp in f2.loops:
                    q = lp.vert.co
                    lp[L.uv].uv = (q.x + q.y, q.z)
    elif end_r > 0 and closed:
        for ring, uu in (rings[0], rings[-1]):
            c = sum((v.co for v in ring), Vector()) / K
            cv = bm.verts.new(c)
            for src, dst in ((L.wear, L.wear), (L.pnl, L.pnl)):
                cv[dst] = ring[0][src]
            for k in range(K):
                k2 = (k + 1) % K
                tri = (ring[k2], ring[k], cv) if ring is rings[0][0] else (ring[k], ring[k2], cv)
                f = bm.faces.new(tri)
                f.material_index = mi
                for lp in f.loops:
                    q = lp.vert.co
                    lp[L.uv].uv = (q.x + q.y, q.z)
    return rings


def _obj(name, bm, mats, coll, subdiv=1, smooth=True, recalc=False):
    if recalc:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for mt in mats:
        me.materials.append(mt)
    if smooth:
        me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if subdiv:
        sd = ob.modifiers.new("subsurf", "SUBSURF")
        sd.levels = 0          # keep the viewport light; renders use render_levels
        sd.render_levels = subdiv
        sd.uv_smooth = "PRESERVE_BOUNDARIES"
    return ob


def _tube_along(bm, L, pts, r, seg=8, mi=0, closed=False, wear=0.0):
    """A cord (piping / welt) along 3D points."""
    n = len(pts)
    rings = []
    ref = Vector((0, 0, 1))
    acc = 0.0
    for i in range(n):
        a = pts[i - 1] if (closed or i > 0) else pts[i]
        b = pts[(i + 1) % n] if (closed or i < n - 1) else pts[i]
        t = (b - a).normalized()
        if abs(t.dot(ref)) > 0.9:
            ref = Vector((1, 0, 0))
        x = t.cross(ref).normalized()
        y = t.cross(x)
        if i > 0:
            acc += (pts[i] - pts[i - 1]).length
        ring = []
        for j in range(seg):
            a_ = 2 * math.pi * j / seg
            v = bm.verts.new(pts[i] + (x * math.cos(a_) + y * math.sin(a_)) * r)
            v[L.wear] = wear
            ring.append(v)
        rings.append((ring, acc))
    pairs = list(zip(rings, rings[1:])) + ([(rings[-1], rings[0])] if closed else [])
    for (ra, ua), (rb, ub) in pairs:
        for j in range(seg):
            j2 = (j + 1) % seg
            f = bm.faces.new((ra[j], ra[j2], rb[j2], rb[j]))
            f.material_index = mi
            for lp, uvv in zip(f.loops, ((ua, j * 0.003), (ua, (j + 1) * 0.003), (ub, (j + 1) * 0.003),
                                         (ub, j * 0.003))):
                lp[L.uv].uv = uvv


def _smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def _channel_stations(path, s0, s1, d_ref, pitch, fine):
    """Stations along [s0, s1] so that seams (every `pitch` metres measured on the offset curve at d_ref) are
    sampled exactly, with dense rings close to each seam. Returns (stations, chan(s)->(frac, seam_dist_m, idx))."""
    ss, uu = path.length_at(d_ref, s0, s1)
    Lr = uu[-1]
    n = max(1, int(round(Lr / pitch)))
    p = Lr / n
    near = [0.0, 0.0012, 0.003, 0.006, 0.011, 0.018, 0.028]
    st = []
    for i in range(n):
        base = i * p
        loc = set(near)
        x = near[-1]
        while x < p / 2:
            x += fine
            loc.add(min(x, p / 2))
        for o in loc:
            st.append(base + o)
            st.append(base + p - o)
    st.append(Lr)
    st = sorted(set(round(x, 7) for x in st if 0 <= x <= Lr))
    stations = [_interp(uu, ss, x) for x in st]

    def chan(s):
        uref = _interp(ss, uu, s)
        c = uref / p
        i = min(n - 1, int(math.floor(c)))
        f = c - i
        sd = (f if f < 0.5 else f - 1.0) * p
        return f, sd, i
    return stations, chan, p, n


# ======================================================================================================
# banquette body (fixed back + platform) and seat cushions
# ======================================================================================================
def _body_profile(P):
    """Open profile of the fixed body, from the floor at the front (above the toe kick) round the platform front,
    across the deck, up the back face, over the top roll and down the rear to the wall. Returns (prof, tags) where
    tags[k] is 'front' / 'deck' / 'back' / 'roll' / 'rear'."""
    dF, zT = P["depth"], P["deck_z"]
    rF = 0.03
    pts, tags = [], []

    def add(seq, tag):
        for q in seq:
            if pts and math.hypot(q[0] - pts[-1][0], q[1] - pts[-1][1]) < 1e-5:
                continue
            pts.append(q)
            tags.append(tag)
    add(_resample_open([(dF - P["kick_d"], P["kick_h"]), (dF, P["kick_h"])], 0.01), "front")
    add(_resample_open([(dF, P["kick_h"]), (dF, zT - rF)], 0.02), "front")
    add(_arc((dF - rF, zT - rF), rF, 0.0, math.pi / 2, 5), "front")
    add(_resample_open([(dF - rF, zT), (P["back_d0"] + 0.02, zT)], 0.03), "deck")
    # back face: from just under the cushion line up to the roll, leaning back by P['rake']
    zb0, zb1 = zT + 0.012, P["back_h"] - P["roll_r"]
    d_b0 = P["back_d0"]
    d_b1 = d_b0 - (zb1 - zb0) * P["rake"]
    add([(d_b0 + 0.02 * (1 - i / 4) ** 2, zT + (zb0 - zT) * i / 4) for i in range(5)], "back")
    add(_resample_open([(d_b0, zb0), (d_b1, zb1)], 0.018), "back")
    # top roll: a half round of radius roll_r, its front tangent to the back face
    rr = P["roll_r"]
    ang = math.atan(P["rake"])
    cx = d_b1 - rr * math.cos(ang)
    cz = zb1 - rr * math.sin(ang) * 0.0
    add(_arc((cx, cz), rr, -ang, math.pi * 0.98, 14), "roll")
    add(_resample_open([pts[-1], (max(0.0, cx - rr), cz - 0.10), (0.0, cz - 0.16)], 0.03), "rear")
    # close it down the wall side and along the floor, so the run ends in upholstered end panels
    add(_resample_open([(0.0, cz - 0.16), (0.0, 0.0)], 0.08)[1:], "rear")
    add(_resample_open([(0.0, 0.0), (dF - P["kick_d"], 0.0)], 0.08)[1:], "floor")
    add(_resample_open([(dF - P["kick_d"], 0.0), (dF - P["kick_d"], P["kick_h"])], 0.03)[1:-1], "floor")
    return pts, tags


def _body(name, path, P, coll, mat, rng, seam_style):
    """The fixed back + platform with its channels. seam_style 'leather' (narrow puffy channels, topstitched)
    or 'wool' (wide soft channels with a hidden seam)."""
    prof, tags = _body_profile(P)
    bm = bmesh.new()
    L = _Layers(bm)
    s0, s1 = 0.0, path.length
    d_ref = P["back_d0"] - 0.2 * P["rake"]
    stations, chan, pitch, nch = _channel_stations(path, s0, s1, d_ref, P["pitch"], P["fine"])
    hides = [rng.random() for _ in range(nch + 1)]
    z_deck = P["deck_z"]
    zb1 = P["back_h"] - P["roll_r"]
    seats = _seat_centres(path, P)
    lean_z = z_deck + 0.30
    A = P["puff"]
    g = P["groove"]
    wseam = P["groove_w"]
    wr = P["wrinkle"]
    ph = rng.random() * 100

    def weight(k, z):
        tg = tags[k]
        if tg == "back":       # channels pinch in where they are sewn to the deck, just below the cushion line
            return _smoothstep(z_deck + 0.005, P["seat_h"] + 0.035, z)
        if tg == "roll":
            d = prof[k][0]
            return _smoothstep(P["roll_fade_d"], P["roll_fade_d"] + 0.05, d) if P["channel_roll"] else \
                (1.0 - _smoothstep(zb1 - 0.01, zb1 + 0.02, z))
        return 0.0

    def disp(s, k, d, z):
        w = weight(k, z)
        if w <= 0:
            if tags[k] == "front":       # the platform front panel: a slight crown and slack
                return 0.004 * math.sin(math.pi * max(0, min(1, (z - P["kick_h"]) / (z_deck - P["kick_h"]))))
            return 0.0
        f, sd, i = chan(s)
        puff = A * (math.sin(math.pi * f) ** P["puff_exp"])
        grv = -g * math.exp(-(sd / wseam) ** 2)
        # people lean here: the channel compresses and the leather creases across it
        lean = 0.0
        for sc in seats:
            lean = max(lean, math.exp(-((s - sc[0]) / 0.22) ** 2) * sc[1])
        lz = math.exp(-((z - lean_z) / 0.12) ** 2)
        comp = -0.35 * A * lean * lz * math.sin(math.pi * f)
        crease = wr * lean * lz * (noise.noise(Vector((s * 9.0, z * 55.0, ph))) * 0.6 +
                                  0.4 * math.sin(z * 2 * math.pi / 0.022 + 3 * noise.noise(Vector((s * 4, ph, 0)))))
        wrinkle = wr * 0.45 * noise.noise(Vector((s * 22.0, z * 30.0, ph + i)))
        return w * (puff + comp + crease * math.sin(math.pi * f) + wrinkle * math.sin(math.pi * f)) + w * grv

    def attr(s, k, d, z):
        f, sd, i = chan(s)
        tg = tags[k]
        wear = 0.0
        if tg in ("back", "roll"):
            lean = max([math.exp(-((s - sc[0]) / 0.25) ** 2) * sc[1] for sc in seats] + [0.0])
            wear = 0.55 * lean * math.exp(-((z - lean_z) / 0.14) ** 2)
            if tg == "roll":
                wear = max(wear, 0.35 * _smoothstep(zb1 - 0.02, zb1 + 0.05, z) * (0.6 + 0.4 * noise.noise(
                    Vector((s * 1.3, ph, 1.0))) ** 2))
        if tg == "front":
            wear = 0.25 * _smoothstep(z_deck - 0.08, z_deck, z)     # heels and calves scuff the top of the front
        seamd = abs(sd) if tg in ("back", "roll") and weight(k, z) > 0.02 else 1.0
        return wear, seamd, hides[i] if tg in ("back", "roll") else 0.5

    _sweep(bm, L, path, stations, prof, True, disp=disp, attr=attr, end_r=P["end_panel_r"], mi=0, cap="ngon")
    ob = _obj(name, bm, [mat], coll, subdiv=P["subdiv"], recalc=True)
    return ob


def _seat_centres(path, P):
    """Where people (have) sat: one every ~0.62 m, with a seeded 'how used' weight."""
    rng = random.Random(P["seed"] * 7 + 1)
    out = []
    s = 0.35 + rng.random() * 0.2
    while s < path.length - 0.3:
        out.append((s, 0.45 + 0.55 * rng.random()))
        s += 0.56 + rng.random() * 0.14
    return out


def _cushions(name, path, P, coll, mat, rng):
    """Seat cushions in sections with breaks. Each is a closed rounded-rect profile swept along its stretch of the
    path, with rounded ends, crowned top, seated dishes, a slack front roll and corner pull wrinkles."""
    bm = bmesh.new()
    L = _Layers(bm)
    d0, d1 = P["back_d0"] - 0.03, P["depth"] + P["overhang"]
    z0, z1 = P["deck_z"], P["seat_h"]
    prof = _rrect(d0, d1, z0, z1, P["cush_r_fb"], P["cush_r_ft"], 0.02, 0.015, n=6)
    seats = _seat_centres(path, P)
    Lp = path.length
    nseg = max(1, int(round(Lp / P["cushion_len"])))
    gap = P["gap"]
    ph = rng.random() * 50
    for j in range(nseg):
        a = Lp * j / nseg + (gap / 2 if j > 0 else 0.0)
        b = Lp * (j + 1) / nseg - (gap / 2 if j < nseg - 1 else 0.0)
        n_st = max(8, int((b - a) / 0.012))
        stations = [a + (b - a) * i / n_st for i in range(n_st + 1)]
        pn = rng.random()
        crown = P["crown"] * (0.8 + 0.4 * rng.random())

        def disp(s, k, d, z, a=a, b=b, crown=crown):
            top = _smoothstep(z1 - 0.03, z1 - 0.005, z)
            front = _smoothstep(d1 - 0.05, d1 - 0.01, d) * (1 - top)
            tu = (s - a) / max(1e-6, b - a)
            tv = (d - d0) / (d1 - d0)
            c = crown * math.sin(math.pi * min(1, max(0, tu))) ** 0.35 * math.sin(math.pi * min(1, max(0, tv))) ** 0.6
            dish = 0.0
            for sc in seats:
                dish -= P["dish"] * sc[1] * math.exp(-((s - sc[0]) / 0.21) ** 2) * math.exp(-((d - (d0 + 0.62 * (d1 - d0))) / 0.13) ** 2)
            # slack: the cover gathers into soft horizontal ripples along the front roll, and pulls at the ends
            slack = P["slack"] * front * noise.noise(Vector((s * 12.0, z * 40.0, ph + j)))
            endpull = 0.0
            for e in (a, b):
                de = abs(s - e)
                if de < 0.09:
                    endpull += P["slack"] * 1.4 * (1 - de / 0.09) ** 2 * math.sin(
                        (d * 70.0 + z * 40.0)) * (front + top * 0.5)
            return top * (c + dish) + slack + endpull + front * 0.3 * dish

        def attr(s, k, d, z, pn=pn):
            top = _smoothstep(z1 - 0.03, z1 - 0.005, z)
            w = 0.0
            for sc in seats:
                w = max(w, sc[1] * math.exp(-((s - sc[0]) / 0.25) ** 2))
            frontedge = _smoothstep(d1 - 0.08, d1 - 0.015, d)
            return (0.75 * w * (0.45 * top + 0.75 * frontedge), 1.0, pn)
        _sweep(bm, L, path, stations, prof, True, disp=disp, attr=attr, end_r=P["end_r"], mi=0)
    return _obj(name, bm, [mat], coll, subdiv=P["subdiv"], recalc=True)


def _toe_kick(name, path, P, coll):
    bm = bmesh.new()
    L = _Layers(bm)
    dF = P["depth"] - P["kick_d"]
    prof = [(dF, 0.0), (dF, P["kick_h"] + 0.005), (dF - 0.15, P["kick_h"] + 0.005)]
    st = [path.length * i / max(2, int(path.length / 0.05)) for i in range(max(2, int(path.length / 0.05)) + 1)]
    _sweep(bm, L, path, st, prof, False, mi=0)
    return _obj(name, bm, [plinth_material()], coll, subdiv=0, smooth=False)


def _root(name, location, rotation_z, coll):
    coll = coll or bpy.context.scene.collection
    root = bpy.data.objects.new(name, None)
    root.empty_display_size = 0.3
    coll.objects.link(root)
    root.location = location
    root.rotation_euler = (0, 0, rotation_z)
    return root, coll


def _parent(obs, root):
    for o in obs:
        o.parent = root


CHANNEL_DEFAULTS = dict(
    depth=0.56,        # wall to the front face of the platform
    overhang=0.022,    # cushion bullnose past the platform
    kick_h=0.09, kick_d=0.045,
    deck_z=0.34,       # top of the platform (under the cushion)
    seat_h=0.47,       # top of the seat cushion
    back_h=1.00,       # top of the back roll
    back_d0=0.19,      # back face at its foot, from the wall
    rake=0.13,         # back lean (m per m)
    roll_r=0.055,
    pitch=0.135,       # channel width (IMG_4996: ~3 channels across a seated back)
    puff=0.021, puff_exp=0.6, groove=0.007, groove_w=0.0035,
    channel_roll=True, roll_fade_d=0.02,
    fine=0.011,
    wrinkle=0.0016,
    cushion_len=1.9, gap=0.006, end_r=0.028,
    cush_r_fb=0.03, cush_r_ft=0.055,
    crown=0.012, dish=0.014, slack=0.0018,
    end_panel_r=0.03,
    subdiv=2,
)


def channel_banquette(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=1, path=((0, 0), (6.0, 0)),
                      fillet=0.6, name="m14_channel_banquette", color=GREEN, **params):
    """The dark green leather channel-tufted banquette (IMG_4996). Returns the root Empty.
    path: plan polyline in the root's frame, seat on the LEFT of travel; fillet: corner radius (m)."""
    P = dict(CHANNEL_DEFAULTS)
    P.update(params)
    P["seed"] = seed
    rng = random.Random(seed)
    rp = RunPath(path, fillet)
    root, coll = _root(name, location, rotation_z, collection)
    mat = leather_material(color)
    obs = [_body(name + ".body", rp, P, coll, mat, rng, "leather"),
           _cushions(name + ".seat", rp, P, coll, mat, rng),
           _toe_kick(name + ".kick", rp, P, coll)]
    _parent(obs, root)
    root["m14_path"] = [list(p) for p in path]
    return root


FIREPLACE_DEFAULTS = dict(
    depth=0.58, overhang=0.02, kick_h=0.07, kick_d=0.04,
    deck_z=0.33, seat_h=0.455, back_h=0.86, back_d0=0.20, rake=0.10, roll_r=0.06,
    pitch=0.40, puff=0.028, puff_exp=0.7, groove=0.012, groove_w=0.006,
    channel_roll=False, roll_fade_d=0.05,
    fine=0.02, wrinkle=0.0012,
    cushion_len=1.6, gap=0.008, end_r=0.035, cush_r_fb=0.035, cush_r_ft=0.05,
    crown=0.016, dish=0.018, slack=0.0025,
    end_panel_r=0.035,
    subdiv=2,
)


def fireplace_banquette(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=2,
                        path=((0, 0), (3.2, 0), (3.2, 4.4)), fillet=1.4, name="m14_fireplace_banquette",
                        color=GREY, seat_color=GREY_SEAT, pillows="auto", **params):
    """The charcoal-grey wool banquette ringing the fireplace (IMG_4976, IMG_4978), with throw pillows.
    pillows: 'auto' (seeded mix of velvet and knit about every 1.1 m), None, or a list of
    (s, kind, width, height) where kind is 'velvet' or 'knit'."""
    P = dict(FIREPLACE_DEFAULTS)
    P.update(params)
    P["seed"] = seed
    rng = random.Random(seed)
    rp = RunPath(path, fillet)
    root, coll = _root(name, location, rotation_z, collection)
    obs = [_body(name + ".body", rp, P, coll, wool_material(color), rng, "wool"),
           _cushions(name + ".seat", rp, P, coll, wool_material(seat_color), rng),
           _toe_kick(name + ".kick", rp, P, coll)]
    if pillows == "auto":
        pillows = []
        s = 0.45 + rng.random() * 0.3
        while s < rp.length - 0.35:
            kind = "velvet" if rng.random() < 0.5 else "knit"
            w = 0.5 if kind == "velvet" else 0.55
            pillows.append((s, kind, w, w))
            if rng.random() < 0.3 and s + 0.45 < rp.length - 0.35:     # sometimes a pair
                s += 0.42
                k2 = "knit" if kind == "velvet" else "velvet"
                pillows.append((s, k2, 0.45, 0.45))
            s += 0.9 + rng.random() * 0.7
    for i, pl in enumerate(pillows or []):
        obs.append(place_pillow(rp, P, pl, coll, rng, name=f"{name}.pillow{i}"))
    _parent(obs, root)
    root["m14_path"] = [list(p) for p in path]
    return root


# ======================================================================================================
# throw pillows
# ======================================================================================================
def throw_pillow(collection=None, kind="velvet", width=0.5, height=0.5, thick=0.15, seed=0, name="m14_pillow",
                 color=None, n=30):
    """A throw pillow in its own frame: x across, y up, z = thickness (front +z). Concave sides between the corners
    (dog ears), a lens-shaped body, radial pull creases from each corner, a squash, and for velvet a piped edge.
    Knit pillows rely on the knit material's true displacement (3 render subdivisions)."""
    coll = collection or bpy.context.scene.collection
    rng = random.Random(seed)
    a, b = width / 2, height / 2
    T = thick / 2
    bm = bmesh.new()
    L = _Layers(bm)
    ph = rng.random() * 100
    grid = {}
    sides = (1, -1)

    def pos(u, v, side):
        kc = 0.07
        x = a * u * (1 - kc * (1 - v * v))
        y = b * v * (1 - kc * (1 - u * u))
        z = T * ((1 - u * u) ** 0.8) * ((1 - v * v) ** 0.8) * (1.0 - 0.16 * v)    # the fill settles to the bottom
        # corner creases: ripples radiating from each corner, fading over ~10 cm
        cz = 0.0
        for cu, cv in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            dx, dy = (cu * a - x), (cv * b - y)
            r = math.hypot(dx, dy)
            ang = math.atan2(dy, dx)
            cz += 0.006 * math.exp(-r / 0.075) * math.sin(5.0 * ang + ph + cu * 1.7 + cv) * min(1.0, r / 0.02)
        # one or two soft dents (a pillow that has been leaned on)
        dent = 0.12 * T * math.exp(-((x - 0.25 * a * math.sin(ph)) ** 2 + (y + 0.15 * b) ** 2) / (0.35 * a) ** 2)
        lump = 0.002 * noise.noise(Vector((x * 9, y * 9, ph + side)))
        zz = side * (z + cz * (1 - abs(u) ** 6 * 0) + lump) - (dent if side > 0 else -dent * 0.3)
        flop = -0.045 * ((v + 1) / 2) ** 2.2 * (1 - 0.3 * u * u)       # the top folds back over the lean
        belly = 0.012 * (1 - u * u) * (1 - v * v)                      # and the middle sags forward
        return Vector((x, y, zz * (1.0 if side > 0 else 0.92) + flop + belly))

    us = [math.sin(math.pi / 2 * (-1 + 2 * i / n)) for i in range(n + 1)]     # denser at the seam
    for side in sides:
        for i, u in enumerate(us):
            for j, v in enumerate(us):
                on_edge = i in (0, n) or j in (0, n)
                key = (i, j) if on_edge else (i, j, side)
                if key not in grid:
                    p = pos(u, v, side)
                    if on_edge:      # the seam line carries the bend, not the thickness
                        p.z = -0.045 * ((v + 1) / 2) ** 2.2 * (1 - 0.3 * u * u)
                    vv = bm.verts.new(p)
                    vv[L.pnl] = 0.5 + 0.3 * side
                    grid[key] = vv
    for side in sides:
        for i in range(n):
            for j in range(n):
                def g(ii, jj):
                    on_edge = ii in (0, n) or jj in (0, n)
                    return grid[(ii, jj) if on_edge else (ii, jj, side)]
                q = [g(i, j), g(i + 1, j), g(i + 1, j + 1), g(i, j + 1)]
                if side < 0:
                    q = q[::-1]
                f = bm.faces.new(q)
                for lp in f.loops:
                    co = lp.vert.co
                    lp[L.uv].uv = (co.x + (0 if side > 0 else 3.0), co.y)
    mats = []
    if kind == "velvet":
        mats = [velvet_material(color or VELVET)]
        # piping: a cord round the seam
        ring = []
        for i in range(n):
            ring.append(grid[(i, 0)].co.copy())
        for j in range(n):
            ring.append(grid[(n, j)].co.copy())
        for i in range(n, 0, -1):
            ring.append(grid[(i, n)].co.copy())
        for j in range(n, 0, -1):
            ring.append(grid[(0, j)].co.copy())
        _tube_along(bm, L, ring, 0.0035, seg=8, mi=0, closed=True)
        sub = 2
    else:
        mats = [knit_material(color or KNIT)]
        sub = 3
    ob = _obj(name, bm, mats, coll, subdiv=sub)
    return ob


def place_pillow(rp, P, pl, coll, rng, name="m14_pillow"):
    """Lean a pillow against the back at path station s, resting on the seat cushion."""
    s, kind, w, hgt = pl
    lean = math.atan(P["rake"]) + math.radians(10 + 8 * rng.random())
    th = 0.17 if kind == "velvet" else 0.19
    ob = throw_pillow(coll, kind, w, hgt, th, seed=rng.randrange(1 << 20), name=name)
    p, t, n = rp.frame(s)
    z_seat = P["seat_h"] - 0.012
    zc = z_seat + hgt / 2 * math.cos(lean) + th * 0.5 * math.sin(lean) - 0.04
    d_back = P["back_d0"] - (zc - P["deck_z"]) * P["rake"] + P["puff"] * 0.6
    dc = d_back + th * 0.42 / math.cos(lean) + (zc - z_seat) * math.tan(lean - math.atan(P["rake"])) * 0.5
    X = -t
    Z3 = Vector((0, 0, 1))
    Y = (Z3 * math.cos(lean) - n * math.sin(lean)).normalized()
    Zp = X.cross(Y).normalized()
    yaw = math.radians(rng.uniform(-7, 7))
    R = Matrix((X, Y, Zp)).transposed().to_4x4() @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(
        math.radians(rng.uniform(-3, 3)), 4, "Y")
    ob.matrix_world = Matrix.Translation(p + n * dc + Vector((0, 0, zc))) @ R
    return ob


# ======================================================================================================
# modular sofa (window)
# ======================================================================================================
def _rbox(bm, L, size, r, center=(0, 0, 0), cuts=10, disp=None, attr=None, mi=0, edge_bias=0.35):
    """Rounded box: a subdivided cube projected onto the rounded-box surface (q = clamp(p, inner), q + r*dir).
    The grid is denser near the edges. disp(local_point, normal) -> metres along the normal."""
    hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
    c = Vector(center)
    inner = Vector((max(0, hx - r), max(0, hy - r), max(0, hz - r)))

    def axis_pts(hh):
        n = cuts
        out = []
        for i in range(n + 1):
            t = -1 + 2 * i / n
            t = math.copysign(abs(t) ** (1 - edge_bias), t) if t else 0.0
            out.append(hh * t)
        return out
    ax = [axis_pts(hx), axis_pts(hy), axis_pts(hz)]
    vmap = {}

    def V(ix, iy, iz):
        key = (ix, iy, iz)
        if key in vmap:
            return vmap[key]
        p = Vector((ax[0][ix], ax[1][iy], ax[2][iz]))
        q = Vector((max(-inner.x, min(inner.x, p.x)), max(-inner.y, min(inner.y, p.y)),
                    max(-inner.z, min(inner.z, p.z))))
        dvec = p - q
        if dvec.length < 1e-9:
            dvec = Vector((0, 0, 1))
        nrm = dvec.normalized()
        pp = q + nrm * r
        if disp is not None:
            pp = pp + nrm * disp(pp, nrm)
        vv = bm.verts.new(c + pp)
        if attr is not None:
            w, pn = attr(pp, nrm)
            vv[L.wear] = w
            vv[L.pnl] = pn
        vv[L.seamd] = 1.0
        vmap[key] = vv
        return vv
    n = cuts
    faces = []
    for axis in range(3):
        for sgn in (0, n):
            o1, o2 = [a for a in range(3) if a != axis]
            for i in range(n):
                for j in range(n):
                    def idx(a_, b_):
                        k = [0, 0, 0]
                        k[axis] = sgn
                        k[o1] = a_
                        k[o2] = b_
                        return V(*k)
                    q = [idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)]
                    f = bm.faces.new(q)
                    f.material_index = mi
                    faces.append(f)
    for f in faces:
        for lp in f.loops:
            co = lp.vert.co - c
            nn = f.normal
            if abs(nn.z) > 0.7:
                lp[L.uv].uv = (co.x, co.y)
            elif abs(nn.x) > abs(nn.y):
                lp[L.uv].uv = (co.y, co.z)
            else:
                lp[L.uv].uv = (co.x, co.z)
    return faces


def _box_welts(bm, L, size, r, center, z_levels, mi=0, wear=0.0, sag=None):
    """Welt cords around a rounded box at the top and bottom seam lines (where the face meets the boxing)."""
    hx, hy = size[0] / 2, size[1] / 2
    c = Vector(center)
    for zl in z_levels:
        pts = []
        rr = r * 0.9
        for (cx, cy, a0) in ((hx - rr, hy - rr, 0), (-hx + rr, hy - rr, 90), (-hx + rr, -hy + rr, 180),
                             (hx - rr, -hy + rr, 270)):
            for i in range(7):
                a = math.radians(a0 + 90 * i / 6)
                pts.append(Vector((cx + (rr + 0.002) * math.cos(a), cy + (rr + 0.002) * math.sin(a), 0)))
        dense = []
        for i in range(len(pts)):
            p0, p1 = pts[i], pts[(i + 1) % len(pts)]
            k = max(1, int((p1 - p0).length / 0.02))
            for j in range(k):
                dense.append(p0.lerp(p1, j / k))
        out = []
        for p in dense:
            dz = sag(p) if sag else 0.0
            out.append(c + Vector((p.x, p.y, zl + dz)))
        _tube_along(bm, L, out, 0.0035, seg=6, mi=mi, closed=True, wear=wear)


SOFA_DEFAULTS = dict(
    seat_w=0.82, depth=0.95, arm_w=0.20, arm_h=0.60, plinth_h=0.07, plinth_inset=0.05,
    base_top=0.30, seat_h=0.44, back_h=0.62, back_frame_d=0.20,
    back_cush_h=0.40, back_cush_d=0.20, back_lean=14.0,
    crown=0.014, dish=0.016, subdiv=2,
)


def modular_sofa(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=3, modules="A S S S A",
                 name="m14_modular_sofa", color=SOFA, **params):
    """Low modular sofa run along local +x, the seat facing local +y (back at y = 0). modules is a string of
    'A' (track arm), 'S' (one seat: base, boxed seat cushion, loose back cushion), and 'C' (corner seat: a seat
    with its back also on its left end, so a second run can butt into it at 90 degrees)."""
    P = dict(SOFA_DEFAULTS)
    P.update(params)
    rng = random.Random(seed)
    root, coll = _root(name, location, rotation_z, collection)
    fab = tweed_material(color)
    blk = plinth_material()
    mods = modules.split()
    widths = [P["arm_w"] if m == "A" else P["seat_w"] for m in mods]
    total = sum(widths)
    D = P["depth"]
    bm_frame = bmesh.new()
    Lf = _Layers(bm_frame)
    bm_cush = bmesh.new()
    Lc = _Layers(bm_cush)
    bm_pl = bmesh.new()
    Lp = _Layers(bm_pl)
    # plinth: a recessed black base under the whole run
    _rbox(bm_pl, Lp, (total - 2 * P["plinth_inset"], D - 2 * P["plinth_inset"], P["plinth_h"]), 0.004,
          (total / 2, D / 2, P["plinth_h"] / 2), cuts=2)
    # upholstered base, one slab per seat module (thin reveal between modules)
    x = 0.0
    sh = P["seat_h"]
    zb = P["base_top"]
    for mi_, (m, w) in enumerate(zip(mods, widths)):
        pn = rng.random()

        def att(p, nn, pn=pn):
            return (0.0, pn)
        if m == "A":
            def arm_disp(p, nn):
                top = max(0.0, nn.z)
                return 0.004 * top * math.sin(math.pi * max(0, min(1, (p.y + D / 2) / D)))
            _rbox(bm_frame, Lf, (w, D, P["arm_h"] - P["plinth_h"]), 0.03,
                  (x + w / 2, D / 2, P["plinth_h"] + (P["arm_h"] - P["plinth_h"]) / 2), cuts=12, disp=arm_disp,
                  attr=lambda p, nn, pn=pn: (0.35 * max(0.0, nn.z) * (0.5 + 0.5 * (p.y > 0)), pn))
            _box_welts(bm_frame, Lf, (w, D), 0.03, (x + w / 2, D / 2, 0), [P["arm_h"] - 0.03], wear=0.2)
        else:
            # base slab under the seat cushion
            _rbox(bm_frame, Lf, (w - 0.004, D, zb - P["plinth_h"]), 0.02,
                  (x + w / 2, D / 2, P["plinth_h"] + (zb - P["plinth_h"]) / 2), cuts=8, attr=att)
            # back frame (upholstered) along the rear
            _rbox(bm_frame, Lf, (w - 0.004, P["back_frame_d"], P["back_h"] - zb), 0.035,
                  (x + w / 2, P["back_frame_d"] / 2, zb + (P["back_h"] - zb) / 2), cuts=10, attr=att)
            if m == "C":
                _rbox(bm_frame, Lf, (P["back_frame_d"], D - P["back_frame_d"], P["back_h"] - zb), 0.035,
                      (x + P["back_frame_d"] / 2, P["back_frame_d"] + (D - P["back_frame_d"]) / 2,
                       zb + (P["back_h"] - zb) / 2), cuts=10, attr=att)
            # boxed seat cushion: crowned, with a seated dish, and welts top and bottom
            cw = w - 0.012
            x0c = x + 0.006 + (P["back_frame_d"] if m == "C" else 0)
            cw = cw - (P["back_frame_d"] if m == "C" else 0)
            cd = D - P["back_frame_d"] + 0.01
            ch = sh - zb
            ctr = (x0c + cw / 2, P["back_frame_d"] - 0.01 + cd / 2, zb + ch / 2)
            used = 0.4 + 0.6 * rng.random()
            dish_c = (rng.uniform(-0.08, 0.08), rng.uniform(-0.05, 0.1))
            ph = rng.random() * 30

            def cdisp(p, nn, cw=cw, cd=cd, ch=ch, used=used, dish_c=dish_c, ph=ph):
                top = max(0.0, nn.z) ** 2
                side = 1 - abs(nn.z)
                cr = P["crown"] * math.cos(math.pi * p.x / cw) ** 0.5 * math.cos(math.pi * p.y / cd) ** 0.5 \
                    if abs(p.x) < cw / 2 and abs(p.y) < cd / 2 else 0.0
                dish = -P["dish"] * used * math.exp(-(((p.x - dish_c[0]) / (0.22)) ** 2 + ((p.y - dish_c[1]) / 0.2) ** 2))
                bulge = 0.006 * side * math.cos(math.pi * p.z / ch) ** 2
                slack = 0.0018 * side * noise.noise(Vector((p.x * 14, p.y * 14, p.z * 50 + ph)))
                return top * (cr + dish) + bulge + slack
            _rbox(bm_cush, Lc, (cw, cd, ch), 0.03, ctr, cuts=16, disp=cdisp,
                  attr=lambda p, nn, used=used, pn=pn: (used * 0.7 * max(0.0, nn.z) *
                                                       math.exp(-(p.x / 0.25) ** 2) *
                                                       (0.5 + 0.5 * max(0, p.y) / 0.4), pn))
            _box_welts(bm_cush, Lc, (cw, cd), 0.03, ctr[:2] + (0,), [zb + 0.03, sh - 0.03 + P["crown"] * 0.2],
                       wear=0.15, sag=lambda p, used=used, dish_c=dish_c: 0.0)
            # loose back cushion leaning on the back frame
            bh, bd = P["back_cush_h"], P["back_cush_d"]
            lean = math.radians(P["back_lean"] + rng.uniform(-3, 3))
            bw = cw - 0.01

            def bdisp(p, nn, bw=bw, bh=bh, bd=bd):
                front = max(0.0, nn.y) ** 1.5
                pil = 0.03 * math.cos(math.pi * p.x / bw) ** 0.7 * math.cos(math.pi * p.z / bh) ** 0.7 \
                    if abs(p.x) < bw / 2 and abs(p.z) < bh / 2 else 0.0
                return front * pil + 0.002 * noise.noise(Vector((p.x * 10, p.z * 10, ph)))
            sub = bmesh.new()
            Ls = _Layers(sub)
            _rbox(sub, Ls, (bw, bd, bh), 0.05, (0, 0, 0), cuts=14, disp=bdisp,
                  attr=lambda p, nn, pn=pn: (0.25 * max(0.0, nn.y) * math.exp(-((p.z + 0.05) / 0.12) ** 2), pn))
            _box_welts(sub, Ls, (bw, bh), 0.05, (0, 0, 0), [], wear=0.0)
            mat = Matrix.Translation((x0c + cw / 2, P["back_frame_d"] + bd / 2 + 0.01 + math.sin(lean) * bh * 0.5,
                                      sh - 0.02 + bh / 2 * math.cos(lean))) @ Matrix.Rotation(-lean, 4, "X")
            bmesh.ops.transform(sub, matrix=mat, verts=sub.verts)
            me_tmp = bpy.data.meshes.new("tmp")
            sub.to_mesh(me_tmp)
            sub.free()
            bm_cush.from_mesh(me_tmp)
            bpy.data.meshes.remove(me_tmp)
        x += w
    obs = [_obj(name + ".frame", bm_frame, [fab], coll, subdiv=P["subdiv"]),
           _obj(name + ".cushions", bm_cush, [fab], coll, subdiv=P["subdiv"]),
           _obj(name + ".plinth", bm_pl, [blk], coll, subdiv=0, smooth=False)]
    _parent(obs, root)
    root["m14_width"] = total
    return root


def sofa_island(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=4, modules="A S S S A", gap=0.0,
                name="m14_sofa_island", **params):
    """Two modular runs back to back (as by the window in IMG_4992). The root sits at the shared back line's centre."""
    root, coll = _root(name, location, rotation_z, collection)
    total = sum(SOFA_DEFAULTS["arm_w"] if m == "A" else params.get("seat_w", SOFA_DEFAULTS["seat_w"])
                for m in modules.split())
    a = modular_sofa((-total / 2, gap / 2, 0), 0.0, coll, seed, modules, name=name + ".a", **params)
    b = modular_sofa((total / 2, -gap / 2, 0), math.pi, coll, seed + 11, modules, name=name + ".b", **params)
    a.parent = root
    b.parent = root
    return root


# ======================================================================================================
# M0 placements (world frame of README: origin at the work-room door, +y out of the door)
# ======================================================================================================
def mural_banquette_world(collection=None, seed=7, **params):
    """Along the foot of the mural wall (y = 6.0, x -21..-5.6, facing +y), from just short of the window to the white
    end block, where it turns forward in a curved return (IMG_4996 looks south, so the image's LEFT end is the east
    end at the block)."""
    # travel west->east along y = 6.0 has the seat on the LEFT (+y) side; then north, back against the block
    path = [(-20.4, 6.0), (-6.4, 6.0), (-6.4, 7.4)]
    return channel_banquette((0, 0, 0), 0.0, collection, seed, path=path, fillet=0.7,
                             name="m14_mural_banquette", **params)


def fireplace_banquette_world(collection=None, seed=8, **params):
    """Ringing the fireplace nook: along the diamond wood wall (y ~ -0.45), round a big corner, and north along the
    fern ledge at the stair-void glass (x ~ 11.45). Fire at (9, 2)."""
    path = [(7.9, -0.45), (11.45, -0.45), (11.45, 4.4)]
    return fireplace_banquette((0, 0, 0), 0.0, collection, seed, path=path, fillet=1.5,
                               name="m14_fireplace_banquette", **params)


def window_sofas_world(collection=None, seed=9, **params):
    """Back-to-back modular sofa islands by the window wall (x ~ -21), between the window and the bar-zone chairs."""
    out = []
    for i, y in enumerate((10.2, 14.6)):
        out.append(sofa_island((-19.3, y, 0), math.pi / 2, collection, seed + i, "A S S S A",
                               name=f"m14_window_sofa{i}", **params))
    return out
