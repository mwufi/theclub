"""M24 starburst-chandelier: an ORIGINAL branching cluster chandelier for the SFO Club main room.

It hangs in the 2nd star oval at the back of the room (IMG_4975, 4985, 4991). It is written in the spirit of that
piece (a dense, oblate cloud of fine copper stems that fork two or three times, each tip carrying a small glowing
opal "seed-leaf" diffuser), but every form here is our own: the branching is grown by a seeded envelope-aware
recursive fork, the diffuser is a lens-section teardrop with a moulded parting rib, and the hub, canopy and
cable grippers are our own detailing. No maker's name, logo or product geometry is copied.

Contract (README "Shared setup"):
    root = build_starburst_chandelier(location, rotation_z=0.0, collection=None, seed=0, **params)
`location` is the CENTRE of the cluster (M0: (-4.65, 20.2, 2.4)); `ceiling_z` (absolute) is where the canopy
sits. Returns the root Empty "M24_starburst_chandelier"; every part is parented to it with an identity inverse.

Sizes are fitted to the photos (see NOTES.md): the cluster is ~1.10 m wide and ~0.60 m tall, flat-topped and
fuller below, with ~240 diffusers.

Only bpy / bmesh / mathutils. The photometry helpers (EFFICACY, cct_rgb) come from the library's
lighting_physical.py when it is importable, else from an identical local fallback.
"""
import math
import random

import bpy
from mathutils import Vector, Matrix, Quaternion

try:   # reuse the library's photometric conventions (lumens -> mesh emission, CCT -> Y=1 colour)
    import lighting_physical as _LP
    EFFICACY = _LP.EFFICACY
    cct_rgb = _LP.cct_rgb
except Exception:   # pragma: no cover - standalone use, same maths as lib/lighting_physical.py
    EFFICACY = 683.0 / 4.0

    def _cmf(lam):
        def g(x, mu, s1, s2):
            s = s1 if x < mu else s2
            return math.exp(-0.5 * ((x - mu) / s) ** 2)
        x = 1.056 * g(lam, 599.8, 37.9, 31.0) + 0.362 * g(lam, 442.0, 16.0, 26.7) - 0.065 * g(lam, 501.1, 20.4, 26.2)
        y = 0.821 * g(lam, 568.8, 46.9, 40.5) + 0.286 * g(lam, 530.9, 16.3, 31.1)
        z = 1.217 * g(lam, 437.0, 11.8, 36.0) + 0.681 * g(lam, 459.0, 26.0, 13.8)
        return x, y, z

    def cct_rgb(kelvin):
        h, c, k = 6.62607015e-34, 2.99792458e8, 1.380649e-23
        X = Y = Z = 0.0
        for lam in range(380, 781, 5):
            l = lam * 1e-9
            b = 1.0 / (l ** 5 * (math.exp(h * c / (l * k * kelvin)) - 1.0))
            xb, yb, zb = _cmf(lam)
            X += b * xb; Y += b * yb; Z += b * zb
        X, Z, Y = X / Y, Z / Y, 1.0
        r = 3.2404542 * X - 1.5371385 * Y - 0.4985314 * Z
        g_ = -0.9692660 * X + 1.8760108 * Y + 0.0415560 * Z
        bl = 0.0556434 * X - 0.2040259 * Y + 1.0572252 * Z
        rgb = [max(0.0, v) for v in (r, g_, bl)]
        lum = 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]
        return tuple(v / lum for v in rgb)


DEFAULTS = dict(
    # envelope (metres, relative to the cluster centre)
    radius=0.55,          # horizontal semi-axis: the cluster is 1.10 m across
    top=0.25,             # height of the envelope above the centre (flat crown)
    bottom=0.35,          # depth below the centre (fuller belly)
    top_exp=3.2,          # superellipse exponent of the crown (2 = ellipsoid; higher = flatter, squarer shoulder)
    # branching
    n_leaves=210,         # diffusers (the photos show a dense cloud of ~200)
    skin_bias=0.35,       # 1 = leaves fill the volume evenly, 0 = they crowd to the skin
    n_arms=18,            # primary arms out of the hub
    three_way=0.35,       # chance a fork splits three ways instead of two
    fork_frac=(0.35, 0.6),  # how far toward its group's centroid each fork sits
    leaf_outward=0.20,    # diffusers turn this much from their stem toward pointing radially out
    bend=0.05,            # stem bow, fraction of its length
    stem_r_tip=0.00085, stem_r_max=0.0024,   # wire radius at a tip / at the hub (pipe model in between)
    min_leaf_gap=0.066,   # minimum distance between diffuser centres
    # diffuser (seed-leaf)
    leaf_len=0.070, leaf_w=0.040, leaf_th=0.033, leaf_len_jitter=0.10,
    hub_r=0.036,
    # suspension
    ceiling_z=3.45,       # absolute z of the ceiling the canopy is fixed to (2nd oval field)
    canopy_d=0.15,
    n_cables=3,
    # light
    lumens=3200.0,        # total delivered by all diffusers
    kelvin=2700.0,
    hot_spot=2.0,         # extra brightness at the LED end of each diffuser (0 = flat glow)
    tip_fade=0.55,        # the glow falls off toward the tip by this fraction
    leaf_var=0.18,        # per-diffuser brightness scatter (+-)
    lit=True,
    segments=12,          # tube sides for the stems (8 is fine at room scale)
)


