"""Voxel house — V4 block-built furniture + decor dressing.

Original block-style furniture on a 1/16 m sub-grid (posts 0.0625/0.125 m, slabs, stair-shaped chairs) with
real-world construction detail: separate planks with 1.5 mm gaps and per-plank grain/tone, end grain on cut
ends, 3 mm edge bevels, pegs, blackened iron straps and rivets, sculpted drape cloth on the bed, and shelves
dressed with the SFO library's books, vases, stones and ferns.

    import sys; sys.path.insert(0, "<this folder>"); sys.path.insert(0, LIB)
    import furniture as F
    F.build("block_table", location=(3, 4, 1.0), rotation_z=0.0, w=2.0)
    F.NAMES; F.INFO; F.MOUNT

Conventions = assets.py: metres, Z up, origin at the bottom-centre of the footprint, front faces -Y.
build() goes through assets.build(), so repeated calls with identical params share mesh data.
"""
import math
import os
import random
import sys

import bpy
import bmesh
from mathutils import Vector, Matrix, Euler, noise

_HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.environ.get("SFO_LIB") or next((p for p in ("/home/claude/lib", "/mnt/project-files/sfo_club/lib")
                                         if os.path.isdir(p)), None)
if LIB and LIB not in sys.path:
    sys.path.insert(0, LIB)

import materials as M          # noqa: E402
import assets as A             # noqa: E402
import decor as D              # noqa: E402
from assets import MB, TAU, _root, _link  # noqa: E402

D.install()
U = 0.0625                     # 1/16 block: the furniture sub-grid
GAP = 0.0015                   # gap between planks


# ==========================================================================================================
# materials (prefix vx_). Wood re-uses the library's SFO_WoodGrain node group.
# ==========================================================================================================
def _attr(t, name):
    nd = t.node("ShaderNodeAttribute")
    nd.attribute_name = name
    nd.attribute_type = "GEOMETRY"
    return nd.outputs["Fac"]


def _wood(name, light, dark, ring=70.0, ring_c=0.45, fig_c=0.4, pore=0.35, rough=0.5, coat=0.0, tint=0.14,
          streak=0.15, knot=0.15):
    """Solid-wood planks. Reads face attributes written by VB: vx_rand (per-plank 0..1: offsets the grain and
    tints the board) and vx_grain (0 grain along box-u, 1 along box-v, 2 end grain -> rings)."""
    m, t, b, out = M._new_material(name)
    u, v, w = t.sep(t.box())
    rnd = _attr(t, "vx_rand")
    g = _attr(t, "vx_grain")
    isv = t.math("COMPARE", g, 1.0, 0.25)
    isend = t.math("GREATER_THAN", g, 1.5)
    along = t.lerp(t.lerp(u, v, isv), w, isend)
    a2 = t.lerp(t.lerp(v, u, isv), u, isend)
    a3 = t.lerp(w, v, isend)
    vec = t.comb(t.add(along, t.mul(rnd, 53.1)), t.add(a2, t.mul(rnd, 0.37)), t.add(a3, t.mul(rnd, 0.21)))
    wood = t.group("SFO_WoodGrain", Vector=vec, Light_Color=M.srgb(light), Dark_Color=M.srgb(dark),
                   Ring_Density=ring, Ring_Contrast=ring_c, Figure_Contrast=fig_c, Pore_Strength=pore,
                   Seed=t.mul(rnd, 97.0), Streak_Amount=streak, Knot_Amount=knot)
    tone = t.add(1.0 - tint, t.mul(rnd, 2 * tint))
    tone = t.mul(tone, t.lerp(1.0, 0.78, isend))           # end grain soaks up oil -> darker
    col = t.scalec(wood.outputs["Color"], tone)
    P = M.P
    P(b, Base_Color=col)
    rv = t.value("roughness", rough)
    P(b, Roughness=t.add(t.add(rv, t.mul(isend, 0.15)), t.mul(wood.outputs["Height"], -0.08)))
    if coat:
        P(b, Coat_Weight=coat, Coat_Roughness=0.3)
    P(b, Normal=t.bump(t.mul(wood.outputs["Height"], 0.00018)))
    m.diffuse_color = M.srgb(light)
    return m


def _iron(name):
    """Blackened (forge-scale) wrought iron: dark metal, hammer-dimpled, patchy satin, faint rust in pits."""
    m, t, b, out = M._new_material(name)
    co = t.texco().outputs["Object"]
    vo = t.voronoi(co, scale=180.0, feature="F1", rand=1.0)
    dimple = t.smooth(vo.outputs["Distance"], 0.0, 0.6)
    n1, _ = t.noise(co, scale=25.0, detail=4.0, rough=0.6)
    n2, _ = t.noise(co, scale=140.0, detail=3.0)
    rust = t.smooth(t.add(t.mul(n2, 0.7), t.mul(t.sub(1.0, dimple), 0.4)), 0.74, 0.82)
    base = t.mixc(n1, M.srgb("1a1918"), M.srgb("2b2926"))
    col = t.mixc(rust, base, M.srgb("4a2a17"))
    M.P(b, Base_Color=col, Metallic=t.sub(0.85, t.mul(rust, 0.85)),
        Roughness=t.add(t.add(0.38, t.mul(n1, 0.25)), t.mul(rust, 0.35)))
    M.P(b, Normal=t.bump(t.add(t.mul(dimple, 0.00025), t.mul(n2, 0.00005))))
    m.diffuse_color = M.srgb("222120")
    return m


def _cloth(name, color, weave=1800.0, sheen=0.7, rough=0.85, quilt=0.0, uv=False, knit=False):
    """Woven linen/cotton (weave bands), optional quilting channels (quilt = channel pitch in m, needs the
    'flat' UV map of a draped piece) or a chunky knit (knit=True)."""
    m, t, b, out = M._new_material(name)
    if uv:
        uvn = t.node("ShaderNodeUVMap")
        uvn.uv_map = "flat"
        uu, vv, _ = t.sep(uvn.outputs["UV"])
    else:
        uu, vv, _ = t.sep(t.box())
    wa = t.node("ShaderNodeTexWave", wave_type="BANDS", bands_direction="X")
    wb = t.node("ShaderNodeTexWave", wave_type="BANDS", bands_direction="X")
    t.link(t.comb(uu, vv, 0.0), wa.inputs["Vector"])
    t.link(t.comb(vv, uu, 0.0), wb.inputs["Vector"])
    for wv in (wa, wb):
        wv.inputs["Scale"].default_value = weave
        wv.inputs["Distortion"].default_value = 2.0
    weave_h = t.mul(wa.outputs["Fac"], wb.outputs["Fac"])
    blot, _ = t.noise(t.comb(uu, vv, 0.0), scale=6.0, detail=3.0)
    base = t.rgb("base_color", M.srgb(color))
    col = t.scalec(base, t.add(0.9, t.mul(blot, 0.2)))
    h = t.mul(weave_h, 0.0003)
    if quilt:
        q = t.value("quilt_pitch", quilt)
        fu = t.absv(t.sub(t.fract(t.div(uu, q)), 0.5))
        fv = t.absv(t.sub(t.fract(t.div(vv, q)), 0.5))
        ch = t.mx(t.smooth(fu, 0.44, 0.5), t.smooth(fv, 0.44, 0.5))       # 1 at a stitch channel
        puff = t.mul(t.sub(1.0, t.mul(t.mul(fu, fu), 4.0)), t.sub(1.0, t.mul(t.mul(fv, fv), 4.0)))
        h = t.add(h, t.sub(t.mul(puff, 0.004), t.mul(ch, 0.003)))
        col = t.scalec(col, t.sub(1.0, t.mul(ch, 0.25)))
    if knit:
        # V-shaped knit stitches: columns of chevrons, 7 mm wide x 6 mm tall
        cu = t.mul(uu, 140.0)
        col_i = t.floor(cu)
        fx = t.sub(t.fract(cu), 0.5)
        cv = t.add(t.mul(vv, 165.0), t.mul(t.absv(fx), 1.2))
        fy = t.fract(cv)
        loop = t.mul(t.sub(1.0, t.mul(t.mul(t.sub(fy, 0.5), t.sub(fy, 0.5)), 4.0)),
                     t.sub(1.0, t.mul(t.mul(fx, fx), 3.0)))
        h = t.add(h, t.mul(loop, 0.0018))
        col = t.scalec(col, t.add(0.78, t.mul(loop, 0.3)))
        _ = col_i
    M.P(b, Base_Color=col, Roughness=rough, Sheen_Weight=sheen, Sheen_Roughness=0.45, Specular_IOR_Level=0.25)
    M.P(b, Normal=t.bump(h))
    m.diffuse_color = M.srgb(color)
    return m


