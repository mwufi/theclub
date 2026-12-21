"""
main_bar_counter.py  --  SFO Club main room, brief M7: the bar die and top.

What it builds (all real geometry, metres, z up, guest side = local -Y like the asset library):

  * a bar PATH: a curved return at the kitchen end (end A), a long straight run, and a square or curved
    end at the window end (end B).  Everything below is swept / laid out along that path, so the same
    builder makes a straight bar, a J bar or a U-ended bar.
  * the die cladding: 3D "tumbling blocks" hex tile.  Every tile is a separate island: a cube-corner relief
    (apex proud, three planar rhombus faces, rim at alternating depths so neighbours meet seamlessly), with
    real side walls, a rolled glaze edge (bevel), per-tile depth / tilt / tone jitter, recessed grout that
    follows the relief, and clean cut tiles at the top, the toe and the ends.  Tiles bend with the curve.
  * the black stone top: polished absolute-black granite slab swept with an eased (rounded) nose profile,
    thickness 50 mm, overhanging the die.
  * the black apron band under the top, with a downward LED strip that washes the tile (the bright top
    rows in IMG_4991), power / USB modules set into it, and J bag hooks.
  * the recessed toe kick with its trim angle and a warm LED floor glow.
  * a foot rail (satin black over brass, worn bright where shoes rest), die-mounted brackets, elbows and caps.
  * a corner trim at a square end, the carcass behind the tile, and a simple bartender-side underbar
    (black cabinets, stainless work ledge and kick).

Public API
----------
    import main_bar_counter as BC
    root = BC.build_bar_counter(location=(x, y, 0), rotation_z=0.0, collection=None, seed=7, **params)
    BC.DEFAULTS        # every parameter with its default
    BC.bar_path(**params) -> BarPath   # the front (tile plane) path, for placing stools (M10) and the floor strip (M5)
    BC.stool_positions(root_or_params) -> list of (x, y, heading) in WORLD space, guest side, for M10 stools

The root is an Empty at `location` (floor level), rotated by `rotation_z`.  Local frame: the straight
front runs along +X from x=0 (where end A's curve starts) to x=length, tile face at y=0, guest side -Y.
All parts are children with identity local transforms, so object-space materials stay at real scale.
"""
import math
import bpy
import bmesh
import numpy as np

# --------------------------------------------------------------------------------------------- params
DEFAULTS = dict(
    length=9.6,            # straight run of the front (m)
    end_a="curve",         # kitchen end: "curve" | "square" | "none"
    radius_a=0.70,         # radius of the curved return at end A, measured at the tile face
    angle_a=90.0,          # degrees the front turns back toward the bartender side
    tail_a=0.30,           # straight die after the curve (runs into the wall / column)
    end_b="square",        # window end: "curve" | "square" | "none"
    radius_b=0.70,
    angle_b=90.0,
    tail_b=0.30,
    height=1.07,           # top surface height
    top_thick=0.05,        # stone slab thickness
    overhang=0.25,         # nose beyond the tile face (guest knee space)
    top_depth=0.64,        # full depth of the stone top
    nose_r_top=0.012,      # eased nose radii
    nose_r_bot=0.006,
    apron_h=0.09,          # black band under the top
    apron_out=0.050,       # apron face proud of the tile plane
    toe_h=0.10,            # toe-kick height
    toe_depth=0.075,       # toe-kick recess behind the tile plane
    die_depth=0.46,        # die carcass depth behind the tile plane
    hex_r=0.050,           # tile hexagon circumradius (pointy-top); 0.05 -> 87 mm across flats
    relief=0.50,           # apex height as a fraction of hex_r (cube corner = 0.5..0.6 reads strongly)
    gap=0.0022,            # grout joint width
    grout_recess=0.0015,
    tile_jitter=1.0,       # scales the per-tile depth/tilt/tone randomness
    palette="tri",         # "tri": white / grey / charcoal glazed faces (classic tumbling blocks, matches IMG_4992) | "white": one glaze
    glaze_color="e7e5df",
    grout_color="a9a7a1",
    led_kelvin=2400.0,
    led_wash_w_per_m=22.0,  # emission strength of the 16 mm apron wash strip (~1000 lm/m)
    toe_led=True,
    toe_led_strength=2.0,
    foot_rail=True,
    rail_h=0.20, rail_out=0.19, rail_r=0.0254,
    rail_bracket_pitch=1.25,
    stool_pitch=0.62,      # used for outlets / hooks / stool_positions
    stool_margin=0.45,
    outlets_every=2,       # one power/USB module per N stools
    hooks=True,
    underbar=True,
    underbar_depth=0.62,   # bartender-side work zone behind the die (straight run only)
    bevel=True,            # rolled glaze edge on each tile (Bevel modifier)
)


# --------------------------------------------------------------------------------------------- path
class BarPath:
    """Planar path of the tile face.  eval(s) -> P (k,2), N (k,2) outward (guest side) unit normals."""

    def __init__(self, segs):
        self.segs = segs  # list of dicts
        self.lens = []
        for sg in segs:
            if sg["kind"] == "line":
                self.lens.append(float(np.linalg.norm(np.subtract(sg["p1"], sg["p0"]))))
            else:
                self.lens.append(abs(sg["phi1"] - sg["phi0"]) * sg["r"])
        self.cum = np.concatenate([[0.0], np.cumsum(self.lens)])
        self.total = float(self.cum[-1])

    def eval(self, s):
        s = np.atleast_1d(np.asarray(s, dtype=float))
        P = np.zeros((len(s), 2))
        N = np.zeros((len(s), 2))
        idx = np.clip(np.searchsorted(self.cum, s, side="right") - 1, 0, len(self.segs) - 1)
        for k, sg in enumerate(self.segs):
            m = idx == k
            if not m.any():
                continue
            t = (s[m] - self.cum[k])
            if sg["kind"] == "line":
                p0 = np.array(sg["p0"]); p1 = np.array(sg["p1"])
                d = (p1 - p0) / max(self.lens[k], 1e-9)
                P[m] = p0 + np.outer(t, d)
                N[m] = np.array([d[1], -d[0]])
            else:
                sgn = 1.0 if sg["phi1"] > sg["phi0"] else -1.0
                phi = sg["phi0"] + sgn * t / sg["r"]
                c = np.array(sg["c"])
                u = np.stack([np.cos(phi), np.sin(phi)], 1)
                P[m] = c + sg["r"] * u
                N[m] = u if sgn > 0 else -u
        return P, N

    def samples(self, step=0.02, s0=None, s1=None):
        s0 = 0.0 if s0 is None else s0
        s1 = self.total if s1 is None else s1
        pts = [s0, s1]
        for k, sg in enumerate(self.segs):
            n = max(1, int(math.ceil(self.lens[k] / (step if sg["kind"] == "arc" else 1e9))))
            pts += list(np.linspace(self.cum[k], self.cum[k + 1], n + 1))
        s = np.unique(np.round(np.clip(pts, s0, s1), 9))
        return s


