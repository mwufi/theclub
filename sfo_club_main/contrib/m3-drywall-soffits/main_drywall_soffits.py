"""SFO Club main room - M3 drywall-soffits: everything overhead that is not the star ovals (M1) or the coffers (M2).

    import sys; sys.path[:0] = [".../sfo_club_main/contrib/m3-drywall-soffits", ".../sfo_club/lib",
                                ".../sfo_club/contrib-q/q2-lighting-physics"]
    import main_drywall_soffits as DS
    DS.install()                                    # whole main room at the M0 plan positions (lights on)
    DS.oval_cove(location=(9.3, 2.2, 0))            # the fireplace oval cove alone
    DS.mural_soffit(location=(-21.0, 6.0, 0))       # dark venetian-plaster soffit over the mural banquette
    DS.buffet_bulkhead()                            # wood-faced curved bulkhead over the buffet (plan coords)
    DS.flat_ceiling(outline, holes)                 # white painted ceiling with real openings
    DS.round_speaker / slot_diffuser / smoke_detector / sprinkler / downlight / exit_sign (location, rotation_z)

Every builder takes (location, rotation_z, collection, seed, **params) and returns its root EMPTY; the meshes are
parented to it. Real-world metres, z up, scale 1 (object-space materials stay valid). The plan frame is M0's:
origin = work-room door threshold, +y out of the door, +x toward the stair.

Construction: every soffit edge is a 2D section (offset from a plan path, height) swept along a densely sampled
plan path with mitred joints, so the steps, reveals, bullnoses and LED shelves are real geometry, and the UVs
are (arc length, section length) in metres, so veneer panel joints and trowel strokes follow the curve.
Flat surfaces (lids, undersides, ceilings) are scan-filled polygons with true round openings for every recessed
fixture. Light sources are physical (lighting_physical.py): LED coves are lens strips in aluminium channels with
radiance from lm/m, downlights are IES spots from the simulated reflector photometry.
"""
import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix

try:
    import materials as M
except Exception:                       # pragma: no cover
    M = None
try:
    import lighting_physical as LP
except Exception:                       # pragma: no cover
    LP = None

# =================================================================================================================
# M0 plan numbers used by install() (plan.json, v1). Low-confidence items are flagged in NOTES.md.
# =================================================================================================================
PLAN = dict(
    z_ceiling=3.0,
    big_oval=dict(centre=(-1.8, 5.6), axes=(4.2, 5.3)),
    second_oval=dict(centre=(-3.8, 19.5), axes=(5.0, 3.8)),
    oval_band_w=0.55,                     # M1's drywall band beyond the perforated field: the flat ceiling stops here
    coffer_rect=(-21.0, -9.0, 10.6, 22.5),  # x0, x1, y0, y1 of M2's coffered field. M0 says y0 ~ 9 (low conf);
    # IMG_4987 shows a ~2.2 m white band with slots/speakers between the soffit edge (y ~ 8.2) and the coffer fascia
    fireplace=dict(centre=(9.3, 2.2), axes=(2.0, 1.25)),
    mural=dict(x0=-21.0, x1=-5.6, y_wall=6.0),
    buffet_front=[(4.0, 8.6), (5.0, 9.5), (5.5, 12.0), (5.5, 18.0)],
    buffet_back_x=7.5,
    room_outline=[(-21.0, 6.0), (-5.6, 6.0), (-5.6, 0.0), (7.0, 0.0), (7.0, -0.8), (12.0, -0.8), (12.0, 5.0),
                  (7.5, 5.0), (7.5, 23.5), (-9.0, 23.5), (-9.0, 22.5), (-21.0, 22.5)],
)

# =================================================================================================================
# small utilities
# =================================================================================================================
_COLL_ROOT = "M3_drywall_soffits"


def _collection(collection):
    if collection is not None:
        return collection
    c = bpy.data.collections.get(_COLL_ROOT)
    if c is None:
        c = bpy.data.collections.new(_COLL_ROOT)
        bpy.context.scene.collection.children.link(c)
    return c


def _root(name, location, rotation_z, collection):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "PLAIN_AXES"
    e.empty_display_size = 0.3
    e.location = location
    e.rotation_euler = (0.0, 0.0, rotation_z)
    _collection(collection).objects.link(e)
    return e


def _adopt(ob, root, collection):
    """Link `ob` into the collection and parent it to root, keeping ob's coordinates as root-LOCAL."""
    c = _collection(collection)
    for uc in list(ob.users_collection):
        if uc is not c:
            uc.objects.unlink(ob)
    if ob.name not in c.objects:
        c.objects.link(ob)
    ob.parent = root
    ob.matrix_parent_inverse = Matrix.Identity(4)
    return ob


def _mesh_from_bm(name, bm, mats, root, collection, smooth_angle=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    if smooth_angle is not None:
        for p in me.polygons:
            p.use_smooth = True
        try:
            me.set_sharp_from_angle(angle=math.radians(smooth_angle))
        except Exception:
            pass
    ob = bpy.data.objects.new(name, me)
    _adopt(ob, root, collection)
    return ob


def _v2(p):
    return Vector((p[0], p[1]))


def resample(pts, step=0.04, closed=False):
    """Uniform resampling of a plan polyline (keeps the input vertices)."""
    P = [_v2(p) for p in pts]
    if closed:
        P = P + [P[0]]
    out = []
    for i in range(len(P) - 1):
        a, b = P[i], P[i + 1]
        n = max(1, int(math.ceil((b - a).length / step)))
        for k in range(n):
            out.append(a.lerp(b, k / n))
    if not closed:
        out.append(P[-1])
    return [(v.x, v.y) for v in out]


def points_along(path, spacing, start=None):
    """Points every `spacing` m of arc length along a plan polyline (first at `start`, default spacing/2)."""
    P = [_v2(p) for p in path]
    out, s, nxt = [], 0.0, spacing / 2 if start is None else start
    for i in range(len(P) - 1):
        a, b = P[i], P[i + 1]
        L = (b - a).length
        while nxt <= s + L and L > 0:
            q = a.lerp(b, (nxt - s) / L)
            out.append((q.x, q.y))
            nxt += spacing
        s += L
    return out


def fillet(pts, radius, closed=False, seg_len=0.03):
    """Round every interior corner of a plan polyline with a tangent arc of `radius` (scalar or per-vertex list,
    clipped to half the shorter adjacent leg). Returns a dense polyline."""
    P = [_v2(p) for p in pts]
    n = len(P)
    R = radius if isinstance(radius, (list, tuple)) else [radius] * n
    out = []
    rng = range(n) if closed else range(n)
    for i in rng:
        if not closed and (i == 0 or i == n - 1):
            out.append(P[i])
            continue
        a, b, c = P[i - 1], P[i], P[(i + 1) % n]
        d1, d2 = (a - b), (c - b)
        l1, l2 = d1.length, d2.length
        d1n, d2n = d1.normalized(), d2.normalized()
        cosang = max(-1.0, min(1.0, d1n.dot(d2n)))
        ang = math.acos(cosang)
        r = R[i]
        if r <= 0 or ang > math.pi - 1e-3:
            out.append(b)
            continue
        t = r / math.tan(ang / 2)
        lim = 0.5 * min(l1, l2) if closed or (0 < i - 1 or True) else min(l1, l2)
        if t > lim:
            t = lim
            r = t * math.tan(ang / 2)
        p1, p2 = b + d1n * t, b + d2n * t
        bis = (d1n + d2n).normalized()
        cen = b + bis * (r / math.sin(ang / 2))
        a1 = math.atan2(p1.y - cen.y, p1.x - cen.x)
        a2 = math.atan2(p2.y - cen.y, p2.x - cen.x)
        da = (a2 - a1 + math.pi) % (2 * math.pi) - math.pi
        m = max(2, int(abs(da) * r / seg_len))
        for k in range(m + 1):
            aa = a1 + da * k / m
            out.append(Vector((cen.x + r * math.cos(aa), cen.y + r * math.sin(aa))))
    return [(v.x, v.y) for v in out]


def superellipse(a, b, n=2.0, seg=256, phase=0.0):
    """CCW closed loop |x/a|^n + |y/b|^n = 1 (n=2 ellipse), sampled uniformly in arc length."""
    raw = []
    for k in range(4096):
        t = 2 * math.pi * k / 4096 + phase
        c, s = math.cos(t), math.sin(t)
        raw.append((a * math.copysign(abs(c) ** (2.0 / n), c), b * math.copysign(abs(s) ** (2.0 / n), s)))
    L = [0.0]
    for i in range(1, len(raw) + 1):
        p, q = raw[i - 1], raw[i % len(raw)]
        L.append(L[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))
    tot = L[-1]
    out, j = [], 0
    for k in range(seg):
        s = tot * k / seg
        while L[j + 1] < s:
            j += 1
        f = (s - L[j]) / max(1e-12, L[j + 1] - L[j])
        p, q = raw[j], raw[(j + 1) % len(raw)]
        out.append((p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f))
    return out


def _frames(path, closed):
    """Per-vertex (point, left normal * miter scale) for a plan path."""
    P = [_v2(p) for p in path]
    n = len(P)
    out = []
    for i in range(n):
        if closed:
            a, b, c = P[i - 1], P[i], P[(i + 1) % n]
        else:
            a = P[i - 1] if i > 0 else None
            b = P[i]
            c = P[i + 1] if i < n - 1 else None
        ts = []
        if a is not None:
            ts.append((b - a).normalized())
        if c is not None:
            ts.append((c - b).normalized())
        t = (ts[0] + ts[-1])
        t = t.normalized() if t.length > 1e-9 else ts[0]
        nrm = Vector((-t.y, t.x))
        # miter: scale so the offset stays constant from both legs
        s = 1.0
        if len(ts) == 2:
            nl = Vector((-ts[0].y, ts[0].x))
            d = nrm.dot(nl)
            s = 1.0 / max(0.35, d)
        out.append((b, nrm * s))
    return out


def offset(path, d, closed=False):
    """Offset a plan path by d to its LEFT (negative = right)."""
    return [(p.x + n.x * d, p.y + n.y * d) for p, n in _frames(path, closed)]


def sweep(name, path, section, mats, root, collection, closed=False, smooth_angle=40.0):
    """Sweep a 2D section along a plan path.
    section = [(u, z, mat_index_of_the_segment_starting_here), ...]; u = offset to the LEFT of the path.
    Faces point to the CCW side of the section's travel direction in the (u, z) plane: a segment moving -z faces
    +u, a segment moving +u faces +z, -u faces -z. UV = (arc length along the path, arc length along the section)."""
    fr = _frames(path, closed)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    ns = len(section)
    rows = []
    for (p, nv) in fr:
        rows.append([bm.verts.new((p.x + nv.x * u, p.y + nv.y * u, z)) for (u, z, _) in section])
    # arc lengths
    sL = [0.0]
    for i in range(1, len(fr)):
        sL.append(sL[-1] + (fr[i][0] - fr[i - 1][0]).length)
    if closed:
        sL.append(sL[-1] + (fr[0][0] - fr[-1][0]).length)
    vL = [0.0]
    for k in range(1, ns):
        vL.append(vL[-1] + math.hypot(section[k][0] - section[k - 1][0], section[k][1] - section[k - 1][1]))
    m = len(fr)
    last = m if closed else m - 1
    for i in range(last):
        j = (i + 1) % m
        for k in range(ns - 1):
            # winding chosen so the normal = t x d  rotated CCW in (u,z)
            f = bm.faces.new((rows[i][k], rows[i][k + 1], rows[j][k + 1], rows[j][k]))
            f.material_index = section[k][2]
            uj = sL[i + 1]
            for lp, (s_, v_) in zip(f.loops, ((sL[i], vL[k]), (sL[i], vL[k + 1]), (uj, vL[k + 1]), (uj, vL[k]))):
                lp[uv].uv = (s_, v_)
    bm.normal_update()
    # orientation check against the analytic rule on the first face of every section segment
    _orient(bm, fr, section)
    return _mesh_from_bm(name, bm, mats, root, collection, smooth_angle)


def _orient(bm, fr, section):
    """Flip faces whose normal disagrees with the section rule (t x d rotated CCW)."""
    bm.faces.ensure_lookup_table()
    if not bm.faces:
        return
    ns = len(section)
    flip = []
    for f in bm.faces:
        k = f.material_index  # not unique; use geometry instead
    p0, n0 = fr[0]
    for idx in range(min(ns - 1, len(bm.faces))):
        f = bm.faces[idx]
        du = section[idx + 1][0] - section[idx][0]
        dz = section[idx + 1][1] - section[idx][1]
        nn = n0.normalized()
        want = Vector((nn.x * -dz, nn.y * -dz, du))
        if want.length < 1e-9:
            continue
        if f.normal.dot(want) < 0:
            flip.append(idx)
    if flip and len(flip) >= (ns - 1) / 2:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])