def _rug(name, field="7b2f25", border="2c3446", accent="c9a46a"):
    """Flat-woven/short-pile wool rug on Generated coords (0..1 over the rug): mottled field, dark border,
    accent pinstripes and a stepped-diamond medallion lattice (an original block motif)."""
    m, t, b, out = M._new_material(name)
    gen = t.texco().outputs["Generated"]
    gx, gy, _ = t.sep(gen)
    aspect = t.value("aspect", 1.5)                     # length / width
    # distance to the edge in units of the rug width
    ex = t.mn(gx, t.sub(1.0, gx))
    ey = t.mul(t.mn(gy, t.sub(1.0, gy)), aspect)
    e = t.mn(ex, ey)
    is_border = t.math("LESS_THAN", e, 0.09)
    stripe = t.mul(t.math("GREATER_THAN", e, 0.105), t.math("LESS_THAN", e, 0.12))
    stripe2 = t.mul(t.math("GREATER_THAN", e, 0.035), t.math("LESS_THAN", e, 0.045))
    # stepped diamonds: L1 distance in a 6x(6*aspect) lattice, quantised
    lx = t.sub(t.fract(t.mul(gx, 4.0)), 0.5)
    ly = t.sub(t.fract(t.mul(t.mul(gy, aspect), 4.0)), 0.5)
    l1 = t.add(t.absv(lx), t.absv(ly))
    q = t.div(t.floor(t.mul(l1, 8.0)), 8.0)
    ring = t.mul(t.math("GREATER_THAN", q, 0.24), t.math("LESS_THAN", q, 0.37))
    core = t.math("LESS_THAN", q, 0.12)
    inner = t.math("GREATER_THAN", e, 0.14)
    motif = t.mul(t.mx(ring, core), inner)
    co = t.texco().outputs["Object"]
    mot, _ = t.noise(co, scale=3.0, detail=4.0)
    yarn = t.voronoi(co, scale=700.0, feature="F1", rand=0.5)
    yn, _ = t.white(yarn.outputs["Position"])
    fc, bc, ac = M.srgb(field), M.srgb(border), M.srgb(accent)
    col = t.mixc(is_border, fc, bc)
    col = t.mixc(t.mx(stripe, stripe2), col, ac)
    col = t.mixc(t.mul(motif, 0.85), col, ac)
    col = t.scalec(col, t.add(t.add(0.82, t.mul(mot, 0.22)), t.mul(t.sub(yn, 0.5), 0.18)))
    pile = t.sub(1.0, t.smooth(yarn.outputs["Distance"], 0.05, 0.5))
    M.P(b, Base_Color=col, Roughness=0.92, Sheen_Weight=0.8, Sheen_Roughness=0.35, Specular_IOR_Level=0.2)
    M.P(b, Normal=t.bump(t.mul(pile, 0.0008)))
    m.diffuse_color = fc
    return m


def _soil(name):
    m, t, b, out = M._new_material(name)
    co = t.texco().outputs["Object"]
    n, _ = t.noise(co, scale=60.0, detail=6.0, rough=0.7)
    vo = t.voronoi(co, scale=220.0, feature="F1")
    grit = t.smooth(vo.outputs["Distance"], 0.0, 0.35)
    col = t.mixc(n, M.srgb("2a1c12"), M.srgb("4a3424"))
    col = t.mixc(t.mul(t.sub(1.0, grit), 0.35), col, M.srgb("7a6a58"))
    M.P(b, Base_Color=col, Roughness=0.95)
    M.P(b, Normal=t.bump(t.add(t.mul(n, 0.002), t.mul(t.sub(1.0, grit), 0.0008))))
    m.diffuse_color = M.srgb("33241a")
    return m


BOOK_COLORS = {"vx_book_oxblood": (0.30, 0.06, 0.05), "vx_book_forest": (0.07, 0.17, 0.10),
               "vx_book_navy": (0.05, 0.08, 0.20), "vx_book_ochre": (0.62, 0.42, 0.13),
               "vx_book_teal": (0.08, 0.27, 0.27), "vx_book_umber": (0.24, 0.15, 0.09),
               "vx_book_slate": (0.28, 0.30, 0.32)}

_MATS = {
    "vx_oak": lambda n: _wood(n, "b8925e", "7b5c3a", ring=65, rough=0.5, coat=0.1),
    "vx_oak_dark": lambda n: _wood(n, "6a4d34", "3a2a1c", ring=75, rough=0.45, coat=0.15, tint=0.12),
    "vx_pine": lambda n: _wood(n, "d8b07a", "a06c3c", ring=35, ring_c=0.6, rough=0.55, knot=0.4),
    "vx_iron": _iron,
    "vx_linen_white": lambda n: _cloth(n, "e6e1d6", weave=2000.0, sheen=0.6),
    "vx_quilt": lambda n: _cloth(n, "55657a", weave=1600.0, quilt=0.2, uv=True, sheen=0.5),
    "vx_wool_knit": lambda n: _cloth(n, "c8b79a", weave=900.0, knit=True, uv=True, sheen=0.9, rough=0.9),
    "vx_wool_cushion": lambda n: _cloth(n, "8a4b33", weave=1100.0, sheen=0.8),
    "vx_rug": _rug,
    "vx_soil": _soil,
}
for _n, _c in BOOK_COLORS.items():
    _MATS[_n] = (lambda c: (lambda n: D._mat_cover_cloth(n, c)))(_c)


def vm(name):
    """Material by name: vx_* from this module, else decor/assets/materials library names."""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    if name in _MATS:
        m = _MATS[name](name)
        m.name = name
        return m
    return D.mat(name)


WOODS = {"oak": "vx_oak", "dark": "vx_oak_dark", "pine": "vx_pine"}


def _wm(wood):
    return vm(WOODS.get(wood, wood))


# ==========================================================================================================
# builder with per-plank attributes
# ==========================================================================================================
class VB(MB):
    """MB + per-face vx_rand (plank id) and grain direction, so one mesh holds many distinct boards."""

    def __init__(self, seed=0):
        super().__init__()
        self.rng = random.Random(seed)
        self.l_rand = self.bm.faces.layers.float.new("vx_rand")
        self.l_gdir = self.bm.faces.layers.int.new("vx_gdir")

    def m(self, mat):
        return vm(mat) if isinstance(mat, str) else mat

    def tagw(self, verts, gdir=0, rnd=None):
        rnd = self.rng.random() if rnd is None else rnd
        for f in {f for v in verts for f in v.link_faces}:
            f[self.l_rand] = rnd
            f[self.l_gdir] = gdir
        return verts

    def plank(self, x0, x1, y0, y1, z0, z1, mat, gdir=None, jitter=0.15, rnd=None):
        """Board between the given bounds; grain along its longest side unless gdir (0 x, 1 y, 2 z)."""
        size = (x1 - x0, y1 - y0, z1 - z0)
        if gdir is None:
            gdir = max(range(3), key=lambda i: size[i])
        j = math.radians(jitter)
        rot = tuple(self.rng.uniform(-j, j) if i != gdir else 0.0 for i in range(3))
        vs = self.box(size, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), self.m(mat), rot=rot)
        return self.tagw(vs, gdir, rnd)

    def finish_wood(self, name, parent, bevel=0.003, bseg=2, **kw):
        bm = self.bm
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        lg = bm.faces.layers.float.new("vx_grain")
        for f in bm.faces:
            n = f.normal
            a = (abs(n.x), abs(n.y), abs(n.z))
            ax = 2 if a[2] > max(a[0], a[1]) else (0 if a[0] > a[1] else 1)
            uax, vax = {0: (1, 2), 1: (0, 2), 2: (0, 1)}[ax]
            g = f[self.l_gdir]
            f[lg] = 0.0 if g == uax else (1.0 if g == vax else 2.0)
        return self.finish(name, parent, smooth=True, bevel=bevel, bseg=bseg, angle=40, recalc=False, **kw)