def bar_path(ext_a=0.0, ext_b=0.0, **params):
    """Tile-face path.  ext_a / ext_b extend square ends along the run (used by the top and the rail)."""
    p = dict(DEFAULTS); p.update(params)
    L = p["length"]
    segs = []
    if p["end_a"] == "curve":
        r = p["radius_a"]; a = math.radians(p["angle_a"])
        phi0 = -math.pi / 2 - a
        c = (0.0, r)
        start = (c[0] + r * math.cos(phi0), c[1] + r * math.sin(phi0))
        if p["tail_a"] > 0:
            # tail runs from the wall INTO the arc start, along the arc tangent
            t = (-math.sin(phi0), math.cos(phi0))  # travel direction at phi0 (phi increasing)
            segs.append(dict(kind="line", p0=(start[0] - t[0] * p["tail_a"], start[1] - t[1] * p["tail_a"]), p1=start))
        segs.append(dict(kind="arc", c=c, r=r, phi0=phi0, phi1=-math.pi / 2))
        segs.append(dict(kind="line", p0=(0.0, 0.0), p1=(L, 0.0)))
    else:
        segs.append(dict(kind="line", p0=(-ext_a, 0.0), p1=(L, 0.0)))
    if p["end_b"] == "curve":
        r = p["radius_b"]; a = math.radians(p["angle_b"])
        c = (L, r)
        segs.append(dict(kind="arc", c=c, r=r, phi0=-math.pi / 2, phi1=-math.pi / 2 + a))
        if p["tail_b"] > 0:
            phi1 = -math.pi / 2 + a
            e = (c[0] + r * math.cos(phi1), c[1] + r * math.sin(phi1))
            t = (-math.sin(phi1), math.cos(phi1))
            segs.append(dict(kind="line", p0=e, p1=(e[0] + t[0] * p["tail_b"], e[1] + t[1] * p["tail_b"])))
    elif ext_b > 0:
        last = segs[-1]
        segs[-1] = dict(kind="line", p0=last["p0"], p1=(L + ext_b, 0.0))
    return BarPath(segs)


# --------------------------------------------------------------------------------------------- mesh builder
class MB:
    """Accumulates verts / faces / per-face material index and float attributes."""

    def __init__(self):
        self.v = []
        self.f = []
        self.mi = []
        self.fattr = {}

    def add(self, verts, faces, mi=0, **attrs):
        o = len(self.v)
        self.v.extend([tuple(map(float, x)) for x in verts])
        for fc in faces:
            self.f.append(tuple(i + o for i in fc))
            self.mi.append(mi)
        for k in set(list(self.fattr.keys()) + list(attrs.keys())):
            arr = self.fattr.setdefault(k, [0.0] * (len(self.f) - len(faces)))
            val = attrs.get(k, 0.0)
            if np.ndim(val) == 0:
                arr.extend([float(val)] * len(faces))
            else:
                arr.extend([float(x) for x in val])
        return o

    def box(self, c, size, mi=0, rotz=0.0, M=None):
        cx, cy, cz = c
        sx, sy, sz = (size[0] / 2, size[1] / 2, size[2] / 2)
        vs = np.array([[x, y, z] for z in (-sz, sz) for y in (-sy, sy) for x in (-sx, sx)])
        cr, sr = math.cos(rotz), math.sin(rotz)
        vs = vs @ np.array([[cr, sr, 0], [-sr, cr, 0], [0, 0, 1]]) + np.array([cx, cy, cz])
        if M is not None:
            vs = _xf(M, vs)
        F = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
        return self.add(vs, F, mi)

    def tube(self, pts, r, seg=12, mi=0, cap=True):
        pts = np.asarray(pts, float)
        n = len(pts)
        T = np.gradient(pts, axis=0)
        T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-12
        ref = np.array([0, 0, 1.0]) if abs(T[0][2]) < 0.9 else np.array([1.0, 0, 0])
        U = np.cross(T[0], ref); U /= np.linalg.norm(U)
        rings = []
        for i in range(n):
            if i > 0:  # parallel transport
                U = U - T[i] * np.dot(U, T[i]); U /= np.linalg.norm(U) + 1e-12
            V = np.cross(T[i], U)
            ang = np.linspace(0, 2 * math.pi, seg, endpoint=False)
            rings.append(pts[i] + r * (np.outer(np.cos(ang), U) + np.outer(np.sin(ang), V)))
        vs = np.concatenate(rings)
        F = []
        for i in range(n - 1):
            for j in range(seg):
                a = i * seg + j; b = i * seg + (j + 1) % seg
                F.append((a, b, b + seg, a + seg))
        if cap:
            F.append(tuple(range(seg - 1, -1, -1)))
            F.append(tuple((n - 1) * seg + j for j in range(seg)))
        return self.add(vs, F, mi)

    def cyl(self, p0, p1, r, seg=24, mi=0):
        return self.tube([p0, p1], r, seg, mi)

    def object(self, name, mats, coll, parent, smooth=False, merge=0.0):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        me.update()
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", self.mi)
        for k, arr in self.fattr.items():
            at = me.attributes.new(k, "FLOAT", "FACE")
            at.data.foreach_set("value", arr)
        if smooth:
            me.shade_smooth()
        if merge > 0:
            bm = bmesh.new(); bm.from_mesh(me)
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=merge)
            bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        ob.parent = parent
        return ob


def _xf(M, pts):
    pts = np.asarray(pts, float)
    return pts @ np.asarray(M)[:3, :3].T + np.asarray(M)[:3, 3]


def _frame(path, s, n=0.0, z=0.0):
    """4x4 matrix: local x = along path, local y = INTO the bar (-N), local z = up; origin at P(s)+n*N, z."""
    P, N = path.eval([s])
    P = P[0]; N = N[0]
    T = np.array([-N[1], N[0]])  # travel direction (N = rotate(T, -90))
    M = np.eye(4)
    M[:3, 0] = [T[0], T[1], 0]
    M[:3, 1] = [-N[0], -N[1], 0]
    M[:3, 2] = [0, 0, 1]
    M[:3, 3] = [P[0] + n * N[0], P[1] + n * N[1], z]
    return M


def sweep(mb, path, profile, s0=None, s1=None, step=0.02, mi=0, caps=True):
    """Sweep a closed (n, z) profile (CCW when seen with +n to the right, +z up) along path."""
    s = path.samples(step, s0, s1)
    P, N = path.eval(s)
    prof = np.asarray(profile, float)
    m = len(prof)
    V = []
    for i in range(len(s)):
        V.append(np.column_stack([P[i, 0] + prof[:, 0] * N[i, 0], P[i, 1] + prof[:, 0] * N[i, 1], prof[:, 1]]))
    V = np.concatenate(V)
    F = []
    for i in range(len(s) - 1):
        for j in range(m):
            a = i * m + j; b = i * m + (j + 1) % m
            F.append((a, a + m, b + m, b))
    if caps:
        F.append(tuple(range(m)))
        F.append(tuple((len(s) - 1) * m + j for j in range(m - 1, -1, -1)))
    return mb.add(V, F, mi)


def rounded_rect_profile(n0, n1, z0, z1, r_top_front=0.0, r_bot_front=0.0, seg=6):
    """(n,z) loop: back-bottom -> front-bottom (rounded) -> front-top (rounded) -> back-top.  Front = n1."""
    pts = [(n0, z0)]
    if r_bot_front > 0:
        c = (n1 - r_bot_front, z0 + r_bot_front)
        for k in range(seg + 1):
            a = -math.pi / 2 + k * (math.pi / 2) / seg
            pts.append((c[0] + r_bot_front * math.cos(a), c[1] + r_bot_front * math.sin(a)))
    else:
        pts.append((n1, z0))
    if r_top_front > 0:
        c = (n1 - r_top_front, z1 - r_top_front)
        for k in range(seg + 1):
            a = k * (math.pi / 2) / seg
            pts.append((c[0] + r_top_front * math.cos(a), c[1] + r_top_front * math.sin(a)))
    else:
        pts.append((n1, z1))
    pts.append((n0, z1))
    return pts


