"""SFO Club work room — reusable parametric ARCHITECTURE library (room shell + built-in millwork).

    import sys; sys.path.insert(0, "/home/claude/sfo_club/lib")
    import architecture as A
    coll = A.build_room()            # this room, per SPEC.md (+ photo-derived corrections below)
    # or use the parts in any other scene:
    A.tiled_wall((0, 5), (0, 0), 2.65)
    A.lattice_wall((0, 4.8), (0, 0), 0.10, 2.65, seed=7, moss_fill_ratio=0.25)
    A.slat_wall(A.arc_points((6.4, 0.6), (6.4, 4.2), sagitta=0.55), 2.65)

Conventions
-----------
* meters, Z up, floor z=0. Plan paths are lists of (x, y). **The room interior is always on the LEFT of a
  path's direction** (i.e. walk a room outline counter-clockwise). Every wall-like builder uses this to
  decide which side is the visible / front side.
* Shell objects keep an identity transform (origin at world 0) unless stated: materials.py maps textures in
  OBJECT space (box projection, meters), so identity transforms keep tile/plank/grain registration consistent
  across all pieces. Objects that must rotate (lattice members, door leaf) get a local frame whose X axis runs
  along the member so the veneer grain (materials.py: grain along object u) follows the member.
* Every builder returns the object(s) it created and links them into `collection` (default: active collection).
* Materials: `materials.get(name)`, falling back to `materials_stub`.

FINAL DIMENSIONS used for this room (SPEC.md + corrections derived from the photos)
----------------------------------------------------------------------------------
  room plan            x 0..6.40 (desk wall), y 0..4.80 (left lattice wall depth), storefront at y=0
  soffit underside     z = 2.65   (SPEC 2.60; desk-top/wall-height ratio in IMG_4965 gives 2.62-2.70)
  soffit width         0.50 m all round, follows the curved slat wall; soffit is 0.12 m deep
  ceiling field        z = 2.95   (acoustic 2x2 ft tile), extends 0.20 m over the soffit (cove pocket)
  LED cove             strip on soffit top, 0.06 m behind the soffit edge, aimed up/in, ~0.18 m cove pocket
  back (desk) wall     y = 4.80, stone tile x 0..4.85, slat-clad nook x 4.85..6.40
  left wall            x = 0, stone tile + triangle lattice (members 0.075 x 0.12 deep, seed 29, 45% of closed
                       triangles moss-filled), from the 0.10 base to the soffit, stops 0.06 short of the storefront
  curved slat wall     arc (6.40,0.60)->(6.40,4.20), sagitta 0.55 (R = 3.22 m, apex x = 5.85 at y = 2.4),
                       continues straight x=6.40 to the back wall; slats 0.040 w x 0.021 d @ 0.060 pitch on
                       0.018 black backing; horizontal panel joint at z 1.10 (see IMG_4974/video_5)
  slat column          x 5.80..6.40, y 0..0.60, slat-clad on its room faces
  bench plinth         along the curved slat face, arc-length 0.15..3.0 m from the front (y~0.75..3.5), h 0.45, d 0.38, black 30 mm top,
                       oak front, black 50 mm toe recess, rounded front end (IMG_4974)
  storefront           y = 0, x 0..5.80: 50x100 mm black frames, door leaf 0.95 x 2.30 at x 0.10..1.05
                       (hinge on lattice side), transom above door, mullions <= 1.25 m, frosted band 0..1.10 m
  floor                LVP everywhere, carpet zone bounded by left/back walls and a cubic curve
                       (0,1.30)->(4.65,4.80) [see CARPET_EDGE], 35 mm black transition strip
  wall base            black rubber base 0.10 m on tiled walls and the lattice wall
  framed prints        (asset worker) photos imply ~0.70-0.75 m square, centres z ~1.70
Camera-fit note (open question): in IMG_4964 the desk wall's top/desk lines converge to the RIGHT and the left
print is larger than the right one, i.e. the nook end of the desk wall is FARTHER from the camera (back wall
~6-8 m away along the view axis, nook wall only ~360 px tall in a 1200 px frame). With the SPEC plan + 26 mm
lens no in-room camera reproduces that; the photo suggests either a larger room (desk wall >= 6.5 m / depth
> 5 m) or a curved slat wall that sweeps much further toward the front-left (storefront only ~3.2 m wide:
IMG_4963 shows door + 2 panels + a glass return at the column). IMG_4965 on the other hand fits the SPEC plan
to ~5 px (camera ~(2.1, 0.05), yaw 23 deg). We kept the SPEC plan (other workers build to it) and framed the
4964 test camera to match the horizontal positions of the prints/desk end/nook (~10-30 px).
"""
import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix
from mathutils.geometry import tessellate_polygon

try:
    import materials as M
except Exception:  # pragma: no cover
    import materials_stub as M

# ----------------------------------------------------------------------------------------------------------
# Room specification (edit here or pass a dict with the same keys to build_room)
# ----------------------------------------------------------------------------------------------------------
FT2 = 0.6096
CARPET_EDGE = [(0.0, 1.30), (2.20, 1.05), (4.70, 2.55), (4.65, 4.80)]   # cubic bezier control points

ROOM = dict(
    width=6.40, depth=4.80,
    soffit_z=2.65, soffit_w=0.50, soffit_t=0.12, field_z=2.95, field_overlap=0.20, cove_setback=0.06,
    base_h=0.10,
    nook_x0=4.85,
    arc_p0=(6.40, 0.60), arc_p1=(6.40, 4.20), arc_sagitta=0.55,
    column=(5.80, 6.40, 0.0, 0.60),
    slat_w=0.040, slat_gap=0.020, slat_d=0.021, backing_t=0.018, slat_joint_z=1.10,
    bench_s=(0.15, 3.0), bench_h=0.45, bench_d=0.38,
    lattice_seed=29, lattice_moss=0.45, lattice_member_w=0.075, lattice_member_d=0.12,
    storefront_x=(0.0, 5.80), door=(0.10, 1.05), door_h=2.30, frosted_h=1.10, mullion_max=1.25,
    door_open_deg=0.0,
    carpet_edge=CARPET_EDGE, carpet_strip_w=0.035,
)

# Ceiling fixture plan for the asset worker / scene assembly (assets.py builders, MOUNT='ceiling').
# Estimated from IMG_4964/4965 + video_0.5/video_2: (asset name, x, y, rotation_z)
CEILING_FIXTURES = [
    ("recessed_downlight", 1.20, 1.55, 0.0),
    ("recessed_downlight", 1.20, 3.70, 0.0),
    ("recessed_downlight", 2.95, 3.85, 0.0),
    ("recessed_downlight", 4.55, 3.95, 0.0),
    ("recessed_downlight", 3.05, 1.45, 0.0),
    ("smoke_detector", 2.55, 2.45, 0.0),
    ("ceiling_speaker_round", 2.10, 3.25, 0.0),
    ("ceiling_speaker_round", 4.10, 2.20, 0.0),
    ("ceiling_diffuser_square", 1.52, 4.0, 0.0),      # supply diffuser near desk wall (IMG_4964)
]
RETURN_GRILLE = (0.95, 2.05, 0.60, 1.20)            # x, y, size_x, size_y : linear return grille (IMG_4964 top-left)


# ----------------------------------------------------------------------------------------------------------
# small helpers
# ----------------------------------------------------------------------------------------------------------
def _mat(name):
    return M.get(name) if isinstance(name, str) else name


def _link(ob, collection=None):
    coll = collection or bpy.context.collection
    coll.objects.link(ob)
    return ob


def _v2(p):
    return Vector((p[0], p[1]))


def left_normal(d):
    """2D left normal of direction d (interior side)."""
    return Vector((-d[1], d[0]))