# ---------------------------------------------------------------------------------------------------------------
# small mesh builder: accumulate verts/faces + per-vertex attributes, then one from_pydata
class _MB:
    def __init__(self):
        self.v, self.f, self.mi, self.attrs = [], [], [], {}

    def add(self, verts, faces, mat=0, **attrs):
        o = len(self.v)
        self.v.extend(verts)
        self.f.extend([tuple(i + o for i in fc) for fc in faces])
        self.mi.extend([mat] * len(faces))
        for k, vals in attrs.items():
            arr = self.attrs.setdefault(k, [0.0] * o)
            arr.extend(vals if isinstance(vals, (list, tuple)) else [vals] * len(verts))
        for k, arr in self.attrs.items():
            if len(arr) < len(self.v):
                arr.extend([0.0] * (len(self.v) - len(arr)))

    def obj(self, name, mats, collection, smooth=True):
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(p) for p in self.v], [], self.f)
        for m in mats:
            me.materials.append(m)
        if len(mats) > 1:
            me.polygons.foreach_set("material_index", self.mi)
        me.polygons.foreach_set("use_smooth", [smooth] * len(self.f))
        for k, arr in self.attrs.items():
            a = me.attributes.new(k, "FLOAT", "POINT")
            a.data.foreach_set("value", arr)
        me.validate(clean_customdata=False)
        me.update()
        ob = bpy.data.objects.new(name, me)
        collection.objects.link(ob)
        return ob


def _frame(t):
    t = t.normalized()
    a = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
    n = t.cross(a).normalized()
    return n, t.cross(n).normalized()


def _tube(mb, pts, radii, sides=10, mat=0, cap_start=False, cap_end=True):
    """Swept tube along pts with parallel-transported frames; radii per point."""
    n_prev = None
    rings = []
    for i, p in enumerate(pts):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == len(pts) - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        t = t.normalized()
        if n_prev is None:
            n, b = _frame(t)
        else:
            n = (n_prev - t * n_prev.dot(t)).normalized()
            b = t.cross(n)
        n_prev = n
        r = radii[i]
        rings.append([p + (n * math.cos(2 * math.pi * k / sides) + b * math.sin(2 * math.pi * k / sides)) * r
                      for k in range(sides)])
    verts = [v for ring in rings for v in ring]
    faces = []
    for i in range(len(rings) - 1):
        for k in range(sides):
            a, b_ = i * sides + k, i * sides + (k + 1) % sides
            faces.append((a, b_, b_ + sides, a + sides))
    if cap_end:
        verts.append(pts[-1] + (pts[-1] - pts[-2]).normalized() * radii[-1] * 0.35)
        c = len(verts) - 1
        base = (len(rings) - 1) * sides
        faces += [(base + k, base + (k + 1) % sides, c) for k in range(sides)]
    if cap_start:
        verts.append(pts[0] - (pts[1] - pts[0]).normalized() * radii[0] * 0.35)
        c = len(verts) - 1
        faces += [((k + 1) % sides, k, c) for k in range(sides)]
    mb.add(verts, faces, mat)


def _lathe(mb, profile, center, axis, sides=24, mat=0, **attrs):
    """Revolve a (r, h) profile about `axis` through `center`. r = 0 at either end closes it to a pole."""
    axis = Vector(axis).normalized()
    n, b = _frame(axis)
    verts, faces, rows = [], [], []
    for r, h in profile:
        c = center + axis * h
        if r <= 1e-9:
            rows.append([len(verts)])
            verts.append(c)
        else:
            row = []
            for k in range(sides):
                a = 2 * math.pi * k / sides
                row.append(len(verts))
                verts.append(c + (n * math.cos(a) + b * math.sin(a)) * r)
            rows.append(row)
    for r0, r1 in zip(rows[:-1], rows[1:]):
        if len(r0) == 1 and len(r1) == 1:
            continue
        if len(r0) == 1:
            faces += [(r0[0], r1[(k + 1) % sides], r1[k]) for k in range(sides)]
        elif len(r1) == 1:
            faces += [(r0[k], r0[(k + 1) % sides], r1[0]) for k in range(sides)]
        else:
            faces += [(r0[k], r0[(k + 1) % sides], r1[(k + 1) % sides], r1[k]) for k in range(sides)]
    mb.add(verts, faces, mat, **attrs)