def _planks_x(vb, x0, x1, y0, y1, z0, z1, n, mat):
    """n boards side by side across Y, grain along X."""
    step = (y1 - y0) / n
    for i in range(n):
        vb.plank(x0, x1, y0 + i * step + GAP / 2, y0 + (i + 1) * step - GAP / 2, z0, z1, mat, gdir=0)


def _planks_y(vb, x0, x1, y0, y1, z0, z1, n, mat):
    step = (x1 - x0) / n
    for i in range(n):
        vb.plank(x0 + i * step + GAP / 2, x0 + (i + 1) * step - GAP / 2, y0, y1, z0, z1, mat, gdir=1)


def _planks_z(vb, x0, x1, y0, y1, z0, z1, n, mat, across="x"):
    """Vertical boards (grain up) side by side along `across`."""
    if across == "x":
        step = (x1 - x0) / n
        for i in range(n):
            vb.plank(x0 + i * step + GAP / 2, x0 + (i + 1) * step - GAP / 2, y0, y1, z0, z1, mat, gdir=2)
    else:
        step = (y1 - y0) / n
        for i in range(n):
            vb.plank(x0, x1, y0 + i * step + GAP / 2, y0 + (i + 1) * step - GAP / 2, z0, z1, mat, gdir=2)


def _post(vb, cx, cy, z0, z1, s, mat):
    return vb.plank(cx - s / 2, cx + s / 2, cy - s / 2, cy + s / 2, z0, z1, mat, gdir=2)


def _pegs(mb, pts, axis, r=0.0065, mat="vx_oak_dark"):
    """Proud dowel ends (1.5 mm) at joints. axis: face normal axis 'X'|'Y'|'Z' with sign in pts' 4th item."""
    for p in pts:
        x, y, z, sgn = p
        c = Vector((x, y, z))
        off = {"X": Vector((1, 0, 0)), "Y": Vector((0, 1, 0)), "Z": Vector((0, 0, 1))}[axis] * sgn * 0.00075
        mb.cyl(r, 0.004, c + off, vm(mat), axis=axis, segs=12)


# ==========================================================================================================
# cloth helpers
# ==========================================================================================================
def _drape(mb, mat, x_half, y_lo, y_hi, top_z, hang_x, hang_y_lo, res=0.015, edge_r=0.04, seed=0,
           top_noise=0.013, fold_amp=0.018, head_roll=0.0, flare=0.012):
    """Cloth lying on a box top (|x| <= x_half, y in [y_lo, y_hi], surface at top_z) and hanging over the
    two long sides (hang_x) and the y_lo end (hang_y_lo), wrapping a rounded edge of radius edge_r, with
    vertical folds growing down the drop and soft folds on top. head_roll: roll the y_hi edge down by this
    radius (a turned-down edge). Writes the flat (unrolled) cloth coordinates to UV map 'flat' in metres."""
    bm = mb.bm
    rng = random.Random(seed)
    ph = rng.uniform(0, 100)
    s0, s1 = -x_half - hang_x, x_half + hang_x
    t0, t1 = y_lo - hang_y_lo, y_hi + (head_roll * math.pi / 2 if head_roll else 0.0)
    nx = max(4, int((s1 - s0) / res))
    ny = max(4, int((t1 - t0) / res))
    qa = math.pi / 2 * edge_r

    def wrap(d):
        """distance past the edge -> (horizontal out, vertical down)."""
        if d <= 0:
            return 0.0, 0.0
        if d < qa:
            a = d / edge_r
            return edge_r * math.sin(a), edge_r * (1 - math.cos(a))
        return edge_r + flare * min(1.0, (d - qa) / 0.15), edge_r + (d - qa)

    grid = []
    flat = {}
    for j in range(ny + 1):
        tt = t0 + (t1 - t0) * j / ny
        row = []
        for i in range(nx + 1):
            ss = s0 + (s1 - s0) * i / nx
            dx = max(0.0, abs(ss) - x_half)
            dy = max(0.0, y_lo - tt)
            hx, vx = wrap(dx)
            hy, vy = wrap(dy)
            drop = max(vx, vy)
            x = math.copysign(min(abs(ss), x_half) + hx, ss)
            y = max(tt, y_lo) - hy
            z = top_z - drop
            if dx > 0 and dy > 0:                      # corner: cloth gathers into a flared pleat
                k = min(dx, dy)
                x += math.copysign(0.35 * k, ss)
                y -= 0.35 * k
                z += 0.25 * min(dx, dy)
            if head_roll and tt > y_hi:
                a = (tt - y_hi) / head_roll
                y = y_hi + head_roll * math.sin(a)
                z -= head_roll * (1 - math.cos(a))
            # folds: vertical pleats on the drop, soft swells on top
            along = tt if dx > dy else ss
            dd = max(dx, dy)
            if dd > qa:
                gw = min(1.0, (dd - qa) / 0.18)
                amp = fold_amp * gw * (0.6 + 0.8 * noise.noise(Vector((along * 3.0, ph, 0))))
                f = math.sin(along * TAU / 0.17 + 2.5 * noise.noise(Vector((along * 2.0, ph + 5, 0))))
                o = amp * f
                if dx > dy:
                    x += math.copysign(o, ss)
                else:
                    y -= o
            n_top = noise.noise(Vector((ss * 2.2 + ph, tt * 2.2, 0.3)))
            n_hi = noise.noise(Vector((ss * 7.0, tt * 7.0 + ph, 1.7)))
            fade = 1.0 if dd <= 0 else max(0.0, 1 - dd / (qa + 0.02))
            z += (top_noise * n_top + 0.25 * top_noise * n_hi) * fade
            v = bm.verts.new((x, y, z))
            flat[v] = (ss, tt)
            row.append(v)
        grid.append(row)
    faces = []
    for j in range(ny):
        for i in range(nx):
            faces.append(bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i])))
    uvl = bm.loops.layers.uv.get("flat") or bm.loops.layers.uv.new("flat")
    for f in faces:
        for lp in f.loops:
            lp[uvl].uv = flat[lp.vert]
    mb._tag([v for r in grid for v in r], mat, faces)
    return faces


def _pillow(mb, a, b, h, mat, mx, rng, nx=28, ny=18, dent=0.25):
    """Stuffed pillow/cushion: half-sizes a x b, thickness h, seam pinched around the edge, corner ears,
    a soft dent in the middle. mx: placement Matrix."""
    bm = mb.bm
    ph = rng.uniform(0, 50)
    verts = {}

    def P(i, j, side):
        s = -1 + 2 * i / nx
        t = -1 + 2 * j / ny
        edge = i in (0, nx) or j in (0, ny)
        key = (i, j, 0 if edge else side)
        if key in verts:
            return verts[key]
        prof = max(0.0, 1 - abs(s) ** 2.6) ** 0.55 * max(0.0, 1 - abs(t) ** 2.6) ** 0.55
        pinch = 1 - 0.07 * (1 - t * t) if abs(s) > 0.6 else 1.0
        pinch_y = 1 - 0.07 * (1 - s * s) if abs(t) > 0.6 else 1.0
        x = a * s * pinch
        y = b * t * pinch_y
        z = side * h / 2 * prof
        if side > 0:
            z -= dent * h / 2 * math.exp(-(s * s + t * t) * 2.5)
        z += 0.006 * noise.noise(Vector((s * 1.5 + ph, t * 1.5, side))) * prof
        v = bm.verts.new(mx @ Vector((x, y, z)))
        verts[key] = v
        return v

    faces = []
    for side in (1, -1):
        for j in range(ny):
            for i in range(nx):
                q = [P(i, j, side), P(i + 1, j, side), P(i + 1, j + 1, side), P(i, j + 1, side)]
                if side < 0:
                    q.reverse()
                if len(set(q)) == 4:
                    faces.append(bm.faces.new(q))
    mb._tag(list(verts.values()), mat, faces)
    return faces


