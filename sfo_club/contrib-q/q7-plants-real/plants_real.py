"""SFO Club - plants_real (quality piece Q7): ferns and shelf foliage built from botany and simple physics.

Replaces the `potted_fern` builder (same name, every old parameter still accepted) with a mixed arrangement:

  * Boston fern (Nephrolepis exaltata) fronds. Each rachis is solved as a tapered elastic rod (Euler elastica)
    that bends under its own weight plus the weight of its pinnae, from an intrinsic crown arch. Pinnae are
    alternate, sessile and linear-lanceolate. Each one has an acroscopic auricle, a crenate margin, a V-folded
    midrib and its own gravity sag. A pinna UV (u base->tip, v across, midrib at v = 0.5) drives the material's
    free forked veins, the hydathode dots and the submarginal sori on the underside. A few young croziers
    (fiddleheads) unroll in the crown.
  * Maidenhair sprigs (Adiantum raddianum): black wiry stipes with fan-shaped, lobed pinnules on hair stalks.
  * String-of-pearls (Curio rowleyanus) runners. Each strand is a Verlet rope sim with gravity, bending
    stiffness, and collision against the real vase profile, the shelf top (with friction) and the wall behind.
    The pearls are spheroids with an acute mucro and the species' translucent "window" stripe. Their material
    uses subsurface scattering and a waxy coat.
  * Topping: preserved sheet-moss cushions (displaced mound + ~2.5k fibrous sprigs) over dark potting soil.

Materials (created on first use): plant_real_leaf (two-sided, translucent, vein bump, sori, slight dust on
up-facing surfaces), plant_real_stem, plant_real_pearl (SSS), plant_real_moss (sheen), prop_soil.

Use:
    import assets as A, decor as D, plants_real as PR
    PR.install()                     # also runs decor.install(); A.build("potted_fern", ...) now builds this
    A.build("potted_fern", location=..., rotation_z=..., habit="upright", seed=4)   # top shelf
    A.build("potted_fern", location=..., rotation_z=..., habit="boston", seed=21)   # lower shelf
"""
import math
import random

import numpy as np
import bpy
from mathutils import Vector, noise

import assets as A
import decor as D
from assets import TAU, MB, _root, _link

# ==========================================================================================================
# mesh accumulator (numpy batches -> one Mesh)
# ==========================================================================================================
KIND_FERN, KIND_MAIDEN, KIND_YOUNG, KIND_MOSS, KIND_PEARL = 0, 1, 2, 3, 4


class Acc:
    """Collects vertex blocks, faces (tris/quads), per-loop UVs, per-face attributes and material slots."""

    def __init__(self):
        self.V, self.F, self.UV, self.fa = [], [], [], {"leaf_rand": [], "leaf_t": [], "leaf_kind": [], "mat": []}
        self.nv = 0
        self.mats = []

    def mi(self, name):
        if name not in self.mats:
            self.mats.append(name)
        return self.mats.index(name)

    def add(self, V, faces, uvs, mat, rand, t, kind):
        """V: (n,3). faces: (m,k) int (local indices). uvs: (m,k,2). rand/t/kind: scalar or (m,)."""
        V = np.asarray(V, np.float64).reshape(-1, 3)
        faces = np.asarray(faces, np.int64)
        m = len(faces)
        self.V.append(V)
        self.F.append(faces + self.nv)
        self.UV.append(np.asarray(uvs, np.float64).reshape(m, faces.shape[1], 2))
        self.nv += len(V)
        for key, val in (("leaf_rand", rand), ("leaf_t", t), ("leaf_kind", kind)):
            self.fa[key].append(np.broadcast_to(np.asarray(val, np.float32), (m,)).copy())
        self.fa["mat"].append(np.full(m, self.mi(mat), np.int32))

    def add_faces(self, F, uvs, mat, rand, t, kind):
        """More faces on vertices already added (F holds global indices)."""
        F = np.asarray(F, np.int64)
        m = len(F)
        self.F.append(F)
        self.UV.append(np.asarray(uvs, np.float64).reshape(m, F.shape[1], 2))
        for key, val in (("leaf_rand", rand), ("leaf_t", t), ("leaf_kind", kind)):
            self.fa[key].append(np.broadcast_to(np.asarray(val, np.float32), (m,)).copy())
        self.fa["mat"].append(np.full(m, self.mi(mat), np.int32))

    def finish(self, name, parent, smooth=True):
        V = np.concatenate(self.V) if self.V else np.zeros((0, 3))
        faces, uvs = [], []
        for F, U in zip(self.F, self.UV):
            faces.extend(map(tuple, F.tolist()))
            uvs.append(U.reshape(-1, 2))
        me = bpy.data.meshes.new(name)
        me.from_pydata(V.tolist(), [], faces)
        uv = me.uv_layers.new(name="UVMap")
        uv.data.foreach_set("uv", np.concatenate(uvs).astype(np.float32).ravel())
        for key in ("leaf_rand", "leaf_t", "leaf_kind"):
            at = me.attributes.new(key, "FLOAT", "FACE")
            at.data.foreach_set("value", np.concatenate(self.fa[key]))
        me.polygons.foreach_set("material_index", np.concatenate(self.fa["mat"]))
        for mname in self.mats:
            me.materials.append(mat(mname))
        if smooth:
            me.shade_smooth()
        me.update()
        ob = bpy.data.objects.new(name, me)
        _link(ob, parent)
        return ob


def _grid_faces(ns, nv):
    """Quads of an ns x nv vertex grid (row-major s, then v)."""
    i, j = np.meshgrid(np.arange(ns - 1), np.arange(nv - 1), indexing="ij")
    a = (i * nv + j).ravel()
    return np.stack([a, a + nv, a + nv + 1, a + 1], 1)


def _batch_faces(tmpl, n, nverts):
    return (tmpl[None, :, :] + (np.arange(n) * nverts)[:, None, None]).reshape(-1, tmpl.shape[1])