def fill(name, outer, z, mat, root, collection, holes=(), facing="down", uv_world=True):
    """Flat polygon at height z with polygonal holes (each a list of xy). Scan-filled, beauty triangulated, then
    the triangles are joined back into clean quads where possible."""
    bm = bmesh.new()
    edges = []
    for loop in [outer] + list(holes):
        vs = [bm.verts.new((x, y, z)) for (x, y) in loop]
        for i in range(len(vs)):
            edges.append(bm.edges.new((vs[i], vs[(i + 1) % len(vs)])))
    res = bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=edges,
                                  normal=(0, 0, -1 if facing == "down" else 1))
    faces = [f for f in res["geom"] if isinstance(f, bmesh.types.BMFace)]
    for f in bm.faces:
        want = -1 if facing == "down" else 1
        if f.normal.z * want < 0:
            f.normal_flip()
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for lp in f.loops:
            lp[uv].uv = (lp.vert.co.x, lp.vert.co.y)
    bm.normal_update()
    return _mesh_from_bm(name, bm, [mat], root, collection)


def circle(cx, cy, r, seg=40):
    return [(cx + r * math.cos(2 * math.pi * k / seg), cy + r * math.sin(2 * math.pi * k / seg)) for k in range(seg)]


def lathe(name, prof, mats, root, collection, location=(0, 0, 0), seg=48, smooth=True):
    """Surface of revolution about local z. prof = [(r, z, mat_index_of_segment), ...] from the axis outward /
    downward; faces point to the CCW side of the profile travel in (r, z) (same rule as sweep())."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    rings = []
    x0, y0, z0 = location
    for j in range(seg):
        a = 2 * math.pi * j / seg
        ca, sa = math.cos(a), math.sin(a)
        rings.append([bm.verts.new((x0 + r * ca, y0 + r * sa, z0 + z)) for (r, z, _) in prof])
    for j in range(seg):
        j2 = (j + 1) % seg
        for k in range(len(prof) - 1):
            a, b = rings[j][k], rings[j][k + 1]
            c, d = rings[j2][k + 1], rings[j2][k]
            if (a.co - b.co).length < 1e-9 and (c.co - d.co).length < 1e-9:
                continue
            vs = [a, b, c, d]
            uniq = []
            for v in vs:
                if v not in uniq:
                    uniq.append(v)
            if len(uniq) < 3:
                continue
            try:
                f = bm.faces.new(uniq)
            except ValueError:
                continue
            f.material_index = prof[k][2]
            for lp in f.loops:
                lp[uv].uv = (lp.vert.co.x - x0, lp.vert.co.y - y0)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bm.normal_update()
    # orient: the profile rule says a segment moving -z (downward) at radius r faces +r (outward)
    bm.faces.ensure_lookup_table()
    return _mesh_from_bm(name, bm, mats, root, collection, 50.0 if smooth else None)


def arc_section(cu, cz, r, a0, a1, n, mi):
    """Section points along an arc (for bullnoses / eased arrises), angles in degrees in the (u, z) plane."""
    return [(cu + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)),
             cz + r * math.sin(math.radians(a0 + (a1 - a0) * k / n)), mi) for k in range(n + 1)]


# =================================================================================================================
# materials (new ones are prefixed m3_; library ones come from materials.py)
# =================================================================================================================
def _srgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(((v / 12.92) if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in c) + (1.0,)


class _NT:
    """Tiny node-tree helper."""

    def __init__(self, mat):
        self.m = mat
        self.t = mat.node_tree
        self.N = self.t.nodes
        self.L = self.t.links
        self.N.clear()
        self.out = self.N.new("ShaderNodeOutputMaterial")
        self.b = self.N.new("ShaderNodeBsdfPrincipled")
        self.link(self.b.outputs[0], self.out.inputs["Surface"])

    def link(self, a, b):
        self.L.new(a, b)

    def node(self, kind, **kw):
        n = self.N.new(kind)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    def val(self, name, v):
        n = self.N.new("ShaderNodeValue")
        n.name = n.label = "param:" + name
        n.outputs[0].default_value = v
        return n.outputs[0]

    def rgb(self, name, c):
        n = self.N.new("ShaderNodeRGB")
        n.name = n.label = "param:" + name
        n.outputs[0].default_value = c
        return n.outputs[0]

    def math(self, op, a, b=None, c=None):
        n = self.N.new("ShaderNodeMath")
        n.operation = op
        for i, x in enumerate((a, b, c)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                self.link(x, n.inputs[i])
        return n.outputs[0]

    def vmath(self, op, a, b=None):
        n = self.N.new("ShaderNodeVectorMath")
        n.operation = op
        for i, x in enumerate((a, b)):
            if x is None:
                continue
            if isinstance(x, (tuple, list)):
                n.inputs[i].default_value = x
            else:
                self.link(x, n.inputs[i])
        return n.outputs[0]

    def uv(self):
        n = self.N.new("ShaderNodeUVMap")
        n.uv_map = "UVMap"
        return n.outputs[0]

    def sep(self, v):
        n = self.N.new("ShaderNodeSeparateXYZ")
        self.link(v, n.inputs[0])
        return n.outputs

    def comb(self, x, y, z):
        n = self.N.new("ShaderNodeCombineXYZ")
        for i, s in enumerate((x, y, z)):
            if isinstance(s, (int, float)):
                n.inputs[i].default_value = s
            else:
                self.link(s, n.inputs[i])
        return n.outputs[0]

    def noise(self, v, scale, detail=4.0, rough=0.55, dist=0.0, w=None):
        n = self.N.new("ShaderNodeTexNoise")
        if w is not None:
            n.noise_dimensions = "4D"
            n.inputs["W"].default_value = w
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = dist
        self.link(v, n.inputs["Vector"])
        return n.outputs["Fac"], n.outputs["Color"]

    def voronoi(self, v, scale, feature="F1", rand=1.0):
        n = self.N.new("ShaderNodeTexVoronoi")
        n.feature = feature
        n.inputs["Scale"].default_value = scale
        n.inputs["Randomness"].default_value = rand
        self.link(v, n.inputs["Vector"])
        return n.outputs

    def ramp(self, f, stops):
        n = self.N.new("ShaderNodeValToRGB")
        cr = n.color_ramp
        while len(cr.elements) > 1:
            cr.elements.remove(cr.elements[-1])
        cr.elements[0].position = stops[0][0]
        cr.elements[0].color = stops[0][1]
        for p, c in stops[1:]:
            e = cr.elements.new(p)
            e.color = c
        self.link(f, n.inputs[0])
        return n.outputs[0]

    def mix(self, fac, a, b):
        n = self.N.new("ShaderNodeMix")
        n.data_type = "RGBA"
        for s, x in ((0, fac), (6, a), (7, b)):
            if isinstance(x, (int, float)):
                n.inputs[s].default_value = x
            elif isinstance(x, tuple):
                n.inputs[s].default_value = x
            else:
                self.link(x, n.inputs[s])
        return n.outputs[2]

    def lerp(self, fac, a, b):
        n = self.N.new("ShaderNodeMix")
        n.data_type = "FLOAT"
        for s, x in ((0, fac), (2, a), (3, b)):
            if isinstance(x, (int, float)):
                n.inputs[s].default_value = x
            else:
                self.link(x, n.inputs[s])
        return n.outputs[0]

    def bump(self, h, strength=1.0, normal=None):
        n = self.N.new("ShaderNodeBump")
        n.inputs["Strength"].default_value = strength
        n.inputs["Distance"].default_value = 1.0
        try:
            n.inputs["Filter Width"].default_value = 0.1
        except Exception:
            pass
        self.link(h, n.inputs["Height"])
        if normal is not None:
            self.link(normal, n.inputs["Normal"])
        return n.outputs[0]

    def set(self, **kw):
        for k, v in kw.items():
            s = self.b.inputs[k.replace("_", " ")]
            if isinstance(v, (int, float, tuple)):
                s.default_value = v
            else:
                self.link(v, s)


def _new(name):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m, None
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, _NT(m)


def mat_ceiling_paint():
    """Flat white ceiling paint over level-5 drywall: roller stipple (1-2 mm), faint telegraphing of the taped
    joints (1.22 x 2.44 m board grid, in world/UV metres) as a slightly smoother, warmer band. Matte."""
    m, t = _new("m3_ceiling_paint")
    if t is None:
        return m
    uv = t.uv()
    base = t.rgb("base_color", _srgb("ecebe6"))
    st, _ = t.noise(uv, 420.0, 6.0, 0.62)
    mott, _ = t.noise(uv, 1.6, 3.0, 0.5)
    x, y, _z = t.sep(uv)
    # joint telegraph: distance to the nearest board edge in u (1.22 m) and v (2.44 m)
    jx = t.math("ABSOLUTE", t.math("SUBTRACT", t.math("FRACT", t.math("DIVIDE", x, 1.22)), 0.5))
    jy = t.math("ABSOLUTE", t.math("SUBTRACT", t.math("FRACT", t.math("DIVIDE", y, 2.44)), 0.5))
    jm = t.math("MAXIMUM", t.math("SMOOTH_MAX", jx, 0.0, 0.0), jy)
    band = t.math("SMOOTHSTEP", 0.47, 0.5, jm) if False else t.math("GREATER_THAN", jm, 0.465)
    col = t.mix(t.math("MULTIPLY", t.math("SUBTRACT", mott, 0.5), 0.06), base, _srgb("e2e0da"))
    col = t.mix(t.math("MULTIPLY", band, 0.25), col, _srgb("efece4"))
    rough = t.lerp(band, 0.92, 0.82)
    h = t.math("MULTIPLY", t.math("MULTIPLY", st, t.lerp(band, 1.0, 0.4)), 0.00012)
    t.set(Base_Color=col, Roughness=rough, Specular_IOR_Level=0.28, Normal=t.bump(h))
    m.diffuse_color = _srgb("ecebe6")
    return m


def mat_venetian(name="m3_venetian_plaster", dark="24211e", mid="3d3832", sheen="9a9184", seed=3.0):
    """Dark burnished venetian plaster with metallic wax (IMG_4987): a charcoal-bronze ground polished by long
    trowel passes. The passes are long, thin streaks along UV u (along the soffit): a strongly stretched
    multi-octave noise gives the streak field; a slow cloud modulates how hard each region was burnished.
    Burnished = smoother (roughness 0.22), more metallic and lighter silver-bronze; unburnished = matte charcoal.
    Faint trowel-edge arcs (stretched Voronoi edges) add a 0.1 mm relief and a slight roughness change only.
    The sheen is what reads at grazing angles (window light sliding along the underside), as in the photo."""
    m, t = _new(name)
    if t is None:
        return m
    uv = t.uv()
    x, y, _z = t.sep(uv)
    sd = t.val("seed", seed)
    wav, _ = t.noise(t.comb(x, y, sd), 0.35, 2.0, 0.5)
    yw = t.math("ADD", y, t.math("MULTIPLY", t.math("SUBTRACT", wav, 0.5), 0.6))
    # streak field: long along u, thin across
    st1, _ = t.noise(t.comb(t.math("MULTIPLY", x, 0.35), t.math("MULTIPLY", yw, 9.0), sd), 1.0, 8.0, 0.62, 0.15)
    st2, _ = t.noise(t.comb(t.math("MULTIPLY", x, 1.1), t.math("MULTIPLY", yw, 34.0), t.math("ADD", sd, 7.0)),
                     1.0, 6.0, 0.6)
    cloud, _ = t.noise(t.comb(t.math("MULTIPLY", x, 0.5), t.math("MULTIPLY", y, 1.2), t.math("ADD", sd, 3.0)),
                       0.6, 3.0, 0.55)
    burn = t.math("ADD", t.math("MULTIPLY", st1, 0.6), t.math("MULTIPLY", st2, 0.4))
    burn = t.math("ADD", burn, t.math("MULTIPLY", t.math("SUBTRACT", cloud, 0.5), 0.9))
    burn = t.math("MAXIMUM", t.math("MINIMUM", t.math("MULTIPLY", t.math("SUBTRACT", burn, 0.32), 2.2), 1.0), 0.0)
    burn = t.math("SMOOTH_MIN", burn, 1.0, 0.2)
    tc = t.comb(t.math("MULTIPLY", x, 0.8), t.math("MULTIPLY", yw, 3.0), sd)
    ed = t.voronoi(tc, 1.6, "DISTANCE_TO_EDGE", 1.0)["Distance"]
    edge = t.math("SUBTRACT", 1.0, t.math("SMOOTHSTEP", 0.0, 0.05, ed)) if False else t.math("LESS_THAN", ed, 0.02)
    col = t.mix(burn, _srgb(dark), _srgb(mid))
    col = t.mix(t.math("MULTIPLY", t.math("POWER", burn, 2.5), 0.7), col, t.rgb("sheen", _srgb(sheen)))
    metal = t.lerp(burn, 0.30, 0.78)
    rough = t.lerp(burn, 0.48, 0.20)
    rough = t.math("ADD", rough, t.math("MULTIPLY", edge, 0.08))
    fine, _ = t.noise(uv, 700.0, 4.0, 0.6)
    h = t.math("ADD", t.math("MULTIPLY", t.math("MINIMUM", ed, 0.05), 0.002), t.math("MULTIPLY", fine, 0.00003))
    h = t.math("SUBTRACT", h, t.math("MULTIPLY", st2, 0.00005))
    t.set(Base_Color=col, Metallic=metal, Roughness=rough, Anisotropic=0.35, Coat_Weight=0.4,
          Coat_Roughness=0.18, Normal=t.bump(h))
    try:
        tan = t.N.new("ShaderNodeTangent")
        tan.direction_type = "UV_MAP"
        tan.uv_map = "UVMap"
        t.link(tan.outputs[0], t.b.inputs["Tangent"])
    except Exception:
        pass
    m.diffuse_color = _srgb(mid)
    return m


def mat_veneer(name="m3_cherry_veneer", light="b8734a", dark="7a3f22", panel=1.22, seed=5.0, cathedral=0.35,
               coat=0.3):
    """Flat-cut cherry/anigre-like veneer on MDF panels, grain along UV u (along the bulkhead), one leaf per
    panel (`panel` m wide) with its own tone; 3 mm V-groove joints between panels (darker, rougher, bump).
    Uses materials.py's SFO_WoodGrain group when available."""
    m, t = _new(name)
    if t is None:
        return m
    uv = t.uv()
    x, y, _z = t.sep(uv)
    g = None
    if M is not None:
        try:
            M._groups()
            g = bpy.data.node_groups.get("SFO_WoodGrain")
        except Exception:
            g = None
    if g is not None:
        gn = t.N.new("ShaderNodeGroup")
        gn.node_tree = g
        t.link(t.comb(x, y, 0.0), gn.inputs["Vector"])
        gn.inputs["Light Color"].default_value = _srgb(light)
        gn.inputs["Dark Color"].default_value = _srgb(dark)
        for k, v in (("Ring Density", 60.0), ("Ring Contrast", 0.35), ("Figure Contrast", 0.45),
                     ("Pore Strength", 0.25), ("Waviness", 1.2), ("Seed", seed), ("Cathedral", cathedral),
                     ("Pith Depth", 0.08), ("Board Width", 0.0), ("Board Length", panel),
                     ("Board Tone Variation", 0.10), ("Board Hue Variation", 0.02)):
            if k in gn.inputs:
                gn.inputs[k].default_value = v
        col, hgt = gn.outputs["Color"], gn.outputs["Height"]
    else:
        n, _ = t.noise(t.comb(t.math("MULTIPLY", x, 0.2), t.math("MULTIPLY", y, 30.0), seed), 1.0, 6.0, 0.6)
        col = t.mix(n, _srgb(dark), _srgb(light))
        hgt = n
    # panel joints
    fx = t.math("FRACT", t.math("DIVIDE", x, panel))
    dj = t.math("MULTIPLY", t.math("MINIMUM", fx, t.math("SUBTRACT", 1.0, fx)), panel)
    groove = t.math("LESS_THAN", dj, 0.0015)
    col = t.mix(t.math("MULTIPLY", groove, 0.8), col, _srgb("2a1a10"))
    h = t.math("SUBTRACT", t.math("MULTIPLY", hgt, 0.00004), t.math("MULTIPLY", groove, 0.0015))
    t.set(Base_Color=col, Roughness=t.lerp(groove, 0.38, 0.8), Coat_Weight=coat, Coat_Roughness=0.28,
          Normal=t.bump(h))
    m.diffuse_color = _srgb(light)
    return m