# ==========================================================================================================
# furniture
# ==========================================================================================================
def block_table(w=2.0, d=1.0, h=0.75, top_t=U, post=2 * U, wood="oak", seed=1):
    """Farmhouse block table: plank top with breadboard ends, 0.125 m posts, apron, H-stretcher, pegs."""
    root = _root("block_table")
    vb = VB(seed)
    wm = _wm(wood)
    ztop = h - top_t
    be = 2 * U                                                 # breadboard end width
    _planks_x(vb, -w / 2 + be + GAP, w / 2 - be - GAP, -d / 2, d / 2, ztop, h, max(2, round(d / (2 * U))), wm)
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (w / 2 - be), sx * w / 2))
        vb.plank(x0, x1, -d / 2, d / 2, ztop, h, wm, gdir=1)
    ins = U / 2
    px, py = w / 2 - ins - post / 2, d / 2 - ins - post / 2
    for sx in (-1, 1):
        for sy in (-1, 1):
            _post(vb, sx * px, sy * py, 0, ztop, post, wm)
    ap = 2 * U
    for sy in (-1, 1):                                          # long aprons
        y0, y1 = sorted((sy * (py - post / 2 + U / 4), sy * (py - post / 2 + U / 4 + U / 2)))
        vb.plank(-px + post / 2, px - post / 2, y0, y1, ztop - ap, ztop, wm, gdir=0)
    for sx in (-1, 1):                                          # short aprons
        x0, x1 = sorted((sx * (px - post / 2 + U / 4), sx * (px - post / 2 + U / 4 + U / 2)))
        vb.plank(x0, x1, -py + post / 2, py - post / 2, ztop - ap, ztop, wm, gdir=1)
        vb.plank(sx * px - U / 2, sx * px + U / 2, -py + post / 2, py - post / 2, 2 * U, 3 * U, wm, gdir=1)
    vb.plank(-px + U / 2, px - U / 2, -U / 2, U / 2, 3 * U, 4 * U, wm, gdir=0)   # long centre stretcher
    pegs = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            for dz in (-0.035, -0.09):
                pegs.append((sx * px, sy * (py + post / 2), ztop + dz, sy))
    _pegs(vb, pegs, "Y")
    vb.finish_wood("table", root)
    return root


def block_bench(w=2.0, d=6 * U, h=7 * U, wood="oak", seed=2):
    """Trestle bench: 3-plank seat, slab legs with a notched foot, through-tenoned stretcher with wedges."""
    root = _root("block_bench")
    vb = VB(seed)
    wm = _wm(wood)
    _planks_x(vb, -w / 2, w / 2, -d / 2, d / 2, h - U, h, 3, wm)
    lx = w / 2 - 4 * U
    for sx in (-1, 1):
        x0, x1 = sx * lx - U / 2, sx * lx + U / 2
        vb.plank(x0, x1, -d / 2 + U / 2, d / 2 - U / 2, 2 * U, h - U, wm, gdir=2)          # slab leg
        for sy in (-1, 1):                                                                   # feet
            y0, y1 = sorted((sy * (d / 2 - U / 2), sy * (d / 2 - U / 2 - 2 * U)))
            vb.plank(x0, x1, y0, y1, 0, 2 * U, wm, gdir=2)
        vb.plank(x0 - U / 4, x1 + U / 4, -d / 2 + U / 4, d / 2 - U / 4, h - U - U / 2, h - U, wm, gdir=1)  # cleat
    ext = lx + U / 2 + 1.5 * U
    vb.plank(-ext, ext, -U / 2, U / 2, 3 * U, 4.5 * U, wm, gdir=0)                         # stretcher
    for sx in (-1, 1):                                                                       # wedges
        xw = sx * (lx + U / 2 + 0.75 * U)
        vb.plank(xw - 0.006, xw + 0.006, -U / 2 - 0.004, U / 2 + 0.004, 2.7 * U, 4.8 * U, "vx_oak_dark", gdir=2)
    vb.finish_wood("bench", root)
    return root


def block_stool(w=6 * U, h=8 * U, wood="oak", seed=3):
    root = _root("block_stool")
    vb = VB(seed)
    wm = _wm(wood)
    _planks_x(vb, -w / 2, w / 2, -w / 2, w / 2, h - U, h, 3, wm)
    p = w / 2 - U / 2 - U / 4
    for sx in (-1, 1):
        for sy in (-1, 1):
            _post(vb, sx * p, sy * p, 0, h - U, U, wm)
    for sy in (-1, 1):
        vb.plank(-p, p, sy * p - U / 4, sy * p + U / 4, 2 * U, 2.75 * U, wm, gdir=0)
    for sx in (-1, 1):
        vb.plank(sx * p - U / 4, sx * p + U / 4, -p, p, 3 * U, 3.75 * U, wm, gdir=1)
    vb.finish_wood("stool", root)
    return root


def block_chair(w=8 * U, d=8 * U, seat_h=7 * U, back_h=15 * U, wood="oak", cushion=True, seed=4):
    """Stair-profile chair: plank seat (the tread) and a solid board back (the riser) on square posts."""
    root = _root("block_chair")
    vb = VB(seed)
    wm = _wm(wood)
    p = U
    xo, yf, yb = w / 2 - p / 2, -d / 2 + p / 2, d / 2 - p / 2
    _planks_x(vb, -w / 2, w / 2, -d / 2, d / 2 - p, seat_h - U, seat_h, 4, wm)
    for sx in (-1, 1):
        _post(vb, sx * xo, yf, 0, seat_h - U, p, wm)
        _post(vb, sx * xo, yb, 0, back_h, p, wm)
        vb.plank(sx * xo - U / 4, sx * xo + U / 4, yf + p / 2, yb - p / 2, 2 * U, 2.75 * U, wm, gdir=1)
        vb.plank(sx * xo - U / 4, sx * xo + U / 4, yf + p / 2, yb - p / 2, seat_h - 2.5 * U, seat_h - U, wm, gdir=1)
    vb.plank(-xo + p / 2, xo - p / 2, yf - U / 4, yf + U / 4, seat_h - 2.5 * U, seat_h - U, wm, gdir=0)
    _planks_z(vb, -xo + p / 2, xo - p / 2, yb - U / 4, yb + U / 4, seat_h, back_h - U, 3, wm, across="x")
    vb.plank(-w / 2, w / 2, yb - p / 2 - U / 4, yb + p / 2, back_h - U, back_h, wm, gdir=0)   # top rail
    vb.finish_wood("chair", root)
    if cushion:
        cm = MB()
        mx = Matrix.Translation((0, -U / 2, seat_h + 0.028))
        _pillow(cm, w / 2 - 0.02, (d - p) / 2 - 0.02, 0.06, vm("vx_wool_cushion"), mx, random.Random(seed), dent=0.4)
        cm.finish("chair.cushion", root, recalc=True, subsurf=1)
    return root


