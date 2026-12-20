"""Preserved moss panels as real geometry (Q4 moss-sim).

Every clump is modelled branch by branch: reindeer lichen (Cladonia) grows as hollow podetia that fork
dichotomously every few millimetres and thin toward frizzy tips, packed into a cauliflower cushion. We grow a
small library of clump prototypes with that rule (three species / morphs + stray pale fibres), then scatter
thousands of instances over the panel with a geometry-nodes Instance-on-Points (one shared mesh per prototype,
so a panel costs a few MB however dense it is). Per-instance attributes drive dye-batch colour, tip lightening
and a slight translucency so backlit tips glow.

Public API
    build_moss_panel(polygon, depth=0.045, density=1.0, seed=0, normal=None, ...) -> root Empty
    upgrade_lattice_moss(objs=None, density=1.0, hide_old=True)  -> list of panel roots
        (replaces the box infills made by architecture.lattice_wall with real moss; call after building the room)
    build_prototypes(seed=0, variants=4) -> Collection (cached)
    material() -> the shared moss_clump material

All sizes in metres. Works headless in bpy 5.3 (Cycles CPU).
"""
import math
import random

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix, Quaternion

PROTO_COLL = "SFO_MossPrototypes"
MAT_NAME = "moss_clump"
BACK_MAT = "moss_backing"

# species / morphs: (name, weight in scatter, generator params)
SPECIES = {
    # dense, fine reindeer moss cushion: the bulk of the panel (IMG_4967)
    "reindeer_fine": dict(radius=(0.011, 0.016), height=(0.018, 0.024), stems=(30, 40), levels=7,
                          seg0=0.24, shrink=0.76, r0=0.0007, rtip=0.00016, spread=24.0, branch3=0.3,
                          lean=0.15, attract=1.0, frizz=3, species=0.0),
    # bigger, more open clumps with thicker stems: the lumps you see at a few metres
    "reindeer_coarse": dict(radius=(0.017, 0.024), height=(0.020, 0.028), stems=(18, 24), levels=7,
                            seg0=0.21, shrink=0.75, r0=0.001, rtip=0.0002, spread=30.0, branch3=0.4,
                            lean=0.3, attract=0.9, frizz=3, species=0.5),
    # low feathery sheet-moss mat that fills the gaps between cushions (darker, flatter)
    "sheet_mat": dict(radius=(0.020, 0.030), height=(0.006, 0.010), stems=(30, 40), levels=4,
                      seg0=0.55, shrink=0.72, r0=0.0006, rtip=0.00020, spread=48.0, branch3=0.5,
                      lean=0.6, species=1.0),
}
SCATTER_MIX = (("reindeer_fine", 0.62), ("reindeer_coarse", 0.30), ("sheet_mat", 0.0))  # sheet_mat = sub-layer


def _srgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c) + (1.0,)


# ----------------------------------------------------------------------------------------------------------
# clump growth
# ----------------------------------------------------------------------------------------------------------
def _perp(v):
    a = Vector((1, 0, 0)) if abs(v.x) < 0.8 else Vector((0, 1, 0))
    return v.cross(a).normalized()


def _rot(v, axis, ang):
    return (Quaternion(axis, ang) @ v).normalized()