def _plain(name, hexc, rough, metallic=0.0, coat=0.0, emission=None, strength=0.0):
    m, t = _new(name)
    if t is None:
        return m
    t.set(Base_Color=_srgb(hexc), Roughness=rough, Metallic=metallic)
    if coat:
        t.set(Coat_Weight=coat, Coat_Roughness=0.25)
    if emission:
        t.set(Emission_Color=_srgb(emission), Emission_Strength=strength)
    m.diffuse_color = _srgb(hexc)
    return m


def mat_grille_white(name="m3_speaker_grille", pitch=0.0032, hole=0.0011):
    """White powder-coated perforated steel speaker grille: hex-staggered round micro-holes (dark behind) with a
    bump so the field glints. Pitch / hole diameter in metres, in UV (object xy) space."""
    m, t = _new(name)
    if t is None:
        return m
    uv = t.uv()
    x, y, _z = t.sep(uv)
    py = pitch * 0.866
    row = t.math("FLOOR", t.math("DIVIDE", y, py))
    xo = t.math("ADD", x, t.math("MULTIPLY", t.math("MODULO", row, 2.0), pitch * 0.5))
    cx = t.math("SUBTRACT", t.math("FRACT", t.math("DIVIDE", xo, pitch)), 0.5)
    cy = t.math("SUBTRACT", t.math("FRACT", t.math("DIVIDE", y, py)), 0.5)
    d = t.math("SQRT", t.math("ADD", t.math("MULTIPLY", t.math("MULTIPLY", cx, cx), pitch * pitch),
                                   t.math("MULTIPLY", t.math("MULTIPLY", cy, cy), py * py)))
    holem = t.math("LESS_THAN", d, hole / 2)
    col = t.mix(holem, _srgb("f0efea"), _srgb("2a2a2a"))
    t.set(Base_Color=col, Roughness=t.lerp(holem, 0.45, 0.9), Coat_Weight=0.1,
          Normal=t.bump(t.math("MULTIPLY", holem, -0.0004)))
    m.diffuse_color = _srgb("eeeeea")
    return m