def _sphere(mb, c, r, sides=10, mat=0):
    prof = [(r * math.sin(math.pi * i / 6), -r * math.cos(math.pi * i / 6)) for i in range(7)]
    prof[0] = (0.0, -r); prof[-1] = (0.0, r)
    _lathe(mb, prof, c, (0, 0, 1), sides, mat)


def _bezier(p0, p1, p2, n):
    return [p0 * (1 - t) ** 2 + p1 * 2 * t * (1 - t) + p2 * t * t for t in (i / (n - 1) for i in range(n))]


# ---------------------------------------------------------------------------------------------------------------
# envelope: flat-crowned, full-bellied superellipsoid
def _inside(q, P):
    rh = math.hypot(q.x, q.y) / P["radius"]
    if q.z >= 0:
        return rh ** 2 + (q.z / P["top"]) ** P["top_exp"] < 1.0 if rh < 1 else False
    return rh ** 2 + (q.z / P["bottom"]) ** 2 < 1.0


def _hit(p, d, P, smax=1.5):
    """Distance from p (inside) along d to the envelope, by bisection."""
    lo, hi = 0.0, smax
    if _inside(p + d * hi, P):
        return hi
    for _ in range(28):
        m = 0.5 * (lo + hi)
        if _inside(p + d * m, P):
            lo = m
        else:
            hi = m
    return lo


# ---------------------------------------------------------------------------------------------------------------
# the diffuser: lens-section teardrop "seed-leaf" with a moulded parting rib
def _leaf_profile(t):
    """Half-width (0..1) along the leaf from the neck (t=0) to the tip (t=1): a slim neck that swells to a
    rounded belly at ~65 % of the length, then closes in a soft blunt point."""
    belly = math.sin(math.pi * min(1.0, t) ** 1.5) ** 0.55
    neck = 0.16 * (1.0 - t) ** 3
    return max(neck, belly) if t < 0.995 else 0.0


def _leaf(mb, base, axis, roll, L, W, TH, curl, rnd, n_len=16, n_rad=18):
    axis = axis.normalized()
    n0, b0 = _frame(axis)
    q = Quaternion(axis, roll)
    wv, tv = q @ n0, q @ b0          # wv: flat width direction, tv: thickness direction
    verts, faces, tt, rr = [], [], [], []
    rows = []
    ts = [0.0] + [((i / (n_len - 1)) ** 1.15) for i in range(1, n_len)]
    for i, t in enumerate(ts):
        prof = _leaf_profile(t)
        c = base + axis * (t * L) + tv * (curl * L * math.sin(math.pi * t) ** 2)
        if i == len(ts) - 1:
            rows.append([len(verts)]); verts.append(base + axis * L + tv * 0.0); tt.append(1.0); rr.append(rnd)
            continue
        row = []
        for k in range(n_rad):
            a = 2 * math.pi * k / n_rad
            ca, sa = math.cos(a), math.sin(a)
            # superellipse section (lens-like), plus a fine moulded rib along the two edges (a = 0, pi)
            se = 2.0 / 2.4
            x = math.copysign(abs(ca) ** se, ca) * 0.5 * W * prof
            y = math.copysign(abs(sa) ** se, sa) * 0.5 * TH * max(prof, 0.55 if t < 0.12 else 0.0)
            if t < 0.12:     # round the neck so it seats in the ferrule
                x = ca * 0.5 * W * prof
                y = sa * 0.5 * W * prof
            rib = 1.0 + 0.045 * math.exp(-(sa * sa) / 0.004) * min(1.0, t * 6)
            row.append(len(verts))
            verts.append(c + wv * x * rib + tv * y)
            tt.append(t); rr.append(rnd)
        rows.append(row)
    # neck cap
    verts.append(base - axis * 0.0005); tt.append(0.0); rr.append(rnd)
    nc = len(verts) - 1
    faces += [(rows[0][(k + 1) % n_rad], rows[0][k], nc) for k in range(n_rad)]
    for r0, r1 in zip(rows[:-1], rows[1:]):
        if len(r1) == 1:
            faces += [(r0[k], r0[(k + 1) % n_rad], r1[0]) for k in range(n_rad)]
        else:
            faces += [(r0[k], r0[(k + 1) % n_rad], r1[(k + 1) % n_rad], r1[k]) for k in range(n_rad)]
    mb.add(verts, faces, 0, leaf_t=tt, leaf_rand=rr)
    # approximate area (for the photometry)
    area = 0.0
    for i in range(len(ts) - 1):
        dl = (ts[i + 1] - ts[i]) * L
        p = _leaf_profile(0.5 * (ts[i] + ts[i + 1]))
        a, b = 0.5 * W * p, 0.5 * TH * p
        per = math.pi * (3 * (a + b) - math.sqrt((3 * a + b) * (a + 3 * b)))
        area += per * dl
    return area


