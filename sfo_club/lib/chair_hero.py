"""office_chair_sling — hero version (quality piece Q6, SFO Club work room).

    import sys; sys.path.insert(0, LIB)
    import assets as A, chair_hero
    chair_hero.install()                     # assets.build("office_chair_sling", ...) now builds the hero chair;
                                             # chairs built without `seed` get an automatic, different seed each
    A.build("office_chair_sling", location=(1, 2, 0), rotation_z=math.pi, seed=3)
    chair_hero.build_office_chair_sling(seed=3, wear=0.6)   # direct, uncached

Same API, origin and hierarchy as lib/chair.py (v2): bottom-centre origin, front -Y, empties chair.swivel ->
chair.tilt.  All v2 parameters are kept.  What is new:

* The sling is SIMULATED, not sculpted.  Two leather skins with a foam layer between them are solved as
  physical membranes on the sling's own (across, along) grid:
    - global sag: tensioned anisotropic membrane between the rails under gravity + a preload + (optionally)
      the permanent creep left by years of sitters (seat pan and lumbar), solved exactly with a 2-D sine transform;
    - cushions: each skin is a membrane on an elastic (Winkler) foam foundation, glued to the other skin along
      the welts and clamped in the rail channel; solved by relaxation.  This gives the real "flat top, rounded
      shoulder" pillow between welts instead of a sine bump;
    - the creep field also drives shallow compression wrinkles and the `crease` attribute read by the shader.
  The cross-section is closed (front skin, rolled edge into the rail channel, rear skin), so no solidify.
* Materials: pebble-grain leather with pores, creases, stitches and edge wear/burnish (`wear` attribute),
  polished cast aluminium with anisotropic polish lines along each part, orange-peel waviness and casting
  seams as geometry, bright chrome gas lift, rubber twin-wheel casters with tread and hub caps.
* Per-chair variation from `seed`: tilt, recline, swivel, seat height, caster angles, creep and wear amount.

Cost: one chair at detail=1 is ~190k tris and builds in ~3-6 s (sim included); detail=0.5 ~60k tris.
"""
import math
import random

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix, Euler

import assets as A

TAU = math.tau
_AUTO_SEED = [100]


# ============================================================================================================
# small math helpers
# ============================================================================================================
def _resample(path, ds):
    """Uniform arc-length resampling of a polyline. Returns (points, s values)."""
    P = np.array([tuple(p) for p in path])
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    sacc = np.concatenate([[0], np.cumsum(seg)])
    L = sacc[-1]
    n = max(4, int(round(L / ds)) + 1)
    s = np.linspace(0, L, n)
    out = np.stack([np.interp(s, sacc, P[:, k]) for k in range(3)], axis=1)
    return [Vector(p) for p in out], s


def _dst1(x, axis):
    """DST-I along `axis` (unnormalised, scipy type 1 convention)."""
    x = np.moveaxis(x, axis, -1)
    n = x.shape[-1]
    z = np.zeros(x.shape[:-1] + (1,))
    y = np.concatenate([z, x, z, -x[..., ::-1]], axis=-1)
    Y = np.fft.rfft(y, axis=-1)
    out = -Y.imag[..., 1:n + 1]
    return np.moveaxis(out, -1, axis)


def _poisson_dirichlet(q, hu, hs, tu, ts):
    """Solve -(tu d2z/du2 + ts d2z/ds2) = q on the interior grid q[s, u], z = 0 on the border (exact, DST)."""
    ns, nu = q.shape
    Q = _dst1(_dst1(q, 0), 1)
    ks = np.arange(1, ns + 1)
    ku = np.arange(1, nu + 1)
    ls = 2 * (1 - np.cos(np.pi * ks / (ns + 1))) / hs ** 2
    lu = 2 * (1 - np.cos(np.pi * ku / (nu + 1))) / hu ** 2
    Z = Q / (ts * ls[:, None] + tu * lu[None, :])
    z = _dst1(_dst1(Z, 0), 1)
    return z * (2.0 / (ns + 1)) * (2.0 / (nu + 1)) / 4.0


def _foam_membrane(fixed_mask, fixed_val, target, hu, hs, lu, ls, iters=400):
    """Skin over an elastic foam layer:  tu f_uu + ts f_ss = k (f - target), with fixed values where
    fixed_mask is True (welts glued, rail channel).  Written with decay lengths lu = sqrt(tu/k), ls = sqrt(ts/k).
    Weighted Jacobi relaxation (the foundation term makes it converge in a few hundred sweeps)."""
    f = np.where(fixed_mask, fixed_val, target).astype(float)
    au, as_ = lu ** 2 / hu ** 2, ls ** 2 / hs ** 2
    diag = 2 * au + 2 * as_ + 1.0
    free = ~fixed_mask
    for _ in range(iters):
        up = np.pad(f, 1, mode="edge")
        nb = au * (up[1:-1, :-2] + up[1:-1, 2:]) + as_ * (up[:-2, 1:-1] + up[2:, 1:-1]) + target
        f = np.where(free, nb / diag, fixed_val)
    return f


def _value_noise2(u, v, seed, octaves=3):
    """Cheap smooth 2-D value noise in [0,1] for numpy arrays (geometry wrinkles)."""
    rng = np.random.default_rng(seed)
    tab = rng.random((257, 257))
    out = np.zeros_like(u, dtype=float)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        x, y = u * (2 ** o), v * (2 ** o)
        xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
        xf, yf = x - xi, y - yi
        xf, yf = xf * xf * (3 - 2 * xf), yf * yf * (3 - 2 * yf)
        xi, yi = xi % 256, yi % 256
        a, b = tab[yi, xi], tab[yi, xi + 1]
        c, d = tab[yi + 1, xi], tab[yi + 1, xi + 1]
        out += amp * ((a * (1 - xf) + b * xf) * (1 - yf) + (c * (1 - xf) + d * xf) * yf)
        tot += amp
        amp *= 0.5
    return out / tot


def _superellipse(w, h, n=40, p=2.6, ridge=0.0, ridge_w=0.0009):
    """Closed section (u across, v height) as a superellipse; optional casting-seam ridges at u = +-w/2."""
    pts = []
    for k in range(n):
        a = TAU * k / n
        c, s = math.cos(a), math.sin(a)
        x = w / 2 * math.copysign(abs(c) ** (2 / p), c)
        y = h / 2 * math.copysign(abs(s) ** (2 / p), s)
        if ridge:
            # parting line: thin ridge where the section crosses v = 0 on both sides
            d = abs(y) / ridge_w
            bump = ridge * math.exp(-d * d)
            x += math.copysign(bump, c) if abs(c) > 0.3 else 0.0
        pts.append((x, y))
    return pts