def _mat(name):
    """Library material when available (materials.py), else a plain stand-in."""
    if M is not None:
        try:
            return M.get(name)
        except Exception:
            pass
    fallback = dict(drywall_white=("e9e8e3", 0.88), plastic_white=("f2f1ec", 0.4), metal_black=("161617", 0.42),
                    metal_chrome=("e4e6ea", 0.05))
    hx, r = fallback.get(name, ("cccccc", 0.5))
    return _plain("m3_" + name, hx, r, metallic=1.0 if "chrome" in name else 0.0)


def _emitter(name, kelvin, strength, camera_only=False):
    """Emission material whose colour comes from the CCT (luminance-normalised, via lighting_physical)."""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    rgb = (1.0, 0.6, 0.3)
    if LP is not None:
        rgb, mx = LP._rgb_max1(LP.cct_rgb(kelvin))
        strength = strength * mx
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs[0].default_value = tuple(rgb) + (1.0,)
    e.inputs[1].default_value = strength
    nt.links.new(e.outputs[0], o.inputs[0])
    return m


def _led_strip(name, path3d, lm_per_m, kelvin, tilt_deg, root, collection, closed=False, outward=False):
    """Concealed LED tape in an aluminium channel with an opal lens (lighting_physical.cove_strip): tilted
    `tilt_deg` from vertical toward the LEFT of the path (or the right with outward=True)."""
    pts = list(path3d)
    if outward:
        pts = pts[::-1]
    if LP is None:
        return None
    r = LP.cove_strip(pts, lumens_per_m=lm_per_m, kelvin=kelvin, tilt_deg=tilt_deg, closed=closed, name=name,
                      collection=_collection(collection))
    for k in ("lens", "channel"):
        _adopt(r[k], root, collection)
    r["lens"]["sfo_m3"] = "led"
    return r


# =================================================================================================================
# 1. Fireplace oval cove (IMG_4978): two-step reveal, warm wash
# =================================================================================================================
def oval_cove(location=(9.3, 2.2, 0.0), rotation_z=0.0, collection=None, seed=3, a=2.0, b=1.25, shape_n=2.0,
              z_ceiling=3.0, lip_h=0.055, ledge_w=0.07, step_h=0.075, cove_w=0.20, lid_rise=0.34,
              ceiling_apron=0.45, bead_r=0.003, led="both", led_lm_per_m=(420.0, 240.0), kelvin=2700.0,
              tilt_deg=(-20.0, 25.0), seg=300, lid_fixtures=True, name="m3_oval_cove"):
    """Recessed oval ceiling cove with a two-step reveal and a concealed warm LED wash.

    Section (from the room up): the flat ceiling at z_ceiling ends at the oval opening (a x b semi-axes,
    superellipse exponent shape_n) with a 3 mm corner-beaded arris; the 1st step is a lip_h tall drywall face;
    behind it a ledge_w ledge carries LED 1 (aimed back/up at the 2nd step); the 2nd step is a step_h face;
    behind it the cove_w deep LED shelf carries LED 2 (aimed inward across the lid); the cove's back wall rises
    to the lid at z_ceiling + lid_rise, which spans the whole oval plus the cove.
    led: 'ledge' | 'shelf' | 'both' | None. Light is physical (lm/m of the delivered lens output).
    `ceiling_apron` = width of flat ceiling ring built around the opening (0 = none; flat_ceiling() then needs a
    hole = the returned obj['apron_outline'])."""
    random.seed(seed)
    root = _root(name, location, rotation_z, collection)
    zc = z_ceiling
    loop = superellipse(a, b, shape_n, seg)
    W = ledge_w + cove_w
    sec = []
    # cove back wall (top -> down), faces +u (inward)
    sec += [(-W, zc + lid_rise, 0), (-W, zc + lip_h + step_h, 0)]
    # LED shelf (moving +u) faces up
    sec += [(-ledge_w - 0.0, zc + lip_h + step_h, 0)]
    # 2nd step face down to the ledge (faces +u), with a tiny bead at its bottom-front? (hidden) - keep sharp
    sec += [(-ledge_w, zc + lip_h, 0)]
    # ledge (moving +u) faces up, to the back of the lip; lip top is the drywall edge (16 mm) -> continue to u=0
    sec += [(0.0, zc + lip_h, 0)]
    # 1st step (lip) face down to the corner bead
    sec += [(0.0, zc + bead_r, 0)]
    sec += arc_section(-bead_r, zc + bead_r, bead_r, 0, -90, 4, 0)[1:]
    # ceiling apron (moving -u) faces down
    if ceiling_apron > 0:
        sec += [(-ceiling_apron * 0.5, zc, 0), (-ceiling_apron, zc, 0)]
    paint = mat_ceiling_paint()
    ob = sweep(name + ".reveal", loop, sec, [paint], root, collection, closed=True, smooth_angle=35.0)
    # lid (faces down), with openings for its fixtures
    lid_loop = offset(loop, -W, closed=True)
    holes, fixtures = [], []
    if lid_fixtures:
        # one small recessed downlight and one concealed sprinkler, off-centre like the photo
        fixtures = [("downlight", (0.38 * a, 0.42 * b)), ("sprinkler", (-0.45 * a, -0.15 * b))]
        for kind, (fx, fy) in fixtures:
            if kind == "downlight":
                holes.append(circle(fx, fy, 0.03, 28))
    fill(name + ".lid", lid_loop, zc + lid_rise, paint, root, collection, holes=holes)
    # LEDs
    leds = []
    if led in ("ledge", "both"):
        p = [(x, y, zc + lip_h + 0.0005) for (x, y) in offset(loop, -0.028, closed=True)]
        leds.append(_led_strip(name + ".led_ledge", p, led_lm_per_m[0], kelvin, tilt_deg[0], root, collection,
                               closed=True))
    if led in ("shelf", "both"):
        p = [(x, y, zc + lip_h + step_h + 0.0005) for (x, y) in offset(loop, -(ledge_w + 0.035), closed=True)]
        leds.append(_led_strip(name + ".led_shelf", p, led_lm_per_m[1], kelvin, tilt_deg[1], root, collection,
                               closed=True))
    for kind, (fx, fy) in fixtures:
        if kind == "downlight":
            downlight((fx, fy, zc + lid_rise), collection=collection, parent=root, lumens=450.0, kelvin=2700.0,
                      aperture_d=0.05, flange_d=0.068, depth=0.05)
        else:
            sprinkler((fx, fy, zc + lid_rise), collection=collection, parent=root)
    if ceiling_apron > 0:
        root["apron_outline"] = [list(p) for p in offset(loop, -ceiling_apron, closed=True)[::6]]
    else:
        root["apron_outline"] = [list(p) for p in loop[::6]]
    root["sfo_kind"] = "m3_oval_cove"
    root["led_total_lm"] = float(sum(l["total_lumens"] for l in leds if l))
    return root


