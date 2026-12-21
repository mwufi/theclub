"""SFO Club main room, brief M15: the woven-cord lounge armchairs and the round wood drum side tables.

References: IMG_4976 (four chairs round the hanging fireplace, drum tables between them), IMG_4975 / IMG_4986
(drum tables beside the olive tub chairs), and the public photos TheClubSFO_005 / AD-SFO1-1589 (close views of the
same chairs: the cord loops round the top rail, the crosshatch, the loose back pillow).

This is an ORIGINAL chair in the same form language (no product is copied): a low, wide lounge chair whose solid-wood
frame is one bent horseshoe top rail on four splayed, cigar-turned legs, a bent seat ring, and an X of flat stretchers
under the seat. Black braided cord hangs from the top rail in single loops and is laced down to the seat ring in a
diamond crosshatch, woven over/under where the cords cross. A boxed seat cushion sits in the basket and a loose
knife-edge pillow leans on the back.

    import sys; sys.path[:0] = [".../sfo_club/lib", ".../contrib/m15-rope-chairs-drums"]
    import main_rope_chairs_drums as RC
    chair = RC.rope_armchair(location=(9.6, 1.2, 0), rotation_z=0.4, collection=coll, seed=3)
    drum = RC.drum_table(location=(9.0, 0.6, 0), collection=coll, seed=1)
    RC.fireplace_ring(center=(9.0, 2.0, 0), ...)   # the IMG_4976 arrangement: chairs + drums round a centre

Conventions (same as M11): real metres, z up, the chair's front faces local -Y, the origin is on the floor under the
middle of the seat. Every builder takes (location, rotation_z, collection, seed, **params) and returns a root Empty
whose children sit at identity, so object-space and attribute-based materials stay at true scale.

Wood uses the library's woodcraft grain shader (woodcraft._wood): every wood mesh writes the attributes it reads
(wc_grain per face corner, wc_piece / wc_end / wc_dir per face), so the grain runs along each bent or turned member
and the cut ends show end grain.
"""
import math
import random

import bmesh  # noqa: F401  (kept for callers that extend the module)
import bpy
from mathutils import Vector, noise

import materials as M
import lounge_v2 as L2
import woodcraft as WC

TAU = 2.0 * math.pi

# ======================================================================================================
# materials
# ======================================================================================================
# Oiled teak-walnut frame (TheClubSFO_005: warm mid brown, fine straight grain, low satin sheen).
FRAME_WOOD = dict(light="735c4a", dark="463527", ring=95, ring_c=0.40, fig_c=0.22, pore=0.45, cathedral=0.45,
                  pith=0.05, tone=0.06, hue=0.010, streak=0.05, knot=0.0, rough=0.48, coat=0.35, coat_rough=0.40,
                  slat_var=0.12, aniso=0.25)
# Drum tables (IMG_4976 / 4975): darker walnut veneer, satin lacquer, vertical grain.
DRUM_WOOD = dict(light="5f4330", dark="33231a", ring=140, ring_c=0.40, fig_c=0.18, pore=0.40, cathedral=0.30,
                 pith=0.06, tone=0.07, hue=0.012, streak=0.08, knot=0.0, rough=0.40, coat=0.9, coat_rough=0.26,
                 slat_var=0.30, aniso=0.30)
CUSHION_COLOR = "b3ab9d"     # warm greige textured weave (005 / 1589 balanced; 4976 reads grey under warm light)
PILLOW_COLOR = "aaa498"
CORD_COLOR = "0c0c0c"


def wood_material(kind="frame"):
    name = "m15_wood_frame" if kind == "frame" else "m15_wood_drum"
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = WC._wood(name, **(FRAME_WOOD if kind == "frame" else DRUM_WOOD))
    m.name = name
    return m


def _mat(name):
    m, h, out = L2._new_mat(name)
    return m, h, out


def _uvsep(h):
    nd = h.n("ShaderNodeUVMap")
    nd.uv_map = "UVMap"
    s = h.n("ShaderNodeSeparateXYZ")
    h.link(nd.outputs["UV"], s.inputs[0])
    return nd.outputs["UV"], s.outputs[0], s.outputs[1]