def grow_clump(rng, radius, height, stems, levels, seg0, shrink, r0, rtip, spread, branch3, lean, attract=0.35,
               frizz=2, **_):
    """Return a list of branch segments (p0, p1, p2, ra, rb, ta, tb): a slightly bent 3-point tube from p0 to p2
    with radius ra->rb and 'tipness' ta->tb (0 at the base of the clump, 1 at the very tips)."""
    segs = []
    R, H = radius, height
    lean_dir = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), 0))
    if lean_dir.length > 1e-6:
        lean_dir.normalize()
    lean_v = lean_dir * lean
    L0 = H * seg0 * 1.15
    rdec = (rtip / r0) ** (1.0 / max(levels, 1))

    def inside(p):
        q = Vector((p.x / R, p.y / R, max(p.z, 0.0) / H))
        return q.length

    def grow(p, d, lvl, L, r, t):
        if lvl >= levels:
            return
        # attraction: toward the dome surface direction from the clump centre + up, plus the clump's lean
        c = Vector((p.x, p.y, p.z + 0.6 * H))
        out = Vector((c.x / R, c.y / R, c.z / H))
        if out.length > 1e-6:
            out.normalize()
        d = (d * 1.0 + out * attract + lean_v * 0.25 + Vector((0, 0, 0.12))).normalized()
        jitter = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))) * 0.12
        d = (d + jitter).normalized()
        Ls = L * rng.uniform(0.75, 1.2)
        p2 = p + d * Ls
        # gentle bend (podetia are curved)
        side = _perp(d)
        side = _rot(side, d, rng.uniform(0, math.tau))
        p1 = (p + p2) * 0.5 + side * Ls * rng.uniform(0.04, 0.14)
        p2.z = max(p2.z, 0.0005)
        rb = r * rdec
        t2 = min(1.0, t + 1.0 / levels)
        segs.append((p.copy(), p1, p2.copy(), r, rb, t, t2))
        e = inside(p2)
        if e > 1.0 and lvl >= 3:
            # reached the cushion surface: a short frizzy fork and stop
            for _ in range(frizz):
                dd = _rot(d, _rot(side, d, rng.uniform(0, math.tau)), math.radians(rng.uniform(25, 55)))
                q = p2 + dd * Ls * rng.uniform(0.3, 0.55)
                rq = (rb + rtip) * 0.5
                segs.append((p2.copy(), (p2 + q) * 0.5, q, rb, rq, t2, 0.9))
                for _ in range(2):    # second-order frizz: the fuzzy surface of a cushion
                    d3 = _rot(dd, _perp(dd), math.radians(rng.uniform(20, 50)))
                    d3 = _rot(d3, dd, rng.uniform(0, math.tau))
                    q3 = q + d3 * Ls * rng.uniform(0.18, 0.32)
                    segs.append((q.copy(), (q + q3) * 0.5, q3, rq, rtip, 0.9, 1.0))
            return
        nkids = 3 if rng.random() < branch3 else 2
        base_ang = rng.uniform(0, math.tau)
        for k in range(nkids):
            ax = _rot(side, d, base_ang + k * math.tau / nkids)
            ang = math.radians(rng.uniform(0.6, 1.25) * spread)
            grow(p2, _rot(d, ax, ang), lvl + 1, L * shrink, rb, t2)

    for s in range(stems):
        a = rng.uniform(0, math.tau)
        rr = R * 0.6 * math.sqrt(rng.random())
        p = Vector((math.cos(a) * rr, math.sin(a) * rr, 0.0))
        th = math.radians(rng.uniform(0, 62)) * (0.4 + 0.6 * rr / (R * 0.6 + 1e-9))
        d = Vector((math.cos(a) * math.sin(th), math.sin(a) * math.sin(th), math.cos(th)))
        grow(p, d, 0, L0, r0 * rng.uniform(0.8, 1.15), 0.0)
    return segs


def _tubes_to_mesh(name, segs, sides=5):
    """Vectorised tube builder: 3 rings per segment, quads, tip capped by collapsing to the last ring radius."""
    n = len(segs)
    P = np.array([[s[0], s[1], s[2]] for s in segs], dtype=np.float64)          # n,3,3
    RA = np.array([s[3] for s in segs]); RB = np.array([s[4] for s in segs])
    TA = np.array([s[5] for s in segs]); TB = np.array([s[6] for s in segs])
    rad = np.stack([RA, (RA + RB) * 0.5, RB], 1)                                  # n,3
    tip = np.stack([TA, (TA + TB) * 0.5, TB], 1)
    # tangents per ring
    T = np.empty_like(P)
    T[:, 0] = P[:, 1] - P[:, 0]; T[:, 1] = P[:, 2] - P[:, 0]; T[:, 2] = P[:, 2] - P[:, 1]
    T /= np.linalg.norm(T, axis=2, keepdims=True) + 1e-12
    ref = np.where(np.abs(T[..., :1]) < 0.8, np.array([1.0, 0, 0]), np.array([0, 1.0, 0]))
    U = np.cross(T, ref); U /= np.linalg.norm(U, axis=2, keepdims=True) + 1e-12
    # keep the frame continuous along the segment: use ring-0 frame projected
    U[:, 1] = U[:, 0] - T[:, 1] * np.sum(U[:, 0] * T[:, 1], -1, keepdims=True)
    U[:, 2] = U[:, 0] - T[:, 2] * np.sum(U[:, 0] * T[:, 2], -1, keepdims=True)
    U /= np.linalg.norm(U, axis=2, keepdims=True) + 1e-12
    V = np.cross(T, U)
    ang = np.linspace(0, math.tau, sides, endpoint=False)
    ca, sa = np.cos(ang), np.sin(ang)
    verts = (P[:, :, None, :] + rad[:, :, None, None] *
             (U[:, :, None, :] * ca[None, None, :, None] + V[:, :, None, :] * sa[None, None, :, None]))
    verts = verts.reshape(-1, 3)                                                   # n*3*sides
    vt = np.repeat(tip.reshape(-1), sides)
    faces = []
    base = np.arange(n) * 3 * sides
    for ring in range(2):
        for k in range(sides):
            k2 = (k + 1) % sides
            a = base + ring * sides + k; b = base + ring * sides + k2
            c = base + (ring + 1) * sides + k2; d = base + (ring + 1) * sides + k
            faces.append(np.stack([a, b, c, d], 1))
    faces = np.concatenate(faces, 0)
    # end cap (tips) as a polygon so nothing is open
    cap = base[:, None] + 2 * sides + np.arange(sides)[None, :]
    me = bpy.data.meshes.new(name)
    nv, nq, nc = len(verts), len(faces), len(cap)
    me.vertices.add(nv)
    me.vertices.foreach_set("co", verts.astype(np.float32).ravel())
    loops = np.concatenate([faces.ravel(), cap.ravel()]).astype(np.int32)
    sizes = np.concatenate([np.full(nq, 4), np.full(nc, sides)]).astype(np.int32)
    starts = np.concatenate([[0], np.cumsum(sizes)[:-1]]).astype(np.int32)
    me.loops.add(len(loops)); me.loops.foreach_set("vertex_index", loops)
    me.polygons.add(nq + nc)
    me.polygons.foreach_set("loop_start", starts)
    me.polygons.foreach_set("use_smooth", np.ones(nq + nc, dtype=bool))
    me.update(calc_edges=True)
    at = me.attributes.new("tip", "FLOAT", "POINT")
    at.data.foreach_set("value", vt.astype(np.float32))
    return me