def _nrm(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


# ==========================================================================================================
# physics: elastica for fronds, Verlet rope for runners
# ==========================================================================================================
def elastica(L, e0, turn, alpha, n=40, load=None, taper=0.8, iters=90):
    """Planar cantilever under gravity (z up). Returns (x, z) arrays of n+1 nodes, arc length L.
    e0: base elevation (rad). turn: intrinsic (unloaded) bend toward the outside, concentrated near the base
    (rad, positive = arching outward/down). alpha = w_avg L^3 / EI_base: gravity floppiness (0 = rigid).
    load(s) per-unit-length weight profile (s in 0..1). EI tapers as (1 - taper*s)^3 (tapered rachis)."""
    s = (np.arange(n) + 0.5) / n
    ds = L / n
    w = load(s) if load is not None else np.ones(n)
    w = w / w.mean()
    EI = (1 - taper * s) ** 3
    k0 = np.exp(-s / 0.35)
    k0 = -turn * k0 / (k0.sum() * ds)                  # intrinsic curvature, integrates to -turn
    th = e0 + np.cumsum(k0) * ds
    W = w * ds                                         # segment weights (units: w_avg = 1)
    EIabs = EI * (L ** 3) / max(alpha, 1e-6)          # w_avg = 1  =>  alpha = w L^3 / EI_base
    for it in range(iters):
        ramp = min(1.0, (it + 1) / (iters * 0.6))      # load continuation
        x = np.concatenate([[0.0], np.cumsum(np.cos(th) * ds)])
        xc = 0.5 * (x[:-1] + x[1:])
        # moment at segment midpoints from all weight outboard: M_i = sum_{j>i} W_j (xc_j - xc_i) (+ half own)
        Wsum = np.cumsum((W)[::-1])[::-1]
        WX = np.cumsum((W * xc)[::-1])[::-1]
        M = (WX - xc * Wsum)
        kap = k0 - ramp * M / EIabs
        new = e0 + np.cumsum(kap) * ds
        th = 0.65 * th + 0.35 * new
    x = np.concatenate([[0.0], np.cumsum(np.cos(th) * ds)])
    z = np.concatenate([[0.0], np.cumsum(np.sin(th) * ds)])
    return x, z


class Vessel:
    """Outer profile of the vase as a solid of revolution (for collisions)."""

    def __init__(self, r_at, rim_z, in_r, samples=160):
        self.zs = np.linspace(0, rim_z, samples)
        self.rs = np.array([r_at(z) for z in self.zs])
        self.rim_z, self.in_r = rim_z, in_r

    def r(self, z):
        return np.interp(z, self.zs, self.rs)

    def collide(self, P, m):
        """Push points (..,3) out of the vessel solid grown by margin m (radially, or up onto the rim)."""
        z = P[..., 2]
        rr = np.hypot(P[..., 0], P[..., 1])
        ro = self.r(np.clip(z, 0, self.rim_z)) + m
        inside_mouth = (rr < self.in_r - m) & (z > self.rim_z - 0.03)      # inside the opening: free
        hit = (z < self.rim_z + m) & (rr < ro) & ~inside_mouth & (z > -1)
        # option A: radial push, option B: lift onto the rim top
        da = ro - rr
        db = self.rim_z + m - z
        up = hit & (db < da) & (rr > self.in_r - m)
        rad = hit & ~up
        k = np.where(rad, ro / np.maximum(rr, 1e-6), 1.0)
        P[..., 0] *= k
        P[..., 1] *= k
        P[..., 2] = np.where(up, self.rim_z + m, P[..., 2])
        return hit


def rope_sim(anchors, dirs, lengths, vessel, seg=0.006, wall_y=None, floor_z=0.0, margin=0.0045,
             steps=520, cons=14, bend=0.12, seed=0):
    """Verlet strands hanging over the rim. anchors (S,3) soil points, dirs (S,3) outward unit vectors.
    Returns a list of (n_i,3) arrays. Gravity, inextensibility, bending stiffness, collisions with the vessel,
    the shelf top (friction) and the wall plane y = wall_y."""
    rng = np.random.default_rng(seed)
    S = len(anchors)
    N = int(max(lengths) / seg) + 1
    nn = np.array([max(4, int(Lx / seg) + 1) for Lx in lengths])
    # initial pose: up/out over the rim then straight down outside the wall
    P = np.zeros((S, N, 3))
    for i in range(S):
        a0, d = anchors[i], dirs[i]
        pts = [a0, a0 + d * 0.01 + np.array([0, 0, 0.018]),
               np.array([d[0] * (vessel.in_r + 0.02), d[1] * (vessel.in_r + 0.02), vessel.rim_z + 0.012])]
        out_r = vessel.rs.max() + 0.02
        pts.append(np.array([d[0] * out_r, d[1] * out_r, vessel.rim_z - 0.02]))
        pts.append(np.array([d[0] * out_r, d[1] * out_r, vessel.rim_z - 1.0]))
        pts = np.array(pts)
        cum = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
        sarr = np.arange(N) * seg
        for c in range(3):
            P[i, :, c] = np.interp(sarr, cum, pts[:, c])
    P += rng.normal(0, 0.0015, P.shape) * (np.arange(N)[None, :, None] > 2)
    prev = P.copy()
    prev[..., :2] -= rng.normal(0, 0.0004, (S, 1, 2))      # a little sideways swing to break symmetry
    active = (np.arange(N)[None, :] < nn[:, None])
    g = np.array([0, 0, -9.81])
    dt = 1 / 240.0
    pin = 2
    anchor_pts = P[:, :pin].copy()
    for step in range(steps):
        damp = 0.985 if step < steps * 0.7 else 0.9
        vel = (P - prev) * damp
        prev = P.copy()
        P = P + vel + g * dt * dt
        P[:, :pin] = anchor_pts
        for _ in range(cons):
            for parity in (0, 1):
                a = P[:, parity:-1:2]
                b = P[:, parity + 1::2]
                m = min(a.shape[1], b.shape[1])
                a, b = a[:, :m], b[:, :m]
                d = b - a
                L = np.linalg.norm(d, axis=-1, keepdims=True)
                corr = d * (1 - seg / np.maximum(L, 1e-9)) * 0.5
                act = active[:, parity + 1::2][:, :m, None]
                corr = corr * act
                P[:, parity:parity + 2 * m:2] += corr
                P[:, parity + 1:parity + 1 + 2 * m:2] -= corr
            if bend > 0:   # bending: pull each node toward the midpoint of its neighbours
                mid = 0.5 * (P[:, :-2] + P[:, 2:])
                P[:, 1:-1] += (mid - P[:, 1:-1]) * bend * active[:, 2:, None]
            P[:, :pin] = anchor_pts
            vessel.collide(P, margin)
            low = P[..., 2] < floor_z + margin
            P[..., 2] = np.where(low, floor_z + margin, P[..., 2])
            # friction on the shelf: kill horizontal motion of resting nodes
            P[..., :2] = np.where(low[..., None], 0.6 * P[..., :2] + 0.4 * prev[..., :2], P[..., :2])
            if wall_y is not None:
                P[..., 1] = np.minimum(P[..., 1], wall_y - margin)
    return [P[i, :nn[i]] for i in range(S)]


# ==========================================================================================================
# geometry builders
# ==========================================================================================================
def _frames_np(P, side):
    """Rotation-minimising-ish frames along a polyline: T, B (~side), N = T x B."""
    T = np.gradient(P, axis=0)
    T = _nrm(T)
    B = np.empty_like(T)
    b = np.asarray(side, float)
    for i in range(len(P)):
        bb = b - T[i] * (b @ T[i])
        if np.linalg.norm(bb) < 1e-6:
            bb = np.cross(T[i], [0, 0, 1.0]) if abs(T[i][2]) < 0.9 else np.cross(T[i], [1.0, 0, 0])
        B[i] = bb / np.linalg.norm(bb)
        b = B[i]
    return T, B, np.cross(T, B)


def tube(acc, P, side, r0, r1, mat_name, rand, kind, sides=5, tparam=None):
    P = np.asarray(P, float)
    n = len(P)
    T, B, N = _frames_np(P, side)
    t = np.linspace(0, 1, n)
    r = r0 + (r1 - r0) * t
    ang = np.arange(sides) / sides * TAU
    V = (P[:, None, :] + r[:, None, None] * (np.cos(ang)[None, :, None] * B[:, None, :]
                                              + np.sin(ang)[None, :, None] * N[:, None, :]))
    # faces: ring i, j -> wrap
    i, j = np.meshgrid(np.arange(n - 1), np.arange(sides), indexing="ij")
    j1 = (j + 1) % sides
    a = i * sides + j
    F = np.stack([a, i * sides + j1, (i + 1) * sides + j1, (i + 1) * sides + j], -1).reshape(-1, 4)
    u0 = (j / sides).ravel()
    u1 = ((j + 1) / sides).ravel()
    v0 = (i / (n - 1)).ravel()
    v1 = ((i + 1) / (n - 1)).ravel()
    UV = np.stack([np.stack([u0, v0], -1), np.stack([u1, v0], -1), np.stack([u1, v1], -1),
                   np.stack([u0, v1], -1)], 1)
    tt = v0 if tparam is None else np.interp(v0, np.linspace(0, 1, len(tparam)), tparam)
    Vall = np.concatenate([V.reshape(-1, 3), P[:1], P[-1:]])
    acc.add(Vall, F, UV, mat_name, rand, tt, kind)
    # caps, so cut stems do not show an open (black) section
    b0 = acc.nv - len(Vall)
    c0, c1 = n * sides, n * sides + 1
    jj = np.arange(sides)
    caps = np.concatenate([np.stack([np.full(sides, c0), (jj + 1) % sides, jj], 1),
                           np.stack([np.full(sides, c1), (n - 1) * sides + jj, (n - 1) * sides + (jj + 1) % sides], 1)])
    acc.add_faces(caps + b0, np.zeros((2 * sides, 3, 2)), mat_name, rand, np.r_[np.zeros(sides), np.ones(sides)], kind)
    return V


# ---------------------------------------------------------------------------------------------- pinnae
def _pinna_template(detail):
    ns = {0: 7, 1: 11, 2: 19}[detail]
    s = np.linspace(0, 1, ns)
    s = s ** 1.08
    vv = np.array([-1.0, -0.5, 0.0, 0.5, 1.0])
    return s, vv, _grid_faces(ns, len(vv))


def pinnae(acc, p, dv, nrm, T, L, W, rand, tpos, sag, fold, kind=KIND_FERN, detail=2, crenate=0.045,
           auricle=0.35, wave_ph=None, mat_name="plant_real_leaf"):
    """Batch of Nephrolepis pinnae. Arrays of shape (P,3) / (P,). T = frond tangent (for the auricle side)."""
    s, vv, F1 = _pinna_template(detail)
    ns, nv = len(s), len(vv)
    P = len(p)
    if P == 0:
        return
    dv = _nrm(dv)
    nrm = _nrm(nrm - dv * np.sum(nrm * dv, -1, keepdims=True))
    perp = np.cross(nrm, dv)
    acro = np.sign(np.sum(perp * T, -1))                 # +1: +perp edge faces the frond tip
    # half-width profile: truncate/auriculate base, parallel sides, acute tip
    base = 0.45 + 0.55 * np.clip(s / 0.16, 0, 1) ** 0.6
    tip = 1 - np.clip((s - 0.42) / 0.58, 0, 1) ** 1.7
    hw = base * tip                                        # (ns,)
    hw[0] = 0.18
    tooth = np.where((np.arange(ns) % 2 == 1) & (s > 0.12) & (s < 0.94), 1 + crenate, 1 - crenate * 0.4)
    aur = auricle * np.exp(-((s - 0.07) / 0.05) ** 2)      # (ns,)
    # side factor per (P, v): auricle only on the acroscopic edge
    side = vv[None, :] * acro[:, None]                     # (P,nv) +1 on acroscopic edge
    edge = np.abs(vv)[None, :]
    widen = 1 + aur[None, :, None] * (side[:, None, :] > 0.5)          # (P,ns,nv)
    teeth = np.where(edge[:, None, :] > 0.99, tooth[None, :, None], 1.0)
    halfw = (W[:, None, None] * 0.5) * hw[None, :, None] * widen * teeth   # (P,ns,nv)
    if wave_ph is None:
        wave_ph = np.zeros(P)
    down = np.array([0, 0, -1.0])
    horiz = np.sqrt(np.clip(1 - dv[:, 2] ** 2, 0, 1))      # horizontal pinnae sag most
    Ls = L[:, None] * s[None, :]                           # (P,ns)
    mid = (p[:, None, :] + dv[:, None, :] * Ls[..., None]
           + down[None, None, :] * (sag * horiz * L)[:, None, None] * (s ** 2)[None, :, None])
    wave = 0.04 * np.sin(s[None, :] * 9.0 + wave_ph[:, None]) * (s[None, :] > 0.1)
    V = (mid[:, :, None, :]
         + perp[:, None, None, :] * (halfw * vv[None, None, :])[..., None]
         + nrm[:, None, None, :] * ((fold[:, None, None] * halfw * edge[:, None, :])
                                    + (wave[:, :, None] * W[:, None, None] * vv[None, None, :]))[..., None])
    V = V.reshape(-1, 3)
    F = _batch_faces(F1, P, ns * nv)
    # UVs: u along, v across
    uu, vg = np.meshgrid(s, (vv + 1) / 2, indexing="ij")
    uvv = np.stack([uu, vg], -1).reshape(-1, 2)
    UV = uvv[F1]                                           # (f,4,2)
    UV = np.broadcast_to(UV[None], (P,) + UV.shape).reshape(-1, 4, 2)
    nf = len(F1)
    acc.add(V, F, UV, mat_name, np.repeat(rand, nf), np.repeat(tpos, nf), kind)


# --------------------------------------------------------------------------------------------- pinnules
def _fan_template(nr=3, nt=9):
    rings = np.linspace(0, 1, nr + 1)[1:]
    th = np.linspace(-1, 1, nt)
    V = [(0.0, 0.0)] + [(r, t) for r in rings for t in th]
    F = []
    for j in range(nt - 1):
        F.append((0, 1 + j, 1 + j + 1, 0))             # degenerate quad -> keep quads only (merged below)
    for i in range(nr - 1):
        for j in range(nt - 1):
            a = 1 + i * nt + j
            F.append((a, a + nt, a + nt + 1, a + 1))
    return np.array(V), np.array(F)


def pinnules(acc, p, dv, nrm, R, rand, tpos, kind=KIND_MAIDEN, spread=1.25, lobes=4, mat_name="plant_real_leaf",
             seed=0):
    """Batch of Adiantum fan pinnules (wedge base, lobed outer margin, slight cup)."""
    Pn = len(p)
    if Pn == 0:
        return
    rng = np.random.default_rng(seed)
    tv, F1 = _fan_template()
    # fix degenerate quads: use triangles for the centre fan
    tris = F1[:8, :3]
    quads = F1[8:]
    dv = _nrm(dv)
    nrm = _nrm(nrm - dv * np.sum(nrm * dv, -1, keepdims=True))
    perp = np.cross(nrm, dv)
    r = tv[:, 0]
    th = tv[:, 1] * spread * 0.5 * (1 + 0.15 * rng.uniform(-1, 1, (Pn, 1)))            # (P,nv)
    th = th + rng.uniform(-0.25, 0.25, (Pn, 1))                                       # asymmetric fans
    lob = 1 + 0.16 * np.cos(tv[:, 1] * lobes * math.pi)[None, :] * (r[None, :] > 0.99)
    rr = R[:, None] * r[None, :] * lob
    cup = 0.22 * R[:, None] * r[None, :] ** 2
    V = (p[:, None, :] + (rr * np.cos(th))[..., None] * dv[:, None, :] + (rr * np.sin(th))[..., None] * perp[:, None, :]
         + cup[..., None] * nrm[:, None, :] - (0.15 * R[:, None] * r[None, :] ** 2)[..., None] * np.array([0, 0, 1.0]))
    nv = len(tv)
    V = V.reshape(-1, 3)
    uv = np.stack([r, (tv[:, 1] + 1) / 2], -1)
    for Ft in (tris, quads):
        F = _batch_faces(Ft, Pn, nv)
        UV = np.broadcast_to(uv[Ft][None], (Pn,) + uv[Ft].shape).reshape(-1, Ft.shape[1], 2)
        nf = len(Ft)
        if Ft is tris:
            acc.add(V, F, UV, mat_name, np.repeat(rand, nf), np.repeat(tpos, nf), kind)
            base = acc.nv - len(V)
        else:     # share the vertex block added with the triangles
            acc.add_faces(F + base, UV, mat_name, np.repeat(rand, nf), np.repeat(tpos, nf), kind)


# ------------------------------------------------------------------------------------------------ pearls
def _pearl_template(nu=10, nvv=8):
    """Unit spheroid along +z with an acute mucro at the top; UV u around, v base->tip."""
    V, UV = [(0, 0, -1.0)], [(0.5, 0.0)]
    for i in range(1, nvv):
        ph = math.pi * i / nvv
        z = -math.cos(ph)
        rr = math.sin(ph)
        if i == nvv - 1:
            rr *= 0.75
        for j in range(nu):
            a = TAU * j / nu
            V.append((rr * math.cos(a), rr * math.sin(a), z))
            UV.append((j / nu, i / nvv))
    V.append((0, 0, 1.38))       # mucro
    UV.append((0.5, 1.0))
    F = []
    top = len(V) - 1
    for j in range(nu):
        F.append((0, 1 + (j + 1) % nu, 1 + j, 0))
    for i in range(nvv - 2):
        for j in range(nu):
            a = 1 + i * nu + j
            b = 1 + i * nu + (j + 1) % nu
            F.append((a, b, b + nu, a + nu))
    last = 1 + (nvv - 2) * nu
    for j in range(nu):
        F.append((last + j, last + (j + 1) % nu, top, top))
    return np.array(V), np.array(F), np.array(UV)


def pearls(acc, centers, axes, R, rand, tpos):
    tv, F1, uv = _pearl_template()
    Pn = len(centers)
    if Pn == 0:
        return
    ax = _nrm(axes)
    ref = np.where(np.abs(ax[:, 2:3]) < 0.9, np.array([[0, 0, 1.0]]), np.array([[1.0, 0, 0]]))
    bx = _nrm(np.cross(ref, ax))
    by = np.cross(ax, bx)
    sc = np.array([1.0, 1.0, 0.98])
    V = (centers[:, None, :] + R[:, None, None] * (tv[None, :, 0:1] * sc[0] * bx[:, None, :]
                                                  + tv[None, :, 1:2] * sc[1] * by[:, None, :]
                                                  + tv[None, :, 2:3] * sc[2] * ax[:, None, :]))
    V = V.reshape(-1, 3)
    # split degenerate quads into tris
    tri_mask = np.array([len(set(f)) == 3 for f in F1])
    tris = np.array([[a for k, a in enumerate(f) if a not in f[:k]] for f in F1[tri_mask]])
    quads = F1[~tri_mask]
    nv = len(tv)
    first = True
    for Ft in (tris, quads):
        F = _batch_faces(Ft, Pn, nv)
        UV = np.broadcast_to(uv[Ft][None], (Pn,) + uv[Ft].shape).reshape(-1, Ft.shape[1], 2)
        nf = len(Ft)
        if first:
            acc.add(V, F, UV, "plant_real_pearl", np.repeat(rand, nf), np.repeat(tpos, nf), KIND_PEARL)
            base = acc.nv - len(V)
            first = False
        else:
            acc.add_faces(F + base, UV, "plant_real_pearl", np.repeat(rand, nf), np.repeat(tpos, nf), KIND_PEARL)


# ==========================================================================================================
# plants
# ==========================================================================================================
def _place_frond(base, az, x, z, lateral):
    """Map a planar (x,z) elastica to 3D at azimuth az, with a gentle lateral sweep."""
    d = np.array([math.cos(az), math.sin(az), 0.0])
    sd = np.array([-math.sin(az), math.cos(az), 0.0])
    s = np.linspace(0, 1, len(x))
    return base[None, :] + x[:, None] * d[None, :] + z[:, None] * np.array([0, 0, 1.0]) \
        + (lateral * (x / max(x.max(), 1e-6)) ** 2 * max(x.max(), 1e-6))[:, None] * sd[None, :] * 0.6 \
        + 0 * s[:, None]


def _resample(P, n):
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    t = np.linspace(0, cum[-1], n)
    return np.stack([np.interp(t, cum, P[:, c]) for c in range(3)], 1), cum[-1]


def nephrolepis_frond(acc, rng, base, az, L, e0, turn, alpha, vessel, wall_y, rand, detail, pinna_k=1.0,
                      twist=0.0, young=False):
    """One Boston-fern frond: elastica rachis + alternate pinnae."""
    nr = np.random.default_rng(rng.randrange(1 << 30))
    def load(s):    # rachis + pinna mass: pinnae longest mid-frond
        return 0.35 + np.clip(s / 0.25, 0, 1) * (1 - s ** 2.2)
    x, z = elastica(L, e0, turn, alpha, n=36, load=load)
    lateral = rng.uniform(-0.12, 0.12) * L
    P = _place_frond(base, az, x, z, lateral)
    # contacts: vessel and wall
    Pc = P.copy()
    vessel.collide(Pc, 0.004)
    if wall_y is not None:
        Pc[:, 1] = np.minimum(Pc[:, 1], wall_y - 0.006)
    P, Lr = _resample(Pc, 48)
    side = np.array([-math.sin(az), math.cos(az), 0.0])
    T, B, N = _frames_np(P, side)
    # twist the blade a little along the frond (fronds turn their faces to the light)
    tw = twist * np.linspace(0, 1, len(P)) ** 1.5
    B2 = B * np.cos(tw)[:, None] + N * np.sin(tw)[:, None]
    N2 = np.cross(T, B2)
    flip = N2[:, 2] < -0.2
    N2[flip] *= -1
    B2[flip] *= -1
    stem_mat = "plant_real_stem"
    tube(acc, P, side, 0.0016 * (L / 0.3) ** 0.5, 0.00035, stem_mat, rand, KIND_FERN, sides=5)
    # pinnae: alternate, start after the bare stipe (~12 %)
    pmax = min(0.042, L * rng.uniform(0.105, 0.125)) * pinna_k
    Wr = rng.uniform(0.21, 0.25)
    spacing = pmax * Wr * 1.02                      # per side: pinnae nearly touching, slightly imbricate
    npair = max(8, int(Lr * 0.86 / spacing))
    ts = []
    for q in range(npair):
        for sgn in (-1, 1):
            t = 0.12 + 0.86 * (q + (0.5 if sgn > 0 else 0.0)) / npair
            if t < 0.985:
                ts.append((t, sgn))
    ts = np.array(ts)
    t, sgn = ts[:, 0], ts[:, 1]
    fi = t * (len(P) - 1)
    k0 = np.floor(fi).astype(int)
    fr = (fi - k0)[:, None]
    k1 = np.minimum(k0 + 1, len(P) - 1)
    pp = P[k0] * (1 - fr) + P[k1] * fr
    Tt, Bt, Nt = T[k0], B2[k0], N2[k0]
    shape = np.clip((t - 0.06) / 0.28, 0, 1) ** 0.6 * (1 - t ** 3.0)
    Lp = pmax * np.maximum(shape, 0.12) * nr.uniform(0.88, 1.08, len(t))
    if young:
        Lp *= 0.6
    phi = np.radians(nr.uniform(8, 20, len(t)) + 28 * t ** 2)     # ascending toward the tip
    dip = nr.uniform(0.05, 0.22, len(t))
    dv = Bt * (sgn * np.cos(phi))[:, None] + Tt * np.sin(phi)[:, None] - Nt * dip[:, None]
    pp = pp + Bt * (sgn * 0.0012)[:, None]
    W = Lp * Wr * nr.uniform(0.9, 1.1, len(t))
    pinnae(acc, pp, dv, Nt, Tt, Lp, W, np.full(len(t), rand), t, sag=nr.uniform(0.06, 0.16, len(t)),
           fold=np.full(len(t), 0.28), kind=KIND_YOUNG if young else KIND_FERN, detail=detail,
           wave_ph=nr.uniform(0, TAU, len(t)))
    return P


def crozier(acc, rng, base, az, L, rand, detail):
    """Young unrolling frond: upright stipe ending in a circinate coil, tiny furled pinnae."""
    nr = np.random.default_rng(rng.randrange(1 << 30))
    d = np.array([math.cos(az), math.sin(az), 0.0])
    n1 = 20
    s = np.linspace(0, 1, n1)
    lean = rng.uniform(0.15, 0.4)
    straight = base[None, :] + (L * 0.75) * (s[:, None] * (np.array([0, 0, 1.0]) * math.cos(lean)
                                                         + d * math.sin(lean)) + 0.15 * s[:, None] ** 2 * d)
    top = straight[-1]
    Tend = _nrm(straight[-1] - straight[-2])
    # coil: in the plane (Tend, d'), curling outward-down
    perp = _nrm(np.cross(np.cross(Tend, d), Tend))
    R0 = L * 0.09
    th = np.linspace(0, 1.6 * TAU, 34)
    rr = R0 * np.exp(-th / (1.6 * TAU) * 1.4)
    c = top + perp * R0
    coil = c[None, :] + (-perp[None, :] * np.cos(th)[:, None] + Tend[None, :] * np.sin(th)[:, None]) * rr[:, None]
    P = np.concatenate([straight, coil[1:]])
    side = np.cross(Tend, perp)
    tube(acc, P, side, 0.0019, 0.0011, "plant_real_stem", rand, KIND_YOUNG, sides=6)
    # furled pinnae (short, pressed to the axis) on the upper straight part
    idx = np.arange(int(n1 * 0.45), n1 - 1)
    T, B, N = _frames_np(straight, side)
    m = len(idx) * 2
    pp = np.repeat(straight[idx], 2, 0)
    sg = np.tile([-1.0, 1.0], len(idx))
    Bt, Tt, Nt = np.repeat(B[idx], 2, 0), np.repeat(T[idx], 2, 0), np.repeat(N[idx], 2, 0)
    dv = Bt * sg[:, None] * 0.45 + Tt * 0.9
    Lp = np.full(m, L * 0.06) * nr.uniform(0.8, 1.1, m)
    pinnae(acc, pp, dv, Nt, Tt, Lp, Lp * 0.3, np.full(m, rand), np.linspace(0.3, 0.9, m), sag=np.full(m, -0.3),
           fold=np.full(m, 0.9), kind=KIND_YOUNG, detail=min(detail, 1))


def adiantum_sprig(acc, rng, base, az, L, e0, alpha, vessel, wall_y, rand, detail):
    """Maidenhair: black wiry stipe, alternate pinnae each carrying fan pinnules on hair stalks."""
    x, z = elastica(L, e0, rng.uniform(0.2, 0.6), alpha, n=24, load=lambda s: 0.3 + s)
    P = _place_frond(base, az, x, z, rng.uniform(-0.1, 0.1) * L)
    vessel.collide(P, 0.004)
    if wall_y is not None:
        P[:, 1] = np.minimum(P[:, 1], wall_y - 0.006)
    P, Lr = _resample(P, 32)
    side = np.array([-math.sin(az), math.cos(az), 0.0])
    T, B, N = _frames_np(P, side)
    tube(acc, P, side, 0.0007, 0.0003, "plant_real_stem", rand, KIND_MAIDEN, sides=4)
    # pinnae branches from 35 % up
    nb = rng.randint(4, 7)
    centers, dirs, norms, Rs, tp = [], [], [], [], []
    for q in range(nb):
        t = 0.35 + 0.6 * q / max(nb - 1, 1)
        k = int(t * (len(P) - 1))
        sg = 1 if q % 2 else -1
        bl = L * 0.32 * (1.05 - 0.6 * t)
        bdir = _nrm(B[k] * sg * 0.85 + T[k] * 0.55 - np.array([0, 0, 0.15]))
        bpts = P[k][None, :] + np.linspace(0, 1, 8)[:, None] * bl * bdir[None, :] \
            - np.array([0, 0, 1.0])[None, :] * (np.linspace(0, 1, 8) ** 2 * bl * 0.25)[:, None]
        tube(acc, bpts, N[k], 0.00035, 0.0002, "plant_real_stem", rand, KIND_MAIDEN, sides=3)
        npn = rng.randint(4, 7)
        for j in range(npn):
            u = 0.2 + 0.8 * j / max(npn - 1, 1)
            c = bpts[0] + (bpts[-1] - bpts[0]) * u
            sj = 1 if j % 2 else -1
            pdir = _nrm(np.cross(N[k], bdir) * sj * 0.8 + bdir * 0.6)
            stalk = c + pdir * 0.003
            centers.append(stalk)
            dirs.append(pdir)
            norms.append(N[k] + np.array([0, 0, 0.6]))
            Rs.append(rng.uniform(0.007, 0.0105) * (1.1 - 0.3 * u))
            tp.append(t)
        # terminal pinnule
        centers.append(bpts[-1]); dirs.append(bdir); norms.append(N[k] + np.array([0, 0, 0.6]))
        Rs.append(0.0075); tp.append(t)
    pinnules(acc, np.array(centers), np.array(dirs), np.array(norms), np.array(Rs), np.full(len(Rs), rand),
             np.array(tp), seed=rng.randint(0, 10 ** 6))


def pearl_strands(acc, rng, vessel, count, length_range, wall_y, seed, az_bias=None):
    if count <= 0:
        return
    azs = []
    for i in range(count):
        a = TAU * (i + rng.uniform(-0.35, 0.35)) / count
        if az_bias is not None:
            a = az_bias + rng.gauss(0, 0.9)
        if wall_y is not None and math.sin(a) > 0.55:            # not into the wall
            a = math.copysign(rng.uniform(0.2, 1.0), math.cos(a)) * 0 + rng.choice((rng.uniform(-2.6, -0.5),
                                                                                    rng.uniform(-2.6, -0.5)))
        azs.append(a)
    anchors = np.array([[math.cos(a) * vessel.in_r * rng.uniform(0.45, 0.8),
                         math.sin(a) * vessel.in_r * rng.uniform(0.45, 0.8), vessel.rim_z - 0.008] for a in azs])
    dirs = np.array([[math.cos(a), math.sin(a), 0.0] for a in azs])
    lengths = [rng.uniform(*length_range) for _ in azs]
    strands = rope_sim(anchors, dirs, lengths, vessel, wall_y=wall_y, seed=seed)
    cs, ax, Rr, rd, tp = [], [], [], [], []
    for si, S in enumerate(strands):
        rand = rng.random()
        side = np.array([-dirs[si][1], dirs[si][0], 0])
        T, B, N = _frames_np(S, side)
        tube(acc, S, side, 0.0009, 0.0006, "plant_real_stem", rand, KIND_PEARL, sides=4)
        # pearls every ~9-13 mm along the strand, spiral phyllotaxis, on short petioles
        cum = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(S, axis=0), axis=1))])
        pos = 0.012
        k = 0
        while pos < cum[-1] - 0.002:
            i = int(np.searchsorted(cum, pos))
            i = min(max(i, 1), len(S) - 1)
            ang = k * math.radians(137.5)
            off = B[i] * math.cos(ang) + N[i] * math.sin(ang)
            Rp = rng.uniform(0.0029, 0.0036) * (0.65 + 0.35 * min(1, pos / 0.05))
            if pos > cum[-1] - 0.02:                 # growing tip: small pearls
                Rp *= 0.6 + 0.4 * (cum[-1] - pos) / 0.02
            axis = _nrm(off * 0.8 + T[i] * 0.6)
            cs.append(S[i] + off * (0.0012 + Rp * 0.95))
            ax.append(axis)
            Rr.append(Rp)
            rd.append(rand)
            tp.append(pos / cum[-1])
            pos += rng.uniform(0.008, 0.012)
            k += 1
    pearls(acc, np.array(cs), np.array(ax), np.array(Rr), np.array(rd), np.array(tp))