# =================================================================================================================
# 2. Mural soffit (IMG_4987): dark venetian-plaster underside, wood fascia, amber up-cove
# =================================================================================================================
def mural_soffit(location=(-21.0, 6.0, 0.0), rotation_z=0.0, collection=None, seed=7, length=15.4, depth=2.15,
                 end_radius=1.45, start_radius=0.0, bow=0.10, z_bottom=2.42, fascia_top=2.84, shelf_z=2.80,
                 z_ceiling=3.0, pocket=0.32, ceiling_apron=0.30, reveal=0.010, bullnose_r=0.012,
                 led_lm_per_m=330.0, kelvin=2200.0, tilt_deg=28.0, downlights=True, dl_spacing=1.55,
                 dl_lumens=520.0, name="m3_mural_soffit"):
    """Dropped soffit over the mural banquette.
    Local frame: the mural wall is the local x axis (x = 0 at the window end, x = length at the east end), the
    soffit projects toward +y by `depth` (gently bowed out by `bow` mid-length), and its east end turns back to
    the wall with `end_radius` (the big rounded corner in IMG_4987).
    Section, room side outward: the flat white ceiling (apron), the cove pocket (white ceiling over the soffit
    top for `pocket` m, LED tape on the soffit top tilted toward the room), a wood upstand/fascia from
    fascia_top down to the plaster, a 10 mm shadow reveal, then a 12 mm bullnose turning the dark plaster under.
    The underside is a filled plan polygon in burnished venetian plaster with real openings for the downlights
    (two rows, bronze trims)."""
    random.seed(seed)
    root = _root(name, location, rotation_z, collection)
    # plan edge: from the window end along the room-facing edge to the east end and back to the wall.
    n = 40
    edge = []
    for k in range(n + 1):
        x = (length - end_radius) * k / n
        s = x / max(1e-6, length - end_radius)
        edge.append((x, depth + bow * math.sin(math.pi * s)))
    corner = [(length, depth), (length, 0.0)]
    path = fillet(edge + corner, [0] * (n + 1) + [end_radius, 0], closed=False, seg_len=0.03)
    path = resample(path, 0.05)
    # the path runs +x then turns -y: LEFT of travel is +y/+x = the room. Section u>0 = room.
    sec = []
    if ceiling_apron > 0:
        sec += [(ceiling_apron, z_ceiling, 0)]
    sec += [(0.0 - pocket, z_ceiling, 0)]                       # ceiling over the pocket (faces down)
    sec += [(-pocket, shelf_z, 0)]                              # pocket back wall (faces room)
    sec += [(-0.022, shelf_z, 1)]                               # soffit top / LED shelf (faces up), black
    sec += [(-0.022, fascia_top, 2), (0.0, fascia_top, 2)]      # back + top of the wood upstand
    sec += [(0.0, z_bottom + bullnose_r + reveal, 3)]           # wood fascia face (faces room)
    sec += [(-reveal, z_bottom + bullnose_r + reveal, 3), (-reveal, z_bottom + bullnose_r, 4)]   # shadow reveal
    sec += arc_section(-reveal - bullnose_r, z_bottom + bullnose_r, bullnose_r, 0, -90, 6, 4)[1:]
    sec += [(-reveal - bullnose_r - 0.04, z_bottom, 4)]
    # winding: we traverse from the apron toward the underside
    mats = [mat_ceiling_paint(), _plain("m3_cove_black", "1b1b1b", 0.7), mat_veneer(seed=float(seed)),
            _plain("m3_reveal_black", "0d0d0d", 0.8), mat_venetian(seed=float(seed))]
    sec = [(u, z, mi) for (u, z, mi) in sec]
    sw = sweep(name + ".edge", path, sec, mats, root, collection, closed=False, smooth_angle=35.0)
    # fix per-segment materials: section[k][2] applies to the segment k -> k+1
    # underside polygon: inner offset of the edge + the wall line
    inner = offset(path, -(reveal + bullnose_r + 0.04))
    poly = inner + [(inner[0][0], 0.0)][:0]
    under = [(inner[0][0], 0.0)] + inner
    # close along the wall (y=0) back to the start
    if abs(under[-1][1]) > 1e-6:
        under.append((under[-1][0], 0.0))
    holes, dls = [], []
    if downlights:
        rows = [depth * 0.30, depth * 0.72]
        for ry in rows:
            xs = dl_spacing * 0.6
            while xs < length - end_radius * (0.6 if ry > depth * 0.5 else 0.2):
                jitter = random.uniform(-0.03, 0.03)
                dls.append((xs + jitter, ry + bow * math.sin(math.pi * xs / length) * 0.8))
                xs += dl_spacing
        for (x, y) in dls:
            holes.append(circle(x, y, 0.0285, 28))
    fill(name + ".underside", under, z_bottom, mats[4], root, collection, holes=holes)
    # end caps where the soffit meets the walls are left open (they die into the wall / window mullion)
    # LED on the soffit top, tilted toward the room (left of the path)
    led_path = [(x, y, shelf_z + 0.0005) for (x, y) in offset(path, -0.055)]
    led = _led_strip(name + ".led", led_path, led_lm_per_m, kelvin, tilt_deg, root, collection)
    bronze = _plain("m3_trim_bronze", "3b2f25", 0.35, metallic=1.0)
    for (x, y) in dls:
        downlight((x, y, z_bottom), collection=collection, parent=root, lumens=dl_lumens, kelvin=2700.0,
                  aperture_d=0.05, flange_d=0.066, depth=0.055, trim_mat=bronze)
    root["sfo_kind"] = "m3_mural_soffit"
    root["edge_path"] = [list(p) for p in path]
    root["apron"] = ceiling_apron
    root["footprint"] = [list(p) for p in (path[::4] + [path[-1], (0.0, 0.0)])]
    root["downlights"] = len(dls)
    root["led_total_lm"] = float(led["total_lumens"]) if led else 0.0
    return root


