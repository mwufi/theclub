"""M12 leather-club-chairs: the leather lounge seating of the SFO Club main room.

    import sys; sys.path.insert(0, "/mnt/project-files/sfo_club/lib")              # library (materials.py)
    sys.path.insert(0, "/mnt/project-files/sfo_club_main/contrib/M12-leather-club-chairs")
    import main_leather_club_chairs as M12

    M12.club_chair(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0)           # taupe, sled base
    M12.club_chair(location=(1, 0, 0), seed=3, color="camel", base="legs")
    M12.club_chair_row(location=(0, 2, 0), rotation_z=0.0, n=5, back_to_back=True, seed=7)  # the rows of 4987/4989
    M12.tub_chair(location=(3, 0, 0), rotation_z=0.4, seed=2)                             # the mural tub chairs (4996)

Conventions (same as the work-room library): metres, Z up, front faces -Y, origin = bottom centre of the footprint
on the floor. Every builder returns a root Empty; the parts are its children with identity transforms, so the
object-space leather grain is at real scale. Builders take (location, rotation_z, collection, seed, **params).

How the upholstery is made (real geometry, not bump):
* Every upholstered part is a "puff": a closed boxed cushion built on a (profile x outline) grid. The outline is a
  rounded rectangle (per-corner radii) resampled by curvature; the cross-section is a flat face with a pillow crown
  ("flat top, rounded shoulder": crown * (1 - k^p)), an elliptic edge roll, and a bulging boxing strip.
* Welt piping is a real tube following the seam row of the grid, offset along the surface normal; the hide is
  pulled into a shallow groove on both sides of the welt, so the cord stands proud.
* Compression wrinkles fan out from the cushion corners and the occupied seat dent; they are geometry, and they
  also write a `crease` point attribute. A `wear` attribute marks welts, arm fronts and top rolls.
* The tub chair shell is a swept closed profile around a 250-degree arc, with capsule end caps, vertical panel
  seams pressed in as grooves with twin topstitch rows (stitches drawn in the shader from `seam_d`/`seam_s`).
* Leather shader (one material per colour): two scales of pebble grain + pores (bump), low-frequency mottling,
  crease darkening, edge darkening / burnish where `wear` is high, satin topcoat (Principled coat), and a little
  subsurface. Colours: taupe (4987), camel (4989), cream (4992), tan (4996), or any hex string.
"""
import math
import random

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

TAU = math.tau

COLORS = {            # sRGB hex of the hide itself (the photos are under ~3000 K light, so these are cooler)
    "taupe": "998b7c",
    "camel": "a88460",
    "cream": "cdbda6",
    "tan":   "8c6c5a",
    "cognac": "8f5a37",
}


# ======================================================================================================
# geometry helpers
# ======================================================================================================
def _rrect(a, b, radii, n, curv_weight=0.06):
    """Rounded rectangle a (along u) x b (along v), centred. radii = (r_pp, r_mp, r_mm, r_pm) for the corners
    (+u+v), (-u+v), (-u-v), (+u-v). Returns pts (n,2), outward normals (n,2), corner distance (n,) = signed arc
    distance to the nearest corner mid-point. Points are spread by arc length with extra density in the corners
    (weight 1 + curv_weight * curvature), CCW from the +u side middle."""
    rs = [max(1e-4, min(r, a / 2 - 1e-5, b / 2 - 1e-5)) for r in radii]
    cs = [(a / 2 - rs[0], b / 2 - rs[0]), (-a / 2 + rs[1], b / 2 - rs[1]),
          (-a / 2 + rs[2], -b / 2 + rs[2]), (a / 2 - rs[3], -b / 2 + rs[3])]
    start_ang = [0.0, 0.5 * math.pi, math.pi, 1.5 * math.pi]
    dense = []
    curv = []
    cmid = []
    # straight segment (+u side) from (a/2, 0) up to corner 0, then corners and sides CCW
    def seg(p, q, m=60):
        for t in np.linspace(0, 1, m, endpoint=False):
            dense.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)); curv.append(0.0)
    seg((a / 2, 0.0), (a / 2, b / 2 - rs[0]))
    for i in range(4):
        cx, cy = cs[i]
        for t in np.linspace(0, 1, 60, endpoint=False):
            ang = start_ang[i] + t * 0.5 * math.pi
            dense.append((cx + rs[i] * math.cos(ang), cy + rs[i] * math.sin(ang))); curv.append(1.0 / rs[i])
        cmid.append((cx + rs[i] * math.cos(start_ang[i] + math.pi / 4), cy + rs[i] * math.sin(start_ang[i] + math.pi / 4)))
        ang_end = start_ang[i] + 0.5 * math.pi
        p = (cx + rs[i] * math.cos(ang_end), cy + rs[i] * math.sin(ang_end))
        nxt = cs[(i + 1) % 4]
        na = start_ang[(i + 1) % 4]
        q = (nxt[0] + rs[(i + 1) % 4] * math.cos(na), nxt[1] + rs[(i + 1) % 4] * math.sin(na))
        if i == 3:
            q = (a / 2, 0.0)
        seg(p, q)
    D = np.array(dense)
    C = np.array(curv)
    seglen = np.linalg.norm(np.roll(D, -1, 0) - D, axis=1)
    w = seglen * (1.0 + curv_weight * np.minimum(C, 400.0))
    acc = np.concatenate([[0], np.cumsum(w)])
    tgt = np.linspace(0, acc[-1], n, endpoint=False)
    Dc = np.vstack([D, D[:1]])
    pts = np.stack([np.interp(tgt, acc, Dc[:, 0]), np.interp(tgt, acc, Dc[:, 1])], 1)
    tan = np.roll(pts, -1, 0) - np.roll(pts, 1, 0)
    tan /= np.linalg.norm(tan, axis=1)[:, None]
    nrm = np.stack([tan[:, 1], -tan[:, 0]], 1)
    # true arc length along the outline for every sample, and the signed distance to the nearest corner mid
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.vstack([pts, pts[:1]]), axis=0), axis=1))])
    Ltot = L[-1]
    s = L[:-1]
    cm = np.array(cmid)
    cm_s = np.array([s[np.argmin(np.linalg.norm(pts - c, axis=1))] for c in cm])
    d = s[:, None] - cm_s[None, :]
    d = (d + Ltot / 2) % Ltot - Ltot / 2
    k = np.argmin(np.abs(d), axis=1)
    cdist = d[np.arange(n), k]
    return pts, nrm, cdist, k