def moss_topping(acc, rng, vessel, z, sprigs=2500):
    """Preserved sheet-moss cushions filling the vessel mouth, with fibrous sprigs."""
    R = vessel.in_r * 0.985
    nr, nt = 9, 48
    rr = np.linspace(0, 1, nr + 1)[1:]
    th = np.arange(nt) / nt * TAU
    pts = [(0.0, 0.0)] + [(r * R * math.cos(t), r * R * math.sin(t)) for r in rr for t in th]
    off = rng.uniform(0, 100)
    V = []
    for x, y in pts:
        h = 0.0045 * noise.noise(Vector((x * 45 + off, y * 45, 0.3))) + 0.0025 * noise.noise(Vector((x * 120, y * 120 + off, 1.7)))
        edge = math.hypot(x, y) / R
        V.append((x, y, z + 0.006 + h - 0.004 * edge ** 4))
    V = np.array(V)
    F = []
    for j in range(nt):
        F.append((0, 1 + j, 1 + (j + 1) % nt))
    Fq = []
    for i in range(nr - 1):
        for j in range(nt):
            a = 1 + i * nt + j
            b = 1 + i * nt + (j + 1) % nt
            Fq.append((a, a + nt, b + nt, b))
    uv = np.stack([V[:, 0] / (2 * R) + 0.5, V[:, 1] / (2 * R) + 0.5], 1)
    F, Fq = np.array(F), np.array(Fq)
    acc.add(V, F, uv[F], "plant_real_moss", 0.5, 0.0, KIND_MOSS)
    base = acc.nv - len(V)
    acc.add_faces(Fq + base, uv[Fq], "plant_real_moss", 0.5, 0.0, KIND_MOSS)
    # sprigs: tiny feathery strips standing out of the cushion
    n = sprigs
    r = R * np.sqrt(rng.uniform(0, 0.97, n) if False else np.random.default_rng(int(off)).uniform(0, 0.95, n))
    t = np.random.default_rng(int(off) + 1).uniform(0, TAU, n)
    g = np.random.default_rng(int(off) + 2)
    x, y = r * np.cos(t), r * np.sin(t)
    zz = np.array([z + 0.006 + 0.0045 * noise.noise(Vector((a * 45 + off, b * 45, 0.3)))
                   + 0.0025 * noise.noise(Vector((a * 120, b * 120 + off, 1.7))) for a, b in zip(x, y)])
    root = np.stack([x, y, zz - 0.0005], 1)
    d = _nrm(np.stack([g.normal(0, 0.6, n), g.normal(0, 0.6, n), np.ones(n)], 1))
    ln = g.uniform(0.0025, 0.0055, n)
    w = ln * 0.35
    sd = _nrm(np.cross(d, g.normal(0, 1, (n, 3))))
    tip = root + d * ln[:, None]
    mid = root + d * (ln * 0.5)[:, None] + np.array([0, 0, -1.0]) * (ln * 0.1)[:, None]
    Vs = np.stack([root - sd * (w * 0.3)[:, None], root + sd * (w * 0.3)[:, None], mid + sd * (w * 0.5)[:, None],
                   tip, mid - sd * (w * 0.5)[:, None]], 1).reshape(-1, 3)
    F1 = np.array([[0, 1, 2, 4], [4, 2, 3, 3]])
    Ft = _batch_faces(np.array([[0, 1, 2, 4]]), n, 5)
    Ftri = _batch_faces(np.array([[4, 2, 3]]), n, 5)
    uvq = np.array([[0, 0], [1, 0], [1, 0.5], [0, 0.5]], float)
    acc.add(Vs, Ft, np.broadcast_to(uvq, (n, 4, 2)), "plant_real_moss", g.uniform(0, 1, n), 1.0, KIND_MOSS)
    base = acc.nv - len(Vs)
    acc.add_faces(Ftri + base, np.broadcast_to(np.array([[0, 0.5], [1, 0.5], [0.5, 1.0]]), (n, 3, 2)),
                  "plant_real_moss", g.uniform(0, 1, n), 1.0, KIND_MOSS)


