"""SFO Club main room, brief M11: the olive-green swivel tub chair (IMG_4975, IMG_4986, IMG_4983).

One upholstered shell: a tall back that tapers (wide at the top, narrow at the base, as in the rear view of
IMG_4975) and runs down into the arms in one line, ending in a rounded nose just behind the front of the seat. A tight
T-cushion with self-welts sits on the upholstered deck. Under it is a black powder-coated 4-star swivel base on
nylon glides. Original design in the spirit of the real chair (no product is copied).

    import sys; sys.path.insert(0, ".../sfo_club/lib"); sys.path.insert(0, ".../contrib/m11-olive-tub-chair")
    import main_olive_tub_chair as OTC
    root = OTC.olive_tub_chair(location=(1.2, 6.0, 0), rotation_z=math.radians(30), collection=coll, seed=3)
    OTC.chair_group(center, radius, n, ...)      # chairs around a drum table, all facing the centre

The front faces local -Y. The origin is the floor point under the swivel column. Real metres, z up.

Geometry (all real, no normal-map tricks):
- shell: a loft of ~150 stations around the tub. Each station is a closed section running underside, then the outer
  face, a sewn seam groove, the rolled top, the inner face with a lumbar crown, and a fillet into the deck. It is a
  Catmull-Clark cage (render level 2), so the curves are true surfaces. The underside inside the wrap is a black
  cambric dust cover.
- cushion: a T-shaped cushion that follows the inner wall and wraps in front of the arm noses, with support loops,
  a crowned top with a seated dish, and real 3.5 mm welt cords top and bottom.
- small upholstery wrinkles: smooth noise on the inner wall where it meets the deck, and on the arm noses
  (amplitude about 1.5 mm, set by `wrinkle`).
- base: lathed hub, column, swivel housing and mounting plate with 4 pan-head screws; four tapered squircle-section
  legs with rounded tips; domed nylon glides.

Materials (prefix m11_; made once and shared):
- m11_boucle_<hex>: olive chenille-boucle, mapped by UV in metres. It has:
  - a real plain-weave height field (1.8 mm pitch);
  - boucle loops (Voronoi edge distance) and a fine fuzz;
  - a three-ply heather with sparse light flecks, and large-scale mottling;
  - per-panel nap shading, so the inside and outside panels differ by a few percent, as real cut panels do;
  - sheen;
  - a `soil` attribute that darkens and crushes the pile where hands, heads and legs rest (arm tops and noses,
    the cushion front, the top of the back).
- m11_cambric (dust cover), m11_powder_black (fine orange-peel powder coat), m11_nylon_glide, m11_zinc (screws).

Colour: the photos are lit by warm 3000 K light. Balanced against the white buffet wall in IMG_4986, the fabric reads
about sRGB (84, 81, 65). The default 74744a is that olive, nudged a little toward green, because the brief and the eye
call it olive.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

import materials as M
import lounge_v2 as L2

DEFAULT_COLOR = "6b7248"

# ======================================================================================================
# small node helper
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


def _mix_rgb(h, fac, a, b, blend="MIX"):
    nd = h.n("ShaderNodeMix", data_type="RGBA", blend_type=blend)
    for sock, v in ((nd.inputs[0], fac), (nd.inputs[6], a), (nd.inputs[7], b)):
        if isinstance(v, bpy.types.NodeSocket):
            h.link(v, sock)
        else:
            sock.default_value = v
    return nd.outputs[2]


def _hex_scale(hexcol, k, dh=(1.0, 1.0, 1.0)):
    c = M.srgb(hexcol)
    return (c[0] * k * dh[0], c[1] * k * dh[1], c[2] * k * dh[2], 1.0)


# ======================================================================================================
# materials
# ======================================================================================================
def boucle_material(color=DEFAULT_COLOR, pitch=0.0018):
    """Olive chenille-boucle upholstery. Needs a 'UVMap' in metres; reads point attributes 'soil' and 'panel'."""
    name = f"m11_boucle_{color}"
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m, h, out = _mat(name)
    uv = _uv(h)
    u, v, _ = _sep(h, uv)
    k = math.pi / pitch
    su = h.math("SINE", h.math("MULTIPLY", u, k))
    sv = h.math("SINE", h.math("MULTIPLY", v, k))
    wu = h.math("ABSOLUTE", su)                          # warp yarn cross-sections
    wv = h.math("ABSOLUTE", sv)                          # weft yarn cross-sections
    par = h.math("GREATER_THAN", h.math("MULTIPLY", su, sv), 0.0)   # which yarn floats on top
    weave = h.n("ShaderNodeMix", data_type="FLOAT")
    h.link(par, weave.inputs[0])
    h.link(h.math("MULTIPLY", wv, 0.8), weave.inputs[2])
    h.link(wu, weave.inputs[3])
    weave = weave.outputs[0]
    # boucle loops: Voronoi edge distance gives little rings of yarn
    vo = h.n("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
    vo.inputs["Scale"].default_value = 1.0 / 0.0022
    vo.inputs["Randomness"].default_value = 0.9
    h.link(uv, vo.inputs["Vector"])
    loops = h.math("SMOOTH_MIN", h.math("MULTIPLY", vo.outputs["Distance"], 3.0), 1.0, 0.3)
    loops = h.math("SUBTRACT", 1.0, loops)
    fz = h.n("ShaderNodeTexNoise")
    fz.inputs["Scale"].default_value = 2600.0
    fz.inputs["Detail"].default_value = 2.0
    h.link(uv, fz.inputs["Vector"])
    hgt = h.math("MULTIPLY_ADD", weave, 0.22, h.math("MULTIPLY_ADD", loops, 0.50, h.math("MULTIPLY", fz.outputs["Fac"], 0.30)))
    # heather: three plies + sparse light flecks + mottling
    ply = h.n("ShaderNodeTexNoise")
    ply.inputs["Scale"].default_value = 900.0
    ply.inputs["Detail"].default_value = 3.0
    h.link(uv, ply.inputs["Vector"])
    flk = h.n("ShaderNodeTexVoronoi", feature="F1")
    flk.inputs["Scale"].default_value = 420.0
    h.link(uv, flk.inputs["Vector"])
    fleck = h.math("LESS_THAN", flk.outputs["Distance"], 0.10)
    mot = h.n("ShaderNodeTexNoise")
    mot.inputs["Scale"].default_value = 6.0
    mot.inputs["Detail"].default_value = 4.0
    h.link(uv, mot.inputs["Vector"])
    c_main = _hex_scale(color, 1.0)
    c_dark = _hex_scale(color, 0.72, (0.95, 1.0, 0.9))
    c_lite = _hex_scale(color, 1.45, (1.06, 1.05, 0.88))
    ramp = h.n("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.38
    ramp.color_ramp.elements[0].color = c_dark
    ramp.color_ramp.elements[1].position = 0.62
    ramp.color_ramp.elements[1].color = c_main
    h.link(ply.outputs["Fac"], ramp.inputs[0])
    col = _mix_rgb(h, h.math("MULTIPLY", fleck, 0.55), ramp.outputs[0], c_lite)
    # self-shadowing in the weave grooves, mottling, panel nap, soil
    shade = h.math("MULTIPLY_ADD", hgt, 0.30, 0.78)
    shade = h.math("MULTIPLY_ADD", h.math("SUBTRACT", mot.outputs["Fac"], 0.5), 0.10, shade)
    panel = h.attr("panel")
    shade = h.math("MULTIPLY_ADD", panel, -0.05, shade)
    soil = h.attr("soil")
    shade = h.math("MULTIPLY_ADD", soil, -0.16, shade)
    mul = h.n("ShaderNodeVectorMath", operation="SCALE")
    h.link(col, mul.inputs[0])
    h.link(shade, mul.inputs["Scale"])
    col = mul.outputs[0]
    bump = h.n("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.0005
    bump.inputs["Strength"].default_value = 0.9
    h.link(hgt, bump.inputs["Height"])
    sheen = h.math("MULTIPLY_ADD", soil, -0.45, 0.85)
    rough = h.math("MULTIPLY_ADD", soil, -0.10, 0.93)
    b = L2._principled(h, Base_Color=col, Roughness=rough, Sheen_Weight=sheen, Sheen_Roughness=0.38,
                       Sheen_Tint=(0.95, 0.97, 0.85, 1.0), Specular_IOR_Level=0.35, Normal=bump.outputs["Normal"])
    h.link(b.outputs[0], out.inputs["Surface"])
    m.diffuse_color = c_main
    return m


def cambric_material():
    m = bpy.data.materials.get("m11_cambric")
    if m is not None:
        return m
    m, h, out = _mat("m11_cambric")
    nz = h.n("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 1800.0
    h.link(_uv(h), nz.inputs["Vector"])
    bump = h.n("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.0003
    h.link(nz.outputs["Fac"], bump.inputs["Height"])
    b = L2._principled(h, Base_Color=M.srgb("141414"), Roughness=0.8, Normal=bump.outputs["Normal"])
    h.link(b.outputs[0], out.inputs["Surface"])
    m.diffuse_color = M.srgb("141414")
    return m


def powder_black_material():
    """Satin black powder coat: fine orange peel (geometric-scale bump), faint metallic-free gloss, edge wear none."""
    m = bpy.data.materials.get("m11_powder_black")
    if m is not None:
        return m
    m, h, out = _mat("m11_powder_black")
    tc = h.n("ShaderNodeTexCoord")
    pe = h.n("ShaderNodeTexVoronoi", feature="SMOOTH_F1")
    pe.inputs["Scale"].default_value = 900.0
    h.link(tc.outputs["Object"], pe.inputs["Vector"])
    fn = h.n("ShaderNodeTexNoise")
    fn.inputs["Scale"].default_value = 30.0
    h.link(tc.outputs["Object"], fn.inputs["Vector"])
    bump = h.n("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.00006
    h.link(pe.outputs["Distance"], bump.inputs["Height"])
    rough = h.math("MULTIPLY_ADD", fn.outputs["Fac"], 0.10, 0.27)
    b = L2._principled(h, Base_Color=M.srgb("101011"), Roughness=rough, Coat_Weight=0.25, Coat_Roughness=0.3,
                       Normal=bump.outputs["Normal"])
    h.link(b.outputs[0], out.inputs["Surface"])
    m.diffuse_color = M.srgb("101011")
    return m


def _simple(name, hexcol, rough, metallic=0.0):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m, h, out = _mat(name)
    b = L2._principled(h, Base_Color=M.srgb(hexcol), Roughness=rough, Metallic=metallic)
    h.link(b.outputs[0], out.inputs["Surface"])
    m.diffuse_color = M.srgb(hexcol)
    return m


# ======================================================================================================
# geometry helpers
# ======================================================================================================
def _smoothstep(e0, e1, x):
    t = min(1.0, max(0.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def _new_obj(name, bm, mats, coll, subdiv=0, smooth=True):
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
        sd.levels = 1
        sd.render_levels = subdiv
        sd.uv_smooth = "PRESERVE_BOUNDARIES"
    return ob


def _lathe(bm, prof, seg=48, c=(0, 0, 0), mi=0, cap_bottom=True, cap_top=True):
    """Revolve a (r, z) profile, listed bottom to top, about the z axis through c."""
    c = Vector(c)
    rings = []
    for r, z in prof:
        rings.append([bm.verts.new(c + Vector((r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg), z)))
                      for k in range(seg)])
    for a, b in zip(rings, rings[1:]):
        for k in range(seg):
            k2 = (k + 1) % seg
            bm.faces.new((a[k], a[k2], b[k2], b[k])).material_index = mi
    if cap_bottom:
        bm.faces.new(rings[0][::-1]).material_index = mi
    if cap_top:
        bm.faces.new(rings[-1]).material_index = mi
    return rings


def _resample_closed(pts, n):
    pts = [Vector(p) for p in pts]
    seglen = [(pts[(i + 1) % len(pts)] - pts[i]).length for i in range(len(pts))]
    L = sum(seglen)
    out, i, acc = [], 0, 0.0
    for k in range(n):
        s = L * k / n
        while acc + seglen[i] < s:
            acc += seglen[i]
            i += 1
        t = (s - acc) / max(1e-9, seglen[i])
        out.append(pts[i].lerp(pts[(i + 1) % len(pts)], t))
    return out


def _chaikin_closed(pts, it=2):
    for _ in range(it):
        new = []
        for i in range(len(pts)):
            a, b = Vector(pts[i]), Vector(pts[(i + 1) % len(pts)])
            new += [a.lerp(b, 0.25), a.lerp(b, 0.75)]
        pts = new
    return pts


def _offset_closed(pts, d):
    """Offset a closed CCW 2-D polygon outward by d (negative = inward)."""
    n = len(pts)
    out = []
    for i in range(n):
        a, b = pts[i - 1], pts[(i + 1) % n]
        t = (b - a).normalized()
        nrm = Vector((t.y, -t.x))      # outward for CCW
        out.append(pts[i] + nrm * d)
    return out


# ======================================================================================================
# the shell
# ======================================================================================================
class _Shape:
    """Analytic plan/section of the tub. psi = angle around the tub, 0 = straight back (+Y), +-180 = front."""

    def __init__(self, p):
        self.p = p

    def unit(self, psi):
        p = self.p
        f = (1 - math.cos(psi)) / 2
        n = p["n_back"] + (p["n_front"] - p["n_back"]) * f ** 1.5
        s, c = math.sin(psi), math.cos(psi)
        return (math.copysign(abs(s) ** (2 / n), s), math.copysign(abs(c) ** (2 / n), c))

    def half_width(self, z):
        p = self.p
        t = min(1.0, max(0.0, (z - p["zb"]) / (p["back_h"] - p["zb"])))
        return p["a0"] + (p["a1"] - p["a0"]) * t ** 1.25

    def outer(self, psi, z):
        p = self.p
        ux, uy = self.unit(psi)
        x = self.half_width(z) * ux
        if uy > 0:
            y = uy * (p["b_back"] + p["recline"] * max(0.0, z - p["zb"]))
        else:
            y = uy * p["b_front"]
        return Vector((x, y + p["y_off"]))

    def normal(self, psi, z):
        e = 1e-3
        t = self.outer(psi + e, z) - self.outer(psi - e, z)
        return Vector((-t.y, t.x)).normalized()      # outward (psi runs clockwise seen from above)

    def top(self, psi):
        p = self.p
        a = abs(math.degrees(psi))
        ae, dr = p["arm_end"], p["nose"]
        if a <= p["back_flat"]:
            return p["back_h"]
        if a <= 100.0:
            return p["back_h"] + (p["arm_h"] - p["back_h"]) * _smoothstep(p["back_flat"], 100.0, a)
        if a <= ae:
            t = (a - 100.0) / (ae - 100.0)
            return p["arm_h"] + (p["arm_front_h"] - p["arm_h"]) * (t ** 1.3)
        apron = p["deck"] + 0.03
        if a <= ae + dr:
            t = (a - ae) / dr
            return p["arm_front_h"] + (apron - p["arm_front_h"]) * (0.5 - 0.5 * math.cos(math.pi * t))
        return apron

    def thick(self, z, h):
        p = self.p
        t = min(1.0, max(0.0, (z - p["deck"]) / max(1e-6, h - p["deck"])))
        return p["t_deck"] + (p["t_top"] - p["t_deck"]) * t


def _stations(p):
    ae, dr = p["arm_end"], p["nose"]
    out, a = [], -180.0
    while a < 180.0 - 1e-6:
        out.append(a)
        aa = abs(a)
        dense = (ae - 10 <= aa <= ae + dr + 8) or (p["back_flat"] - 6 <= aa <= p["back_flat"] + 14)
        a += 1.25 if dense else 3.0
    return [math.radians(x) for x in out]


def _shell(p, coll, fab, cam, rng, name):
    S = _Shape(p)
    st = _stations(p)
    zb, deck = p["zb"], p["deck"]
    nseed = rng.random() * 100
    bm = bmesh.new()
    soil_l = bm.verts.layers.float.new("soil")
    pan_l = bm.verts.layers.float.new("panel")
    cols = []
    # per-station section, listed underside-centre side -> deck-centre side
    for psi in st:
        h = S.top(psi)
        a = abs(math.degrees(psi))
        span = h - zb
        o1 = min(zb + 0.10, max(zb + 0.065, zb + 0.35 * span))
        o3 = max(h - min(0.045, 0.3 * span), o1 + 0.006)
        o2 = 0.5 * (o1 + o3)
        sz = max(h - min(0.022, 0.15 * span), o3 + 0.004)
        # (kind, z, inward-distance or fraction, panel, mat)
        sec = [("frac", zb, 0.35, 0, 1), ("frac", zb, 0.70, 0, 1), ("frac", zb, 0.90, 0, 0),
               ("wall", zb + 0.014, 0.030, 0, 0), ("wall", zb + 0.055, 0.008, 0, 0),
               ("wall", o1, 0.0, 0, 0), ("wall", o2, 0.0, 0, 0), ("wall", o3, 0.0, 0, 0),
               ("wall", sz, 0.005, 0.5, 0), ("wall", h - 0.006, 0.016, 1, 0), ("mid", h + 0.003, 0.5, 1, 0),
               ("inn", h - 0.006, -0.014, 1, 0)]
        ispan = h - deck
        for f in (0.22, 0.48, 0.74, 0.93):
            sec.append(("inn", deck + ispan * (1 - f) * 0.92 + 0.004, 0.0, 1, 0))
        sec += [("fil", deck + 0.003, 0.022, 1, 0), ("dfrac", deck, 0.72, 1, 0), ("dfrac", deck, 0.40, 1, 0)]
        col = []
        for kind, z, d, pan, mi in sec:
            n2 = S.normal(psi, z)
            if kind == "frac":
                q = S.outer(psi, zb)
                q = Vector((q.x * d, (q.y - p["y_off"]) * d + p["y_off"]))
            elif kind == "wall":
                q = S.outer(psi, z) - n2 * d
            elif kind == "mid":
                q = S.outer(psi, z) - n2 * S.thick(z, h) * d
            elif kind in ("inn", "fil"):
                t = S.thick(z, h)
                # lumbar crown on the inside back
                t += p["lumbar"] * math.exp(-((z - (deck + 0.18)) / 0.09) ** 2) * max(0.0, math.cos(psi)) ** 2
                q = S.outer(psi, z) - n2 * (t + d)
            else:  # dfrac: deck toward the centre
                zi = deck + 0.003
                qi = S.outer(psi, zi) - n2 * (S.thick(zi, h) + 0.022)
                q = Vector((qi.x * d, (qi.y - p["y_off"]) * d + p["y_off"]))
            dz = 0.0
            # upholstery wrinkles where the inside wall meets the deck, and on the arm noses
            if kind in ("inn", "fil") and z < deck + 0.16:
                w = noise.noise(Vector((psi * 9.0, z * 30.0, nseed))) * p["wrinkle"]
                q = q - n2 * w
            if p["arm_end"] - 6 < a < p["arm_end"] + p["nose"] and kind in ("wall", "mid"):
                q = q + n2 * noise.noise(Vector((psi * 14.0, z * 40.0, nseed + 7))) * p["wrinkle"] * 0.6
            v = bm.verts.new((q.x, q.y, z + dz))
            # soil: arm tops toward the nose, the nose, the top of the back
            s = 0.0
            if kind in ("wall", "mid", "inn") and z > h - 0.06:
                if 95 < a < p["arm_end"] + p["nose"]:
                    s = 0.55 * _smoothstep(95, p["arm_end"], a)
                if a < 30:
                    s = max(s, 0.35 * (1 - a / 30))
            if p["arm_end"] - 4 < a < p["arm_end"] + p["nose"] + 2 and z > deck:
                s = max(s, 0.7)
            v[soil_l] = s * p["soil"]
            v[pan_l] = pan
            col.append((v, mi))
        cols.append(col)
    pb = bm.verts.new((0, p["y_off"], zb))
    pt = bm.verts.new((0, p["y_off"], deck))
    pb[pan_l] = 0
    pt[pan_l] = 1
    for v in (pb, pt):
        v[soil_l] = 0.0
    N = len(cols)
    faces = []
    for i in range(N):
        A, B = cols[i], cols[(i + 1) % N]
        for j in range(len(A) - 1):
            f = bm.faces.new((A[j][0], A[j + 1][0], B[j + 1][0], B[j][0]))
            f.material_index = 1 if (A[j][1] == 1 or A[j + 1][1] == 1) and j < 2 else 0
            faces.append((f, i, j))
        bm.faces.new((pb, A[0][0], B[0][0])).material_index = 1
        bm.faces.new((pt, B[-1][0], A[-1][0])).material_index = 0
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # UVs in metres: u = arc length around the tub (per section row), v = arc length down the section
    uvl = bm.loops.layers.uv.new("UVMap")
    nrow = len(cols[0])
    U = [[0.0] * nrow for _ in range(N + 1)]
    for j in range(nrow):
        for i in range(1, N + 1):
            U[i][j] = U[i - 1][j] + (cols[i % N][j][0].co - cols[i - 1][j][0].co).length
    V = []
    for i in range(N):
        acc, row = 0.0, [0.0]
        for j in range(1, nrow):
            acc += (cols[i][j][0].co - cols[i][j - 1][0].co).length
            row.append(acc)
        V.append(row)
    for f, i, j in faces:
        i2 = i + 1
        lut = {cols[i][j][0]: (U[i][j], V[i][j]), cols[i][j + 1][0]: (U[i][j + 1], V[i][j + 1]),
               cols[i2 % N][j + 1][0]: (U[i2][j + 1], V[i2 % N][j + 1]), cols[i2 % N][j][0]: (U[i2][j], V[i2 % N][j])}
        for lp in f.loops:
            lp[uvl].uv = lut[lp.vert]
    for f in bm.faces:
        if len(f.verts) == 3:
            for lp in f.loops:
                lp[uvl].uv = (lp.vert.co.x, lp.vert.co.y)
    return _new_obj(name + ".shell", bm, [fab, cam], coll, subdiv=p["subdiv"])


# ======================================================================================================
# the seat cushion
# ======================================================================================================
def _cushion(p, coll, fab, rng, name):
    """T-cushion: the top and bottom are Coons-patch grids bounded by the outline; the boxing band is a ring
    stack with support loops at the welts, so subdivision keeps a crisp tailored edge."""
    S = _Shape(p)
    deck = p["deck"]
    zc = deck + 0.045
    ae = p["arm_end"]
    nu, nv = p["cush_nu"], p["cush_nv"]
    # boundary along the inner wall, from where the left arm nose meets the apron, over the back, to the right one:
    # the cushion fills the whole well, so the noses never poke through it
    ps_end = ae + p["nose"] - 1.0
    ang = [-ps_end + k * 2 * ps_end / 160 for k in range(161)]
    back = []
    for a_ in ang:
        psi = math.radians(a_)
        h = S.top(psi)
        q = S.outer(psi, zc) - S.normal(psi, zc) * (S.thick(zc, h) + 0.002)
        back.append(q)
    front_y = p["y_off"] - p["b_front"] - p["cushion_proud"]

    def resample_open(pts, n):
        pts = [Vector(q) for q in pts]
        acc = [0.0]
        for a, b in zip(pts, pts[1:]):
            acc.append(acc[-1] + (b - a).length)
        out, i = [], 0
        for k in range(n + 1):
            s = acc[-1] * k / n
            while i < len(pts) - 2 and acc[i + 1] < s:
                i += 1
            t = (s - acc[i]) / max(1e-9, acc[i + 1] - acc[i])
            out.append(pts[i].lerp(pts[i + 1], min(1.0, t)))
        return out

    def bez(a, c, b, n=40):
        return [a * (1 - t) ** 2 + c * 2 * t * (1 - t) + b * t * t for t in (k / n for k in range(n + 1))]

    # patch corners: the two front corners and two points on the wall at +-psi_c, so that no corner of the grid
    # falls on a smooth stretch of the outline
    psi_c = p["cush_corner_deg"]
    kc0 = min(range(len(ang)), key=lambda k: abs(ang[k] + psi_c))
    kc1 = min(range(len(ang)), key=lambda k: abs(ang[k] - psi_c))
    lend, rend = back[0], back[-1]
    cl = Vector((lend.x - 0.004, front_y))
    cr = Vector((rend.x + 0.004, front_y))
    B = resample_open(back[kc0:kc1 + 1], nu)                       # u: left -> right
    F = resample_open([cl.lerp(cr, k / 40) - Vector((0, 0.005 * (1 - (2 * k / 40 - 1) ** 2))) for k in range(41)], nu)
    # sides (v: front -> back): front corner -> end of the wall -> along the wall
    L = resample_open([cl] + back[:kc0 + 1], nv)
    R = resample_open([cr] + back[kc1:][::-1], nv)

    def plen(pts):
        return sum((b - a).length for a, b in zip(pts, pts[1:]))
    lb = (cl - lend).length
    p["_nose_frac"] = lb / (lb + plen(back[:kc0 + 1]))

    def coons(u, v, Fc, Bc, Lc, Rc):
        i, j = u, v
        uu, vv = i / nu, j / nv
        c00, c10, c01, c11 = Fc[0], Fc[-1], Bc[0], Bc[-1]
        return ((1 - vv) * Fc[i] + vv * Bc[i] + (1 - uu) * Lc[j] + uu * Rc[j]
                - ((1 - uu) * (1 - vv) * c00 + uu * (1 - vv) * c10 + (1 - uu) * vv * c01 + uu * vv * c11))

    # boundary loop (CCW from above): front L->R, right side front->back, back R->L, left side back->front
    loop_ij = [(i, 0) for i in range(nu + 1)] + [(nu, j) for j in range(1, nv + 1)] + \
              [(i, nv) for i in range(nu - 1, -1, -1)] + [(0, j) for j in range(nv - 1, 0, -1)]
    outline = []
    for i, j in loop_ij:
        if j == 0:
            outline.append(F[i])
        elif j == nv:
            outline.append(B[i])
        elif i == 0:
            outline.append(L[j])
        else:
            outline.append(R[j])
    n = len(outline)
    z0 = deck + 0.002
    z1 = p["seat_h"] - p["crown"]
    crown, sag = p["crown"], p["sag"]
    seat_c = Vector((0, p["y_off"] - 0.03))

    def dish(q):
        return -sag * math.exp(-((q - seat_c).length / 0.17) ** 2)

    bm = bmesh.new()
    soil_l = bm.verts.layers.float.new("soil")
    pan_l = bm.verts.layers.float.new("panel")

    def soil_at(q, k=1.0):
        return p["soil"] * 0.6 * k * _smoothstep(front_y + 0.12, front_y + 0.01, q.y)

    band_spec = [(-0.012, z0 + 0.0015), (0.0, z0 + 0.012), (0.004, 0.5 * (z0 + z1)), (0.0, z1 - 0.012),
                 (-0.012, z1 - 0.0012)]
    zj = [noise.noise(Vector((k * 0.31, 3.3, rng.random() * 50))) * 0.0015 for k in range(n)]
    rings = []
    for d, z in band_spec:
        ring = []
        for k, q in enumerate(_offset_closed(outline, d)):
            zz = z + (zj[k] if 0 < len(rings) < 4 else 0.0) + (dish(q) if z > z0 + 0.03 else 0.0)
            v = bm.verts.new((q.x, q.y, zz))
            v[soil_l] = soil_at(q, 1.0 if z > z0 + 0.03 else 0.3)
            v[pan_l] = 1.0 if z > z0 + 0.03 else 0.0
            ring.append(v)
        rings.append(ring)

    def grid(inset, ztop, is_top):
        lp = _offset_closed(outline, -inset)
        Fi = [lp[k] for k in range(nu + 1)]
        Ri = [lp[nu]] + [lp[nu + j] for j in range(1, nv + 1)]
        Bi = [lp[nu + nv + (nu - i)] if i < nu else lp[nu + nv] for i in range(nu + 1)]
        Li = [lp[0]] + [lp[(2 * nu + 2 * nv - j) % n] for j in range(1, nv)] + [lp[nu + nv + nu]]
        g = {}
        for i in range(nu + 1):
            for j in range(nv + 1):
                q = coons(i, j, Fi, Bi, Li, Ri)
                if is_top:
                    uu, vv = i / nu, j / nv
                    edge = min(uu, 1 - uu, vv, 1 - vv) * 2
                    zz = ztop + crown * (0.45 + 0.55 * math.sin(min(1.0, edge * 1.6) * math.pi / 2)) + dish(q)
                else:
                    zz = ztop
                v = bm.verts.new((q.x, q.y, zz))
                v[pan_l] = 1.0 if is_top else 0.0
                if is_top:
                    v[soil_l] = soil_at(q)
                g[i, j] = v
        return g

    gt = grid(0.04, z1, True)
    gb = grid(0.04, z0, False)
    for g, flip in ((gt, False), (gb, True)):
        for i in range(nu):
            for j in range(nv):
                vs = (g[i, j], g[i + 1, j], g[i + 1, j + 1], g[i, j + 1])
                bm.faces.new(vs[::-1] if flip else vs)
    seq = [[gb[ij] for ij in loop_ij]] + rings + [[gt[ij] for ij in loop_ij]]
    for A, Bq in zip(seq, seq[1:]):
        for k in range(n):
            bm.faces.new((A[k], A[(k + 1) % n], Bq[(k + 1) % n], Bq[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uvl = bm.loops.layers.uv.new("UVMap")
    arc = [0.0]
    for k in range(1, n + 1):
        arc.append(arc[-1] + (outline[k % n] - outline[k - 1]).length)
    idx = {}
    for ring in seq:
        for k, v in enumerate(ring):
            idx.setdefault(v, k)
    for f in bm.faces:
        side = abs(f.normal.z) < 0.6 and all(v in idx for v in f.verts)
        ks = [idx.get(v, 0) for v in f.verts]
        wrap = side and (max(ks) - min(ks) > n // 2)
        for lp in f.loops:
            if side:
                k = idx[lp.vert]
                s = arc[n] + arc[k] if (wrap and k < n // 2) else arc[k]
                lp[uvl].uv = (s, lp.vert.co.z)
            else:
                lp[uvl].uv = (lp.vert.co.x, lp.vert.co.y)
    ob = _new_obj(name + ".cushion", bm, [fab], coll, subdiv=p["subdiv"])
    # welt cords (self-welt in the same cloth) on the free edges: front and sides up to the arm noses
    wbm = bmesh.new()
    # free edges: the front and each side up to just past the arm nose (the rest is pressed against the wall)
    jn = max(1, int(round(nv * p["_nose_frac"])))
    run = list(range(n - jn, n)) + list(range(0, nu + jn + 1))
    for d, z in ((0.0028, z1 - 0.012), (0.0028, z0 + 0.012)):
        ring = _offset_closed(outline, d)
        pts = [Vector((ring[k].x, ring[k].y, z + (dish(ring[k]) if z > z0 + 0.03 else 0.0))) for k in run]
        wr = p["welt_r"]
        L2._tube(wbm, pts, lambda t: wr * max(0.15, min(1.0, t / 0.025, (1 - t) / 0.025)), seg=8, cap=True)
    wuv = wbm.loops.layers.uv.new("UVMap")
    for f in wbm.faces:
        for lp in f.loops:
            c = lp.vert.co
            lp[wuv].uv = (c.x + c.y, c.z * 3)
    wo = _new_obj(name + ".welt", wbm, [fab], coll, subdiv=0)
    return ob, wo


# ======================================================================================================
# the base
# ======================================================================================================
def _base(p, coll, rng, name):
    pc = powder_black_material()
    ny = _simple("m11_nylon_glide", "1a1a1a", 0.45)
    zn = _simple("m11_zinc", "8a8c8e", 0.3, metallic=1.0)
    zb = p["zb"]
    yo = p["y_off"]
    bm = bmesh.new()
    hub_z = p["hub_z"]
    # hub + column + swivel housing (one lathe)
    prof = [(0.0, hub_z - 0.03), (0.040, hub_z - 0.03), (0.047, hub_z - 0.026), (0.050, hub_z - 0.018),
            (0.050, hub_z + 0.012), (0.046, hub_z + 0.02), (0.030, hub_z + 0.026), (0.0255, hub_z + 0.032),
            (0.0255, zb - 0.040), (0.030, zb - 0.036), (0.066, zb - 0.030), (0.072, zb - 0.026),
            (0.072, zb - 0.016), (0.066, zb - 0.012), (0.0, zb - 0.012)]
    _lathe(bm, prof, seg=48, c=(0, 0, 0), cap_top=False)
    # 4 legs: tapered squircle sections, rounded tips
    R, tipz = p["leg_r"], 0.040
    for k in range(4):
        a = math.radians(45 + 90 * k)
        d2 = Vector((math.cos(a), math.sin(a)))
        p0 = Vector((d2.x * 0.03, d2.y * 0.03, hub_z - 0.004))
        p1 = Vector((d2.x * R, d2.y * R, tipz))
        dr = (p1 - p0).normalized()
        side = dr.cross(Vector((0, 0, 1))).normalized()
        up = side.cross(dr).normalized()
        secs = []
        ns = 14
        for i in range(ns + 1):
            t = i / ns
            c = p0.lerp(p1, t)
            w = 0.046 - 0.016 * t
            hh = 0.034 - 0.014 * t
            secs.append((c, w, hh, 1.0))
        # rounded tip
        for t2, sc in ((0.008, 0.88), (0.014, 0.62), (0.017, 0.30)):
            c = p1 + dr * t2
            secs.append((c, 0.030, 0.020, sc))
        rings = []
        m = 20
        for c, w, hh, sc in secs:
            ring = []
            for j in range(m):
                th = 2 * math.pi * j / m
                cx, cy = math.cos(th), math.sin(th)
                ex = math.copysign(abs(cx) ** 0.5, cx) * w / 2 * sc
                ey = math.copysign(abs(cy) ** 0.5, cy) * hh / 2 * sc
                if ey > 0:
                    ey *= 1.0 + 0.12 * (1 - abs(cx))       # slightly crowned top
                ring.append(bm.verts.new(c + side * ex + up * ey))
            rings.append(ring)
        for A, B in zip(rings, rings[1:]):
            for j in range(m):
                bm.faces.new((A[j], A[(j + 1) % m], B[(j + 1) % m], B[j]))
        bm.faces.new(rings[0][::-1])
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    base = _new_obj(name + ".base", bm, [pc], coll)
    base.data.set_sharp_from_angle(angle=math.radians(50))
    # glides + mounting plate + screws
    gbm = bmesh.new()
    for k in range(4):
        a = math.radians(45 + 90 * k)
        c = (R * math.cos(a), R * math.sin(a), 0.0)
        _lathe(gbm, [(0.0, 0.0), (0.0165, 0.0), (0.0195, 0.002), (0.0205, 0.006), (0.0195, 0.011),
                     (0.015, 0.015), (0.008, 0.017), (0.008, 0.030), (0.0, 0.030)], seg=32, c=c, mi=0,
               cap_bottom=False, cap_top=False)
    plate = bmesh.new()
    pts = []
    s, rr = 0.105, 0.025
    for q in range(4):
        cx, cy = (s - rr) * (1 if q in (0, 3) else -1), (s - rr) * (1 if q in (0, 1) else -1)
        a0 = math.pi / 2 * q
        for j in range(7):
            a = a0 + math.pi / 2 * j / 6
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    zz0, zz1 = zb - 0.007, zb - 0.0008
    lo = [gbm.verts.new((x, y, zz0)) for x, y in pts]
    hi = [gbm.verts.new((x, y, zz1)) for x, y in pts]
    n = len(pts)
    for j in range(n):
        f = gbm.faces.new((lo[j], lo[(j + 1) % n], hi[(j + 1) % n], hi[j]))
        f.material_index = 1
    gbm.faces.new(lo[::-1]).material_index = 1
    gbm.faces.new(hi).material_index = 1
    plate.free()
    for sx in (-1, 1):
        for sy in (-1, 1):
            _lathe(gbm, [(0.0, zz0 - 0.0035), (0.0035, zz0 - 0.0033), (0.0058, zz0 - 0.0022), (0.0065, zz0)],
                   seg=16, c=(sx * 0.08, sy * 0.08, 0), mi=2, cap_bottom=False, cap_top=False)
    bmesh.ops.remove_doubles(gbm, verts=gbm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(gbm, faces=gbm.faces)
    hw = _new_obj(name + ".glides", gbm, [ny, pc, zn], coll)
    hw.data.set_sharp_from_angle(angle=math.radians(45))
    for ob in (base, hw):
        ob.location.y = yo
    return base, hw


# ======================================================================================================
# public builders
# ======================================================================================================
DEFAULTS = dict(
    color=DEFAULT_COLOR,
    seat_h=0.445,          # top of the cushion at its crown
    back_h=0.88,           # top of the back
    arm_h=0.665,           # arm top where it leaves the back
    arm_front_h=0.605,     # arm top just before the nose
    zb=0.275,              # underside of the shell
    deck=0.335,            # upholstered deck under the cushion
    a0=0.280,              # half width of the shell at the underside
    a1=0.390,              # half width at the top of the back
    b_back=0.300,          # half depth (back) at the underside
    b_front=0.315,         # half depth (front)
    recline=0.10,          # back lean, metres per metre of height
    y_off=0.0,
    n_back=2.35, n_front=6.0,
    back_flat=32.0, arm_end=138.0, nose=14.0,
    t_top=0.062, t_deck=0.045, lumbar=0.018,
    crown=0.012, sag=0.006, cushion_proud=0.004, welt_r=0.0035, cush_nu=20, cush_nv=18, cush_corner_deg=58.0,
    leg_r=0.365, hub_z=0.115,
    swivel=0.0, wrinkle=0.0016, soil=0.5, subdiv=2,
)


def olive_tub_chair(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=None, name="olive_tub_chair", **params):
    """Build one chair. Returns the root Empty (children: upper part on a swivel Empty, and the base).

    params (all optional, metres / radians): any key of DEFAULTS. Useful ones:
      color      hex sRGB of the cloth (default 74744a, olive)
      swivel     rotation of the seat about the column, radians (the base stays put)
      back_h, arm_h, arm_front_h, seat_h, a1 (half width at the top), recline
      soil       0..1 how much the pile is crushed/darkened where people touch it
      wrinkle    upholstery wrinkle amplitude in metres
      sag        seated dish in the cushion, metres
      subdiv     render subdivision level of the upholstery (2 = hero, 1 = background)
    seed: per-chair variation (swivel jitter, cushion sag, soil, wrinkles, tiny size differences). None = none.
    """
    p = dict(DEFAULTS)
    p.update(params)
    rng = random.Random(seed if seed is not None else 0)
    if seed is not None:
        p["swivel"] += math.radians(rng.uniform(-6, 6))
        p["sag"] *= rng.uniform(0.6, 1.8)
        p["soil"] *= rng.uniform(0.6, 1.3)
        p["wrinkle"] *= rng.uniform(0.7, 1.4)
        p["seat_h"] += rng.uniform(-0.004, 0.004)
    coll = collection or bpy.context.collection
    fab = boucle_material(p["color"])
    cam = cambric_material()
    root = bpy.data.objects.new(name, None)
    root.empty_display_size = 0.4
    coll.objects.link(root)
    root["sfo_kind"] = "olive_tub_chair"
    upper = bpy.data.objects.new(name + ".swivel", None)
    upper.empty_display_size = 0.2
    coll.objects.link(upper)
    shell = _shell(p, coll, fab, cam, rng, name)
    cush, welt = _cushion(p, coll, fab, rng, name)
    base, hw = _base(p, coll, rng, name)
    for ob in (shell, cush, welt):
        ob.parent = upper
    upper.parent = root
    upper.rotation_euler = (0, 0, p["swivel"])
    base.parent = root
    hw.parent = root
    root.location = location
    root.rotation_euler = (0, 0, rotation_z)
    return root


def chair_group(center=(0, 0, 0), radius=1.05, n=4, start_angle=0.0, collection=None, seed=1, jitter=0.12, **params):
    """n chairs on a circle around `center`, each facing the centre (like the drum-table groups in IMG_4975).
    jitter: random extra yaw (radians) so the group looks used. Returns the list of roots."""
    rng = random.Random(seed)
    out = []
    for k in range(n):
        a = start_angle + 2 * math.pi * k / n
        loc = (center[0] + radius * math.cos(a), center[1] + radius * math.sin(a), center[2])
        # front is local -Y: to face the centre, local -Y must point along -(cos a, sin a)
        rz = a - math.pi / 2 + rng.uniform(-jitter, jitter)
        out.append(olive_tub_chair(loc, rz, collection, seed=seed * 100 + k, name=f"olive_tub_chair.{k}", **params))
    return out