# =================================================================================================================
# 3. Buffet bulkhead (IMG_4979, 4986): wood-faced curved bulkhead, wood underside, cove along the back wall
# =================================================================================================================
def buffet_bulkhead(location=(0.0, 0.0, 0.0), rotation_z=0.0, collection=None, seed=11, front=None,
                    back_x=None, corner_radius=2.2, setback=0.15, z_bottom=2.60, z_ceiling=3.0, ceiling_apron=0.30,
                    ease_r=0.004, cove_w=0.22, cove_rise=0.16, led_lm_per_m=600.0, kelvin=2700.0, tilt_deg=15.0,
                    grazer=True, downlights=True, dl_spacing=1.6, dl_lumens=900.0, extend_south=0.0,
                    name="m3_buffet_bulkhead"):
    """Wood-wrapped dropped bulkhead that follows the buffet front in a long curve.
    `front` = plan polyline of the counter front (room on the LEFT of travel; default = M0 plan, south -> north);
    the bulkhead face stands `setback` m behind it (toward the counter), corners rounded by `corner_radius`.
    Between the face and the back wall (`back_x`) the underside is veneered; along the back wall it steps up
    into a cove pocket (cove_w wide, cove_rise high) whose LED washes down the shimmer wallcovering and back
    across the wood underside. Recessed downlights run in a row over the counter."""
    random.seed(seed)
    root = _root(name, location, rotation_z, collection)
    front = front or PLAN["buffet_front"]
    back_x = PLAN["buffet_back_x"] if back_x is None else back_x
    f2 = fillet(front, corner_radius, closed=False, seg_len=0.03)
    if extend_south > 0:
        a, b = Vector(f2[0]), Vector(f2[1])
        d = (a - b).normalized()
        f2 = [tuple(a + d * extend_south)] + f2
    face = resample(offset(f2, -setback), 0.05)          # right of travel = toward the counter/back wall
    # section u>0 = room
    sec = []
    if ceiling_apron > 0:
        sec += [(ceiling_apron, z_ceiling, 0)]
    sec += [(0.0, z_ceiling, 1)]                         # ceiling to the face top (faces down)
    sec += [(0.0, z_bottom + ease_r, 1)]                 # wood face (faces room)
    sec += arc_section(-ease_r, z_bottom + ease_r, ease_r, 0, -90, 3, 1)[1:]
    sec += [(-0.06, z_bottom, 1)]                        # start of the underside (faces down)
    paint = mat_ceiling_paint()
    veneer = mat_veneer("m3_buffet_veneer", light="c08850", dark="8a5a33", panel=1.22, seed=float(seed),
                        cathedral=0.55)
    sweep(name + ".face", face, sec, [paint, veneer], root, collection, closed=False, smooth_angle=35.0)
    # underside: from the face (offset -0.06) back to the cove edge at back_x - cove_w
    inner = offset(face, -0.06)
    xc = back_x - cove_w
    under = [p for p in inner if p[0] < xc - 0.02]
    if not under:
        under = inner
    y0, y1 = under[0][1], under[-1][1]
    poly = under + [(xc, y1), (xc, y0)]
    holes, dls = [], []
    if downlights:
        # row over the counter, 0.35 m behind the front line
        row = points_along(resample(offset(f2, -0.40), 0.05), dl_spacing)
        for (x, y) in row:
            if x < xc - 0.1:
                dls.append((x, y))
                holes.append(circle(x, y, 0.046, 32))
    fill(name + ".underside", poly, z_bottom, veneer, root, collection, holes=holes)
    # cove pocket: wood return up at xc, white pocket ceiling to the wall
    lip = [(xc, y1), (xc, y0)]           # runs south: LEFT of travel = +x = toward the wall... we want the
    # return face to face the wall side (+x): moving -z at u faces +u (left) -> left of a southward path is +x
    lsec = [(0.0, z_bottom + cove_rise, 1), (0.0, z_bottom + ease_r, 1)] + \
        arc_section(-ease_r, z_bottom + ease_r, ease_r, 0, -90, 3, 1)[1:]
    sweep(name + ".cove_return", resample(lip, 0.1), lsec, [paint, veneer], root, collection)
    fill(name + ".cove_top", [(xc - 0.02, y0), (back_x, y0), (back_x, y1), (xc - 0.02, y1)],
         z_bottom + cove_rise, paint, root, collection)
    led = None
    if grazer:
        # LED tape on the back of the return, near the top, aimed at the wall (tilted toward +x, down)
        # cove_strip lays the channel facing up then tilts it toward the LEFT of the path: a southward path has
        # +x (the wall) on its left, so a tilt past 90 deg hangs the lens from the pocket top aimed down the wall.
        p = [(xc + 0.05, y, z_bottom + cove_rise - 0.03) for (_, y) in resample([(0, y1), (0, y0)], 0.25)]
        led = _led_strip(name + ".led", p, led_lm_per_m, kelvin, 180.0 - tilt_deg - 15.0, root, collection)
    # end returns: veneered end faces closing the bulkhead between the face and the back wall
    for (px, py), sgn in ((face[0], -1), (face[-1], 1)):
        bm = bmesh.new()
        uvl = bm.loops.layers.uv.new("UVMap")
        q = [(px, py, z_bottom), (back_x, py, z_bottom), (back_x, py, z_ceiling), (px, py, z_ceiling)]
        f = bm.faces.new([bm.verts.new(v) for v in (q if sgn > 0 else q[::-1])])
        for lp in f.loops:
            lp[uvl].uv = (lp.vert.co.x, lp.vert.co.z)
        _mesh_from_bm(name + ".end", bm, [veneer], root, collection)
    for (x, y) in dls:
        downlight((x, y, z_bottom), collection=collection, parent=root, lumens=dl_lumens, kelvin=3000.0,
                  aperture_d=0.085, flange_d=0.11, depth=0.06)
    root["sfo_kind"] = "m3_buffet_bulkhead"
    root["edge_path"] = [list(p) for p in face]
    root["apron"] = ceiling_apron
    root["footprint"] = [list(p) for p in (face[::3] + [(back_x, face[-1][1]), (back_x, face[0][1])])]
    root["downlights"] = len(dls)
    root["led_total_lm"] = float(led["total_lumens"]) if led else 0.0
    return root


# =================================================================================================================
# 4. Ceiling fixtures (generic; no text other than EXIT)
# =================================================================================================================
def _fixture_root(name, location, rotation_z, collection, parent):
    r = _root(name, location, rotation_z, collection)
    if parent is not None:
        r.parent = parent
        r.matrix_parent_inverse = Matrix.Identity(4)
    return r


def downlight(location, rotation_z=0.0, collection=None, seed=0, parent=None, lumens=900.0, kelvin=3000.0,
              aperture_d=0.085, flange_d=0.11, depth=0.06, trim_mat=None, name="m3_downlight"):
    """Recessed LED downlight: lighting_physical.downlight_fixture (simulated-reflector IES, real trim, regressed
    lens) at `location` on the ceiling plane. The ceiling needs a real opening (the builders here cut them).
    trim_mat swaps the flange finish (e.g. bronze in the dark plaster)."""
    r = _fixture_root(name, location, rotation_z, collection, parent)
    if LP is None:
        return r
    d = LP.downlight_fixture((0.0, 0.0, 0.0), lumens=lumens, kelvin=kelvin, aperture_d=aperture_d, depth=depth,
                             flange_d=flange_d, name=name, collection=_collection(collection))
    for k in ("light", "trim", "lens"):
        _adopt(d[k], r, collection)
    if trim_mat is not None:
        d["trim"].data.materials[0] = trim_mat
    r["sfo_kind"] = "m3_downlight"
    return r


def round_speaker(location, rotation_z=0.0, collection=None, seed=0, parent=None, d=0.235, name="m3_speaker"):
    """Flush in-ceiling speaker: thin white bevelled ring (4 mm proud) and a slightly domed micro-perforated
    white steel grille; the darker woofer cone ghosts through the grille (IMG_4987/4978)."""
    r = _fixture_root(name, location, rotation_z, collection, parent)
    R = d / 2
    ring = [(R - 0.012, -0.0005, 0), (R - 0.011, -0.0035, 0), (R - 0.006, -0.0045, 0), (R - 0.001, -0.0035, 0),
            (R, -0.0008, 0), (R + 0.0005, 0.0, 0)]
    lathe(name + ".ring", ring, [_mat("plastic_white")], r, collection, seg=72)
    gr = [(0.0, -0.0028, 0), (R * 0.5, -0.0024, 0), (R - 0.012, -0.0012, 0), (R - 0.012, -0.0005, 0)]
    lathe(name + ".grille", gr, [mat_grille_white()], r, collection, seg=72)
    # woofer ghost (seen only through the holes): dark cone behind
    cone = [(0.0, 0.03, 0), (R * 0.7, 0.012, 0), (R - 0.014, 0.004, 0)]
    lathe(name + ".cone", cone, [_plain("m3_cone_dark", "202020", 0.8)], r, collection, seg=48)
    r["sfo_kind"] = "m3_speaker"
    return r


def smoke_detector(location, rotation_z=0.0, collection=None, seed=0, parent=None, d=0.135, name="m3_smoke"):
    """Ceiling smoke detector: base ring, louvred chamber skirt (12 vertical vent slots as geometry), domed
    cap with a centre lens, and a small status LED (red, faint emission)."""
    r = _fixture_root(name, location, rotation_z, collection, parent)
    R = d / 2
    body = [(R, 0.0, 0), (R, -0.006, 0), (R - 0.002, -0.010, 0), (R - 0.012, -0.012, 0),      # base
            (R - 0.016, -0.014, 0), (R - 0.016, -0.034, 0),                                      # vent skirt
            (R - 0.014, -0.036, 0), (R * 0.55, -0.044, 0), (R * 0.22, -0.047, 0), (0.0, -0.048, 0)]
    lathe(name + ".body", body[::-1], [_mat("plastic_white")], r, collection, seg=64)
    # vent slots: dark recessed windows on the skirt
    bm = bmesh.new()
    for k in range(12):
        a = 2 * math.pi * k / 12
        c, s = math.cos(a), math.sin(a)
        t = Vector((-s, c, 0))
        rr = R - 0.0158
        p = Vector((c * rr, s * rr, 0))
        w = 0.008
        vs = [bm.verts.new(p + t * sx + Vector((0, 0, sz))) for sx, sz in
              ((-w, -0.016), (w, -0.016), (w, -0.031), (-w, -0.031))]
        bm.faces.new(vs)
    _mesh_from_bm(name + ".vents", bm, [_plain("m3_vent_dark", "161616", 0.9)], r, collection)
    led = lathe(name + ".led", [(0.0, -0.0485, 0), (0.0018, -0.0482, 0)], [_emitter("m3_led_red", 650.0, 0.0)],
                r, collection, location=(R * 0.4, 0.0, 0.0), seg=12)
    m = led.data.materials[0]
    try:
        m.node_tree.nodes["Emission"].inputs[0].default_value = (1.0, 0.05, 0.02, 1.0)
        m.node_tree.nodes["Emission"].inputs[1].default_value = 3.0
    except Exception:
        pass
    r["sfo_kind"] = "m3_smoke_detector"
    return r