def polyline_length(pts):
    return sum((_v2(pts[i + 1]) - _v2(pts[i])).length for i in range(len(pts) - 1))


def point_at(pts, s):
    """Point and unit tangent at arc length s along polyline pts."""
    acc = 0.0
    for i in range(len(pts) - 1):
        a, b = _v2(pts[i]), _v2(pts[i + 1])
        L = (b - a).length
        if L < 1e-9:
            continue
        if acc + L >= s or i == len(pts) - 2:
            t = max(0.0, min(1.0, (s - acc) / L))
            return a.lerp(b, t), (b - a).normalized()
        acc += L
    a, b = _v2(pts[-2]), _v2(pts[-1])
    return b, (b - a).normalized()


def sub_path(pts, s0, s1, step=0.05):
    """Resampled portion of polyline between arc lengths s0..s1 (keeps original corners)."""
    n = max(2, int(math.ceil((s1 - s0) / step)) + 1)
    return [tuple(point_at(pts, s0 + (s1 - s0) * i / (n - 1))[0]) for i in range(n)]


def arc_points(p0, p1, sagitta, n=48, bulge="left"):
    """Circular arc from p0 to p1 with given sagitta. bulge='left' bends toward the left of p0->p1
    (= toward the room interior for a CCW outline, i.e. a wall bulging INTO the room)."""
    a, b = _v2(p0), _v2(p1)
    c = (b - a).length
    mid = (a + b) / 2
    nrm = left_normal((b - a).normalized())
    if bulge != "left":
        nrm = -nrm
    R = (c * c / 4 + sagitta * sagitta) / (2 * sagitta)
    center = mid + nrm * (sagitta - R)
    a0 = math.atan2(a.y - center.y, a.x - center.x)
    a1 = math.atan2(b.y - center.y, b.x - center.x)
    # go the short way through the apex
    da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
    return [(center.x + R * math.cos(a0 + da * i / n), center.y + R * math.sin(a0 + da * i / n)) for i in range(n + 1)]


def bezier_points(ctrl, n=40):
    p0, p1, p2, p3 = [_v2(p) for p in ctrl]
    out = []
    for i in range(n + 1):
        t = i / n
        q = (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t * t * p2 + t ** 3 * p3
        out.append((q.x, q.y))
    return out


def offset_polyline(pts, d, closed=False):
    """Offset an open/closed polyline by d to its LEFT (negative d = right). Mitered joins (limited)."""
    P = [_v2(p) for p in pts]
    n = len(P)
    out = []
    for i in range(n):
        if closed:
            prev, nxt = P[i - 1], P[(i + 1) % n]
        else:
            prev = P[i - 1] if i > 0 else None
            nxt = P[i + 1] if i < n - 1 else None
        dirs = []
        if prev is not None and (P[i] - prev).length > 1e-9:
            dirs.append((P[i] - prev).normalized())
        if nxt is not None and (nxt - P[i]).length > 1e-9:
            dirs.append((nxt - P[i]).normalized())
        if len(dirs) == 1:
            out.append(P[i] + left_normal(dirs[0]) * d)
            continue
        n0, n1 = left_normal(dirs[0]), left_normal(dirs[1])
        m = n0 + n1
        if m.length < 1e-6:
            out.append(P[i] + n0 * d)
            continue
        m.normalize()
        k = 1.0 / max(0.3, m.dot(n0))
        out.append(P[i] + m * d * k)
    return [(p.x, p.y) for p in out]


def signed_area(poly):
    return 0.5 * sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
                     for i in range(len(poly)))


def offset_polygon(poly, d):
    """Grow (d>0) or shrink (d<0) a simple closed polygon (either winding)."""
    ccw = signed_area(poly) > 0
    return offset_polyline(poly, -d if ccw else d, closed=True)