# --------------------------------------------------------------------------------------------- tiles
def _clip(poly, attr, lo, hi, axis):
    """Sutherland-Hodgman against lo <= p[axis] <= hi, carrying a linear attribute."""
    def clip_one(poly, attr, bound, keep):
        out, oat = [], []
        n = len(poly)
        for i in range(n):
            a, b = poly[i], poly[(i + 1) % n]
            da, db = attr[i], attr[(i + 1) % n]
            ina, inb = keep(a), keep(b)
            if ina:
                out.append(a); oat.append(da)
            if ina != inb:
                t = (bound - a[axis]) / (b[axis] - a[axis])
                out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
                oat.append(da + t * (db - da))
        return out, oat
    poly, attr = clip_one(poly, attr, lo, lambda p: p[axis] >= lo)
    if len(poly) < 3:
        return [], []
    return clip_one(poly, attr, hi, lambda p: p[axis] <= hi)


def _clip_rect(poly, attr, s_lo, s_hi, z_lo, z_hi):
    p, a = _clip(poly, attr, s_lo, s_hi, 0)
    if len(p) < 3:
        return [], []
    p, a = _clip(p, a, z_lo, z_hi, 1)
    if len(p) < 3:
        return [], []
    # drop near-duplicate points
    P2, A2 = [], []
    for q, d in zip(p, a):
        if not P2 or (abs(q[0] - P2[-1][0]) + abs(q[1] - P2[-1][1])) > 1e-7:
            P2.append(q); A2.append(d)
    if len(P2) > 2 and abs(P2[0][0] - P2[-1][0]) + abs(P2[0][1] - P2[-1][1]) < 1e-7:
        P2.pop(); A2.pop()
    return (P2, A2) if len(P2) >= 3 else ([], [])


def tile_field(path, s_lo, s_hi, z_lo, z_hi, p, rng, n_base=0.0, s_phase=0.0):
    """Hex cube-corner tiles over [s_lo,s_hi] x [z_lo,z_hi] of the path's tile plane.
    Returns (tile MB, grout MB) in local bar coordinates."""
    R = p["hex_r"]; h = p["relief"] * R; gap = p["gap"]; jit = p["tile_jitter"]
    dx = math.sqrt(3) * R; dz = 1.5 * R
    shrink = 1.0 - gap / dx
    ang = np.radians([30, 90, 150, 210, 270, 330])
    hex_uv = np.stack([np.cos(ang), np.sin(ang)], 1) * R
    hex_d = np.array([h / 2, 0, h / 2, 0, h / 2, 0])
    rh_idx = [(0, 1, 2), (2, 3, 4), (4, 5, 0)]  # top, left, right rhombi (+apex)
    tiles, grout = MB(), MB()
    back = -0.004
    j0 = int(math.floor((z_lo - R) / dz)); j1 = int(math.ceil((z_hi + R) / dz))
    i0 = int(math.floor((s_lo - s_phase - dx) / dx)) - 1; i1 = int(math.ceil((s_hi - s_phase + dx) / dx)) + 1

    def to3(uvd):  # (s, z, d) arrays -> local xyz
        uvd = np.asarray(uvd, float)
        P, N = path.eval(uvd[:, 0])
        n = n_base + uvd[:, 2]
        return np.column_stack([P[:, 0] + n * N[:, 0], P[:, 1] + n * N[:, 1], uvd[:, 1]])

    for j in range(j0, j1 + 1):
        zc = z_lo + (j + 0.5) * dz - 0.25 * R  # phase so the first row sits near the toe
        for i in range(i0, i1 + 1):
            sc = s_phase + i * dx + (dx / 2 if j % 2 else 0.0)
            if sc + R < s_lo or sc - R > s_hi or zc + R < z_lo or zc - R > z_hi:
                continue
            tr = rng.random()
            dd = (rng.random() - 0.5) * 0.0008 * jit
            ta, tb = (rng.random(2) - 0.5) * 0.008 * jit

            def depth_fn(uv, base):
                return base + dd + ta * (uv[0] - sc) + tb * (uv[1] - zc)

            # ---- glazed faces (shrunk) ----
            hv = [(sc + shrink * u, zc + shrink * v) for u, v in hex_uv]
            apex = (sc, zc)
            outline_poly = hv
            outline_d = [depth_fn(q, b) for q, b in zip(hv, hex_d)]
            ol, old = _clip_rect(outline_poly, outline_d, s_lo + gap / 2, s_hi - gap / 2, z_lo + gap / 2, z_hi - gap / 2)
            if not ol:
                continue
            for kind, (a, b, c) in enumerate(rh_idx):
                poly = [apex, hv[a], hv[b], hv[c]]
                dps = [depth_fn(apex, h), depth_fn(hv[a], hex_d[a]), depth_fn(hv[b], hex_d[b]), depth_fn(hv[c], hex_d[c])]
                cp, cd = _clip_rect(poly, dps, s_lo + gap / 2, s_hi - gap / 2, z_lo + gap / 2, z_hi - gap / 2)
                if not cp:
                    continue
                V = to3([(q[0], q[1], d) for q, d in zip(cp, cd)])
                tiles.add(V, [tuple(range(len(cp)))], 0, tile_rand=tr, face_kind=float(kind), is_side=0.0)
            # side walls around the clipped outline
            m = len(ol)
            top = to3([(q[0], q[1], d) for q, d in zip(ol, old)])
            bot = to3([(q[0], q[1], back) for q in ol])
            V = np.concatenate([top, bot])
            F = [(k, k + m, (k + 1) % m + m, (k + 1) % m) for k in range(m)]
            # kind of each wall = rhombus its midpoint belongs to
            kinds = []
            for k in range(m):
                mx = (ol[k][0] + ol[(k + 1) % m][0]) / 2 - sc; mz = (ol[k][1] + ol[(k + 1) % m][1]) / 2 - zc
                a = math.degrees(math.atan2(mz, mx)) % 360
                kinds.append(0.0 if 30 <= a < 150 else (1.0 if 150 <= a < 270 else 2.0))
            tiles.add(V, F, 0, tile_rand=[tr] * m, face_kind=kinds, is_side=1.0)

            # ---- grout bed (unshrunk relief, recessed) ----
            hv0 = [(sc + u, zc + v) for u, v in hex_uv]
            for (a, b, c) in rh_idx:
                poly = [apex, hv0[a], hv0[b], hv0[c]]
                dps = [h - p["grout_recess"] - 0.6 * h, hex_d[a] - p["grout_recess"], hex_d[b] - p["grout_recess"],
                       hex_d[c] - p["grout_recess"]]
                # grout only matters in the joints; flatten its centre so it never pokes through a tilted tile
                cp, cd = _clip_rect(poly, dps, s_lo, s_hi, z_lo, z_hi)
                if cp:
                    grout.add(to3([(q[0], q[1], d) for q, d in zip(cp, cd)]), [tuple(range(len(cp)))], 0)
    return tiles, grout