def _value_noise2(x, y, seed, scale, octaves=3):
    """Smooth 2-D value noise in [-1, 1] (numpy, vectorised)."""
    rng = np.random.RandomState(seed)
    out = np.zeros_like(x, dtype=float)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        g = rng.uniform(-1, 1, (64, 64))
        fx = (x * scale * 2 ** o) % 63.0
        fy = (y * scale * 2 ** o) % 63.0
        ix, iy = np.floor(fx).astype(int), np.floor(fy).astype(int)
        tx, ty = fx - ix, fy - iy
        tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
        v = (g[ix, iy] * (1 - tx) * (1 - ty) + g[ix + 1, iy] * tx * (1 - ty) +
             g[ix, iy + 1] * (1 - tx) * ty + g[ix + 1, iy + 1] * tx * ty)
        out += amp * v
        tot += amp
        amp *= 0.5
    return out / tot


def _grid_normals(P, cyclic_cols=True):
    dc = np.roll(P, -1, 1) - np.roll(P, 1, 1)
    dr = np.zeros_like(P)
    dr[1:-1] = P[2:] - P[:-2]
    dr[0] = P[1] - P[0]
    dr[-1] = P[-1] - P[-2]
    N = np.cross(dc, dr)
    ln = np.linalg.norm(N, axis=2, keepdims=True)
    return N / np.maximum(ln, 1e-12)


def _grid_mesh(name, P, attrs=None, pole_first=False, pole_last=False, cyclic_cols=True, mat=None):
    """Quad mesh from a grid P[rows, cols, 3]; cols cyclic. Pole rows (all points equal) become one vertex.
    attrs: dict name -> array[rows, cols] of point floats."""
    R, C = P.shape[:2]
    rows = list(range(R))
    vid = np.full((R, C), -1, dtype=np.int64)
    verts = []
    vals = {k: [] for k in (attrs or {})}
    for r in rows:
        if (r == 0 and pole_first) or (r == R - 1 and pole_last):
            vid[r, :] = len(verts)
            verts.append(P[r].mean(0))
            for k in vals:
                vals[k].append(float(attrs[k][r].mean()))
        else:
            vid[r, :] = np.arange(len(verts), len(verts) + C)
            verts.extend(P[r])
            for k in vals:
                vals[k].extend(attrs[k][r].tolist())
    faces = []
    cmax = C if cyclic_cols else C - 1
    for r in range(R - 1):
        for c in range(cmax):
            c2 = (c + 1) % C
            q = [vid[r, c], vid[r, c2], vid[r + 1, c2], vid[r + 1, c]]
            uq = []
            for v in q:
                if v not in uq:
                    uq.append(int(v))
            if len(uq) >= 3:
                faces.append(uq)
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    for k, arr in vals.items():
        at = me.attributes.new(k, "FLOAT", "POINT")
        at.data.foreach_set("value", np.asarray(arr, dtype=np.float32))
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if mat is not None:
        me.materials.append(mat)
    me.validate()
    return me


def _tube_mesh(name, path, radius, seg=10, closed=True, mat=None, wear=1.0, square=None, nvec=None):
    """Tube (or bevelled bar when square=(w, h)) along a polyline, parallel-transport frames."""
    path = np.asarray(path, dtype=float)
    n = len(path)
    if closed:
        T = np.roll(path, -1, 0) - np.roll(path, 1, 0)
    else:
        T = np.gradient(path, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-12)
    ref = np.array([0, 0, 1.0]) if abs(T[0][2]) < 0.9 else np.array([1.0, 0, 0])
    Nv = np.cross(T[0], ref) if nvec is None else np.asarray(nvec, dtype=float)
    Nv = Nv / np.linalg.norm(Nv)
    frames = []
    for i in range(n):
        t = T[i]
        Nv = Nv - t * np.dot(Nv, t)
        Nv /= np.linalg.norm(Nv)
        frames.append((Nv.copy(), np.cross(t, Nv)))
    if square is None:
        ang = np.linspace(0, TAU, seg, endpoint=False)
        prof = np.stack([np.cos(ang) * radius, np.sin(ang) * radius], 1)
    else:
        w, h = square
        bev = min(w, h) * 0.22
        pp, _, _, _ = _rrect(w, h, (bev,) * 4, seg, curv_weight=0.002)
        prof = pp
    P = np.zeros((n, len(prof), 3))
    for i in range(n):
        Nv, Bv = frames[i]
        P[i] = path[i] + prof[:, :1] * Nv + prof[:, 1:2] * Bv
    if closed:
        P = np.vstack([P, P[:1]])
    me = _grid_mesh(name, P, attrs={"wear": np.full(P.shape[:2], wear), "crease": np.zeros(P.shape[:2])}, mat=mat)
    if not closed:
        bm = bmesh.new(); bm.from_mesh(me)
        bmesh.ops.holes_fill(bm, edges=bm.edges, sides=0)
        bm.to_mesh(me); bm.free()
    return me