# ============================================================================================================
# mesh builder with per-vertex UVs + float attributes
# ============================================================================================================
class MBX(A.MB):
    """assets.MB plus explicit per-vertex UVs and float point attributes (wear, crease, cavity)."""

    def __init__(self):
        super().__init__()
        self.uv = {}
        self.attrs = {}

    def set_uv(self, verts, uvs):
        for v, uv in zip(verts, uvs):
            self.uv[v] = uv

    def set_attr(self, name, verts, vals):
        d = self.attrs.setdefault(name, {})
        for v, x in zip(verts, vals):
            d[v] = float(x)

    def sweep_uv(self, path, section, m, side=(1, 0, 0), scales=None, cap=True, closed_path=False, frames=None):
        """Sweep with UV u = arc length along the path (m), v = perimeter position (m): the UV tangent runs
        along each part, which drives the anisotropic polish of the aluminium."""
        bm = self.bm
        n = len(path)
        side = Vector(side)
        rings = []
        if frames is None:
            frames = []
            for i in range(n):
                if closed_path:
                    t = (path[(i + 1) % n] - path[i - 1]).normalized()
                else:
                    t = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()
                b = (side - side.dot(t) * t).normalized()
                frames.append((t, b, t.cross(b)))
        per = [0.0]
        for a, b in zip(section, section[1:] + section[:1]):
            per.append(per[-1] + math.dist(a, b))
        s = 0.0
        for i in range(n):
            if i:
                s += (path[i] - path[i - 1]).length
            t, b, nr = frames[i]
            su, sv = scales[i] if scales else (1, 1)
            ring = [bm.verts.new(path[i] + b * (u * su) + nr * (v * sv)) for u, v in section]
            for v_, pv in zip(ring, per):
                self.uv[v_] = (s, pv)
            rings.append(ring)
        ns = len(section)
        faces = []
        pairs = list(zip(rings, rings[1:])) + ([(rings[-1], rings[0])] if closed_path else [])
        for a, c in pairs:
            for j in range(ns):
                j1 = (j + 1) % ns
                faces.append(bm.faces.new((a[j], a[j1], c[j1], c[j])))
        if cap and not closed_path:
            faces.append(bm.faces.new(list(reversed(rings[0]))))
            faces.append(bm.faces.new(rings[-1]))
        verts = [v for r in rings for v in r]
        self._tag(verts, m, faces)
        return rings

    def finish(self, name, parent, smooth=True, bevel=0.0, bseg=2, angle=40, subsurf=0, auto_smooth=None,
               recalc=True, **kw):
        bm = self.bm
        if recalc and bm.faces:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.verts.index_update()
        uv_i = {v.index: uv for v, uv in self.uv.items()}
        attr_i = {nm: {v.index: x for v, x in d.items()} for nm, d in self.attrs.items()}
        self.uv, self.attrs = {}, {}
        lays = {nm: bm.verts.layers.float.new(nm) for nm in attr_i}
        uvl = bm.loops.layers.uv.new("UVMap")
        bm.verts.ensure_lookup_table()
        for nm, d in attr_i.items():
            lay = lays[nm]
            for i, x in d.items():
                bm.verts[i][lay] = x
        for f in bm.faces:
            nx, ny, nz = (abs(c) for c in f.normal)
            for lp in f.loops:
                v = lp.vert
                uv = uv_i.get(v.index)
                if uv is not None:
                    lp[uvl].uv = uv
                else:
                    co = v.co
                    lp[uvl].uv = (co.x, co.y) if nz >= nx and nz >= ny else ((co.y, co.z) if nx >= ny else (co.x, co.z))
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        for mm in self.mats:
            me.materials.append(mm)
        if smooth:
            me.shade_smooth()
        ob = A._link(bpy.data.objects.new(name, me), parent)
        if bevel:
            b = ob.modifiers.new("Bevel", "BEVEL")
            b.width = bevel
            b.segments = bseg
            b.limit_method = "ANGLE"
            b.angle_limit = math.radians(angle)
            b.harden_normals = smooth
            b.use_clamp_overlap = True
        if auto_smooth is not None:
            try:
                ob.modifiers.new("Smooth by Angle", "NODES")
                ob.modifiers.remove(ob.modifiers[-1])
            except Exception:
                pass
        if subsurf:
            s = ob.modifiers.new("Subsurf", "SUBSURF")
            s.levels = subsurf
            s.render_levels = subsurf
        return ob


# ============================================================================================================
# materials
# ============================================================================================================
class _NT:
    def __init__(self, m):
        self.nt = m.node_tree
        self.N, self.L = self.nt.nodes, self.nt.links

    def node(self, t, **kw):
        n = self.N.new(t)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    def _in(self, sock, v):
        if v is None:
            return
        if isinstance(v, (int, float)):
            sock.default_value = v
        elif isinstance(v, tuple):
            sock.default_value = v
        else:
            self.L.new(v, sock)

    def math(self, op, a, b=None, c=None, clamp=False):
        n = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            self._in(n.inputs[i], v)
        return n.outputs[0]

    def add(self, a, b): return self.math("ADD", a, b)
    def sub(self, a, b): return self.math("SUBTRACT", a, b)
    def mul(self, a, b): return self.math("MULTIPLY", a, b)

    def mad(self, a, b, c): return self.math("MULTIPLY_ADD", a, b, c)

    def clamp(self, a): return self.math("ADD", a, 0.0, clamp=True)

    def smooth(self, x, e0, e1):
        n = self.node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        self._in(n.inputs["Value"], x)
        n.inputs["From Min"].default_value = e0
        n.inputs["From Max"].default_value = e1
        return n.outputs["Result"]

    def vmath(self, op, a, b=None):
        n = self.node("ShaderNodeVectorMath", operation=op)
        self._in(n.inputs[0], a)
        if b is not None:
            self._in(n.inputs[1], b)
        return n

    def mix(self, fac, a, b):
        n = self.node("ShaderNodeMix", data_type="RGBA", blend_type="MIX")
        self._in(n.inputs["Factor"], fac)
        self._in(n.inputs[6], a)
        self._in(n.inputs[7], b)
        return n.outputs[2]

    def attr(self, name):
        return self.node("ShaderNodeAttribute", attribute_name=name, attribute_type="GEOMETRY").outputs["Fac"]

    def uv(self):
        sep = self.node("ShaderNodeSeparateXYZ")
        self.L.new(self.node("ShaderNodeUVMap", uv_map="UVMap").outputs["UV"], sep.inputs[0])
        return sep.outputs[0], sep.outputs[1]

    def comb(self, x, y, z=0.0):
        n = self.node("ShaderNodeCombineXYZ")
        for i, v in enumerate((x, y, z)):
            self._in(n.inputs[i], v)
        return n.outputs[0]

    def voronoi(self, vec, scale, feature="F1", dim="2D", rand=1.0):
        n = self.node("ShaderNodeTexVoronoi", feature=feature, voronoi_dimensions=dim)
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

    def bump(self, h, dist, strength=1.0, normal=None):
        b = self.node("ShaderNodeBump")
        b.inputs["Strength"].default_value = strength
        b.inputs["Distance"].default_value = dist
        self._in(b.inputs["Height"], h)
        if normal is not None:
            self.L.new(normal, b.inputs["Normal"])
        return b.outputs["Normal"]