class MB:
    """Minimal multi-material mesh builder."""

    def __init__(self):
        self.v, self.f, self.mi, self.mats = [], [], [], []

    def _m(self, m):
        m = _mat(m)
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def face(self, verts, m):
        i0 = len(self.v)
        self.v.extend([tuple(p) for p in verts])
        self.f.append(tuple(range(i0, i0 + len(verts))))
        self.mi.append(self._m(m))

    def box_frame(self, mat4, x0, x1, y0, y1, z0, z1, m, skip=()):
        """Axis-aligned box in a local frame given by matrix mat4."""
        c = [mat4 @ Vector(p) for p in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                                        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
        quads = {"-z": (0, 3, 2, 1), "+z": (4, 5, 6, 7), "-y": (0, 1, 5, 4), "+y": (2, 3, 7, 6),
                 "-x": (3, 0, 4, 7), "+x": (1, 2, 6, 5)}
        for k, q in quads.items():
            if k not in skip:
                self.face([c[i] for i in q], m)

    def box(self, x0, x1, y0, y1, z0, z1, m, skip=()):
        self.box_frame(Matrix.Identity(4), x0, x1, y0, y1, z0, z1, m, skip)

    def prism(self, poly, z0, z1, m, m_side=None, caps=True, sides=True):
        """Vertical prism from a 2D polygon (any winding, may be concave)."""
        poly = list(poly)
        if signed_area(poly) < 0:
            poly = poly[::-1]
        if caps:
            tris = tessellate_polygon([[Vector((p[0], p[1], 0)) for p in poly]])
            for t in tris:
                a, b, c = (poly[i] for i in t)
                # tessellate returns tris; orient bottom down, top up
                if signed_area([a, b, c]) < 0:
                    a, c = c, a
                self.face([(a[0], a[1], z1), (b[0], b[1], z1), (c[0], c[1], z1)], m)
                self.face([(c[0], c[1], z0), (b[0], b[1], z0), (a[0], a[1], z0)], m)
        if sides:
            ms = m_side or m
            n = len(poly)
            for i in range(n):
                a, b = poly[i], poly[(i + 1) % n]
                self.face([(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)], ms)

    def ribbon(self, pts, z0, z1, m, flip=False):
        """Vertical strip along an open polyline; faces the LEFT side (flip=True: right side)."""
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            q = [(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)]
            # (a->b, up) has normal to the right; reverse to face left
            self.face(q if flip else q[::-1], m)

    def finish(self, name, collection=None, smooth=False, bevel=0.0, bevel_seg=1, matrix=None, merge=True):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        for m in self.mats:
            me.materials.append(m)
        if self.f:
            me.polygons.foreach_set("material_index", self.mi)
        me.update()
        if merge:
            bm = bmesh.new()
            bm.from_mesh(me)
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
            bm.to_mesh(me)
            bm.free()
        me.shade_smooth() if smooth else me.shade_flat()
        ob = bpy.data.objects.new(name, me)
        if matrix is not None:
            ob.matrix_world = matrix
        if bevel > 0:
            md = ob.modifiers.new("bevel", "BEVEL")
            md.width = bevel
            md.segments = bevel_seg
            md.limit_method = "ANGLE"
            md.angle_limit = math.radians(40)
            md.harden_normals = False
        _link(ob, collection)
        return ob


def _empty(name, collection=None, loc=(0, 0, 0)):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.3
    e.location = loc
    _link(e, collection)
    return e


def _parent(children, parent):
    # parent.matrix_world may not be evaluated yet for fresh objects: use matrix_basis (top-level parents)
    pinv = parent.matrix_basis.inverted()
    for c in children:
        mw = c.matrix_basis.copy()
        c.parent = parent
        c.matrix_parent_inverse = pinv
        c.matrix_basis = mw


# ----------------------------------------------------------------------------------------------------------
# walls
# ----------------------------------------------------------------------------------------------------------
def tiled_wall(p0, p1, height, material="stone_tile_sculpted", base_height=0.10, base_material="carpet_edge_black",
               thickness=0.10, base_depth=0.012, z0=0.0, name="wall", collection=None):
    """Straight wall from p0 to p1 (plan, m). Finished face on the LEFT of p0->p1 lies exactly on the line;
    the wall body extends `thickness` behind it. Optional proud black base (rubber/metal) of `base_height`.
    Returns the wall object (base is part of the same mesh, separate material slot)."""
    a, b = _v2(p0), _v2(p1)
    d = (b - a).normalized()
    n = left_normal(d)
    back = -n * thickness
    mb = MB()
    zt = z0 + height
    A0, B0, A1, B1 = a, b, a + back, b + back
    # face (toward n)
    mb.face([(A0.x, A0.y, z0), (B0.x, B0.y, z0), (B0.x, B0.y, zt), (A0.x, A0.y, zt)][::-1], material)
    mb.face([(A1.x, A1.y, z0), (B1.x, B1.y, z0), (B1.x, B1.y, zt), (A1.x, A1.y, zt)], material)
    mb.face([(A0.x, A0.y, zt), (B0.x, B0.y, zt), (B1.x, B1.y, zt), (A1.x, A1.y, zt)], material)
    mb.face([(A1.x, A1.y, z0), (A0.x, A0.y, z0), (A0.x, A0.y, zt), (A1.x, A1.y, zt)], material)
    mb.face([(B0.x, B0.y, z0), (B1.x, B1.y, z0), (B1.x, B1.y, zt), (B0.x, B0.y, zt)], material)
    if base_height > 0:
        fr = Matrix(((d.x, n.x, 0, a.x), (d.y, n.y, 0, a.y), (0, 0, 1, z0), (0, 0, 0, 1)))
        L = (b - a).length
        mb.box_frame(fr, 0, L, 0.0005, base_depth, 0, base_height, base_material, skip=("-y",))
    return mb.finish(name, collection)


# ----------------------------------------------------------------------------------------------------------
# triangle lattice
# ----------------------------------------------------------------------------------------------------------
def lattice_pattern(length, z0, z1, n_bands=3, pitch=1.0, seed=11, angle_deg=(56.0, 68.0), band_jitter=0.10,
                    full_prob=0.45, rail_drop=0.0, edge_stiles=True, margin=0.0):
    """Generate an irregular timber triangle lattice in wall coordinates (u along wall, z up).
    Horizontal rails split the wall into `n_bands` bands (heights jittered). Diagonal lines of alternating
    slope (+/-, angle_deg from horizontal, random per line) start every ~pitch/2 along the wall; each line is
    drawn over a random run of consecutive bands (`full_prob` = chance it runs floor-to-top), so long straight
    diagonals cross shorter ones and meet rails at T-junctions — the irregular look of the photos. Some
    interior rail pieces between diagonals are dropped (`rail_drop`) to merge cells into rhombi.
    Cells are computed exactly (each band rectangle split by the diagonals drawn in that band); closed
    triangular cells are returned for moss infill.
    Returns dict(segments=[((u0,z0),(u1,z1),kind)], triangles=[[(u,z)*3]], levels=[z...])."""
    rng = random.Random(seed)
    lo_u, hi_u = margin, length - margin
    levels = [z0 + (z1 - z0) * i / n_bands for i in range(n_bands + 1)]
    for i in range(1, n_bands):
        levels[i] += rng.uniform(-band_jitter, band_jitter) * (z1 - z0) / n_bands
    H = z1 - z0
    # diagonal lines: u(z) = u0 + (z - z0) * k
    lines = []
    u = lo_u - H * 0.6 + rng.uniform(0, pitch / 2)
    sgn = 1 if rng.random() < 0.5 else -1
    while u < hi_u + H * 0.6:
        ang = math.radians(rng.uniform(*angle_deg))
        k = sgn / math.tan(ang)
        if rng.random() < full_prob:
            b0, b1 = 0, n_bands - 1
        else:
            b0 = rng.randrange(n_bands)
            b1 = min(n_bands - 1, b0 + rng.randrange(2))
        lines.append((u, k, b0, b1))
        u += pitch / 2 * rng.uniform(0.7, 1.3)
        sgn = -sgn
    segs, cells_all = [], []
    for bi in range(n_bands):
        zb, zt = levels[bi], levels[bi + 1]
        cells = [[(lo_u, zb), (hi_u, zb), (hi_u, zt), (lo_u, zt)]]
        for (u0, k, b0, b1) in lines:
            if not (b0 <= bi <= b1):
                continue
            ua, ub = u0 + (zb - z0) * k, u0 + (zt - z0) * k
            c = _clip_seg(ua, zb, ub, zt, lo_u, hi_u)
            if not c:
                continue
            segs.append((c[0], c[1], "diag"))
            # split convex cells by the infinite line through (ua,zb)-(ub,zt)
            nx, nz = (zt - zb), -(ub - ua)
            d0 = nx * ua + nz * zb
            new = []
            for poly in cells:
                sd = [nx * p[0] + nz * p[1] - d0 for p in poly]
                if all(x >= -1e-9 for x in sd) or all(x <= 1e-9 for x in sd):
                    new.append(poly)
                    continue
                A, B = [], []
                for i in range(len(poly)):
                    p, q = poly[i], poly[(i + 1) % len(poly)]
                    sp, sq = sd[i], sd[(i + 1) % len(poly)]
                    if sp >= 0: A.append(p)
                    if sp <= 0: B.append(p)
                    if (sp > 0 and sq < 0) or (sp < 0 and sq > 0):
                        t = sp / (sp - sq)
                        x = (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
                        A.append(x); B.append(x)
                new += [c_ for c_ in (A, B) if len(c_) >= 3]
            cells = new
        cells_all += [(bi, c_) for c_ in cells]
    # rails: split at every diagonal endpoint on that level, drop some interior pieces
    rail_pts = {i: {lo_u, hi_u} for i in range(n_bands + 1)}
    for (pa, pb, kind) in segs:
        for (uu, zz) in (pa, pb):
            for li, zl in enumerate(levels):
                if abs(zz - zl) < 1e-6:
                    rail_pts[li].add(uu)
    dropped = []
    for li, pts in rail_pts.items():
        us = sorted(pts)
        for i in range(len(us) - 1):
            a_, b_ = us[i], us[i + 1]
            if b_ - a_ < 1e-4:
                continue
            if 0 < li < n_bands and rng.random() < rail_drop and b_ - a_ > 0.3:
                dropped.append((levels[li], a_, b_))
                continue
            segs.append(((a_, levels[li]), (b_, levels[li]), "rail"))
    if edge_stiles:
        segs.append(((lo_u, z0), (lo_u, z1), "stile"))
        segs.append(((hi_u, z0), (hi_u, z1), "stile"))

    def clean(poly):
        out = []
        for i, p in enumerate(poly):
            q = poly[i - 1]
            if math.hypot(p[0] - q[0], p[1] - q[1]) > 1e-4:
                out.append(p)
        res = []
        for i, p in enumerate(out):
            a_, c_ = out[i - 1], out[(i + 1) % len(out)]
            cr = (p[0] - a_[0]) * (c_[1] - a_[1]) - (p[1] - a_[1]) * (c_[0] - a_[0])
            if abs(cr) > 1e-6:
                res.append(p)
        return res

    tris = []
    for bi, poly in cells_all:
        pc = clean(poly)
        if len(pc) != 3:
            continue
        if any(p[0] <= lo_u + 1e-4 or p[0] >= hi_u - 1e-4 for p in pc):
            continue
        if abs(signed_area(pc)) < 0.06:
            continue
        # base edge on a rail must not touch a dropped rail piece
        bad = False
        for (zl, a_, b_) in dropped:
            on = [p for p in pc if abs(p[1] - zl) < 1e-6]
            if len(on) == 2 and min(on[0][0], on[1][0]) < b_ - 1e-4 and max(on[0][0], on[1][0]) > a_ + 1e-4:
                bad = True
        if not bad:
            tris.append(pc)
    return dict(segments=segs, triangles=tris, levels=levels)


def _clip_seg(u0, z0, u1, z1, umin, umax):
    if (u0 < umin and u1 < umin) or (u0 > umax and u1 > umax):
        return None
    def at(u):
        t = (u - u0) / (u1 - u0)
        return (u, z0 + (z1 - z0) * t)
    a, b = (u0, z0), (u1, z1)
    if u0 < umin: a = at(umin)
    if u0 > umax: a = at(umax)
    if u1 < umin: b = at(umin)
    if u1 > umax: b = at(umax)
    if math.hypot(b[0] - a[0], b[1] - a[1]) < 0.05:
        return None
    return a, b


def lattice_wall(p0, p1, z0=0.10, z1=2.65, member_w=0.075, member_d=0.12, n_bands=3, pitch=1.0, seed=11,
                 moss_fill_ratio=0.45, drop_prob=0.0, material="wood_lattice_teak", moss_material="moss_preserved",
                 moss_depth=0.085, name="lattice", collection=None, pattern=None):
    """Irregular timber triangle lattice standing proud of a wall face (the line p0->p1, interior LEFT).
    Members are `member_w` wide in the wall plane and `member_d` deep; each member is its own object whose
    local X runs along the member (veneer grain follows it) and local -Y faces the room. A seeded fraction of
    closed triangles gets a preserved-moss infill panel (`moss_depth` thick, set back from the member face).
    Returns the root Empty (children: members + one moss object)."""
    a, b = _v2(p0), _v2(p1)
    L = (b - a).length
    d = (b - a).normalized()
    n = left_normal(d)
    hw = member_w / 2
    pat = pattern or lattice_pattern(L, z0 + hw, z1 - hw, n_bands=n_bands, pitch=pitch, seed=seed,
                                     rail_drop=drop_prob, margin=hw)
    root = _empty(name, collection, loc=(a.x, a.y, 0))
    kids = []
    rng = random.Random(seed + 101)
    D3, N3, U3 = Vector((d.x, d.y, 0)), Vector((n.x, n.y, 0)), Vector((0, 0, 1))
    for i, ((ua, za), (ub, zb), kind) in enumerate(pat["segments"]):
        pa = Vector((a.x, a.y, 0)) + D3 * ua + U3 * za
        pb = Vector((a.x, a.y, 0)) + D3 * ub + U3 * zb
        X = (pb - pa)
        ln = X.length
        X.normalize()
        Y = -N3
        Z = X.cross(Y)
        if kind == "rail":
            depth = member_d
        elif kind == "stile":
            depth = member_d - 0.006
        else:
            depth = member_d - 0.003 - 0.0015 * (i % 2)
        ext = member_w * 0.5 if kind != "stile" else hw
        mat4 = Matrix((
            (X.x, Y.x, Z.x, pa.x), (X.y, Y.y, Z.y, pa.y), (X.z, Y.z, Z.z, pa.z), (0, 0, 0, 1)))
        mb = MB()
        mb.box(-ext, ln + ext, -depth, -0.001, -member_w / 2, member_w / 2, material, skip=("+y",))
        ob = mb.finish(f"{name}.member.{i:03d}", collection, bevel=0.002, matrix=mat4)
        kids.append(ob)
    # moss infills
    tris = list(pat["triangles"])
    rng.shuffle(tris)
    nm = int(round(moss_fill_ratio * len(tris)))
    mb = MB()
    inset = member_w / 2 + 0.002
    for t in tris[:nm]:
        tri = offset_polygon(t, -inset)
        poly3 = []
        for (u, z) in tri:
            p = Vector((a.x, a.y, 0)) + D3 * u
            poly3.append((p.x, p.y, z))
        # extrude toward room by moss_depth (front face + 3 sides)
        P0 = [Vector(p) + N3 * 0.004 for p in poly3]
        P1 = [Vector(p) + N3 * (0.004 + moss_depth) for p in poly3]
        # front face orientation must face +n
        nrm = (P1[1] - P1[0]).cross(P1[2] - P1[0])
        if nrm.dot(N3) < 0:
            P0, P1 = P0[::-1], P1[::-1]
        mb.face(P1, moss_material)
        for k in range(3):
            j = (k + 1) % 3
            mb.face([P0[k], P0[j], P1[j], P1[k]], moss_material)
    if mb.f:
        mo = mb.finish(f"{name}.moss", collection)
        kids.append(mo)
    _parent(kids, root)
    root["sfo_kind"] = "lattice_wall"
    root["sfo_moss_cells"] = nm
    return root


# ----------------------------------------------------------------------------------------------------------
# slat wall
# ----------------------------------------------------------------------------------------------------------
def slat_wall(path, height, slat_w=0.040, gap=0.020, depth=0.021, z0=0.0, backing_t=0.018,
              slat_material="wood_slat_oak", backing_material="metal_black", felt_material=None,
              joint_z=None, joint_gap=0.003, start_offset=None, bevel=0.0015, name="slatwall", collection=None):
    """Acoustic slat wall along any plan path (straight or curved polyline, interior LEFT).
    Geometry: a black backing ribbon (`backing_t` thick, face at path + backing_t) and real slats
    (`slat_w` x `depth`, every slat_w+gap along the path arc-length), each slat oriented to the local path
    tangent. Slats are boxes in ONE mesh (8 verts each; a 4 m curved wall is ~600 verts - lighter than instancing
    overhead) with an optional horizontal panel joint at `joint_z`. Returns (backing_obj, slats_obj).
    `path` passes along the structural wall line; slat front face ends up at path + backing_t + depth."""
    felt_material = felt_material or backing_material
    L = polyline_length(path)
    pitch = slat_w + gap
    n = int((L - slat_w) // pitch) + 1
    if start_offset is None:
        start_offset = (L - (n - 1) * pitch) / 2          # centre the slat run
    # backing
    mb = MB()
    front = offset_polyline(path, backing_t)
    mb.ribbon(front, z0, z0 + height, felt_material)
    mb.ribbon(path, z0, z0 + height, backing_material, flip=True)
    for p, q in ((path[0], front[0]), (path[-1], front[-1])):
        mb.face([(p[0], p[1], z0), (q[0], q[1], z0), (q[0], q[1], z0 + height), (p[0], p[1], z0 + height)],
                backing_material)
    # top cap
    for i in range(len(path) - 1):
        a, b, c, d_ = path[i], path[i + 1], front[i + 1], front[i]
        mb.face([(a[0], a[1], z0 + height), (b[0], b[1], z0 + height), (c[0], c[1], z0 + height),
                 (d_[0], d_[1], z0 + height)], backing_material)
    back = mb.finish(f"{name}.backing", collection)
    # slats
    sb = MB()
    zsegs = [(z0, z0 + height)]
    if joint_z is not None and z0 < joint_z < z0 + height:
        zsegs = [(z0, joint_z - joint_gap / 2), (joint_z + joint_gap / 2, z0 + height)]
    for i in range(n):
        s = start_offset + i * pitch
        p, t = point_at(path, s)
        nn = left_normal(t)
        o = p + nn * backing_t
        X = Vector((t.x, t.y, 0))
        Y = Vector((-nn.x, -nn.y, 0))          # local -Y faces the room
        fr = Matrix(((X.x, Y.x, 0, o.x), (X.y, Y.y, 0, o.y), (0, 0, 1, 0), (0, 0, 0, 1)))
        for (za, zb) in zsegs:
            sb.box_frame(fr, -slat_w / 2, slat_w / 2, -depth, 0.0, za, zb, slat_material, skip=("+y",))
    slats = sb.finish(f"{name}.slats", collection, bevel=bevel)
    back["sfo_kind"] = "slat_wall_backing"
    slats["sfo_kind"] = "slat_wall_slats"
    slats["sfo_slat_count"] = n
    return back, slats


# ----------------------------------------------------------------------------------------------------------
# bench plinth
# ----------------------------------------------------------------------------------------------------------
def curved_bench(path, height=0.45, depth=0.38, top_t=0.03, overhang=0.015, toe_h=0.05, toe_inset=0.04,
                 round_start=False, round_end=True, top_material="metal_black", body_material="wood_cabinet_oak",
                 toe_material="plastic_black", name="bench", collection=None):
    """Built-in bench/plinth that follows a wall path (interior LEFT; the path is the wall face the bench backs
    onto). Oak body, black solid-surface top with `overhang`, recessed black toe kick, optional rounded
    (semicircular) ends. Returns the bench object."""
    back = [_v2(p) for p in path]
    frontp = [_v2(p) for p in offset_polyline(path, depth)]

    def outline(dd, extra=0.0):
        f = [_v2(p) for p in offset_polyline(path, dd)]
        b = [_v2(p) for p in offset_polyline(path, -extra)] if extra else back
        poly = [tuple(p) for p in b]
        # end cap at path end
        if round_end:
            p_b, p_f = b[-1], f[-1]
            c = (p_b + p_f) / 2
            r = (p_f - p_b).length / 2
            t = (back[-1] - back[-2]).normalized()
            for k in range(1, 12):
                ang = math.pi * k / 12
                v = (p_b - c).normalized() * math.cos(ang) + t * math.sin(ang)
                poly.append(tuple(c + v * r))
        poly += [tuple(p) for p in f[::-1]]
        if round_start:
            p_b, p_f = b[0], f[0]
            c = (p_b + p_f) / 2
            r = (p_f - p_b).length / 2
            t = -(back[1] - back[0]).normalized()
            for k in range(1, 12):
                ang = math.pi * k / 12
                v = (p_f - c).normalized() * math.cos(ang) + t * math.sin(ang)
                poly.append(tuple(c + v * r))
        return poly

    mb = MB()
    body = outline(depth)
    mb.prism(outline(depth - toe_inset), 0.0, toe_h, toe_material, caps=False)
    mb.prism(body, toe_h, height - top_t, body_material)
    top = outline(depth + overhang)
    mb.prism(top, height - top_t, height, top_material)
    ob = mb.finish(name, collection, bevel=0.003, bevel_seg=2)
    ob["sfo_kind"] = "curved_bench"
    return ob


# ----------------------------------------------------------------------------------------------------------
# storefront
# ----------------------------------------------------------------------------------------------------------
def storefront(p0, p1, height=2.65, mullion_max=1.25, door=(0.10, 1.05), door_h=2.30, frosted_h=1.10,
               frame_w=0.05, frame_d=0.10, sill_h=0.03, door_open_deg=0.0, hinge="start",
               frame_material="metal_black", glass_material="glass_clear", frosted_material="glass_frosted",
               handle_material="metal_black", name="storefront", collection=None):
    """Aluminium storefront along p0->p1 (interior LEFT): head, sill, jambs, mullions (bays <= mullion_max),
    a door (u-range `door` along the line) with transom bar and transom glass, frosted film band 0..frosted_h
    on every pane (the photos show an etched band with a soft top edge - here a hard edge), and a glazed door
    leaf with black stiles and lever. door_open_deg rotates the leaf into the room about its hinge.
    Returns root Empty."""
    a, b = _v2(p0), _v2(p1)
    L = (b - a).length
    d = (b - a).normalized()
    n = left_normal(d)
    fr = Matrix(((d.x, -n.x, 0, a.x), (d.y, -n.y, 0, a.y), (0, 0, 1, 0), (0, 0, 0, 1)))  # local -Y = room
    root = _empty(name, collection, loc=(a.x, a.y, 0))
    fw, fd = frame_w, frame_d
    y0, y1 = -fd / 2, fd / 2
    mb = MB()
    # bays
    du0, du1 = door if door else (None, None)
    posts = {0.0, L}
    if door:
        posts |= {du0, du1}
    spans = []
    ps = sorted(posts)
    for i in range(len(ps) - 1):
        s0, s1 = ps[i], ps[i + 1]
        if door and abs(s0 - du0) < 1e-6 and abs(s1 - du1) < 1e-6:
            continue
        nb = max(1, int(math.ceil((s1 - s0) / mullion_max - 1e-6)))
        for k in range(1, nb):
            posts.add(s0 + (s1 - s0) * k / nb)
    ps = sorted(posts)
    for u in ps:
        x0 = max(0.0, u - fw / 2) if u > 0 else 0.0
        x1 = min(L, u + fw / 2) if u < L else L
        if u == 0.0: x1 = fw
        if u == L: x0 = L - fw
        mb.box_frame(fr, x0, x1, y0, y1, 0.0, height, frame_material)
    mb.box_frame(fr, 0, L, y0, y1, height - fw, height, frame_material)                 # head
    # sill (not under the door)
    for i in range(len(ps) - 1):
        s0, s1 = ps[i], ps[i + 1]
        is_door = door and abs(s0 - du0) < 1e-6 and abs(s1 - du1) < 1e-6
        if not is_door:
            mb.box_frame(fr, s0, s1, y0, y1, 0.0, sill_h, frame_material)
    # glass panes
    gt = 0.006
    for i in range(len(ps) - 1):
        s0, s1 = ps[i] + fw / 2, ps[i + 1] - fw / 2
        if i == 0: s0 = fw
        if i == len(ps) - 2: s1 = L - fw
        is_door = door and abs(ps[i] - du0) < 1e-6 and abs(ps[i + 1] - du1) < 1e-6
        if is_door:
            mb.box_frame(fr, ps[i], ps[i + 1], y0, y1, door_h, door_h + fw, frame_material)  # transom bar
            mb.box_frame(fr, s0, s1, -gt, gt, door_h + fw, height - fw, glass_material)
            continue
        mb.box_frame(fr, s0, s1, -gt, gt, sill_h, frosted_h, frosted_material)
        mb.box_frame(fr, s0, s1, -gt, gt, frosted_h, height - fw, glass_material, skip=("-z",))
    frame = mb.finish(f"{name}.frame_glass", collection, bevel=0.0015, matrix=None)
    frame.matrix_world = fr
    kids = [frame]
    if door:
        w = du1 - du0 - 0.006
        leaf_t = 0.045
        lb = MB()
        st, rt, rb = 0.055, 0.06, 0.11
        lb.box(0, st, -leaf_t / 2, leaf_t / 2, 0.005, door_h - 0.004, frame_material)
        lb.box(w - st, w, -leaf_t / 2, leaf_t / 2, 0.005, door_h - 0.004, frame_material)
        lb.box(st, w - st, -leaf_t / 2, leaf_t / 2, door_h - 0.004 - rt, door_h - 0.004, frame_material)
        lb.box(st, w - st, -leaf_t / 2, leaf_t / 2, 0.005, rb, frame_material)
        lb.box(st, w - st, -gt, gt, rb, frosted_h, frosted_material)
        lb.box(st, w - st, -gt, gt, frosted_h, door_h - 0.004 - rt, glass_material, skip=("-z",))
        # lever handles both sides at 1.05 m, on the free edge
        hx = w - 0.075 if hinge == "start" else 0.075
        for sgn in (-1, 1):
            y_in = sgn * leaf_t / 2
            lb.box(hx - 0.012, hx + 0.012, min(y_in, y_in + sgn * 0.05), max(y_in, y_in + sgn * 0.05),
                   1.03, 1.06, handle_material)
            lx0, lx1 = (hx - 0.14, hx) if hinge == "start" else (hx, hx + 0.14)
            lb.box(lx0, lx1, min(y_in + sgn * 0.045, y_in + sgn * 0.065), max(y_in + sgn * 0.045, y_in + sgn * 0.065),
                   1.03, 1.06, handle_material)
        hinge_u = du0 + 0.003 if hinge == "start" else du1 - 0.003
        ang = math.radians(door_open_deg)
        if hinge == "start":
            local = Matrix.Translation((hinge_u, 0, 0)) @ Matrix.Rotation(-ang, 4, "Z")
        else:
            local = Matrix.Translation((hinge_u, 0, 0)) @ Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((-w, 0, 0))
        leaf = lb.finish(f"{name}.door_leaf", collection, bevel=0.0015)
        leaf.matrix_world = fr @ local
        kids.append(leaf)
    _parent(kids, root)
    root["sfo_kind"] = "storefront"
    return root


# ----------------------------------------------------------------------------------------------------------
# ceiling: soffit + cove + acoustic field
# ----------------------------------------------------------------------------------------------------------
def soffit_with_cove(outline, soffit_w=0.50, soffit_z=2.65, soffit_t=0.12, field_z=2.95, field_overlap=0.20,
                     cove_setback=0.06, outer=None, material="drywall_white", led_strip=True,
                     led_material="led_warm_emission", name="soffit", collection=None):
    """Perimeter drywall soffit with a concealed LED cove.
    outline: room outline polygon (interior walls, may include sampled arcs). The soffit is a solid ring from
    `outer` (default: outline grown 0.12 m into the walls) to the opening (outline shrunk by soffit_w), from
    soffit_z to soffit_z+soffit_t. Above it a 'cove pocket' closes against the field ceiling, which (see
    acoustic_ceiling) should span outline shrunk by soffit_w - field_overlap at field_z. The LED path sits on
    the soffit top `cove_setback` behind the edge; it's returned for lighting.led_cove().
    Returns dict(soffit=obj, cove_back=obj, strip=obj|None, led_path=[(x,y,z)], field_poly=[(x,y)],
    opening=[(x,y)])."""
    opening = offset_polygon(outline, -soffit_w)
    outer = outer or offset_polygon(outline, 0.12)
    mb = MB()
    ztop = soffit_z + soffit_t
    o3 = [Vector((p[0], p[1], 0)) for p in outer]
    i3 = [Vector((p[0], p[1], 0)) for p in opening]
    tris = tessellate_polygon([o3, i3])
    allp = list(outer) + list(opening)
    for t in tris:
        p = [allp[i] for i in t]
        if signed_area(p) < 0:
            p = p[::-1]
        mb.face([(q[0], q[1], ztop) for q in p], material)
        mb.face([(q[0], q[1], soffit_z) for q in p[::-1]], material)
    # inner edge face (faces into the opening)
    op = opening if signed_area(opening) > 0 else opening[::-1]
    for i in range(len(op)):
        a, b = op[i], op[(i + 1) % len(op)]
        mb.face([(a[0], a[1], soffit_z), (b[0], b[1], soffit_z), (b[0], b[1], ztop), (a[0], a[1], ztop)][::-1],
                material)
    soffit = mb.finish(name, collection)
    # cove pocket back wall (closes the cavity above the soffit, just outside the field edge)
    field_poly = offset_polygon(outline, -(soffit_w - field_overlap))
    back_poly = offset_polygon(outline, -(soffit_w - field_overlap - 0.02))
    cb = MB()
    bp = back_poly if signed_area(back_poly) > 0 else back_poly[::-1]
    for i in range(len(bp)):
        a, b = bp[i], bp[(i + 1) % len(bp)]
        cb.face([(a[0], a[1], ztop), (b[0], b[1], ztop), (b[0], b[1], field_z + 0.01), (a[0], a[1], field_z + 0.01)][::-1],
                material)
    cove_back = cb.finish(f"{name}.cove_back", collection)
    led2 = offset_polygon(outline, -(soffit_w - cove_setback))
    if signed_area(led2) < 0:
        led2 = led2[::-1]
    led_path = [(p[0], p[1], ztop + 0.004) for p in led2]
    strip = None
    if led_strip:
        sb = MB()
        inner = offset_polygon(outline, -(soffit_w - cove_setback - 0.006))
        outer2 = offset_polygon(outline, -(soffit_w - cove_setback + 0.006))
        inner = inner if signed_area(inner) > 0 else inner[::-1]
        outer2 = outer2 if signed_area(outer2) > 0 else outer2[::-1]
        for i in range(len(inner)):
            j = (i + 1) % len(inner)
            sb.face([(outer2[i][0], outer2[i][1], ztop + 0.002), (outer2[j][0], outer2[j][1], ztop + 0.002),
                     (inner[j][0], inner[j][1], ztop + 0.002), (inner[i][0], inner[i][1], ztop + 0.002)], led_material)
        strip = sb.finish(f"{name}.led_strip", collection)
        strip.visible_shadow = False
    soffit["sfo_kind"] = "soffit"
    return dict(soffit=soffit, cove_back=cove_back, strip=strip, led_path=led_path, field_poly=field_poly,
                opening=opening)


def acoustic_ceiling(field_poly, z=2.95, grid=FT2, grid_origin=None, material="acoustic_ceiling",
                     return_grille=None, name="ceiling_field", collection=None):
    """Flat acoustic-tile ceiling over `field_poly` at height z, facing down. The 2x2 ft seams come from the
    material (object-space), so the object origin is placed on a grid node: by default the grid is centred on
    the field's bounding box. Optional `return_grille`=(x, y, sx, sy) adds a dark recessed linear return grille
    (cut as a black-louvred panel). Returns the ceiling object."""
    xs = [p[0] for p in field_poly]
    ys = [p[1] for p in field_poly]
    if grid_origin is None:
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        grid_origin = (cx - grid / 2, cy - grid / 2)
    gx, gy = grid_origin
    mb = MB()
    poly = field_poly if signed_area(field_poly) > 0 else field_poly[::-1]
    loc = [(p[0] - gx, p[1] - gy) for p in poly]
    tris = tessellate_polygon([[Vector((p[0], p[1], 0)) for p in loc]])
    for t in tris:
        p = [loc[i] for i in t]
        if signed_area(p) > 0:
            p = p[::-1]           # face down
        mb.face([(q[0], q[1], 0.0) for q in p], material)
    ob = mb.finish(name, collection)
    ob.location = (gx, gy, z)
    if return_grille:
        x, y, sx, sy = return_grille
        g = MB()
        # frame + louvres (dark interior)
        g.box(-sx / 2, sx / 2, -sy / 2, sy / 2, -0.004, -0.001, "plastic_white", skip=("+z",))
        nl = int(sy / 0.025)
        for k in range(nl):
            yy = -sy / 2 + 0.02 + k * (sy - 0.04) / max(1, nl - 1)
            g.box(-sx / 2 + 0.02, sx / 2 - 0.02, yy - 0.002, yy + 0.002, -0.004, 0.03, "plastic_white")
        g.box(-sx / 2 + 0.02, sx / 2 - 0.02, -sy / 2 + 0.02, sy / 2 - 0.02, 0.06, 0.065, "plastic_black")
        go = g.finish(f"{name}.return_grille", collection)
        go.location = (x, y, z)
        # hole in the ceiling: cheap trick - the grille interior box occludes; ceiling face is double here,
        # so push the grille face slightly below and accept
        go["sfo_kind"] = "return_grille"
    ob["sfo_kind"] = "acoustic_ceiling"
    return ob


# ----------------------------------------------------------------------------------------------------------
# floor
# ----------------------------------------------------------------------------------------------------------
def floor_zones(outline, carpet_poly=None, carpet_edge=None, edge_w=0.035, carpet_t=0.007, margin=0.12,
                floor_material="lvp_floor_oak", carpet_material="carpet_grey", edge_material="carpet_edge_black",
                name="floor", collection=None):
    """Floor: hard floor slab (top at z=0) over outline grown by `margin`, an inset carpet zone (`carpet_poly`,
    top at z=carpet_t) and a rounded black transition strip along `carpet_edge` (open polyline, usually the
    free curved edge of the carpet). Returns dict(floor, carpet, strip)."""
    mb = MB()
    mb.prism(offset_polygon(outline, margin), -0.02, 0.0, floor_material)
    fl = mb.finish(name, collection)
    out = dict(floor=fl, carpet=None, strip=None)
    if carpet_poly:
        cb = MB()
        cb.prism(carpet_poly, 0.0005, carpet_t, carpet_material)
        out["carpet"] = cb.finish(f"{name}.carpet", collection)
    if carpet_edge:
        sb = MB()
        l = offset_polyline(carpet_edge, edge_w / 2)
        r = offset_polyline(carpet_edge, -edge_w / 2)
        mid = carpet_edge
        h = carpet_t + 0.0015
        for i in range(len(mid) - 1):
            j = i + 1
            # two sloped quads (low ramp profile)
            sb.face([(r[i][0], r[i][1], 0.0005), (r[j][0], r[j][1], 0.0005), (mid[j][0], mid[j][1], h),
                     (mid[i][0], mid[i][1], h)], edge_material)
            sb.face([(mid[i][0], mid[i][1], h), (mid[j][0], mid[j][1], h), (l[j][0], l[j][1], carpet_t - 0.001),
                     (l[i][0], l[i][1], carpet_t - 0.001)], edge_material)
        st = sb.finish(f"{name}.carpet_edge", collection)
        st.data.shade_smooth()
        out["strip"] = st
    return out


# ----------------------------------------------------------------------------------------------------------
# column
# ----------------------------------------------------------------------------------------------------------
def slat_column(x0, x1, y0, y1, height, faces=("-x", "+y"), name="column", collection=None, **slat_kw):
    """Rectangular column core (black) with slat cladding on the listed faces ('-x','+x','-y','+y')."""
    mb = MB()
    mb.box(x0, x1, y0, y1, 0.0, height, "metal_black")
    core = mb.finish(f"{name}.core", collection)
    # paths run so the outside of the column is on the LEFT
    paths = {"-x": [(x0, y0), (x0, y1)], "+y": [(x0, y1), (x1, y1)], "+x": [(x1, y1), (x1, y0)],
             "-y": [(x1, y0), (x0, y0)]}
    objs = [core]
    for f in faces:
        objs += list(slat_wall(paths[f], height, name=f"{name}.{f}", collection=collection, **slat_kw))
    return objs


# ----------------------------------------------------------------------------------------------------------
# THIS ROOM
# ----------------------------------------------------------------------------------------------------------
def room_outline(spec=None):
    """Plan outline (CCW, interior left) used for soffit / floor. Includes the sampled slat-wall arc."""
    s = dict(ROOM, **(spec or {}))
    W, D = s["width"], s["depth"]
    arc = arc_points(s["arc_p0"], s["arc_p1"], s["arc_sagitta"], n=32)
    cx0 = s["column"][0]
    return [(0.0, 0.0), (cx0, 0.0)] + arc + [(W, D), (0.0, D)]


def slat_wall_path(spec=None):
    """Structural line of the curved + straight slat wall (front of column back to the nook corner)."""
    s = dict(ROOM, **(spec or {}))
    arc = arc_points(s["arc_p0"], s["arc_p1"], s["arc_sagitta"], n=48)
    return arc + [(s["width"], s["depth"])]


def build_room(spec_dict=None, collection_name="SFO_Room_Shell", parent_collection=None):
    """Build the SFO Club work-room shell (walls, lattice, slat walls, column, bench, storefront, soffit+cove,
    acoustic ceiling, floor zones). Furniture/props/fixtures are NOT built here (assets.py; see
    CEILING_FIXTURES for the fixture plan). Returns the new Collection; lighting info is stored on it as
    custom props: coll['led_path'] (flat xyz list), coll['field_z'], coll['soffit_z']."""
    s = dict(ROOM, **(spec_dict or {}))
    coll = bpy.data.collections.new(collection_name)
    (parent_collection or bpy.context.scene.collection).children.link(coll)
    W, D, H = s["width"], s["depth"], s["soffit_z"]
    bh = s["base_h"]
    nx = s["nook_x0"]
    # --- tiled walls
    tiled_wall((nx, D), (0.0, D), H, base_height=bh, name="arch.wall_back", collection=coll)
    tiled_wall((0.0, D), (0.0, 0.0), H, base_height=bh, name="arch.wall_left", collection=coll)
    # --- lattice over left wall
    lattice_wall((0.0, D), (0.0, 0.06), z0=bh, z1=H, member_w=s["lattice_member_w"], member_d=s["lattice_member_d"],
                 seed=s["lattice_seed"], moss_fill_ratio=s["lattice_moss"], name="arch.lattice", collection=coll)
    # --- slat walls
    sk = dict(slat_w=s["slat_w"], gap=s["slat_gap"], depth=s["slat_d"], backing_t=s["backing_t"],
              joint_z=s["slat_joint_z"])
    path = slat_wall_path(s)
    slat_wall(path, H, name="arch.slat_curved", collection=coll, **sk)
    slat_wall([(W, D), (nx, D)], H, name="arch.slat_nook", collection=coll, **sk)
    c = s["column"]
    slat_column(c[0], c[1], c[2], c[3], H, faces=("-x", "+y"), name="arch.column", collection=coll, **sk)
    # --- bench along the curved wall's slat face
    face = offset_polyline(path, s["backing_t"] + s["slat_d"])
    bs0, bs1 = s["bench_s"]
    # bench runs front->back along path direction; rounded end toward the front (path start)
    curved_bench(sub_path(face, bs0, bs1), height=s["bench_h"], depth=s["bench_d"], round_start=True,
                 round_end=False, name="arch.bench", collection=coll)
    # --- storefront
    sx0, sx1 = s["storefront_x"]
    storefront((sx0, 0.0), (sx1, 0.0), height=H, mullion_max=s["mullion_max"], door=s["door"], door_h=s["door_h"],
               frosted_h=s["frosted_h"], door_open_deg=s["door_open_deg"], name="arch.storefront", collection=coll)
    # --- ceiling
    outline = room_outline(s)
    cs = soffit_with_cove(outline, soffit_w=s["soffit_w"], soffit_z=H, soffit_t=s["soffit_t"],
                          field_z=s["field_z"], field_overlap=s["field_overlap"], cove_setback=s["cove_setback"],
                          outer=[(-0.15, -0.15), (W + 0.15, -0.15), (W + 0.15, D + 0.15), (-0.15, D + 0.15)],
                          name="arch.soffit", collection=coll)
    acoustic_ceiling(cs["field_poly"], z=s["field_z"], return_grille=RETURN_GRILLE, name="arch.ceiling",
                     collection=coll)
    # --- floor
    edge = bezier_points(s["carpet_edge"], n=48)
    carpet = [(0.0, D)] + edge + [(edge[-1][0], D)]
    floor_zones([(0, 0), (W, 0), (W, D), (0, D)], carpet_poly=carpet, carpet_edge=edge, edge_w=s["carpet_strip_w"],
                name="arch.floor", collection=coll)
    # --- store lighting hooks
    coll["led_path"] = [v for p in cs["led_path"] for v in p]
    coll["field_z"] = s["field_z"]
    coll["soffit_z"] = H
    coll["room_w"] = W
    coll["room_d"] = D
    return coll


# ----------------------------------------------------------------------------------------------------------
# MEASURED PLAN (P7 photogrammetry of the photos + video; see contrib/p7-room-measure/PLAN.md)
# Frame: x along the desk wall from the lattice wall, y from the storefront glass (y=0) to the desk wall.
# ----------------------------------------------------------------------------------------------------------
ROOM_MEASURED = dict(
    width=6.20, depth=6.64,
    soffit_z=2.98, soffit_t=0.04, soffit_w=0.40, field_z=3.14, field_overlap=0.20, cove_setback=0.06,
    base_h=0.10,
    # angled slat partition (free end near the storefront -> end wall), then the slat-clad end wall
    # measured bench front edge (z 0.45) from IMG_4964 + IMG_4974; the partition runs behind it
    bench_front=[(1.59, 2.50), (1.72, 2.66), (2.05, 2.92), (2.42, 3.16), (2.93, 3.39), (3.36, 3.60), (3.54, 3.68),
                 (4.05, 3.94)],
    slat_run=[(4.50, 3.72), (5.40, 4.20), (6.20, 4.64), (6.20, 6.64)],
    bench_h=0.45, bench_d=0.42,
    slat_w=0.040, slat_gap=0.020, slat_d=0.021, backing_t=0.018, slat_joint_z=1.10,
    lattice_seed=5, lattice_pitch=1.5, lattice_drop=0.3, lattice_moss=0.6, lattice_member_w=0.075,
    lattice_member_d=0.12,
    storefront=((0.0, 0.0), (1.97, 0.0)), door=(0.09, 0.96), door_h=2.85, frosted_h=1.10, mullion_max=1.25,
    glass_return=((1.97, 0.0), (2.62, 0.65)),
    door_open_deg=80.0,
    carpet_edge_pts=[(0.0, 3.13), (1.98, 4.02), (3.06, 4.50), (3.96, 4.91), (4.78, 5.28), (5.17, 5.66),
                     (5.30, 6.10), (5.30, 6.64)],
    carpet_strip_w=0.035,
)
CEILING_FIXTURES_MEASURED = [
    ("ceiling_diffuser_square", 2.19, 5.90, 0.0),
    ("smoke_detector", 2.02, 5.39, 0.0),
    ("smoke_detector", 5.22, 5.39, 0.0),
    ("ceiling_speaker_round", 4.76, 6.00, 0.0),
    ("ceiling_speaker_round", 1.78, 4.71, 0.0),
]
DOWNLIGHTS_MEASURED = [(3.65, 5.36), (5.67, 5.36), (1.05, 3.20), (1.20, 1.30), (3.10, 4.35)]
RETURN_GRILLE_MEASURED = (1.335, 4.73, 0.45, 0.56)


def slat_path_measured(s):
    """Partition structural line: back closing segment start, then the wall line behind the measured bench
    (bench front offset by bench depth + slat thickness), then the straight run to the end wall, then the end
    wall. The free end therefore wraps the way the bench does in IMG_4964/4974."""
    t = s["backing_t"] + s["slat_d"]
    bf = [tuple(p) for p in s["bench_front"]]
    behind = [tuple(p) for p in offset_polyline(bf, -(s["bench_d"] + t))]
    return [tuple(s["glass_return"][1])] + behind + [tuple(p) for p in s["slat_run"]]


def room_outline_measured(s):
    """CCW outline: storefront, glass return, slat partition (its unseen back side closes the polygon), end
    wall, desk wall, lattice wall."""
    return [(0.0, 0.0), tuple(s["glass_return"][0])] + slat_path_measured(s) + [(0.0, s["depth"])]


def build_room_measured(spec_dict=None, collection_name="SFO_Room_Shell", parent_collection=None):
    """Build the SFO Club work room to the MEASURED plan (ROOM_MEASURED). Same outputs/hooks as build_room()."""
    s = dict(ROOM_MEASURED, **(spec_dict or {}))
    coll = bpy.data.collections.new(collection_name)
    (parent_collection or bpy.context.scene.collection).children.link(coll)
    W, D, H = s["width"], s["depth"], s["soffit_z"]
    bh = s["base_h"]
    tiled_wall((W, D), (0.0, D), H, base_height=bh, name="arch.wall_back", collection=coll)
    tiled_wall((0.0, D), (0.0, 0.0), H, base_height=bh, name="arch.wall_left", collection=coll)
    lattice_wall((0.0, D), (0.0, 0.06), z0=bh, z1=H, member_w=s["lattice_member_w"], member_d=s["lattice_member_d"],
                 seed=s["lattice_seed"], moss_fill_ratio=s["lattice_moss"], pitch=s.get("lattice_pitch", 1.0),
                 n_bands=s.get("lattice_bands", 3), drop_prob=s.get("lattice_drop", 0.0),
                 name="arch.lattice", collection=coll)
    sk = dict(slat_w=s["slat_w"], gap=s["slat_gap"], depth=s["slat_d"], backing_t=s["backing_t"],
              joint_z=s["slat_joint_z"])
    path = slat_path_measured(s)
    slat_wall(path[1:-1], H, name="arch.slat_partition", collection=coll, **sk)
    slat_wall(path[:2], H, name="arch.slat_partition_back", collection=coll, **sk)
    slat_wall(path[-2:], H, name="arch.slat_endwall", collection=coll, **sk)
    # bench: its measured FRONT edge, offset back by its depth onto the slat face
    bf = [tuple(p) for p in s["bench_front"]]
    curved_bench(offset_polyline(bf, -s["bench_d"]), height=s["bench_h"], depth=s["bench_d"], round_start=True,
                 round_end=False, name="arch.bench", collection=coll)
    (a, b) = s["storefront"]
    storefront(a, b, height=H, mullion_max=s["mullion_max"], door=s["door"], door_h=s["door_h"],
               frosted_h=s["frosted_h"], door_open_deg=s["door_open_deg"], name="arch.storefront", collection=coll)
    (a, b) = s["glass_return"]
    storefront(a, b, height=H, mullion_max=s["mullion_max"], door=None, frosted_h=s["frosted_h"],
               name="arch.storefront_return", collection=coll)
    outline = room_outline_measured(s)
    cs = soffit_with_cove(outline, soffit_w=s["soffit_w"], soffit_z=H, soffit_t=s["soffit_t"],
                          field_z=s["field_z"], field_overlap=s["field_overlap"], cove_setback=s["cove_setback"],
                          outer=offset_polygon(outline, 0.3), name="arch.soffit", collection=coll)
    acoustic_ceiling(cs["field_poly"], z=s["field_z"], return_grille=RETURN_GRILLE_MEASURED, name="arch.ceiling",
                     collection=coll)
    edge = [tuple(p) for p in s["carpet_edge_pts"]]
    carpet = [(0.0, D)] + edge
    floor_zones(outline, carpet_poly=carpet, carpet_edge=edge, edge_w=s["carpet_strip_w"],
                name="arch.floor", collection=coll)
    coll["led_path"] = [v for p in cs["led_path"] for v in p]
    coll["field_z"] = s["field_z"]
    coll["soffit_z"] = H
    coll["room_w"] = W
    coll["room_d"] = D
    return coll