# --------------------------------------------------------------------------------------------- materials
def _mat(name):
    m = bpy.data.materials.get(name)
    if m:
        return m, None
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    return m, nt


def _srgb(hexstr):
    hexstr = hexstr.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(hexstr[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


class _N:
    def __init__(self, nt):
        self.nt = nt

    def __call__(self, typ, **kw):
        n = self.nt.nodes.new(typ)
        for k, v in kw.items():
            if k.startswith("in_"):
                n.inputs[k[3:].replace("_", " ")].default_value = v
            else:
                setattr(n, k, v)
        return n

    def L(self, a, b):
        self.nt.links.new(a, b)

    def math(self, op, a, b=0.0, clamp=False):
        n = self("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, x in enumerate((a, b)):
            if isinstance(x, bpy.types.NodeSocket):
                self.L(x, n.inputs[i])
            else:
                n.inputs[i].default_value = x
        return n.outputs[0]

    def mix(self, f, a, b):
        n = self("ShaderNodeMix", data_type="RGBA")
        for sock, x in ((n.inputs[0], f), (n.inputs[6], a), (n.inputs[7], b)):
            if isinstance(x, bpy.types.NodeSocket):
                self.L(x, sock)
            else:
                sock.default_value = x
        return n.outputs[2]

    def attr(self, name):
        return self("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=name).outputs["Fac"]


def mat_tile_glaze(p):
    name = "M7_tile_glaze_" + p["palette"] + "_" + p["glaze_color"]
    m, nt = _mat(name)
    if nt is None:
        return m
    N = _N(nt)
    out = N("ShaderNodeOutputMaterial"); b = N("ShaderNodeBsdfPrincipled")
    N.L(b.outputs[0], out.inputs[0])
    tr = N.attr("tile_rand"); kind = N.attr("face_kind")
    base = _srgb(p["glaze_color"])
    if p["palette"] == "tri":
        c_top = base
        c_l = _srgb("a3a29e")
        c_r = _srgb("4d4d50")
        k1 = N.math("GREATER_THAN", kind, 0.5); k2 = N.math("GREATER_THAN", kind, 1.5)
        col = N.mix(k2, N.mix(k1, c_top, c_l), c_r)
    else:
        col = base
    # per-tile tone: most tiles within +-3 %, the odd one warmer / greyer (kiln batch)
    ramp = N("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (0.94, 0.94, 0.93, 1)
    ramp.color_ramp.elements[1].position = 1.0; ramp.color_ramp.elements[1].color = (1.03, 1.02, 1.0, 1)
    e = ramp.color_ramp.elements.new(0.08); e.color = (0.90, 0.89, 0.87, 1)
    e = ramp.color_ramp.elements.new(0.94); e.color = (1.01, 1.005, 0.99, 1)
    e = ramp.color_ramp.elements.new(0.975); e.color = (1.0, 0.985, 0.955, 1)
    N.L(tr, ramp.inputs[0])
    tinted = N("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    tinted.inputs[0].default_value = 1.0
    if isinstance(col, bpy.types.NodeSocket):
        N.L(col, tinted.inputs[6])
    else:
        tinted.inputs[6].default_value = col
    N.L(ramp.outputs[0], tinted.inputs[7])
    col = tinted.outputs[2]
    # glaze pools darker in the joints / creases: short-range AO
    ao = N("ShaderNodeAmbientOcclusion", samples=8, inside=False, only_local=True)
    ao.inputs["Distance"].default_value = 0.006
    aof = N.math("POWER", ao.outputs["AO"], 0.6)
    col = N.mix(N.math("SUBTRACT", 1.0, aof, clamp=True), col, (0.55, 0.54, 0.52, 1))
    # scuffs near the floor (shoes, bags): grey-brown smudges, rougher
    tc = N("ShaderNodeTexCoord")
    sep = N("ShaderNodeSeparateXYZ"); N.L(tc.outputs["Object"], sep.inputs[0])
    low = N("ShaderNodeMapRange", in_From_Min=0.40, in_From_Max=0.14, clamp=True); N.L(sep.outputs[2], low.inputs[0])
    nz = N("ShaderNodeTexNoise", in_Scale=9.0, in_Detail=6.0, in_Roughness=0.6)
    N.L(tc.outputs["Object"], nz.inputs["Vector"])
    smr = N("ShaderNodeMapRange", in_From_Min=0.52, in_From_Max=0.72, clamp=True); N.L(nz.outputs["Fac"], smr.inputs[0])
    scuff = N.math("MULTIPLY", smr.outputs[0], low.outputs[0])
    col = N.mix(N.math("MULTIPLY", scuff, 0.35), col, (0.32, 0.30, 0.28, 1))
    N.L(col, b.inputs["Base Color"])
    # glossy glaze, faint orange-peel, a bit of variation per tile
    rough = N.math("ADD", 0.11, N.math("MULTIPLY", tr, 0.06))
    rough = N.math("ADD", rough, N.math("MULTIPLY", scuff, 0.25))
    N.L(rough, b.inputs["Roughness"])
    b.inputs["Coat Weight"].default_value = 0.35
    b.inputs["Coat Roughness"].default_value = 0.05
    b.inputs["Specular IOR Level"].default_value = 0.5
    b.inputs["Subsurface Weight"].default_value = 0.03
    b.inputs["Subsurface Radius"].default_value = (0.002, 0.002, 0.002)
    peel = N("ShaderNodeTexNoise", in_Scale=900.0, in_Detail=2.0)
    N.L(tc.outputs["Object"], peel.inputs["Vector"])
    bump = N("ShaderNodeBump", in_Strength=0.08, in_Distance=0.0002)
    N.L(peel.outputs["Fac"], bump.inputs["Height"])
    N.L(bump.outputs[0], b.inputs["Normal"]); N.L(bump.outputs[0], b.inputs["Coat Normal"])
    m.diffuse_color = base
    return m


def mat_grout(p):
    name = "M7_grout_" + p["grout_color"]
    m, nt = _mat(name)
    if nt is None:
        return m
    N = _N(nt)
    out = N("ShaderNodeOutputMaterial"); b = N("ShaderNodeBsdfPrincipled")
    N.L(b.outputs[0], out.inputs[0])
    tc = N("ShaderNodeTexCoord")
    nz = N("ShaderNodeTexNoise", in_Scale=2500.0, in_Detail=2.0)
    N.L(tc.outputs["Object"], nz.inputs["Vector"])
    dirt = N("ShaderNodeTexNoise", in_Scale=6.0, in_Detail=4.0)
    N.L(tc.outputs["Object"], dirt.inputs["Vector"])
    c = N.mix(N.math("MULTIPLY", dirt.outputs["Fac"], 0.6), _srgb(p["grout_color"]), (0.25, 0.24, 0.22, 1))
    N.L(c, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.92
    bump = N("ShaderNodeBump", in_Strength=0.4, in_Distance=0.0003)
    N.L(nz.outputs["Fac"], bump.inputs["Height"]); N.L(bump.outputs[0], b.inputs["Normal"])
    m.diffuse_color = _srgb(p["grout_color"])
    return m


def mat_black_granite():
    """Polished absolute-black granite: near-black base, fine feldspar / pyroxene grains, rare mica glints,
    wipe smudges and a slightly duller guest zone."""
    m, nt = _mat("M7_granite_absolute_black")
    if nt is None:
        return m
    N = _N(nt)
    out = N("ShaderNodeOutputMaterial"); b = N("ShaderNodeBsdfPrincipled")
    N.L(b.outputs[0], out.inputs[0])
    tc = N("ShaderNodeTexCoord")
    vor = N("ShaderNodeTexVoronoi", feature="F1", in_Scale=650.0, in_Randomness=1.0)
    N.L(tc.outputs["Object"], vor.inputs["Vector"])
    vor2 = N("ShaderNodeTexVoronoi", feature="F1", in_Scale=210.0)
    N.L(tc.outputs["Object"], vor2.inputs["Vector"])
    cloud = N("ShaderNodeTexNoise", in_Scale=3.0, in_Detail=5.0)
    N.L(tc.outputs["Object"], cloud.inputs["Vector"])
    # grain colour from voronoi cell colour (take one channel), cloud modulates
    sepc = N("ShaderNodeSeparateColor"); N.L(vor.outputs["Color"], sepc.inputs[0])
    sepc2 = N("ShaderNodeSeparateColor"); N.L(vor2.outputs["Color"], sepc2.inputs[0])
    grain = N.math("ADD", N.math("MULTIPLY", sepc.outputs[0], 0.6), N.math("MULTIPLY", sepc2.outputs[1], 0.4))
    ramp = N("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position = 0.0; els[0].color = (0.0045, 0.0045, 0.005, 1)
    els[1].position = 1.0; els[1].color = (0.030, 0.029, 0.028, 1)
    e = els.new(0.80); e.color = (0.010, 0.010, 0.011, 1)
    e = els.new(0.93); e.color = (0.018, 0.017, 0.017, 1)
    N.L(grain, ramp.inputs[0])
    col = N.mix(N.math("MULTIPLY", cloud.outputs["Fac"], 0.25), ramp.outputs[0], (0.003, 0.003, 0.0035, 1))
    N.L(col, b.inputs["Base Color"])
    # mica glints: rare cells go metallic
    glint = N.math("GREATER_THAN", sepc.outputs[2], 0.994)
    N.L(N.math("MULTIPLY", glint, 0.5), b.inputs["Metallic"])
    # roughness: polished 0.04, wipe smudges up to 0.18, guest-zone (nose half) duller from elbows/glasses
    sm = N("ShaderNodeTexNoise", in_Scale=4.5, in_Detail=8.0, in_Roughness=0.65, in_Distortion=0.6)
    N.L(tc.outputs["Object"], sm.inputs["Vector"])
    smr = N("ShaderNodeMapRange", in_From_Min=0.48, in_From_Max=0.7, in_To_Min=0.0, in_To_Max=1.0, clamp=True)
    N.L(sm.outputs["Fac"], smr.inputs[0])
    rings = N("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE", in_Scale=7.0)
    N.L(tc.outputs["Object"], rings.inputs["Vector"])
    ringm = N("ShaderNodeMapRange", in_From_Min=0.02, in_From_Max=0.0, clamp=True)
    N.L(rings.outputs["Distance"], ringm.inputs[0])
    r = N.math("ADD", 0.035, N.math("MULTIPLY", smr.outputs[0], 0.15))
    r = N.math("ADD", r, N.math("MULTIPLY", ringm.outputs[0], 0.05))
    # the underside and back edge are sawn, not polished
    geo = N("ShaderNodeNewGeometry")
    sg = N("ShaderNodeSeparateXYZ"); N.L(geo.outputs["Normal"], sg.inputs[0])
    under = N("ShaderNodeMapRange", in_From_Min=-0.3, in_From_Max=-0.7, clamp=True); N.L(sg.outputs[2], under.inputs[0])
    r = N.math("ADD", r, N.math("MULTIPLY", under.outputs[0], 0.55))
    N.L(r, b.inputs["Roughness"])
    b.inputs["Specular IOR Level"].default_value = 0.55
    b.inputs["IOR"].default_value = 1.55
    b.inputs["Coat Weight"].default_value = 0.0
    # a hair of polish waviness (honed-then-polished slab)
    wave = N("ShaderNodeTexNoise", in_Scale=1.5, in_Detail=1.0)
    N.L(tc.outputs["Object"], wave.inputs["Vector"])
    bump = N("ShaderNodeBump", in_Strength=0.02, in_Distance=0.002)
    N.L(wave.outputs["Fac"], bump.inputs["Height"]); N.L(bump.outputs[0], b.inputs["Normal"])
    m.diffuse_color = (0.01, 0.01, 0.01, 1)
    return m


def mat_simple(name, hexcol, rough=0.5, metallic=0.0, coat=0.0, aniso=0.0):
    m, nt = _mat(name)
    if nt is None:
        return m
    N = _N(nt)
    out = N("ShaderNodeOutputMaterial"); b = N("ShaderNodeBsdfPrincipled")
    N.L(b.outputs[0], out.inputs[0])
    b.inputs["Base Color"].default_value = _srgb(hexcol)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Anisotropic"].default_value = aniso
    m.diffuse_color = _srgb(hexcol)
    return m


def mat_stainless():
    m, nt = _mat("M7_stainless_brushed")
    if nt is None:
        return m
    N = _N(nt)
    out = N("ShaderNodeOutputMaterial"); b = N("ShaderNodeBsdfPrincipled")
    N.L(b.outputs[0], out.inputs[0])
    tc = N("ShaderNodeTexCoord")
    mp = N("ShaderNodeMapping", in_Scale=(1.0, 600.0, 600.0)); N.L(tc.outputs["Object"], mp.inputs[0])
    nz = N("ShaderNodeTexNoise", in_Scale=1.0, in_Detail=3.0); N.L(mp.outputs[0], nz.inputs["Vector"])
    b.inputs["Base Color"].default_value = _srgb("c9cbcd")
    b.inputs["Metallic"].default_value = 1.0
    N.L(N.math("ADD", 0.22, N.math("MULTIPLY", nz.outputs["Fac"], 0.12)), b.inputs["Roughness"])
    b.inputs["Anisotropic"].default_value = 0.6
    m.diffuse_color = _srgb("c9cbcd")
    return m


def mat_rail():
    """Satin black powder coat over brass; the coat is worn through to bright brass on the top of the rail
    where shoes rest, more at stool positions (noise)."""
    m, nt = _mat("M7_rail_black_over_brass")
    if nt is None:
        return m
    N = _N(nt)
    out = N("ShaderNodeOutputMaterial")
    black = N("ShaderNodeBsdfPrincipled", in_Roughness=0.38)
    black.inputs["Base Color"].default_value = _srgb("17171a")
    black.inputs["Coat Weight"].default_value = 0.25
    brass = N("ShaderNodeBsdfPrincipled", in_Metallic=1.0, in_Roughness=0.22)
    brass.inputs["Base Color"].default_value = _srgb("c9a46a")
    geo = N("ShaderNodeNewGeometry")
    sep = N("ShaderNodeSeparateXYZ"); N.L(geo.outputs["Normal"], sep.inputs[0])
    tc = N("ShaderNodeTexCoord")
    nz = N("ShaderNodeTexNoise", in_Scale=3.0, in_Detail=6.0, in_Roughness=0.7); N.L(tc.outputs["Object"], nz.inputs["Vector"])
    fine = N("ShaderNodeTexNoise", in_Scale=120.0, in_Detail=4.0); N.L(tc.outputs["Object"], fine.inputs["Vector"])
    up = N("ShaderNodeMapRange", in_From_Min=0.70, in_From_Max=1.0, clamp=True); N.L(sep.outputs[2], up.inputs[0])
    w = N.math("MULTIPLY", up.outputs[0], N.math("ADD", nz.outputs["Fac"], N.math("MULTIPLY", fine.outputs["Fac"], 0.35)))
    wm = N("ShaderNodeMapRange", in_From_Min=0.66, in_From_Max=0.70, clamp=True); N.L(w, wm.inputs[0])
    mix = N("ShaderNodeMixShader"); N.L(wm.outputs[0], mix.inputs[0])
    N.L(black.outputs[0], mix.inputs[1]); N.L(brass.outputs[0], mix.inputs[2])
    N.L(mix.outputs[0], out.inputs[0])
    m.diffuse_color = _srgb("17171a")
    return m


def mat_led(name, kelvin, strength):
    m, nt = _mat(name)
    if nt is None:
        return m
    N = _N(nt)
    out = N("ShaderNodeOutputMaterial")
    bb = N("ShaderNodeBlackbody", in_Temperature=kelvin)
    em = N("ShaderNodeEmission", in_Strength=strength)
    N.L(bb.outputs[0], em.inputs[0])
    N.L(em.outputs[0], out.inputs[0])
    m.diffuse_color = (1, 0.7, 0.4, 1)
    return m


def mat_outlet_face():
    return mat_simple("M7_outlet_black_plastic", "1b1b1d", rough=0.45, coat=0.1)


# --------------------------------------------------------------------------------------------- hardware
def _outlet_module(mb, M, mi_plate, mi_hole, mi_brass):
    """Power + USB module set into the apron face.  Local: x along bar, y into bar, z up; origin on the face."""
    # bezel plate 150 x 62 x 4 mm, proud of the apron
    mb.box((0, -0.002, 0), (0.150, 0.004, 0.062), mi_plate, M=M)
    for cx in (-0.038, 0.012):  # two receptacles (generic, 3-slot)
        mb.box((cx, -0.0045, 0), (0.034, 0.0015, 0.040), mi_plate, M=M)
        for sx in (-0.0065, 0.0065):
            mb.box((cx + sx, -0.0055, 0.006), (0.0022, 0.0006, 0.009 if sx < 0 else 0.007), mi_hole, M=M)
        mb.box((cx, -0.0055, -0.0085), (0.0045, 0.0006, 0.0045), mi_hole, M=M)
    # USB-A and USB-C
    mb.box((0.052, -0.0045, 0.008), (0.0135, 0.0008, 0.0058), mi_hole, M=M)
    mb.box((0.052, -0.0047, 0.0083), (0.010, 0.0008, 0.0016), mi_brass, M=M)  # the tongue
    mb.box((0.052, -0.0045, -0.010), (0.0092, 0.0008, 0.0035), mi_hole, M=M)
    # two tiny screws
    for sx in (-0.068, 0.068):
        mb.cyl(_xf(M, [(sx, -0.004, 0)])[0], _xf(M, [(sx, -0.0047, 0)])[0], 0.0018, 10, mi_brass)


def _bag_hook(mb, M, mi):
    """J hook: 40 mm round base on the apron face, 8 mm rod out and up."""
    mb.cyl(_xf(M, [(0, 0.0, 0)])[0], _xf(M, [(0, -0.006, 0)])[0], 0.020, 24, mi)
    pts = [(0, -0.006, 0.0), (0, -0.03, 0.0), (0, -0.055, -0.004)]
    for k in range(1, 10):
        a = -math.pi / 2 + k * math.pi / 9
        pts.append((0, -0.055 - 0.018 * math.cos(a) - 0.0, 0.014 + 0.018 * math.sin(a)))
    pts = np.array(pts)
    mb.tube(_xf(M, pts), 0.004, 10, mi)
    mb.add(*_sphere(_xf(M, [pts[-1]])[0], 0.0055), mi=mi)


def _sphere(c, r, seg=10, rings=6):
    V = [(c[0], c[1], c[2] - r)]
    for i in range(1, rings):
        th = -math.pi / 2 + i * math.pi / rings
        for j in range(seg):
            ph = j * 2 * math.pi / seg
            V.append((c[0] + r * math.cos(th) * math.cos(ph), c[1] + r * math.cos(th) * math.sin(ph), c[2] + r * math.sin(th)))
    V.append((c[0], c[1], c[2] + r))
    F = []
    for j in range(seg):
        F.append((0, 1 + (j + 1) % seg, 1 + j))
    for i in range(rings - 2):
        for j in range(seg):
            a = 1 + i * seg + j; b = 1 + i * seg + (j + 1) % seg
            F.append((a, b, b + seg, a + seg))
    top = len(V) - 1; base = 1 + (rings - 2) * seg
    for j in range(seg):
        F.append((base + j, base + (j + 1) % seg, top))
    return V, F


# --------------------------------------------------------------------------------------------- builder
def _seats(path, p):
    """s positions (on the tile path) of the stools, evenly spread on the straight run (and arc if room)."""
    s_lo = path.cum[1] if p["end_a"] == "curve" and p["tail_a"] > 0 else (path.cum[0] if p["end_a"] != "curve" else 0)
    # start of straight run:
    st = [k for k, sg in enumerate(path.segs) if sg["kind"] == "line" and abs(sg["p0"][1]) < 1e-9 and abs(sg["p1"][1]) < 1e-9]
    k = st[0] if st else 0
    a, b = path.cum[k] + p["stool_margin"], path.cum[k + 1] - p["stool_margin"]
    n = max(1, int((b - a) / p["stool_pitch"]) + 1)
    pitch = (b - a) / max(n - 1, 1)
    return [a + i * pitch for i in range(n)], pitch


def build_bar_counter(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=7, name="bar_counter", **params):
    p = dict(DEFAULTS); p.update(params)
    rng = np.random.default_rng(seed)
    coll = collection or bpy.context.scene.collection
    root = bpy.data.objects.new(name, None)
    root.empty_display_type = "PLAIN_AXES"
    root.location = location
    root.rotation_euler = (0, 0, rotation_z)
    coll.objects.link(root)

    H = p["height"]; tt = p["top_thick"]
    z_top_bot = H - tt
    z_apron_bot = z_top_bot - p["apron_h"]
    z_tile_lo = p["toe_h"] + 0.012
    z_tile_hi = z_apron_bot - 0.002
    path = bar_path(**p)
    path_top = bar_path(ext_b=p["overhang"] if p["end_b"] == "square" else 0.0,
                        ext_a=p["overhang"] if p["end_a"] == "square" else 0.0, **p)

    M_glaze = mat_tile_glaze(p); M_grout = mat_grout(p)
    M_gran = mat_black_granite()
    M_black = mat_simple("M7_black_metal_satin", "141416", rough=0.42, coat=0.15)
    M_lam = mat_simple("M7_black_laminate", "121213", rough=0.55)
    M_ss = mat_stainless()
    M_rail = mat_rail()
    M_wash = mat_led("M7_led_wash_%d" % int(p["led_kelvin"]), p["led_kelvin"], p["led_wash_w_per_m"])
    M_toe = mat_led("M7_led_toe_%d" % int(p["led_kelvin"]), p["led_kelvin"], p["toe_led_strength"])
    M_plate = mat_outlet_face()
    M_hole = mat_simple("M7_outlet_hole", "050505", rough=0.8)
    M_brass = mat_simple("M7_brass_satin", "c3a36d", rough=0.3, metallic=1.0)

    objs = {}
    # ---------------- tile fields ----------------
    s_tiles_hi = path.total
    tiles, grout = tile_field(path, 0.0, s_tiles_hi, z_tile_lo, z_tile_hi, p, rng)
    end_panels = []
    for which in ("a", "b"):
        if p["end_" + which] != "square":
            continue
        # end panel: from the outside corner straight into the bar, outward normal along the run
        if which == "b":
            P, N = path.eval([path.total]); c = P[0]
            ep = BarPath([dict(kind="line", p0=(c[0], c[1]), p1=(c[0], c[1] + p["die_depth"]))])
        else:
            P, N = path.eval([0.0]); c = P[0]
            ep = BarPath([dict(kind="line", p0=(c[0], c[1] + p["die_depth"]), p1=(c[0], c[1]))])
        t2, g2 = tile_field(ep, 0.0, ep.total, z_tile_lo, z_tile_hi, p, rng)
        end_panels.append((which, ep))
        for src, dst in ((t2, tiles), (g2, grout)):
            dst.add(src.v, [tuple(f) for f in src.f], 0, **{k: v for k, v in src.fattr.items()})
    ob_t = tiles.object(name + "_tiles", [M_glaze], coll, root, merge=0.00003)
    if p["bevel"]:
        bv = ob_t.modifiers.new("glaze_edge", "BEVEL")
        bv.width = 0.0011; bv.segments = 2; bv.limit_method = "ANGLE"; bv.angle_limit = math.radians(12)
        bv.harden_normals = False
        ob_t.modifiers.new("wn", "WEIGHTED_NORMAL").keep_sharp = True
    objs["tiles"] = ob_t
    objs["grout"] = grout.object(name + "_grout", [M_grout], coll, root)

    # ---------------- die carcass (behind tiles, with substrate face at -4.5 mm) ----------------
    mb = MB()
    sweep(mb, path, [(-p["die_depth"], p["toe_h"]), (-0.0045, p["toe_h"]), (-0.0045, z_top_bot),
                     (-p["die_depth"], z_top_bot)], mi=0)
    # toe kick face + trim angle
    sweep(mb, path, [(-p["die_depth"] + 0.02, 0.0), (-p["toe_depth"], 0.0), (-p["toe_depth"], p["toe_h"]),
                     (-p["die_depth"] + 0.02, p["toe_h"])], mi=0)
    objs["carcass"] = mb.object(name + "_carcass", [M_lam], coll, root)
    for which, ep in end_panels:  # end panel carcass + toe
        mb2 = MB()
        sweep(mb2, ep, [(-0.30, p["toe_h"]), (-0.0045, p["toe_h"]), (-0.0045, z_top_bot), (-0.30, z_top_bot)], mi=0)
        sweep(mb2, ep, [(-0.30, 0.0), (-p["toe_depth"], 0.0), (-p["toe_depth"], p["toe_h"]), (-0.30, p["toe_h"])], mi=0)
        mb2.object(name + "_endcarcass_" + which, [M_lam], coll, root)

    mb = MB()
    trim = [(-p["toe_depth"] - 0.002, p["toe_h"]), (p["relief"] * p["hex_r"] * 0.5 + 0.002, p["toe_h"]),
            (p["relief"] * p["hex_r"] * 0.5 + 0.002, p["toe_h"] + 0.010), (-0.004, p["toe_h"] + 0.010),
            (-0.004, p["toe_h"] + 0.0015), (-p["toe_depth"] - 0.002, p["toe_h"] + 0.0015)]
    sweep(mb, path, trim, mi=0)
    for which, ep in end_panels:
        sweep(mb, ep, trim, mi=0)
        # vertical outside-corner trim (brushed black L angle)
        P, N = path.eval([path.total if which == "b" else 0.0])
        c = P[0]
        a = p["relief"] * p["hex_r"] * 0.5 + 0.003
        sgn = 1 if which == "b" else -1
        mb.box((c[0] + sgn * a / 2, c[1] - a / 2 + 0.0, (p["toe_h"] + z_apron_bot) / 2), (a, a, z_apron_bot - p["toe_h"]), 0)
    objs["trims"] = mb.object(name + "_trims", [M_black], coll, root)

    # ---------------- apron band + wash LED ----------------
    mb = MB()
    ap = [(-0.20, z_apron_bot), (p["apron_out"] - 0.004, z_apron_bot), (p["apron_out"], z_apron_bot + 0.004),
          (p["apron_out"], z_top_bot - 0.0005), (-0.20, z_top_bot - 0.0005)]
    sweep(mb, path, ap, mi=0)
    for which, ep in end_panels:
        sweep(mb, ep, ap, mi=0)
    objs["apron"] = mb.object(name + "_apron", [M_black], coll, root)
    mb = MB()
    led = [(0.0175, z_apron_bot - 0.0052), (0.0345, z_apron_bot - 0.0052), (0.0345, z_apron_bot - 0.0026),
           (0.0175, z_apron_bot - 0.0026)]
    sweep(mb, path, led, mi=0, s0=0.02, s1=path.total - 0.02)
    for which, ep in end_panels:
        sweep(mb, ep, led, mi=0, s0=0.03, s1=ep.total - 0.05)
    ob = mb.object(name + "_led_wash", [M_wash], coll, root)
    ob.visible_shadow = False
    objs["led_wash"] = ob
    # aluminium channel holding the strip
    mb = MB()
    ch = [(0.014, z_apron_bot - 0.0002), (0.038, z_apron_bot - 0.0002), (0.038, z_apron_bot - 0.0075),
          (0.036, z_apron_bot - 0.0075), (0.036, z_apron_bot - 0.0024), (0.016, z_apron_bot - 0.0024),
          (0.016, z_apron_bot - 0.0075), (0.014, z_apron_bot - 0.0075)]
    sweep(mb, path, ch, mi=0, s0=0.01, s1=path.total - 0.01)
    objs["led_channel"] = mb.object(name + "_led_channel", [M_black], coll, root)

    # ---------------- stone top ----------------
    mb = MB()
    prof = rounded_rect_profile(-(p["top_depth"] - p["overhang"]), p["overhang"], z_top_bot, H,
                                p["nose_r_top"], p["nose_r_bot"], seg=8)
    sweep(mb, path_top, prof, mi=0, step=0.015)
    ob = mb.object(name + "_top", [M_gran], coll, root, smooth=True)
    ob.data.set_sharp_from_angle(angle=math.radians(35))
    objs["top"] = ob

    # ---------------- toe LED ----------------
    if p["toe_led"]:
        mb = MB()
        tl = [(-p["toe_depth"] + 0.004, p["toe_h"] - 0.006), (-p["toe_depth"] + 0.016, p["toe_h"] - 0.006),
              (-p["toe_depth"] + 0.016, p["toe_h"] - 0.0002), (-p["toe_depth"] + 0.004, p["toe_h"] - 0.0002)]
        sweep(mb, path, tl, mi=0, s0=0.05, s1=path.total - 0.05)
        ob = mb.object(name + "_led_toe", [M_toe], coll, root)
        ob.visible_shadow = False
        objs["led_toe"] = ob

    # ---------------- outlets + hooks ----------------
    seats, pitch = _seats(path, p)
    mb = MB()
    for k in range(len(seats) - 1):
        s_mid = 0.5 * (seats[k] + seats[k + 1])
        z_mid = 0.5 * (z_apron_bot + z_top_bot)
        if k % p["outlets_every"] == 0:
            _outlet_module(mb, _frame(path, s_mid, p["apron_out"], z_mid), 0, 1, 2)
        if p["hooks"]:
            _bag_hook(mb, _frame(path, s_mid + (0.13 if k % p["outlets_every"] == 0 else 0.0), p["apron_out"],
                                 z_mid - 0.006), 3)
    if mb.f:
        objs["hardware"] = mb.object(name + "_hardware", [M_plate, M_hole, M_brass, M_black], coll, root)

    # ---------------- foot rail ----------------
    if p["foot_rail"]:
        mb = MB()
        zr = p["rail_h"]; nr = p["rail_out"]; rr = p["rail_r"]
        s_a = 0.12 if p["end_a"] != "curve" else (path.cum[1] * 0.5 if p["tail_a"] > 0 else 0.05)
        s_b = path.total - (0.12 if p["end_b"] != "curve" else 0.05)
        ss = path.samples(0.03, s_a, s_b)
        P, N = path.eval(ss)
        main = np.column_stack([P[:, 0] + nr * N[:, 0], P[:, 1] + nr * N[:, 1], np.full(len(ss), zr)])
        pts = list(main)
        # elbows returning to the die at square / straight ends
        er = 0.07

        def elbow(s_end, sign):
            P1, N1 = path.eval([s_end]); P1 = P1[0]; N1 = N1[0]
            T1 = np.array([-N1[1], N1[0]]) * sign
            out = []
            c = P1 + N1 * (nr - er)
            for k in range(1, 9):
                a = k * (math.pi / 2) / 8
                q = c + N1 * er * math.cos(a) + T1 * er * math.sin(a)
                out.append((q[0], q[1], zr))
            q0 = out[-1]
            d = -N1
            # straight back to the die face
            L = nr - er - 0.006
            for k in range(1, 4):
                out.append((q0[0] + d[0] * L * k / 3, q0[1] + d[1] * L * k / 3, zr))
            return out, c + T1 * er - N1 * (nr - er) + N1 * 0.0, d

        tail_end, cap_a = [], None
        if p["end_b"] == "square":
            e, pe, d = elbow(s_b, +1)
            pts = pts + e
        if p["end_a"] == "square":
            e, pe, d = elbow(s_a, -1)
            pts = e[::-1] + pts
        pts = np.array(pts)
        # resample to roughly even spacing for clean shading
        mb.tube(pts, rr, 20, 0, cap=True)
        # end caps on free (curved) ends: domed
        if p["end_a"] == "curve":
            mb.add(*_sphere(pts[0], rr * 1.04, 16, 8), mi=0)
        if p["end_b"] == "curve":
            mb.add(*_sphere(pts[-1], rr * 1.04, 16, 8), mi=0)
        # die-mounted brackets: escutcheon + arm
        sb = np.arange(s_a + 0.25, s_b - 0.1, p["rail_bracket_pitch"])
        if len(sb) == 0 or sb[-1] < s_b - 0.6:
            sb = np.append(sb, s_b - 0.30)
        for s in sb:
            M = _frame(path, s, 0.0, zr)
            mb.cyl(_xf(M, [(0, -0.026, 0)])[0], _xf(M, [(0, -0.034, 0)])[0], 0.038, 28, 1)
            mb.cyl(_xf(M, [(0, -0.034, 0)])[0], _xf(M, [(0, -0.050, 0)])[0], 0.020, 20, 1)
            mb.cyl(_xf(M, [(0, -0.050, 0)])[0], _xf(M, [(0, -(nr - rr * 0.5), 0)])[0], 0.0125, 16, 1)
        ob = mb.object(name + "_foot_rail", [M_rail, M_black], coll, root, smooth=True)
        objs["foot_rail"] = ob

    # ---------------- underbar (bartender side, straight run) ----------------
    if p["underbar"]:
        st = [k for k, sg in enumerate(path.segs) if sg["kind"] == "line" and abs(sg["p0"][1]) < 1e-9 and abs(sg["p1"][1]) < 1e-9][0]
        x0 = path.segs[st]["p0"][0] + 0.05; x1 = path.segs[st]["p1"][0] - 0.05
        y0 = p["die_depth"]; y1 = y0 + p["underbar_depth"]
        mb = MB()
        Lx = x1 - x0
        mb.box(((x0 + x1) / 2, (y0 + y1) / 2 - 0.02, 0.05), (Lx, y1 - y0 - 0.08, 0.10), 2)            # kick
        mb.box(((x0 + x1) / 2, (y0 + y1) / 2, 0.47), (Lx, y1 - y0, 0.74), 0)                          # cabinets
        mb.box(((x0 + x1) / 2, (y0 + y1) / 2 + 0.01, 0.865), (Lx + 0.02, y1 - y0 + 0.02, 0.03), 2)   # SS ledge
        # door / drawer reveals on the bartender face
        nd = max(1, int(Lx / 0.60))
        for k in range(1, nd):
            x = x0 + k * Lx / nd
            mb.box((x, y1 + 0.0005, 0.47), (0.004, 0.002, 0.72), 1)
        mb.box(((x0 + x1) / 2, y1 + 0.0005, 0.62), (Lx, 0.002, 0.004), 1)
        # speed rail on the die back (stainless)
        mb.box(((x0 + x1) / 2, y0 + 0.06, 0.70), (Lx - 0.2, 0.10, 0.006), 2)
        mb.box(((x0 + x1) / 2, y0 + 0.11, 0.73), (Lx - 0.2, 0.004, 0.06), 2)
        objs["underbar"] = mb.object(name + "_underbar", [M_lam, M_hole, M_ss], coll, root)

    root["m7_params"] = str({k: p[k] for k in p})
    root["m7_seats_s"] = list(seats)
    return root


def stool_positions(root=None, setback=0.42, **params):
    """World (x, y, heading_z) for each stool: `setback` m in front of the tile face, facing the bar.
    Pass the root returned by build_bar_counter (uses its transform and params) or bare params."""
    import ast
    if root is not None:
        p = dict(DEFAULTS); p.update(ast.literal_eval(root["m7_params"]))
        Mw = np.array(root.matrix_world)
    else:
        p = dict(DEFAULTS); p.update(params); Mw = np.eye(4)
    path = bar_path(**p)
    seats, _ = _seats(path, p)
    P, N = path.eval(seats)
    out = []
    for q, n in zip(P, N):
        loc = Mw @ np.array([q[0] + n[0] * setback, q[1] + n[1] * setback, 0, 1])
        head = math.atan2(-n[1], -n[0]) + math.atan2(Mw[1, 0], Mw[0, 0])
        out.append((float(loc[0]), float(loc[1]), head - math.pi / 2))
    return out