def _core_mesh(me, rng, R, H, tipval=0.5):
    """Add a lumpy opaque core inside a clump (the dense inner tangle you never see through) to mesh `me`."""
    bm = bmesh.new()
    bm.from_mesh(me)
    nv0 = len(bm.verts)
    res = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    ph = [rng.uniform(0, 10) for _ in range(6)]
    for v in res["verts"]:
        x, y, z = v.co
        lump = 1.0 + 0.10 * math.sin(5.1 * x + ph[0]) * math.sin(4.3 * y + ph[1]) + \
            0.07 * math.sin(7.7 * z + ph[2]) * math.cos(6.1 * x + ph[3]) + 0.05 * math.sin(11.0 * y + ph[4])
        v.co = Vector((x * R * 0.45 * lump, y * R * 0.45 * lump, max(z, -0.15) * H * 0.55 * lump))
    bm.to_mesh(me)
    bm.free()
    at = me.attributes.get("tip")
    vals = np.zeros(len(me.vertices), dtype=np.float32)
    at.data.foreach_get("value", vals)
    vals[nv0:] = tipval
    at.data.foreach_set("value", vals)
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    me.update()


def _fibre(rng, length=(0.02, 0.05)):
    """A stray pale fibre: a thin curly strand lying on top of the moss."""
    L = rng.uniform(*length)
    nseg = 8
    d = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), 0.25)).normalized()
    p = Vector((0, 0, 0))
    segs = []
    for i in range(nseg):
        d = _rot(d, Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized(),
                 math.radians(rng.uniform(10, 40)))
        d.z = max(d.z, -0.1) if p.z < 0.002 else d.z
        q = p + d * L / nseg
        segs.append((p.copy(), (p + q) * 0.5, q.copy(), 0.00022, 0.00016, 1.0, 1.0))
        p = q
    return segs