# ---------------------------------------------------------------------------------------------------------------
# growth
def _sample_leaf_sites(P, rng):
    """Blue-noise leaf centres filling the envelope volume: dart throwing with a minimum gap, a mild bias
    toward the skin (the cloud reads denser at its edge), no sites in the hub core or in the cable cone."""
    sites = []
    gap = P["min_leaf_gap"]
    a, top, bot = P["radius"], P["top"], P["bottom"]
    core = P["hub_r"] + 0.07
    tries = 0
    while len(sites) < P["n_leaves"] and tries < P["n_leaves"] * 400:
        tries += 1
        q = Vector((rng.uniform(-a, a), rng.uniform(-a, a), rng.uniform(-bot, top)))
        if not _inside(q, P) or q.length < core:
            continue
        if q.z > 0 and math.hypot(q.x, q.y) < 0.06 + 0.25 * q.z:   # keep the cable cone clear
            continue
        d = q.normalized()
        rel = q.length / max(1e-6, _hit(Vector((0, 0, 0)), d, P))
        if rng.random() > P["skin_bias"] + (1 - P["skin_bias"]) * rel ** 1.5:
            continue
        if all((q - o).length > gap for o in sites):
            sites.append(q)
    return sites


def _kmeans(pts, k, rng, key=lambda v: v, iters=8):
    """Tiny k-means (farthest-point init) on key(pt). Returns k non-empty groups of pts."""
    keys = [key(p) for p in pts]
    cent = [keys[rng.randrange(len(pts))]]
    while len(cent) < k:
        cent.append(max(keys, key=lambda x: min((x - c).length for c in cent)))
    groups = None
    for _ in range(iters):
        groups = [[] for _ in range(k)]
        for p, x in zip(pts, keys):
            groups[min(range(k), key=lambda i: (x - cent[i]).length)].append(p)
        groups = [g for g in groups if g]
        cent = [sum((key(p) for p in g), Vector()) / len(g) for g in groups]
    return groups