# ==========================================================================================================
# the builder
# ==========================================================================================================
HABITS = {
    # fronds, frond_len, share of outer fronds, maidenhair sprigs, pearl strands, strand lengths, croziers
    "upright": dict(fronds=70, frond_len=(0.26, 0.42), outer=0.4, maiden=5, pearls=16, pearl_len=(0.10, 0.24),
                    croziers=2, cascade=8),
    "boston": dict(fronds=72, frond_len=(0.25, 0.40), outer=0.7, maiden=12, pearls=14, pearl_len=(0.10, 0.22),
                   croziers=3, cascade=0),
}


def potted_fern(pot="stacked", pot_height=None, fronds=None, frond_len=None, droop=1.0, seed=11,
                pot_material="ceramic_white", habit="boston", trailers=None, broadleaf=None, leaf_detail=2,
                glaze="streaked", maidenhair=None, croziers=None, cascade=None, wall_clearance=0.12,
                moss=True, moss_sprigs=2500):
    """Mixed shelf arrangement in the white two-piece vase (IMG_4972 / video_0.5): Boston fern + maidenhair +
    string-of-pearls over a sheet-moss topping. All randomness follows `seed`.

    habit: 'upright' (top shelf: taller fronds, a cascade on one side) | 'boston' (lower shelf: arching,
           more maidenhair). fronds / frond_len: Nephrolepis frond count and length range (m).
    droop: multiplies gravity (the elastica load), 0 = rigid. trailers: string-of-pearls strands (rope sim).
    broadleaf: accepted for compatibility (maps to maidenhair if given). maidenhair/croziers/cascade: counts.
    wall_clearance: distance from the pot centre to a wall at local +Y (shelf: 0.12), None = free-standing.
    leaf_detail 0..2: pinna resolution (2 = 19 stations with crenate teeth)."""
    hb = dict(HABITS.get(habit, HABITS["boston"]))
    fronds = hb["fronds"] if fronds is None else fronds
    frond_len = hb["frond_len"] if frond_len is None else frond_len
    trailers = hb["pearls"] if trailers is None else trailers
    maidenhair = (broadleaf if broadleaf is not None else hb["maiden"]) if maidenhair is None else maidenhair
    croziers = hb["croziers"] if croziers is None else croziers
    cascade = hb["cascade"] if cascade is None else cascade
    if pot_height is None:
        pot_height = 0.23 if pot == "stacked" else 0.19
    rng = random.Random(seed)
    root = _root("potted_fern")
    # vessel (P5's lathe vase) --------------------------------------------------------------------------
    pm = MB()
    up = "prop_ceramic_streak" if (glaze == "streaked" and pot in D._SPLIT) else None
    in_r, rim_z, r_at = D._vessel(pm, pot, pot_height, 0.006, pot_material, upper_m=up)
    pm.finish("fern.pot", root, bevel=0.0, recalc=False)
    vessel = Vessel(r_at, rim_z, in_r)
    wall_y = wall_clearance
    soil = MB()
    soil.cyl(in_r * 0.99, 0.006, (0, 0, rim_z - 0.012), "prop_soil", segs=48)
    soil.finish("fern.soil", root, smooth=False)

    acc = Acc()
    crown_z = rim_z - 0.004
    # fronds ---------------------------------------------------------------------------------------------
    casc_az = rng.choice((-0.25, math.pi + 0.25)) if cascade else None     # left or right, away from the wall
    for i in range(fronds + cascade):
        is_casc = i >= fronds
        if is_casc:
            a = casc_az + rng.gauss(0, 0.45)
        elif wall_y is not None and rng.random() < 0.6:
            # against a wall the crown spreads along it (light comes from the room, space is sideways)
            a = rng.choice((0.0, math.pi)) + rng.gauss(0, 0.45)
        else:
            a = TAU * i / max(fronds, 1) + rng.uniform(-0.4, 0.4)
        # fronds aimed at the wall get turned sideways (they would grow away from it)
        if wall_y is not None and math.sin(a) > 0.3:
            a = math.atan2(0.3 + rng.uniform(-0.5, 0.0), math.cos(a) if abs(math.cos(a)) > 0.2 else rng.choice((-1, 1)))
        outer = is_casc or rng.random() < hb["outer"]
        L = rng.uniform(*frond_len) * (1.15 if is_casc else (1.0 if outer else 0.9))
        sr = in_r * (rng.uniform(0.35, 0.8) if outer else rng.uniform(0.0, 0.45))
        base = np.array([math.cos(a) * sr, math.sin(a) * sr, crown_z])
        e0 = math.radians(rng.uniform(72, 88))
        if is_casc:
            turn, alpha = math.radians(rng.uniform(50, 80)), rng.uniform(9, 16)
        elif outer:
            turn = math.radians(rng.uniform(25, 60))
            alpha = rng.uniform(5, 11) * 1.15 if habit == "boston" else rng.uniform(3, 7)
        else:
            turn = math.radians(rng.uniform(0, 25))
            alpha = rng.uniform(1.0, 3.5) if habit == "upright" else rng.uniform(2.5, 6)
        nephrolepis_frond(acc, rng, base, a, L, e0, turn, alpha * droop, vessel, wall_y, rng.random(),
                          leaf_detail, twist=rng.uniform(-0.6, 0.6))
    for i in range(croziers):
        a = rng.uniform(0, TAU)
        crozier(acc, rng, np.array([math.cos(a) * in_r * 0.2, math.sin(a) * in_r * 0.2, crown_z]), a,
                rng.uniform(0.07, 0.12), rng.random(), leaf_detail)
    # maidenhair ----------------------------------------------------------------------------------------
    for i in range(maidenhair):
        a = rng.uniform(-math.pi * 0.95, -math.pi * 0.05) if wall_y is not None else rng.uniform(0, TAU)
        if habit == "boston" and rng.random() < 0.6:
            a = rng.uniform(-1.2, 0.3)                    # the light maidenhair clump sits right-front
        sr = in_r * rng.uniform(0.2, 0.75)
        adiantum_sprig(acc, rng, np.array([math.cos(a) * sr, math.sin(a) * sr, crown_z]), a,
                       rng.uniform(0.17, 0.27), math.radians(rng.uniform(55, 80)), rng.uniform(2, 6) * droop,
                       vessel, wall_y, rng.random(), leaf_detail)
    # string-of-pearls ----------------------------------------------------------------------------------
    pearl_strands(acc, rng, vessel, trailers, hb["pearl_len"], wall_y, seed)
    if moss:
        moss_topping(acc, rng, vessel, rim_z - 0.012, sprigs=moss_sprigs)
    acc.finish("fern.plant", root)
    return root