def _new_mat(name):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m, None, None
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = _NT(m)
    b = t.N.get("Principled BSDF")
    return m, t, b


def _set(b, **kw):
    for k, v in kw.items():
        k = k.replace("_", " ")
        if k not in b.inputs:
            continue
        if isinstance(v, (int, float, tuple)):
            b.inputs[k].default_value = v
        else:
            b.id_data.links.new(v, b.inputs[k])


def mat_leather(kind="front", pitch=0.05, s0=0.03):
    """Pebble-grain aniline-finished leather.  kind: 'front' (sling face: stitches beside each welt from UV),
    'rear' (back of the sling, calmer), 'roll' (rolls and pads: same hide, more wear/burnish).
    Reads point attributes: wear (0..1, edge wear / burnish), crease (0..1, compression wrinkles)."""
    name = {"front": "chair_hero_leather_p%03d" % round(pitch * 1000), "rear": "chair_hero_leather_rear",
            "roll": "chair_hero_leather_roll"}[kind]
    m, t, b = _new_mat(name)
    if t is None:
        return m
    u, v = t.uv()
    uv = t.comb(u, v)
    # --- grain: two scales of pebbles (distance to cell edge), pores, fine tumble noise
    g1 = t.voronoi(uv, 820.0, "DISTANCE_TO_EDGE").outputs["Distance"]          # ~1.2 mm pebbles
    g2 = t.voronoi(t.vmath("MULTIPLY", uv, (1.0, 1.35, 1.0)).outputs[0], 300.0, "DISTANCE_TO_EDGE").outputs["Distance"]
    peb1 = t.smooth(g1, 0.0, 0.16)
    peb2 = t.smooth(g2, 0.0, 0.11)
    pore = t.voronoi(uv, 2300.0, "F1", rand=1.0).outputs["Distance"]
    pores = t.sub(1.0, t.smooth(pore, 0.04, 0.16))                              # 1 in a pore
    tumble = t.noise(t.vmath("MULTIPLY", uv, (1.0, 1.0, 1.0)).outputs[0], 160.0, detail=3.0)
    # --- creases: wrinkles parallel to the welts (lines along u), where the sim says the hide is compressed
    cr_n = t.noise(t.comb(t.mul(u, 18.0), t.mul(v, 210.0)), 1.0, detail=2.0, rough=0.6, dim="2D")
    ridge = t.sub(1.0, t.math("ABSOLUTE", t.mul(t.sub(cr_n, 0.5), 7.0)))
    ridge = t.clamp(ridge)
    crease_a = t.attr("crease")
    wear_a = t.attr("wear")
    k_crease = {"front": 1.0, "rear": 0.5, "roll": 1.3}[kind]
    crease = t.mul(t.mul(ridge, crease_a), k_crease)
    flat = t.sub(1.0, t.mul(wear_a, 0.75))                                      # worn areas are burnished flat
    h = t.mad(peb1, 0.55, t.mul(peb2, 0.45))
    h = t.mul(h, flat)
    h = t.sub(h, t.mul(pores, 0.6))
    h = t.add(h, t.mul(tumble, 0.25))
    h = t.sub(h, t.mul(crease, 1.4))
    stitch = None
    if kind == "front":
        f = t.math("DIVIDE", t.sub(v, s0), pitch)
        d = t.mul(t.sub(t.math("FRACT", t.add(f, 0.5)), 0.5), pitch)
        rowd = t.math("ABSOLUTE", t.sub(t.math("ABSOLUTE", d), 0.0042))
        row = t.clamp(t.sub(1.0, t.math("DIVIDE", t.sub(rowd, 0.0003), 0.0004)))
        # individual stitches: 4 mm pitch, thread slightly twisted (tilted dashes)
        ph = t.math("FRACT", t.mul(t.add(u, t.mul(d, 0.35)), 1 / 0.0042))
        dash = t.mul(t.smooth(ph, 0.08, 0.22), t.sub(1.0, t.smooth(ph, 0.72, 0.9)))
        stitch = t.mul(row, dash)
        hole = t.mul(row, t.sub(1.0, dash))                                    # needle holes between stitches
        h = t.add(h, t.mul(stitch, 2.2))
        h = t.sub(h, t.mul(hole, 0.8))
    dist = {"front": 0.00011, "rear": 0.00008, "roll": 0.00012}[kind]
    nrm = t.bump(h, dist, 1.0)
    # --- colour: near-black charcoal hide; valleys darker, worn edges lift to a warm grey-brown
    base = {"front": (0.020, 0.019, 0.019, 1), "rear": (0.026, 0.025, 0.025, 1), "roll": (0.024, 0.023, 0.023, 1)}[kind]
    val = t.mad(peb1, 0.35, 0.65)
    col = t.node("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    col.inputs["Factor"].default_value = 1.0
    col.inputs[6].default_value = base
    t.L.new(t.comb(val, val, val), col.inputs[7])
    worn_col = t.mix(t.mul(t.smooth(wear_a, 0.3, 1.0), t.mad(tumble, 0.6, 0.7)), col.outputs[2], (0.115, 0.105, 0.097, 1))
    if stitch is not None:
        worn_col = t.mix(stitch, worn_col, (0.010, 0.010, 0.011, 1))           # black poly thread
    # --- roughness: satin finish 0.40; pebble tops a touch shinier, pores/valleys matte, worn = burnished
    rough = t.add(0.46, t.mul(t.sub(1.0, peb1), 0.12))
    rough = t.add(rough, t.mul(pores, 0.08))
    rough = t.add(rough, t.mul(t.smooth(wear_a, 0.35, 1.0), 0.16))   # abraded finish goes matte
    rough = t.add(rough, t.mul(crease, 0.06))
    if kind == "rear":
        rough = t.add(rough, 0.04)
    _set(b, Base_Color=worn_col, Roughness=rough, Specular_IOR_Level=0.5, IOR=1.5, Sheen_Weight=0.02,
         Sheen_Roughness=0.4, Coat_Weight=0.12, Coat_Roughness=t.add(0.32, t.mul(wear_a, 0.25)), Coat_IOR=1.5,
         Normal=nrm, Coat_Normal=t.bump(t.mul(h, 0.4), dist, 1.0))
    # subtle subsurface: leather is a fibrous translucent material (tiny radius, near black so mostly in the warm edge)
    _set(b, Subsurface_Weight=0.08, Subsurface_Scale=0.0008)
    m.diffuse_color = base
    return m


def mat_aluminium():
    """Polished cast aluminium (measured F0 ~0.91, F82 edge tint), anisotropic polish lines along each part
    (UV tangent = sweep direction), low-frequency orange-peel waviness, light handling smudges."""
    m, t, b = _new_mat("chair_hero_alu_polished")
    if t is None:
        return m
    u, v = t.uv()
    tan = t.node("ShaderNodeTangent", direction_type="UV_MAP", uv_map="UVMap")
    obj = t.node("ShaderNodeTexCoord").outputs["Object"]
    lines = t.noise(t.comb(t.mul(u, 6.0), t.mul(v, 900.0)), 1.0, detail=3.0, rough=0.7, dim="2D")   # polish streaks
    smudge = t.noise(obj, 9.0, detail=4.0, rough=0.6)
    smudge = t.smooth(smudge, 0.55, 0.75)
    peel = t.noise(obj, 55.0, detail=1.0)
    rough = t.add(0.028, t.mul(lines, 0.03))
    rough = t.add(rough, t.mul(smudge, 0.06))
    nrm = t.bump(t.add(t.mul(peel, 1.0), t.mul(lines, 0.15)), 0.00006, 1.0)
    _set(b, Base_Color=(0.913, 0.922, 0.924, 1), Metallic=1.0, Roughness=rough, Anisotropic=0.25,
         Specular_Tint=(0.965, 0.965, 0.975, 1), Normal=nrm)
    t.L.new(tan.outputs["Tangent"], b.inputs["Tangent"])
    m.diffuse_color = (0.85, 0.86, 0.87, 1)
    return m


def mat_chrome():
    m, t, b = _new_mat("chair_hero_chrome")
    if t is None:
        return m
    obj = t.node("ShaderNodeTexCoord").outputs["Object"]
    n = t.noise(obj, 25.0, detail=3.0)
    _set(b, Base_Color=(0.62, 0.64, 0.67, 1), Metallic=1.0, Roughness=t.add(0.018, t.mul(t.smooth(n, 0.6, 0.8), 0.05)),
         Specular_Tint=(0.80, 0.82, 0.86, 1))
    m.diffuse_color = (0.6, 0.62, 0.65, 1)
    return m


def mat_rubber():
    m, t, b = _new_mat("chair_hero_rubber")
    if t is None:
        return m
    obj = t.node("ShaderNodeTexCoord").outputs["Object"]
    n = t.noise(obj, 600.0, detail=2.0)
    big = t.noise(obj, 40.0, detail=2.0)
    nz = t.node("ShaderNodeSeparateXYZ")
    t.L.new(t.node("ShaderNodeNewGeometry").outputs["Normal"], nz.inputs[0])
    dust = t.mul(t.smooth(nz.outputs[2], 0.6, 0.95), t.smooth(big, 0.5, 0.75))
    col = t.mix(t.mul(dust, 0.5), (0.016, 0.016, 0.017, 1), (0.10, 0.095, 0.09, 1))
    _set(b, Base_Color=col, Roughness=t.add(0.55, t.mul(n, 0.2)), Specular_IOR_Level=0.45, Sheen_Weight=0.08,
         Sheen_Roughness=0.5, Normal=t.bump(n, 0.00005, 1.0))
    m.diffuse_color = (0.016, 0.016, 0.017, 1)
    return m


def mat_plastic():
    """Textured (stipple) black glass-filled nylon for the tilt mechanism and caster cores."""
    m, t, b = _new_mat("chair_hero_plastic")
    if t is None:
        return m
    obj = t.node("ShaderNodeTexCoord").outputs["Object"]
    st = t.voronoi(obj, 1800.0, "F1", dim="3D").outputs["Distance"]
    _set(b, Base_Color=(0.018, 0.018, 0.019, 1), Roughness=t.add(0.5, t.mul(st, 0.2)), Specular_IOR_Level=0.5,
         Normal=t.bump(st, 0.00004, 1.0))
    m.diffuse_color = (0.018, 0.018, 0.019, 1)
    return m


# ============================================================================================================
# sling simulation
# ============================================================================================================
def simulate_sling(Ls, hw, rib_spacing, s0, sag, padding, creep, seat_s, lumbar_s, normals_z, du, ds, seed=0,
                   edge_t=0.0065, base_t=0.0022, rear_pad=0.0016):
    """Returns per-grid (rows along s, cols across u) arrays:
         z      centre-surface deflection along N (away from the sitter), m
         ff, fb front/rear skin offsets from the centre surface (>= 0, toward / away from the sitter), m
         crease 0..1 compression-wrinkle field,  welt_d distance (m) to the nearest welt.
    Physics (small-deflection membranes):
      sag:     -(Tu z_uu + Ts z_ss) = q,  q = gravity normal component + preload + creep (seated) load
      pillows: Tu f_uu + Ts f_ss = k (f - t_foam)  (skin on a foam foundation), f fixed at welts + channel."""
    ns = int(round(Ls / ds)) + 1
    nu = int(round(2 * hw / du)) + 1
    s = np.linspace(0, Ls, ns)
    u = np.linspace(-hw, hw, nu)
    S, U = np.meshgrid(s, u, indexing="ij")
    hs, hu = s[1] - s[0], u[1] - u[0]
    # ---- global sag: the sling hangs between the rails (anisotropic: the across tension dominates)
    nz = np.interp(s, np.linspace(0, Ls, len(normals_z)), normals_z)
    q_grav = np.clip(-nz, 0, None)[:, None] * np.ones((1, nu))                 # seat pan only (N.z < 0 there)
    q = 0.55 * q_grav + 0.45                                                  # + uniform preload bow
    z0 = _poisson_dirichlet(q[1:-1, 1:-1], hu, hs, 1.0, 0.35)
    z = np.zeros((ns, nu))
    z[1:-1, 1:-1] = z0
    z *= sag / max(1e-9, z.max())
    if creep > 0:
        g = (np.exp(-((S - seat_s) / 0.09) ** 2 - (U / 0.13) ** 2)
             + 0.55 * np.exp(-((S - lumbar_s) / 0.10) ** 2 - (U / 0.15) ** 2))
        zc = np.zeros((ns, nu))
        zc[1:-1, 1:-1] = _poisson_dirichlet(g[1:-1, 1:-1], hu, hs, 1.0, 0.35)
        z += creep * 0.010 * zc / max(1e-9, zc.max())
    # ---- welts
    welts = np.array([s0 + k * rib_spacing for k in range(int(Ls / rib_spacing) + 2)
                      if s0 + k * rib_spacing < Ls - 0.02])
    welt_d = np.min(np.abs(s[:, None] - welts[None, :]), axis=1)
    on_weld = welt_d < 0.55 * hs + 0.0006
    fixed = np.zeros((ns, nu), bool)
    fixed[on_weld, :] = True
    fixed[:, 0] = fixed[:, -1] = True
    fixed[0, :] = fixed[-1, :] = True
    e_half = max(0.0, edge_t / 2 - base_t / 2)
    fval = np.zeros((ns, nu))
    fval[:, 0] = fval[:, -1] = e_half
    end_s = np.minimum(S / 0.035, (Ls - S) / 0.045).clip(0, 1)
    tgt_front = padding * end_s
    ff = _foam_membrane(fixed, fval, tgt_front, hu, hs, lu=0.016, ls=0.0055, iters=500)
    fb = _foam_membrane(fixed, fval, rear_pad * end_s, hu, hs, lu=0.03, ls=0.008, iters=300)
    ff += base_t / 2
    fb += base_t / 2
    # ---- compression creases: where the seated load (creep) and the pillow shoulder compress the hide
    shoulder = np.exp(-(welt_d / 0.006) ** 2)[:, None] * np.ones((1, nu))
    crease = 0.35 * shoulder
    if creep > 0:
        load = (np.exp(-((S - seat_s) / 0.11) ** 2 - (U / 0.16) ** 2)
                + 0.6 * np.exp(-((S - lumbar_s) / 0.12) ** 2 - (U / 0.17) ** 2))
        crease = np.maximum(crease, creep * load)
        # shallow geometric wrinkles across the sling (parallel to the welts) in the loaded zones
        wn = _value_noise2(U * 22.0, S * 75.0, seed, octaves=3)
        ridge = 1.0 - np.abs(wn - 0.5) * 2.0
        ff += 0.00035 * creep * load * (ridge ** 3)
    edge_fade = np.clip(np.minimum(U + hw, hw - U) / 0.01, 0, 1)
    crease = (crease * edge_fade).clip(0, 1)
    return dict(s=s, u=u, z=z, ff=ff, fb=fb, crease=crease, welt_d=welt_d, welts=welts)


# ============================================================================================================
# builder
# ============================================================================================================
def _pillow(mb, center, axis, up, length, height, depth, m, end_r=None, nx=40, nt=28, p=2.4, crown=0.003,
            wear_amt=0.0, wear_seed=0, uv_off=(0.0, 0.0)):
    """Padded bolster: superellipse section (height along `up`, depth along up x axis), crowned along its
    length, closed rounded ends.  Writes UV (along, around in m) and a `wear` attribute (ends + top edge)."""
    axis, up = Vector(axis).normalized(), Vector(up).normalized()
    fw = up.cross(axis).normalized()
    end_r = end_r or min(height, depth) * 0.5
    bm = mb.bm
    rng = random.Random(wear_seed)
    hot = [(rng.uniform(-0.5, 0.5), rng.uniform(0.6, 1.0)) for _ in range(3)]
    rings, xs = [], []
    for i in range(nx + 1):
        tt = i / nx
        # cluster samples towards the rounded ends
        x = -length / 2 + length * (0.5 - 0.5 * math.cos(math.pi * tt))
        dx = length / 2 - abs(x)
        e = 1.0 if dx >= end_r else math.sqrt(max(0.0, 1 - ((end_r - dx) / end_r) ** 2))
        e = max(e, 0.0)
        cr = 1.0 + crown / height * (1 - (2 * x / length) ** 2)
        ring = []
        for k in range(nt):
            a = TAU * k / nt
            c, s_ = math.cos(a), math.sin(a)
            yy = depth / 2 * math.copysign(abs(c) ** (2 / p), c) * e
            zz = height / 2 * math.copysign(abs(s_) ** (2 / p), s_) * e * cr
            ring.append(bm.verts.new(center + axis * x + fw * yy + up * zz))
        rings.append(ring)
        xs.append(x)
    faces = []
    for a, c in zip(rings, rings[1:]):
        for k in range(nt):
            k1 = (k + 1) % nt
            faces.append(bm.faces.new((a[k], a[k1], c[k1], c[k])))
    mb._tag([v for r in rings for v in r], m, faces)
    per = [0.0]
    for k in range(nt):
        per.append(per[-1] + 1.0 / nt)
    circ = 2.2 * (height + depth) / 2 * 1.6
    for i, (ring, x) in enumerate(zip(rings, xs)):
        dx = length / 2 - abs(x)
        endw = math.exp(-max(0.0, dx) / 0.018)
        for k, v in enumerate(ring):
            a = TAU * k / nt
            topw = max(0.0, math.sin(a)) ** 3 * 0.35 + max(0.0, math.sin(a)) * max(0.0, math.cos(a)) * 0.0
            # hot spots: where hands grab the top roll / where it meets the desk edge
            hs_ = sum(w * math.exp(-((x / (length / 2) - hx) / 0.18) ** 2) for hx, w in hot) * max(0.0, math.sin(a)) * 0.35
            w = wear_amt * min(1.0, endw * (0.6 + 0.4 * max(0.0, math.sin(a))) + topw * 0.5 + hs_)
            mb.uv[v] = (x + uv_off[0], k * circ / nt + uv_off[1])
            mb.attrs.setdefault("wear", {})[v] = w
            mb.attrs.setdefault("crease", {})[v] = 0.25 * endw
    return rings


def office_chair_sling(seat_height=0.46, back_top=0.93, arms=True, sling_width=0.456, rib_spacing=0.05,
                       base_radius=0.33, swivel=0.0, tilt_deg=0.0, recline_deg=0.0, padding=0.006,
                       stitches=True, arm_height=0.67, arm_style="loop", rail_depth=0.034, caster_seed=1,
                       detail=1.0, seed=None, vary=1.0, wear=None, creep=None, sag=0.011):
    """Hero aluminium-group management chair (Q6).  v2 parameters as in lib/chair.py, plus:
    seed     per-chair variation (tilt, recline, swivel, seat height, caster angles, wear, creep); None = none
    vary     scale of the seeded variation (0 = off)
    wear     0..1 edge wear / burnish on rolls and pads (None: from seed, 0.25..0.8)
    creep    0..1 permanent seated sag + creases in seat pan and lumbar (None: from seed, 0.3..0.9)
    sag      sling sag between the rails (m) before creep
    padding  foam thickness of the front cushions (m)"""
    rng = random.Random(seed if seed is not None else 0)
    if seed is not None and vary:
        tilt_deg += vary * rng.uniform(0.0, 3.0)
        recline_deg += vary * rng.uniform(0.0, 4.0)
        swivel += vary * rng.gauss(0.0, 0.07)
        seat_height += vary * rng.uniform(-0.012, 0.012)
        if caster_seed is not None:
            caster_seed = caster_seed * 7919 + seed
    if wear is None:
        wear = rng.uniform(0.25, 0.8) if seed is not None else 0.45
    if creep is None:
        creep = rng.uniform(0.3, 0.9) if seed is not None else 0.5
    detail = max(0.25, detail)

    root = A._root("office_chair_sling")
    root["chair_seed"] = -1 if seed is None else int(seed)
    dz = seat_height - 0.46
    hw = sling_width / 2
    rail_w, tw, tf = 0.019, 0.0065, 0.005
    rail_x = hw + 0.0055
    use_arms = arms and arm_style != "none"

    alu, chrome = mat_aluminium(), mat_chrome()
    rubber, plast = mat_rubber(), mat_plastic()
    s0 = 0.03
    lf = mat_leather("front", rib_spacing, s0) if stitches else mat_leather("roll")
    lr, lroll = mat_leather("rear"), mat_leather("roll")

    swv = bpy.data.objects.new("chair.swivel", None)
    swv.empty_display_size = 0.05
    A._link(swv, root)
    swv.rotation_euler = (0, 0, swivel)
    pivot = Vector((0, 0.03, 0.395 + dz))
    tilt = bpy.data.objects.new("chair.tilt", None)
    tilt.empty_display_type = "ARROWS"
    tilt.empty_display_size = 0.08
    A._link(tilt, swv)
    tilt.location = pivot
    tilt.rotation_euler = (-math.radians(tilt_deg), 0, 0)
    pinv = Matrix.Translation(-pivot)

    def part(mb, name, **kw):
        ob = mb.finish(name, tilt, **kw)
        ob.matrix_parent_inverse = pinv
        return ob

    # ---- sling centre line (as v2), resampled uniformly in arc length
    seat_ctrl = [(-0.236, 0.462), (-0.205, 0.471), (-0.08, 0.466), (0.06, 0.456), (0.15, 0.449)]
    hinge = Vector((0, 0.192, 0.468))
    back_ctrl = [(0.204, 0.50), (0.218, 0.56), (0.236, 0.68), (0.255, 0.80), (0.272, back_top - 0.045),
                 (0.279, back_top - 0.028)]
    ra = math.radians(recline_deg)
    bc = []
    for y, z in back_ctrl:
        dy, dzz = y - hinge.y, z - hinge.z
        bc.append((hinge.y + dy * math.cos(ra) + dzz * math.sin(ra), hinge.z - dy * math.sin(ra) + dzz * math.cos(ra)))
    ctrl = seat_ctrl + [(hinge.y, hinge.z + 0.01)] + bc
    dense = A.catmull([Vector((0, y, z + dz)) for y, z in ctrl], seg=40)
    ds = 0.0022 / detail
    du = 0.0065 / detail
    path, s_arr = _resample(dense, ds)
    Ls = float(s_arr[-1])
    frames = A._frames(path, (1, 0, 0))            # T, B=+X, N = T x B (away from the sitter)
    nzs = np.array([f[2].z for f in frames])
    ys = np.array([p.y for p in path])
    zs = np.array([p.z for p in path])
    seat_s = float(np.interp(-0.03, ys[: len(ys) // 2], s_arr[: len(ys) // 2]))
    back_i = np.where(zs > 0.62 + dz)[0]
    lumbar_s = float(s_arr[back_i[0]]) if len(back_i) else Ls * 0.7

    sim = simulate_sling(Ls, hw, rib_spacing, s0, sag, padding, creep, seat_s, lumbar_s, nzs, du, ds,
                         seed=seed or 0)
    S, Uu = sim["s"], sim["u"]
    ns, nu = len(S), len(Uu)

    def frame_at(sv):
        i = min(len(s_arr) - 1, max(0, int(round(sv / Ls * (len(s_arr) - 1)))))
        return path[i], frames[i]

    # ---- closed sling cross-section per row: front skin (-N side), rolled edge, rear skin, rolled edge
    sl = MBX()
    bm = sl.bm
    ke = 5                                   # points on each rolled edge
    rows = []
    for i in range(ns):
        p, (t, b, nr) = frame_at(S[i])
        zc, ffr, fbr = sim["z"][i], sim["ff"][i], sim["fb"][i]
        ring, uvs, mats, cr = [], [], [], []
        for j in range(nu):                                       # front, left -> right
            ring.append(p + b * Uu[j] + nr * (zc[j] - ffr[j]))
            uvs.append((Uu[j], S[i])); mats.append(0); cr.append(sim["crease"][i, j])
        r_e = (ffr[-1] + fbr[-1]) / 2
        for k in range(1, ke):                                    # right rolled edge (into the rail channel)
            a = math.pi * k / ke
            ring.append(p + b * (hw + 0.0018 * math.sin(a)) + nr * (zc[-1] - r_e * math.cos(a) + (fbr[-1] - ffr[-1]) / 2))
            uvs.append((hw + 0.002 * k, S[i])); mats.append(0); cr.append(0.0)
        for j in range(nu - 1, -1, -1):                           # rear, right -> left
            ring.append(p + b * Uu[j] + nr * (zc[j] + fbr[j]))
            uvs.append((Uu[j] + 1.0, S[i])); mats.append(1); cr.append(sim["crease"][i, j] * 0.4)
        for k in range(1, ke):                                    # left rolled edge
            a = math.pi * k / ke
            ring.append(p + b * (-hw - 0.0018 * math.sin(a)) + nr * (zc[0] + r_e * math.cos(a) + (fbr[0] - ffr[0]) / 2))
            uvs.append((-hw - 0.002 * k, S[i])); mats.append(0); cr.append(0.0)
        vs = [bm.verts.new(c) for c in ring]
        sl.set_uv(vs, uvs)
        sl.set_attr("crease", vs, cr)
        sl.set_attr("wear", vs, [0.0] * len(vs))
        rows.append((vs, mats))
    sl.mats = [lf, lr]
    nr_ = len(rows[0][0])
    for (a, ma), (c, _) in zip(rows, rows[1:]):
        for j in range(nr_):
            j1 = (j + 1) % nr_
            f = bm.faces.new((a[j], c[j], c[j1], a[j1]))
            f.material_index = 1 if (ma[j] == 1 and ma[j1] == 1) else 0
    for vs, _ in (rows[0], rows[-1]):                                 # end caps (inside the rolls)
        f = bm.faces.new(vs if vs is rows[-1][0] else list(reversed(vs)))
        f.material_index = 0
    part(sl, "chair.sling", recalc=True)

    # ---- rolls: thick padded top roll (covers the rail ends) + front seat roll, as simulated-looking bolsters
    rolls = MBX()
    pt, (tt, bt, nt_) = frame_at(Ls)
    roll_w = 2 * (rail_x + rail_w / 2) + 0.030
    top_c = pt - tt * 0.022 + nt_ * 0.004
    _pillow(rolls, top_c, (1, 0, 0), tt, roll_w, 0.062, rail_depth + 0.014, lroll, end_r=0.03,
            nx=int(60 * detail) + 10, nt=int(36 * detail) + 12, crown=0.0035, wear_amt=wear, wear_seed=(seed or 0) + 11)
    pf, (tf_, bf, nf) = frame_at(0.0)
    front_c = pf + nf * 0.006 + tf_ * 0.006
    _pillow(rolls, front_c, (1, 0, 0), tf_, roll_w, 0.036, 0.032, lroll, end_r=0.016,
            nx=int(50 * detail) + 10, nt=int(28 * detail) + 10, crown=0.002, wear_amt=wear * 0.8,
            wear_seed=(seed or 0) + 23, uv_off=(0.0, 0.5))
    part(rolls, "chair.rolls")

    # ---- I-beam side rails (polished cast aluminium), seam-free; UV along the rail for the polish direction
    rails = MBX()
    i0 = int(np.searchsorted(s_arr, 0.012))
    i1 = int(np.searchsorted(s_arr, Ls - 0.035))
    step = max(1, int(0.006 / ds))
    import chair as _C
    sec = _C._ibeam(rail_w, rail_depth, tf, tw)
    for sx in (-1, 1):
        idx = list(range(i0, i1 + 1, step))
        rp = [path[k] + Vector((sx * rail_x, 0, 0)) for k in idx]
        rails.sweep_uv(rp, sec, alu, side=(1, 0, 0), frames=[frames[k] for k in idx])
    part(rails, "chair.rails", bevel=0.0011, bseg=2, angle=40)

    # ---- frame: back bow (flat band sweeping up into clamp blocks), under-seat spider, drop links
    fr = MBX()
    bow_s = Ls - 0.105
    pb, (tb, bb, nb) = frame_at(bow_s)
    xr = rail_x + 0.002
    bow = []
    for k in range(61):
        uu = xr * (-1 + 2 * k / 60)
        q = abs(uu / xr)
        drop = 0.034 * (1 - q ** 4)
        bow.append(pb + Vector((uu, 0, 0)) + nb * (rail_depth / 2 + 0.004 + 0.012 * (1 - q * q)) - tb * drop)
    fr.sweep_uv(bow, _superellipse(0.020, 0.0065, n=32, p=3.0), alu, side=tb)
    for sx in (-1, 1):
        c = pb + Vector((sx * rail_x, 0, 0)) + nb * (rail_depth / 2 + 0.003)
        fr.sweep_uv([c - tb * 0.016, c - tb * 0.005, c + tb * 0.005, c + tb * 0.016],
                    _superellipse(rail_w + 0.002, 0.008, n=28, p=4.0), alu, side=(1, 0, 0))
    zr = 0.418 + dz
    for yb in (-0.10, 0.13):
        fr.sweep_uv([Vector((-rail_x - 0.004, yb, zr + 0.001)), Vector((rail_x + 0.004, yb, zr + 0.001))],
                    _superellipse(0.030, 0.022, n=28, p=3.2), alu, side=(0, 1, 0))
        for sx in (-1, 1):
            fr.sweep_uv([Vector((sx * rail_x, yb, zr)), Vector((sx * rail_x, yb, 0.447 + dz))],
                        _superellipse(0.012, 0.024, n=20, p=3.0), alu, side=(1, 0, 0))
    fr.box2(-0.028, 0.028, -0.115, 0.145, zr - 0.018, zr + 0.004, alu)
    part(fr, "chair.frame", bevel=0.002, bseg=2, angle=50)

    # ---- arms: closed polished loop (oval section with casting seams) + round yoke stubs + leather pad
    if use_arms:
        import chair as _C
        arm_x = rail_x + 0.042
        ztop = arm_height - 0.024 + dz
        zbot = 0.455 + dz
        loop = _C._rounded_loop(-0.152, 0.205, zbot, ztop, 0.05, seg=max(6, int(16 * detail)))
        # densify straight runs for smooth reflections
        dl = []
        for a, b in zip(loop, loop[1:] + loop[:1]):
            n = max(1, int((b - a).length / 0.012))
            dl += [a.lerp(b, k / n) for k in range(n)]
        am = MBX()
        sec_arm = _superellipse(0.0135, 0.024, n=int(36 * detail) + 12, p=2.6, ridge=0.00025)
        for sx in (-1, 1):
            pts = [p + Vector((sx * arm_x, 0, 0)) for p in dl]
            am.sweep_uv(pts, sec_arm, alu, side=(1, 0, 0), closed_path=True)
            for zc, yc in ((0.56 + dz, 0.211), (zbot + 0.012, 0.170)):
                x0, x1 = sx * (rail_x + rail_w / 2 - 0.003), sx * (arm_x - 0.003)
                am.sweep_uv([Vector((x0, yc, zc)), Vector(((x0 + x1) / 2, yc, zc)), Vector((x1, yc, zc))],
                            _superellipse(0.019, 0.017, n=24, p=2.2), alu, side=(0, 1, 0))
        part(am, "chair.arms")
        pad = MBX()
        for sx in (-1, 1):
            _pillow(pad, Vector((sx * arm_x, -0.05, ztop + 0.012 + 0.011)), (0, 1, 0), (0, 0, 1), 0.25, 0.022, 0.048,
                    lroll, end_r=0.022, nx=int(30 * detail) + 10, nt=24, crown=0.0015, wear_amt=wear * 1.1,
                    wear_seed=(seed or 0) + 31 + sx, uv_off=(0.0, 1.0 + sx))
        part(pad, "chair.armpads")

    # ---- mechanism (stippled black nylon) + tilt knob + chrome height lever
    mech = MBX()
    mech.box2(-0.062, 0.062, -0.07, 0.12, 0.372 + dz, 0.402 + dz, plast)
    mech.cyl(0.0135, 0.07, (0.09, 0.0, 0.384 + dz), plast, axis="X", segs=20)
    mech.cyl(0.022, 0.018, (0.13, 0.0, 0.384 + dz), plast, axis="X", segs=28)
    mech.cyl(0.006, 0.07, (-0.085, -0.02, 0.388 + dz), chrome, axis="X", segs=12)
    part(mech, "chair.mechanism", bevel=0.004, bseg=2)

    # ---- base: chrome gas lift, polished hub + 5 tapered legs with casting seams, caster sockets
    bs = MBX()
    col_h = 0.372 + dz - 0.13
    bs.cyl(0.0145, col_h, (0, 0, 0.13 + col_h / 2), chrome, segs=40)
    bs.cyl(0.0175, 0.012, (0, 0, 0.372 + dz - 0.02), plast, segs=40)            # lift collar
    bs.lathe([(0.0, 0.085), (0.04, 0.085), (0.045, 0.098), (0.038, 0.132), (0.026, 0.145), (0.024, 0.27),
              (0.018, 0.282), (0.0, 0.282)], alu, segs=64)
    R = base_radius
    leg_ctrl = [(0.03, 0.124), (0.11, 0.116), (0.22, 0.103), (R - 0.02, 0.094), (R + 0.004, 0.09)]
    crng = random.Random(caster_seed if caster_seed is not None else 0)
    leg_sec = _superellipse(0.042, 0.028, n=int(40 * detail) + 16, p=2.8, ridge=0.0003)
    for k in range(5):
        a = -math.pi / 2 + k * TAU / 5
        d = Vector((math.cos(a), math.sin(a), 0))
        side = Vector((-d.y, d.x, 0))
        pts = A.catmull([d * r + Vector((0, 0, z)) for r, z in leg_ctrl], seg=10)
        nn = len(pts)
        scales = [(1.0 - 0.38 * i / (nn - 1), 1.0 - 0.3 * i / (nn - 1)) for i in range(nn)]
        bs.sweep_uv(pts, leg_sec, alu, side=side, scales=scales)
        tip = d * R
        bs.cyl(0.0125, 0.026, (tip.x, tip.y, 0.077), alu, segs=24)
    ob_b = bs.finish("chair.base", root)
    ob_b.matrix_parent_inverse = Matrix.Identity(4)

    # ---- casters: twin rubber wheels (lathed tread + sidewall + hub recess), chrome hub caps, polished hood
    cs, hood = MBX(), MBX()
    prof = [(0.0, -0.0062), (0.012, -0.0062), (0.0135, -0.0055), (0.0175, -0.0058), (0.0215, -0.0058),
            (0.0238, -0.0052), (0.0248, -0.0035), (0.0251, -0.0012), (0.0249, -0.0004), (0.0251, 0.0004),
            (0.0249, 0.0012), (0.0251, 0.0035)]
    prof = prof + [(r, -z) for r, z in reversed(prof[:-1])]
    prof = [(r, z) for r, z in prof]
    for k in range(5):
        a = -math.pi / 2 + k * TAU / 5
        tip = Vector((math.cos(a), math.sin(a), 0)) * R
        phi = a if caster_seed is None else crng.uniform(0, TAU)
        dd = Vector((math.cos(phi), math.sin(phi), 0))
        sd = Vector((-dd.y, dd.x, 0))
        c = tip + dd * 0.02
        for s in (-1, 1):
            wc = c + sd * (s * 0.0128)
            # wheel axis along local Z of the lathe -> rotated onto the axle direction (sd)
            mx = Matrix.Translation(Vector((wc.x, wc.y, 0.025))) @ (Vector((0, 0, 1)).rotation_difference(sd)).to_matrix().to_4x4()
            cs.lathe(prof, rubber, segs=int(40 * detail) + 16, mx=mx)
            cap = Matrix.Translation(Vector((wc.x, wc.y, 0.025)) + sd * (s * 0.0061)) @ \
                (Vector((0, 0, 1)).rotation_difference(sd)).to_matrix().to_4x4()
            cs.lathe([(0.0, -0.0012), (0.0058, -0.0012), (0.0064, -0.0006), (0.0060, 0.0), (0.0, 0.0003)], chrome,
                     segs=32, mx=cap)
        hub = Vector((c.x, c.y, 0.025))
        hood.cyl(0.0205, 0.0118, tuple(hub), alu, segs=40,
                 rot=tuple((Vector((0, 0, 1)).rotation_difference(sd)).to_euler()))
        top = Vector((tip.x, tip.y, 0.052))
        hood.sweep_uv([hub + Vector((0, 0, 0.012)) + dd * 0.004, hub.lerp(top, 0.5) + Vector((0, 0, 0.006)), top],
                      _superellipse(0.0118, 0.020, n=24, p=3.0), alu, side=sd)
        hood.cyl(0.0095, 0.024, (tip.x, tip.y, 0.064), chrome, segs=20)
    o1 = cs.finish("chair.wheels", root)
    o2 = hood.finish("chair.caster_hoods", root, bevel=0.002, bseg=3, angle=35)
    return root


def build_office_chair_sling(**params):
    """Build the hero chair directly (no cache). Returns the root Empty."""
    return office_chair_sling(**params)


def install(auto_seed=True):
    """Make assets.build('office_chair_sling', ...) build the hero chair.  With auto_seed, every build that
    does not pass `seed` gets a fresh one, so a room of chairs varies (tilt, recline, wear, casters, sag)."""
    A.BUILDERS["office_chair_sling"] = office_chair_sling
    for k in [k for k in A._CACHE if k[0] == "office_chair_sling"]:
        del A._CACHE[k]
    A.INFO["office_chair_sling"] = (
        "Aluminium-group management chair (hero, Q6): simulated padded leather sling with welts, pebble-grain "
        "leather with stitches and wear, polished cast aluminium, rubber twin casters; per-chair variation by seed",
        ["furniture", "chair", "office", "aluminium", "leather"])
    if auto_seed and not getattr(A.build, "_chair_hero", False):
        _orig = A.build

        def build(name, collection=None, location=None, rotation_z=0.0, cache=True, **params):
            if name == "office_chair_sling" and "seed" not in params:
                _AUTO_SEED[0] += 1
                params["seed"] = _AUTO_SEED[0]
            return _orig(name, collection=collection, location=location, rotation_z=rotation_z, cache=cache, **params)
        build._chair_hero = True
        build._orig = _orig
        A.build = build