def material():
    m = bpy.data.materials.get(MAT_NAME)
    if m:
        return m
    m = bpy.data.materials.new(MAT_NAME)
    m.use_nodes = True
    nt = m.node_tree
    N, Lk = nt.nodes, nt.links
    N.clear()
    out = N.new("ShaderNodeOutputMaterial")
    bs = N.new("ShaderNodeBsdfPrincipled")
    tr = N.new("ShaderNodeBsdfTranslucent")
    mix = N.new("ShaderNodeMixShader")
    var = N.new("ShaderNodeAttribute"); var.attribute_type = "INSTANCER"; var.attribute_name = "moss_var"
    spc = N.new("ShaderNodeAttribute"); spc.attribute_type = "INSTANCER"; spc.attribute_name = "moss_species"
    tip = N.new("ShaderNodeAttribute"); tip.attribute_type = "GEOMETRY"; tip.attribute_name = "tip"
    # dye-batch palette: per instance
    ramp = N.new("ShaderNodeValToRGB")
    el = ramp.color_ramp.elements
    el[0].position = 0.0; el[0].color = _srgb("2a4428")
    el[1].position = 1.0; el[1].color = _srgb("4a6d40")
    e2 = el.new(0.55); e2.color = _srgb("3c5e36")
    e3 = el.new(0.93); e3.color = _srgb("5f7d48")      # rare lighter, yellower batches
    Lk.new(var.outputs["Fac"], ramp.inputs[0])
    # species: sheet mat darker/bluer, fibres (species 2) pale
    sp_dark = N.new("ShaderNodeMix"); sp_dark.data_type = "RGBA"; sp_dark.blend_type = "MULTIPLY"
    Lk.new(ramp.outputs[0], sp_dark.inputs[6])
    sp_dark.inputs[7].default_value = (0.55, 0.62, 0.55, 1)
    sel_sheet = N.new("ShaderNodeMath"); sel_sheet.operation = "COMPARE"
    sel_sheet.inputs[1].default_value = 1.0; sel_sheet.inputs[2].default_value = 0.1
    Lk.new(spc.outputs["Fac"], sel_sheet.inputs[0])
    Lk.new(sel_sheet.outputs[0], sp_dark.inputs[0])
    # tips: lighter yellow-green, base: near black (self-shadowed dye pooling)
    tipc = N.new("ShaderNodeMix"); tipc.data_type = "RGBA"; tipc.blend_type = "MIX"
    tipmap = N.new("ShaderNodeMapRange")
    tipmap.inputs["From Min"].default_value = 0.55; tipmap.inputs["From Max"].default_value = 1.0
    tipmap.inputs["To Max"].default_value = 0.25
    Lk.new(tip.outputs["Fac"], tipmap.inputs[0])
    Lk.new(tipmap.outputs[0], tipc.inputs[0])
    Lk.new(sp_dark.outputs[2], tipc.inputs[6])
    tipc.inputs[7].default_value = _srgb("7a9658")
    basec = N.new("ShaderNodeMix"); basec.data_type = "RGBA"; basec.blend_type = "MULTIPLY"
    basem = N.new("ShaderNodeMapRange")
    basem.inputs["From Min"].default_value = 0.0; basem.inputs["From Max"].default_value = 0.45
    basem.inputs["To Min"].default_value = 1.0; basem.inputs["To Max"].default_value = 0.0
    Lk.new(tip.outputs["Fac"], basem.inputs[0])
    Lk.new(basem.outputs[0], basec.inputs[0])
    Lk.new(tipc.outputs[2], basec.inputs[6])
    basec.inputs[7].default_value = (0.5, 0.55, 0.5, 1)
    # stray fibres (species 2): pale sage
    fib = N.new("ShaderNodeMix"); fib.data_type = "RGBA"
    sel_f = N.new("ShaderNodeMath"); sel_f.operation = "GREATER_THAN"; sel_f.inputs[1].default_value = 1.5
    Lk.new(spc.outputs["Fac"], sel_f.inputs[0])
    Lk.new(sel_f.outputs[0], fib.inputs[0])
    Lk.new(basec.outputs[2], fib.inputs[6])
    fib.inputs[7].default_value = _srgb("7f9468")
    col = fib.outputs[2]
    Lk.new(col, bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.75
    bs.inputs["Specular IOR Level"].default_value = 0.25
    bs.inputs["Sheen Weight"].default_value = 0.25
    bs.inputs["Sheen Roughness"].default_value = 0.4
    bs.inputs["Sheen Tint"].default_value = _srgb("7fa05a")
    # thin hollow lichen stems transmit light: translucent lobe tinted by the dye
    tcol = N.new("ShaderNodeMix"); tcol.data_type = "RGBA"; tcol.blend_type = "MULTIPLY"
    tcol.inputs[0].default_value = 1.0
    Lk.new(col, tcol.inputs[6]); tcol.inputs[7].default_value = (1.05, 1.2, 0.9, 1)
    Lk.new(tcol.outputs[2], tr.inputs["Color"])
    mix.inputs[0].default_value = 0.22
    Lk.new(bs.outputs[0], mix.inputs[1]); Lk.new(tr.outputs[0], mix.inputs[2])
    Lk.new(mix.outputs[0], out.inputs["Surface"])
    m.diffuse_color = _srgb("1a3a17")
    return m


def backing_material():
    m = bpy.data.materials.get(BACK_MAT)
    if m:
        return m
    m = bpy.data.materials.new(BACK_MAT)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = _srgb("0b170a")
    b.inputs["Roughness"].default_value = 0.95
    m.diffuse_color = _srgb("0b170a")
    return m


def build_prototypes(seed=0, variants=4, fibres=4):
    """Grow `variants` clumps per species + stray fibres into a hidden collection (cached by seed).
    Collection children order = instance index used by the scatter."""
    key = f"{PROTO_COLL}.{seed}"
    c = bpy.data.collections.get(key)
    if c and len(c.objects):
        return c
    c = c or bpy.data.collections.new(key)
    # keep it in the scene but out of render/view: instances still render
    if key not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(c)
    c.hide_render = True
    c.hide_viewport = True
    mat = material()
    rng = random.Random(seed * 7919 + 13)
    idx = 0
    index = {}
    for sp, prm in SPECIES.items():
        index[sp] = []
        for v in range(variants):
            p = dict(prm)
            p["radius"] = rng.uniform(*prm["radius"])
            p["height"] = rng.uniform(*prm["height"])
            p["stems"] = rng.randint(*prm["stems"])
            segs = grow_clump(rng, **p)
            me = _tubes_to_mesh(f"moss.{sp}.{v}", segs, sides=5 if sp != "sheet_mat" else 4)
            if sp != "sheet_mat":
                _core_mesh(me, rng, p["radius"], p["height"], tipval=0.12)
            me.materials.append(mat)
            ob = bpy.data.objects.new(f"{idx:03d}.moss.{sp}.{v}", me)
            ob["moss_species"] = prm["species"]
            ob["moss_radius"] = p["radius"]; ob["moss_height"] = p["height"]
            c.objects.link(ob)
            index[sp].append(idx)
            idx += 1
    index["fibre"] = []
    for v in range(fibres):
        me = _tubes_to_mesh(f"moss.fibre.{v}", _fibre(rng), sides=4)
        me.materials.append(mat)
        ob = bpy.data.objects.new(f"{idx:03d}.moss.fibre.{v}", me)
        c.objects.link(ob)
        index["fibre"].append(idx)
        idx += 1
    c["index"] = {k: v for k, v in index.items()}
    return c


def _scatter_group(protos):
    gname = "SFO_MossScatter." + protos.name
    ng = bpy.data.node_groups.get(gname)
    if ng:
        return ng
    ng = bpy.data.node_groups.new(gname, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, Lk = ng.nodes, ng.links
    gi = N.new("NodeGroupInput"); go = N.new("NodeGroupOutput")
    ci = N.new("GeometryNodeCollectionInfo")
    ci.transform_space = "ORIGINAL"
    ci.inputs["Separate Children"].default_value = True
    ci.inputs["Reset Children"].default_value = True
    ci.inputs["Collection"].default_value = protos
    iop = N.new("GeometryNodeInstanceOnPoints")
    iop.inputs["Pick Instance"].default_value = True

    def attr(name, dt):
        a = N.new("GeometryNodeInputNamedAttribute"); a.data_type = dt
        a.inputs["Name"].default_value = name
        return a
    a_rot = attr("moss_rot", "QUATERNION")
    a_scl = attr("moss_scl", "FLOAT_VECTOR")
    a_idx = attr("moss_proto", "INT")
    Lk.new(gi.outputs["Geometry"], iop.inputs["Points"])
    Lk.new(ci.outputs[0], iop.inputs["Instance"])
    Lk.new(a_idx.outputs["Attribute"], iop.inputs["Instance Index"])
    Lk.new(a_rot.outputs["Attribute"], iop.inputs["Rotation"])
    Lk.new(a_scl.outputs["Attribute"], iop.inputs["Scale"])
    # the backing (faces of the input mesh) is kept, the scatter points become instances
    Lk.new(iop.outputs[0], go.inputs[0])
    return ng


# ----------------------------------------------------------------------------------------------------------
# panel
# ----------------------------------------------------------------------------------------------------------
def _poly_frame(poly, normal=None):
    P = [Vector(p) for p in poly]
    c = sum(P, Vector()) / len(P)
    n = Vector()
    for i in range(len(P)):
        n += P[i].cross(P[(i + 1) % len(P)])
    n.normalize()
    if normal is not None:
        nn = Vector(normal).normalized()
        if n.dot(nn) < 0:
            n = -n
    u = (P[1] - P[0]).normalized()
    u = (u - n * u.dot(n)).normalized()
    v = n.cross(u)
    return c, u, v, n


def _inside_dist(pts2, poly2):
    """Signed distance (positive inside) of points to a convex/concave polygon edges (2D)."""
    d = np.full(len(pts2), np.inf)
    inside = np.zeros(len(pts2), dtype=bool)
    n = len(poly2)
    for i in range(n):
        a = poly2[i]; b = poly2[(i + 1) % n]
        ab = b - a
        t = np.clip(((pts2 - a) @ ab) / (ab @ ab), 0, 1)
        q = a + t[:, None] * ab
        d = np.minimum(d, np.linalg.norm(pts2 - q, axis=1))
        # crossing test
        cond = ((a[1] > pts2[:, 1]) != (b[1] > pts2[:, 1]))
        xint = a[0] + (pts2[:, 1] - a[1]) * ab[0] / (ab[1] + 1e-12)
        inside ^= cond & (pts2[:, 0] < xint)
    return np.where(inside, d, -d)


def _poisson(rng, poly2, rmin, max_pts):
    """Dart-throwing Poisson-disk inside the polygon bbox with grid acceleration."""
    lo = poly2.min(0); hi = poly2.max(0)
    cell = rmin / math.sqrt(2)
    gw = int((hi[0] - lo[0]) / cell) + 1; gh = int((hi[1] - lo[1]) / cell) + 1
    grid = -np.ones((gw, gh), dtype=np.int64)
    pts = []
    tries = max_pts * 30
    cand = rng.uniform(lo, hi, size=(tries, 2))
    ok = _inside_dist(cand, poly2) > -rmin * 0.6
    r2 = rmin * rmin
    for p in cand[ok]:
        gx = int((p[0] - lo[0]) / cell); gy = int((p[1] - lo[1]) / cell)
        good = True
        for ix in range(max(gx - 2, 0), min(gx + 3, gw)):
            for iy in range(max(gy - 2, 0), min(gy + 3, gh)):
                j = grid[ix, iy]
                if j >= 0:
                    q = pts[j]
                    if (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 < r2:
                        good = False; break
            if not good:
                break
        if good:
            grid[gx, gy] = len(pts)
            pts.append(p)
            if len(pts) >= max_pts:
                break
    return np.array(pts).reshape(-1, 2)


def build_moss_panel(polygon, depth=0.045, density=1.0, seed=0, normal=None, name="moss_panel", collection=None,
                     backing=True, fibres_per_m2=25.0, layers=2, proto_seed=0):
    """Real-geometry preserved moss filling a planar polygon.

    polygon  : 3+ world-space points of the mounting face (the board the moss is glued to)
    depth    : how far the top of the moss stands off that face toward `normal` (m); typical 0.03-0.06
    density  : 1.0 = commercial panel packing (~2,800 instances/m^2: cushions in two tiers + sheet-moss under-layer); >1 = fuller
    seed     : scatter seed (prototype set is shared, see proto_seed)
    normal   : outward direction (defaults to the polygon winding normal)
    Returns the root object (mesh with backing + GN scatter modifier)."""
    protos = build_prototypes(proto_seed)
    index = dict(protos["index"])
    rng = np.random.default_rng(seed + 977)
    prng = random.Random(seed)
    c, u, v, n = _poly_frame(polygon, normal)
    poly2 = np.array([[(Vector(p) - c).dot(u), (Vector(p) - c).dot(v)] for p in polygon])
    area = 0.5 * abs(np.sum(poly2[:, 0] * np.roll(poly2[:, 1], -1) - np.roll(poly2[:, 0], -1) * poly2[:, 1]))
    proto_obs = sorted(protos.objects, key=lambda o: o.name)
    radius = {i: o.get("moss_radius", 0.01) for i, o in enumerate(proto_obs)}
    height = {i: o.get("moss_height", 0.02) for i, o in enumerate(proto_obs)}

    # the moss sits on a sub-layer: the cushions stand on a bed whose surface is depth - cushion height
    bed = max(depth - 0.026, 0.0)
    P, ROT, SCL, IDX, VAR, SPC = [], [], [], [], [], []
    # large-scale dye batches + lumpy bed height (panels are assembled from hand-sized handfuls)
    batch_c = rng.uniform(poly2.min(0), poly2.max(0), size=(max(4, int(area / 0.02)), 2))
    batch_v = rng.uniform(0, 1, len(batch_c))
    lump_c = rng.uniform(poly2.min(0), poly2.max(0), size=(max(6, int(area / 0.006)), 2))
    lump_h = rng.uniform(-1, 1, len(lump_c))

    def field(p2, cs, vs, s):
        d2 = ((p2[:, None, :] - cs[None]) ** 2).sum(-1)
        w = np.exp(-d2 / (2 * s * s))
        return (w * vs[None]).sum(1) / (w.sum(1) + 1e-9)

    def emit(pts2, sp_names, weights, z_base, scl_rng, tilt_deg, var_jit=0.25):
        if not len(pts2):
            return
        pick = rng.choice(len(sp_names), size=len(pts2), p=np.array(weights) / sum(weights))
        bv = field(pts2, batch_c, batch_v, 0.09)
        lh = field(pts2, lump_c, lump_h, 0.035)
        inside = _inside_dist(pts2, poly2)
        for k, (p2, s) in enumerate(zip(pts2, pick)):
            ids = index[sp_names[s]]
            pi = ids[rng.integers(len(ids))]
            sc = rng.uniform(*scl_rng)
            # squash cushions that sit tight against the frame (they were pressed into the corner)
            edge = np.clip(inside[k] / 0.03, 0.0, 1.0)
            zs = sc * (0.75 + 0.25 * edge) * rng.uniform(0.85, 1.15)
            zb = z_base + lh[k] * 0.009
            world = c + u * p2[0] + v * p2[1] + n * zb
            P.append(world)
            # orientation: local Z -> panel normal, random spin, tilt
            spin = Quaternion(Vector((0, 0, 1)), rng.uniform(0, math.tau))
            tax = Vector((rng.normal(), rng.normal(), 0)).normalized()
            tilt = Quaternion(tax, math.radians(rng.uniform(0, tilt_deg)))
            frame = Matrix((u, v, n)).transposed().to_quaternion()
            q = frame @ tilt @ spin
            ROT.append((q.w, q.x, q.y, q.z))
            SCL.append((sc, sc, zs))
            IDX.append(pi)
            VAR.append(float(np.clip(bv[k] + rng.normal(0, var_jit * 0.4), 0, 1)))
            SPC.append(float(proto_obs[pi].get("moss_species", 0.0)) if "fibre" not in proto_obs[pi].name else 2.0)

    # 1) sheet-moss under-layer: hides the board in the gaps between cushions
    sheet = _poisson(rng, poly2, 0.022 / math.sqrt(max(density, 0.2)), int(area * 4000 * density) + 10)
    emit(sheet, ["sheet_mat"], [1.0], bed + 0.004, (0.9, 1.3), 10.0)
    # 2) reindeer cushions, two tiers so the surface is a deep lumpy pile, not a single layer of domes
    rmin = 0.026 / math.sqrt(max(density, 0.2))
    for tier in range(layers):
        pts = _poisson(rng, poly2, rmin * (1.0 + 0.15 * tier), int(area * 3000 * density) + 10)
        rng.shuffle(pts)
        keep = int(len(pts) * (1.0 if tier == 0 else 0.45))
        emit(pts[:keep], ["reindeer_fine", "reindeer_coarse"], [0.66, 0.34],
             bed + (0.0 if tier == 0 else 0.011), (0.85, 1.25), 10.0 + 6 * tier)
    # 3) stray pale fibres lying on the top (the white wisps in IMG_4967)
    nf = int(area * fibres_per_m2)
    fp = rng.uniform(poly2.min(0), poly2.max(0), size=(nf * 3, 2))
    fp = fp[_inside_dist(fp, poly2) > 0.01][:nf]
    emit(fp, ["fibre"], [1.0], depth - 0.004, (0.8, 1.2), 70.0, var_jit=0.0)

    # mesh: backing face (optional) + loose scatter vertices
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    verts = []
    if backing:
        bv_ = [bm.verts.new(Vector(p) + n * max(bed - 0.002, 0.0)) for p in polygon]
        f = bm.faces.new(bv_)
        if f.normal.dot(n) < 0:
            f.normal_flip()
    for p in P:
        verts.append(bm.verts.new(p))
    bm.to_mesh(me); bm.free()
    nb = len(polygon) if backing else 0
    npts = len(P)

    def put(nm, dt, vals, width):
        a = me.attributes.new(nm, dt, "POINT")
        arr = np.zeros((nb + npts, width), dtype=np.float32 if dt != "INT" else np.int32)
        if npts:
            arr[nb:] = np.array(vals).reshape(npts, width)
        if dt == "QUATERNION":
            arr[:nb] = (1, 0, 0, 0)
            a.data.foreach_set("value", arr.ravel())
        elif dt == "FLOAT_VECTOR":
            a.data.foreach_set("vector", arr.ravel())
        else:
            a.data.foreach_set("value", arr.ravel())
    put("moss_rot", "QUATERNION", ROT, 4)
    put("moss_scl", "FLOAT_VECTOR", SCL, 3)
    put("moss_proto", "INT", IDX, 1)
    put("moss_var", "FLOAT", VAR, 1)
    put("moss_species", "FLOAT", SPC, 1)
    me.materials.append(backing_material())
    ob = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(ob)
    md = ob.modifiers.new("moss_scatter", "NODES")
    md.node_group = _scatter_group(protos)
    if backing:
        _keep_backing(md)
    ob["sfo_kind"] = "moss_panel"
    ob["moss_instances"] = npts
    ob["moss_area_m2"] = float(area)
    return ob


def _keep_backing(md):
    """Join the backing face back in next to the instances (only once per node group)."""
    ng = md.node_group
    if ng.get("with_backing"):
        return
    N, Lk = ng.nodes, ng.links
    gi = next(x for x in N if x.bl_idname == "NodeGroupInput")
    go = next(x for x in N if x.bl_idname == "NodeGroupOutput")
    iop = next(x for x in N if x.bl_idname == "GeometryNodeInstanceOnPoints")
    # only loose vertices get instances: select points that are not part of a face
    # (backing verts belong to the face; Instance on Points on a mesh uses every vertex, so mask them)
    ef = N.new("GeometryNodeInputNamedAttribute"); ef.data_type = "FLOAT"
    ef.inputs["Name"].default_value = "moss_species"
    sel = N.new("GeometryNodeInputNamedAttribute"); sel.data_type = "FLOAT_VECTOR"
    sel.inputs["Name"].default_value = "moss_scl"
    ln = N.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"
    Lk.new(sel.outputs["Attribute"], ln.inputs[0])
    gt = N.new("FunctionNodeCompare"); gt.data_type = "FLOAT"; gt.operation = "GREATER_THAN"
    Lk.new(ln.outputs["Value"], gt.inputs[0]); gt.inputs[1].default_value = 0.01
    Lk.new(gt.outputs[0], iop.inputs["Selection"])
    jg = N.new("GeometryNodeJoinGeometry")
    dl = N.new("GeometryNodeDeleteGeometry"); dl.domain = "POINT"
    Lk.new(gi.outputs["Geometry"], dl.inputs["Geometry"])
    Lk.new(gt.outputs[0], dl.inputs["Selection"])
    Lk.new(dl.outputs[0], jg.inputs[0])
    Lk.new(iop.outputs[0], jg.inputs[0])
    Lk.new(jg.outputs[0], go.inputs[0])
    ng["with_backing"] = True


# ----------------------------------------------------------------------------------------------------------
# lattice integration
# ----------------------------------------------------------------------------------------------------------
def upgrade_lattice_moss(objs=None, density=1.0, hide_old=True, seed=0, depth=None, collection=None):
    """Replace every `<lattice>.moss` box infill (architecture.lattice_wall) with a real moss panel.
    The old object's triangular front faces give the panel outline; its back is the mounting face.
    Keeps the old mesh (hidden) so the change is reversible. Returns the new panel objects."""
    if objs is None:
        objs = [o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith(".moss")
                and not o.get("moss_upgraded")]
    out = []
    for o in objs:
        mw = o.matrix_world
        me = o.data
        tris = [p for p in me.polygons if len(p.vertices) == 3]
        quads = [p for p in me.polygons if len(p.vertices) == 4]
        for k, f in enumerate(tris):
            front = [mw @ me.vertices[i].co for i in f.vertices]
            nrm = (mw.to_3x3() @ f.normal).normalized()
            # panel thickness from the side quads that touch this triangle (front-to-back extent)
            vset = set(f.vertices)
            th = None
            for q in quads:
                if vset & set(q.vertices):
                    pts = [mw @ me.vertices[i].co for i in q.vertices]
                    ds = [(p - front[0]).dot(nrm) for p in pts]
                    th = max(abs(min(ds)), abs(max(ds)))
                    break
            th = th if th else 0.085
            back = [p - nrm * th for p in front]
            dep = depth if depth is not None else min(th, 0.06)
            # mount the moss so its top lands where the old front face was (recess from the frame unchanged)
            mount = [p - nrm * dep for p in front]
            ob = build_moss_panel(mount, depth=dep, density=density, seed=seed + 31 * k + len(out) * 7,
                                  normal=nrm, name=f"{o.name}.real.{k:02d}",
                                  collection=collection or (o.users_collection[0] if o.users_collection else None))
            out.append(ob)
            # dark box behind the moss (between wall and mounting board) so no light leaks
            if th > dep + 0.003:
                bme = bpy.data.meshes.new(f"{o.name}.box.{k:02d}")
                bm = bmesh.new()
                vb = [bm.verts.new(p) for p in back]
                vm = [bm.verts.new(p) for p in mount]
                for i in range(3):
                    j = (i + 1) % 3
                    bm.faces.new((vb[i], vb[j], vm[j], vm[i]))
                bm.to_mesh(bme); bm.free()
                bme.materials.append(backing_material())
                bo = bpy.data.objects.new(f"{o.name}.box.{k:02d}", bme)
                ob.users_collection[0].objects.link(bo)
        o["moss_upgraded"] = True
        if hide_old:
            o.hide_render = True
            o.hide_viewport = True
    return out