def block_bed(w=1.0, l=2.0, wood="oak", quilt_color=None, pillows=None, throw=True, seed=5):
    """Block bed (headboard on +Y): corner posts, rails, plank head/footboards, mattress with a fitted sheet,
    a sculpted quilt draping over sides and foot with pleats, turned-down sheet band, stuffed pillows and an
    optional folded knit throw. w=1.0 single, w=2.0 double."""
    root = _root("block_bed")
    rng = random.Random(seed)
    vb = VB(seed)
    wm = _wm(wood)
    p = 2 * U
    hx, hy = w / 2 - p / 2, l / 2 - p / 2
    for sx in (-1, 1):
        _post(vb, sx * hx, hy, 0, 16 * U, p, wm)
        _post(vb, sx * hx, -hy, 0, 10 * U, p, wm)
    for sx in (-1, 1):                                                       # caps
        vb.plank(sx * hx - p / 2 - U / 8, sx * hx + p / 2 + U / 8, hy - p / 2 - U / 8, hy + p / 2 + U / 8,
                 16 * U, 16.5 * U, wm, gdir=0)
        vb.plank(sx * hx - p / 2 - U / 8, sx * hx + p / 2 + U / 8, -hy - p / 2 - U / 8, -hy + p / 2 + U / 8,
                 10 * U, 10.5 * U, wm, gdir=0)
    rail_lo, rail_hi = 3 * U, 6 * U
    for sx in (-1, 1):
        vb.plank(sx * hx - U / 2, sx * hx + U / 2, -hy + p / 2, hy - p / 2, rail_lo, rail_hi, wm, gdir=1)
    # headboard / footboard: vertical boards between top + bottom rails
    for sy, top in ((1, 15 * U), (-1, 9 * U)):
        yc = sy * hy
        vb.plank(-hx + p / 2, hx - p / 2, yc - U / 2, yc + U / 2, rail_lo, rail_hi, wm, gdir=0)
        vb.plank(-hx + p / 2, hx - p / 2, yc - U / 2, yc + U / 2, top - 1.5 * U, top, wm, gdir=0)
        n = max(3, round((2 * hx - p) / (2 * U)))
        _planks_z(vb, -hx + p / 2, hx - p / 2, yc - U / 4, yc + U / 4, rail_hi, top - 1.5 * U, n, wm, across="x")
    pegs = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            pegs += [(sx * (hx + p / 2), sy * hy, (rail_lo + rail_hi) / 2, sx)]
    _pegs(vb, pegs, "X")
    vb.finish_wood("bed.frame", root)

    # mattress (fitted sheet) on the rails
    mx_half = hx + U / 2 - 0.005
    my0, my1 = -hy + p / 2 + 0.005, hy - p / 2 - 0.005
    mz0, mz1 = rail_hi, rail_hi + 0.22
    mm = MB()
    mm.box2(-mx_half, mx_half, my0, my1, mz0, mz1, vm("vx_linen_white"))
    mat_ob = mm.finish("bed.mattress", root, smooth=True, bevel=0.05, bseg=5, angle=30)
    mat_ob.modifiers["Bevel"].harden_normals = False

    # quilt
    yfold = my1 - (0.62 if l >= 1.8 else 0.4)
    qm = MB()
    hang_x = min(0.24, mz1 + 0.02 - rail_hi - 0.03)
    qmat = vm("vx_quilt")
    if quilt_color:
        qmat = qmat.copy()
        qmat.name = "vx_quilt_" + quilt_color
        qmat.node_tree.nodes["param:base_color"].outputs[0].default_value = M.srgb(quilt_color)
    _drape(qm, qmat, mx_half + 0.004, my0 + 0.004, yfold, mz1 + 0.014, hang_x, hang_x * 0.9, seed=seed,
           head_roll=0.0)
    q = qm.finish("bed.quilt", root, smooth=True, recalc=True, solidify=0.026, subsurf=1, uv=None)
    # sheet turned down over the quilt top
    sm = MB()
    _drape(sm, vm("vx_linen_white"), mx_half + 0.033, yfold - 0.24, yfold + 0.005, mz1 + 0.042,
           hang_x * 0.75, 0.0, seed=seed + 7, head_roll=0.014, top_noise=0.004, fold_amp=0.01, edge_r=0.05)
    sm.finish("bed.sheet_fold", root, smooth=True, recalc=True, solidify=0.006, subsurf=1, uv=None)

    # pillows
    pm = MB()
    pw = min(0.33, (2 * mx_half - 0.08) / 2) if w >= 1.6 else min(0.36, mx_half - 0.06)
    xs = [-pw - 0.02, pw + 0.02] if w >= 1.6 else [0.0]
    if pillows is not None:
        xs = xs[:pillows]
    for x in xs:
        lean = math.radians(rng.uniform(14, 24))
        mx = (Matrix.Translation((x + rng.uniform(-0.02, 0.02), my1 - 0.2, mz1 + 0.085)) @
              Matrix.Rotation(rng.uniform(-0.05, 0.05), 4, "Z") @ Matrix.Rotation(lean, 4, "X"))
        _pillow(pm, pw, 0.2, 0.15, vm("vx_linen_white"), mx, rng)
    pm.finish("bed.pillows", root, recalc=True, subsurf=1)

    if throw:
        tm = MB()
        tw = 2 * mx_half * 0.7
        yt = my0 + 0.32
        bmx = Matrix.Translation((rng.uniform(-0.05, 0.05), yt, mz1 + 0.05)) @ Matrix.Rotation(
            rng.uniform(-0.06, 0.06), 4, "Z")
        _pillow(tm, tw / 2, 0.17, 0.055, vm("vx_wool_knit"), bmx, rng, nx=30, ny=10, dent=0.0)
        uvl = tm.bm.loops.layers.uv.new("flat")
        for f in tm.bm.faces:
            for lp in f.loops:
                c = lp.vert.co
                lp[uvl].uv = (c.x, c.y + c.z)
        tm.finish("bed.throw", root, recalc=True, subsurf=1, uv=None)
    return root


# ----------------------------------------------------------------------------------------------------------
_BOOK_PROTO = {}


def _book(height, depth, cover, seed):
    """One upright hardback from the library's book_stack(count=1). Returns (root, thickness)."""
    r = A.build("book_stack", count=1, seed=seed, size=(height, depth), covers=(cover,), titles=True)
    key = (height, depth, cover, seed)
    if key not in _BOOK_PROTO:
        ch = r.children[0]
        zs = [v.co.z for v in ch.data.vertices]
        _BOOK_PROTO[key] = (max(zs) - min(zs), max(abs(v.co.x) for v in ch.data.vertices) * 2)
    th, hh = _BOOK_PROTO[key]
    return r, th, hh


def _delete_tree(ob):
    for c in list(ob.children):
        _delete_tree(c)
    bpy.data.objects.remove(ob, do_unlink=True)