def _grow_tree(P, rng):
    """Leaf-first growth. Leaf centres are scattered through the envelope; they are split into `n_arms`
    angular groups (one per hub arm), then each group is split again and again (2 or 3 ways, k-means) to make
    the forks. A fork sits part-way from its parent toward its group's centroid, so the wire structure follows
    the light, like a real hand-bent fixture. Stem radius follows the number of tips it carries (pipe model).
    Returns (stems, beads, leaves, ferrules, arms)."""
    stems, beads, leaves, ferrules, arms = [], [], [], [], []
    sites = _sample_leaf_sites(P, rng)
    rt, rmax = P["stem_r_tip"], P["stem_r_max"]

    def rad(n):
        return min(rmax, rt * n ** (1 / 2.3))

    def stem(p, end, r0, r1):
        d = end - p
        ln = d.length
        perp = Quaternion(d.normalized(), rng.uniform(0, 2 * math.pi)) @ d.orthogonal().normalized()
        ctrl = (p + end) * 0.5 + perp * (rng.uniform(-1, 1) * P["bend"] * ln)
        n = max(4, min(12, int(ln / 0.02) + 3))
        pts = _bezier(p, ctrl, end, n)
        stems.append((pts, [r0 + (r1 - r0) * i / (n - 1) for i in range(n)]))
        return (end - ctrl).normalized()

    def terminal(p, site, r_in):
        L = P["leaf_len"] * (1 + rng.uniform(-1, 1) * P["leaf_len_jitter"])
        fer = 0.007
        out = site.normalized() if site.length > 1e-6 else Vector((0, 0, -1))
        axis = ((site - p).normalized() * (1 - P["leaf_outward"]) + out * P["leaf_outward"]).normalized()
        lbase = site - axis * (0.55 * L)
        fbase = lbase - axis * fer
        if (fbase - p).length < 0.01:
            fbase = p + axis * 0.01
            lbase = fbase + axis * fer
        tan = stem(p, fbase, r_in, rt)
        ferrules.append((fbase, tan))
        W = P["leaf_w"] * L / P["leaf_len"] * rng.uniform(0.92, 1.06)
        TH = P["leaf_th"] * rng.uniform(0.9, 1.08)
        leaves.append((fbase + tan * fer, tan, rng.uniform(0, math.pi), L, W, TH, rng.uniform(-0.05, 0.05),
                       rng.random()))

    def split(p, group, r_in):
        if len(group) == 1:
            terminal(p, group[0], r_in)
            return
        k = 3 if len(group) >= 6 and rng.random() < P["three_way"] else 2
        k = min(k, len(group))
        subs = _kmeans(group, k, rng, key=lambda v: (v - p).normalized())
        if len(subs) == 1:   # degenerate: split by distance instead
            g = sorted(group, key=lambda v: (v - p).length)
            subs = [g[: len(g) // 2], g[len(g) // 2:]]
        for g in subs:
            if len(g) == 1:
                terminal(p, g[0], rad(1) * 1.1)
                continue
            c = sum(g, Vector()) / len(g)
            nearest = min((v - p).length for v in g)
            f = rng.uniform(*P["fork_frac"])
            fork = p + (c - p) * f
            if (fork - p).length > nearest - P["leaf_len"] * 0.9:
                fork = p + (c - p).normalized() * max(0.02, nearest - P["leaf_len"] * 0.9)
            r = rad(len(g))
            stem(p, fork, r, r * 0.97)
            beads.append((fork, r * 1.45))
            split(fork, g, r * 0.9)

    groups = _kmeans(sites, P["n_arms"], rng, key=lambda v: v.normalized(), iters=10)
    for g in groups:
        c = sum(g, Vector()) / len(g)
        d = c.normalized()
        p0 = d * P["hub_r"] * 0.92
        arms.append((p0, d))
        f = rng.uniform(*P["fork_frac"])
        nearest = min((v - p0).length for v in g)
        if len(g) == 1:
            terminal(p0, g[0], rad(1))
            continue
        fork = p0 + (c - p0) * f
        if (fork - p0).length > nearest - P["leaf_len"] * 0.9:
            fork = p0 + (c - p0).normalized() * max(0.03, nearest - P["leaf_len"] * 0.9)
        r = rad(len(g))
        stem(p0, fork, r, r * 0.97)
        beads.append((fork, r * 1.45))
        split(fork, g, r * 0.9)
    return stems, beads, leaves, ferrules, arms


# ---------------------------------------------------------------------------------------------------------------
# materials
def _node(nt, typ, loc, **inputs):
    n = nt.nodes.new(typ)
    n.location = loc
    for k, v in inputs.items():
        n.inputs[k].default_value = v
    return n


def _value(nt, name, v, loc):
    n = nt.nodes.new("ShaderNodeValue")
    n.name = n.label = f"param:{name}"
    n.outputs[0].default_value = v
    n.location = loc
    return n


def mat_copper(name="M24_copper_stem"):
    """Brushed rose-copper wire: a warm metal with soft per-object-space tarnish mottling and roughness drift,
    so the stems sparkle in highlights rather than read as flat lines."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = _node(nt, "ShaderNodeOutputMaterial", (900, 0))
    bs = _node(nt, "ShaderNodeBsdfPrincipled", (600, 0))
    bs.inputs["Metallic"].default_value = 1.0
    tc = _node(nt, "ShaderNodeTexCoord", (-600, 0))
    nz = _node(nt, "ShaderNodeTexNoise", (-400, 0), Scale=38.0, Detail=6.0, Roughness=0.6)
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    ramp = _node(nt, "ShaderNodeValToRGB", (-180, 0))
    ramp.color_ramp.elements[0].position = 0.38; ramp.color_ramp.elements[1].position = 0.72
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    mix = _node(nt, "ShaderNodeMix", (120, 120)); mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (0.96, 0.66, 0.52, 1)     # bright rose copper
    mix.inputs["B"].default_value = (0.74, 0.45, 0.33, 1)     # warmer, slightly tarnished
    nt.links.new(ramp.outputs["Color"], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], bs.inputs["Base Color"])
    rmap = _node(nt, "ShaderNodeMapRange", (120, -120))
    rmap.inputs["To Min"].default_value = 0.18; rmap.inputs["To Max"].default_value = 0.34
    nt.links.new(nz.outputs["Fac"], rmap.inputs["Value"])
    nt.links.new(rmap.outputs["Result"], bs.inputs["Roughness"])
    nt.links.new(bs.outputs[0], out.inputs[0])
    return m


def mat_steel(name="M24_steel_cable"):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (0.72, 0.72, 0.70, 1)
    bs.inputs["Metallic"].default_value = 1.0
    bs.inputs["Roughness"].default_value = 0.32
    return m


def mat_cord(name="M24_cord"):
    """Clear PVC jacket over twisted copper conductors (reads as a fine, slightly glossy amber line)."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (0.55, 0.32, 0.20, 1)
    bs.inputs["Metallic"].default_value = 0.6
    bs.inputs["Roughness"].default_value = 0.25
    bs.inputs["Coat Weight"].default_value = 1.0
    bs.inputs["Coat Roughness"].default_value = 0.05
    return m


def mat_diffuser(strength, rgb, hot, var, tip_fade=0.5, name="M24_opal_diffuser"):
    """Opal acrylic seed-leaf. Emission = strength * (1 + hot * neck hot spot) * (1 - tip_fade * t) / mean * (1 + var * jitter):
    each diffuser glows brightest where its LED sits (the neck), fades toward the tip, and the whole cloud
    carries a slight per-diffuser scatter. A clear moulded skin (coat) catches crisp highlights: the sparkle."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = _node(nt, "ShaderNodeOutputMaterial", (1100, 0))
    bs = _node(nt, "ShaderNodeBsdfPrincipled", (800, 0))
    bs.inputs["Base Color"].default_value = (0.94, 0.92, 0.88, 1)
    bs.inputs["Roughness"].default_value = 0.42
    bs.inputs["Subsurface Weight"].default_value = 0.25
    bs.inputs["Subsurface Radius"].default_value = (0.004, 0.003, 0.002)
    bs.inputs["Coat Weight"].default_value = 1.0
    bs.inputs["Coat Roughness"].default_value = 0.04
    bs.inputs["Emission Color"].default_value = (*rgb, 1)
    at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "leaf_t"; at.location = (-800, 100)
    ar = nt.nodes.new("ShaderNodeAttribute"); ar.attribute_name = "leaf_rand"; ar.location = (-800, -150)
    # hot = exp(-((t - 0.14) / 0.16)^2)
    sub = _node(nt, "ShaderNodeMath", (-600, 100)); sub.operation = "SUBTRACT"; sub.inputs[1].default_value = 0.14
    div = _node(nt, "ShaderNodeMath", (-450, 100)); div.operation = "DIVIDE"; div.inputs[1].default_value = 0.16
    sq = _node(nt, "ShaderNodeMath", (-300, 100)); sq.operation = "POWER"; sq.inputs[1].default_value = 2.0
    ng = _node(nt, "ShaderNodeMath", (-150, 100)); ng.operation = "MULTIPLY"; ng.inputs[1].default_value = -1.0
    ex = _node(nt, "ShaderNodeMath", (0, 100)); ex.operation = "EXPONENT"
    nt.links.new(at.outputs["Fac"], sub.inputs[0]); nt.links.new(sub.outputs[0], div.inputs[0])
    nt.links.new(div.outputs[0], sq.inputs[0]); nt.links.new(sq.outputs[0], ng.inputs[0])
    nt.links.new(ng.outputs[0], ex.inputs[0])
    hotv = _value(nt, "hot_spot", hot, (0, 260))
    mh = _node(nt, "ShaderNodeMath", (150, 100)); mh.operation = "MULTIPLY_ADD"; mh.inputs[2].default_value = 1.0
    nt.links.new(ex.outputs[0], mh.inputs[0]); nt.links.new(hotv.outputs[0], mh.inputs[1])
    # the body fades toward the tip, away from the LED: * (1 - tip_fade * t)
    fadev = _value(nt, "tip_fade", tip_fade, (0, 400))
    ft = _node(nt, "ShaderNodeMath", (150, 300)); ft.operation = "MULTIPLY"
    nt.links.new(at.outputs["Fac"], ft.inputs[0]); nt.links.new(fadev.outputs[0], ft.inputs[1])
    f1 = _node(nt, "ShaderNodeMath", (300, 300)); f1.operation = "SUBTRACT"; f1.inputs[0].default_value = 1.0
    nt.links.new(ft.outputs[0], f1.inputs[1])
    mf = _node(nt, "ShaderNodeMath", (300, 100)); mf.operation = "MULTIPLY"
    nt.links.new(mh.outputs[0], mf.inputs[0]); nt.links.new(f1.outputs[0], mf.inputs[1])
    mh = mf
    # per-leaf scatter
    c = _node(nt, "ShaderNodeMath", (-600, -150)); c.operation = "SUBTRACT"; c.inputs[1].default_value = 0.5
    varv = _value(nt, "leaf_var", 2 * var, (-600, -300))
    vv = _node(nt, "ShaderNodeMath", (-400, -150)); vv.operation = "MULTIPLY_ADD"; vv.inputs[2].default_value = 1.0
    nt.links.new(ar.outputs["Fac"], c.inputs[0]); nt.links.new(c.outputs[0], vv.inputs[0])
    nt.links.new(varv.outputs[0], vv.inputs[1])
    sv = _value(nt, "strength", strength, (150, -300))
    sc = _value(nt, "strength_scale", 1.0, (150, -420))
    m1 = _node(nt, "ShaderNodeMath", (350, 0)); m1.operation = "MULTIPLY"
    m2 = _node(nt, "ShaderNodeMath", (500, 0)); m2.operation = "MULTIPLY"
    m3 = _node(nt, "ShaderNodeMath", (650, -100)); m3.operation = "MULTIPLY"
    nt.links.new(mh.outputs[0], m1.inputs[0]); nt.links.new(vv.outputs[0], m1.inputs[1])
    nt.links.new(m1.outputs[0], m2.inputs[0]); nt.links.new(sv.outputs[0], m2.inputs[1])
    nt.links.new(m2.outputs[0], m3.inputs[0]); nt.links.new(sc.outputs[0], m3.inputs[1])
    nt.links.new(m3.outputs[0], bs.inputs["Emission Strength"])
    nt.links.new(bs.outputs[0], out.inputs[0])
    return m


def _hot_mean(hot, tip_fade):
    """Area-weighted mean of the emission profile over the leaf surface, so lumens stay lumens."""
    num = den = 0.0
    for i in range(200):
        t = (i + 0.5) / 200
        w = _leaf_profile(t)
        num += w * (1 + hot * math.exp(-((t - 0.14) / 0.16) ** 2)) * (1 - tip_fade * t); den += w
    return num / den


# ---------------------------------------------------------------------------------------------------------------
# builders (contract signature)
def _root(name, location, rotation_z, collection, parent=None):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "SPHERE"; e.empty_display_size = 0.1
    e.location = location
    e.rotation_euler = (0, 0, rotation_z)
    collection.objects.link(e)
    if parent:
        e.parent = parent
    return e


def _parent(ob, root):
    ob.parent = root
    ob.matrix_parent_inverse = Matrix.Identity(4)


def build_frame(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, parent=None, **params):
    """The copper skeleton: hub, sockets, every stem (tapered swept tubes with a slight bow), solder beads at
    each fork, and the ferrules the diffusers seat in. Returns (frame_obj, leaves_spec, arms)."""
    P = dict(DEFAULTS, **params)
    coll = collection or bpy.context.scene.collection
    rng = random.Random(seed * 7919 + 24)
    stems, beads, leaves, ferrules, arms = _grow_tree(P, rng)
    mb = _MB()
    sides = P["segments"]
    hr = P["hub_r"]
    # hub: a flattened sphere with a turned equator bead, a neck and a top gripper boss
    prof = []
    for i in range(13):
        a = -math.pi / 2 + math.pi * i / 12
        prof.append((hr * math.cos(a), hr * 0.86 * math.sin(a)))
    prof[0] = (0.0, -hr * 0.86); prof[-1] = (0.0, hr * 0.86)
    _lathe(mb, prof, Vector((0, 0, 0)), (0, 0, 1), 40)
    _lathe(mb, [(hr * 1.02, -0.0025), (hr * 1.045, 0.0), (hr * 1.02, 0.0025)], Vector((0, 0, 0)), (0, 0, 1), 40)
    _lathe(mb, [(0.0, hr * 0.78), (0.0105, hr * 0.78), (0.0105, hr + 0.012), (0.0135, hr + 0.014),
                (0.0135, hr + 0.030), (0.0110, hr + 0.033), (0.0, hr + 0.033)], Vector((0, 0, 0)), (0, 0, 1), 28)
    # bottom finial (a small turned drop)
    _lathe(mb, [(0.0, -hr * 0.80), (0.009, -hr * 0.84), (0.0075, -hr - 0.010), (0.004, -hr - 0.018), (0.0, -hr - 0.021)],
           Vector((0, 0, 0)), (0, 0, 1), 24)
    for p0, d in arms:   # sockets where the arms leave the hub
        _lathe(mb, [(0.0, -0.004), (0.0042, -0.004), (0.0042, 0.006), (0.0034, 0.0085), (0.0, 0.0085)], p0, d, 16)
    for pts, radii in stems:
        _tube(mb, pts, radii, sides if radii[0] > 0.0013 else max(6, sides - 4))
    for c, r in beads:
        _sphere(mb, c, r, 10)
    for b, t in ferrules:   # crimped ferrule: a short collar with a lip at the diffuser end
        _lathe(mb, [(0.0, -0.0005), (0.0016, -0.0005), (0.0018, 0.005), (0.0026, 0.0058), (0.0026, 0.0075),
                    (0.0, 0.0075)], b, t, 12)
    ob = mb.obj("M24_frame", [mat_copper()], coll)
    ob.location = location; ob.rotation_euler = (0, 0, rotation_z)
    if parent:
        _parent(ob, parent); ob.location = (0, 0, 0); ob.rotation_euler = (0, 0, 0)
    return ob, leaves, arms


def build_diffusers(leaves, location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, parent=None, **params):
    """The opal seed-leaf diffusers from build_frame's leaf spec, with the photometric emission."""
    P = dict(DEFAULTS, **params)
    coll = collection or bpy.context.scene.collection
    mb = _MB()
    area = 0.0
    for base, axis, roll, L, W, TH, curl, rnd in leaves:
        area += _leaf(mb, base, axis, roll, L, W, TH, curl, rnd)
    # lumens -> mesh emission (lighting_physical convention: watts = lm / EFFICACY, S = W / (pi * A))
    lm = P["lumens"] if P["lit"] else 0.0
    strength = lm / EFFICACY / (math.pi * max(area, 1e-6)) / _hot_mean(P["hot_spot"], P["tip_fade"])
    m = mat_diffuser(strength, cct_rgb(P["kelvin"]), P["hot_spot"], P["leaf_var"], P["tip_fade"])
    ob = mb.obj("M24_diffusers", [m], coll)
    ob["sfo_lumens"] = lm
    ob["sfo_kelvin"] = P["kelvin"]
    ob["sfo_n_diffusers"] = len(leaves)
    ob["sfo_emit_area_m2"] = area
    ob.location = location; ob.rotation_euler = (0, 0, rotation_z)
    if parent:
        _parent(ob, parent); ob.location = (0, 0, 0); ob.rotation_euler = (0, 0, 0)
    return ob


def build_suspension(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, parent=None, **params):
    """Ceiling canopy (turned, with a shadow-gap step), cable grippers, `n_cables` 1.2 mm steel aircraft
    cables splayed to the hub gripper ring, and the clear-jacket power cord down the middle."""
    P = dict(DEFAULTS, **params)
    coll = collection or bpy.context.scene.collection
    drop = P["ceiling_z"] - location[2]
    hr = P["hub_r"]
    mb = _MB()
    R = P["canopy_d"] / 2
    # canopy, hanging from local z = drop
    _lathe(mb, [(0.0, drop - 0.022), (R * 0.93, drop - 0.022), (R * 0.985, drop - 0.0205), (R, drop - 0.017),
                (R, drop - 0.006), (R * 0.96, drop - 0.004), (R * 0.96, drop - 0.0005), (0.0, drop - 0.0005)],
           Vector((0, 0, 0)), (0, 0, 1), 64, mat=0)
    top_gr = drop - 0.022
    ring_r = 0.016                    # cables meet the hub boss on this radius
    hz = hr + 0.030
    ca = 0.6 * R
    for k in range(P["n_cables"]):
        a = 2 * math.pi * k / P["n_cables"] + math.pi / 6
        pc = Vector((ca * math.cos(a), ca * math.sin(a), top_gr))
        ph = Vector((ring_r * math.cos(a), ring_r * math.sin(a), hz - 0.004))
        # gripper under the canopy (a knurled barrel) and the cable
        _lathe(mb, [(0.0, -0.028), (0.0026, -0.028), (0.0042, -0.022), (0.0042, 0.0), (0.0, 0.0)], pc, (0, 0, 1), 16)
        _tube(mb, [pc - Vector((0, 0, 0.026)), ph], [0.0006, 0.0006], 6, mat=1, cap_end=False)
        _lathe(mb, [(0.0, 0.0), (0.0022, 0.0), (0.0022, 0.006), (0.0, 0.006)], ph, (0, 0, 1), 12)
    # power cord with a slight lazy S (it is slack, carried by the cables)
    n = 24
    pts, radii = [], []
    for i in range(n):
        t = i / (n - 1)
        z = hz + 0.002 + (top_gr - 0.02 - hz) * t
        pts.append(Vector((0.004 * math.sin(math.pi * t * 2) + 0.002, 0.003 * math.sin(math.pi * t), z)))
        radii.append(0.0019)
    _tube(mb, pts, radii, 10, mat=2)
    _lathe(mb, [(0.0, 0.0), (0.0045, 0.0), (0.0045, 0.012), (0.0035, 0.02), (0.0, 0.02)],
           Vector((0, 0, top_gr - 0.02)), (0, 0, 1), 16)   # strain relief
    ob = mb.obj("M24_suspension", [mat_copper(), mat_steel(), mat_cord()], coll)
    ob.location = location; ob.rotation_euler = (0, 0, rotation_z)
    if parent:
        _parent(ob, parent); ob.location = (0, 0, 0); ob.rotation_euler = (0, 0, 0)
    return ob


def build_starburst_chandelier(location=(-4.65, 20.2, 2.4), rotation_z=0.0, collection=None, seed=0, **params):
    """Build the whole chandelier. location = cluster centre (world). See DEFAULTS for the parameters.
    Returns the root Empty; children: M24_frame, M24_diffusers, M24_suspension."""
    P = dict(DEFAULTS, **params)
    coll = collection or bpy.context.scene.collection
    root = _root("M24_starburst_chandelier", location, rotation_z, coll)
    for k in ("lumens", "kelvin", "radius", "top", "bottom", "ceiling_z"):
        root[f"m24_{k}"] = P[k]
    root["m24_seed"] = seed
    frame, leaves, _ = build_frame(location, rotation_z, coll, seed, parent=root, **params)
    diff = build_diffusers(leaves, location, rotation_z, coll, seed, parent=root, **params)
    susp = build_suspension(location, rotation_z, coll, seed, parent=root, **params)
    root["m24_n_diffusers"] = len(leaves)
    return root


def set_brightness(root, scale=1.0):
    """Dim / boost an already built chandelier (multiplies the lumens; 0 = off)."""
    for ch in root.children:
        if ch.name.startswith("M24_diffusers"):
            m = ch.data.materials[0]
            m.node_tree.nodes["param:strength_scale"].outputs[0].default_value = scale