def sprinkler(location, rotation_z=0.0, collection=None, seed=0, parent=None, kind="concealed", name="m3_sprinkler"):
    """Fire sprinkler. 'concealed': flat white cover plate (70 mm) with its 3 mm gap ring (IMG_4978/4987 discs);
    'pendent': chrome escutcheon, frame arms, red glass bulb and deflector."""
    r = _fixture_root(name, location, rotation_z, collection, parent)
    if kind == "concealed":
        cup = [(0.0, -0.0042, 0), (0.033, -0.0042, 0), (0.035, -0.0030, 0), (0.035, -0.0015, 0)]
        lathe(name + ".plate", cup, [_mat("plastic_white")], r, collection, seg=48)
        gap = [(0.0355, -0.0005, 0), (0.0385, -0.0005, 0)]
        lathe(name + ".gap", gap, [_plain("m3_gap_dark", "111111", 0.9)], r, collection, seg=48)
    else:
        esc = [(0.0, -0.012, 0), (0.012, -0.012, 0), (0.028, -0.004, 0), (0.038, 0.0, 0)]
        lathe(name + ".escutcheon", esc, [_mat("metal_chrome")], r, collection, seg=48)
        body = [(0.0, -0.05, 0), (0.016, -0.05, 0), (0.016, -0.048, 0), (0.004, -0.046, 0), (0.004, -0.012, 0)]
        lathe(name + ".deflector", body, [_mat("metal_chrome")], r, collection, seg=32)
        bulb = [(0.0, -0.040, 0), (0.0025, -0.036, 0), (0.0025, -0.020, 0), (0.0, -0.016, 0)]
        lathe(name + ".bulb", bulb[::-1], [_plain("m3_bulb_red", "c41a10", 0.05)], r, collection, seg=16)
    r["sfo_kind"] = "m3_sprinkler"
    return r