def cord_material(color=CORD_COLOR):
    """Black braided polyester cord. Needs 'UVMap' with u = arc length (m), v = angle round the cord (0..1).
    The braid is a real height field: 2 x 4 carriers crossing at +-35 degrees, with fibre sheen."""
    name = f"m15_cord_{color}"
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m, h, out = _mat(name)
    uv, u, v = _uvsep(h)
    pitch = 0.0045                       # one braid repeat along the cord
    a = h.math("MULTIPLY", u, TAU / pitch)
    b = h.math("MULTIPLY", v, TAU * 4.0)
    s1 = h.math("SINE", h.math("ADD", a, b))
    s2 = h.math("SINE", h.math("SUBTRACT", a, b))
    over = h.math("GREATER_THAN", h.math("MULTIPLY", s1, s2), 0.0)
    braid = h.n("ShaderNodeMix", data_type="FLOAT")
    h.link(over, braid.inputs[0])
    h.link(h.math("ABSOLUTE", s1), braid.inputs[2])
    h.link(h.math("ABSOLUTE", s2), braid.inputs[3])
    braid = braid.outputs[0]
    fz = h.n("ShaderNodeTexNoise")
    fz.inputs["Scale"].default_value = 1400.0
    fz.inputs["Detail"].default_value = 2.0
    h.link(uv, fz.inputs["Vector"])
    hgt = h.math("MULTIPLY_ADD", braid, 0.8, h.math("MULTIPLY", fz.outputs["Fac"], 0.2))
    bump = h.n("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.0004
    bump.inputs["Strength"].default_value = 1.0
    h.link(hgt, bump.inputs["Height"])
    base = M.srgb(color)
    k = h.math("MULTIPLY_ADD", hgt, 0.5, 0.75)
    col = h.n("ShaderNodeVectorMath", operation="SCALE")
    col.inputs[0].default_value = base[:3]
    h.link(k, col.inputs["Scale"])
    # wear: the loops round the rail are polished a touch by hands (attribute 'wear', 0..1)
    wear = h.attr("wear")
    rough = h.math("MULTIPLY_ADD", wear, -0.15, 0.55)
    bsdf = L2._principled(h, Base_Color=col.outputs[0], Roughness=rough, Sheen_Weight=0.25, Sheen_Roughness=0.35,
                          Sheen_Tint=(0.5, 0.5, 0.52, 1.0), Specular_IOR_Level=0.45, Normal=bump.outputs["Normal"])
    h.link(bsdf.outputs[0], out.inputs["Surface"])
    m.diffuse_color = base
    return m


def weave_fabric_material(color=CUSHION_COLOR, name=None):
    """Heavy outdoor-style basket-weave upholstery (solution-dyed acrylic look), object-space so it needs no UVs.
    A 3-axis weave height field (works on top, front and side panels), slub yarn, heather, sheen.
    Reads the point attribute 'soil' (0..1) for the crushed, darker front edge where legs rest."""
    name = name or f"m15_weave_{color}"
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m, h, out = _mat(name)
    tc = h.n("ShaderNodeTexCoord")
    p = tc.outputs["Object"]
    sp = h.n("ShaderNodeSeparateXYZ")
    h.link(p, sp.inputs[0])
    X, Y, Z = sp.outputs[0], sp.outputs[1], sp.outputs[2]
    pitch = 0.0026                      # 2x2 basket weave yarn pitch
    k = math.pi / pitch
    sx = h.math("SINE", h.math("MULTIPLY", X, k))
    sy = h.math("SINE", h.math("MULTIPLY", Y, k))
    sz = h.math("SINE", h.math("MULTIPLY", Z, k))
    # basket: pairs of yarns -> use sin(k/2) parity to choose which family floats
    px = h.math("SINE", h.math("MULTIPLY", X, k * 0.5))
    py = h.math("SINE", h.math("MULTIPLY", Y, k * 0.5))
    pz = h.math("SINE", h.math("MULTIPLY", Z, k * 0.5))

    def weave2(sa, sb, pa, pb):
        par = h.math("GREATER_THAN", h.math("MULTIPLY", pa, pb), 0.0)
        mx = h.n("ShaderNodeMix", data_type="FLOAT")
        h.link(par, mx.inputs[0])
        h.link(h.math("ABSOLUTE", sa), mx.inputs[2])
        h.link(h.math("ABSOLUTE", sb), mx.inputs[3])
        return mx.outputs[0]

    # blend the three planar weaves by the object-space normal
    nrm = h.n("ShaderNodeSeparateXYZ")
    h.link(tc.outputs["Normal"], nrm.inputs[0])
    wx = h.math("POWER", h.math("ABSOLUTE", nrm.outputs[0]), 4.0)
    wy = h.math("POWER", h.math("ABSOLUTE", nrm.outputs[1]), 4.0)
    wz = h.math("POWER", h.math("ABSOLUTE", nrm.outputs[2]), 4.0)
    tot = h.math("ADD", h.math("ADD", wx, wy), h.math("ADD", wz, 1e-4))
    hz = weave2(sx, sy, px, py)        # top/bottom panels
    hy = weave2(sx, sz, px, pz)        # faces looking along y
    hx = weave2(sy, sz, py, pz)        # faces looking along x
    hgt = h.math("DIVIDE", h.math("ADD", h.math("ADD", h.math("MULTIPLY", hz, wz), h.math("MULTIPLY", hy, wy)),
                                  h.math("MULTIPLY", hx, wx)), tot)
    slub = h.n("ShaderNodeTexNoise")
    slub.inputs["Scale"].default_value = 160.0
    slub.inputs["Detail"].default_value = 3.0
    h.link(p, slub.inputs["Vector"])
    fz = h.n("ShaderNodeTexNoise")
    fz.inputs["Scale"].default_value = 2200.0
    h.link(p, fz.inputs["Vector"])
    hgt = h.math("MULTIPLY_ADD", hgt, 0.75, h.math("MULTIPLY", fz.outputs["Fac"], 0.25))
    ply = h.n("ShaderNodeTexNoise")
    ply.inputs["Scale"].default_value = 700.0
    ply.inputs["Detail"].default_value = 2.0
    h.link(p, ply.inputs["Vector"])
    c = M.srgb(color)
    ramp = h.n("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = (c[0] * 0.70, c[1] * 0.70, c[2] * 0.68, 1)
    ramp.color_ramp.elements[1].position = 0.70
    ramp.color_ramp.elements[1].color = (min(1, c[0] * 1.18), min(1, c[1] * 1.17), min(1, c[2] * 1.12), 1)
    h.link(ply.outputs["Fac"], ramp.inputs[0])
    soil = h.attr("soil")
    shade = h.math("MULTIPLY_ADD", hgt, 0.28, 0.80)
    shade = h.math("MULTIPLY_ADD", h.math("SUBTRACT", slub.outputs["Fac"], 0.5), 0.14, shade)
    shade = h.math("MULTIPLY_ADD", soil, -0.12, shade)
    col = h.n("ShaderNodeVectorMath", operation="SCALE")
    h.link(ramp.outputs[0], col.inputs[0])
    h.link(shade, col.inputs["Scale"])
    bump = h.n("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.0006
    bump.inputs["Strength"].default_value = 0.85
    h.link(hgt, bump.inputs["Height"])
    bsdf = L2._principled(h, Base_Color=col.outputs[0], Roughness=h.math("MULTIPLY_ADD", soil, -0.08, 0.90),
                          Sheen_Weight=0.5, Sheen_Roughness=0.4, Specular_IOR_Level=0.35,
                          Normal=bump.outputs["Normal"])
    h.link(bsdf.outputs[0], out.inputs["Surface"])
    m.diffuse_color = c
    return m


def powder_black_material():
    m = bpy.data.materials.get("m15_powder_black")
    if m is not None:
        return m
    m, h, out = _mat("m15_powder_black")
    tc = h.n("ShaderNodeTexCoord")
    pe = h.n("ShaderNodeTexVoronoi", feature="SMOOTH_F1")
    pe.inputs["Scale"].default_value = 900.0
    h.link(tc.outputs["Object"], pe.inputs["Vector"])
    bump = h.n("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.00006
    h.link(pe.outputs["Distance"], bump.inputs["Height"])
    b = L2._principled(h, Base_Color=M.srgb("0f0f10"), Roughness=0.32, Coat_Weight=0.2, Coat_Roughness=0.3,
                       Normal=bump.outputs["Normal"])
    h.link(b.outputs[0], out.inputs["Surface"])
    m.diffuse_color = M.srgb("0f0f10")
    return m


def felt_material():
    m = bpy.data.materials.get("m15_felt")
    if m is not None:
        return m
    m, h, out = _mat("m15_felt")
    b = L2._principled(h, Base_Color=M.srgb("2a2826"), Roughness=0.95, Sheen_Weight=0.4)
    h.link(b.outputs[0], out.inputs["Surface"])
    m.diffuse_color = M.srgb("2a2826")
    return m


# ======================================================================================================
# mesh accumulator: verts + faces + the attributes woodcraft / the cord & fabric shaders read
# ======================================================================================================
class MeshBuf:
    def __init__(self):
        self.v = []          # positions
        self.g = []          # per-vertex wood grain coords (along, across, depth), metres
        self.uv = []         # per-vertex uv
        self.pt = {}         # per-vertex float attributes: name -> list
        self.f = []          # faces (vertex index tuples)
        self.fm = []         # per-face material index
        self.fp = []         # per-face wc_piece
        self.fe = []         # per-face wc_end
        self.fd = []         # per-face grain direction (object space)

    def add_v(self, p, g=(0, 0, 0), uv=(0, 0), **pt):
        self.v.append(tuple(p))
        self.g.append(tuple(g))
        self.uv.append(tuple(uv))
        for k, val in pt.items():
            lst = self.pt.setdefault(k, [])
            while len(lst) < len(self.v) - 1:
                lst.append(0.0)
            lst.append(val)
        return len(self.v) - 1

    def add_f(self, idx, mat=0, piece=0.0, end=0.0, d=(0, 0, 1)):
        self.f.append(tuple(idx))
        self.fm.append(mat)
        self.fp.append(piece)
        self.fe.append(end)
        self.fd.append(tuple(d))

    def to_object(self, name, mats, coll, smooth=True, wood=False, uv=False, subdiv=0, sharp_angle=0.0):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        me.validate(clean_customdata=False)
        for mt in mats:
            me.materials.append(mt)
        nf = len(me.polygons)
        if nf == len(self.fm):
            me.polygons.foreach_set("material_index", self.fm)
        if smooth:
            me.shade_smooth()
        nl = len(me.loops)
        lv = [0] * nl
        me.loops.foreach_get("vertex_index", lv)
        if wood:
            a = me.attributes.new("wc_grain", "FLOAT_VECTOR", "CORNER")
            flat = []
            for vi in lv:
                flat.extend(self.g[vi])
            a.data.foreach_set("vector", flat)
            if nf == len(self.fp):
                me.attributes.new("wc_piece", "FLOAT", "FACE").data.foreach_set("value", self.fp)
                me.attributes.new("wc_end", "FLOAT", "FACE").data.foreach_set("value", self.fe)
                dd = []
                for d in self.fd:
                    dd.extend(d)
                me.attributes.new("wc_dir", "FLOAT_VECTOR", "FACE").data.foreach_set("vector", dd)
        if uv:
            ul = me.uv_layers.new(name="UVMap")
            flat = []
            for vi in lv:
                flat.extend(self.uv[vi])
            ul.uv.foreach_set("vector", flat)
        for k, lst in self.pt.items():
            while len(lst) < len(self.v):
                lst.append(0.0)
            me.attributes.new(k, "FLOAT", "POINT").data.foreach_set("value", lst)
        if smooth and sharp_angle:
            me.set_sharp_from_angle(angle=math.radians(sharp_angle))
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        if subdiv:
            sd = ob.modifiers.new("subsurf", "SUBSURF")
            sd.levels = 1
            sd.render_levels = subdiv
        return ob


def _frames(pts, closed=False, up=Vector((0, 0, 1))):
    """Parallel-transport frames along a polyline: list of (T, N, B)."""
    n = len(pts)
    T = []
    for i in range(n):
        if closed:
            t = pts[(i + 1) % n] - pts[i - 1]
        else:
            t = pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]
        T.append(t.normalized())
    N0 = up - up.dot(T[0]) * T[0]
    if N0.length < 1e-6:
        N0 = Vector((1, 0, 0)) - Vector((1, 0, 0)).dot(T[0]) * T[0]
    N0.normalize()
    out = [(T[0], N0, T[0].cross(N0))]
    for i in range(1, n):
        Tp, Np, _ = out[-1]
        ax = Tp.cross(T[i])
        if ax.length > 1e-9:
            ang = math.asin(max(-1.0, min(1.0, ax.length)))
            if Tp.dot(T[i]) < 0:
                ang = math.pi - ang
            from mathutils import Matrix
            Nn = Matrix.Rotation(ang, 3, ax.normalized()) @ Np
        else:
            Nn = Np.copy()
        Nn = (Nn - Nn.dot(T[i]) * T[i]).normalized()
        out.append((T[i], Nn, T[i].cross(Nn)))
    return out


def sweep(buf, pts, radius, sides=16, closed=False, cap0=None, cap1=None, mat=0, piece=0.0, depth_off=0.03,
          section=None, uvmode=False, up=Vector((0, 0, 1)), ptattr=None):
    """Sweep a cross-section along pts.
    radius: float or list (per point) or callable(i) -> r. section: optional callable(phi) -> (a, b) unit
    multipliers on (N, B), default a circle. cap0/cap1: None | 'flat' | 'dome' (end grain on flat caps).
    Writes wood grain (along = arc length, across / depth = section coords) or a cord UV (u = s, v = phi/2pi)."""
    n = len(pts)
    fr = _frames(pts, closed, up)
    s = [0.0]
    for i in range(1, n):
        s.append(s[-1] + (pts[i] - pts[i - 1]).length)
    R = [radius(i) if callable(radius) else (radius[i] if isinstance(radius, (list, tuple)) else radius)
         for i in range(n)]
    sec = section or (lambda ph: (math.cos(ph), math.sin(ph)))
    rings = []
    for i in range(n):
        T, N, B = fr[i]
        ring = []
        for k in range(sides + (1 if uvmode else 0)):
            ph = TAU * k / sides
            a, b = sec(ph)
            p = pts[i] + N * (a * R[i]) + B * (b * R[i])
            extra = ptattr(i, k) if ptattr else {}
            ring.append(buf.add_v(p, g=(s[i], a * R[i], b * R[i] + depth_off), uv=(s[i], k / sides), **extra))
        rings.append(ring)
    m = n if closed else n - 1
    w = sides + (1 if uvmode else 0)
    for i in range(m):
        r0, r1 = rings[i], rings[(i + 1) % n]
        T = fr[i][0]
        for k in range(sides):
            k1 = k + 1 if uvmode else (k + 1) % sides
            buf.add_f((r0[k], r1[k], r1[k1], r0[k1]), mat, piece, 0.0, tuple(T))
    _ = w

    def cap(ring, i, kind, sign):
        T, N, B = fr[i]
        if kind == "flat":
            ids = ring[:sides]
            c = buf.add_v(pts[i], g=(s[i], 0.0, depth_off), uv=(s[i], 0.0))
            for k in range(sides):
                a_, b_ = ids[k], ids[(k + 1) % sides]
                buf.add_f((a_, b_, c) if sign > 0 else (b_, a_, c), mat, piece, 1.0, tuple(T))
        elif kind == "dome":
            prev = ring[:sides]
            steps = 4
            for j in range(1, steps + 1):
                t = j / steps
                ang = t * math.pi / 2
                rr = R[i] * math.cos(ang)
                off = T * (sign * R[i] * math.sin(ang) * 0.9)
                cur = []
                for k in range(sides):
                    ph = TAU * k / sides
                    a, b = sec(ph)
                    p = pts[i] + off + N * (a * rr) + B * (b * rr)
                    cur.append(buf.add_v(p, g=(s[i] + sign * R[i] * math.sin(ang), a * rr, b * rr + depth_off),
                                         uv=(s[i], k / sides)))
                for k in range(sides):
                    k1 = (k + 1) % sides
                    q = (prev[k], cur[k], cur[k1], prev[k1]) if sign > 0 else (prev[k1], cur[k1], cur[k], prev[k])
                    buf.add_f(q, mat, piece, 1.0 if j == steps else 0.0, tuple(T))
                prev = cur
            c = buf.add_v(pts[i] + T * (sign * R[i] * 0.9), g=(s[i], 0, depth_off))
            for k in range(sides):
                k1 = (k + 1) % sides
                buf.add_f((prev[k], c, prev[k1]) if sign > 0 else (prev[k1], c, prev[k]), mat, piece, 1.0, tuple(T))

    if not closed:
        if cap0:
            cap(rings[0], 0, cap0, -1)
        if cap1:
            cap(rings[-1], n - 1, cap1, +1)
    return s


# ======================================================================================================
# chair geometry
# ======================================================================================================
CHAIR_DEFAULTS = dict(
    half_w=0.395,        # rail centreline half width (x)
    half_d=0.355,        # rail centreline half depth (y)
    cy=0.035,            # plan centre of the rail curve (y)
    n_plan=(2.5, 3.6),   # superellipse exponents of the plan, back / front (2 = ellipse, higher = squarer)
    th0=-48.0,           # rail start / end angles (degrees, 0 = +x, 90 = back); the front stays open
    rail_z=0.600,        # top rail centre height
    rail_rise=0.012,     # the rail rises this much at the back
    rail_r=0.0165,       # top rail radius (33 mm bent solid wood)
    seat_z=0.320,        # seat ring centre height
    seat_w=0.028,        # seat ring section (width, height)
    seat_h=0.040,
    leg_angles=(-48.0, 50.0, 130.0, 228.0),
    splay=0.11,         # leg foot is this much further out (fraction of plan radius)
    leg_r=(0.0145, 0.0225, 0.0175),   # radius at foot, belly, top
    str_z=0.18,          # X stretcher height, section
    str_w=0.024,
    str_h=0.048,
    cord_r=0.0026,       # braided cord radius (5.2 mm)
    wrap_pitch=0.056,    # spacing of the loops along the rail
    lace_k=3,            # each strand travels this many loop spacings sideways on its way down
    weave_amp=1.0,       # over/under amplitude in cord diameters
    cushion_t=0.115,     # seat cushion thickness
    cushion_inset=0.026,  # gap between cushion side and the lattice
    cushion_front=0.045,  # how far the cushion runs past the seat ring at the front
    pillow=True,
    pillow_w=0.62, pillow_h=0.42, pillow_t=0.17, pillow_lean=22.0,
    color=CUSHION_COLOR,
    pillow_color=PILLOW_COLOR,
    cord_color=CORD_COLOR,
    cord_sides=8,
    subdiv=2,
)


def _se(theta, a, b, n, cy=0.0):
    """Superellipse point. n: exponent, or (n_back, n_front): the front half (sin < 0) uses n_front, so the arms
    can run forward square while the back stays round."""
    c, s = math.cos(theta), math.sin(theta)
    if isinstance(n, (tuple, list)):
        n = n[0] if s >= 0 else n[0] + (n[1] - n[0]) * min(1.0, -s * 3.0)
    e = 2.0 / n
    x = a * math.copysign(abs(c) ** e, c)
    y = b * math.copysign(abs(s) ** e, s) + cy
    return x, y


class _Plan:
    """The rail plan, sampled by arc length."""

    def __init__(self, p, scale=1.0, closed=False, z=0.0, rise=0.0, n=360):
        self.p = p
        t0 = math.radians(p["th0"])
        t1 = math.pi - t0
        if closed:
            t0, t1 = -math.pi / 2, 1.5 * math.pi
        th = [t0 + (t1 - t0) * i / n for i in range(n + 1)]
        self.th = th
        self.pts = []
        for t in th:
            x, y = _se(t, p["half_w"] * scale, p["half_d"] * scale, p["n_plan"], p["cy"])
            back = max(0.0, math.sin(t))
            self.pts.append(Vector((x, y, z + rise * back * back)))
        self.s = [0.0]
        for i in range(1, len(self.pts)):
            self.s.append(self.s[-1] + (self.pts[i] - self.pts[i - 1]).length)
        self.L = self.s[-1]

    def at(self, s):
        s = max(0.0, min(self.L, s))
        lo, hi = 0, len(self.s) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if self.s[mid] <= s:
                lo = mid
            else:
                hi = mid
        t = (s - self.s[lo]) / max(1e-9, self.s[hi] - self.s[lo])
        return self.pts[lo].lerp(self.pts[hi], t)

    def theta_at(self, s):
        s = max(0.0, min(self.L, s))
        for i in range(1, len(self.s)):
            if self.s[i] >= s:
                t = (s - self.s[i - 1]) / max(1e-9, self.s[i] - self.s[i - 1])
                return self.th[i - 1] + (self.th[i] - self.th[i - 1]) * t
        return self.th[-1]

    def s_of_theta(self, th):
        for i in range(1, len(self.th)):
            if self.th[i] >= th:
                t = (th - self.th[i - 1]) / max(1e-9, self.th[i] - self.th[i - 1])
                return self.s[i - 1] + (self.s[i] - self.s[i - 1]) * t
        return self.L


def _plan_pt(p, theta, scale, z):
    x, y = _se(theta, p["half_w"] * scale, p["half_d"] * scale, p["n_plan"], p["cy"])
    return Vector((x, y, z))


def _frame(p, coll, rng, name):
    """Top rail, four legs, seat ring, X stretchers: one wood mesh."""
    buf = MeshBuf()
    wood = wood_material("frame")
    th0 = math.radians(p["th0"])
    rail = _Plan(p, 1.0, False, p["rail_z"], p["rail_rise"], n=220)
    # extend the rail a little past the front posts and dome the ends
    t0 = (rail.pts[0] - rail.pts[1]).normalized()
    t1 = (rail.pts[-1] - rail.pts[-2]).normalized()
    over = p["rail_r"] * 0.9
    pts = [rail.pts[0] + t0 * over] + rail.pts + [rail.pts[-1] + t1 * over]
    sweep(buf, pts, p["rail_r"], sides=20, cap0="dome", cap1="dome", piece=rng.random(), depth_off=0.05)
    # seat ring (closed), slightly flattened rounded-rectangle section, passes through the legs
    k_seat = 1.0 + p["splay"] * (p["rail_z"] - p["seat_z"]) / p["rail_z"]
    ring = _Plan(p, k_seat, True, p["seat_z"], 0.0, n=200)
    ring_pts = ring.pts[:-1]
    sw, sh = p["seat_w"] / 2, p["seat_h"] / 2

    def sqsec(ph, e=0.45):
        c, s = math.cos(ph), math.sin(ph)
        return (math.copysign(abs(c) ** e, c) * (sw / sh), math.copysign(abs(s) ** e, s))
    # section: N ~ horizontal-outward-ish, B ~ vertical; scale with radius = sh
    sweep(buf, ring_pts, sh, sides=20, closed=True, piece=rng.random(), depth_off=0.04, section=sqsec,
          up=Vector((0, 0, 1)))
    # legs: cigar-turned, splayed outward, from the floor up into the rail
    legs = []
    for ang in p["leg_angles"]:
        th = math.radians(ang)
        top = _plan_pt(p, th, 1.0, p["rail_z"] + p["rail_rise"] * max(0.0, math.sin(th)) ** 2)
        foot = _plan_pt(p, th, 1.0 + p["splay"], 0.0)
        # the leg top stops at the rail centre, buried in the rail
        n = 28
        rf, rb, rt = p["leg_r"]
        lp, rr = [], []
        for i in range(n + 1):
            t = i / n
            lp.append(foot.lerp(top, t))
            # cigar: quadratic through foot, belly at 0.45, top
            if t < 0.45:
                u = t / 0.45
                r = rf + (rb - rf) * (1 - (1 - u) ** 2)
            else:
                u = (t - 0.45) / 0.55
                r = rb + (rt - rb) * u * u
            rr.append(r)
        # a 1.5 mm round-over at the foot: tiny ring step
        sweep(buf, lp, rr, sides=18, cap0="flat", cap1="flat", piece=rng.random(), depth_off=0.025)
        legs.append((foot, top))
    # X stretchers: flat boards, foot-line of each leg at str_z, front-left -> back-right and front-right -> back-left
    def leg_at(i, z):
        f, t = legs[i]
        return f.lerp(t, z / t.z)
    sec = lambda ph, e=0.35: (math.copysign(abs(math.cos(ph)) ** e, math.cos(ph)) * (p["str_w"] / p["str_h"]),
                              math.copysign(abs(math.sin(ph)) ** e, math.sin(ph)))
    for (a, b), dz in (((0, 2), 0.0), ((3, 1), 0.0)):
        pa, pb = leg_at(a, p["str_z"]), leg_at(b, p["str_z"])
        n = 12
        sp = [pa.lerp(pb, i / n) for i in range(n + 1)]
        sweep(buf, sp, p["str_h"] / 2, sides=16, cap0="flat", cap1="flat", piece=rng.random(), depth_off=0.02,
              section=sec)
    ob = buf.to_object(name + ".frame", [wood], coll, smooth=True, wood=True, sharp_angle=50.0)
    return ob, rail, ring


def _lattice(p, coll, rng, name, rail, seat):
    """The cord: one loop round the top rail per wrap, two strands laced down to the seat ring in a diamond
    crosshatch (each strand travels lace_k loop spacings sideways), woven over/under at every crossing, and a loop
    round the seat ring where two strands meet."""
    cr = p["cord_r"]
    sides = p["cord_sides"]
    buf = MeshBuf()
    mat = cord_material(p["cord_color"])
    # the lattice spans the rail from just inside the front posts
    margin = 0.035
    L = rail.L
    nw = max(4, int(round((L - 2 * margin) / p["wrap_pitch"])))
    pitch = (L - 2 * margin) / nw
    tops = [margin + pitch * i for i in range(nw + 1)]
    # bottom anchors on the seat ring, matched by plan angle
    def seat_pt_for_theta(th):
        x, y = _se(th, p["half_w"] * 1.0, p["half_d"] * 1.0, p["n_plan"], p["cy"])
        # nearest seat point by angle: same superellipse at the seat scale
        k = 1.0 + p["splay"] * (p["rail_z"] - p["seat_z"]) / p["rail_z"]
        x2, y2 = _se(th, p["half_w"] * k, p["half_d"] * k, p["n_plan"], p["cy"])
        return Vector((x2, y2, p["seat_z"] + p["seat_h"] * 0.5 - 0.002))
    K = p["lace_k"]
    # surface frame for normals: outward = horizontal from plan centre
    ctr = Vector((0, p["cy"], 0))

    def outward(q):
        d = Vector((q.x - ctr.x, q.y - ctr.y, 0.0))
        return d.normalized() if d.length > 1e-6 else Vector((0, 1, 0))
    # top attach point of a strand: bottom of the loop, a little to the side it leaves toward
    rr = p["rail_r"] + cr

    def rail_bottom(si, side):
        c = rail.at(si + side * cr * 1.1)
        o = outward(c)
        return c + Vector((0, 0, -rr * 0.92)) + o * (rr * 0.30)
    strands = []     # (family, i_top, top_s, bottom_index)
    for i, st in enumerate(tops):
        for fam, d in ((0, +1), (1, -1)):
            j = i + d * K
            jj = max(0, min(nw, j))
            strands.append((fam, i, st, jj, d))
    # param-space lines for crossing detection: x = index position, v in [0,1] (0 top, 1 bottom)
    def xpos(s_, v):
        fam, i, st, jj, d = s_
        return i + (jj - i) * v
    crossings = {}   # strand idx -> list of (v, sign)
    fam0 = [k for k, s_ in enumerate(strands) if s_[0] == 0]
    fam1 = [k for k, s_ in enumerate(strands) if s_[0] == 1]
    for a in fam0:
        sa = strands[a]
        for b in fam1:
            sb = strands[b]
            # solve i_a + (j_a - i_a) v = i_b + (j_b - i_b) v
            da = sa[3] - sa[1]
            db = sb[3] - sb[1]
            den = da - db
            if abs(den) < 1e-9:
                continue
            v = (sb[1] - sa[1]) / den
            if 0.04 < v < 0.97:
                x = sa[1] + da * v
                # parity of the cell decides who floats: a clean plain weave
                par = (int(round(2 * x)) + int(round(v * 2 * K))) % 2
                sg = 1.0 if par == 0 else -1.0
                crossings.setdefault(a, []).append((v, sg))
                crossings.setdefault(b, []).append((v, -sg))
    amp = p["weave_amp"] * cr * 0.95
    wid = 0.6 / (2 * K)

    for k, s_ in enumerate(strands):
        fam, i, st, jj, d = s_
        top = rail_bottom(st, d)
        th_b = rail.theta_at(tops[jj])
        bot = seat_pt_for_theta(th_b)
        # leave the seat ring from its outer top quadrant, to the side we came from
        bot = bot + outward(bot) * (p["seat_w"] * 0.5 + cr * 0.6) + Vector((0, 0, cr))
        tang_b = (rail.at(tops[jj] + 0.01) - rail.at(tops[jj] - 0.01)).normalized()
        bot = bot - tang_b * (d * cr * 1.2)
        n = 64
        pts = []
        cl = crossings.get(k, [])
        for q in range(n + 1):
            v = q / n
            c = top.lerp(bot, v)
            # tension sag: cords bow very slightly inward (they wrap the cushion)
            o = outward(c)
            off = -o * (0.004 * math.sin(math.pi * v))
            for (vc, sg) in cl:
                w = math.exp(-((v - vc) / wid) ** 2)
                off += o * (sg * amp * w)
            pts.append(c + off)
        sweep(buf, pts, cr, sides=sides, uvmode=True, mat=0,
              ptattr=lambda ii, kk, v0=0.0: {"wear": 0.0})
        strands[k] = (fam, i, st, jj, d, top, bot)
    # loops round the top rail: 1.15 turns, centred on the wrap, ends land on the two strand tops
    for i, st in enumerate(tops):
        c0 = rail.at(st)
        T = (rail.at(st + 0.005) - rail.at(st - 0.005)).normalized()
        Z = Vector((0, 0, 1))
        Nn = (Z - Z.dot(T) * T).normalized()
        Bn = T.cross(Nn)
        pts = []
        n = 40
        # start under the rail on the -T side, go over the top, end under on the +T side
        for q in range(n + 1):
            t = q / n
            ang = -math.pi / 2 - TAU * 0.5 + TAU * t   # from bottom, round, back to bottom
            ang = -math.pi / 2 + TAU * t
            along = (t - 0.5) * cr * 2.4
            pts.append(c0 + T * along + Nn * (rr * math.sin(ang)) + Bn * (rr * math.cos(ang)))
        sweep(buf, pts, cr, sides=sides, uvmode=True, ptattr=lambda ii, kk: {"wear": 1.0})
    # loops round the seat ring at each bottom anchor that has strands
    used = sorted(set(s_[3] for s_ in strands))
    for jj in used:
        th_b = rail.theta_at(tops[jj])
        c0 = seat_pt_for_theta(th_b) - Vector((0, 0, p["seat_h"] * 0.5 - 0.002))
        T = (rail.at(tops[jj] + 0.005) - rail.at(tops[jj] - 0.005)).normalized()
        T = Vector((T.x, T.y, 0)).normalized()
        o = outward(c0)
        pts = []
        n = 40
        ra, rb = p["seat_w"] * 0.5 + cr, p["seat_h"] * 0.5 + cr
        for q in range(n + 1):
            t = q / n
            ang = TAU * t
            along = (t - 0.5) * cr * 2.4
            pts.append(c0 + T * along + o * (ra * math.cos(ang) * 1.02) + Vector((0, 0, rb * math.sin(ang) * 1.02)))
        sweep(buf, pts, cr, sides=sides, uvmode=True)
    ob = buf.to_object(name + ".cord", [mat], coll, smooth=True, uv=True)
    return ob


def _superellipsoid(buf, cx, cy, z0, A, B, H, n_plan, e_side, nu=96, nv=24, crown=0.0, front_soil=None,
                    taper=None, plan_fn=None, mat=0):
    """A boxed cushion as a superellipsoid: plan superellipse (A, B, n_plan), vertical profile squareness e_side.
    crown: extra dome on the top. plan_fn(theta) -> (x, y) optional custom plan outline (unit). Poles at the top
    and bottom centres are closed with fans."""
    rings = []
    for j in range(1, nv):
        v = -math.pi / 2 + math.pi * j / nv
        cv, sv = math.cos(v), math.sin(v)
        rad = abs(cv) ** e_side
        hz = math.copysign(abs(sv) ** e_side, sv)
        ring = []
        for i in range(nu):
            th = TAU * i / nu
            if plan_fn:
                ux, uy = plan_fn(th)
            else:
                ux, uy = _se(th, 1.0, 1.0, n_plan)
            x = cx + A * ux * rad
            y = cy + B * uy * rad
            z = z0 + H * 0.5 * (1 + hz)
            if hz > 0:
                z += crown * (1 - (ux * rad) ** 2) * (1 - (uy * rad) ** 2) * hz
            soil = front_soil(x, y, z) if front_soil else 0.0
            ring.append(buf.add_v((x, y, z), soil=soil))
        rings.append(ring)
    for j in range(len(rings) - 1):
        r0, r1 = rings[j], rings[j + 1]
        for i in range(nu):
            i1 = (i + 1) % nu
            buf.add_f((r0[i], r0[i1], r1[i1], r1[i]), mat)
    bc = buf.add_v((cx, cy, z0), soil=0.0)
    tc = buf.add_v((cx, cy, z0 + H + crown), soil=0.0)
    for i in range(nu):
        i1 = (i + 1) % nu
        buf.add_f((rings[0][i1], rings[0][i], bc), mat)
        buf.add_f((rings[-1][i], rings[-1][i1], tc), mat)


def _cushions(p, coll, rng, name, rail, seat):
    fab = weave_fabric_material(p["color"])
    buf = MeshBuf()
    k = 1.0 + p["splay"] * (p["rail_z"] - p["seat_z"]) / p["rail_z"]
    A = p["half_w"] * k - p["seat_w"] * 0.5 - p["cushion_inset"]
    Bb = p["half_d"] * k - p["seat_w"] * 0.5 - p["cushion_inset"]
    # plan: back half follows the seat ring, front edge pushed forward past the ring (cushion overhang)
    front = p["cushion_front"]

    def plan(th):
        ux, uy = _se(th, 1.0, 1.0, p["n_plan"])
        if uy < 0:
            uy *= 1.0 + front / Bb
            ux *= 1.0 - 0.06 * (-uy)
        return ux, uy
    z0 = p["seat_z"] + p["seat_h"] * 0.5 - 0.004
    sag = p.get("_sag", 0.008)

    def soil(x, y, z):
        return max(0.0, min(1.0, (-(y - p["cy"]) / (Bb + front) - 0.55) * 2.6))
    _superellipsoid(buf, 0.0, p["cy"], z0, A, Bb, p["cushion_t"], p["n_plan"], 0.42, nu=112, nv=22,
                    crown=0.010 - sag, front_soil=soil, plan_fn=plan)
    seat_ob = buf.to_object(name + ".cushion", [fab], coll, smooth=True, subdiv=p["subdiv"])
    obs = [seat_ob]
    if p["pillow"]:
        obs.append(_pillow(p, coll, rng, name, z0 + p["cushion_t"]))
    return obs


def _pillow(p, coll, rng, name, z_seat):
    """Loose knife-edge back pillow: thick centre, thin seam edge, pinched corners, bent to the back's curve,
    leaning back against the lattice, sitting on the back of the seat cushion."""
    fab = weave_fabric_material(p["pillow_color"], name=f"m15_weave_pillow_{p['pillow_color']}")
    W, Hh, T = p["pillow_w"], p["pillow_h"], p["pillow_t"]
    lean = math.radians(p["pillow_lean"] + rng.uniform(-3, 3))
    yaw = math.radians(rng.uniform(-4, 4))
    nu, nv = 40, 30
    buf = MeshBuf()
    R = 0.62    # plan bend radius, follows the curved back

    def surf(u, v, side):
        # u, v in [-1, 1]; thickness profile with pinched corners
        f = (1 - abs(u) ** 2.6) ** 0.55 * (1 - abs(v) ** 2.6) ** 0.55
        corner = 1.0 - 0.18 * (abs(u) * abs(v)) ** 3
        th = T * 0.5 * f * corner
        # seam waviness
        x = u * W * 0.5 * (1 - 0.035 * abs(v) ** 4)
        z = v * Hh * 0.5 * (1 - 0.04 * abs(u) ** 4)
        y = side * th
        # wrinkle noise
        y += side * 0.004 * f * noise.noise(Vector((u * 2.2, v * 2.2, side * 3.0 + 7.0)))
        return Vector((x, y, z))
    grid = {}
    for side in (-1, 1):
        for i in range(nu + 1):
            for j in range(nv + 1):
                u = -1 + 2 * i / nu
                v = -1 + 2 * j / nv
                if side == 1 and (i in (0, nu) or j in (0, nv)):
                    grid[(1, i, j)] = grid[(-1, i, j)]
                    continue
                q = surf(u, v, side)
                grid[(side, i, j)] = buf.add_v(q, soil=0.0)
    for side in (-1, 1):
        for i in range(nu):
            for j in range(nv):
                a, b, c, d = grid[(side, i, j)], grid[(side, i + 1, j)], grid[(side, i + 1, j + 1)], grid[(side, i, j + 1)]
                buf.add_f((a, b, c, d) if side == -1 else (d, c, b, a))
    # bend + lean + place: pillow local y = thickness (front face = -y), lean back about x
    pos = []
    back_y = p["cy"] + p["half_d"] - p["rail_r"] - 0.018
    for q in buf.v:
        x, y, z = q
        # bend round the back: arc of radius R
        ang = x / R
        bx = R * math.sin(ang)
        by = y + R * (1 - math.cos(ang))
        # lean: rotate about x through the pillow bottom
        zz = z + Hh * 0.5
        ly = by * math.cos(lean) + zz * math.sin(lean)
        lz = -by * math.sin(lean) + zz * math.cos(lean)
        rx = bx * math.cos(yaw) - ly * math.sin(yaw)
        ry = bx * math.sin(yaw) + ly * math.cos(yaw)
        pos.append((rx, ry + back_y - T * 0.5 - Hh * math.sin(lean) * 0.55, lz + z_seat - 0.03))
    buf.v = pos
    return buf.to_object(name + ".pillow", [fab], coll, smooth=True, subdiv=p["subdiv"])


def rope_armchair(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=None, name="rope_armchair", **params):
    """Build one woven-cord lounge armchair. Front faces local -Y; origin on the floor under the seat centre.

    params: any key of CHAIR_DEFAULTS. Useful: color / pillow_color / cord_color (sRGB hex), pillow (bool),
    wrap_pitch and lace_k (the lacing pattern), weave_amp (over/under depth, in cord diameters), cord_sides
    (8 hero, 6 background), subdiv (cushions: 2 hero, 1 background).
    seed: per-chair variation (pillow lean/yaw, cushion sag, wood pieces). None = none.
    Returns the root Empty; children: .frame, .cord, .cushion, .pillow."""
    p = dict(CHAIR_DEFAULTS)
    p.update(params)
    rng = random.Random(seed if seed is not None else 0)
    p["_sag"] = 0.006 + (rng.uniform(0.0, 0.010) if seed is not None else 0.0)
    if seed is None:
        rng = random.Random(0)
    coll = collection or bpy.context.collection
    root = bpy.data.objects.new(name, None)
    root.empty_display_size = 0.4
    coll.objects.link(root)
    root["sfo_kind"] = "rope_armchair"
    frame, rail, seat = _frame(p, coll, rng, name)
    cord = _lattice(p, coll, rng, name, rail, seat)
    cush = _cushions(p, coll, rng, name, rail, seat)
    for ob in [frame, cord] + cush:
        ob.parent = root
    root.location = location
    root.rotation_euler = (0, 0, rotation_z)
    return root


# ======================================================================================================
# drum side table
# ======================================================================================================
DRUM_DEFAULTS = dict(
    radius=0.225,       # drum radius
    height=0.50,        # overall height (top surface)
    body_z=0.085,       # the drum body floats this high on its black base
    staves=22,          # vertical staves round the drum
    groove=0.0007,      # depth of the V joint between staves
    top_t=0.024,        # top thickness (solid lid with a round-over)
    top_round=0.006,
    reveal=0.004,       # shadow reveal between the lid and the staves
    leg_r=0.009,
    leg_inset=0.06,
    n_legs=4,
    plug=True,          # small turned plug in the centre of the top
)


def drum_table(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=None, name="drum_table", **params):
    """Round wood drum side table (IMG_4976 / 4975 / 4986): a coopered drum of vertical walnut staves with fine V
    joints, a solid lid with a round-over over a 4 mm shadow reveal, a dark recessed underside, and four short
    black steel legs on felt glides set in from the edge. Returns the root Empty; children: .body, .base."""
    p = dict(DRUM_DEFAULTS)
    p.update(params)
    rng = random.Random(seed if seed is not None else 0)
    coll = collection or bpy.context.collection
    root = bpy.data.objects.new(name, None)
    root.empty_display_size = 0.3
    coll.objects.link(root)
    root["sfo_kind"] = "drum_table"
    wood = wood_material("drum")
    blk = powder_black_material()
    felt = felt_material()
    R = p["radius"]
    z0 = p["body_z"]
    z1 = p["height"] - p["top_t"] - p["reveal"]
    buf = MeshBuf()
    nS = p["staves"]
    sub = 6               # columns per stave
    rows = 10
    g = p["groove"]
    # staves: each stave a slightly crowned facet; V groove at the edges
    for si in range(nS):
        piece = rng.random()
        a0 = TAU * si / nS
        a1 = TAU * (si + 1) / nS
        ids = []
        for r in range(rows + 1):
            z = z0 + (z1 - z0) * r / rows
            row = []
            for c in range(sub + 1):
                t = c / sub
                a = a0 + (a1 - a0) * t
                edge = min(t, 1 - t) * sub
                rr = R - (g if edge < 0.5 else 0.0) - 0.0004 * (1 - (2 * t - 1) ** 2) * 0
                # bottom & top edges eased 1.5 mm
                ez = min(z - z0, z1 - z)
                if ez < 0.0015:
                    rr -= (0.0015 - ez) * 0.8
                x, y = rr * math.cos(a), rr * math.sin(a)
                tang = (-math.sin(a), math.cos(a), 0.0)
                # grain: along = z, across = tangential, depth = radial (stave from its own board)
                row.append(buf.add_v((x, y, z), g=(z + piece * 3.0, R * (a - (a0 + a1) / 2), R - rr + 0.004 + piece * 0.01)))
            ids.append(row)
        for r in range(rows):
            for c in range(sub):
                buf.add_f((ids[r][c], ids[r][c + 1], ids[r + 1][c + 1], ids[r + 1][c]), 0, piece, 0.0, (0, 0, 1))
        _ = tang
    # underside: dark recessed panel; inner wall of the stave shell (15 mm thick) shows end grain
    nseg = 96
    ri = R - 0.016
    bot_o, bot_i = [], []
    for i in range(nseg):
        a = TAU * i / nseg
        bot_o.append(buf.add_v((R * math.cos(a), R * math.sin(a), z0), g=(R * a, 0, 0.002)))
        bot_i.append(buf.add_v((ri * math.cos(a), ri * math.sin(a), z0), g=(R * a, 0.016, 0.002)))
    for i in range(nseg):
        i1 = (i + 1) % nseg
        buf.add_f((bot_o[i1], bot_o[i], bot_i[i], bot_i[i1]), 0, 0.3, 1.0, (0, 0, 1))
    up_i = []
    zr = z0 + 0.03
    for i in range(nseg):
        a = TAU * i / nseg
        up_i.append(buf.add_v((ri * math.cos(a), ri * math.sin(a), zr), g=(R * a, 0.016, 0.03)))
    for i in range(nseg):
        i1 = (i + 1) % nseg
        buf.add_f((bot_i[i1], bot_i[i], up_i[i], up_i[i1]), 0, 0.3, 0.0, (0, 0, 1))
    c = buf.add_v((0, 0, zr), g=(0, 0, 0.03))
    for i in range(nseg):
        i1 = (i + 1) % nseg
        buf.add_f((up_i[i1], up_i[i], c), 0, 0.3, 0.0, (1, 0, 0))
    # reveal: a dark recessed neck between staves and lid
    neck_r = R - 0.008
    nk0, nk1 = [], []
    for i in range(nseg):
        a = TAU * i / nseg
        nk0.append(buf.add_v((neck_r * math.cos(a), neck_r * math.sin(a), z1 - 0.001), g=(R * a, 0, 0.01)))
        nk1.append(buf.add_v((neck_r * math.cos(a), neck_r * math.sin(a), z1 + p["reveal"] + 0.001), g=(R * a, 0, 0.01)))
    for i in range(nseg):
        i1 = (i + 1) % nseg
        buf.add_f((nk0[i], nk0[i1], nk1[i1], nk1[i]), 0, 0.7, 1.0, (0, 0, 1))
    # lid: lathed profile with round-over on top edge, small chamfer under; grain runs across (flat-sawn top)
    zt0 = z1 + p["reveal"]
    zt1 = p["height"]
    ro = p["top_round"]
    prof = [(R - 0.0015, zt0), (R, zt0 + 0.0015), (R, zt1 - ro)]
    for k in range(1, 6):
        a = (math.pi / 2) * k / 5
        prof.append((R - ro + ro * math.cos(a), zt1 - ro + ro * math.sin(a)))
    # flat top: enough rings that smooth shading never bends the flat field toward the round-over
    pr = 0.018 if p["plug"] else 0.006
    for rr_ in (R - ro - 0.0015, R - ro - 0.006, 0.75 * R, 0.5 * R, 0.25 * R):
        prof.append((rr_, zt1))
    if p["plug"]:
        prof += [(pr + 0.0012, zt1), (pr + 0.0012, zt1 - 0.0002), (pr, zt1 - 0.0007), (pr * 0.98, zt1 - 0.0007),
                 (pr * 0.5, zt1 - 0.0007)]
    else:
        prof.append((pr, zt1))
    zc = zt1 + (0.0 if not p["plug"] else -0.0007)
    lid_piece = rng.random()
    lathe = []
    for (r, z) in prof:
        ring = []
        for i in range(nseg):
            a = TAU * i / nseg
            x, y = r * math.cos(a), r * math.sin(a)
            ring.append(buf.add_v((x, y, z), g=(x + 0.3, y, zt1 - z + 0.006 + lid_piece * 0.01)))
        lathe.append(ring)
    for j in range(len(lathe) - 1):
        r0, r1 = lathe[j], lathe[j + 1]
        z_a = prof[j][1]
        is_edge = 1.0 if (prof[j][0] > R - 0.002 and prof[j + 1][0] > R - 0.002) else 0.0
        plug_face = 1.0 if (p["plug"] and prof[j][0] <= 0.02) else 0.0
        for i in range(nseg):
            i1 = (i + 1) % nseg
            buf.add_f((r0[i], r0[i1], r1[i1], r1[i]), 0, lid_piece if not plug_face else 0.9, 0.0, (1, 0, 0))
        _ = (z_a, is_edge)
    # close the lid centre (top) and the hidden underside with fans
    ctop = buf.add_v((0, 0, zc), g=(0.3, 0, 0.006 + lid_piece * 0.01))
    cbot = buf.add_v((0, 0, zt0), g=(0.3, 0, 0.03))
    for i in range(nseg):
        i1 = (i + 1) % nseg
        buf.add_f((lathe[-1][i], lathe[-1][i1], ctop), 0, 0.9 if p["plug"] else lid_piece, 0.0, (1, 0, 0))
        buf.add_f((lathe[0][i1], lathe[0][i], cbot), 0, lid_piece, 0.0, (1, 0, 0))
    # sharp by angle so the stave V joints and the lid edge stay crisp
    body = buf.to_object(name + ".body", [wood], coll, smooth=True, wood=True, sharp_angle=40.0)
    # base: four short black legs with felt glides, a black ring plate under the drum
    bb = MeshBuf()
    nl = p["n_legs"]
    ri_leg = R - p["leg_inset"]
    for k in range(nl):
        a = TAU * (k + 0.5) / nl
        bx, by = ri_leg * math.cos(a), ri_leg * math.sin(a)
        pts = [Vector((bx, by, 0.004 + (z0 - 0.004) * t / 6)) for t in range(7)]
        sweep(bb, pts, p["leg_r"], sides=16, cap0="flat", cap1="flat")
    plate = MeshBuf()
    _ = plate
    base = bb.to_object(name + ".base", [blk], coll, smooth=True)
    gl = MeshBuf()
    for k in range(nl):
        a = TAU * (k + 0.5) / nl
        bx, by = ri_leg * math.cos(a), ri_leg * math.sin(a)
        pts = [Vector((bx, by, 0.0)), Vector((bx, by, 0.004))]
        sweep(gl, pts, p["leg_r"] * 1.05, sides=16, cap0="flat", cap1="flat")
    glide = gl.to_object(name + ".glides", [felt], coll, smooth=True)
    # leg mounting plate: a black disc fixed to the recessed underside
    pl = MeshBuf()
    sweep(pl, [Vector((0, 0, z0 + 0.026)), Vector((0, 0, z0 + 0.030))], ri - 0.004, sides=64, cap0="flat",
          cap1="flat")
    plate_ob = pl.to_object(name + ".plate", [blk], coll, smooth=False)
    for ob in (body, base, glide, plate_ob):
        ob.parent = root
    root.location = location
    root.rotation_euler = (0, 0, rotation_z)
    return root


# ======================================================================================================
# arrangement
# ======================================================================================================
def fireplace_ring(center=(0, 0, 0), radius=1.55, angles_deg=(200, 240, 285, 330), drum_between=True,
                   collection=None, seed=1, jitter_deg=6.0, **chair_params):
    """The IMG_4976 arrangement: rope armchairs on an arc round a centre (the hanging fireplace), all facing it,
    with drum tables in the gaps between neighbours. Returns (chairs, drums)."""
    rng = random.Random(seed)
    cx, cy, cz = center
    chairs, drums = [], []
    for k, ad in enumerate(angles_deg):
        a = math.radians(ad)
        loc = (cx + radius * math.cos(a), cy + radius * math.sin(a), cz)
        rz = a - math.pi / 2 + math.radians(rng.uniform(-jitter_deg, jitter_deg))
        chairs.append(rope_armchair(loc, rz, collection, seed=seed * 100 + k, name=f"rope_armchair.{k}",
                                    **chair_params))
    if drum_between:
        for k in range(len(angles_deg) - 1):
            a = math.radians((angles_deg[k] + angles_deg[k + 1]) / 2)
            r2 = radius + 0.12
            drums.append(drum_table((cx + r2 * math.cos(a), cy + r2 * math.sin(a), cz), rng.uniform(0, TAU),
                                    collection, seed=seed * 10 + k, name=f"drum_table.{k}"))
    return chairs, drums
