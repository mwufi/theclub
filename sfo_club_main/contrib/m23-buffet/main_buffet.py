"""main_buffet.py - M23: the buffet counter run of the SFO Club main room (IMG_4979, IMG_4986).

Everything here is procedural real geometry (no image textures, no UVs) in real-world metres, z up.

What it builds
--------------
* buffet_counter(path, ...)   the curved counter run: recessed black toe kick, veneered vertical-slat oak front
                              (woodcraft.slat_wall joinery), white quartz top with eased edges and an overhang, a
                              laminate back, an LED wash under the top lip that lights the slats (the orange glow in
                              the photos) and an LED under-glow in the toe kick.
* sneeze_guard(path, ...)     black square-tube posts, flat-bar cantilever brackets, a 10 mm glass top shelf, a
                              sloped front shield and glass end panels; glass is split into per-bay panels like the
                              real thing (curves are faceted chords).
* Serveware + food (each builder returns a root Empty, signature (location, rotation_z, collection, seed, **params)):
    chafing_dish (roll-top, with eggs / potatoes / sausages / oatmeal), fruit_bowl (apples, oranges, lemons,
    bananas, physically packed), salad_bowl (mixed leaves, cherry tomatoes, cucumber; tongs), fruit_salad_bowl,
    pastry_tray (croissants + muffins), plate_stack, cup_stack, coffee_machine (bean-to-cup), espresso_machine
    (2-group), juice_dispenser (orange juice + lemon water, ice cores), sign_holder (blank menu card), herb_trough
    (live herbs on the top shelf), pinecone, cone_tree (holiday decor), glass_stack.
* buffet_run(path, ...)       the whole dressed run along a path (counter + guard + every item + lights).
* default_path()              provisional plan from README (right wall, x ~ +8, curved into the room).

Conventions
-----------
* Paths are 2D polylines [(x, y), ...] along the FRONT FACE line of the counter carcass. The customer side is the
  LEFT of the path direction (as in woodcraft.slat_wall); the counter body lies to the right.
* Item builders: local +X = along the counter, local -Y = toward the customer, z = 0 at the surface they stand on.
* Merged meshes carry attributes: bf_rand (face float, one random per item instance), bf_loc (point vector, the
  item-local coordinates in metres; food shaders use it for blush / radial cuts / text lines).
"""
import math
import random

import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix

import materials as M
import woodcraft as WC
import architecture as ARCH

TAU = 2.0 * math.pi
T = M.T
srgb = M.srgb
P = M.P


# ==========================================================================================================
# small math / mesh toolkit
# ==========================================================================================================
def mat4(loc=(0, 0, 0), rz=0.0, rx=0.0, ry=0.0, s=1.0):
    S = np.diag([s, s, s]) if np.isscalar(s) else np.diag(s)
    cz, sz = math.cos(rz), math.sin(rz)
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    m = np.eye(4)
    m[:3, :3] = Rz @ Ry @ Rx @ S
    m[:3, 3] = loc
    return m


def rot_from_to(a, b):
    a = np.asarray(a, float) / np.linalg.norm(a)
    b = np.asarray(b, float) / np.linalg.norm(b)
    v = np.cross(a, b)
    c = float(np.dot(a, b))
    if c < -0.99999:
        return np.diag([1.0, -1.0, -1.0])
    vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + vx + vx @ vx / (1 + c)


def rand_rot(rng):
    q = np.array([rng.gauss(0, 1) for _ in range(4)])
    q /= np.linalg.norm(q)
    w, x, y, z = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def m4(R, t):
    m = np.eye(4)
    m[:3, :3] = R
    m[:3, 3] = t
    return m


class Noise3:
    """Cheap smooth 3D noise: sum of random plane waves (enough for organic lumps)."""

    def __init__(self, seed, n=12, f0=1.0, f1=6.0):
        r = np.random.default_rng(seed)
        d = r.normal(size=(n, 3))
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        f = np.exp(r.uniform(math.log(f0), math.log(f1), n))
        self.k = d * f[:, None]
        self.ph = r.uniform(0, TAU, n)
        self.a = 1.0 / np.sqrt(f)
        self.a /= np.sqrt((self.a ** 2).sum() / 2)

    def __call__(self, P):
        P = np.atleast_2d(P)
        return (np.sin(P @ self.k.T + self.ph) * self.a).sum(axis=1)


class Acc:
    """Accumulates many small meshes into one object (fast); per-face material + item random, per-point
    item-local coordinates."""

    def __init__(self):
        self.V, self.L, self.F, self.FM, self.FR = [], [], [], [], []
        self.n = 0
        self.mats = []

    def mi(self, name):
        if name not in self.mats:
            self.mats.append(name)
        return self.mats.index(name)

    def add(self, V, F, mat, M4=None, rand=None, loc=None, fmat=None):
        V = np.asarray(V, float).reshape(-1, 3)
        L = V if loc is None else np.asarray(loc, float).reshape(-1, 3)
        if M4 is not None:
            V = V @ M4[:3, :3].T + M4[:3, 3]
        self.V.append(V)
        self.L.append(L)
        m = self.mi(mat)
        r = random.random() if rand is None else rand
        for k, f in enumerate(F):
            self.F.append(tuple(i + self.n for i in f))
            self.FM.append(self.mi(fmat[k]) if fmat is not None and fmat[k] else m)
            self.FR.append(r)
        self.n += len(V)
        return self

    def finish(self, name, collection=None, parent=None, smooth=True, sharp_angle=40.0, mat_fn=None):
        if not self.V:
            return None
        V = np.concatenate(self.V)
        L = np.concatenate(self.L)
        me = bpy.data.meshes.new(name)
        me.from_pydata(V.tolist(), [], self.F)
        for nm in self.mats:
            me.materials.append((mat_fn or get_mat)(nm))
        me.polygons.foreach_set("material_index", self.FM)
        a = me.attributes.new("bf_rand", "FLOAT", "FACE")
        a.data.foreach_set("value", self.FR)
        a = me.attributes.new("bf_loc", "FLOAT_VECTOR", "POINT")
        a.data.foreach_set("vector", L.ravel().tolist())
        me.validate(clean_customdata=False)
        me.update()
        if smooth:
            me.shade_smooth()
            try:
                me.set_sharp_from_angle(angle=math.radians(sharp_angle))
            except Exception:
                pass
        ob = bpy.data.objects.new(name, me)
        (collection or bpy.context.scene.collection).objects.link(ob)
        if parent is not None:
            ob.parent = parent
        return ob


# ---------------------------------------------------------------------------------------- primitives
def lathe(prof, n=32, rfun=None, a0=0.0, a1=TAU):
    """Surface of revolution about z. prof: [(r, z), ...]; r == 0 -> pole. rfun(angle, z, r) -> radius scale.
    Profile walked bottom -> top gives outward normals. Partial sweep if a1-a0 < 2pi (open)."""
    full = abs((a1 - a0) - TAU) < 1e-9
    nn = n if full else n + 1
    V, rows = [], []
    for (r, z) in prof:
        if r < 1e-7:
            rows.append([len(V)])
            V.append((0.0, 0.0, z))
            continue
        row = []
        for j in range(nn):
            a = a0 + (a1 - a0) * j / n
            rr = r * (rfun(a, z, r) if rfun else 1.0)
            row.append(len(V))
            V.append((rr * math.cos(a), rr * math.sin(a), z))
        rows.append(row)
    F = []
    for i in range(len(rows) - 1):
        A, B = rows[i], rows[i + 1]
        if len(A) == 1 and len(B) == 1:
            continue
        rng_ = range(n)
        if len(A) == 1:
            F += [(A[0], B[(j + 1) % nn], B[j]) for j in rng_]
        elif len(B) == 1:
            F += [(A[j], A[(j + 1) % nn], B[0]) for j in rng_]
        else:
            F += [(A[j], A[(j + 1) % nn], B[(j + 1) % nn], B[j]) for j in rng_]
    return np.array(V), F


def sphere(r=1.0, nu=24, nv=12, scale=(1, 1, 1), rfun=None):
    prof = [(r * math.sin(math.pi * i / nv), -r * math.cos(math.pi * i / nv)) for i in range(nv + 1)]
    V, F = lathe(prof, nu, rfun)
    return V * np.array(scale), F


def tube(P, radii, sides=8, cap0=True, cap1=True, up=(0, 0, 1), profile=None):
    """Swept tube along P (N,3) with per-point radius (scalar or (rx, ry)). profile: optional list of unit
    2D points (closed) replacing the circle."""
    P = np.asarray(P, float)
    N = len(P)
    r = np.asarray(radii, float)
    if r.ndim == 0:
        r = np.full((N, 2), float(r))
    elif r.ndim == 1 and r.shape[0] == 2 and N != 2:
        r = np.tile(r, (N, 1))
    elif r.ndim == 1:
        r = np.repeat(r[:, None], 2, axis=1)
    radii = r
    T_ = np.gradient(P, axis=0)
    T_ /= np.linalg.norm(T_, axis=1, keepdims=True) + 1e-12
    u = np.asarray(up, float)
    if abs(np.dot(u, T_[0])) > 0.95:
        u = np.array([1.0, 0, 0]) if abs(T_[0][0]) < 0.9 else np.array([0, 1.0, 0])
    Nn = np.cross(T_[0], u)
    Nn /= np.linalg.norm(Nn)
    prof = profile if profile is not None else [(math.cos(TAU * k / sides), math.sin(TAU * k / sides))
                                                for k in range(sides)]
    S = len(prof)
    V, F = [], []
    for i in range(N):
        if i > 0:                                    # parallel transport
            Nn = Nn - np.dot(Nn, T_[i]) * T_[i]
            Nn /= np.linalg.norm(Nn) + 1e-12
        B = np.cross(T_[i], Nn)
        for (cx, cy) in prof:
            V.append(P[i] + Nn * cx * radii[i, 0] + B * cy * radii[i, 1])
    for i in range(N - 1):
        for k in range(S):
            a, b = i * S + k, i * S + (k + 1) % S
            F.append((a, b, b + S, a + S))
    if cap0:
        c = len(V)
        V.append(P[0])
        F += [(c, (k + 1) % S, k) for k in range(S)]
    if cap1:
        c = len(V)
        V.append(P[-1])
        F += [(c, (N - 1) * S + k, (N - 1) * S + (k + 1) % S) for k in range(S)]
    return np.array(V), F


def bm_arrays(bm):
    bm.verts.index_update()
    V = np.array([v.co[:] for v in bm.verts])
    F = [tuple(v.index for v in f.verts) for f in bm.faces]
    return V, F