def _fill_shelf(parent, rng, x0, x1, y_front, y_back, z, h_clear, fill, covers, allow_decor=True):
    """Dress one compartment, left to right: runs of upright books (with an occasional leaner), flat
    stacks, vases and stones from the library."""
    x = x0 + rng.uniform(0.0, 0.03)
    depth_avail = y_back - y_front
    while x < x1 - 0.03:
        r = rng.random()
        if r > fill:                                   # gap
            x += rng.uniform(0.04, 0.12)
            continue
        if allow_decor and r < 0.13 and x1 - x > 0.16:   # vase / stones / flat stack
            kind = rng.choice(["vase", "stones", "stack"])
            if kind == "vase":
                hgt = min(h_clear - 0.03, rng.choice([0.14, 0.18, 0.22]))
                ob = A.build("vase_ceramic", style=rng.choice(["bud", "bulb", "stacked", "cylinder"]), height=hgt)
                wdt = 0.13
            elif kind == "stones":
                ob = A.build("stacked_stones_decor", seed=rng.randrange(6), count=rng.choice([3, 4, 5]))
                wdt = 0.13
            else:
                n = rng.choice([2, 3, 4])
                ob = A.build("book_stack", count=n, seed=rng.randrange(5), size=(0.22, 0.16),
                             covers=tuple(rng.sample(covers, 3)))
                wdt = 0.26
            if x + wdt > x1:
                _delete_tree(ob)
                x = x1
                continue
            ob.parent = parent
            ob.location = (x + wdt / 2, (y_front + y_back) / 2 - 0.01, z)
            ob.rotation_euler = (0, 0, rng.uniform(-0.3, 0.3))
            x += wdt + rng.uniform(0.01, 0.04)
            continue
        # a run of upright books
        n = rng.randint(4, 12)
        hset = [hh for hh in (0.20, 0.23, 0.26, 0.29) if hh < h_clear - 0.012] or [h_clear - 0.02]
        base_h = rng.choice(hset)
        for k in range(n):
            hgt = rng.choice(hset) if rng.random() < 0.35 else base_h
            dep = round(min(depth_avail - 0.02, rng.choice([0.15, 0.17, 0.19, 0.21])), 2)
            cov = rng.choice(covers)
            ob, th, hh = _book(hgt, dep, cov, rng.randrange(3))
            lean = 0.0
            last = k == n - 1 and rng.random() < 0.45
            if last:
                lean = math.radians(rng.uniform(8, 18))
            wfoot = hh * math.sin(lean) + th * math.cos(lean)
            if x + wfoot > x1:
                _delete_tree(ob)
                x = x1
                break
            yc = y_front + dep / 2 + rng.uniform(0.0, 0.02)
            # upright: book lies in XY with thickness along +Z from 0; rotate +90 deg about Y -> thickness
            # along +X from 0, height along Z centred.
            up = (Matrix.Translation((x + wfoot - th, yc, z + hh / 2)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
                  @ Matrix.Rotation(rng.uniform(-0.02, 0.02), 4, "Z"))
            if lean:
                piv = Vector((x + wfoot, yc, z))
                up = Matrix.Translation(piv) @ Matrix.Rotation(-lean, 4, "Y") @ Matrix.Translation(-piv) @ up
            ob.parent = parent
            ob.matrix_parent_inverse = Matrix.Identity(4)
            ob.matrix_basis = up
            x += wfoot + 0.0008
        x += rng.uniform(0.0, 0.03)


def block_bookshelf(w=1.0, h=2.0, d=6 * U, rows=5, fill=0.82, wood="oak", seed=6, top_decor=True,
                    covers=None):
    """Built-in style block bookcase: plank carcass and back, `rows` compartments filled from the library
    (upright and leaning books, flat stacks, vases, stones) and a fern + vase on top."""
    root = _root("block_bookshelf")
    rng = random.Random(seed)
    vb = VB(seed)
    wm = _wm(wood)
    t = U
    for sx in (-1, 1):
        x0, x1 = sorted((sx * w / 2, sx * (w / 2 - t)))
        vb.plank(x0, x1, -d / 2, d / 2, 0, h, wm, gdir=2)
    vb.plank(-w / 2, w / 2, -d / 2, d / 2, h - t, h, wm, gdir=0)                       # top overhangs sides
    vb.plank(-w / 2 + t, w / 2 - t, -d / 2, -d / 2 + t, 0, t, wm, gdir=0)               # plinth
    nb = max(3, round((w - 2 * t) / (2 * U)))
    _planks_z(vb, -w / 2 + t, w / 2 - t, d / 2 - U / 3, d / 2, t, h - t, nb, wm, across="x")  # back boards
    zb = t
    inner = h - 2 * t
    ch = (inner - (rows - 1) * t - t) / rows
    zs = []
    z = zb
    vb.plank(-w / 2 + t, w / 2 - t, -d / 2, d / 2 - U / 3, z, z + t, wm, gdir=0)        # bottom
    z += t
    for r in range(rows):
        zs.append(z)
        z += ch
        if r < rows - 1:
            vb.plank(-w / 2 + t, w / 2 - t, -d / 2 + 0.004, d / 2 - U / 3, z, z + t, wm, gdir=0)
            z += t
    vb.finish_wood("bookshelf.carcass", root)
    covers = list(covers or BOOK_COLORS.keys()) + ["prop_book_cloth_cream", "prop_book_cloth_white"]
    for c in covers:
        vm(c)
    for z0 in zs:
        _fill_shelf(root, rng, -w / 2 + t + 0.004, w / 2 - t - 0.004, -d / 2 + 0.03, d / 2 - U / 3, z0,
                    ch, fill, covers)
    if top_decor:
        f = A.build("potted_fern", habit="upright", seed=seed + 2, pot="bulb", pot_height=0.16, fronds=56,
                    trailers=6)
        f.parent = root
        f.location = (-w / 4, 0, h)
        v = A.build("vase_ceramic", style="bud", height=0.2)
        v.parent = root
        v.location = (w / 4 + 0.05, 0.02, h)
    return root


def block_chest(w=14 * U, d=9 * U, h=9 * U, wood="dark", lid_deg=0.0, seed=7):
    """Storage chest: corner posts, horizontal side boards, plank lid; blackened iron straps over the lid,
    corner brackets, domed rivets, hasp and padlock, bail handles."""
    root = _root("block_chest")
    vb = VB(seed)
    wm = _wm(wood)
    p = U
    lid_t = 1.5 * U
    hb = h - lid_t
    for sx in (-1, 1):
        for sy in (-1, 1):
            _post(vb, sx * (w / 2 - p / 2), sy * (d / 2 - p / 2), 0, hb, p, wm)
    nb = max(2, round(hb / (2 * U)))
    step = hb / nb
    for i in range(nb):
        z0, z1 = i * step + GAP / 2, (i + 1) * step - GAP / 2
        for sy in (-1, 1):
            y0, y1 = sorted((sy * (d / 2 - U / 8), sy * (d / 2 - U / 2 - U / 8)))
            vb.plank(-w / 2 + p, w / 2 - p, y0, y1, z0, z1, wm, gdir=0)
        for sx in (-1, 1):
            x0, x1 = sorted((sx * (w / 2 - U / 8), sx * (w / 2 - U / 2 - U / 8)))
            vb.plank(x0, x1, -d / 2 + p, d / 2 - p, z0, z1, wm, gdir=1)
    vb.finish_wood("chest.body", root)
    # lid (hinged at the back top edge)
    hinge = Vector((0, d / 2, hb))
    lid = bpy.data.objects.new("chest.hinge", None)
    _link(lid, root)
    lid.location = hinge
    lid.rotation_euler = (-math.radians(lid_deg), 0, 0)
    lv = VB(seed + 1)
    _planks_x(lv, -w / 2 - U / 8, w / 2 + U / 8, -d - U / 8, U / 8, 0.0, lid_t * 0.66, 3, wm)
    lv.plank(-w / 2 - U / 8, w / 2 + U / 8, -d - U / 8, -d + U / 4, -U / 3, 0.0, wm, gdir=0)   # front lip
    lv.finish_wood("chest.lid", lid)
    # iron
    im = MB()
    iron = vm("vx_iron")
    st, sw = 0.004, 0.045
    for sx in (-1, 1):
        xc = sx * w * 0.3
        im.box2(xc - sw / 2, xc + sw / 2, -d / 2 - U / 8 - st, -d / 2 - U / 8, 0.01, hb, iron)        # front
        im.box2(xc - sw / 2, xc + sw / 2, d / 2 + U / 8 - 0.003, d / 2 + U / 8 + st, 0.01, hb, iron)  # back
        for zr in [0.04 + k * 0.09 for k in range(int((hb - 0.05) / 0.09) + 1)]:
            for yy, sg in ((-d / 2 - U / 8 - st, -1), (d / 2 + U / 8 + st, 1)):
                im.sphere(0.007, (xc, yy, zr), iron, scale=(1, 0.45, 1), u=10, v=6)
    # corner brackets (L angle irons on the vertical edges)
    for sx in (-1, 1):
        for sy in (-1, 1):
            for z0 in (0.0, hb - 0.09):
                xo, yo = sx * (w / 2 + 0.002), sy * (d / 2 - U / 8 + 0.002 if sy > 0 else d / 2 + U / 8 + 0.002)
                yo = sy * (d / 2 + 0.002) if True else yo
                im.box2(min(xo, xo - sx * 0.08), max(xo, xo - sx * 0.08), sy * (d / 2 + U / 8) - 0.002,
                        sy * (d / 2 + U / 8) + 0.002, z0, z0 + 0.09, iron)
                im.box2(sx * (w / 2 + U / 8) - 0.002, sx * (w / 2 + U / 8) + 0.002,
                        min(sy * (d / 2), sy * (d / 2 - 0.08)), max(sy * (d / 2), sy * (d / 2 - 0.08)),
                        z0, z0 + 0.09, iron)
    # bail handles on the sides
    for sx in (-1, 1):
        xs = sx * (w / 2 + U / 8)
        im.box2(min(xs, xs + sx * 0.006), max(xs, xs + sx * 0.006), -0.06, 0.06, hb * 0.62, hb * 0.74, iron)
        path = [Vector((xs + sx * 0.018, -0.07 * math.cos(a), hb * 0.66 - 0.06 * math.sin(a)))
                for a in [k * math.pi / 12 for k in range(13)]]
        im.sweep(path, A._circle(0.006, 8), iron, side=(1, 0, 0))
    im.finish("chest.iron", root, smooth=True, bevel=0.0012, bseg=1, angle=50)
    lm = MB()
    for sx in (-1, 1):
        xc = sx * w * 0.3
        lm.box2(xc - sw / 2, xc + sw / 2, -d - U / 8, U / 8, lid_t * 0.66, lid_t * 0.66 + st, iron)
        lm.box2(xc - sw / 2, xc + sw / 2, -d - U / 8 - st, -d - U / 8, -U / 3, lid_t * 0.66 + st, iron)
        for yr in [-d + 0.04 + k * 0.1 for k in range(int((d - 0.02) / 0.1) + 1)]:
            lm.sphere(0.007, (xc, yr, lid_t * 0.66 + st), iron, scale=(1, 1, 0.45), u=10, v=6)
    # hasp hanging over the front + staple + padlock
    lm.box2(-0.022, 0.022, -d - U / 8 - 0.008, -d - U / 8 - 0.004, -0.11, 0.01, iron)
    lm.finish("chest.lid_iron", lid, smooth=True, bevel=0.0012, bseg=1, angle=50)
    pk = MB()
    yf = -d / 2 - U / 8
    pk.box2(-0.026, 0.026, yf - 0.03, yf - 0.012, hb - 0.16, hb - 0.11, iron)
    path = [Vector((0.016 * math.cos(a), yf - 0.021, hb - 0.11 + 0.025 * math.sin(a)))
            for a in [k * math.pi / 10 for k in range(11)]]
    pk.sweep(path, A._circle(0.004, 8), vm("metal_chrome"), side=(0, 1, 0))
    pk.finish("chest.padlock", root, smooth=True, bevel=0.002, bseg=2, angle=40)
    return root


def block_workbench(w=2.0, d=12 * U, h=14 * U, wood="oak", tools=True, seed=8):
    """Joiner's bench: laminated top (end grain at the ends), square legs, stretchers + shelf, a wooden
    face vise with iron screw, and a few tools/off-cuts."""
    root = _root("block_workbench")
    rng = random.Random(seed)
    vb = VB(seed)
    wm = _wm(wood)
    tt = 2 * U
    n = int(round(d / U))
    for i in range(n):                                          # laminations
        vb.plank(-w / 2, w / 2, -d / 2 + i * U + 0.0003, -d / 2 + (i + 1) * U - 0.0003, h - tt, h, wm, gdir=0,
                 jitter=0.05)
    lx, ly = w / 2 - 3 * U, d / 2 - 2 * U
    for sx in (-1, 1):
        for sy in (-1, 1):
            _post(vb, sx * lx, sy * ly, 0, h - tt, 2 * U, wm)
        vb.plank(sx * lx - U / 2, sx * lx + U / 2, -ly + U, ly - U, 2 * U, 4 * U, wm, gdir=1)
        vb.plank(sx * lx - U / 2, sx * lx + U / 2, -ly + U, ly - U, h - tt - 2 * U, h - tt, wm, gdir=1)
    for sy in (-1, 1):
        vb.plank(-lx + U, lx - U, sy * ly - U / 2, sy * ly + U / 2, 4 * U, 6 * U, wm, gdir=0)
    _planks_y(vb, -lx + U, lx - U, -ly + U / 2, ly - U / 2, 6 * U, 6.5 * U, max(4, int((2 * lx) / (3 * U))), "vx_pine")
    # face vise: chop + guide
    vx = -w / 2 + 5 * U
    vb.plank(vx - 3 * U, vx + 3 * U, -d / 2 - U - 0.002, -d / 2 - 0.002, h - 5 * U, h, wm, gdir=0)
    vb.finish_wood("workbench", root)
    im = MB()
    im.cyl(0.016, 0.16, (vx, -d / 2 - 0.06, h - 2.5 * U), vm("vx_iron"), axis="Y", segs=20)
    im.cyl(0.03, 0.02, (vx, -d / 2 - U - 0.012, h - 2.5 * U), vm("vx_iron"), axis="Y", segs=24)
    im.finish("workbench.vise_iron", root, smooth=True)
    hm = VB(seed + 3)
    hm.cyl(0.011, 0.26, (vx, -d / 2 - 0.14, h - 2.5 * U), vm("vx_oak_dark"), axis="X", segs=14)
    for sx in (-1, 1):
        hm.sphere(0.017, (vx + sx * 0.13, -d / 2 - 0.14, h - 2.5 * U), vm("vx_oak_dark"), u=14, v=8)
    if tools:
        # mallet
        mz = h
        mx0, my0 = 0.35, 0.05
        hm.plank(mx0 - 0.06, mx0 + 0.06, my0 - 0.035, my0 + 0.035, mz, mz + 0.07, "vx_oak_dark", gdir=0)
        hm.plank(mx0 - 0.013, mx0 + 0.013, my0 - 0.3, my0 - 0.035, mz + 0.022, mz + 0.048, "vx_oak", gdir=1)
        # hand plane: body, tote, knob, iron
        px, py = -0.1, 0.12
        hm.plank(px - 0.03, px + 0.03, py - 0.12, py + 0.12, mz, mz + 0.045, "vx_oak_dark", gdir=1)
        hm.plank(px - 0.01, px + 0.01, py + 0.05, py + 0.1, mz + 0.045, mz + 0.1, "vx_oak", gdir=2)
        hm.sphere(0.017, (px, py - 0.085, mz + 0.055), vm("vx_oak"), u=12, v=8)
        hm.box2(px - 0.025, px + 0.025, py - 0.02, py - 0.012, mz + 0.03, mz + 0.085, vm("vx_iron"))
        # offcuts
        for k in range(3):
            ox = 0.62 + k * 0.03
            hm.plank(ox - 0.012, ox + 0.012, -0.2 + rng.uniform(-0.03, 0.03), 0.1 + rng.uniform(0, 0.15),
                     mz + k * 0.0, mz + 0.05, "vx_pine", gdir=1)
        # try square
        hm.box2(-0.55, -0.35, -0.2, -0.185, mz, mz + 0.004, vm("vx_iron"))
        hm.box2(-0.55, -0.535, -0.2, -0.06, mz, mz + 0.004, vm("vx_iron"))
    hm.finish_wood("workbench.tools", root, bevel=0.0015)
    return root


def block_rug(w=2.0, l=3.0, field="7b2f25", border="2c3446", accent="c9a46a", fringe=True, seed=9):
    """Wool rug lying on the floor (z=0..~0.01): slightly undulating body with soft corners and a
    stepped-diamond pattern, knotted fringe on the short (+-Y) ends."""
    root = _root("block_rug")
    rng = random.Random(seed)
    m = MB()
    name = f"vx_rug_{field}_{border}_{accent}"
    rm = bpy.data.materials.get(name) or _rug(name, field, border, accent)
    rm.node_tree.nodes["param:aspect"].outputs[0].default_value = l / w
    bm = m.bm
    nx, ny = int(w / 0.04), int(l / 0.04)
    ph = rng.uniform(0, 100)
    vs = []
    for j in range(ny + 1):
        row = []
        for i in range(nx + 1):
            x, y = -w / 2 + w * i / nx, -l / 2 + l * j / ny
            z = 0.009 + 0.0025 * noise.noise(Vector((x * 1.3 + ph, y * 1.3, 0)))
            edge = min(i, nx - i, j, ny - j)
            if edge == 0:
                z = 0.004
            row.append(bm.verts.new((x, y, z)))
        vs.append(row)
    for j in range(ny):
        for i in range(nx):
            bm.faces.new((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]))
    # sides down to the floor
    ring = [vs[0][i] for i in range(nx + 1)] + [vs[j][nx] for j in range(1, ny + 1)] + \
           [vs[ny][i] for i in range(nx - 1, -1, -1)] + [vs[j][0] for j in range(ny - 1, 0, -1)]
    low = [bm.verts.new((v.co.x, v.co.y, 0.0005)) for v in ring]
    for k in range(len(ring)):
        k1 = (k + 1) % len(ring)
        bm.faces.new((ring[k1], ring[k], low[k], low[k1]))
    m._tag(list(bm.verts), rm, list(bm.faces))
    m.finish("rug", root, smooth=True, recalc=True)
    if fringe:
        fm = MB()
        wool = vm("vx_linen_white")
        for sy in (-1, 1):
            nfr = int(w / 0.012)
            for i in range(nfr):
                x = -w / 2 + (i + 0.5) * w / nfr
                L = rng.uniform(0.05, 0.075)
                a = rng.uniform(-0.25, 0.25)
                p0 = Vector((x, sy * l / 2, 0.003))
                p1 = p0 + Vector((L * math.sin(a), sy * L * math.cos(a), 0.0))
                pm = (p0 + p1) / 2 + Vector((0, 0, 0.004))
                fm.sweep([p0, pm, p1], A._circle(0.0016, 5), wool, side=(0, 0, 1))
        fm.finish("rug.fringe", root, smooth=True)
    return root