# ======================================================================================================
# the puff: one boxed, welted, crowned cushion
# ======================================================================================================
def puff(a, b, h, radii=(0.03,) * 4, r=0.03, rv_top=None, rv_bot=None, crown_top=0.008, crown_bot=0.002,
         crown_p=3.0, bulge=0.006, pipe_top=True, pipe_bot=True, pipe_r=0.0042, groove=0.0016,
         wrinkle=0.0, wrinkle_corners=(0, 1, 2, 3), dent=0.0, dent_at=(0.0, 0.0), dent_sigma=0.12,
         lumps=0.0012, seed=0, wear_corners=(), res=1.0):
    """Closed boxed cushion, local frame: outline in (u, v) = a x b, thickness h along w, centred at 0.
    Returns (P grid [rows, cols, 3], attrs dict, pipe rows list, pole flags)."""
    rv_top = r if rv_top is None else rv_top
    rv_bot = r if rv_bot is None else rv_bot
    nc = int(max(96, (a + b) * 2 / 0.006 * res))
    nc = min(nc, 520)
    rr = [max(rc - r, 0.004) for rc in radii]
    O, N, cdist, cidx = _rrect(a - 2 * r, b - 2 * r, rr, nc)
    nf = max(14, int(22 * res))
    ne = max(14, int(22 * res))
    ns = max(6, int(h / 0.006 * res))
    rows = []    # each: (kind, param)
    for i in range(nf):
        rows.append(("ft", i / nf))
    for i in range(ne):
        rows.append(("et", (i + 1) / ne * 0.5 * math.pi))
    for i in range(ns):
        rows.append(("s", (i + 1) / (ns + 1)))
    for i in range(ne):
        rows.append(("eb", 0.5 * math.pi - i / ne * 0.5 * math.pi))
    for i in range(nf + 1):
        rows.append(("fb", 1.0 - i / nf))
    R = len(rows)
    P = np.zeros((R, nc, 3))
    wear = np.zeros((R, nc))
    crease = np.zeros((R, nc))
    th_p = 0.5 * math.pi * 0.5
    rng = np.random.RandomState(seed)
    cfac = np.zeros(nc)                        # 1 near one of the wrinkling corners
    for ci in wrinkle_corners:
        cfac = np.maximum(cfac, (cidx == ci) * np.exp(-np.abs(cdist) / 0.07))
    wcorner = np.zeros(nc)
    for ci in wear_corners:
        wcorner = np.maximum(wcorner, (cidx == ci) * np.exp(-np.abs(cdist) / 0.05))
    lam = 0.022 + 0.006 * rng.rand(4)          # wrinkle wavelength per corner
    phase = rng.rand(4) * TAU
    wav = np.sin(TAU * np.abs(cdist) / lam[cidx] + phase[cidx])
    pipe_rows = []
    for ri, (kind, t) in enumerate(rows):
        if kind in ("ft", "fb"):
            k = t
            sgn = 1 if kind == "ft" else -1
            cr = crown_top if sgn > 0 else crown_bot
            xy = O * k
            z = sgn * (h / 2 + cr * (1 - k ** crown_p))
            P[ri, :, :2] = xy
            P[ri, :, 2] = z
            if sgn > 0:
                if dent:
                    dd = dent * np.exp(-((xy[:, 0] - dent_at[0]) ** 2 + (xy[:, 1] - dent_at[1]) ** 2) / dent_sigma ** 2)
                    P[ri, :, 2] -= dd
                # corner wrinkles reach ~7 cm into the face
                edge = np.clip((k - 0.72) / 0.28, 0, 1)
                wa = wrinkle * cfac * edge * (0.5 + 0.5 * k)
                P[ri, :, 2] -= wa * (0.5 + 0.5 * wav)
                crease[ri] = np.clip(cfac * edge * 1.6 * (wrinkle > 0), 0, 1)
                wear[ri] = 0.25 * wcorner * edge
        elif kind in ("et", "eb"):
            th = t
            sgn = 1 if kind == "et" else -1
            rv = rv_top if sgn > 0 else rv_bot
            gr = groove * np.exp(-((th - th_p) / 0.22) ** 2)
            rad = r * math.sin(th) - gr * math.sin(th)
            zz = (h / 2 - rv + (rv - gr) * math.cos(th))
            P[ri, :, :2] = O + N * rad
            P[ri, :, 2] = sgn * zz
            pw = math.exp(-((th - th_p) / 0.5) ** 2)
            wear[ri] = np.clip(pw * (0.55 + 0.45 * wcorner) + 0.35 * wcorner, 0, 1)
            if sgn > 0 and wrinkle:
                fade = math.sin(th) ** 0.5
                wa = wrinkle * 0.8 * cfac * (1 - 0.6 * fade)
                P[ri, :, :2] -= N * (wa * (0.5 + 0.5 * wav))[:, None] * 0.6
                crease[ri] = np.clip(cfac * 1.3 * (wrinkle > 0), 0, 1)
        else:
            s = t
            z = (h / 2 - rv_top) * (1 - s) + (-h / 2 + rv_bot) * s
            bl = bulge * 4 * s * (1 - s)
            P[ri, :, :2] = O + N * (r + bl)
            P[ri, :, 2] = z
            if wrinkle:
                top = np.clip(1 - s * 2.2, 0, 1)
                wa = wrinkle * 0.6 * cfac * top
                P[ri, :, :2] -= N * (wa * (0.5 + 0.5 * wav))[:, None]
                crease[ri] = np.clip(cfac * top * 1.2, 0, 1)
            wear[ri] = 0.3 * wcorner * (1 - s)
    for kind_, on in (("et", pipe_top), ("eb", pipe_bot)):
        if on:
            cand = [(abs(t_ - th_p), ri_) for ri_, (k_, t_) in enumerate(rows) if k_ == kind_]
            pipe_rows.append(min(cand)[1])
    # gentle low-frequency lumps everywhere (filling is never perfectly even)
    if lumps:
        Nn = _grid_normals(P)
        nz = _value_noise2(P[..., 0] + P[..., 2] * 0.7 + 3.1, P[..., 1] - P[..., 2] * 0.4 + 1.7, seed + 11, 6.0)
        P += Nn * (lumps * nz)[..., None]
    return P, {"wear": wear, "crease": crease}, pipe_rows


def _xform(P, M):
    M = np.asarray(M)
    sh = P.shape
    Q = P.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    return Q.reshape(sh)