# ==========================================================================================================
# materials
# ==========================================================================================================
def _n(nt, kind, **kw):
    n = nt.nodes.new(kind)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def _L(nt, a, b):
    nt.links.new(a, b)


def _m(nt, op, a, b=0.0, c=None, clamp=False):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    n.use_clamp = clamp
    for i, v in enumerate((a, b, c)):
        if v is None:
            continue
        if isinstance(v, bpy.types.NodeSocket):
            nt.links.new(v, n.inputs[i])
        else:
            n.inputs[i].default_value = v
    return n.outputs[0]


def _mix(nt, fac, a, b, blend="MIX"):
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    n.blend_type = blend
    for sock, v in ((n.inputs[0], fac), (n.inputs[6], a), (n.inputs[7], b)):
        if isinstance(v, bpy.types.NodeSocket):
            nt.links.new(v, sock)
        else:
            sock.default_value = v if isinstance(v, (int, float)) else (tuple(v) + (1.0,))[:4]
    return n.outputs[2]


def _smooth(nt, x, e0, e1):
    n = nt.nodes.new("ShaderNodeMapRange")
    n.interpolation_type = "SMOOTHSTEP"
    nt.links.new(x, n.inputs["Value"])
    n.inputs["From Min"].default_value = e0
    n.inputs["From Max"].default_value = e1
    return n.outputs["Result"]