def block_planter(size=8 * U, plants=None, wood="dark", habit="upright", seed=10):
    """Plank planter box (cube of side `size`, 0.5 = half block) with iron corner caps, lumpy soil with a
    few pebbles, and library ferns sunk into the soil (their pots hidden)."""
    root = _root("block_planter")
    rng = random.Random(seed)
    vb = VB(seed)
    wm = _wm(wood)
    p = U
    hgt = size
    for sx in (-1, 1):
        for sy in (-1, 1):
            _post(vb, sx * (size / 2 - p / 2), sy * (size / 2 - p / 2), 0, hgt, p, wm)
    nb = max(2, round(hgt / (2 * U)))
    step = (hgt - U / 2) / nb
    for i in range(nb):
        z0, z1 = U / 2 + i * step + GAP / 2, U / 2 + (i + 1) * step - GAP / 2
        for sy in (-1, 1):
            y0, y1 = sorted((sy * (size / 2 - U / 8), sy * (size / 2 - U / 2 - U / 8)))
            vb.plank(-size / 2 + p, size / 2 - p, y0, y1, z0, z1, wm, gdir=0)
        for sx in (-1, 1):
            x0, x1 = sorted((sx * (size / 2 - U / 8), sx * (size / 2 - U / 2 - U / 8)))
            vb.plank(x0, x1, -size / 2 + p, size / 2 - p, z0, z1, wm, gdir=1)
    for sy in (-1, 1):                                             # top cap rails (mitred look)
        y0, y1 = sorted((sy * (size / 2 + U / 8), sy * (size / 2 - U * 0.75)))
        vb.plank(-size / 2 - U / 8, size / 2 + U / 8, y0, y1, hgt, hgt + U / 3, wm, gdir=0)
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (size / 2 + U / 8), sx * (size / 2 - U * 0.75)))
        vb.plank(x0, x1, -size / 2 + U * 0.75, size / 2 - U * 0.75, hgt, hgt + U / 3, wm, gdir=1)
    vb.finish_wood("planter.box", root)
    im = MB()
    iron = vm("vx_iron")
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * (size / 2 + U / 8 + 0.002), sy * (size / 2 + U / 8 + 0.002)
            im.box2(min(cx, cx - sx * 0.07), max(cx, cx - sx * 0.07), cy - 0.002, cy + 0.002, hgt - 0.08, hgt - 0.01, iron)
            im.box2(cx - 0.002, cx + 0.002, min(cy, cy - sy * 0.07), max(cy, cy - sy * 0.07), hgt - 0.08, hgt - 0.01, iron)
    im.finish("planter.iron", root, smooth=True, bevel=0.001, bseg=1)
    # soil
    soil_z = hgt - 0.04
    sm = MB()
    bm = sm.bm
    a = size / 2 - U * 0.6
    n = 24
    grid = [[bm.verts.new((-a + 2 * a * i / n, -a + 2 * a * j / n,
                           soil_z + 0.012 * noise.noise(Vector((i * 0.35 + seed, j * 0.35, 0.5)))))
             for i in range(n + 1)] for j in range(n + 1)]
    for j in range(n):
        for i in range(n):
            bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
    sm._tag(list(bm.verts), vm("vx_soil"), list(bm.faces))
    stone = D.mat("prop_stone_white")
    for k in range(rng.randint(4, 8)):
        sm.sphere(rng.uniform(0.008, 0.018), (rng.uniform(-a + 0.03, a - 0.03), rng.uniform(-a + 0.03, a - 0.03),
                                             soil_z + 0.006), stone, scale=(1, 0.8, 0.55), u=12, v=8)
    sm.finish("planter.soil", root, smooth=True)
    if plants is None:
        plants = 1 if size <= 0.6 else 4
    spots = [(0, 0)] if plants == 1 else [(sx * size / 4, sy * size / 4) for sx in (-1, 1) for sy in (-1, 1)][:plants]
    for k, (x, y) in enumerate(spots):
        ph = 0.14
        f = A.build("potted_fern", pot="cylinder", pot_height=ph, habit=habit, seed=seed * 7 + k,
                    fronds=70 if size > 0.6 else 84, frond_len=(0.24, 0.40) if size > 0.6 else (0.2, 0.34),
                    trailers=0, droop=0.7)
        f.parent = root
        f.location = (x + rng.uniform(-0.02, 0.02), y + rng.uniform(-0.02, 0.02), soil_z - ph + 0.002)
        f.rotation_euler = (0, 0, rng.uniform(0, TAU))
    return root