def rbox(sx, sy, sz, r=0.003, seg=2, center=(0, 0, 0)):
    """Rounded box (bevelled cube), centred on `center`."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * sx + center[0], v.co.y * sy + center[1], v.co.z * sz + center[2]))
    if r > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(r, 0.49 * min(sx, sy, sz)), segments=seg,
                        affect="EDGES", profile=0.5)
    V, F = bm_arrays(bm)
    bm.free()
    return V, F


def box(x0, x1, y0, y1, z0, z1):
    V = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    F = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return np.array(V, float), F


def prism(poly, z0, z1, bevel=0.0, seg=2, top_only=False):
    """Extruded 2D polygon (any winding, may be concave) with optional bevelled edges."""
    bm = bmesh.new()
    vs = [bm.verts.new((p[0], p[1], z0)) for p in poly]
    f = bm.faces.new(vs)
    bm.normal_update()
    if f.normal.z > 0:
        f.normal_flip()
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    nv = [g for g in ext["geom"] if isinstance(g, bmesh.types.BMVert)]
    for v in nv:
        v.co.z = z1
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    if bevel > 0:
        edges = list(bm.edges)
        if top_only:
            edges = [e for e in edges if all(abs(v.co.z - z1) < 1e-6 for v in e.verts)
                     and len(e.link_faces) == 2 and abs(e.link_faces[0].normal.z) + abs(e.link_faces[1].normal.z) < 1.5]
            edges = [e for e in bm.edges if all(abs(v.co.z - z1) < 1e-6 for v in e.verts)]
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=seg, affect="EDGES", profile=0.5,
                        clamp_overlap=True)
    V, F = bm_arrays(bm)
    bm.free()
    return V, F


def heightfield(w, d, nx, ny, hfun, z0=0.0):
    """Open top surface over [-w/2,w/2]x[-d/2,d/2], z = z0 + hfun(x, y) (vectorised)."""
    xs = np.linspace(-w / 2, w / 2, nx + 1)
    ys = np.linspace(-d / 2, d / 2, ny + 1)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    Z = z0 + hfun(X, Y)
    V = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
    F = []
    for i in range(nx):
        for j in range(ny):
            a = i * (ny + 1) + j
            F.append((a, a + ny + 1, a + ny + 2, a + 1))
    return V, F


def disc(r, n=24, z=0.0, up=True):
    V = [(0, 0, z)] + [(r * math.cos(TAU * k / n), r * math.sin(TAU * k / n), z) for k in range(n)]
    F = [(0, 1 + k, 1 + (k + 1) % n) if up else (0, 1 + (k + 1) % n, 1 + k) for k in range(n)]
    return np.array(V), F


def _root(name, location, rotation_z, collection):
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_size = 0.1
    (collection or bpy.context.scene.collection).objects.link(ob)
    ob.location = location
    ob.rotation_euler = (0, 0, rotation_z)
    return ob


# ==========================================================================================================
# materials (bf_*). get_mat(name) builds once; unknown names fall through to woodcraft / materials.
# ==========================================================================================================
def _attr(t, name, typ="GEOMETRY"):
    nd = t.node("ShaderNodeAttribute", attribute_name=name, attribute_type=typ)
    return nd


def _loc(t):
    return _attr(t, "bf_loc").outputs["Vector"]


def _rand(t):
    return _attr(t, "bf_rand").outputs["Fac"]


def _shadow_clear(m, t, surface_socket, out, tint=(1, 1, 1, 1)):
    """Shadow rays pass straight through (thin glass / liquids): keeps food under glass lit without
    caustics. Camera / reflection rays still see the real refraction."""
    lp = t.node("ShaderNodeLightPath")
    tr = t.node("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = tint
    mx = t.node("ShaderNodeMixShader")
    t.link(lp.outputs["Is Shadow Ray"], mx.inputs[0])
    t.link(surface_socket, mx.inputs[1])
    t.link(tr.outputs[0], mx.inputs[2])
    t.link(mx.outputs[0], out.inputs["Surface"])


def _glass(name, color="f4faf7", rough=0.0, ior=1.52, shadow_tint=(0.92, 0.95, 0.93, 1)):
    m, t, b, out = M._new_material(name)
    P(b, Base_Color=srgb(color), Roughness=rough, IOR=ior, Transmission_Weight=1.0, Specular_IOR_Level=0.5)
    _shadow_clear(m, t, b.outputs[0], out, shadow_tint)
    m.diffuse_color = (0.8, 0.9, 0.9, 0.3)
    return m


def _liquid(name, color, density=60.0, scatter=0.0, ior=1.34):
    m, t, b, out = M._new_material(name)
    P(b, Base_Color=(1, 1, 1, 1), Roughness=0.02, IOR=ior, Transmission_Weight=1.0)
    _shadow_clear(m, t, b.outputs[0], out, (*[c ** 0.5 for c in srgb(color)[:3]], 1.0))
    ab = t.node("ShaderNodeVolumeAbsorption")
    ab.inputs["Color"].default_value = srgb(color)
    ab.inputs["Density"].default_value = density
    if scatter > 0:
        sc = t.node("ShaderNodeVolumeScatter")
        sc.inputs["Color"].default_value = srgb(color)
        sc.inputs["Density"].default_value = scatter
        ad = t.node("ShaderNodeAddShader")
        t.link(ab.outputs[0], ad.inputs[0])
        t.link(sc.outputs[0], ad.inputs[1])
        t.link(ad.outputs[0], out.inputs["Volume"])
    else:
        t.link(ab.outputs[0], out.inputs["Volume"])
    m.diffuse_color = srgb(color)
    return m


def _food(name, c0, c1, rough=0.45, nscale=40.0, ncontrast=1.0, rand_amt=0.5, sss=0.15, sss_rad=(0.01, 0.005, 0.002),
          coat=0.0, bump=0.3, bump_scale=200.0, top=None, top_amt=0.0, spec=0.5, transl=0.0, flecks=None,
          fleck_scale=300.0, fleck_amt=0.0, sheen=0.0):
    """Generic organic material: base = mix(c0, c1) by noise + per-item random; optional `top` colour on
    upward-facing (world z) surfaces (browning), optional dark flecks (herbs / pepper), micro bump."""
    m, t, b, out = M._new_material(name)
    vec = t.texco().outputs["Object"]
    n, _ = t.noise(vec, scale=nscale, detail=3.0, rough=0.55)
    r = _rand(t)
    fac = t.clamp01(t.add(t.mul(t.sub(n, 0.5), ncontrast * 2.0), t.add(0.5, t.mul(t.sub(r, 0.5), rand_amt * 2))))
    col = t.mixc(fac, srgb(c0), srgb(c1))
    if top is not None:
        gm = t.node("ShaderNodeNewGeometry")
        nz = t.sep(gm.outputs["Normal"])[2]
        n2, _ = t.noise(vec, scale=nscale * 0.6, detail=2.0, w=3.0)
        tf = t.clamp01(t.mul(t.add(t.smooth(nz, -0.2, 0.9), t.mul(t.sub(n2, 0.5), 0.8)), top_amt))
        col = t.mixc(tf, col, srgb(top))
    if flecks is not None and fleck_amt > 0:
        vo = t.voronoi(vec, scale=fleck_scale)
        fk = t.mul(t.sub(1.0, t.smooth(vo.outputs["Distance"], 0.05, 0.16)), fleck_amt)
        w_, _ = t.white(vo.outputs["Color"])
        fk = t.mul(fk, t.smooth(w_, 0.55, 0.6))
        col = t.mixc(fk, col, srgb(flecks))
    hn, _ = t.noise(vec, scale=bump_scale, detail=4.0, rough=0.6)
    P(b, Base_Color=col, Roughness=rough, Specular_IOR_Level=spec, Subsurface_Weight=sss,
      Subsurface_Radius=sss_rad, Subsurface_Scale=1.0, Coat_Weight=coat, Coat_Roughness=0.15,
      Normal=t.bump(hn, bump, 0.002), Sheen_Weight=sheen)
    if transl > 0:
        tl = t.node("ShaderNodeBsdfTranslucent")
        t.link(col, tl.inputs["Color"])
        mx = t.node("ShaderNodeMixShader")
        mx.inputs[0].default_value = transl
        t.link(b.outputs[0], mx.inputs[1])
        t.link(tl.outputs[0], mx.inputs[2])
        t.link(mx.outputs[0], out.inputs["Surface"])
    m.diffuse_color = srgb(c0)
    return m


def _m_apple(name, base, blush, blush_amt):
    """Apple skin: ground colour, streaky blush strongest on the sun side (item-local +x), pale lenticel dots,
    russet around the stem cavity, waxy coat."""
    m, t, b, out = M._new_material(name)
    L = _loc(t)
    x, y, z = t.sep(L)
    r = _rand(t)
    side = t.clamp01(t.add(t.mul(t.add(t.mul(x, 18.0), t.mul(y, 6.0)), 0.5), t.sub(t.mul(r, 1.4), 0.6)))
    ang = t.node("ShaderNodeMath", operation="ARCTAN2")
    t.link(y, ang.inputs[0]); t.link(x, ang.inputs[1])
    streak, _ = t.noise(t.comb(t.mul(ang.outputs[0], 6.0), t.mul(z, 6.0), r), scale=3.0, detail=4.0, rough=0.6)
    bl = t.clamp01(t.mul(t.mul(side, t.add(0.4, t.mul(streak, 1.2))), blush_amt))
    cn, _ = t.noise(L, scale=60.0, detail=3.0)
    c = t.mixc(t.mul(cn, 0.35), srgb(base), srgb("c9c25a"))
    c = t.mixc(bl, c, srgb(blush))
    # russet at the stem cavity (top) and calyx
    rho = t.vmath("LENGTH", t.comb(x, y, 0.0))
    stem = t.mul(t.sub(1.0, t.smooth(rho, 0.004, 0.016)), t.smooth(z, 0.0, 0.03))
    c = t.mixc(t.mul(stem, 0.8), c, srgb("8a7a3c"))
    vo = t.voronoi(L, scale=420.0)
    dots = t.sub(1.0, t.smooth(vo.outputs["Distance"], 0.06, 0.14))
    c = t.mixc(t.mul(dots, 0.45), c, srgb("e8e6b0"))
    hb, _ = t.noise(L, scale=900.0, detail=2.0)
    P(b, Base_Color=c, Roughness=t.add(0.32, t.mul(dots, 0.2)), Coat_Weight=0.45, Coat_Roughness=0.22,
      Subsurface_Weight=0.12, Subsurface_Radius=(0.006, 0.004, 0.002), Subsurface_Scale=1.0,
      Normal=t.bump(t.add(hb, t.mul(dots, 0.5)), 0.08, 0.001))
    m.diffuse_color = srgb(base)
    return m


def _m_citrus(name, c0, c1):
    """Citrus peel: dense oil-gland dimples (voronoi), slight tone mottling, glossy."""
    m, t, b, out = M._new_material(name)
    L = _loc(t)
    vo = t.voronoi(L, scale=520.0, feature="F1")
    d = vo.outputs["Distance"]
    n, _ = t.noise(L, scale=40.0, detail=3.0)
    col = t.mixc(t.add(t.mul(n, 0.7), t.mul(_rand(t), 0.3)), srgb(c0), srgb(c1))
    col = t.mixc(t.mul(t.sub(1.0, t.smooth(d, 0.0, 0.35)), 0.25), col, srgb("fff2a0"))
    P(b, Base_Color=col, Roughness=t.add(0.25, t.mul(d, 0.25)), Subsurface_Weight=0.25,
      Subsurface_Radius=(0.006, 0.003, 0.001), Subsurface_Scale=1.0, Coat_Weight=0.25, Coat_Roughness=0.2,
      Normal=t.bump(t.smooth(d, 0.1, 0.6), 0.25, 0.0008))
    m.diffuse_color = srgb(c0)
    return m


def _m_banana(name):
    m, t, b, out = M._new_material(name)
    L = _loc(t)
    n, _ = t.noise(L, scale=30.0, detail=3.0)
    col = t.mixc(t.mul(n, 0.6), srgb("e9c94a"), srgb("cdb23a"))
    vo = t.voronoi(L, scale=160.0)
    w_, _ = t.white(vo.outputs["Color"])
    sug = t.mul(t.sub(1.0, t.smooth(vo.outputs["Distance"], 0.02, 0.12)), t.smooth(w_, 0.75, 0.8))
    col = t.mixc(t.mul(sug, 0.85), col, srgb("5a3a12"))
    # green tips / ends from item-local u stored in bf_loc.x ( -1..1 along the finger )
    u = t.absv(t.sep(L)[0])
    col = t.mixc(t.smooth(u, 0.085, 0.1), col, srgb("6e7a2a"))
    col = t.mixc(t.smooth(u, 0.1, 0.11), col, srgb("2e2412"))
    P(b, Base_Color=col, Roughness=0.42, Coat_Weight=0.1, Subsurface_Weight=0.05,
      Normal=t.bump(n, 0.05, 0.001))
    m.diffuse_color = srgb("e7c43a")
    return m


def _m_cucumber(name):
    """Cucumber slice: dark green skin rim, pale translucent flesh, seed ring; radial from bf_loc."""
    m, t, b, out = M._new_material(name)
    L = _loc(t)
    x, y, z = t.sep(L)
    rr = t.vmath("LENGTH", t.comb(x, y, 0.0))
    rn = t.div(rr, 0.0165)
    ang = t.node("ShaderNodeMath", operation="ARCTAN2")
    t.link(y, ang.inputs[0]); t.link(x, ang.inputs[1])
    seeds = t.mul(t.smooth(t.absv(t.math("SINE", t.mul(ang.outputs[0], 3.0))), 0.6, 1.0),
t.sub(1.0, t.smooth(t.absv(t.sub(rn, 0.45)), 0.05, 0.12)))
    col = t.mixc(t.smooth(rn, 0.2, 0.55), srgb("dfe8b0"), srgb("c3d98c"))
    col = t.mixc(t.mul(seeds, 0.7), col, srgb("f2f2d8"))
    col = t.mixc(t.smooth(rn, 0.86, 0.94), col, srgb("1f3d12"))
    P(b, Base_Color=col, Roughness=0.2, Subsurface_Weight=0.5, Subsurface_Radius=(0.004, 0.006, 0.003),
      Subsurface_Scale=1.0, Coat_Weight=0.4, Coat_Roughness=0.1)
    m.diffuse_color = srgb("c3d98c")
    return m


def _m_lemon_slice(name):
    m, t, b, out = M._new_material(name)
    L = _loc(t)
    x, y, z = t.sep(L)
    rr = t.vmath("LENGTH", t.comb(x, y, 0.0))
    rn = t.div(rr, 0.026)
    ang = t.node("ShaderNodeMath", operation="ARCTAN2")
    t.link(y, ang.inputs[0]); t.link(x, ang.inputs[1])
    seg = t.smooth(t.absv(t.math("SINE", t.mul(ang.outputs[0], 5.0))), 0.0, 0.08)
    col = t.mixc(t.mul(seg, 1.0), srgb("f4f2d8"), srgb("f2d84a"))
    col = t.mixc(t.smooth(rn, 0.12, 0.2), srgb("f4f2d8"), col)
    col = t.mixc(t.smooth(rn, 0.82, 0.86), col, srgb("f7f4dd"))
    col = t.mixc(t.smooth(rn, 0.93, 0.96), col, srgb("e8c010"))
    P(b, Base_Color=col, Roughness=0.25, Subsurface_Weight=0.6, Subsurface_Radius=(0.006, 0.005, 0.002),
      Subsurface_Scale=1.0, Transmission_Weight=0.2)
    m.diffuse_color = srgb("f2d84a")
    return m


def _m_card(name):
    """Menu card: off-white paper, a heading bar and greyed 'text' lines (no real words / logos)."""
    m, t, b, out = M._new_material(name)
    L = _loc(t)
    x, y, z = t.sep(L)            # card-local: x across (-w/2..w/2), z up (0..h)
    line = t.smooth(t.absv(t.sub(t.fract(t.mul(z, 160.0)), 0.5)), 0.18, 0.26)
    wn, _ = t.noise(t.comb(t.mul(x, 120.0), t.floor(t.mul(z, 160.0)), 0.0), scale=1.0, detail=1.0)
    words = t.smooth(wn, 0.38, 0.42)
    cl, _ = t.noise(t.comb(0.0, t.floor(t.mul(z, 160.0)), 3.0), scale=7.0, detail=0.0)
    width = t.add(0.012, t.mul(cl, 0.03))
    inline = t.mul(t.sub(1.0, t.smooth(t.absv(x), width, t.add(width, 0.001))), t.sub(1.0, line))
    body = t.mul(t.mul(inline, words), t.mul(t.smooth(z, 0.012, 0.013), t.sub(1.0, t.smooth(z, 0.060, 0.061))))
    head = t.mul(t.sub(1.0, t.smooth(t.absv(t.sub(z, 0.075)), 0.004, 0.005)),
                 t.sub(1.0, t.smooth(t.absv(x), 0.025, 0.026)))
    ink = t.clamp01(t.add(t.mul(body, 0.7), head))
    col = t.mixc(ink, srgb("f3efe6"), srgb("2a2a2a"))
    P(b, Base_Color=col, Roughness=0.6)
    m.diffuse_color = srgb("f3efe6")
    return m


def _m_screen(name, strength=1.2):
    """Coffee-machine touch screen: dark UI with a grid of rounded drink tiles (blank, no logos)."""
    m, t, b, out = M._new_material(name)
    L = _loc(t)
    x, y, z = t.sep(L)
    gx = t.absv(t.sub(t.fract(t.mul(x, 28.0)), 0.5))
    gz = t.absv(t.sub(t.fract(t.mul(z, 22.0)), 0.5))
    tile = t.mul(t.sub(1.0, t.smooth(gx, 0.32, 0.36)), t.sub(1.0, t.smooth(gz, 0.30, 0.34)))
    tile = t.mul(tile, t.sub(1.0, t.smooth(z, 0.075, 0.08)))
    icon = t.mul(tile, t.sub(1.0, t.smooth(t.vmath("LENGTH", t.comb(t.sub(gx, 0.0), t.sub(gz, 0.05), 0.0)), 0.12, 0.15)))
    c = t.mixc(tile, srgb("0b0d10"), srgb("2b3036"))
    c = t.mixc(icon, c, srgb("c79b62"))
    em = t.node("ShaderNodeEmission")
    t.link(c, em.inputs["Color"])
    em.inputs["Strength"].default_value = strength
    gl = t.node("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = 0.03
    ad = t.node("ShaderNodeAddShader")
    t.link(em.outputs[0], ad.inputs[0])
    t.link(gl.outputs[0], ad.inputs[1])
    fr = t.node("ShaderNodeLayerWeight")
    mx = t.node("ShaderNodeMixShader")
    t.link(fr.outputs["Fresnel"], mx.inputs[0])
    t.link(em.outputs[0], mx.inputs[1])
    t.link(ad.outputs[0], mx.inputs[2])
    t.link(mx.outputs[0], out.inputs["Surface"])
    m.diffuse_color = (0.05, 0.05, 0.06, 1)
    return m


def _m_led(name, kelvin=2700.0, strength=8.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    bb = nt.nodes.new("ShaderNodeBlackbody")
    bb.inputs[0].default_value = kelvin
    nt.links.new(bb.outputs[0], em.inputs["Color"])
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    m.diffuse_color = (1, 0.8, 0.5, 1)
    return m


def _m_steel(name, rough=0.18, aniso=0.6, color="d6d8da"):
    m, t, b, out = M._new_material(name)
    vec = t.texco().outputs["Object"]
    n, _ = t.noise(t.vmath("MULTIPLY", vec, (1.0, 1.0, 1.0)), scale=900.0, detail=1.0)
    sm, _ = t.noise(vec, scale=8.0, detail=3.0)
    P(b, Base_Color=srgb(color), Metallic=1.0, Roughness=t.add(rough, t.mul(sm, 0.06)), Anisotropic=aniso,
      Normal=t.bump(n, 0.02, 0.0005))
    m.diffuse_color = srgb(color)
    return m


def _m_simple(name, color, rough=0.5, metal=0.0, coat=0.0, sss=0.0, spec=0.5):
    m, t, b, out = M._new_material(name)
    P(b, Base_Color=srgb(color), Roughness=rough, Metallic=metal, Coat_Weight=coat, Subsurface_Weight=sss,
      Specular_IOR_Level=spec)
    m.diffuse_color = srgb(color)
    return m


def _m_lettuce(name):
    """Mixed leaves: green / pale-rib / red-leaf by item random; veins; translucent."""
    m, t, b, out = M._new_material(name)
    L = _loc(t)
    x, y, z = t.sep(L)        # leaf-local: x along the leaf (0..1), y across (-.5...5)
    r = _rand(t)
    rib = t.sub(1.0, t.smooth(t.absv(y), 0.02, 0.07))
    vein = t.sub(1.0, t.smooth(t.absv(t.sub(t.fract(t.add(t.mul(x, 7.0), t.mul(t.absv(y), 6.0))), 0.5)), 0.0, 0.06))
    n, _ = t.noise(L, scale=6.0, detail=3.0)
    green = t.mixc(t.add(t.mul(n, 0.6), t.mul(x, 0.5)), srgb("8db83c"), srgb("3f7a1c"))
    red = t.mixc(t.smooth(t.absv(y), 0.05, 0.35), srgb("a8b05a"), srgb("5a1a2a"))
    dark = t.mixc(n, srgb("2f5a18"), srgb("1f4012"))
    col = t.mixc(t.smooth(r, 0.62, 0.63), green, red)
    col = t.mixc(t.smooth(r, 0.85, 0.86), col, dark)
    col = t.mixc(t.mul(t.mx(rib, t.mul(vein, 0.35)), t.sub(1.0, t.smooth(x, 0.6, 1.0))), col, srgb("d9e8a8"))
    tl = t.node("ShaderNodeBsdfTranslucent")
    t.link(col, tl.inputs["Color"])
    P(b, Base_Color=col, Roughness=0.38, Coat_Weight=0.2, Coat_Roughness=0.25, Normal=t.bump(t.mx(rib, vein), 0.3, 0.001))
    mx = t.node("ShaderNodeMixShader")
    mx.inputs[0].default_value = 0.3
    t.link(b.outputs[0], mx.inputs[1])
    t.link(tl.outputs[0], mx.inputs[2])
    t.link(mx.outputs[0], out.inputs["Surface"])
    m.diffuse_color = srgb("5d8f2a")
    return m


def _m_herb(name):
    m, t, b, out = M._new_material(name)
    vec = t.texco().outputs["Object"]
    n, _ = t.noise(vec, scale=30.0, detail=2.0)
    r = _rand(t)
    col = t.mixc(t.add(t.mul(n, 0.5), t.mul(r, 0.5)), srgb("4f8a2a"), srgb("2c5e18"))
    tl = t.node("ShaderNodeBsdfTranslucent")
    t.link(col, tl.inputs["Color"])
    P(b, Base_Color=col, Roughness=0.4, Sheen_Weight=0.2)
    mx = t.node("ShaderNodeMixShader")
    mx.inputs[0].default_value = 0.35
    t.link(b.outputs[0], mx.inputs[1])
    t.link(tl.outputs[0], mx.inputs[2])
    t.link(mx.outputs[0], out.inputs["Surface"])
    m.diffuse_color = srgb("3f7a20")
    return m


def _m_pastry(name):
    """Laminated pastry: deep golden-brown egg-washed tops, paler flanks and flake lines, glossy top."""
    m, t, b, out = M._new_material(name)
    vec = t.texco().outputs["Object"]
    L = _loc(t)
    gm = t.node("ShaderNodeNewGeometry")
    nz = t.sep(gm.outputs["Normal"])[2]
    n, _ = t.noise(vec, scale=60.0, detail=4.0, rough=0.6)
    flake = t.smooth(t.absv(t.sub(t.fract(t.mul(t.sep(L)[2], 900.0)), 0.5)), 0.2, 0.5)
    top = t.clamp01(t.add(t.smooth(nz, -0.1, 0.8), t.mul(t.sub(n, 0.5), 1.0)))
    col = t.mixc(top, srgb("d9a556"), srgb("8a4a14"))
    col = t.mixc(t.mul(flake, t.sub(1.0, top)), col, srgb("ecc887"))
    P(b, Base_Color=col, Roughness=t.sub(0.55, t.mul(top, 0.25)), Subsurface_Weight=0.08,
      Coat_Weight=t.mul(top, 0.5), Coat_Roughness=0.25, Normal=t.bump(t.add(n, t.mul(flake, 0.3)), 0.25, 0.002))
    m.diffuse_color = srgb("b06a28")
    return m


def _m_muffin_paper(name):
    m, t, b, out = M._new_material(name)
    vec = t.texco().outputs["Object"]
    n, _ = t.noise(vec, scale=300.0, detail=2.0)
    P(b, Base_Color=srgb("b48a5a"), Roughness=0.75, Sheen_Weight=0.2, Normal=t.bump(n, 0.1, 0.0005))
    m.diffuse_color = srgb("b48a5a")
    return m


def _m_bean(name):
    m, t, b, out = M._new_material(name)
    r = _rand(t)
    col = t.mixc(r, srgb("3a1f10"), srgb("5c3218"))
    P(b, Base_Color=col, Roughness=0.3, Coat_Weight=0.4)
    m.diffuse_color = srgb("3a1f10")
    return m


def _m_soil(name):
    m, t, b, out = M._new_material(name)
    vec = t.texco().outputs["Object"]
    vo = t.voronoi(vec, scale=300.0)
    n, _ = t.noise(vec, scale=80.0, detail=4.0)
    col = t.mixc(t.mul(n, 0.8), srgb("2a1c12"), srgb("4a3424"))
    P(b, Base_Color=col, Roughness=0.9, Normal=t.bump(t.add(vo.outputs["Distance"], n), 0.6, 0.002))
    m.diffuse_color = srgb("2a1c12")
    return m


def _m_wood_bowl(name):
    """Turned acacia bowl: grain rings around the turning axis (bf_loc), oiled satin."""
    m, t, b, out = M._new_material(name)
    L = _loc(t)
    x, y, z = t.sep(L)
    n, _ = t.noise(L, scale=6.0, detail=3.0)
    rr = t.add(t.vmath("LENGTH", t.comb(t.mul(x, 1.0), t.mul(z, 2.2), 0.0)), t.mul(n, 0.02))
    ring = t.fract(t.mul(rr, 140.0))
    col = t.mixc(t.smooth(ring, 0.2, 0.9), srgb("6e4526"), srgb("3e2412"))
    hn, _ = t.noise(L, scale=40.0, detail=2.0)
    col = t.mixc(t.mul(hn, 0.35), col, srgb("8a5a30"))
    P(b, Base_Color=col, Roughness=0.38, Coat_Weight=0.4, Coat_Roughness=0.3, Normal=t.bump(ring, 0.03, 0.001))
    m.diffuse_color = srgb("7a4c26")
    return m


def _m_gold(name):
    m, t, b, out = M._new_material(name)
    vec = t.texco().outputs["Object"]
    n, _ = t.noise(vec, scale=200.0, detail=2.0)
    P(b, Base_Color=srgb("d8b25a"), Metallic=1.0, Roughness=t.add(0.25, t.mul(n, 0.2)), Normal=t.bump(n, 0.2, 0.001))
    m.diffuse_color = srgb("d8b25a")
    return m


_BF = {
    "bf_glass": lambda n: _glass(n),
    "bf_glass_edge": lambda n: _glass(n, color="b9d8c8"),
    "bf_glass_cup": lambda n: _glass(n, color="f6faf8", ior=1.5),
    "bf_glass_smoked": lambda n: _glass(n, color="3a3530", rough=0.05, shadow_tint=(0.4, 0.38, 0.36, 1)),
    "bf_ice": lambda n: _glass(n, color="eef6fa", rough=0.25, ior=1.31),
    "bf_juice_orange": lambda n: _liquid(n, "f59a18", density=22.0, scatter=45.0),
    "bf_water": lambda n: _liquid(n, "eaf6f4", density=0.6, ior=1.333),
    "bf_steel": lambda n: _m_steel(n),
    "bf_steel_polished": lambda n: _m_steel(n, rough=0.06, aniso=0.0, color="e2e4e6"),
    "bf_steel_dark": lambda n: _m_steel(n, rough=0.3, aniso=0.3, color="8d9093"),
    "bf_black_satin": lambda n: _m_simple(n, "141414", rough=0.35, coat=0.3),
    "bf_black_matte": lambda n: _m_simple(n, "0f0f0f", rough=0.7),
    "bf_rubber": lambda n: _m_simple(n, "101010", rough=0.85, spec=0.3),
    "bf_laminate_white": lambda n: _m_simple(n, "e9e7e2", rough=0.45),
    "bf_porcelain": lambda n: _m_simple(n, "f2f1ec", rough=0.08, coat=0.6, sss=0.05),
    "bf_slate": lambda n: _food(n, "2b2d2f", "3b3d40", rough=0.7, nscale=20, bump=0.2, sss=0.0),
    "bf_apple_green": lambda n: _m_apple(n, "8fb436", "d9c048", 0.55),
    "bf_apple_red": lambda n: _m_apple(n, "b8a03a", "8c1a18", 1.4),
    "bf_apple_stem": lambda n: _m_simple(n, "4a3420", rough=0.7),
    "bf_orange": lambda n: _m_citrus(n, "f07a0e", "e5620a"),
    "bf_lemon": lambda n: _m_citrus(n, "f2d22a", "e8be12"),
    "bf_banana": lambda n: _m_banana(n),
    "bf_banana_end": lambda n: _m_simple(n, "2a2014", rough=0.8),
    "bf_lettuce": lambda n: _m_lettuce(n),
    "bf_tomato": lambda n: _food(n, "c4200e", "a8180a", rough=0.15, nscale=30, rand_amt=0.3, sss=0.3,
                                 sss_rad=(0.006, 0.002, 0.001), coat=0.8, bump=0.05),
    "bf_tomato_calyx": lambda n: _m_simple(n, "3a6a1c", rough=0.6),
    "bf_cucumber": lambda n: _m_cucumber(n),
    "bf_lemon_slice": lambda n: _m_lemon_slice(n),
    "bf_egg": lambda n: _food(n, "f7cf3e", "eab52a", rough=0.45, nscale=25, sss=0.35, sss_rad=(0.006, 0.004, 0.001),
                              bump=0.25, bump_scale=120, flecks="2f4a1a", fleck_amt=0.7, fleck_scale=150,
                              coat=0.25),
    "bf_potato": lambda n: _food(n, "e3b660", "b9792e", rough=0.5, nscale=60, sss=0.1, coat=0.35, bump=0.5,
                                 bump_scale=180, top="8a4c18", top_amt=0.6, flecks="2c4a18", fleck_amt=0.8,
                                 fleck_scale=220),
    "bf_sausage": lambda n: _food(n, "7a3a1a", "5a2810", rough=0.3, nscale=40, coat=0.6, bump=0.2,
                                  top="3a1a0a", top_amt=0.5, sss=0.1),
    "bf_oatmeal": lambda n: _food(n, "d8c49a", "c4ab7c", rough=0.4, nscale=90, sss=0.3, bump=0.35, bump_scale=300,
                                  coat=0.3),
    "bf_raisin": lambda n: _food(n, "3a1a14", "50241a", rough=0.35, nscale=40, coat=0.5, bump=0.6),
    "bf_berry_blue": lambda n: _food(n, "232a4a", "1a1f38", rough=0.55, nscale=30, sheen=0.6, bump=0.05),
    "bf_strawberry": lambda n: _food(n, "c0141a", "9a0e12", rough=0.2, nscale=60, coat=0.7, flecks="e8c860",
                                     fleck_amt=1.0, fleck_scale=380, sss=0.2),
    "bf_melon_orange": lambda n: _food(n, "f0904a", "e87a30", rough=0.25, nscale=40, sss=0.5, coat=0.5,
                                       sss_rad=(0.008, 0.004, 0.002)),
    "bf_melon_green": lambda n: _food(n, "c8d88a", "b4ca70", rough=0.25, nscale=40, sss=0.5, coat=0.5),
    "bf_pineapple": lambda n: _food(n, "f2d24a", "e8c030", rough=0.3, nscale=80, sss=0.4, coat=0.4, bump=0.4),
    "bf_grape": lambda n: _food(n, "8aa83a", "a0b848", rough=0.2, nscale=30, sss=0.6, coat=0.6),
    "bf_pastry": lambda n: _m_pastry(n),
    "bf_muffin": lambda n: _food(n, "6a3a1c", "8a5226", rough=0.6, nscale=50, bump=0.8, bump_scale=90,
                                 top="4a2410", top_amt=0.4, flecks="2a1208", fleck_amt=1.0, fleck_scale=60),
    "bf_paper_liner": lambda n: _m_muffin_paper(n),
    "bf_card": lambda n: _m_card(n),
    "bf_screen": lambda n: _m_screen(n),
    "bf_led": lambda n: _m_led(n, 2700.0, 12.0),
    "bf_led_dim": lambda n: _m_led(n, 3000.0, 2.0),
    "bf_bean": lambda n: _m_bean(n),
    "bf_soil": lambda n: _m_soil(n),
    "bf_herb": lambda n: _m_herb(n),
    "bf_herb_stem": lambda n: _m_simple(n, "5a7a2a", rough=0.5),
    "bf_wood_bowl": lambda n: _m_wood_bowl(n),
    "bf_pinecone": lambda n: _food(n, "6a4424", "4a2c14", rough=0.7, nscale=20, sss=0.0, bump=0.4,
                                   top="8a6236", top_amt=0.5),
    "bf_gold": lambda n: _m_gold(n),
    "bf_coffee": lambda n: _liquid(n, "2a1206", density=900.0),
    "bf_crema": lambda n: _food(n, "b07a40", "8a5a2a", rough=0.3, nscale=200, sss=0.2, bump=0.1),
}


def _m_quartz(name):
    """Copy of the library quartz_white with quieter veining (the buffet top reads near-plain white)."""
    base = M.get("quartz_white")
    m = base.copy()
    nd = m.node_tree.nodes.get("param:vein_strength")
    if nd is not None:
        nd.outputs[0].default_value = 0.35
    nd = m.node_tree.nodes.get("param:vein_scale")
    if nd is not None:
        nd.outputs[0].default_value = 1.6
    return m


_BF["bf_quartz"] = _m_quartz


def get_mat(name):
    mt = bpy.data.materials.get(name)
    if mt is not None:
        return mt
    if name in _BF:
        mt = _BF[name](name)
        mt.name = name
        return mt
    return WC.material(name)       # wc_* woodcraft, then materials.get()


# ==========================================================================================================
# path helpers
# ==========================================================================================================
M0_FRONT_LINE = [(4.0, 8.6), (5.0, 9.5), (5.5, 12.0), (5.5, 18.0)]   # sfo_club_main M0 plan.json "buffet"


def smooth_path(pts, iters=4, step=0.08):
    """Chaikin corner-cutting (end points kept), then resampled every `step` m."""
    P = [Vector((p[0], p[1])) for p in pts]
    for _ in range(iters):
        Q = [P[0]]
        for a, b in zip(P[:-1], P[1:]):
            Q += [a.lerp(b, 0.25), a.lerp(b, 0.75)]
        Q.append(P[-1])
        P = Q
    pts2 = [(p.x, p.y) for p in P]
    L = ARCH.polyline_length(pts2)
    n = max(2, int(L / step))
    return [tuple(ARCH.point_at(pts2, L * i / n)[0]) for i in range(n + 1)]


def default_path(front_line=None):
    """The buffet's front line from M0's measured plan (plan.json -> buffet.front_line: from (4.0, 8.6) curving
    to x ~ 5.5, then north to y ~ 18), smoothed. Walked +y, so the customer (room, -x) is on the LEFT and the
    back wall (x ~ 7.5) is behind. M0 rates the south end medium-low and the run length low."""
    return smooth_path(front_line or M0_FRONT_LINE)


def readme_path(n=40):
    """The older provisional plan from README v0 (x ~ +8, y 3.2..11.8, bowed 0.6 m into the room)."""
    return ARCH.arc_points((8.0, 3.2), (8.0, 11.8), 0.6, n=n, bulge="left")


def path_frame(path, s, o=0.0):
    """2D point at arc length s, offset o to the LEFT (customer side, + toward the room), tangent, left normal."""
    p, t = ARCH.point_at(path, max(0.0, min(ARCH.polyline_length(path), s)))
    n = Vector((-t.y, t.x))
    q = p + n * o
    return q, t, n


def place(path, s, o=-0.38, z=0.0):
    """Location / rotation_z for an item standing at arc length s, offset o (negative = behind the front line),
    with its local -Y toward the customer."""
    q, t, n = path_frame(path, s, o)
    return (q.x, q.y, z), math.atan2(t.y, t.x) + math.pi


def _extend(path, e0, e1):
    P = [Vector((p[0], p[1])) for p in path]
    d0 = (P[0] - P[1]).normalized()
    d1 = (P[-1] - P[-2]).normalized()
    return [tuple(P[0] + d0 * e0)] + [tuple(p) for p in P[1:-1]] + [tuple(P[-1] + d1 * e1)]


def _band(path, o_left, o_right):
    a = ARCH.offset_polyline(path, o_left)
    b = ARCH.offset_polyline(path, o_right)
    return list(a) + list(reversed(b))


# ==========================================================================================================
# lights
# ==========================================================================================================
def kelvin_rgb(k):
    try:
        import lighting as LG
        return LG.kelvin_to_rgb(k)
    except Exception:
        return (1.0, 0.75, 0.5)


def strip_lights(path, offset, z, emit_dir, lumens_per_m=900.0, kelvin=2700.0, seg_len=0.4, width=0.012,
                 name="strip", collection=None, spread_deg=120.0, parent=None):
    """Linear LED as a row of rectangular AREA lights along `path` at `offset` (left +), height z.
    emit_dir(t2, n2) -> 3D emission direction (Vector) given the path tangent and left normal."""
    L = ARCH.polyline_length(path)
    nseg = max(1, int(math.ceil(L / seg_len)))
    col = kelvin_rgb(kelvin)
    out = []
    for k in range(nseg):
        s = (k + 0.5) * L / nseg
        q, t2, n2 = path_frame(path, s, offset)
        e = Vector(emit_dir(t2, n2)).normalized()
        Z = -e
        X = Vector((t2.x, t2.y, 0.0))
        Y = Z.cross(X).normalized()
        X = Y.cross(Z).normalized()
        ld = bpy.data.lights.new(f"{name}.{k:03d}", "AREA")
        ld.shape = "RECTANGLE"
        ld.size = L / nseg
        ld.size_y = width
        lm = lumens_per_m * L / nseg
        ld.energy = lm / 683.0 * 4.0 * 1.0 / 0.25 * 0.25 * 3.0     # ~ lighting.lumens_to_watts(...,'area')
        try:
            import lighting as LG
            ld.energy = LG.lumens_to_watts(lm, "area")
        except Exception:
            pass
        ld.color = col
        if hasattr(ld, "spread"):
            ld.spread = math.radians(spread_deg)
        ob = bpy.data.objects.new(ld.name, ld)
        ob.matrix_world = Matrix(((X.x, Y.x, Z.x, q.x), (X.y, Y.y, Z.y, q.y), (X.z, Y.z, Z.z, z), (0, 0, 0, 1)))
        ob.visible_camera = False
        ob.visible_glossy = False
        (collection or bpy.context.scene.collection).objects.link(ob)
        if parent is not None:
            mw = ob.matrix_world.copy()
            ob.parent = parent
            ob.matrix_world = mw
        out.append(ob)
    return out


def _ribbon_strip(acc, path, o0, o1, z0, z1, mat, n_per_m=20):
    """Thin flat or vertical strip following the path between offsets o0..o1 and heights z0..z1."""
    L = ARCH.polyline_length(path)
    N = max(2, int(L * n_per_m))
    V, F = [], []
    for i in range(N + 1):
        s = L * i / N
        a = path_frame(path, s, o0)[0]
        b = path_frame(path, s, o1)[0]
        V += [(a.x, a.y, z0), (b.x, b.y, z1)]
    for i in range(N):
        F.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
    acc.add(V, F, mat)


# ==========================================================================================================
# the counter
# ==========================================================================================================
def buffet_counter(path=None, height=0.91, depth=0.76, top_t=0.03, overhang=0.035, back_overhang=0.012,
                   toe_h=0.10, toe_inset=0.075, slat_w=0.034, slat_gap=0.004, slat_d=0.019,
                   slat_material="wc_cabinet_oak", top_material="bf_quartz", lip_lm_per_m=1400.0,
                   lip_kelvin=2400.0, toe_lm_per_m=250.0, toe_kelvin=2700.0, end_over=0.02, lights=True,
                   collection=None, seed=23, name="buffet_counter", location=(0, 0, 0), rotation_z=0.0):
    """The counter run along `path` (front line of the carcass; customer on the LEFT).
    Layers front -> back: slats (backing 18 mm + slat depth), carcass to `depth`, quartz top from
    slat face + `overhang` to the back + `back_overhang`. Returns the root Empty. Lights are children.
    Returned root has custom props: front_offset (o of the quartz front edge), top_z, depth."""
    path = path or default_path()
    root = _root(name, location, rotation_z, collection)
    backing_t = 0.018
    face_o = backing_t + slat_d
    front_o = face_o + overhang
    zt = height
    zb = height - top_t
    acc = Acc()
    # carcass (white laminate back / ends), set back 3 mm from the slat backing
    acc.add(*prism(_band(path, -0.003, -depth), toe_h, zb - 0.0005), "bf_laminate_white")
    # toe kick: recessed black plinth
    acc.add(*prism(_band(path, -toe_inset, -(depth - 0.05)), 0.0, toe_h), "bf_black_matte")
    # quartz top (eased 3 mm arris)
    tp = _extend(path, end_over, end_over)
    qa = Acc()
    qa.add(*prism(_band(tp, front_o, -(depth + back_overhang)), zb, zt, bevel=0.003, seg=3), top_material)
    # wood end panels (19 mm) at both ends, flush under the top
    for s_, sgn in ((0.0, 1.0), (ARCH.polyline_length(path), -1.0)):
        q0, t2, n2 = path_frame(path, s_, 0.0)
        a1 = q0 + n2 * face_o
        a2 = q0 - n2 * depth
        b1 = a1 - t2 * sgn * 0.019
        b2 = a2 - t2 * sgn * 0.019
        poly = [(a1.x, a1.y), (a2.x, a2.y), (b2.x, b2.y), (b1.x, b1.y)]
        acc.add(*prism(poly, 0.0, zb - 0.0005, bevel=0.0015, seg=2), "wood_cabinet_oak")
    # LED channel under the top lip: black aluminium profile + opal diffuser
    _ribbon_strip(acc, path, face_o + 0.006, face_o + 0.024, zb - 0.0006, zb - 0.0006, "bf_black_satin")
    _ribbon_strip(acc, path, face_o + 0.010, face_o + 0.020, zb - 0.004, zb - 0.004, "bf_led")
    # toe-kick LED: diffuser under the slat bottoms
    _ribbon_strip(acc, path, 0.004, 0.014, toe_h - 0.002, toe_h - 0.002, "bf_led_dim")
    body = acc.finish(f"{name}.carcass", collection, root, sharp_angle=30)
    top = qa.finish(f"{name}.top", collection, root, sharp_angle=35)
    # slat front (real joinery)
    back, slats = WC.slat_wall(path, zb - 0.004 - toe_h, slat_w=slat_w, gap=slat_gap, depth=slat_d, z0=toe_h,
                               backing_t=backing_t, slat_material=slat_material, felt_material="wc_felt_black",
                               panel_slats=12, seed=seed, name=f"{name}.front", collection=collection,
                               twist_deg=0.25, wobble=0.0003)
    for o in (back, slats):
        o.parent = root
    if lights:
        tilt = math.radians(18.0)
        strip_lights(path, face_o + 0.015, zb - 0.006,
                     lambda t2, n2: Vector((-n2.x * math.sin(tilt), -n2.y * math.sin(tilt), -math.cos(tilt))),
                     lumens_per_m=lip_lm_per_m, kelvin=lip_kelvin, name=f"{name}.lip_led", collection=collection,
                     parent=root, width=0.008, spread_deg=110.0)
        strip_lights(path, 0.009, toe_h - 0.004, lambda t2, n2: Vector((n2.x * 0.3, n2.y * 0.3, -1.0)),
                     lumens_per_m=toe_lm_per_m, kelvin=toe_kelvin, name=f"{name}.toe_led", collection=collection,
                     parent=root, width=0.008, spread_deg=150.0)
    root["front_offset"] = front_o
    root["top_z"] = zt
    root["depth"] = depth
    return root


# ==========================================================================================================
# sneeze guard
# ==========================================================================================================
def _slab(acc, quad, t, mat_face, mat_edge, normal=None):
    """Glass pane from a 3D quad (4 corners, any order around) extruded by t along its normal."""
    q = np.asarray(quad, float)
    nrm = np.cross(q[1] - q[0], q[3] - q[0])
    nrm /= np.linalg.norm(nrm)
    if normal is not None and np.dot(nrm, normal) < 0:
        nrm = -nrm
        q = q[::-1]
    V = np.concatenate([q, q + nrm * t])
    F = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    if np.dot(np.cross(q[1] - q[0], q[3] - q[0]), nrm) < 0:
        F = [f[::-1] for f in F]
    acc.add(V, F, mat_face, fmat=[mat_face, mat_face, mat_edge, mat_edge, mat_edge, mat_edge])


def sneeze_guard(path=None, counter_top=0.91, post_o=-0.66, shelf_z=1.40, shelf_back_o=-0.70, shelf_front_o=-0.28,
                 shield_drop=0.22, shield_out=0.13, bay_max=1.25, glass_t=0.010, post_w=0.025, ends=True,
                 collection=None, seed=23, name="sneeze_guard", location=(0, 0, 0), rotation_z=0.0):
    """Self-serve food shield: square black posts at the back (offset post_o), a glass top shelf from
    shelf_back_o to shelf_front_o at shelf_z, a sloped front shield hanging from the shelf front edge
    (shield_drop down, shield_out toward the customer), flat-bar brackets and clamps, glass end panels.
    Glass panels are straight per bay (chords) like a real one."""
    path = path or default_path()
    root = _root(name, location, rotation_z, collection)
    L = ARCH.polyline_length(path)
    nb = max(1, int(math.ceil(L / bay_max)))
    ss = [L * i / nb for i in range(nb + 1)]
    met = Acc()
    gl = Acc()
    gap = 0.004
    zt = counter_top
    sh_lo_z = shelf_z - shield_drop
    sh_lo_o = shelf_front_o + shield_out
    for i, s in enumerate(ss):
        q, t2, n2 = path_frame(path, s, post_o)
        rz = math.atan2(t2.y, t2.x)
        Mp = mat4((q.x, q.y, 0.0), rz)
        # base flange + 4 screw heads, post, cap
        met.add(*rbox(0.075, 0.075, 0.006, 0.002, 1, (0, 0, zt + 0.003)), "bf_black_satin", Mp)
        for dx in (-0.026, 0.026):
            for dy in (-0.026, 0.026):
                V, F = lathe([(0, zt + 0.006), (0.0045, zt + 0.006), (0.004, zt + 0.0085), (0, zt + 0.0095)], 12)
                met.add(V + [dx, dy, 0], F, "bf_black_satin", Mp)
        met.add(*rbox(post_w, post_w, shelf_z + 0.03 - zt, 0.002, 1, (0, 0, (shelf_z + 0.03 + zt) / 2)),
                "bf_black_satin", Mp)
        met.add(*rbox(post_w + 0.004, post_w + 0.004, 0.006, 0.0015, 1, (0, 0, shelf_z + 0.033)), "bf_black_satin", Mp)
        # bracket: horizontal flat bar under the shelf, then the sloped bar under the shield
        d_sh = shelf_front_o - post_o
        bar_t, bar_h = 0.008, 0.035
        # horizontal arm in post-local coords: local +Y = left normal (customer)
        Vh, Fh = rbox(bar_t, abs(d_sh) + 0.012, bar_h, 0.0015, 1, (0, d_sh / 2, shelf_z - 0.006 - bar_h / 2))
        met.add(Vh, Fh, "bf_black_satin", Mp)
        # sloped arm
        dy, dz = shield_out, -shield_drop
        ln = math.hypot(dy, dz)
        ang = math.atan2(dz, dy)
        Va, Fa = rbox(bar_t, ln + 0.01, bar_h * 0.8, 0.0015, 1, (0, 0, 0))
        Ma = Mp @ mat4((0, d_sh, shelf_z - 0.006 - bar_h / 2), 0.0) @ mat4((0, 0, 0), 0.0, rx=ang) @ \
            mat4((0, ln / 2, -0.004), 0.0)
        met.add(Va, Fa, "bf_black_satin", Ma)
        # glass clamps (shelf at the post and at the front edge)
        for oy in (0.0, d_sh - 0.03):
            met.add(*rbox(0.03, 0.03, 0.022, 0.002, 1, (0, oy, shelf_z + 0.001)), "bf_black_satin", Mp)
    # glass per bay
    for i in range(nb):
        s0, s1 = ss[i] + gap + post_w / 2, ss[i + 1] - gap - post_w / 2
        a0 = path_frame(path, s0, shelf_back_o)[0]
        a1 = path_frame(path, s1, shelf_back_o)[0]
        b0 = path_frame(path, s0, shelf_front_o)[0]
        b1 = path_frame(path, s1, shelf_front_o)[0]
        c0 = path_frame(path, s0, sh_lo_o)[0]
        c1 = path_frame(path, s1, sh_lo_o)[0]
        z0 = shelf_z - glass_t / 2
        _slab(gl, [(a0.x, a0.y, z0), (a1.x, a1.y, z0), (b1.x, b1.y, z0), (b0.x, b0.y, z0)], glass_t,
              "bf_glass", "bf_glass_edge", normal=(0, 0, 1))
        nn = path_frame(path, (s0 + s1) / 2, 0.0)[2]
        _slab(gl, [(b0.x, b0.y, z0 - 0.002), (b1.x, b1.y, z0 - 0.002), (c1.x, c1.y, sh_lo_z), (c0.x, c0.y, sh_lo_z)],
              glass_t, "bf_glass", "bf_glass_edge", normal=(-nn.x, -nn.y, -0.5))
    if ends:
        for s, sgn in ((0.0, 1.0), (L, -1.0)):
            q, t2, n2 = path_frame(path, s, 0.0)
            pts = [(shelf_back_o, zt + 0.03), (shelf_back_o, shelf_z - 0.02), (shelf_front_o, shelf_z - 0.02),
                   (sh_lo_o, sh_lo_z), (sh_lo_o, zt + 0.03)]
            V = []
            for (o, z) in pts:
                p = q + n2 * o - t2 * sgn * 0.012
                V.append((p.x, p.y, z))
            V = np.array(V)
            tv = np.array([t2.x, t2.y, 0.0]) * sgn * glass_t
            VV = np.concatenate([V, V + tv])
            n = len(pts)
            F = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
            F += [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)]
            if sgn < 0:
                F = [f[::-1] for f in F]
            gl.add(VV, F, "bf_glass", fmat=["bf_glass", "bf_glass"] + ["bf_glass_edge"] * n)
            # two standoff clamps on the counter
            for o in (shelf_back_o + 0.05, sh_lo_o - 0.04):
                p = q + n2 * o - t2 * sgn * 0.012
                met.add(*rbox(0.03, 0.03, 0.04, 0.003, 1, (p.x, p.y, zt + 0.02)), "bf_black_satin")
    met.finish(f"{name}.frame", collection, root, sharp_angle=30)
    gl.finish(f"{name}.glass", collection, root, smooth=False)
    root["shelf_z"] = shelf_z
    root["shelf_mid_o"] = (shelf_back_o + shelf_front_o) / 2
    return root


# ==========================================================================================================
# generic serveware shapes
# ==========================================================================================================
def rrect(w, d, rc, nc=5):
    """Rounded-rectangle ring (CCW), fixed point count 4*(nc+1). w or d == 0 -> degenerate (pole)."""
    rc = max(0.0, min(rc, w / 2 - 1e-6 if w > 0 else 0, d / 2 - 1e-6 if d > 0 else 0))
    pts = []
    for k, (cx, cy, a0) in enumerate(((w / 2 - rc, d / 2 - rc, 0.0), (-w / 2 + rc, d / 2 - rc, 90.0),
                                      (-w / 2 + rc, -d / 2 + rc, 180.0), (w / 2 - rc, -d / 2 + rc, 270.0))):
        for j in range(nc + 1):
            a = math.radians(a0 + 90.0 * j / nc)
            pts.append((cx + rc * math.cos(a), cy + rc * math.sin(a)))
    return pts


def loft(rings, nc=5):
    """Loft of rounded-rect rings [(w, d, rc, z), ...] walked like a lathe profile (bottom->top = outward
    normals). w == 0 -> pole vertex."""
    V, rows = [], []
    S = 4 * (nc + 1)
    for (w, d, rc, z) in rings:
        if w <= 0:
            rows.append([len(V)])
            V.append((0.0, 0.0, z))
            continue
        row = []
        for (x, y) in rrect(w, d, rc, nc):
            row.append(len(V))
            V.append((x, y, z))
        rows.append(row)
    F = []
    for i in range(len(rows) - 1):
        A, B = rows[i], rows[i + 1]
        if len(A) == 1 and len(B) == 1:
            continue
        if len(A) == 1:
            F += [(A[0], B[(j + 1) % S], B[j]) for j in range(S)]
        elif len(B) == 1:
            F += [(A[j], A[(j + 1) % S], B[0]) for j in range(S)]
        else:
            F += [(A[j], A[(j + 1) % S], B[(j + 1) % S], B[j]) for j in range(S)]
    return np.array(V), F


def tray(w, d, h, rc=0.02, t=0.002, taper=0.01, flange=0.0, flange_drop=0.0, nc=5):
    """Open tray / pan: outer skin, optional rolled rim flange, inner skin (walls taper inward by `taper`)."""
    wb, db = w - 2 * taper, d - 2 * taper
    rings = [(0, 0, 0, 0.0), (wb - 0.01, db - 0.01, max(rc - taper - 0.005, 0.002), 0.0),
             (wb, db, max(rc - taper, 0.003), 0.004), (w, d, rc, h - 0.002)]
    if flange > 0:
        rings += [(w + 2 * flange, d + 2 * flange, rc + flange, h - 0.002 - flange_drop),
                  (w + 2 * flange + 0.002, d + 2 * flange + 0.002, rc + flange, h - flange_drop * 0.5),
                  (w + 2 * flange, d + 2 * flange, rc + flange, h)]
    else:
        rings += [(w, d, rc, h)]
    rings += [(w - 2 * t, d - 2 * t, max(rc - t, 0.002), h), (wb - 2 * t, db - 2 * t, max(rc - taper - t, 0.002), t + 0.004),
              (wb - 2 * t - 0.01, db - 2 * t - 0.01, max(rc - taper - t - 0.005, 0.002), t), (0, 0, 0, t)]
    return loft(rings, nc)


def bowl_profile(R_rim, depth, t=0.006, foot_r=None, foot_h=0.008, n=14, flare=0.0):
    """Spherical-cap bowl profile (r, z) for lathe; returns profile and the cap sphere (centre z, radius) of the
    INNER surface for packing."""
    Rc = (R_rim ** 2 + depth ** 2) / (2 * depth)
    zc = Rc + t                                      # inner sphere centre (inner floor at z = t)
    foot_r = foot_r or R_rim * 0.45
    prof = [(0.0, 0.0), (foot_r - 0.004, 0.0), (foot_r, 0.002), (foot_r, foot_h)]
    # outer surface (sphere radius Rc + t)
    a_end = math.asin(min(0.999, R_rim / Rc))
    for i in range(n + 1):
        a = a_end * i / n
        r = (Rc + t) * math.sin(a)
        z = zc - (Rc + t) * math.cos(a)
        if r > foot_r + 0.002 and z > foot_h:
            prof.append((r + flare * (i / n) ** 3, z))
    zr = zc - Rc * math.cos(a_end)
    prof.append((R_rim + t * 0.5 + flare, zr + t * 0.3))         # rounded rim
    prof.append((R_rim + flare * 0.9, zr + t * 0.55))
    for i in range(n, -1, -1):
        a = a_end * i / n
        r = Rc * math.sin(a)
        z = zc - Rc * math.cos(a)
        prof.append((r + flare * (i / n) ** 3 * 0.95, z))
    prof[-1] = (0.0, t)
    return prof, (zc, Rc, zr)


def pack(radii, rng, contain, z0, spread, fixed=None, iters=320, g=0.0025, stack=0.6, init_box=None):
    """Tiny position-based 'drop and settle' sim for spheres. contain(P, R) -> corrected P (vectorised).
    fixed: (P, R) obstacles that do not move. Returns (N,3) centres."""
    R = np.asarray(radii, float)
    N = len(R)
    P = np.zeros((N, 3))
    per_layer = max(1, int(0.75 * (spread / max(R.mean(), 1e-4)) ** 2))
    if init_box is not None:
        per_layer = max(1, int(0.6 * init_box[0] * init_box[1] / (4 * R.mean() ** 2)))
    for i in range(N):
        a = rng.uniform(0, TAU)
        rr = spread * math.sqrt(rng.random())
        xy = (rr * math.cos(a), rr * math.sin(a)) if init_box is None else \
            (rng.uniform(-0.5, 0.5) * init_box[0], rng.uniform(-0.5, 0.5) * init_box[1])
        P[i] = (xy[0], xy[1], z0 + (i // per_layer) * 2.0 * R.mean() * max(stack, 0.6)
                + rng.uniform(0, R.mean()))
    if fixed is not None and len(fixed[0]):
        FP, FR = np.asarray(fixed[0], float), np.asarray(fixed[1], float)
    else:
        FP, FR = np.zeros((0, 3)), np.zeros(0)
    for it in range(iters):
        P[:, 2] -= g * (1.0 - it / iters) + 0.0002
        for _ in range(2):
            D = P[:, None, :] - P[None, :, :]
            dist = np.linalg.norm(D, axis=2) + np.eye(N)
            ov = (R[:, None] + R[None, :]) - dist
            np.fill_diagonal(ov, 0)
            ov = np.clip(ov, 0, None)
            push = (D / dist[:, :, None]) * (ov[:, :, None] * 0.5)
            P += push.sum(axis=1) * 0.8
            if len(FR):
                D2 = P[:, None, :] - FP[None, :, :]
                d2 = np.linalg.norm(D2, axis=2) + 1e-9
                ov2 = np.clip((R[:, None] + FR[None, :]) - d2, 0, None)
                P += ((D2 / d2[:, :, None]) * ov2[:, :, None]).sum(axis=1)
            P = contain(P, R)
    return P


def contain_bowl(zc, Rc, zr, r_heap):
    def f(P, R):
        c = np.array([0, 0, zc])
        D = P - c
        d = np.linalg.norm(D, axis=1)
        below = P[:, 2] < zr + 0.01
        lim = Rc - R
        bad = below & (d > lim)
        P[bad] = c + D[bad] / d[bad, None] * lim[bad, None]
        # heap above the rim stays within r_heap
        rho = np.linalg.norm(P[:, :2], axis=1)
        lim2 = np.where(below, 1e9, r_heap - R)
        bad = rho > lim2
        P[bad, :2] *= (lim2[bad] / rho[bad])[:, None]
        return P
    return f


def contain_box(w, d, z_floor):
    def f(P, R):
        P[:, 0] = np.clip(P[:, 0], -w / 2 + R, w / 2 - R)
        P[:, 1] = np.clip(P[:, 1], -d / 2 + R, d / 2 - R)
        P[:, 2] = np.maximum(P[:, 2], z_floor + R)
        return P
    return f


# ==========================================================================================================
# fruit & produce
# ==========================================================================================================
def apple_mesh(rng, R=None):
    R = R or rng.uniform(0.034, 0.041)
    hs = rng.uniform(0.86, 0.95)
    lob = rng.uniform(0.01, 0.03)
    ph = rng.uniform(0, TAU)
    nz = Noise3(rng.randrange(1 << 30), n=8, f0=20, f1=60)
    prof = []
    nv = 18
    for i in range(nv + 1):
        th = math.pi * i / nv
        r = R * math.sin(th) * (1.0 - 0.09 * math.cos(th))
        z = -R * hs * math.cos(th)
        z -= 0.30 * R * math.exp(-((math.pi - th) / 0.42) ** 2)        # stem cavity
        z += 0.16 * R * math.exp(-(th / 0.40) ** 2)                    # calyx basin
        prof.append((r, z))
    prof[0] = (0.0, prof[0][1])
    prof[-1] = (0.0, prof[-1][1])

    def rf(a, z, r):
        wgt = min(1.0, max(0.0, 0.3 - z / R))
        return 1.0 + lob * math.cos(5 * (a + ph)) * wgt + 0.012 * nz(np.array([[math.cos(a) * r, math.sin(a) * r, z]]))[0]
    V, F = lathe(prof, 28, rf)
    ztop = prof[-1][1]
    sl = rng.uniform(0.012, 0.022)
    bend = rng.uniform(-0.5, 0.5)
    sp = np.array([(0.0, bend * 0.004 * (k / 5) ** 2, ztop + sl * k / 5) for k in range(6)])
    Vs, Fs = tube(sp, np.linspace(0.0019, 0.0012, 6), sides=6)
    return (V, F), (Vs, Fs), R * hs


def orange_mesh(rng, R=None, lemon=False):
    R = R or (rng.uniform(0.026, 0.030) if lemon else rng.uniform(0.036, 0.041))
    nz = Noise3(rng.randrange(1 << 30), n=8, f0=10, f1=40)
    prof = []
    nv = 18
    el = rng.uniform(1.25, 1.4) if lemon else rng.uniform(0.9, 0.96)
    for i in range(nv + 1):
        th = math.pi * i / nv
        r = R * math.sin(th) ** (0.9 if lemon else 1.0)
        z = -R * el * math.cos(th)
        if lemon:
            z -= 0.18 * R * math.exp(-(th / 0.22) ** 2)                 # nibs
            z += 0.18 * R * math.exp(-((math.pi - th) / 0.22) ** 2)
        prof.append((r, z))

    def rf(a, z, r):
        return 1.0 + 0.015 * nz(np.array([[math.cos(a) * R, math.sin(a) * R, z]]))[0]
    V, F = lathe(prof, 28, rf)
    return (V, F), R * el


def banana_bunch(acc, M4, rng, n=4):
    """A hand of bananas: n curved, ridged fingers joined at a woody crown."""
    crown = np.array([0.0, 0.0, 0.0])
    rnd = rng.random()
    for k in range(n):
        spread = (k - (n - 1) / 2) * 0.33
        Rc = rng.uniform(0.13, 0.16)
        span = rng.uniform(1.0, 1.2)
        N = 28
        P_, radii = [], []
        for i in range(N + 1):
            u = i / N
            a = -0.25 + span * u
            # finger curves upward (banana smile), lies roughly along +x
            x = Rc * math.sin(a) + 0.02
            z = Rc * (1 - math.cos(a)) * 0.9 - 0.012
            P_.append((x, 0.0, z))
            neck = min(1.0, u / 0.18)
            tip = min(1.0, (1 - u) / 0.12)
            rr = 0.0175 * (0.32 + 0.68 * math.sin(min(neck, 1.0) * math.pi / 2)) * (0.35 + 0.65 * math.sqrt(max(tip, 0)))
            radii.append((rr, rr * 0.92))
        prof = []
        for j in range(15):
            ph = TAU * j / 15
            r = 1.0 - 0.05 * math.cos(5 * ph) ** 2
            prof.append((r * math.cos(ph), r * math.sin(ph)))
        V, F = tube(np.array(P_), np.array(radii), profile=prof, up=(0, 0, 1))
        S = len(prof)
        loc = np.zeros_like(V)
        loc[:, 0] = np.concatenate([np.repeat((np.arange(N + 1) / N - 0.5) * 0.22, S), [-0.11, 0.11]])
        loc[:, 1:] = V[:, 1:]
        Mk = M4 @ mat4((0, 0, 0), spread, rx=rng.uniform(-0.12, 0.12)) @ mat4((0, 0, 0.004 * (k % 2)), 0.0)
        acc.add(V, F, "bf_banana", Mk, rand=rnd, loc=loc)
    Vc, Fc = rbox(0.025, 0.03, 0.02, 0.006, 2, (-0.005, 0, 0.0))
    acc.add(Vc, Fc, "bf_banana_end", M4, rand=rnd)
    sp = np.array([(-0.01, 0, 0.0), (-0.03, 0, 0.004), (-0.045, 0, 0.012)])
    acc.add(*tube(sp, 0.007, 8), "bf_banana_end", M4, rand=rnd)


def fruit_bowl(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=1, diameter=0.40, depth=0.105,
               kinds=(("apple_green", 14),), bananas=False, bowl_material="bf_wood_bowl", name="fruit_bowl"):
    """Turned wooden bowl heaped with fruit, settled by a drop-and-pack sim. kinds: (('apple_green', n),
    ('apple_red', n), ('orange', n), ('lemon', n)). bananas=True lays a hand across the top."""
    rng = random.Random(seed)
    root = _root(name, location, rotation_z, collection)
    prof, (zc, Rc, zr) = bowl_profile(diameter / 2, depth, t=0.009, foot_h=0.012, flare=0.004)
    acc = Acc()
    acc.add(*lathe(prof, 64), bowl_material)
    items = []
    for kind, n in kinds:
        items += [kind] * n
    rng.shuffle(items)
    meshes, radii = [], []
    for kind in items:
        if kind.startswith("apple"):
            body, stem, hr = apple_mesh(rng)
            meshes.append((kind, body, stem))
            radii.append(max(hr, 0.036) * 0.98)
        else:
            body, hr = orange_mesh(rng, lemon=(kind == "lemon"))
            meshes.append((kind, body, None))
            radii.append(0.028 if kind == "lemon" else hr * 0.98)
    P_ = pack(radii, rng, contain_bowl(zc, Rc, zr, diameter / 2 * 0.72), zr * 0.6, diameter * 0.3)
    for (kind, body, stem), p in zip(meshes, P_):
        rnd = rng.random()
        if kind == "lemon":
            R = rot_from_to((0, 0, 1), (math.cos(rng.uniform(0, TAU)), math.sin(rng.uniform(0, TAU)),
                                        rng.uniform(-0.3, 0.3)))
        else:
            tilt = rng.uniform(0, 0.7)
            az = rng.uniform(0, TAU)
            R = rot_from_to((0, 0, 1), (math.sin(tilt) * math.cos(az), math.sin(tilt) * math.sin(az),
                                        math.cos(tilt))) @ mat4((0, 0, 0), rng.uniform(0, TAU))[:3, :3]
        Mf = m4(R, p)
        mat = {"apple_green": "bf_apple_green", "apple_red": "bf_apple_red", "orange": "bf_orange",
               "lemon": "bf_lemon"}[kind]
        acc.add(*body, mat, Mf, rand=rnd)
        if stem is not None:
            acc.add(*stem, "bf_apple_stem", Mf, rand=rnd)
    if bananas:
        top = P_[:, 2].max() if len(P_) else zr
        banana_bunch(acc, mat4((0.0, -0.03, top + 0.01), rng.uniform(-0.4, 0.4), rx=0.15), rng)
    acc.finish(f"{name}.mesh", collection, root, sharp_angle=60)
    return root


# ---------------------------------------------------------------------------------------- salads
def leaf_mesh(rng, L=None, nu=8, nv=6, ruffle=0.25, curl=0.6):
    """Torn salad leaf: tapered blade with frilly edge, crumple and curl. Returns V, F, loc (x 0..1 along,
    y -0.5..0.5 across)."""
    L = L or rng.uniform(0.045, 0.085)
    W = L * rng.uniform(0.5, 0.8)
    nz = Noise3(rng.randrange(1 << 30), n=10, f0=40, f1=160)
    V, loc = [], []
    for i in range(nu + 1):
        u = i / nu
        wid = W * (math.sin(math.pi * min(0.98, 0.15 + 0.85 * u)) ** 0.7)
        for j in range(nv + 1):
            v = j / nv - 0.5
            x = u * L
            y = v * wid * (1 + ruffle * 0.3 * math.sin(17 * u + 3 * v))
            z = curl * (y ** 2) / max(W, 1e-3) * 2.0
            p = np.array([[x, y, z]])
            z += 0.006 * nz(p)[0] * (0.3 + abs(v) * 1.4) + (0.012 * ruffle) * math.sin(40 * x + 9 * v) * abs(v)
            z += -0.15 * L * (u - 0.4) ** 2
            V.append((x, y, z))
            loc.append((u, v, 0.0))
    F = []
    for i in range(nu):
        for j in range(nv):
            a = i * (nv + 1) + j
            F.append((a, a + nv + 1, a + nv + 2, a + 1))
    # back faces (two-sided)
    n0 = len(V)
    V2 = [(x, y, z - 0.0006) for (x, y, z) in V]
    F += [tuple(i + n0 for i in f[::-1]) for f in F]
    return np.array(V + V2), F, np.array(loc + loc)


def cherry_tomato(rng):
    R = rng.uniform(0.011, 0.014)
    V, F = sphere(R, 16, 10, scale=(1, 1, rng.uniform(0.85, 0.95)))
    return V, F, R


def cucumber_slice(rng):
    r, t = rng.uniform(0.0155, 0.0175), rng.uniform(0.004, 0.006)
    prof = [(0, -t / 2), (r - 0.0008, -t / 2), (r, -t / 2 + 0.0008), (r, t / 2 - 0.0008), (r - 0.0008, t / 2), (0, t / 2)]
    V, F = lathe(prof, 24, lambda a, z, rr: 1 + 0.02 * math.cos(5 * a))
    return V, F


def salad_bowl(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=2, diameter=0.34, depth=0.10,
               leaves=110, tomatoes=12, cucumbers=12, bowl_material="bf_porcelain", tongs=True, name="salad_bowl"):
    """Wide porcelain bowl of mixed leaves (green / pale-ribbed / red-leaf / dark), with cherry tomatoes and
    cucumber coins settled on top, and steel serving tongs resting on the rim."""
    rng = random.Random(seed)
    root = _root(name, location, rotation_z, collection)
    prof, (zc, Rc, zr) = bowl_profile(diameter / 2, depth, t=0.006, foot_h=0.01)
    acc = Acc()
    acc.add(*lathe(prof, 64), bowl_material)
    proxy_r = [rng.uniform(0.018, 0.026) for _ in range(leaves)]
    Pp = pack(proxy_r, rng, contain_bowl(zc, Rc, zr, diameter / 2 * 0.8), 0.04, diameter * 0.3, iters=260)
    for p in Pp:
        V, F, loc = leaf_mesh(rng)
        R = rand_rot(rng)
        R = rot_from_to(R[:, 2], (R[0, 2] * 0.4, R[1, 2] * 0.4, abs(R[2, 2]) + 0.4)) @ R
        acc.add(V - [0.03, 0, 0], F, "bf_lettuce", m4(R, p), rand=rng.random(), loc=loc)
    top_r = [rng.uniform(0.011, 0.014) for _ in range(tomatoes)] + [0.012] * cucumbers
    Pt = pack(top_r, rng, contain_bowl(zc, Rc, zr, diameter / 2 * 0.7), Pp[:, 2].max() + 0.02, diameter * 0.28,
              fixed=(Pp, np.array(proxy_r) * 0.85), iters=200)
    for k, p in enumerate(Pt):
        if k < tomatoes:
            V, F, R0 = cherry_tomato(rng)
            acc.add(V, F, "bf_tomato", m4(rand_rot(rng), p), rand=rng.random())
        else:
            V, F = cucumber_slice(rng)
            tilt = rng.uniform(0, 0.9)
            az = rng.uniform(0, TAU)
            R = rot_from_to((0, 0, 1), (math.sin(tilt) * math.cos(az), math.sin(tilt) * math.sin(az), math.cos(tilt)))
            acc.add(V, F, "bf_cucumber", m4(R, p - [0, 0, 0.006]), rand=rng.random())
    if tongs:
        _tongs(acc, mat4((diameter * 0.15, -diameter * 0.05, zr + 0.005), 0.4, ry=-0.25))
    acc.finish(f"{name}.mesh", collection, root, sharp_angle=60)
    return root


def _tongs(acc, M4, L=0.24):
    """Spring tongs: two flat steel arms joined at a rounded loop, scalloped grips."""
    for side in (-1, 1):
        pts = []
        for i in range(17):
            u = i / 16
            x = -L / 2 + L * u
            y = side * (0.004 + 0.012 * u ** 1.4)
            z = 0.012 * math.sin(math.pi * u) * 0.3
            pts.append((x, y, z))
        V, F = tube(np.array(pts), np.array([(0.0012, 0.008)] * 17), sides=8, up=(0, 1, 0))
        acc.add(V, F, "bf_steel_polished", M4)
    V, F = tube(np.array([(-L / 2 - 0.008 * math.sin(a), 0.004 * math.cos(a) * 1.4, 0) for a in np.linspace(0, math.pi, 9)]),
                (0.0012, 0.008), sides=8, up=(0, 0, 1))
    acc.add(V, F, "bf_steel_polished", M4)


def fruit_salad_bowl(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=3, diameter=0.28, depth=0.10,
                     pieces=230, name="fruit_salad_bowl"):
    """Glass bowl of cut fruit: melon and honeydew cubes, pineapple chunks, grapes, blueberries,
    strawberries - the glass walls show the layers."""
    rng = random.Random(seed)
    root = _root(name, location, rotation_z, collection)
    prof, (zc, Rc, zr) = bowl_profile(diameter / 2, depth, t=0.005, foot_h=0.008)
    acc = Acc()
    kinds = []
    for _ in range(pieces):
        q = rng.random()
        kinds.append("melon_o" if q < 0.25 else "melon_g" if q < 0.45 else "pine" if q < 0.6 else
                     "grape" if q < 0.78 else "blue" if q < 0.9 else "straw")
    rad = {"melon_o": 0.012, "melon_g": 0.012, "pine": 0.011, "grape": 0.009, "blue": 0.006, "straw": 0.012}
    P_ = pack([rad[k] for k in kinds], rng, contain_bowl(zc, Rc, zr, diameter / 2 * 0.65), 0.03, diameter * 0.3,
              iters=260)
    for k, p in zip(kinds, P_):
        R = rand_rot(rng)
        rr = rng.random()
        if k in ("melon_o", "melon_g", "pine"):
            s = rng.uniform(0.016, 0.022)
            V, F = rbox(s, s * rng.uniform(0.8, 1.1), s * rng.uniform(0.7, 1.0), 0.0025, 2)
            nz = Noise3(rng.randrange(1 << 30), n=6, f0=60, f1=200)
            V = V * (1 + 0.04 * nz(V))[:, None]
            acc.add(V, F, {"melon_o": "bf_melon_orange", "melon_g": "bf_melon_green", "pine": "bf_pineapple"}[k],
                    m4(R, p), rand=rr)
        elif k == "grape":
            V, F = sphere(0.0095, 14, 8, scale=(1, 1, 1.18))
            acc.add(V, F, "bf_grape", m4(R, p), rand=rr)
        elif k == "blue":
            V, F = sphere(0.0062, 12, 7, scale=(1, 1, 0.85),
                          rfun=lambda a, z, r: 1 - 0.25 * math.exp(-((z - 0.0052) / 0.0012) ** 2))
            acc.add(V, F, "bf_berry_blue", m4(R, p), rand=rr)
        else:
            prof_s = [(0, -0.016)] + [(0.0125 * math.sin(math.pi * 0.5 * (i / 8)) ** 0.8, -0.016 + 0.022 * i / 8)
                                      for i in range(1, 9)] + [(0.004, 0.0075), (0, 0.007)]
            V, F = lathe(prof_s, 18)
            acc.add(V, F, "bf_strawberry", m4(R, p), rand=rr)
    acc.add(*lathe(prof, 64), "bf_glass_cup")
    acc.finish(f"{name}.mesh", collection, root, sharp_angle=60)
    return root


# ==========================================================================================================
# hot food: roll-top chafing dish
# ==========================================================================================================
def _food_eggs(acc, w, d, z0, rng, curds=260):
    """Soft scrambled eggs: a lumpy base layer plus a few hundred folded curds (flattened, creased blobs)."""
    n1 = Noise3(rng.randrange(1 << 30), n=14, f0=25, f1=90)

    def h(X, Y):
        P_ = np.stack([X.ravel(), Y.ravel(), np.zeros(X.size)], 1)
        a = n1(P_).reshape(X.shape)
        return 0.006 * (1 - (2 * X / w) ** 6) * (1 - (2 * Y / d) ** 6) + 0.004 * a
    V, F = heightfield(w, d, 60, 38, h, z0)
    acc.add(V, F, "bf_egg")
    for _ in range(curds):
        r = rng.uniform(0.008, 0.02)
        nz = Noise3(rng.randrange(1 << 30), n=8, f0=120, f1=400)
        V, F = sphere(r, 14, 8, scale=(1.0, rng.uniform(0.6, 1.0), rng.uniform(0.3, 0.5)))
        V = V * (1 + 0.22 * nz(V))[:, None]
        x, y = rng.uniform(-w / 2 + r, w / 2 - r), rng.uniform(-d / 2 + r, d / 2 - r)
        zz = z0 + 0.006 * (1 - (2 * x / w) ** 6) * (1 - (2 * y / d) ** 6) + rng.uniform(0.002, 0.009)
        R = mat4((0, 0, 0), rng.uniform(0, TAU), rx=rng.uniform(-0.5, 0.5), ry=rng.uniform(-0.5, 0.5))
        acc.add(V, F, "bf_egg", m4(R[:3, :3], (x, y, zz)), rand=rng.random())


def _food_potatoes(acc, w, d, z0, rng, n=230):
    R = [rng.uniform(0.012, 0.016) for _ in range(n)]
    P_ = pack(R, rng, contain_box(w, d, z0), z0 + 0.02, min(w, d) * 0.5, iters=200, g=0.003, stack=0.15,
              init_box=(w, d))
    for p, r in zip(P_, R):
        V, F = rbox(r * 1.9, r * 1.7, r * 1.5, r * 0.45, 2)
        nz = Noise3(rng.randrange(1 << 30), n=8, f0=80, f1=300)
        V = V * (1 + 0.06 * nz(V))[:, None]
        acc.add(V, F, "bf_potato", m4(rand_rot(rng), p), rand=rng.random())


def _food_sausages(acc, w, d, z0, rng):
    rows = int(d // 0.03)
    for i in range(rows):
        y = -d / 2 + 0.02 + i * (d - 0.04) / max(1, rows - 1)
        x = -w / 2 + 0.02
        while x < w / 2 - 0.12:
            L = rng.uniform(0.095, 0.11)
            r = rng.uniform(0.011, 0.013)
            bend = rng.uniform(-0.01, 0.01)
            P_ = np.array([(x + L * u, y + bend * math.sin(math.pi * u) + rng.uniform(-0.003, 0.003) * 0,
                            z0 + r + 0.002 + (i % 2) * 0.003) for u in np.linspace(0, 1, 12)])
            rad = [r * math.sqrt(max(0.05, 1 - (max(0, abs(u - 0.5) - 0.38) / 0.12) ** 2)) for u in np.linspace(0, 1, 12)]
            V, F = tube(P_, rad, sides=12)
            acc.add(V, F, "bf_sausage", rand=rng.random())
            x += L + rng.uniform(0.004, 0.012)


def _food_oatmeal(acc, w, d, z0, rng):
    n1 = Noise3(rng.randrange(1 << 30), n=10, f0=10, f1=40)
    V, F = heightfield(w, d, 60, 40, lambda X, Y: 0.004 * n1(np.stack([X.ravel(), Y.ravel(), 0 * X.ravel()], 1)).reshape(X.shape), z0)
    acc.add(V, F, "bf_oatmeal")
    for _ in range(40):
        V, F = sphere(0.004, 8, 5, scale=(1.4, 1, 0.6))
        acc.add(V, F, "bf_raisin", m4(rand_rot(rng), (rng.uniform(-w / 2, w / 2) * 0.9, rng.uniform(-d / 2, d / 2) * 0.9, z0 + 0.003)))


def serving_spoon(acc, M4, L=0.30, slotted=False):
    h = [(x, 0, 0.012 * (x / L) ** 2 + (0.01 if x > L * 0.7 else 0) * ((x - L * 0.7) / (L * 0.3)) ** 2)
         for x in np.linspace(0.04, L, 14)]
    acc.add(*tube(np.array(h), np.linspace(0.0035, 0.005, 14), sides=8), "bf_steel_polished", M4)
    # half ellipsoid shell, open at the top
    prof = [(0, -0.016), (0.02, -0.014), (0.032, -0.007), (0.036, 0.0), (0.0345, 0.0005), (0.03, -0.0065),
            (0.019, -0.0125), (0, -0.0145)]
    Vb, Fb = lathe(prof, 20)
    Vb[:, 0] *= 1.25
    acc.add(Vb, Fb, "bf_steel_polished", M4 @ mat4((0.0, 0, 0.0), 0.0))


def chafing_dish(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=4, food="eggs", open_deg=88.0,
                 length=0.62, width=0.38, axis_z=0.265, lid_r=0.192, spoon=True, name="chafer"):
    """Roll-top chafing dish (GN 1/1): open wire stand with two fuel cups, water pan with a curved back that
    the lid rolls around, a GN food pan with rolled rim and real food (eggs | potatoes | sausages | oatmeal),
    a half-cylinder lid with end caps, hub bosses and a front handle, opened `open_deg` about its own axis."""
    rng = random.Random(seed)
    root = _root(name, location, rotation_z, collection)
    acc = Acc()
    hl, hw = length / 2, width / 2
    # --- stand: 4 legs, bottom rails, side arms up to the hubs
    for sx in (-1, 1):
        for sy in (-1, 1):
            leg = np.array([(sx * (hl - 0.01), sy * (hw - 0.02), 0.0), (sx * (hl - 0.01), sy * (hw - 0.02), 0.17)])
            acc.add(*tube(leg, 0.0065, 10), "bf_steel")
            V, F = lathe([(0, 0), (0.012, 0), (0.012, 0.006), (0.007, 0.01), (0, 0.01)], 14)
            acc.add(V + [sx * (hl - 0.01), sy * (hw - 0.02), 0], F, "bf_black_matte")
        acc.add(*tube(np.array([(sx * (hl - 0.01), -hw + 0.02, 0.03), (sx * (hl - 0.01), hw - 0.02, 0.03)]), 0.005, 8),
                "bf_steel")
        arm = np.array([(sx * (hl - 0.01), -hw + 0.02, 0.17), (sx * (hl - 0.005), -0.06, 0.20),
                        (sx * (hl + 0.012), 0.0, axis_z), (sx * (hl - 0.005), hw - 0.02, 0.17)])
        acc.add(*tube(arm, 0.0055, 10, cap0=False, cap1=False), "bf_steel")
    for sy in (-1, 1):
        acc.add(*tube(np.array([(-hl + 0.01, sy * (hw - 0.02), 0.03), (hl - 0.01, sy * (hw - 0.02), 0.03)]), 0.005, 8),
                "bf_steel")
    # top ring the water pan sits in (with corner gussets)
    ring = [(-hl + 0.01, -hw + 0.02), (hl - 0.01, -hw + 0.02), (hl - 0.01, hw - 0.02), (-hl + 0.01, hw - 0.02)]
    for i in range(4):
        a_, b_ = ring[i], ring[(i + 1) % 4]
        acc.add(*tube(np.array([(a_[0], a_[1], 0.172), (b_[0], b_[1], 0.172)]), 0.0055, 10), "bf_steel")
        V, F = sphere(0.0075, 12, 6)
        acc.add(V, F, "bf_steel", mat4((a_[0], a_[1], 0.172)))
    for fx in (-0.14, 0.14):
        V, F = lathe([(0, 0.03), (0.03, 0.03), (0.032, 0.075), (0.029, 0.075), (0.027, 0.07), (0, 0.07)], 20)
        acc.add(V + [fx, 0, 0], F, "bf_steel_dark")
    # --- water pan: rounded box front, curved back (follows the lid axis circle)
    rb = hw - 0.012
    sec = [(-rb, axis_z), (-rb, 0.185), (-rb + 0.012, 0.175)]
    a0 = math.asin((0.175 - axis_z) / rb)
    for k in range(12):
        a = a0 + (math.pi / 2 - a0) * 0 + (0 - a0) * k / 11
        sec.append((rb * math.cos(a), axis_z + rb * math.sin(a)))
    sec.append((rb, axis_z))
    sec2 = [(y, z) for (y, z) in sec]
    xs = (-hl + 0.035, hl - 0.035)
    Vw, Fw = [], []
    n = len(sec2)
    for xi, x in enumerate(xs):
        for (y, z) in sec2:
            Vw.append((x, y, z))
    for k in range(n - 1):
        Fw.append((k, k + 1, n + k + 1, n + k))
    Fw.append(tuple(range(n))[::-1])
    Fw.append(tuple(range(n, 2 * n)))
    acc.add(np.array(Vw), [f[::-1] for f in Fw[:-2]] + Fw[-2:], "bf_steel")
    # --- food pan GN 1/1 (530 x 325) with rolled rim sitting on the water pan
    fw, fd, fh = 0.53, 0.325, 0.065
    Vp, Fp = tray(fw - 0.02, fd - 0.02, fh, rc=0.02, t=0.0012, taper=0.008, flange=0.012, flange_drop=0.006)
    acc.add(Vp, Fp, "bf_steel", mat4((0, 0, axis_z - fh)))
    zf = axis_z - fh + 0.008
    if food == "eggs":
        _food_eggs(acc, fw - 0.05, fd - 0.05, zf + 0.03, rng)
    elif food == "potatoes":
        _food_potatoes(acc, fw - 0.06, fd - 0.06, zf, rng)
    elif food == "sausages":
        _food_sausages(acc, fw - 0.05, fd - 0.05, zf, rng)
    elif food == "oatmeal":
        _food_oatmeal(acc, fw - 0.05, fd - 0.05, zf + 0.035, rng)
    if spoon:
        serving_spoon(acc, mat4((-0.02, -0.06, axis_z + 0.002), rng.uniform(2.6, 2.9), ry=-0.12))
    # --- roll-top lid: half cylinder + end caps, rotated about its own axis toward the back
    th0 = math.radians(open_deg)
    nseg = 32
    Vl, Fl = [], []
    lx = hl - 0.02
    for i in range(nseg + 1):
        th = th0 + math.pi * i / nseg
        for x in (-lx, lx):
            Vl.append((x, -lid_r * math.cos(th), axis_z + lid_r * math.sin(th)))
    for i in range(nseg):
        a = 2 * i
        Fl.append((a, a + 2, a + 3, a + 1))
    acc.add(np.array(Vl), Fl, "bf_steel_polished")
    for x, sgn in ((-lx, -1), (lx, 1)):
        Vc = [(x, 0.0, axis_z)] + [(x, -lid_r * math.cos(th0 + math.pi * i / nseg),
                                    axis_z + lid_r * math.sin(th0 + math.pi * i / nseg)) for i in range(nseg + 1)]
        Fc = [(0, i + 1, i + 2) if sgn > 0 else (0, i + 2, i + 1) for i in range(nseg)]
        acc.add(np.array(Vc), Fc, "bf_steel_polished")
        V, F = lathe([(0, 0), (0.028, 0), (0.028, 0.008), (0.02, 0.014), (0, 0.014)], 20)
        Rh = rot_from_to((0, 0, 1), (sgn, 0, 0))
        acc.add(V, F, "bf_black_satin", m4(Rh, (x, 0, axis_z)))
    # handle on the lid's leading edge
    th = th0
    hp = np.array([(-0.08, -(lid_r + 0.025) * math.cos(th), axis_z + (lid_r + 0.025) * math.sin(th)),
                   (0.08, -(lid_r + 0.025) * math.cos(th), axis_z + (lid_r + 0.025) * math.sin(th))])
    acc.add(*tube(hp, 0.009, 12), "bf_black_satin")
    for x in (-0.07, 0.07):
        bp = np.array([(x, -(lid_r + 0.001) * math.cos(th), axis_z + (lid_r + 0.001) * math.sin(th)),
                       (x, -(lid_r + 0.025) * math.cos(th), axis_z + (lid_r + 0.025) * math.sin(th))])
        acc.add(*tube(bp, 0.005, 8), "bf_steel_polished")
    acc.finish(f"{name}.mesh", collection, root, sharp_angle=40)
    return root


# ==========================================================================================================
# pastries
# ==========================================================================================================
def croissant_mesh(rng):
    """Crescent of rolled laminated dough: swept along an arc, segment bulges from the rolled triangle,
    spiral ridges, flat baked base."""
    Rc = rng.uniform(0.055, 0.068)
    span = rng.uniform(2.0, 2.4)
    N, S = 40, 16
    P_, rad = [], []
    for i in range(N + 1):
        u = i / N
        a = -span / 2 + span * u
        P_.append((Rc * math.sin(a), -Rc * math.cos(a) + Rc * 0.6, 0.0))
        rr = 0.005 + 0.025 * math.sin(math.pi * u) ** 1.2
        rad.append((rr, rr * 0.78))
    V, F = tube(np.array(P_), np.array(rad), sides=S, up=(0, 0, 1))
    body = V[:-2].reshape(N + 1, S, 3)
    ctr = np.array(P_)
    k_seg = rng.choice([5, 7])
    for i in range(N + 1):
        u = i / N
        for k in range(S):
            dv = body[i, k] - ctr[i]
            seg = 0.86 + 0.14 * abs(math.sin(math.pi * k_seg * u)) ** 0.6
            spiral = 1 + 0.05 * math.sin(TAU * (k / S + 3.5 * u))
            body[i, k] = ctr[i] + dv * seg * spiral
    V[:-2] = body.reshape(-1, 3)
    zmin = V[:, 2].min()
    V[:, 2] = np.maximum(V[:, 2], zmin + 0.004) - zmin - 0.004
    nz = Noise3(rng.randrange(1 << 30), n=8, f0=100, f1=300)
    V += 0.0012 * nz(V)[:, None] * np.array([0, 0, 1])
    loc = V.copy()
    return V, F, loc


def muffin_mesh(rng):
    r0, r1, h = 0.024, 0.031, 0.034
    liner = [(0, 0), (r0, 0)] + [(r0 + (r1 - r0) * i / 6, h * i / 6) for i in range(1, 7)] + \
            [(r1 - 0.0006, h), (r0 - 0.0006 + (r1 - r0) * 0.95, h * 0.95), (0, 0.003)]
    Vl, Fl = lathe(liner, 48, lambda a, z, r: 1 + 0.035 * abs(math.sin(12 * a)) * (z / h))
    nz = Noise3(rng.randrange(1 << 30), n=12, f0=60, f1=260)
    top = rng.uniform(0.02, 0.028)
    prof = [(r1 + 0.001, h - 0.004), (r1 + 0.006, h + 0.004)]
    for i in range(1, 9):
        th = (math.pi / 2) * i / 8
        prof.append(((r1 + 0.006) * math.cos(th), h + 0.004 + top * math.sin(th)))
    prof[-1] = (0.0, prof[-1][1])
    Vt, Ft = lathe(prof, 36)
    Vt = Vt + 0.004 * nz(Vt)[:, None] * (Vt[:, 2:3] > h)
    return (Vl, Fl), (Vt, Ft)


def pastry_tray(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=5, croissants=6, muffins=5,
                width=0.46, depth=0.30, riser=0.05, name="pastry_tray"):
    """White porcelain rectangular platter on an oak riser block, croissants on one side, muffins in
    pleated paper liners on the other, a pair of pastry tongs."""
    rng = random.Random(seed)
    root = _root(name, location, rotation_z, collection)
    acc = Acc()
    acc.add(*rbox(width - 0.04, depth - 0.06, riser, 0.004, 2, (0, 0, riser / 2)), "wood_cabinet_oak")
    acc.add(*tray(width, depth, 0.022, rc=0.03, t=0.005, taper=0.012, flange=0.01, flange_drop=0.002),
            "bf_porcelain", mat4((0, 0, riser)))
    z = riser + 0.006
    for i in range(croissants):
        V, F, loc = croissant_mesh(rng)
        x = -width / 2 + 0.075 + (i % 2) * 0.10
        y = -depth / 2 + 0.065 + (i // 2) * 0.085
        acc.add(V, F, "bf_pastry", mat4((x, y, z + (0.004 if i % 3 == 1 else 0)), rng.uniform(-0.5, 0.5) + (i % 2) * math.pi,
                                        rx=rng.uniform(-0.06, 0.06)), loc=loc, rand=rng.random())
    for j in range(muffins):
        (Vl, Fl), (Vt, Ft) = muffin_mesh(rng)
        x = 0.05 + (j % 2) * 0.075 + (0.035 if j >= 4 else 0)
        y = -depth / 2 + 0.06 + (j // 2) * 0.08
        M_ = mat4((x, y, z), rng.uniform(0, TAU))
        r = rng.random()
        acc.add(Vl, Fl, "bf_paper_liner", M_, rand=r)
        acc.add(Vt, Ft, "bf_muffin", M_, rand=r)
    _tongs(acc, mat4((width * 0.25, depth * 0.38, z + 0.02), 0.1, ry=-0.05), L=0.2)
    acc.finish(f"{name}.mesh", collection, root, sharp_angle=60)
    return root


# ==========================================================================================================
# plates, cups, glasses
# ==========================================================================================================
def plate_profile(R=0.135, t=0.005):
    return [(0, 0.0012), (R * 0.36, 0.0012), (R * 0.37, 0.0), (R * 0.40, 0.0), (R * 0.42, 0.004),
            (R * 0.70, 0.008), (R * 0.97, 0.020), (R, 0.0215), (R * 0.995, 0.0225), (R * 0.97, 0.0222),
            (R * 0.70, 0.0105), (R * 0.42, 0.0062), (0, 0.0062)]


def plate_stack(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=6, n=14, radius=0.135, name="plate_stack"):
    """A stack of white dinner plates (foot ring, well, rim) nesting at their real 7 mm pitch."""
    rng = random.Random(seed)
    root = _root(name, location, rotation_z, collection)
    acc = Acc()
    V, F = lathe(plate_profile(radius), 64)
    for i in range(n):
        acc.add(V, F, "bf_porcelain", mat4((rng.uniform(-0.0015, 0.0015), rng.uniform(-0.0015, 0.0015), i * 0.0071),
                                           rng.uniform(0, TAU)))
    acc.finish(f"{name}.mesh", collection, root, sharp_angle=50)
    return root


def cup_mesh(R=0.041, h=0.075, handle=True, t=0.0035):
    prof = [(0, 0), (R * 0.62, 0), (R * 0.66, 0.003), (R * 0.70, 0.006), (R * 0.95, h * 0.45), (R, h - 0.002),
            (R - 0.0015, h), (R - t, h - 0.002), (R - t - 0.0005, h * 0.45), (R * 0.62, t + 0.003), (0, t + 0.003)]
    V, F = lathe(prof, 40)
    out = [(V, F)]
    if handle:
        hp = [(R * 0.97 + 0.022 * math.sin(a), 0.0, h * 0.5 + 0.024 * math.cos(a)) for a in np.linspace(0.15, math.pi - 0.15, 14)]
        out.append(tube(np.array(hp), (0.004, 0.0028), sides=10))
    return out


def cup_stack(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=7, columns=3, per_column=5, saucers=8,
              name="cup_stack"):
    """Stackable porcelain coffee cups in columns (each nests ~22 mm into the one below) and a saucer stack."""
    rng = random.Random(seed)
    root = _root(name, location, rotation_z, collection)
    acc = Acc()
    parts = cup_mesh()
    for c in range(columns):
        x = (c - (columns - 1) / 2) * 0.095
        for k in range(per_column):
            M_ = mat4((x, 0.02, k * 0.053), rng.uniform(-0.3, 0.3) - math.pi / 2)
            for V, F in parts:
                acc.add(V, F, "bf_porcelain", M_)
    sp = [(0, 0.0), (0.035, 0.0), (0.037, 0.002), (0.06, 0.008), (0.075, 0.016), (0.074, 0.017), (0.059, 0.010),
          (0.036, 0.006), (0, 0.006)]
    V, F = lathe(sp, 48)
    for k in range(saucers):
        acc.add(V, F, "bf_porcelain", mat4((0.0, -0.11, k * 0.0105), 0.0))
    acc.finish(f"{name}.mesh", collection, root, sharp_angle=50)
    return root


def glass_stack(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=8, rows=2, cols=3, layers=2,
                name="glass_stack"):
    """Inverted juice tumblers on a black rubber bar mat, stacked two high."""
    root = _root(name, location, rotation_z, collection)
    acc = Acc()
    R, h = 0.036, 0.11
    prof = [(0, h), (R * 0.82, h), (R * 0.84, h - 0.003), (R, 0.003), (R - 0.0012, 0), (R - 0.0035, 0.0012),
            (R * 0.82 - 0.003, h - 0.008), (0, h - 0.008)]
    V, F = lathe(prof, 40)
    V[:, 2] = h - V[:, 2]
    F = [f[::-1] for f in F]
    acc.add(*rbox(cols * 0.08 + 0.02, rows * 0.08 + 0.02, 0.008, 0.002, 1, (0, 0, 0.004)), "bf_rubber")
    for r in range(rows):
        for c in range(cols):
            for l in range(layers):
                acc.add(V, F, "bf_glass_cup", mat4(((c - (cols - 1) / 2) * 0.08, (r - (rows - 1) / 2) * 0.08,
                                                     0.008 + l * (h - 0.022))))
    acc.finish(f"{name}.mesh", collection, root, sharp_angle=50)
    return root


# ==========================================================================================================
# coffee
# ==========================================================================================================
def coffee_machine(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=9, width=0.34, depth=0.52, height=0.62,
                   cup=True, name="coffee_machine"):
    """Original bean-to-cup machine: black satin body with brushed steel side cheeks, a touch screen with a
    blank drink-tile UI, a lit dispensing bay with a twin spout head + milk spout, a slotted drip tray,
    a smoked hopper lid with beans and a cup under the spout."""
    rng = random.Random(seed)
    root = _root(name, location, rotation_z, collection)
    acc = Acc()
    w, d, h = width, depth, height
    bay_w, bay_d, bay_z0, bay_z1 = w - 0.10, 0.14, 0.07, 0.30
    yb = -d / 2
    # body blocks around the dispensing bay
    acc.add(*rbox(w, d, bay_z0, 0.01, 2, (0, 0, bay_z0 / 2)), "bf_black_satin")
    acc.add(*rbox(w, d, h - bay_z1, 0.02, 3, (0, 0, (h + bay_z1) / 2)), "bf_black_satin")
    acc.add(*rbox(w, d - bay_d, bay_z1 - bay_z0 + 0.02, 0.004, 1, (0, bay_d / 2, (bay_z0 + bay_z1) / 2)), "bf_black_matte")
    for sx in (-1, 1):
        acc.add(*rbox((w - bay_w) / 2, bay_d + 0.01, bay_z1 - bay_z0 + 0.02, 0.004, 1,
                      (sx * (w / 2 - (w - bay_w) / 4), yb + bay_d / 2, (bay_z0 + bay_z1) / 2)), "bf_black_satin")
        acc.add(*rbox(0.004, d - 0.03, h - 0.04, 0.0015, 1, (sx * (w / 2 + 0.001), 0.0, h / 2)), "bf_steel")
    # screen (blank tiles) in a glass bezel
    Vs, Fs = rbox(0.17, 0.004, 0.115, 0.002, 1)
    acc.add(*rbox(0.19, 0.006, 0.135, 0.004, 2, (0, yb - 0.001, 0.47)), "bf_black_satin")
    acc.add(Vs, Fs, "bf_screen", mat4((0, yb - 0.004, 0.47)), loc=Vs)
    # status LED ring + two capacitive keys
    V, F = lathe([(0.009, 0), (0.011, 0), (0.011, 0.001), (0.009, 0.001)], 24)
    Rf = rot_from_to((0, 0, 1), (0, -1, 0))
    acc.add(V, F, "bf_led", m4(Rf, (0, yb - 0.001, 0.37)))
    # spout head + nozzles + milk spout; bay light
    acc.add(*rbox(0.09, 0.07, 0.03, 0.008, 2, (0, yb + 0.05, bay_z1 - 0.01)), "bf_steel_polished")
    for x in (-0.012, 0.012):
        V, F = lathe([(0, 0), (0.004, 0), (0.005, 0.012), (0.006, 0.014), (0, 0.014)], 14)
        acc.add(V, F, "bf_steel_polished", mat4((x, yb + 0.05, bay_z1 - 0.04)))
    V, F = lathe([(0, 0), (0.003, 0), (0.003, 0.014), (0, 0.014)], 10)
    acc.add(V, F, "bf_black_matte", mat4((0.03, yb + 0.05, bay_z1 - 0.038)))
    _ribbon_strip_xy(acc, (-bay_w / 2 + 0.01, yb + 0.012), (bay_w / 2 - 0.01, yb + 0.012), bay_z1 - 0.0005, 0.006, "bf_led_dim")
    # drip tray + grille
    acc.add(*tray(bay_w - 0.01, bay_d + 0.02, 0.022, rc=0.006, t=0.0012, taper=0.0), "bf_steel",
            mat4((0, yb + bay_d / 2 - 0.01, bay_z0 - 0.012)))
    for k in range(13):
        x = -bay_w / 2 + 0.02 + k * (bay_w - 0.04) / 12
        acc.add(*rbox(0.003, bay_d - 0.01, 0.003, 0.001, 1, (x, yb + bay_d / 2 - 0.01, bay_z0 + 0.0095)), "bf_steel_polished")
    if cup:
        for V, F in cup_mesh(0.04, 0.085):
            acc.add(V, F, "bf_porcelain", mat4((0, yb + 0.06, bay_z0 + 0.011), -0.6))
        V, F = disc(0.036, 24, 0.0)
        acc.add(V, F, "bf_crema", mat4((0, yb + 0.06, bay_z0 + 0.011 + 0.072)))
    # hopper: smoked lid over beans
    hx, hy, hz = 0.22, 0.16, 0.06
    acc.add(*rbox(hx + 0.02, hy + 0.02, 0.01, 0.004, 2, (0, d / 2 - hy / 2 - 0.05, h + 0.004)), "bf_black_satin")
    acc.add(*rbox(hx, hy, hz, 0.012, 3, (0, d / 2 - hy / 2 - 0.05, h + 0.009 + hz / 2)), "bf_glass_smoked")
    for _ in range(140):
        V, F = sphere(0.0055, 8, 5, scale=(1.0, 0.75, 0.55), rfun=lambda a, z, r: 1 - 0.15 * math.exp(-(math.sin(a) / 0.2) ** 2))
        acc.add(V, F, "bf_bean", mat4((rng.uniform(-hx / 2 + 0.01, hx / 2 - 0.01),
                                       d / 2 - hy / 2 - 0.05 + rng.uniform(-hy / 2 + 0.01, hy / 2 - 0.01),
                                       h + 0.012 + rng.uniform(0, 0.025)), rng.uniform(0, TAU), rx=rng.uniform(-1, 1)),
                rand=rng.random())
    # feet
    for sx in (-1, 1):
        for sy in (-1, 1):
            V, F = lathe([(0, -0.006), (0.012, -0.006), (0.012, 0.0), (0, 0.0)], 14)
            acc.add(V, F, "bf_rubber", mat4((sx * (w / 2 - 0.03), sy * (d / 2 - 0.04), 0.0)))
    ob = acc.finish(f"{name}.mesh", collection, root, sharp_angle=35)
    ob.location.z = 0.006
    return root


def _ribbon_strip_xy(acc, a, b, z, wdt, mat):
    V = [(a[0], a[1], z), (b[0], b[1], z), (b[0], b[1] + wdt, z), (a[0], a[1] + wdt, z)]
    acc.add(V, [(3, 2, 1, 0)], mat)


def espresso_machine(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=10, groups=2, name="espresso_machine"):
    """Original 2-group lever-free espresso machine: polished steel body with a black front band, group
    heads with portafilters (black handles), steam wands, pressure gauges, cup-warmer tray with gallery rail
    and inverted cups, slotted drip tray."""
    rng = random.Random(seed)
    root = _root(name, location, rotation_z, collection)
    acc = Acc()
    w, d, h = 0.36 * groups + 0.06, 0.52, 0.46
    yb = -d / 2
    acc.add(*rbox(w, d, 0.10, 0.012, 2, (0, 0, 0.05)), "bf_steel_polished")
    acc.add(*rbox(w, d - 0.12, h - 0.10, 0.02, 3, (0, 0.06, 0.10 + (h - 0.10) / 2)), "bf_steel_polished")
    acc.add(*rbox(w - 0.004, 0.01, 0.11, 0.004, 2, (0, yb + 0.115, 0.36)), "bf_black_satin")
    # drip tray
    acc.add(*tray(w - 0.06, 0.14, 0.03, rc=0.01, t=0.0012, taper=0), "bf_steel", mat4((0, yb + 0.07, 0.085)))
    for k in range(int((w - 0.08) / 0.012)):
        x = -(w - 0.08) / 2 + k * 0.012
        acc.add(*rbox(0.004, 0.13, 0.003, 0.001, 1, (x, yb + 0.07, 0.114)), "bf_steel_polished")
    for g in range(groups):
        x = (g - (groups - 1) / 2) * 0.36
        # group head
        V, F = lathe([(0, 0), (0.035, 0), (0.04, 0.01), (0.045, 0.05), (0.03, 0.07), (0, 0.07)], 32)
        acc.add(V, F, "bf_steel_polished", mat4((x, yb + 0.12, 0.25)))
        # portafilter basket + handle
        V, F = lathe([(0, 0), (0.03, 0), (0.037, 0.022), (0.039, 0.03), (0, 0.03)], 32)
        acc.add(V, F, "bf_steel_polished", mat4((x, yb + 0.12, 0.22)))
        hp = np.array([(x, yb + 0.08, 0.235), (x - 0.02, yb + 0.0, 0.232), (x - 0.04, yb - 0.08, 0.228)])
        acc.add(*tube(hp, np.array([(0.009, 0.009), (0.012, 0.011), (0.013, 0.012)]), 12), "bf_black_satin")
        for sx in (-0.01, 0.01):
            V, F = lathe([(0, 0), (0.004, 0), (0.005, 0.012), (0, 0.012)], 10)
            acc.add(V, F, "bf_steel_polished", mat4((x + sx, yb + 0.12, 0.208)))
        # gauge
        V, F = lathe([(0, 0), (0.032, 0), (0.034, 0.012), (0.03, 0.014), (0, 0.014)], 32)
        acc.add(V, F, "bf_steel_polished", m4(rot_from_to((0, 0, 1), (0, -1, 0)), (x, yb + 0.11, 0.37)))
        V, F = disc(0.028, 32, 0.0)
        acc.add(V, F, "bf_porcelain", m4(rot_from_to((0, 0, 1), (0, -1, 0)), (x, yb + 0.094, 0.37)))
        acc.add(*tube(np.array([(x, yb + 0.093, 0.37), (x + 0.018, yb + 0.093, 0.382)]), 0.0012, 6), "bf_black_matte")
        # cup on the tray
        for V, F in cup_mesh(0.03, 0.06):
            acc.add(V, F, "bf_porcelain", mat4((x, yb + 0.07, 0.117), rng.uniform(0, TAU)))
    # steam wands
    for sx in (-1, 1):
        wp = np.array([(sx * (w / 2 - 0.05), yb + 0.12, 0.30), (sx * (w / 2 - 0.04), yb + 0.08, 0.28),
                       (sx * (w / 2 - 0.035), yb + 0.05, 0.20), (sx * (w / 2 - 0.035), yb + 0.05, 0.14)])
        acc.add(*tube(wp, 0.0055, 10), "bf_steel_polished")
        V, F = lathe([(0, 0), (0.012, 0), (0.014, 0.03), (0, 0.03)], 16)
        acc.add(V, F, "bf_black_satin", mat4((sx * (w / 2 - 0.05), yb + 0.13, 0.30), 0.0, rx=-1.2))
    # cup warmer tray with gallery rail and inverted cups
    acc.add(*rbox(w - 0.04, d - 0.16, 0.006, 0.003, 1, (0, 0.07, h + 0.003)), "bf_steel_polished")
    rail = [(-w / 2 + 0.03, -0.12, h + 0.06), (w / 2 - 0.03, -0.12, h + 0.06), (w / 2 - 0.03, 0.25, h + 0.06),
            (-w / 2 + 0.03, 0.25, h + 0.06), (-w / 2 + 0.03, -0.12, h + 0.06)]
    for i in range(4):
        acc.add(*tube(np.array([rail[i], rail[i + 1]]), 0.005, 10), "bf_steel_polished")
    for (x, y) in [(-w / 2 + 0.03, -0.12), (w / 2 - 0.03, -0.12), (w / 2 - 0.03, 0.25), (-w / 2 + 0.03, 0.25)]:
        acc.add(*tube(np.array([(x, y, h), (x, y, h + 0.06)]), 0.005, 10), "bf_steel_polished")
    for i in range(int((w - 0.1) / 0.07)):
        for j in range(4):
            parts = cup_mesh(0.028, 0.055)
            for k, (V, F) in enumerate(parts):
                V2 = V.copy()
                V2[:, 2] = 0.055 - V2[:, 2]
                acc.add(V2, [f[::-1] for f in F], "bf_porcelain",
                        mat4((-w / 2 + 0.07 + i * 0.07, -0.08 + j * 0.08, h + 0.006), rng.uniform(0, TAU)))
    acc.finish(f"{name}.mesh", collection, root, sharp_angle=35)
    return root


# ==========================================================================================================
# juice dispenser
# ==========================================================================================================
def juice_dispenser(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=11, drinks=("orange", "lemon_water"),
                    fill=0.75, name="juice_dispenser"):
    """Twin cold-drink dispenser: black plinth with steel drip trays, glass cylinders (4 mm wall) on black
    collars, ice cores, black domed lids, chrome taps with black levers; orange juice and lemon water with
    floating lemon slices and ice."""
    rng = random.Random(seed)
    root = _root(name, location, rotation_z, collection)
    acc = Acc()
    n = len(drinks)
    R, H = 0.095, 0.30
    W = n * 0.23
    acc.add(*rbox(W, 0.26, 0.06, 0.01, 2, (0, 0.0, 0.03)), "bf_black_satin")
    for i, drink in enumerate(drinks):
        x = (i - (n - 1) / 2) * 0.23
        # drip tray (front)
        acc.add(*tray(0.12, 0.08, 0.018, rc=0.008, t=0.001, taper=0), "bf_steel", mat4((x, -0.17, 0.0)))
        for k in range(8):
            acc.add(*rbox(0.003, 0.07, 0.002, 0.0008, 1, (x - 0.05 + k * 0.0143, -0.17, 0.017)), "bf_steel_polished")
        z0 = 0.06
        acc.add(*lathe([(0, z0), (R + 0.008, z0), (R + 0.008, z0 + 0.035), (R - 0.002, z0 + 0.035), (0, z0 + 0.035)], 48),
                "bf_black_satin", mat4((x, 0, 0)))
        zg = z0 + 0.035
        prof = [(R, zg), (R, zg + H), (R - 0.004, zg + H), (R - 0.004, zg + 0.002)]
        V, F = lathe(prof, 64)
        acc.add(V, F, "bf_glass_cup", mat4((x, 0, 0)))
        # liquid
        hl = H * fill
        mat = "bf_juice_orange" if drink == "orange" else "bf_water"
        lp = [(0, zg + 0.002), (R - 0.0042, zg + 0.002), (R - 0.0042, zg + hl - 0.002), (R - 0.006, zg + hl),
              (0.03, zg + hl), (0.03, zg + 0.002 + 0.01)]
        # liquid as a closed solid around the ice core: outer wall, meniscus, top, inner wall
        V, F = lathe([(0.0262, zg + 0.002), (R - 0.0042, zg + 0.002), (R - 0.0042, zg + hl - 0.002), (R - 0.0058, zg + hl),
                      (0.0272, zg + hl), (0.0262, zg + hl - 0.002)], 64)
        V2, F2 = V.copy(), list(F)
        # close the inner ring (liquid meets the ice core tube) by a reversed tube
        acc.add(V, F, mat, mat4((x, 0, 0)))
        acc.add(*lathe([(0.0262, zg + hl - 0.002), (0.0262, zg + 0.002)], 64), mat, mat4((x, 0, 0)))
        # ice core
        acc.add(*lathe([(0, zg + 0.01), (0.025, zg + 0.01), (0.025, zg + H - 0.02), (0, zg + H - 0.02)], 32), "bf_ice",
                mat4((x, 0, 0)))
        acc.add(*lathe([(0, zg + H - 0.02), (0.027, zg + H - 0.02), (0.027, zg + H + 0.01), (0, zg + H + 0.01)], 32),
                "bf_steel_polished", mat4((x, 0, 0)))
        # floating garnish
        if drink != "orange":
            for k in range(5):
                a = rng.uniform(0, TAU)
                rr = rng.uniform(0.042, 0.062)
                rl = 0.026
                pr = [(0, -0.003), (rl, -0.003), (rl, 0.003), (0, 0.003)]
                Vl, Fl = lathe(pr, 28)
                acc.add(Vl, Fl, "bf_lemon_slice", mat4((x + rr * math.cos(a), rr * math.sin(a), zg + hl - 0.004 - k * 0.012 * (k % 2)),
                                                       rng.uniform(0, TAU), rx=rng.uniform(-0.6, 0.6)), loc=Vl)
        # lid
        lid = [(0, zg + H + 0.045), (0.04, zg + H + 0.044), (0.08, zg + H + 0.03), (R + 0.006, zg + H + 0.012),
               (R + 0.006, zg + H - 0.01), (R + 0.001, zg + H - 0.01), (R + 0.001, zg + H + 0.004), (0, zg + H + 0.004)]
        V, F = lathe(lid, 48)
        acc.add(V, [f[::-1] for f in F], "bf_black_satin", mat4((x, 0, 0)))
        V, F = lathe([(0, 0), (0.012, 0), (0.012, 0.012), (0.006, 0.02), (0, 0.02)], 16)
        acc.add(V, F, "bf_black_satin", mat4((x, 0, zg + H + 0.044)))
        # tap
        tp = np.array([(x, -R - 0.002, zg + 0.03), (x, -R - 0.03, zg + 0.03), (x, -R - 0.045, zg + 0.022),
                       (x, -R - 0.05, zg + 0.002)])
        acc.add(*tube(tp, 0.009, 14), "bf_steel_polished")
        lv = np.array([(x, -R - 0.032, zg + 0.04), (x, -R - 0.04, zg + 0.09)])
        acc.add(*tube(lv, np.array([(0.006, 0.006), (0.009, 0.006)]), 10), "bf_black_satin")
    acc.finish(f"{name}.mesh", collection, root, sharp_angle=40)
    return root


# ==========================================================================================================
# signage, greenery, decor
# ==========================================================================================================
def sign_holder(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=12, width=0.10, height=0.09,
                tilt_deg=18.0, style="tent", name="sign_holder"):
    """Food label holder. style 'tent': black steel L-base with a slot holding a card in a thin black
    acrylic frame, tilted back. style 'upright': taller A6 frame on a weighted block. Cards carry
    neutral 'text' lines only (no real words / logos)."""
    root = _root(name, location, rotation_z, collection)
    acc = Acc()
    if style == "upright":
        width, height, tilt_deg = 0.11, 0.155, 8.0
    acc.add(*rbox(width + 0.01, 0.045, 0.008, 0.002, 1, (0, 0.005, 0.004)), "bf_black_satin")
    tilt = math.radians(tilt_deg)
    Mc = mat4((0, 0.0, 0.006), 0.0, rx=-tilt)
    acc.add(*rbox(width + 0.008, 0.004, height + 0.008, 0.0015, 1, (0, 0.003, height / 2)), "bf_black_satin", Mc)
    V, F = rbox(width, 0.0006, height, 0.0, 0, (0, 0, height / 2))
    loc = V.copy()
    loc[:, 2] = loc[:, 2] * (0.09 / height)
    acc.add(V, F, "bf_card", Mc @ mat4((0, 0.0005, 0)), loc=loc)
    acc.finish(f"{name}.mesh", collection, root, sharp_angle=30)
    return root


def herb_trough(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=13, length=0.56, width=0.11, height=0.075,
                sprigs=26, trough_material="bf_black_satin", name="herb_trough"):
    """Low planter with soil and live herbs (decussate leaf pairs on arching stems, basil / mint habit)."""
    rng = random.Random(seed)
    root = _root(name, location, rotation_z, collection)
    acc = Acc()
    acc.add(*tray(length, width, height, rc=0.01, t=0.004, taper=0.004), trough_material)
    n1 = Noise3(rng.randrange(1 << 30), n=8, f0=30, f1=120)
    V, F = heightfield(length - 0.012, width - 0.012, 40, 8,
                       lambda X, Y: 0.003 * n1(np.stack([X.ravel(), Y.ravel(), 0 * X.ravel()], 1)).reshape(X.shape),
                       height - 0.012)
    acc.add(V, F, "bf_soil")
    lacc = Acc()
    for k in range(sprigs):
        x = -length / 2 + 0.02 + (length - 0.04) * (k + rng.uniform(-0.3, 0.3)) / max(1, sprigs - 1)
        y = rng.uniform(-width / 2 + 0.02, width / 2 - 0.02)
        Ls = rng.uniform(0.07, 0.16)
        lean = rng.uniform(-0.35, 0.35)
        az = rng.uniform(0, TAU)
        nodes = int(Ls / 0.018)
        pts = []
        for i in range(nodes + 1):
            u = i / nodes
            pts.append((x + math.cos(az) * lean * Ls * u ** 1.6, y + math.sin(az) * lean * Ls * u ** 1.6 * 0.5,
                        height - 0.012 + Ls * u))
        pts = np.array(pts)
        lacc.add(*tube(pts, np.linspace(0.0016, 0.0008, len(pts)), sides=5), "bf_herb_stem", rand=rng.random())
        rr = rng.random()
        for i in range(1, nodes + 1):
            u = i / nodes
            sz = 0.012 + 0.016 * math.sin(math.pi * min(1.0, u * 0.9 + 0.1)) * (1.0 - 0.4 * u)
            for side in (0, 1):
                ang = (i % 2) * math.pi / 2 + side * math.pi + rng.uniform(-0.2, 0.2)
                V, F, loc = leaf_mesh(rng, L=sz, nu=5, nv=4, ruffle=0.05, curl=-0.8)
                R = mat4((0, 0, 0), ang, ry=-rng.uniform(0.25, 0.7))[:3, :3]
                lacc.add(V, F, "bf_herb", m4(R, pts[i]), rand=rr, loc=loc)
    acc.finish(f"{name}.mesh", collection, root, sharp_angle=40)
    lacc.finish(f"{name}.leaves", collection, root, sharp_angle=80)
    return root


def pinecone(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=14, length=0.075, lying=False, name="pinecone"):
    """Open pine cone: ~90 woody scales on a golden-angle spiral (phyllotaxis), each a thickened, cupped
    plate with an umbo, opening wider in the middle of the cone."""
    rng = random.Random(seed)
    root = _root(name, location, rotation_z, collection)
    acc = Acc()
    n = 90
    ga = math.radians(137.508)
    Vc, Fc = sphere(0.01, 12, 8, scale=(1, 1, length / 0.022))
    acc.add(Vc, Fc, "bf_pinecone", mat4((0, 0, length / 2)))
    for i in range(n):
        u = i / n
        z = length * (0.05 + 0.9 * u)
        rcore = 0.008 * math.sin(math.pi * (0.1 + 0.85 * u)) + 0.002
        a = i * ga
        size = 0.006 + 0.016 * math.sin(math.pi * (0.15 + 0.8 * u)) ** 0.8
        open_ = 0.5 + 0.7 * math.sin(math.pi * u)
        V, F = rbox(size * 0.9, size, 0.0025, 0.001, 1, (0, size / 2, 0))
        V[:, 2] += 0.08 * (V[:, 0] / size) ** 2 * size * 4      # cupped
        R = mat4((0, 0, 0), a - math.pi / 2)[:3, :3] @ mat4((0, 0, 0), 0.0, rx=(math.pi / 2 - open_ * 0.9))[:3, :3]
        p = (rcore * math.cos(a), rcore * math.sin(a), z)
        acc.add(V, F, "bf_pinecone", m4(R, p), rand=rng.random())
    ob = acc.finish(f"{name}.mesh", collection, root, sharp_angle=50)
    if lying:
        ob.rotation_euler = (0.0, math.pi / 2 - 0.15, 0.0)
        ob.location = (-length / 2, 0, 0.02)
    return root


def cone_tree(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=15, height=0.16, radius=0.045,
              name="cone_tree"):
    """Small holiday cone tree: brushed-gold cone wrapped in a spiral wire with tiny bead lights."""
    rng = random.Random(seed)
    root = _root(name, location, rotation_z, collection)
    acc = Acc()
    acc.add(*lathe([(0, 0), (radius, 0), (radius * 0.98, 0.006), (0.002, height), (0, height)], 40), "bf_gold")
    pts = []
    turns = 6
    for i in range(241):
        u = i / 240
        a = TAU * turns * u
        r = radius * (1 - u) + 0.0025
        pts.append((r * math.cos(a), r * math.sin(a), 0.006 + (height - 0.01) * u))
    acc.add(*tube(np.array(pts), 0.0012, 6), "bf_gold")
    for i in range(0, 241, 12):
        V, F = sphere(0.0025, 8, 5)
        acc.add(V, F, "bf_led", mat4(pts[i]))
    acc.finish(f"{name}.mesh", collection, root, sharp_angle=50)
    return root


# ==========================================================================================================
# the dressed run
# ==========================================================================================================
FOOD_LINE = [
    # (builder, width along the run, offset o of the item centre, kwargs, label sign?)
    ("plate_stack", 0.30, -0.33, {}, False),
    ("chafing_dish", 0.66, -0.36, {"food": "eggs"}, True),
    ("chafing_dish", 0.66, -0.36, {"food": "potatoes"}, True),
    ("chafing_dish", 0.66, -0.36, {"food": "sausages"}, True),
    ("pastry_tray", 0.48, -0.33, {}, True),
    ("salad_bowl", 0.38, -0.34, {}, True),
    ("fruit_salad_bowl", 0.32, -0.34, {}, True),
    ("salad_bowl", 0.38, -0.34, {"seed": 21, "tomatoes": 16, "cucumbers": 8}, True),
    ("fruit_bowl", 0.44, -0.36, {"kinds": (("apple_green", 16),)}, False),
    ("juice_dispenser", 0.50, -0.40, {}, True),
    ("glass_stack", 0.26, -0.40, {}, False),
]
COFFEE_LINE = [
    ("cup_stack", 0.32, -0.40, {}, False),
    ("coffee_machine", 0.38, -0.46, {"seed": 9}, False),
    ("coffee_machine", 0.38, -0.46, {"seed": 19}, False),
    ("espresso_machine", 0.80, -0.44, {}, False),
    ("cup_stack", 0.32, -0.40, {"seed": 17, "columns": 2}, False),
]


def buffet_run(path=None, collection=None, seed=23, food_line=None, coffee_line=None, herbs=True, decor=True,
               ferns=False, lights=True, height=0.91, name="M23_buffet"):
    """Build the whole dressed buffet along `path` (default: default_path()). The food line (under the
    sneeze guard) starts at the path start, the coffee station (no guard: the machines are taller than the
    guard shelf) follows. Items are spread evenly over the run. Returns the root Empty; everything lives in
    a collection `name`."""
    path = path or default_path()
    rng = random.Random(seed)
    if collection is None:
        collection = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(collection)
    root = _root(name, (0, 0, 0), 0.0, collection)
    counter = buffet_counter(path, height=height, collection=collection, seed=seed, lights=lights)
    counter.parent = root
    zt = counter["top_z"]
    food_line = FOOD_LINE if food_line is None else food_line
    coffee_line = COFFEE_LINE if coffee_line is None else coffee_line
    L = ARCH.polyline_length(path)
    widths = [w for _, w, *_ in food_line + coffee_line]
    n_items = len(widths)
    margin, station_gap = 0.12, 0.30
    free = L - 2 * margin - station_gap - sum(widths)
    gap = max(0.02, free / max(1, n_items - 1))
    s = margin
    placed = []
    for k, (fn, w, o, kw, sign) in enumerate(food_line + coffee_line):
        if k == len(food_line):
            s += station_gap
        sc_ = s + w / 2
        loc, rz = place(path, sc_, o, zt)
        kw = dict(kw)
        kw.setdefault("seed", rng.randrange(1000))
        ob = globals()[fn](location=loc, rotation_z=rz, collection=collection, **kw)
        ob.parent = root
        placed.append((fn, sc_, w, ob))
        if sign:
            sl, srz = place(path, sc_ + (w / 2 - 0.07 if fn == "chafing_dish" else 0.0), -0.04, zt)
            sg = sign_holder(location=sl, rotation_z=srz, collection=collection, seed=rng.randrange(1000))
            sg.parent = root
        s += w + gap
    s_food_end = placed[len(food_line) - 1][1] + placed[len(food_line) - 1][2] / 2
    gpath = ARCH.sub_path(path, 0.04, min(L - 0.04, s_food_end + 0.10), step=0.1)
    guard = sneeze_guard(gpath, counter_top=zt, collection=collection, seed=seed)
    guard.parent = root
    if herbs:
        Lg = ARCH.polyline_length(gpath)
        nt = max(1, int((Lg - 0.1) // 0.62))
        for i in range(nt):
            sm = (i + 0.5) * Lg / nt
            loc, rz = place(gpath, sm, guard["shelf_mid_o"], guard["shelf_z"] + 0.005)
            h = herb_trough(location=loc, rotation_z=rz, collection=collection, seed=rng.randrange(1000),
                            length=min(0.56, Lg / nt - 0.06))
            h.parent = root
    if decor:
        s0 = placed[len(food_line)][1] - placed[len(food_line)][2] / 2 - station_gap / 2
        for k, (ds, o, fn) in enumerate([(-0.10, -0.20, "cone_tree"), (0.02, -0.28, "cone_tree"),
                                         (0.10, -0.16, "pinecone"), (-0.02, -0.12, "pinecone")]):
            loc, rz = place(path, s0 + ds, o, zt)
            kw = {"height": 0.18 if k == 0 else 0.12} if fn == "cone_tree" else {"lying": True}
            ob = globals()[fn](location=loc, rotation_z=rz + rng.uniform(-1, 1), collection=collection,
                               seed=rng.randrange(1000), **kw)
            ob.parent = root
        if ferns:
            try:
                import plants_real as PR
                for ds in (-0.4, 0.4):
                    loc, rz = place(path, L - 0.25 + ds * 0 - (0.0 if ds < 0 else 0.35), -0.55, zt)
                    f = PR.potted_fern(seed=rng.randrange(1000), fronds=14, leaf_detail=1)
                    f.location = loc
                    f.parent = root
            except Exception as e:                      # plants_real is optional
                print("ferns skipped:", e)
    root["path_length"] = L
    return root