def _attr(nt, name):
    a = nt.nodes.new("ShaderNodeAttribute")
    a.attribute_type = "GEOMETRY"
    a.attribute_name = name
    return a.outputs["Fac"]


def _new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    return m, nt, out


def _mat_leaf(name="plant_real_leaf", dust=0.12):
    """Two-sided fern leaf.
    front: dark waxy green, cuticle gloss (rough 0.33, IOR 1.47), veins as faint grooves.
    back: paler, matte, raised veins and rows of brown sori (mature Nephrolepis pinnae only).
    translucency: yellow-green diffuse transmission (~30 %).
    dust: faint grey film on surfaces facing up, broken up by noise (decor shelf ~ weeks of dust).
    Reads UVMap (u base->tip, v across) and face attributes leaf_rand / leaf_t / leaf_kind."""
    m, nt, out = _new_mat(name)
    uvn = _n(nt, "ShaderNodeUVMap", uv_map="UVMap")
    sep = _n(nt, "ShaderNodeSeparateXYZ")
    _L(nt, uvn.outputs["UV"], sep.inputs[0])
    u, v = sep.outputs["X"], sep.outputs["Y"]
    r, t, k = _attr(nt, "leaf_rand"), _attr(nt, "leaf_t"), _attr(nt, "leaf_kind")
    geo = _n(nt, "ShaderNodeNewGeometry")
    back = geo.outputs["Backfacing"]
    is_maiden = _m(nt, "COMPARE", k, 1.0, 0.5)
    is_young = _m(nt, "COMPARE", k, 2.0, 0.5)
    is_fern = _m(nt, "COMPARE", k, 0.0, 0.5)
    # ---- veins (UV space). Nephrolepis: midrib + free veins forking toward the margin at ~55 deg.
    av = _m(nt, "ABSOLUTE", _m(nt, "SUBTRACT", v, 0.5))           # 0 midrib .. 0.5 margin
    midrib = _m(nt, "SUBTRACT", 1.0, _smooth(nt, av, 0.015, 0.06))
    vc = _m(nt, "MULTIPLY_ADD", av, -0.16, u)                     # free veins at ~55 deg to the midrib (W/L ~ 0.23)
    vf = _m(nt, "FRACT", _m(nt, "MULTIPLY", vc, 29.0))
    lat = _m(nt, "SUBTRACT", 1.0, _smooth(nt, _m(nt, "ABSOLUTE", _m(nt, "SUBTRACT", vf, 0.5)), 0.0, 0.12))
    lat = _m(nt, "MULTIPLY", lat, _smooth(nt, av, 0.03, 0.08))
    lat = _m(nt, "MULTIPLY", lat, _m(nt, "SUBTRACT", 1.0, _smooth(nt, av, 0.40, 0.48)))
    # maidenhair: dichotomous fan veins (radial, along u at constant v)
    fanv = _m(nt, "FRACT", _m(nt, "MULTIPLY", v, 16.0))
    fan = _m(nt, "SUBTRACT", 1.0, _smooth(nt, _m(nt, "ABSOLUTE", _m(nt, "SUBTRACT", fanv, 0.5)), 0.0, 0.14))
    fan = _m(nt, "MULTIPLY", fan, _smooth(nt, u, 0.1, 0.3))
    vein_f = _m(nt, "MAXIMUM", midrib, _m(nt, "MULTIPLY", lat, 0.3))
    vein = _m(nt, "ADD", _m(nt, "MULTIPLY", vein_f, _m(nt, "SUBTRACT", 1.0, is_maiden)),
              _m(nt, "MULTIPLY", fan, _m(nt, "MULTIPLY", is_maiden, 0.6)))
    # ---- sori (underside, two submarginal rows, between the veins), mature fern pinnae only
    sc = _m(nt, "MULTIPLY_ADD", av, -0.16, u)                     # one sorus per vein pair (~2.5 mm apart)
    cell = _m(nt, "SUBTRACT", _m(nt, "FRACT", _m(nt, "MULTIPLY", sc, 14.5)), 0.5)
    dy = _m(nt, "SUBTRACT", av, 0.31)
    cu = _m(nt, "MULTIPLY", cell, 0.45)                           # along-pinna distance in v units
    dist = _m(nt, "SQRT", _m(nt, "ADD", _m(nt, "MULTIPLY", cu, cu), _m(nt, "MULTIPLY", dy, dy)))
    sori = _m(nt, "SUBTRACT", 1.0, _smooth(nt, dist, 0.055, 0.075))
    sori = _m(nt, "MULTIPLY", sori, _m(nt, "MULTIPLY", _smooth(nt, u, 0.12, 0.2),
                                        _m(nt, "SUBTRACT", 1.0, _smooth(nt, u, 0.82, 0.9))))
    mature = _m(nt, "MULTIPLY", _smooth(nt, r, 0.25, 0.3), is_fern)
    sori = _m(nt, "MULTIPLY", sori, _m(nt, "MULTIPLY", mature, back))
    # ---- colour: per-frond variation, younger tips lighter, maidenhair lighter/yellower
    hsv_h = _m(nt, "ADD", _m(nt, "MULTIPLY_ADD", r, 0.035, 0.483), _m(nt, "MULTIPLY", t, -0.01))
    hsv_h = _m(nt, "ADD", hsv_h, _m(nt, "MULTIPLY", is_maiden, -0.03))
    hsv_v = _m(nt, "ADD", _m(nt, "MULTIPLY_ADD", r, 0.35, 0.62), _m(nt, "MULTIPLY", t, 0.22))
    hsv_v = _m(nt, "ADD", hsv_v, _m(nt, "ADD", _m(nt, "MULTIPLY", is_maiden, 0.55), _m(nt, "MULTIPLY", is_young, 0.5)))
    hsv_s = _m(nt, "MULTIPLY_ADD", r, 0.2, 1.02)
    front_c = (0.026, 0.078, 0.008, 1)        # Nephrolepis upper surface (linear)
    back_c = (0.050, 0.110, 0.024, 1)         # paler, matte underside
    base = _mix(nt, back, front_c, back_c)
    vein_col = _mix(nt, _m(nt, "MULTIPLY", vein, 0.5), base, (0.16, 0.24, 0.05, 1))
    hsv = _n(nt, "ShaderNodeHueSaturation")
    _L(nt, hsv_h, hsv.inputs["Hue"]); _L(nt, hsv_s, hsv.inputs["Saturation"]); _L(nt, hsv_v, hsv.inputs["Value"])
    _L(nt, vein_col, hsv.inputs["Color"])
    leafc = _mix(nt, sori, hsv.outputs["Color"], (0.075, 0.032, 0.011, 1))
    # ---- dust on up-facing front surfaces
    nz = _n(nt, "ShaderNodeSeparateXYZ")
    _L(nt, geo.outputs["True Normal"], nz.inputs[0])
    upf = _smooth(nt, nz.outputs["Z"], 0.35, 0.95)
    upf = _m(nt, "MULTIPLY", upf, _m(nt, "SUBTRACT", 1.0, back))
    tex = _n(nt, "ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = 180.0
    tex.inputs["Detail"].default_value = 6.0
    _L(nt, geo.outputs["Position"], tex.inputs["Vector"])
    speck = _smooth(nt, tex.outputs["Fac"], 0.42, 0.7)
    dustf = _m(nt, "MULTIPLY", _m(nt, "MULTIPLY", upf, speck), dust)
    col = _mix(nt, dustf, leafc, (0.38, 0.36, 0.32, 1))
    # ---- BSDF
    bsdf = _n(nt, "ShaderNodeBsdfPrincipled")
    _L(nt, col, bsdf.inputs["Base Color"])
    rough = _m(nt, "ADD", _m(nt, "MULTIPLY_ADD", back, 0.36, 0.34), _m(nt, "MULTIPLY", dustf, 3.0))
    _L(nt, _m(nt, "MINIMUM", rough, 0.9), bsdf.inputs["Roughness"])
    bsdf.inputs["IOR"].default_value = 1.47
    _L(nt, _m(nt, "MULTIPLY_ADD", back, -0.5, 1.0), bsdf.inputs["Specular IOR Level"])   # hairy, matte underside
    # vein relief: grooves on top, ridges below
    hgt = _m(nt, "MULTIPLY", vein, _m(nt, "MULTIPLY_ADD", back, 2.0, -1.0))
    hgt = _m(nt, "ADD", hgt, _m(nt, "MULTIPLY", sori, 1.5))
    bump = _n(nt, "ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.4
    bump.inputs["Distance"].default_value = 0.00025
    _L(nt, hgt, bump.inputs["Height"])
    _L(nt, bump.outputs["Normal"], bsdf.inputs["Normal"])
    tr = _n(nt, "ShaderNodeBsdfTranslucent")
    trc = _mix(nt, 0.55, hsv.outputs["Color"], (0.30, 0.42, 0.04, 1))
    _L(nt, trc, tr.inputs["Color"])
    _L(nt, bump.outputs["Normal"], tr.inputs["Normal"])
    mixs = _n(nt, "ShaderNodeMixShader")
    trf = _m(nt, "MULTIPLY", _m(nt, "MULTIPLY_ADD", is_maiden, 0.12, 0.28), _m(nt, "SUBTRACT", 1.0, sori))
    _L(nt, trf, mixs.inputs[0])
    _L(nt, bsdf.outputs[0], mixs.inputs[1])
    _L(nt, tr.outputs[0], mixs.inputs[2])
    _L(nt, mixs.outputs[0], out.inputs["Surface"])
    m.diffuse_color = (0.05, 0.12, 0.02, 1)
    return m


def _mat_stem(name="plant_real_stem"):
    """Rachis/stipes: green with brown chaffy scales near the base (fern), glossy black (maidenhair),
    purplish green (string-of-pearls), pale and scaly (croziers)."""
    m, nt, out = _new_mat(name)
    r, t, k = _attr(nt, "leaf_rand"), _attr(nt, "leaf_t"), _attr(nt, "leaf_kind")
    green = _mix(nt, _smooth(nt, t, 0.0, 0.25), (0.07, 0.045, 0.02, 1), (0.05, 0.11, 0.025, 1))
    is_m = _m(nt, "COMPARE", k, 1.0, 0.5)
    is_y = _m(nt, "COMPARE", k, 2.0, 0.5)
    is_p = _m(nt, "COMPARE", k, 4.0, 0.5)
    c = _mix(nt, is_m, green, (0.012, 0.008, 0.007, 1))
    c = _mix(nt, is_y, c, (0.16, 0.20, 0.07, 1))
    c = _mix(nt, is_p, c, (0.07, 0.075, 0.035, 1))
    b = _n(nt, "ShaderNodeBsdfPrincipled")
    _L(nt, c, b.inputs["Base Color"])
    _L(nt, _m(nt, "MULTIPLY_ADD", is_m, -0.25, 0.5), b.inputs["Roughness"])
    _L(nt, b.outputs[0], out.inputs["Surface"])
    return m


def _mat_pearl(name="plant_real_pearl"):
    """Curio rowleyanus pearl: water-filled green spheroid -> subsurface scattering, waxy coat, darker
    translucent epidermal window as a thin longitudinal stripe (UV u in 0.47..0.53)."""
    m, nt, out = _new_mat(name)
    uvn = _n(nt, "ShaderNodeUVMap", uv_map="UVMap")
    sep = _n(nt, "ShaderNodeSeparateXYZ")
    _L(nt, uvn.outputs["UV"], sep.inputs[0])
    u, v = sep.outputs["X"], sep.outputs["Y"]
    r = _attr(nt, "leaf_rand")
    win = _m(nt, "SUBTRACT", 1.0, _smooth(nt, _m(nt, "ABSOLUTE", _m(nt, "SUBTRACT", u, 0.5)), 0.015, 0.04))
    win = _m(nt, "MULTIPLY", win, _m(nt, "MULTIPLY", _smooth(nt, v, 0.25, 0.4),
                                      _m(nt, "SUBTRACT", 1.0, _smooth(nt, v, 0.85, 0.95))))
    c0 = _mix(nt, r, (0.085, 0.15, 0.065, 1), (0.11, 0.17, 0.085, 1))
    c = _mix(nt, _m(nt, "MULTIPLY", win, 0.7), c0, (0.03, 0.06, 0.035, 1))
    b = _n(nt, "ShaderNodeBsdfPrincipled")
    _L(nt, c, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.42
    b.inputs["Subsurface Weight"].default_value = 0.85
    b.inputs["Subsurface Radius"].default_value = (0.9, 1.0, 0.45)
    b.inputs["Subsurface Scale"].default_value = 0.0025
    b.inputs["Coat Weight"].default_value = 0.35
    b.inputs["Coat Roughness"].default_value = 0.25
    _L(nt, b.outputs[0], out.inputs["Surface"])
    m.diffuse_color = (0.1, 0.16, 0.08, 1)
    return m


def _mat_moss(name="plant_real_moss"):
    """Preserved sheet moss: mottled olive/yellow-green/brown, fibrous sheen, a little translucency."""
    m, nt, out = _new_mat(name)
    geo = _n(nt, "ShaderNodeNewGeometry")
    tex = _n(nt, "ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = 60.0
    tex.inputs["Detail"].default_value = 8.0
    _L(nt, geo.outputs["Position"], tex.inputs["Vector"])
    r = _attr(nt, "leaf_rand")
    f = _m(nt, "ADD", _m(nt, "MULTIPLY", tex.outputs["Fac"], 0.7), _m(nt, "MULTIPLY", r, 0.3))
    ramp = _n(nt, "ShaderNodeValToRGB")
    el = ramp.color_ramp.elements
    el[0].position, el[0].color = 0.3, (0.035, 0.03, 0.012, 1)
    el[1].position, el[1].color = 0.75, (0.11, 0.15, 0.03, 1)
    e = el.new(0.52)
    e.color = (0.06, 0.09, 0.018, 1)
    _L(nt, f, ramp.inputs[0])
    b = _n(nt, "ShaderNodeBsdfPrincipled")
    _L(nt, ramp.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.85
    b.inputs["Sheen Weight"].default_value = 0.6
    b.inputs["Sheen Roughness"].default_value = 0.4
    b.inputs["Sheen Tint"].default_value = (0.6, 0.7, 0.4, 1)
    tr = _n(nt, "ShaderNodeBsdfTranslucent")
    _L(nt, ramp.outputs[0], tr.inputs["Color"])
    ms = _n(nt, "ShaderNodeMixShader")
    ms.inputs[0].default_value = 0.15
    _L(nt, b.outputs[0], ms.inputs[1])
    _L(nt, tr.outputs[0], ms.inputs[2])
    _L(nt, ms.outputs[0], out.inputs["Surface"])
    return m


_MATS = {"plant_real_leaf": _mat_leaf, "plant_real_stem": _mat_stem, "plant_real_pearl": _mat_pearl,
         "plant_real_moss": _mat_moss}


def mat(name):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    if name in _MATS:
        return _MATS[name](name)
    return D.mat(name)


# ==========================================================================================================
# registration
# ==========================================================================================================
BUILDERS = {"potted_fern": potted_fern}
INFO = {"potted_fern": ("Mixed shelf planting in the white two-piece vase: Boston fern fronds solved as elastic "
                        "rods with veined, sori-bearing pinnae, maidenhair sprigs, rope-simulated string-of-pearls "
                        "and a sheet-moss topping; habit upright|boston, seed varies instances",
                        ["plant", "fern", "decor", "foliage"])}


def install():
    """decor.install() (P5 v2 decor) then route assets.build('potted_fern') through plants_real."""
    D.install()
    A.BUILDERS.update(BUILDERS)
    A.INFO.update(INFO)
    for key in [kk for kk in A._CACHE if kk[0] in BUILDERS]:
        del A._CACHE[key]
    return A