# ==========================================================================================================
BUILDERS = {
    "block_table": block_table,
    "block_bench": block_bench,
    "block_stool": block_stool,
    "block_chair": block_chair,
    "block_bed": block_bed,
    "block_bookshelf": block_bookshelf,
    "block_chest": block_chest,
    "block_workbench": block_workbench,
    "block_rug": block_rug,
    "block_planter": block_planter,
}
NAMES = list(BUILDERS)
MOUNT = {n: "floor" for n in NAMES}
INFO = {
    "block_table": ("Plank farmhouse table, breadboard ends, 0.125 m posts, aprons, H-stretcher, pegs",
                    ["furniture", "table", "voxel"]),
    "block_bench": ("Trestle bench: 3-plank seat, notched slab legs, wedged through-tenon stretcher",
                    ["furniture", "seat", "voxel"]),
    "block_stool": ("Square plank stool with rungs", ["furniture", "seat", "voxel"]),
    "block_chair": ("Stair-profile chair: plank seat, board back, square posts, wool cushion",
                    ["furniture", "seat", "voxel"]),
    "block_bed": ("Block bed: posts, plank head/footboard, mattress, draped quilt, turned sheet, pillows, throw",
                  ["furniture", "bed", "cloth", "voxel"]),
    "block_bookshelf": ("Plank bookcase dressed with library books (upright, leaning, stacked), vases, stones, fern",
                        ["furniture", "storage", "books", "voxel"]),
    "block_chest": ("Plank chest with blackened iron straps, rivets, corner irons, hasp + padlock, bail handles",
                    ["furniture", "storage", "iron", "voxel"]),
    "block_workbench": ("Laminated workbench with face vise, shelf, mallet, plane, square, off-cuts",
                        ["furniture", "work", "voxel"]),
    "block_rug": ("Wool rug with stepped-diamond pattern and fringe", ["decor", "textile", "voxel"]),
    "block_planter": ("Plank planter box with iron corners, soil, pebbles and library ferns",
                      ["decor", "plant", "voxel"]),
}


def install():
    """Register the block_* builders with assets.build (caching / shared meshes)."""
    A.BUILDERS.update(BUILDERS)
    A.MOUNT.update(MOUNT)
    A.INFO.update(INFO)
    if not set(NAMES) <= set(A.NAMES):
        A.NAMES.extend(n for n in NAMES if n not in A.NAMES)
    return A


def build(name, collection=None, location=None, rotation_z=0.0, cache=True, **params):
    install()
    return A.build(name, collection=collection, location=location, rotation_z=rotation_z, cache=cache, **params)


install()