def _add_puff(root, name, M, mat, coll, pipe_mat=None, pipe_r=0.0042, **kw):
    P, attrs, pipe_rows = puff(pipe_r=pipe_r, **kw)
    Nn = _grid_normals(P)
    # orientation: grid normals should point outwards -> compare with centroid
    if np.mean(np.sum(Nn[len(P) // 3] * (P[len(P) // 3] - P.reshape(-1, 3).mean(0)), axis=1)) < 0:
        Nn = -Nn
    Pw = _xform(P, M)
    me = _grid_mesh(name, Pw, attrs, pole_first=True, pole_last=True, mat=mat)
    _fix_normals(me)
    ob = _link(bpy.data.objects.new(name, me), root, coll)
    for i, ri in enumerate(pipe_rows):
        path = P[ri] + Nn[ri] * pipe_r * 0.62
        pm = _tube_mesh(name + "_welt%d" % i, _xform(path, M), pipe_r, seg=10, mat=pipe_mat or mat)
        _link(bpy.data.objects.new(name + "_welt%d" % i, pm), root, coll)
    return ob


def _fix_normals(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()


def _link(ob, root, coll):
    coll.objects.link(ob)
    ob.parent = root
    return ob


def _mat_uvw_to(origin, eu, ev, ew):
    """Matrix taking local (u, v, w) to chair space with axis vectors eu, ev, ew."""
    M = np.eye(4)
    M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = eu, ev, ew, origin
    return M


def _rot_x(ang):
    c, s = math.cos(ang), math.sin(ang)
    return np.array([[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1.0]])


def _tr(x, y, z):
    M = np.eye(4); M[:3, 3] = (x, y, z); return M


# ======================================================================================================
# materials
# ======================================================================================================
class _T:
    def __init__(self, mat):
        self.nt = mat.node_tree
        self.N = self.nt.nodes
        self.L = self.nt.links

    def node(self, typ, **props):
        n = self.N.new(typ)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def link(self, a, b):
        self.L.new(a, b)

    def _in(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.L.new(v, sock)
        else:
            sock.default_value = v

    def math(self, op, a, b=0.0, c=None, clamp=False):
        n = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        self._in(n.inputs[0], a); self._in(n.inputs[1], b)
        if c is not None:
            self._in(n.inputs[2], c)
        return n.outputs[0]

    def add(self, a, b): return self.math("ADD", a, b)
    def sub(self, a, b): return self.math("SUBTRACT", a, b)
    def mul(self, a, b): return self.math("MULTIPLY", a, b)
    def mad(self, a, b, c): return self.math("MULTIPLY_ADD", a, b, c)
    def clamp(self, a): return self.math("ADD", a, 0.0, clamp=True)

    def smooth(self, x, lo, hi):
        n = self.node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        self._in(n.inputs["Value"], x)
        n.inputs["From Min"].default_value = lo
        n.inputs["From Max"].default_value = hi
        return n.outputs["Result"]

    def attr(self, name):
        n = self.node("ShaderNodeAttribute", attribute_name=name)
        return n.outputs["Fac"]

    def voronoi(self, vec, scale, feature="F1", rand=1.0):
        n = self.node("ShaderNodeTexVoronoi", feature=feature)
        self._in(n.inputs["Vector"], vec)
        n.inputs["Scale"].default_value = scale
        n.inputs["Randomness"].default_value = rand
        return n

    def noise(self, vec, scale, detail=2.0, rough=0.5, dim="3D"):
        n = self.node("ShaderNodeTexNoise", noise_dimensions=dim)
        self._in(n.inputs["Vector"], vec)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        return n.outputs["Fac"]

    def mixc(self, fac, a, b):
        n = self.node("ShaderNodeMix", data_type="RGBA", blend_type="MIX")
        self._in(n.inputs["Factor"], fac)
        self._in(n.inputs[6], a); self._in(n.inputs[7], b)
        return n.outputs[2]

    def mulc(self, col, fac):
        n = self.node("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        n.inputs["Factor"].default_value = 1.0
        self._in(n.inputs[6], col)
        c = self.node("ShaderNodeCombineColor")
        for i in range(3):
            self._in(c.inputs[i], fac)
        self.L.new(c.outputs[0], n.inputs[7])
        return n.outputs[2]

    def bump(self, h, dist, strength=1.0, normal=None):
        n = self.node("ShaderNodeBump")
        self._in(n.inputs["Height"], h)
        n.inputs["Distance"].default_value = dist
        n.inputs["Strength"].default_value = strength
        if normal is not None:
            self.L.new(normal, n.inputs["Normal"])
        return n.outputs["Normal"]


def srgb(hexstr):
    h = hexstr.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(((x / 12.92) if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c) + (1.0,)


def leather(color="taupe", name=None):
    """Semi-aniline pebble-grain leather with satin topcoat. color: key of COLORS or a hex string.
    Reads point attributes wear (edge darkening / burnish) and crease (compression wrinkles), and seam_d / seam_s
    (signed distance across / along a panel seam, metres) for twin topstitch rows."""
    hexc = COLORS.get(color, color)
    name = name or "m12_leather_" + (color if color in COLORS else hexc)
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = _T(m)
    for n in list(t.N):
        t.N.remove(n)
    out = t.node("ShaderNodeOutputMaterial")
    b = t.node("ShaderNodeBsdfPrincipled")
    t.link(b.outputs[0], out.inputs[0])
    vec = t.node("ShaderNodeTexCoord").outputs["Object"]
    base = srgb(hexc)
    # grain: 1.3 mm pebbles + 3.5 mm tumbled pebbles (stretched a little: hides grow along the backbone) + pores
    g1 = t.voronoi(vec, 760.0, "DISTANCE_TO_EDGE").outputs["Distance"]
    sv = t.node("ShaderNodeVectorMath", operation="MULTIPLY")
    t.link(vec, sv.inputs[0]); sv.inputs[1].default_value = (1.0, 1.3, 0.85)
    g2 = t.voronoi(sv.outputs[0], 290.0, "DISTANCE_TO_EDGE").outputs["Distance"]
    peb1 = t.smooth(g1, 0.0, 0.17)
    peb2 = t.smooth(g2, 0.0, 0.12)
    pore = t.voronoi(vec, 2100.0, "F1").outputs["Distance"]
    pores = t.sub(1.0, t.smooth(pore, 0.05, 0.17))
    mott = t.noise(vec, 9.0, detail=4.0, rough=0.55)          # hide mottling (dye uptake)
    mott2 = t.noise(vec, 60.0, detail=2.0)
    wear_a = t.attr("wear")
    crease_a = t.attr("crease")
    # crease lines: sharp ridged noise, gated by the crease attribute
    cn = t.noise(vec, 70.0, detail=2.0, rough=0.5)
    ridge = t.clamp(t.sub(1.0, t.math("ABSOLUTE", t.mul(t.sub(cn, 0.5), 14.0))))
    crease = t.mul(t.mul(ridge, ridge), t.smooth(crease_a, 0.05, 0.9))
    # topstitch rows +-6 mm either side of a panel seam, 4.5 mm stitch pitch
    sd = t.attr("seam_d")
    ss = t.attr("seam_s")
    rowd = t.math("ABSOLUTE", t.sub(t.math("ABSOLUTE", sd), 0.006))
    row = t.clamp(t.sub(1.0, t.math("DIVIDE", t.sub(rowd, 0.00035), 0.0003)))
    ph = t.math("FRACT", t.math("DIVIDE", t.add(ss, t.mul(sd, 0.25)), 0.0045))
    dash = t.mul(t.smooth(ph, 0.1, 0.22), t.sub(1.0, t.smooth(ph, 0.70, 0.86)))
    stitch = t.mul(row, dash)
    hole = t.mul(row, t.sub(1.0, dash))
    flat = t.sub(1.0, t.mul(wear_a, 0.7))
    hgt = t.mad(peb1, 0.5, t.mul(peb2, 0.5))
    hgt = t.mul(hgt, flat)
    hgt = t.sub(hgt, t.mul(pores, 0.55))
    hgt = t.add(hgt, t.mul(mott2, 0.2))
    hgt = t.sub(hgt, t.mul(crease, 1.0))
    hgt = t.add(hgt, t.mul(stitch, 2.0))
    hgt = t.sub(hgt, t.mul(hole, 0.9))
    nrm = t.bump(hgt, 0.00022, 1.0)
    # colour
    v = t.mad(peb1, 0.10, 0.90)                           # pebble valleys hold a touch more dye
    v = t.mul(v, t.mad(mott, 0.16, 0.92))
    v = t.mul(v, t.sub(1.0, t.mul(crease, 0.10)))
    v = t.mul(v, t.sub(1.0, t.mul(t.smooth(wear_a, 0.1, 1.0), 0.42)))   # edge darkening on welts/edges
    col = t.mulc(base, v)
    thread = tuple(c * 0.75 for c in base[:3]) + (1.0,)
    col = t.mixc(stitch, col, thread)
    col = t.mixc(t.mul(hole, 0.6), col, (0.02, 0.018, 0.016, 1))
    rough = t.add(0.40, t.mul(t.sub(1.0, peb1), 0.14))
    rough = t.add(rough, t.mul(pores, 0.08))
    rough = t.sub(rough, t.mul(t.smooth(wear_a, 0.2, 1.0), 0.16))     # burnished edges shine
    rough = t.add(rough, t.mul(crease, 0.05))
    for k, val in (("Base Color", col), ("Roughness", rough), ("Normal", nrm)):
        t._in(b.inputs[k], val)
    b.inputs["Specular IOR Level"].default_value = 0.5
    b.inputs["Coat Weight"].default_value = 0.35
    t._in(b.inputs["Coat Roughness"], t.add(0.24, t.mul(mott2, 0.12)))
    t._in(b.inputs["Coat Normal"], t.bump(t.mul(hgt, 0.5), 0.00022, 1.0))
    b.inputs["Sheen Weight"].default_value = 0.06
    b.inputs["Sheen Roughness"].default_value = 0.4
    b.inputs["Subsurface Weight"].default_value = 0.04
    b.inputs["Subsurface Scale"].default_value = 0.0015
    b.inputs["Subsurface Radius"].default_value = (1.0, 0.45, 0.25)
    m.diffuse_color = base
    return m


def _metal_mat(kind):
    if kind in ("black", "metal_black"):
        try:
            import materials as LM
            return LM.get("metal_black")
        except Exception:
            pass
    name = "m12_metal_" + kind
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    col, met, rough = {"black": ("141414", 0.0, 0.42), "bronze": ("4a3422", 1.0, 0.34),
                       "espresso": ("2a1c14", 0.0, 0.5)}.get(kind, ("141414", 0.0, 0.42))
    b.inputs["Base Color"].default_value = srgb(col)
    b.inputs["Metallic"].default_value = met
    b.inputs["Roughness"].default_value = rough
    if kind == "black":
        b.inputs["Coat Weight"].default_value = 0.3
        b.inputs["Coat Roughness"].default_value = 0.35
    m.diffuse_color = srgb(col)
    return m


def _cloth_mat():
    name = "m12_dustcover"
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = srgb("121212")
    b.inputs["Roughness"].default_value = 0.9
    return m


# ======================================================================================================
# club chair
# ======================================================================================================
def _root(name, location, rotation_z, collection):
    coll = collection or bpy.context.scene.collection
    root = bpy.data.objects.new(name, None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.2
    coll.objects.link(root)
    root.location = location
    root.rotation_euler = (0, 0, rotation_z)
    return root, coll


def club_chair(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, color="taupe", base="sled",
               width=0.86, depth=0.86, arm_t=0.155, arm_h=0.62, back_h=0.70, leg_h=0.115, seat_h=0.46,
               deck_h=0.335, back_t=0.17, back_cushion_t=0.15, back_tilt_deg=11.0, occupied=None, wear=None,
               base_finish="black", res=1.0, name="club_chair"):
    """Square-track-arm leather club chair (IMG_4987 / 4989 / 4992).

    color: taupe (4987 rows), camel (4989), cream (4992), tan, cognac or hex.  base: "sled" (flat-bar steel loop
    under each arm, on glides) or "legs" (four short tapered legs). seed varies the seat dent, back slump, wrinkles,
    filling lumps and wear. occupied (0..1) and wear (0..1) override the seeded amounts.
    Approx. 230k tris at res=1 (res=0.6 for crowds: ~95k)."""
    rng = random.Random(seed * 7919 + 13)
    occ = rng.uniform(0.2, 1.0) if occupied is None else occupied
    wr = rng.uniform(0.25, 0.8) if wear is None else wear
    root, coll = _root(name, location, rotation_z, collection)
    lm = leather(color)
    W, D = width, depth
    z0 = leg_h
    Wi = W - 2 * arm_t
    yb = D / 2 - back_t                               # front face of the back frame
    # --- arms: outline in (y, z), thickness along x. square track: tight top corners, crisp front
    for side in (-1, 1):
        xc = side * (W / 2 - arm_t / 2)
        M = _mat_uvw_to((xc, 0.0, (z0 + arm_h) / 2), (0, 1, 0), (0, 0, 1), (side, 0, 0))
        # radii order (+u+v)=back-top, (-u+v)=front-top, (-u-v)=front-bottom, (+u-v)=back-bottom
        _add_puff(root, "%s_arm%s" % (name, "R" if side > 0 else "L"), M, lm, coll,
                  a=D, b=arm_h - z0, h=arm_t, radii=(0.05, 0.04, 0.012, 0.012), r=0.024, rv_top=0.024,
                  rv_bot=0.024, crown_top=0.0035, crown_bot=0.0035, crown_p=2.2, bulge=0.004,
                  wrinkle=0.0, lumps=0.0007 + 0.0006 * wr, seed=seed * 3 + side + 5,
                  wear_corners=(1,), res=res, pipe_r=0.0040)
    # --- back frame: outline (x, z) width Wi + tuck under arms, thickness along y; rounded top
    M = _mat_uvw_to((0.0, D / 2 - back_t / 2, (z0 + back_h) / 2), (1, 0, 0), (0, 0, 1), (0, 1, 0))
    _add_puff(root, name + "_back", M, lm, coll, a=Wi + 0.02, b=back_h - z0, h=back_t,
              radii=(0.06, 0.06, 0.01, 0.01), r=0.03, crown_top=0.004, crown_bot=0.004, crown_p=2.2,
              bulge=0.004, lumps=0.0008, seed=seed * 3 + 1, res=res * 0.8, pipe_r=0.0040)
    # --- deck: outline (x, y), height along z, front boxing visible below the cushion
    dd = yb - (-D / 2) + 0.01
    M = _tr(0.0, -D / 2 + dd / 2, (z0 + deck_h) / 2)
    _add_puff(root, name + "_deck", M, lm, coll, a=Wi - 0.002, b=dd, h=deck_h - z0,
              radii=(0.01, 0.01, 0.018, 0.018), r=0.018, crown_top=0.0, crown_bot=0.0, bulge=0.003,
              pipe_bot=False, lumps=0.0005, seed=seed * 3 + 2, res=res * 0.6, pipe_r=0.0038)
    # --- loose seat cushion
    ch = seat_h - deck_h
    sd = yb - back_cushion_t * 0.85 - (-D / 2) + 0.012
    dent_y = sd * (0.12 + 0.1 * rng.random())
    M = _tr(0.0, -D / 2 - 0.012 + sd / 2, deck_h + ch / 2 - 0.004)
    _add_puff(root, name + "_seat", M, lm, coll, a=Wi - 0.004, b=sd, h=ch,
              radii=(0.045, 0.045, 0.05, 0.05), r=0.028, rv_top=0.032, rv_bot=0.02, crown_top=0.014,
              crown_bot=0.003, crown_p=3.2, bulge=0.009, wrinkle=0.003 + 0.004 * occ,
              wrinkle_corners=(1, 0, 2, 3), dent=0.006 + 0.016 * occ, dent_at=(rng.uniform(-0.04, 0.04), dent_y),
              dent_sigma=0.13, lumps=0.0018, seed=seed * 3 + 3, wear_corners=(2, 3), res=res, pipe_r=0.0042)
    # --- loose back cushion: stands on the deck behind the seat cushion, leaning back
    bh = back_h + 0.06 - deck_h
    tilt = math.radians(back_tilt_deg + rng.uniform(-1.5, 2.5) * occ)
    yc = yb - back_cushion_t / 2 + 0.01
    M = _tr(0.0, yc, deck_h) @ _rot_x(-tilt) @ _tr(0, 0, bh / 2) @ \
        _mat_uvw_to((0, 0, 0), (1, 0, 0), (0, 0, 1), (0, -1, 0))
    _add_puff(root, name + "_backcushion", M, lm, coll, a=Wi - 0.006, b=bh, h=back_cushion_t,
              radii=(0.06, 0.06, 0.04, 0.04), r=0.032, rv_top=0.04, rv_bot=0.03, crown_top=0.018,
              crown_bot=0.006, crown_p=2.6, bulge=0.012, wrinkle=0.0015 + 0.0015 * occ, wrinkle_corners=(2, 3),
              dent=0.004 + 0.008 * occ, dent_at=(0.0, -bh * 0.18), dent_sigma=0.16, lumps=0.002,
              seed=seed * 3 + 4, wear_corners=(0, 1), res=res, pipe_r=0.0042)
    # --- dust cover under the body
    me = bpy.data.meshes.new(name + "_dust")
    i = 0.02
    me.from_pydata([(-W / 2 + i, -D / 2 + i, z0 + 0.002), (W / 2 - i, -D / 2 + i, z0 + 0.002),
                    (W / 2 - i, D / 2 - i, z0 + 0.002), (-W / 2 + i, D / 2 - i, z0 + 0.002)], [], [(0, 3, 2, 1)])
    me.materials.append(_cloth_mat())
    _link(bpy.data.objects.new(name + "_dust", me), root, coll)
    # --- base
    mm = _metal_mat(base_finish)
    if base == "sled":
        for side in (-1, 1):
            x = side * (W / 2 - arm_t * 0.45)
            pts, _, _, _ = _rrect(D - 0.07, z0 + 0.0, (0.03, 0.03, 0.03, 0.03), 160, curv_weight=0.05)
            path = np.stack([np.full(len(pts), x), pts[:, 0], pts[:, 1] + (z0 + 0.0) / 2 + 0.004], 1)
            # square=(w,h): w along the frame normal (in the yz plane), h across (x): a 12 x 28 mm flat bar
            me = _tube_mesh(name + "_sled", path, 0.0, seg=24, closed=True, mat=mm, wear=0.0, square=(0.012, 0.028),
                            nvec=(1.0, 0.0, 0.0))
            _link(bpy.data.objects.new("%s_sled%s" % (name, "R" if side > 0 else "L"), me), root, coll)
            for yy in (-(D - 0.07) / 2 + 0.06, (D - 0.07) / 2 - 0.06):     # felt glides
                bpy_cyl(root, coll, (x, yy, 0.0), 0.011, 0.004, _cloth_mat(), name + "_glide")
    else:
        lw = 0.045
        wood = _metal_mat("espresso" if base_finish == "black" else base_finish)
        for sx in (-1, 1):
            for sy in (-1, 1):
                x = sx * (W / 2 - 0.05)
                y = sy * (D / 2 - 0.05)
                bpy_taper_leg(root, coll, (x, y), lw, 0.028, z0, wood, name + "_leg")
    root["m12_kind"] = "club_chair"
    root["m12_seed"] = seed
    return root


def bpy_cyl(root, coll, c, r, h, mat, name, seg=20):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=h,
                          matrix=Matrix.Translation((c[0], c[1], c[2] + h / 2)))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    return _link(bpy.data.objects.new(name, me), root, coll)


def bpy_taper_leg(root, coll, xy, top_w, bot_w, h, mat, name):
    bm = bmesh.new()
    vs = []
    for z, w in ((h, top_w), (0.0, bot_w)):
        for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            vs.append(bm.verts.new((xy[0] + dx * w / 2, xy[1] + dy * w / 2, z)))
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((vs[i], vs[j], vs[4 + j], vs[4 + i]))
    bm.faces.new(vs[4:][::-1]); bm.faces.new(vs[:4])
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.003, segments=2, affect="EDGES")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    return _link(bpy.data.objects.new(name, me), root, coll)


# ======================================================================================================
# tub chair (mural banquette, IMG_4996)
# ======================================================================================================
def tub_chair(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, color="tan", radius=0.40,
              height=0.68, shell_t=0.11, arm_len=0.07, seat_h=0.44, seams_deg=(-58.0, 0.0, 58.0),
              plinth_h=0.03, occupied=None, wear=None, res=1.0, name="tub_chair"):
    """Barrel-back tub chair: one constant-height leather shell wrapping into straight arm runs, rolled top with a
    welt on the outer edge, U plan (semicircular back + straight arm runs), vertical panel seams with twin topstitching, a loose seat cushion on a leather deck,
    on a recessed black plinth. ~200k tris at res=1."""
    rng = random.Random(seed * 104729 + 3)
    occ = rng.uniform(0.2, 1.0) if occupied is None else occupied
    wr = rng.uniform(0.3, 0.9) if wear is None else wear
    root, coll = _root(name, location, rotation_z, collection)
    lm = leather(color)
    R, T, H = radius, shell_t, height
    Rm = R - T / 2
    z0 = plinth_h
    # closed cross-section (rho_off, z), CCW from the outer face
    npf = int(150 * res) + 40
    prof, pn, _, pk = _rrect(T, H - z0, (T * 0.47, T * 0.47, 0.012, 0.02), npf, curv_weight=0.03)
    prof = prof + np.array([0.0, (H + z0) / 2])
    # outer face bulge (a barrel is never perfectly straight) and a slight outward flare at the top
    outer = prof[:, 0] > T / 2 - 1e-4
    zr = np.clip((prof[:, 1] - z0) / (H - z0), 0, 1)
    prof[outer, 0] += 0.006 * np.sin(math.pi * zr[outer])
    # plan path: straight arm run (left) -> semicircular back -> straight arm run (right); back of the chair is +Y
    ds = 0.0035 / res
    L_arc = math.pi * Rm
    L_tot = 2 * arm_len + L_arc
    n_path = int(L_tot / ds)
    svals = np.linspace(0.0, L_tot, n_path)

    def path_at(sv):
        if sv < arm_len:                                  # left arm, running from the front end to the back
            return np.array([-Rm, -arm_len + sv, 0.0]), np.array([-1.0, 0, 0]), np.array([0, 1.0, 0])
        if sv > arm_len + L_arc:                          # right arm, running to the front end
            q = sv - arm_len - L_arc
            return np.array([Rm, -q, 0.0]), np.array([1.0, 0, 0]), np.array([0, -1.0, 0])
        a = (sv - arm_len) / Rm - math.pi / 2             # -90 .. +90 deg
        return (np.array([Rm * math.sin(a), Rm * math.cos(a), 0.0]), np.array([math.sin(a), math.cos(a), 0.0]),
                np.array([math.cos(a), -math.sin(a), 0.0]))
    n_cap = 14
    rows = []
    for u in np.linspace(1.0, 0.0, n_cap, endpoint=False):
        rows.append((0.0, -1, u))
    for sv in svals:
        rows.append((sv, 0, 0.0))
    for u in np.linspace(0.0, 1.0, n_cap + 1)[1:]:
        rows.append((L_tot, 1, u))
    nr = len(rows)
    P = np.zeros((nr, npf, 3))
    wear = np.zeros((nr, npf))
    crease = np.zeros((nr, npf))
    seam_d = np.ones((nr, npf))
    seam_s = np.zeros((nr, npf))
    # seams given as angles on the back semicircle (0 = centre back); measured along the OUTER face
    seams = [arm_len + (math.radians(sd_) + math.pi / 2) * Rm for sd_ in seams_deg]
    k_out = R / Rm
    # welt on the outer top shoulder: the profile point whose normal is closest to (0.6, 0.8)
    ip = int(np.argmax(pn[:, 0] * 0.6 + pn[:, 1] * 0.8))
    inner = prof[:, 0] < -T / 2 + 1e-3
    for ri, (sv, endc, u) in enumerate(rows):
        c, nrad, tang = path_at(sv)
        sq = math.sqrt(max(1 - u * u, 0.0)) if endc else 1.0
        ext = (u * T / 2) if endc else 0.0
        tdir = tang if endc > 0 else -tang                # outward along the path end
        rho = prof[:, 0].copy()
        z = prof[:, 1].copy()
        a = (sv - arm_len) / Rm - math.pi / 2
        a = max(-math.pi / 2, min(math.pi / 2, a))
        if not endc:
            # seat-zone compression wrinkles on the inner face (folds where the back meets the cushion)
            band = np.exp(-((z - (seat_h + 0.05)) / 0.05) ** 2) * inner
            fade = math.cos(a * 0.95) ** 2
            wv = np.sin(TAU * z / 0.028 + 3.0 * math.sin(a * 5 + seed))
            amp = (0.0010 + 0.0018 * occ) * band * fade
            rho = rho + amp * (0.5 + 0.5 * wv)
            crease[ri] = np.clip(band * fade * 1.4, 0, 1)
            # vertical panel seams: pressed groove on the outer face + stitches
            d_arc = min(((sv - s_) * k_out for s_ in seams), key=abs) if seams else 1.0
            g = math.exp(-(d_arc / 0.004) ** 2)
            onface = outer & (z < H - T * 0.47)
            rho = rho - 0.0018 * g * onface
            seam_d[ri] = np.where(onface, d_arc, 1.0)
            seam_s[ri] = z
        P[ri] = c[None, :] + nrad[None, :] * (rho * sq)[:, None] + tdir[None, :] * ext
        P[ri, :, 2] = z
        # wear: welt, top roll near the arm ends, front of the arm ends
        armend = math.exp(-(min(sv, L_tot - sv) / 0.12) ** 2) if not endc else 1.0
        topw = np.exp(-((z - (H - 0.02)) / 0.03) ** 2)
        wear[ri] = np.clip(topw * (0.25 + 0.7 * armend) * wr + 0.5 * np.exp(-((np.arange(npf) - ip) / 3.0) ** 2), 0, 1)
    lumps = _value_noise2(P[..., 0] * 1.3 + 2.0, P[..., 2] * 1.3 + P[..., 1] + 5.0, seed + 3, 5.0) * 0.0009
    Nn = _grid_normals(P)
    P += Nn * lumps[..., None]
    # the grid is cyclic along the profile (columns), rows run along the arc
    me = _grid_mesh(name + "_shell", P, {"wear": wear, "crease": crease, "seam_d": seam_d, "seam_s": seam_s},
                    mat=lm)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    _link(bpy.data.objects.new(name + "_shell", me), root, coll)
    # welt along the outer top shoulder, round the arm ends
    Nn = _grid_normals(P)
    # the welt rings the whole top rim: outer shoulder, round the arm front (cap), back along the inner shoulder
    ipi = int(np.argmax(-pn[:, 0] * 0.6 + pn[:, 1] * 0.8))
    sgn = 1.0 if np.dot(Nn[nr // 2, ip], np.array([0, 1, 0.5])) > 0 else -1.0
    outer_p = P[1:-1, ip] + sgn * Nn[1:-1, ip] * 0.0042 * 0.62
    inner_p = P[1:-1, ipi] + sgn * Nn[1:-1, ipi] * 0.0042 * 0.62
    path = np.vstack([outer_p, inner_p[::-1]])
    keep = np.concatenate([[True], np.linalg.norm(np.diff(path, axis=0), axis=1) > 5e-4])
    path = path[keep]
    wm = _tube_mesh(name + "_welt", path, 0.0042, seg=10, closed=True, mat=lm)
    _link(bpy.data.objects.new(name + "_welt", wm), root, coll)
    # --- seat cushion + deck: rounded plan that fills the bowl and pushes a little past the arm ends
    Ri = R - T
    deck_top = seat_h - 0.13
    sa = 2 * Ri - 0.004
    sb = Ri + arm_len + 0.012                              # front flush with the arm ends (+12 mm proud)
    yc = (Ri - (arm_len + 0.012)) / 2
    rad = (Ri - 0.002, Ri - 0.002, 0.07, 0.07)
    M = _tr(0.0, yc + 0.0175, (z0 + deck_top) / 2)       # deck front 35 mm behind the cushion nose: shadow line
    _add_puff(root, name + "_deck", M, lm, coll, a=sa, b=sb - 0.035, h=deck_top - z0, radii=rad, r=0.02,
              crown_top=0.0, crown_bot=0.0, bulge=0.004, pipe_bot=False, lumps=0.0006, seed=seed + 1,
              res=res * 0.6, pipe_r=0.0038)
    ch = seat_h - deck_top
    M = _tr(0.0, yc - 0.006, deck_top + ch / 2)
    _add_puff(root, name + "_seat", M, lm, coll, a=sa, b=sb + 0.012, h=ch, radii=rad, r=0.03,
              rv_top=0.034, rv_bot=0.02, crown_top=0.016, crown_bot=0.003, crown_p=3.0, bulge=0.009,
              wrinkle=0.0025 + 0.0025 * occ, wrinkle_corners=(2, 3), dent=0.006 + 0.014 * occ,
              dent_at=(0.0, -0.02), dent_sigma=0.13, lumps=0.0016, seed=seed + 2, wear_corners=(2, 3),
              res=res, pipe_r=0.0042)
    # --- recessed black plinth following the U plan, 35 mm inside the leather
    ins = 0.035
    pa, pb = 2 * R - 2 * ins, R + arm_len - 2 * ins
    pts, _, _, _ = _rrect(pa, pb, (R - ins - 0.002, R - ins - 0.002, 0.03, 0.03), 160, curv_weight=0.01)
    pts = pts + np.array([0.0, (R - ins) - pb / 2])
    bm = bmesh.new()
    bot = [bm.verts.new((p[0], p[1], 0.0)) for p in pts]
    top = [bm.verts.new((p[0], p[1], z0 + 0.002)) for p in pts]
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bot[i], bot[j], top[j], top[i]))
    bm.faces.new(top); bm.faces.new(bot[::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    pm = bpy.data.meshes.new(name + "_plinth"); bm.to_mesh(pm); bm.free()
    pm.materials.append(_metal_mat("black"))
    _link(bpy.data.objects.new(name + "_plinth", pm), root, coll)
    root["m12_kind"] = "tub_chair"
    root["m12_seed"] = seed
    return root


# ======================================================================================================
# rows and copies
# ======================================================================================================
_CACHE = {}


def _instance(proto, location, rotation_z, coll, name):
    root = bpy.data.objects.new(name, None)
    root.empty_display_type = "PLAIN_AXES"
    coll.objects.link(root)
    root.location = location
    root.rotation_euler = (0, 0, rotation_z)
    for ch in proto.children:
        c = ch.copy()                       # shares mesh data
        coll.objects.link(c)
        c.parent = root
    return root


def _hidden_coll():
    c = bpy.data.collections.get("m12_prototypes")
    if c is None:
        c = bpy.data.collections.new("m12_prototypes")
        bpy.context.scene.collection.children.link(c)
        c.hide_render = True
        c.hide_viewport = True
    return c


def chair_variant(kind="club", seed=0, **params):
    """Prototype chair (hidden) for (kind, seed, params); built once, reused by club_chair_row / copies."""
    key = (kind, seed, tuple(sorted(params.items())))
    if key in _CACHE and _CACHE[key].name in bpy.data.objects:
        return _CACHE[key]
    f = club_chair if kind == "club" else tub_chair
    proto = f(location=(0, 0, 0), rotation_z=0.0, collection=_hidden_coll(), seed=seed,
              name="m12_proto_%s_%d" % (kind, seed), **params)
    _CACHE[key] = proto
    return proto


def club_chair_row(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, n=4, pitch=None,
                   back_to_back=False, gap=0.06, variants=3, jitter=0.012, kind="club", **params):
    """A straight row of n chairs side by side along local +X, facing -Y (as in the 4987 / 4989 rows).
    back_to_back=True adds a second row facing +Y behind it, backs `gap` apart. `variants` distinct seeded chairs
    are built and shared as linked copies (memory of `variants` chairs). jitter = random position/yaw noise (m)."""
    coll = collection or bpy.context.scene.collection
    root = bpy.data.objects.new("m12_row", None)
    coll.objects.link(root)
    root.location = location
    root.rotation_euler = (0, 0, rotation_z)
    rng = random.Random(seed)
    w = params.get("width", 0.86 if kind == "club" else 2 * 0.37)
    d = params.get("depth", 0.86 if kind == "club" else 2 * 0.37)
    pitch = pitch or (w + 0.02)
    protos = [chair_variant(kind, seed * 10 + v, **params) for v in range(variants)]
    sides = [(-1, 0.0)] + ([(1, math.pi)] if back_to_back else [])
    for side, rz in sides:
        yoff = 0.0 if side < 0 else d + gap
        for i in range(n):
            x = (i - (n - 1) / 2) * pitch + rng.uniform(-1, 1) * jitter
            y = yoff + rng.uniform(-1, 1) * jitter
            yaw = rz + rng.uniform(-1, 1) * jitter * 2.5
            ch = _instance(protos[rng.randrange(variants)], (x, y, 0), yaw, coll, "m12_%s_%d" % (kind, i))
            ch.parent = root
    return root