def slot_diffuser(location, rotation_z=0.0, collection=None, seed=0, parent=None, length=1.20, slots=2,
                  slot_w=0.019, name="m3_slot_diffuser"):
    """Linear slot diffuser (the black slots of IMG_4987): a narrow black anodised flange frame flush with the
    drywall, `slots` throats separated by 3 mm mullions, each throat with a pattern-controller blade visible
    inside and the dark plenum behind. Long axis = local x."""
    r = _fixture_root(name, location, rotation_z, collection, parent)
    black = _plain("m3_anod_black", "121212", 0.45, metallic=0.6)
    deep = _plain("m3_plenum_black", "050505", 1.0)
    W = slots * slot_w + (slots - 1) * 0.003 + 2 * 0.006
    L = length
    bm = bmesh.new()
    # flange: outer rim 0.006 wide all round, flush (z -0.001), mullions
    def box(x0, x1, y0, y1, z0, z1):
        res = bmesh.ops.create_cube(bm, size=1.0)
        for v in res["verts"]:
            v.co = Vector((x0 + (v.co.x + 0.5) * (x1 - x0), y0 + (v.co.y + 0.5) * (y1 - y0),
                           z0 + (v.co.z + 0.5) * (z1 - z0)))
    box(-L / 2, L / 2, -W / 2, -W / 2 + 0.006, -0.0012, 0.03)
    box(-L / 2, L / 2, W / 2 - 0.006, W / 2, -0.0012, 0.03)
    box(-L / 2, -L / 2 + 0.006, -W / 2, W / 2, -0.0012, 0.03)
    box(L / 2 - 0.006, L / 2, -W / 2, W / 2, -0.0012, 0.03)
    y = -W / 2 + 0.006
    for s in range(slots):
        y += slot_w
        if s < slots - 1:
            box(-L / 2, L / 2, y, y + 0.003, -0.0004, 0.03)
            y += 0.003
    _mesh_from_bm(name + ".frame", bm, [black], r, collection)
    # pattern controller blades (angled) + plenum
    bm = bmesh.new()
    y = -W / 2 + 0.006
    for s in range(slots):
        yc = y + slot_w / 2
        res = bmesh.ops.create_cube(bm, size=1.0)
        for v in res["verts"]:
            v.co = Vector((v.co.x * (L - 0.016), yc + v.co.y * 0.0012 + v.co.z * 0.006, 0.012 + v.co.z * 0.012))
        y += slot_w + 0.003
    _mesh_from_bm(name + ".blades", bm, [black], r, collection)
    bm = bmesh.new()
    vs = [bm.verts.new((sx * L / 2, sy * W / 2, 0.05)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    bm.faces.new(vs)
    _mesh_from_bm(name + ".plenum", bm, [deep], r, collection)
    r["sfo_kind"] = "m3_slot_diffuser"
    r["cutout"] = [L + 0.002, W + 0.002]
    return r


def exit_sign(location, rotation_z=0.0, collection=None, seed=0, parent=None, color="green", style="edge_lit",
              arrow=None, letter_h=0.152, mount="ceiling", drop=0.0, name="m3_exit_sign"):
    """Generic exit sign; the only text is EXIT (152 mm letters, code minimum).
    style 'edge_lit': brushed aluminium canopy housing at the ceiling, a 6 mm clear acrylic panel hanging from it
    with the letters (and optional chevron arrow) etched and glowing; 'box': white thermoplastic box with a
    stencil face. color 'green' | 'red'. Faces local -y and +y (double faced). location = ceiling point."""
    r = _fixture_root(name, location, rotation_z, collection, parent)
    rgb = {"green": (0.05, 1.0, 0.18, 1.0), "red": (1.0, 0.04, 0.02, 1.0)}[color]
    glow = bpy.data.materials.get(f"m3_exit_glow_{color}")
    if glow is None:
        glow = _emitter(f"m3_exit_glow_{color}", 6500.0, 1.0)
        em = glow.node_tree.nodes.get("Emission")
        em.inputs[0].default_value = rgb
        em.inputs[1].default_value = 12.0
    alu = _plain("m3_alu_brushed", "c8c8c6", 0.28, metallic=1.0)
    pw, ph = 0.33, 0.20
    z0 = -drop
    bm = bmesh.new()
    res = bmesh.ops.create_cube(bm, size=1.0)
    housing_h = 0.045 if style == "edge_lit" else ph + 0.02
    for v in res["verts"]:
        v.co = Vector((v.co.x * (pw + 0.02), v.co.y * 0.05, z0 - housing_h / 2 + v.co.z * housing_h))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.003, segments=2, affect="EDGES")
    _mesh_from_bm(name + ".housing", bm, [alu if style == "edge_lit" else _mat("plastic_white")], r, collection,
                  smooth_angle=40)
    # text
    cu = bpy.data.curves.new(name + ".txt", "FONT")
    cu.body = "EXIT"
    cu.size = letter_h / 0.72
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.extrude = 0.0006
    try:
        cu.font = bpy.data.fonts.load("<builtin>")
    except Exception:
        pass
    txt = bpy.data.objects.new(name + ".txt", cu)
    _collection(collection).objects.link(txt)
    txt.rotation_euler = (math.pi / 2, 0, 0)
    txt.location = (0.0, 0.0, z0 - housing_h - ph / 2 - 0.004 if style == "edge_lit" else z0 - housing_h / 2)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(txt.evaluated_get(dg))
    mw = txt.matrix_world.copy() if txt.parent is None else txt.matrix_basis.copy()
    bpy.data.objects.remove(txt)
    me.transform(Matrix.Translation((0, 0, 0)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    zc = z0 - housing_h - ph / 2 - 0.004 if style == "edge_lit" else z0 - housing_h / 2
    me.transform(Matrix.Translation((0, 0, zc)))
    me.materials.clear()
    me.materials.append(glow)
    to = bpy.data.objects.new(name + ".letters", me)
    _adopt(to, r, collection)
    to.location = (0, 0, 0)
    if arrow:
        s = 1 if arrow == "right" else -1
        bm = bmesh.new()
        for k in range(2):
            x0 = s * (pw / 2 - 0.035 - k * 0.022)
            pts = [(x0 - s * 0.012, 0.03), (x0, 0.0), (x0 - s * 0.012, -0.03), (x0 - s * 0.02, -0.03),
                   (x0 - s * 0.008, 0.0), (x0 - s * 0.02, 0.03)]
            vs = [bm.verts.new((px, 0.0, zc + pz)) for px, pz in pts]
            bm.faces.new(vs)
        _mesh_from_bm(name + ".chevrons", bm, [glow], r, collection)
    if style == "edge_lit":
        acr = bpy.data.materials.get("m3_acrylic")
        if acr is None:
            acr, t = _new("m3_acrylic")
            t.set(Base_Color=(0.95, 1.0, 0.97, 1.0), Roughness=0.02, Transmission_Weight=1.0, IOR=1.49)
            # tint by edge light
            t.set(Emission_Color=rgb, Emission_Strength=0.08)
        bm = bmesh.new()
        res = bmesh.ops.create_cube(bm, size=1.0)
        for v in res["verts"]:
            v.co = Vector((v.co.x * pw, v.co.y * 0.006, zc + v.co.z * ph))
        ob = _mesh_from_bm(name + ".panel", bm, [acr], r, collection)
        ob.visible_shadow = False
        # small light so the sign glows on its surroundings (green spill)
        ld = bpy.data.lights.new(name + ".spill", "AREA")
        ld.shape = "RECTANGLE"
        ld.size, ld.size_y = pw * 0.8, ph * 0.6
        ld.energy = 0.25
        ld.color = rgb[:3]
        for sgn in (1, -1):
            lo = bpy.data.objects.new(name + ".spill", ld)
            lo.location = (0, sgn * 0.004, zc)
            lo.rotation_euler = (-sgn * math.pi / 2, 0, 0)
            _adopt(lo, r, collection)
            lo.location = (0, sgn * 0.004, zc)
    r["sfo_kind"] = "m3_exit_sign"
    return r


# =================================================================================================================
# 5. Flat white ceilings with real openings
# =================================================================================================================
def flat_ceiling(outline, holes=(), z=3.0, collection=None, seed=0, fixture_holes=(), name="m3_flat_ceiling",
                 location=(0.0, 0.0, 0.0), rotation_z=0.0):
    """White painted drywall ceiling: plan `outline` minus `holes` (feature footprints: ovals, coffer field,
    soffits) minus round `fixture_holes` [(x, y, r)], at height z, facing down. Uses shapely (if installed) for
    the polygon booleans, else requires non-overlapping holes inside the outline."""
    root = _root(name, location, rotation_z, collection)
    paint = mat_ceiling_paint()
    try:
        from shapely.geometry import Polygon, Point
        from shapely.ops import unary_union
        poly = Polygon(outline).buffer(0)
        cut = [Polygon(h).buffer(0) for h in holes] + [Point(x, y).buffer(r, 16) for (x, y, r) in fixture_holes]
        if cut:
            poly = poly.difference(unary_union(cut))
        geoms = list(poly.geoms) if hasattr(poly, "geoms") else [poly]
        for i, g in enumerate(geoms):
            if g.area < 0.01:
                continue
            g = g.simplify(0.002)
            ext = list(g.exterior.coords)[:-1]
            ints = [list(r.coords)[:-1] for r in g.interiors]
            fill(f"{name}.{i:02d}", ext, z, paint, root, collection, holes=ints)
    except ImportError:
        fill(name + ".00", outline, z, paint, root, collection,
             holes=list(holes) + [circle(x, y, r, 24) for (x, y, r) in fixture_holes])
    root["sfo_kind"] = "m3_flat_ceiling"
    return root


def ellipse_loop(centre, axes, grow=0.0, seg=160):
    cx, cy = centre
    return [(cx + (axes[0] + grow) * math.cos(2 * math.pi * k / seg),
             cy + (axes[1] + grow) * math.sin(2 * math.pi * k / seg)) for k in range(seg)]


def scatter_fixtures(region, avoid=(), spacing=3.0, seed=0, kinds=None):
    """Plan layout of ceiling devices over `region` (polygon) away from `avoid` polygons: a jittered grid
    (devices on a ceiling follow the grid of the drywall framing, with small field adjustments).
    kinds = [(kind, every_nth, offset)] -> list of (kind, x, y)."""
    try:
        from shapely.geometry import Polygon, Point
        from shapely.ops import unary_union
    except ImportError:
        return []
    rng = random.Random(seed)
    reg = Polygon(region).buffer(-0.35)
    av = unary_union([Polygon(a).buffer(0.25) for a in avoid]) if avoid else None
    kinds = kinds or [("speaker", 3, 0), ("smoke", 5, 2), ("sprinkler", 1, 0), ("slot", 4, 1)]
    minx, miny, maxx, maxy = reg.bounds
    out = []
    i = 0
    y = miny + spacing / 2
    while y < maxy:
        x = minx + spacing / 2
        while x < maxx:
            px, py = x + rng.uniform(-0.12, 0.12), y + rng.uniform(-0.12, 0.12)
            p = Point(px, py)
            if reg.contains(p) and (av is None or not av.contains(p)):
                for kind, every, off in kinds:
                    if (i + off) % every == 0:
                        dx = {"sprinkler": 0.0, "speaker": 0.6, "smoke": -0.6, "slot": 0.0}[kind]
                        dy = {"sprinkler": 0.0, "speaker": 0.5, "smoke": -0.4, "slot": 1.0}[kind]
                        q = Point(px + dx, py + dy)
                        if reg.contains(q) and (av is None or not av.contains(q)):
                            out.append((kind, px + dx, py + dy))
                i += 1
            x += spacing
        y += spacing
    return out


# =================================================================================================================
# 6. install(): the whole main room at the M0 plan positions
# =================================================================================================================
def install(collection=None, seed=3, plan=None, fixtures=True, lights=True, ceiling=True):
    """Build every M3 element at the M0 positions (plan frame). Returns a dict of roots.
    lights=False skips LED/downlight emitters (geometry only) - handy for M28 lookdev passes."""
    P = dict(PLAN)
    if plan:
        P.update(plan)
    zc = P["z_ceiling"]
    out = {}
    lm = (lambda v: v) if lights else (lambda v: 0.0)
    fc = P["fireplace"]
    out["oval_cove"] = oval_cove(location=(fc["centre"][0], fc["centre"][1], 0.0), a=fc["axes"][0],
                                 b=fc["axes"][1], z_ceiling=zc, collection=collection, seed=seed,
                                 led="both" if lights else None)
    mu = P["mural"]
    out["mural_soffit"] = mural_soffit(location=(mu["x0"], mu["y_wall"], 0.0), length=mu["x1"] - mu["x0"],
                                       z_ceiling=zc, collection=collection, seed=seed + 4,
                                       led_lm_per_m=lm(330.0), downlights=lights)
    out["buffet_bulkhead"] = buffet_bulkhead(z_ceiling=zc, collection=collection, seed=seed + 8,
                                             led_lm_per_m=lm(600.0), grazer=lights, downlights=lights)
    if not ceiling:
        return out

    def world(root, key):
        mw = root.matrix_world
        return [tuple((mw @ Vector((p[0], p[1], 0.0)))[:2]) for p in root[key]]
    holes = [
        ellipse_loop(P["big_oval"]["centre"], P["big_oval"]["axes"], P["oval_band_w"]),
        ellipse_loop(P["second_oval"]["centre"], P["second_oval"]["axes"], P["oval_band_w"]),
    ]
    x0, x1, y0, y1 = P["coffer_rect"]
    holes.append([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    bpy.context.view_layer.update()
    holes.append(world(out["oval_cove"], "apron_outline"))
    # the soffit/bulkhead sweeps carry their own ceiling aprons: cut their footprints grown by the apron
    try:
        from shapely.geometry import Polygon
        for key in ("mural_soffit", "buffet_bulkhead"):
            r = out[key]
            ep = r["edge_path"]
            strip = ep + offset(ep, r["apron"] - 0.002)[::-1]       # the sweep's own ceiling apron
            loc = [tuple(p) for p in strip]
            pg = Polygon(world(r, "footprint")).buffer(0).union(Polygon(
                [tuple((r.matrix_world @ Vector((p[0], p[1], 0.0)))[:2]) for p in loc]).buffer(0))
            pg = pg.buffer(0.001).buffer(-0.001)
            g = max(pg.geoms, key=lambda q: q.area) if hasattr(pg, "geoms") else pg
            holes.append(list(g.exterior.coords)[:-1])
    except ImportError:
        pass
    devices = []
    if fixtures:
        devices = scatter_fixtures(P["room_outline"], holes, spacing=3.0, seed=seed)
    fh = []
    for kind, x, y in devices:
        if kind == "speaker":
            fh.append((x, y, 0.118))
    dev_root = _root("m3_ceiling_devices", (0, 0, 0), 0.0, collection)
    for kind, x, y in devices:
        loc = (x, y, zc)
        if kind == "speaker":
            round_speaker(loc, collection=collection, parent=dev_root)
        elif kind == "smoke":
            smoke_detector(loc, collection=collection, parent=dev_root)
        elif kind == "sprinkler":
            sprinkler(loc, collection=collection, parent=dev_root)
        elif kind == "slot":
            slot_diffuser(loc, rotation_z=0.0, collection=collection, parent=dev_root)
    # the white band between the mural soffit and the coffer fascia (IMG_4987): a service line of long slots,
    # speakers, smoke detectors and sprinklers running along it
    yb0 = P["mural"]["y_wall"] + 2.15 + 0.35
    yb1 = P["coffer_rect"][2]
    if yb1 - yb0 > 0.8:
        yc = 0.5 * (yb0 + yb1)
        x = P["mural"]["x1"] - 1.2
        k = 0
        while x > P["mural"]["x0"] + 1.0:
            slot_diffuser((x, yc + 0.35, zc), collection=collection, parent=dev_root, length=1.5)
            round_speaker((x - 1.25, yc - 0.25, zc), collection=collection, parent=dev_root)
            if k % 2 == 0:
                smoke_detector((x - 1.9, yc - 0.45, zc), collection=collection, parent=dev_root)
            sprinkler((x + 1.1, yc - 0.3, zc), collection=collection, parent=dev_root)
            fh.append((x - 1.25, yc - 0.25, 0.118))
            x -= 3.3
            k += 1
    # exit signs: back wall exit (M0 sight line), over the stair-top exit path, at the kitchen end of the bar
    for (x, y, rz) in ((-0.06, 17.3, 0.0), (6.6, 0.9, math.pi / 2), (-9.4, 20.6, 0.0)):
        exit_sign((x, y, zc), rotation_z=rz, collection=collection, parent=dev_root)
    out["ceiling"] = flat_ceiling(P["room_outline"], holes, z=zc, collection=collection, fixture_holes=fh)
    out["devices"] = dev_root
    dev_root["count"] = len(devices) + 3
    return out
