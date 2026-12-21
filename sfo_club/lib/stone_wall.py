"""Carved limestone 3D tile wall as REAL geometry (Q1 quality pass).

The sculpted stone strip tile is the dominant surface of the SFO Club work room. Instead of bump/displacement on a
flat wall, every tile here is a real mesh: a library of carved tile variants (heightfield meshes at ~0.7 mm, with
the carving, eased/chipped arrises and sawn sides) instanced by Geometry Nodes on the wall grid with real joints,
recessed sanded grout, per-tile lippage/tilt, 180-degree turns and mirror variants, and cut tiles at the wall ends,
top and (optionally) bottom.

    import stone_wall as SW
    out = SW.build_stone_wall((6.2, 6.64), (0.0, 6.64), 2.98, base_height=0.10, name="arch.wall_back")
    out["tiles"], out["body"]                      # GN-instanced tile object, wall body (grout face + base)

Conventions match architecture.tiled_wall: the FINISHED tile face lies on the line p0->p1, room on the LEFT, the
wall body is behind it. Real-world meters. Materials: "stone_limestone_carved" (tiles) and "grout_sanded".

Per-tile carving (after IMG_4966/4967): one crease per tile (arc 60 % / straight 40 %), carved side is a scoop or a
flat facet that runs out toward the far edge, the crease is anything from a crisp chisel cliff to a soft fold,
sometimes a V-fold (both sides slope in) and 35 % get a second cut from the opposite side. Depth limited by a max
facet slope (6-14 deg), capped at 9 mm. Arrises eased 0.8 mm with random conchoidal chips and edge nicks; cut sides
are crisp. Vertex attributes for shading: "carve" (0 face .. 1 deepest) and "chip" (fresh broken stone).
"""
import math
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix

TILE_W = 0.115
TILE_H = 0.048
JOINT = 0.0025          # vertical joints between columns
COURSE_JOINT = 0.0008   # horizontal joints between strips within a column (near butt joint, IMG_4964)
THICK = 0.016
GROUT_DEPTH = 0.012

_LIB_CACHE = {}     # key -> dict(coll, params list, cut cache)


# ----------------------------------------------------------------------------------------------------------
# carving
# ----------------------------------------------------------------------------------------------------------
# carving strength (merge pass: bolder than Q1 default 5-11 deg / 6.5 mm so the relief reads under the physical rig)
CARVE = dict(slope_deg=(7.0, 15.0), max_depth=0.009)

def _boundary_point(rng, w, h, edge):
    t = rng.uniform(0.08, 0.92)
    return {0: (-w / 2 + t * w, -h / 2), 1: (w / 2, -h / 2 + t * h),
            2: (-w / 2 + t * w, h / 2), 3: (-w / 2, -h / 2 + t * h)}[edge]


def _crease(rng, w, h, kind=None, avoid_side=None):
    """Random crease across the tile. Returns params for _signed()."""
    kind = kind or ("arc" if rng.random() < 0.6 else "line")
    # mostly along the strip (left to right), else a steep diagonal or a corner cut
    r = rng.random()
    if r < 0.5:          # along the strip, short edge to short edge (the wavy horizontal creases of IMG_4964)
        e0, e1 = 3, 1
    elif r < 0.72:       # steep diagonal across the strip
        e0, e1 = 0, 2
    elif r < 0.86:
        e0, e1 = 0, rng.choice([1, 3])
    else:
        e0, e1 = 2, rng.choice([1, 3])
    a = np.array(_boundary_point(rng, w, h, e0)); b = np.array(_boundary_point(rng, w, h, e1))
    if e0 == 0 and e1 == 2 and abs(a[0] - b[0]) < 0.12 * w:   # keep it a diagonal, not a vertical stripe
        b[0] = np.clip(a[0] + rng.choice([-1, 1]) * rng.uniform(0.15, 0.55) * w, -w / 2 * 0.92, w / 2 * 0.92)
    p = dict(kind=kind, a=a, b=b)
    if kind == "arc":
        chord = np.linalg.norm(b - a)
        R = chord * rng.uniform(0.75, 3.0)
        mid = (a + b) / 2
        dirv = (b - a) / chord
        nrm = np.array([-dirv[1], dirv[0]]) * rng.choice([-1, 1])
        off = math.sqrt(max(R * R - (chord / 2) ** 2, 0.0))
        p.update(c=mid + nrm * off, R=R)
    p["side"] = rng.choice([-1.0, 1.0])
    # carve the larger-ish side: carved area fraction 0.3..0.8 of the tile (as in IMG_4966)
    gu, gv = np.meshgrid(np.linspace(-w / 2, w / 2, 41), np.linspace(-h / 2, h / 2, 17))
    frac = float((_signed(p, gu, gv) > 0).mean())
    if frac < 0.3 or (frac > 0.8 and rng.random() < 0.7):
        p["side"] = -p["side"]
    return p


def _signed(p, U, V):
    if p["kind"] == "arc":
        s = np.hypot(U - p["c"][0], V - p["c"][1]) - p["R"]
    else:
        a, b = p["a"], p["b"]
        d = (b - a) / np.linalg.norm(b - a)
        s = (U - a[0]) * (-d[1]) + (V - a[1]) * d[0]
    return s * p["side"]


def _smoothstep(e0, e1, x):
    t = np.clip((x - e0) / max(e1 - e0, 1e-9), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def variant_params(seed, w=TILE_W, h=TILE_H):
    rng = np.random.default_rng(seed)
    P = dict(seed=seed, w=w, h=h, cuts=[])
    if rng.random() < 0.93:
        n = 2 if rng.random() < 0.35 else 1
        for k in range(n):
            c = _crease(rng, w, h)
            c["slope"] = math.radians(rng.uniform(*CARVE["slope_deg"]))
            c["lip"] = rng.uniform(0.0008, 0.0022) if rng.random() < 0.55 else 0.0
            c["gamma"] = rng.uniform(1.6, 2.4)      # scoop curvature
            c["lin"] = rng.uniform(0.45, 0.95)      # share of linear slope at the crease -> crisp fold
            c["vfold"] = rng.uniform(0.15, 0.35) if rng.random() < 0.15 else 0.0
            if k == 1:   # second cut from the opposite side: flip so it carves the other end of the tile
                c["side"] = -P["cuts"][0]["side"]
            P["cuts"].append(c)
    # undulation (sawn/pressed face not perfectly flat) and chips
    P["und"] = [(rng.uniform(15, 60), rng.uniform(15, 60), rng.uniform(0, 6.3), rng.uniform(0.00005, 0.00018))
                for _ in range(4)]
    nchips = rng.poisson(2.2)
    P["chips"] = []
    for _ in range(nchips):
        e = int(rng.integers(4))
        P["chips"].append(dict(pt=np.array(_boundary_point(rng, w, h, e)), rad=rng.uniform(0.0012, 0.0050),
                               depth=rng.uniform(0.25, 0.6), ax=rng.uniform(0.5, 1.6), ph=rng.uniform(0, 6.3)))
    P["nick_ph"] = rng.uniform(0, 100, 6)
    P["ease"] = rng.uniform(0.0006, 0.0011)
    return P


def carve_depth(P, U, V, uncut=(True, True, True, True)):
    """Depth below the face (m, >=0) at tile coords U, V (tile centred). uncut: which sides (bottom, right, top,
    left) are factory edges (eased + chipped); False = sawn cut edge (crisp)."""
    w, h = P["w"], P["h"]
    depth = np.zeros_like(U)
    for c in P["cuts"]:
        s = _signed(c, U, V)
        # extent of the carved side (sample the tile)
        gu, gv = np.meshgrid(np.linspace(-w / 2, w / 2, 41), np.linspace(-h / 2, h / 2, 17))
        sg = _signed(c, gu, gv)
        S = max(sg.max(), 1e-4)
        d0 = min(CARVE["max_depth"], max(0.0018, S * math.tan(c["slope"])))
        # facet: flush with the face at the crease (a fold), descending to d0 at the far side of the tile.
        # Some creases get a small chisel lip (cliff) of `lip` depth.
        t = np.clip(s / S, 0.0, 1.0)
        a = c["lin"]
        dc = np.where(s > 0, d0 * (a * t + (1 - a) * t ** c["gamma"]), 0.0)
        if c["lip"] > 0:
            dc = dc + np.where(s > 0, c["lip"] * _smoothstep(0.0, 0.0008, s) * (1 - 0.5 * t), 0.0)
        if c["vfold"] > 0:   # the uncarved side tips slightly into the fold
            S2 = max((-sg).max(), 1e-4)
            dc = dc + np.where(s <= 0, d0 * c["vfold"] * np.clip(-s / S2, 0.0, 1.0) ** 1.2, 0.0)
        depth = np.maximum(depth, dc)
    carve = depth.copy()
    # slight face undulation
    for (fx, fy, ph, amp) in P["und"]:
        depth += amp * (0.5 + 0.5 * np.sin(U * fx * 6.283 / 1.0 * 0.1 + V * fy * 0.6 + ph))
    # distance to factory edges
    big = 1.0
    eb = (V + h / 2) if uncut[0] else big + 0 * V
    er = (w / 2 - U) if uncut[1] else big + 0 * U
    et = (h / 2 - V) if uncut[2] else big + 0 * V
    el = (U + w / 2) if uncut[3] else big + 0 * U
    e = np.minimum(np.minimum(eb, er), np.minimum(et, el))
    # edge nicks: small irregular loss along the arris (1D noise along the perimeter coordinate)
    per = U * 7.0 + V * 11.0
    nick = sum(np.sin(per * f + p) for f, p in zip((260, 540, 1130, 2200, 3900, 7100), P["nick_ph"]))
    nick = np.clip(nick / 3.0, 0, None) * 0.00035
    r = P["ease"] + nick * 0.8
    inside = np.clip(r - e, 0.0, None)
    ease = r - np.sqrt(np.clip(r * r - inside * inside, 0, None))
    ease = np.where(e < r, ease + nick * np.clip(1 - e / (r + 1e-9), 0, 1), 0.0)
    # chips (conchoidal: steep at the arris, feathering out), only on factory edges
    chip = np.zeros_like(U)
    for ch in P["chips"]:
        pt = ch["pt"]
        side_ok = [abs(pt[1] + h / 2) < 1e-6, abs(pt[0] - w / 2) < 1e-6, abs(pt[1] - h / 2) < 1e-6,
                   abs(pt[0] + w / 2) < 1e-6]
        if not any(sd and uc for sd, uc in zip(side_ok, uncut)):
            continue
        dx, dy = U - pt[0], V - pt[1]
        ang = np.arctan2(dy, dx)
        rad = ch["rad"] * (1.0 + 0.22 * np.sin(3 * ang + ch["ph"]) + 0.12 * np.sin(7 * ang + 2 * ch["ph"]))
        q = np.hypot(dx * ch["ax"], dy / ch["ax"]) / rad
        chip = np.maximum(chip, np.where(q < 1, ch["depth"] * ch["rad"] * np.clip(1 - q, 0, 1) ** 1.6, 0.0))
    depth = depth + ease + chip
    return depth, carve, chip


# ----------------------------------------------------------------------------------------------------------
# meshes
# ----------------------------------------------------------------------------------------------------------
def _axis(a, b, res, refine_a, refine_b):
    n = max(2, int(round((b - a) / res)) + 1)
    xs = list(np.linspace(a, b, n))
    for (on, e, sgn) in ((refine_a, a, 1), (refine_b, b, -1)):
        offs = (0.00012, 0.0003, 0.00055, 0.0009) if on else (0.0001, 0.00025)
        xs += [e + sgn * o for o in offs if 0 < o < (b - a) / 2]
    return np.unique(np.round(np.array(xs), 7))


def tile_mesh(name, P, rect=None, res=0.0007, thick=THICK):
    """Mesh for variant P over the sub-rectangle rect=(u0, u1, v0, v1) of the tile (default: whole tile).
    Local axes: x = along the wall, z = up, +y = out of the wall (face at y=0). Origin = full tile centre."""
    w, h = P["w"], P["h"]
    u0, u1, v0, v1 = rect or (-w / 2, w / 2, -h / 2, h / 2)
    eps = 1e-6
    uncut = (abs(v0 + h / 2) < eps, abs(u1 - w / 2) < eps, abs(v1 - h / 2) < eps, abs(u0 + w / 2) < eps)
    us = _axis(u0, u1, res, uncut[3], uncut[1])
    vs = _axis(v0, v1, res, uncut[0], uncut[2])
    U, V = np.meshgrid(us, vs)               # shape (nv, nu)
    D, carve, chip = carve_depth(P, U, V, uncut)
    if not all(uncut):                       # sawn edges: a hair of arris so they catch light
        e = np.full_like(U, 1.0)
        if not uncut[0]: e = np.minimum(e, V - v0)
        if not uncut[1]: e = np.minimum(e, u1 - U)
        if not uncut[2]: e = np.minimum(e, v1 - V)
        if not uncut[3]: e = np.minimum(e, U - u0)
        D = D + np.where(e < 0.00025, (0.00025 - e) * 0.8, 0.0)
    nv, nu = U.shape
    top = np.stack([U.ravel(), -D.ravel(), V.ravel()], axis=1)
    # boundary loop (CCW seen from +y): bottom row l->r, right col b->t, top row r->l, left col t->b
    idx = np.arange(nv * nu).reshape(nv, nu)
    loop = list(idx[0, :]) + list(idx[1:, -1]) + list(idx[-1, -2::-1]) + list(idx[-2:0:-1, 0])
    back = top[loop].copy(); back[:, 1] = -thick
    verts = np.concatenate([top, back])
    nt = len(top)
    faces = []
    a = idx[:-1, :-1].ravel(); b = idx[:-1, 1:].ravel(); c = idx[1:, 1:].ravel(); d = idx[1:, :-1].ravel()
    quads = np.stack([a, d, c, b], axis=1)   # normal +y
    nl = len(loop)
    side = np.array([[loop[k], loop[(k + 1) % nl], nt + (k + 1) % nl, nt + k] for k in range(nl)])
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(verts)); me.vertices.foreach_set("co", verts.ravel().astype(np.float32))
    allf = [quads, side]
    nq = len(quads) + len(side)
    me.loops.add(nq * 4 + nl)
    me.polygons.add(nq + 1)
    li = np.concatenate([quads.ravel(), side.ravel(), np.arange(nt, nt + nl)[::-1]])
    me.loops.foreach_set("vertex_index", li.astype(np.int32))
    starts = np.concatenate([np.arange(nq) * 4, [nq * 4]]).astype(np.int32)
    me.polygons.foreach_set("loop_start", starts)
    me.update(calc_edges=True)
    me.validate()
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    # attributes
    dmax = max(float(carve.max()), 1e-6)
    ca = np.concatenate([np.clip(carve.ravel() / 0.0065, 0, 1), np.zeros(nl)]).astype(np.float32)
    cp = np.concatenate([np.clip(chip.ravel() / 0.0015, 0, 1), np.zeros(nl)]).astype(np.float32)
    for nm, arr in (("carve", ca), ("chip", cp)):
        at = me.attributes.new(nm, "FLOAT", "POINT")
        at.data.foreach_set("value", arr)
    me.shade_smooth()
    if hasattr(me, "set_sharp_from_angle"):
        me.set_sharp_from_angle(angle=math.radians(55))
    return me


# ----------------------------------------------------------------------------------------------------------
# materials
# ----------------------------------------------------------------------------------------------------------
def _n(nt, t, loc, **kw):
    n = nt.nodes.new(t); n.location = loc
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def material_limestone(name="stone_limestone_carved", color=(0.56, 0.52, 0.465), grey=(0.40, 0.39, 0.375),
                       sss=0.12, dust=0.35):
    """Limestone for the real-geometry tiles: grey cloudy mottling, sandy grain (bump), pores (pits), elongated
    fossil/calcite specks, per-tile tone (Object Info random), subsurface, faint dust in the carved hollows
    (carve attribute x local AO) and lighter fresh stone on chips."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; Lk = nt.links.new
    N.clear()
    out = _n(nt, "ShaderNodeOutputMaterial", (1400, 0))
    bsdf = _n(nt, "ShaderNodeBsdfPrincipled", (1100, 0))
    Lk(bsdf.outputs[0], out.inputs[0])
    tc = _n(nt, "ShaderNodeTexCoord", (-1400, 0))
    oi = _n(nt, "ShaderNodeObjectInfo", (-1400, -300))
    # per-instance offset so equal variants don't share texture
    off = _n(nt, "ShaderNodeVectorMath", (-1200, -300), operation="MULTIPLY")
    off.inputs[1].default_value = (37.13, 11.71, 23.39)
    Lk(oi.outputs["Random"], off.inputs[0])
    co = _n(nt, "ShaderNodeVectorMath", (-1000, 0), operation="ADD")
    Lk(tc.outputs["Object"], co.inputs[0]); Lk(off.outputs[0], co.inputs[1])
    P = co.outputs[0]

    def noise(loc, scale, detail=4, rough=0.55, dist=0.0):
        nz = _n(nt, "ShaderNodeTexNoise", loc)
        nz.inputs["Scale"].default_value = scale; nz.inputs["Detail"].default_value = detail
        nz.inputs["Roughness"].default_value = rough; nz.inputs["Distortion"].default_value = dist
        Lk(P, nz.inputs["Vector"])
        return nz

    def ramp(loc, src, a, b, ca=(0, 0, 0, 1), cb=(1, 1, 1, 1)):
        r = _n(nt, "ShaderNodeValToRGB", loc)
        r.color_ramp.elements[0].position = a; r.color_ramp.elements[0].color = ca
        r.color_ramp.elements[1].position = b; r.color_ramp.elements[1].color = cb
        Lk(src, r.inputs[0])
        return r

    def mix(loc, fac, a, b, blend="MIX"):
        mx = _n(nt, "ShaderNodeMix", loc, data_type="RGBA", blend_type=blend)
        Lk(fac, mx.inputs["Factor"]) if not isinstance(fac, float) else None
        if isinstance(fac, float):
            mx.inputs["Factor"].default_value = fac
        for sock, v in ((6, a), (7, b)):
            if isinstance(v, tuple):
                mx.inputs[sock].default_value = v
            else:
                Lk(v, mx.inputs[sock])
        return mx

    # cloudy grey mottling (large), broken by sand
    mot = noise((-800, 300), 14.0, 8, 0.62, 0.3)
    sand = noise((-800, 100), 600.0, 6, 0.62)
    mt = _n(nt, "ShaderNodeMath", (-600, 300), operation="ADD")
    Lk(mot.outputs["Fac"], mt.inputs[0])
    sc = _n(nt, "ShaderNodeMath", (-700, 150), operation="MULTIPLY"); sc.inputs[1].default_value = 0.25
    Lk(sand.outputs["Fac"], sc.inputs[0]); Lk(sc.outputs[0], mt.inputs[1])
    mr = ramp((-450, 300), mt.outputs[0], 0.53, 0.76)
    base = mix((-200, 300), mr.outputs[0], color + (1,), grey + (1,))
    # per-tile tone (+-5 %) and a slight warm/cool shift
    tone = _n(nt, "ShaderNodeMapRange", (-450, -500))
    tone.inputs["To Min"].default_value = 0.92; tone.inputs["To Max"].default_value = 1.06
    Lk(oi.outputs["Random"], tone.inputs["Value"])
    tcol = _n(nt, "ShaderNodeCombineColor", (-250, -500))
    for i in range(3):
        Lk(tone.outputs[0], tcol.inputs[i])
    c1 = mix((0, 300), 1.0, base.outputs[2], tcol.outputs[0], "MULTIPLY")
    Lk(base.outputs[2], c1.inputs[6]); Lk(tcol.outputs[0], c1.inputs[7])
    # fine dark grains
    grain = noise((-800, -100), 1300.0, 2, 0.5)
    gr = ramp((-600, -100), grain.outputs["Fac"], 0.56, 0.70, (1, 1, 1, 1), (0.50, 0.48, 0.46, 1))
    c2 = mix((200, 300), 1.0, c1.outputs[2], gr.outputs[0], "MULTIPLY")
    # pores: small voronoi pits
    vor = _n(nt, "ShaderNodeTexVoronoi", (-800, -300), feature="F1"); vor.inputs["Scale"].default_value = 420.0
    vor.inputs["Randomness"].default_value = 1.0
    Lk(P, vor.inputs["Vector"])
    pore = ramp((-600, -300), vor.outputs["Distance"], 0.08, 0.20, (1, 1, 1, 1), (0, 0, 0, 1))
    # thin out pores with a mask noise
    pmask = noise((-800, -500), 60.0, 2, 0.5)
    pmr = ramp((-600, -500), pmask.outputs["Fac"], 0.32, 0.50)
    poreM = _n(nt, "ShaderNodeMath", (-400, -300), operation="MULTIPLY")
    Lk(pore.outputs[0], poreM.inputs[0]); Lk(pmr.outputs[0], poreM.inputs[1])
    c3 = mix((400, 300), poreM.outputs[0], c2.outputs[2], (0.40, 0.38, 0.35, 1))
    Lk(c2.outputs[2], c3.inputs[6])
    # fossil / calcite specks: stretched voronoi cells, slightly lighter or darker shards
    st = _n(nt, "ShaderNodeVectorMath", (-1000, -700), operation="MULTIPLY")
    st.inputs[1].default_value = (1.0, 1.0, 3.2)
    Lk(P, st.inputs[0])
    fv = _n(nt, "ShaderNodeTexVoronoi", (-800, -700), feature="F1"); fv.inputs["Scale"].default_value = 140.0
    Lk(st.outputs[0], fv.inputs["Vector"])
    fr = ramp((-600, -700), fv.outputs["Distance"], 0.035, 0.07, (1, 1, 1, 1), (0, 0, 0, 1))
    fsel = ramp((-600, -900), fv.outputs["Color"], 0.78, 0.80)       # only some cells are fossils
    fsel.inputs[0].default_value = 0
    sepc = _n(nt, "ShaderNodeSeparateColor", (-750, -900))
    Lk(fv.outputs["Color"], sepc.inputs[0]); Lk(sepc.outputs[0], fsel.inputs[0])
    fm = _n(nt, "ShaderNodeMath", (-400, -700), operation="MULTIPLY")
    Lk(fr.outputs[0], fm.inputs[0]); Lk(fsel.outputs[0], fm.inputs[1])
    fcol = mix((-200, -800), sepc.outputs[1], (0.50, 0.48, 0.44, 1), (0.86, 0.84, 0.80, 1))
    c4 = mix((600, 300), fm.outputs[0], c3.outputs[2], fcol.outputs[2])
    Lk(c3.outputs[2], c4.inputs[6]); Lk(fcol.outputs[2], c4.inputs[7])
    # dust in carved hollows: carve attribute x (1 - local AO)
    carve = _n(nt, "ShaderNodeAttribute", (200, -100), attribute_name="carve")
    ao = _n(nt, "ShaderNodeAmbientOcclusion", (200, -300), only_local=True, samples=6)
    ao.inputs["Distance"].default_value = 0.012
    inv = _n(nt, "ShaderNodeMath", (400, -300), operation="SUBTRACT"); inv.inputs[0].default_value = 1.0
    Lk(ao.outputs["AO"], inv.inputs[1])
    dm = _n(nt, "ShaderNodeMath", (550, -150), operation="MULTIPLY_ADD")
    Lk(carve.outputs["Fac"], dm.inputs[0]); dm.inputs[1].default_value = 0.45
    Lk(inv.outputs[0], dm.inputs[2])
    dn = noise((350, -500), 300.0, 3, 0.6)
    dmm = _n(nt, "ShaderNodeMath", (700, -200), operation="MULTIPLY")
    Lk(dm.outputs[0], dmm.inputs[0]); Lk(dn.outputs["Fac"], dmm.inputs[1])
    dmk = _n(nt, "ShaderNodeMath", (850, -200), operation="MULTIPLY", use_clamp=True)
    dmk.inputs[1].default_value = dust * 1.6
    Lk(dmm.outputs[0], dmk.inputs[0])
    c5 = mix((800, 300), dmk.outputs[0], c4.outputs[2], (0.60, 0.57, 0.52, 1))
    Lk(c4.outputs[2], c5.inputs[6])
    # fresh lighter stone in chips
    chip = _n(nt, "ShaderNodeAttribute", (600, -500), attribute_name="chip")
    chm = _n(nt, "ShaderNodeMath", (800, -500), operation="MULTIPLY", use_clamp=True)
    chm.inputs[1].default_value = 0.6
    Lk(chip.outputs["Fac"], chm.inputs[0])
    c6 = mix((950, 300), chm.outputs[0], c5.outputs[2], (0.80, 0.78, 0.74, 1))
    Lk(c5.outputs[2], c6.inputs[6])
    Lk(c6.outputs[2], bsdf.inputs["Base Color"])
    # roughness: dust / chips slightly different
    rr = _n(nt, "ShaderNodeMapRange", (900, -350))
    rr.inputs["To Min"].default_value = 0.80; rr.inputs["To Max"].default_value = 0.95
    Lk(dmk.outputs[0], rr.inputs["Value"])
    Lk(rr.outputs[0], bsdf.inputs["Roughness"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.35
    # subsurface (limestone is slightly translucent at the mm scale)
    bsdf.inputs["Subsurface Weight"].default_value = sss
    bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.78, 0.55)
    bsdf.inputs["Subsurface Scale"].default_value = 0.0025
    # bump: sandy grain + pores (geometry carries all the carving)
    bh = _n(nt, "ShaderNodeMath", (700, -700), operation="MULTIPLY_ADD")
    Lk(sand.outputs["Fac"], bh.inputs[0]); bh.inputs[1].default_value = 1.0
    pneg = _n(nt, "ShaderNodeMath", (550, -800), operation="MULTIPLY"); pneg.inputs[1].default_value = -1.2
    Lk(poreM.outputs[0], pneg.inputs[0]); Lk(pneg.outputs[0], bh.inputs[2])
    g2 = _n(nt, "ShaderNodeMath", (850, -700), operation="MULTIPLY_ADD")
    Lk(grain.outputs["Fac"], g2.inputs[0]); g2.inputs[1].default_value = 0.4; Lk(bh.outputs[0], g2.inputs[2])
    bump = _n(nt, "ShaderNodeBump", (1000, -600))
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = 0.0018
    Lk(g2.outputs[0], bump.inputs["Height"])
    Lk(bump.outputs[0], bsdf.inputs["Normal"])
    return m


def material_grout(name="grout_sanded", color=(0.52, 0.50, 0.47)):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = _n(nt, "ShaderNodeTexCoord", (-800, 0))
    nz = _n(nt, "ShaderNodeTexNoise", (-600, 0)); nz.inputs["Scale"].default_value = 1500.0
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    nz2 = _n(nt, "ShaderNodeTexNoise", (-600, 250)); nz2.inputs["Scale"].default_value = 40.0
    nt.links.new(tc.outputs["Object"], nz2.inputs["Vector"])
    r = _n(nt, "ShaderNodeValToRGB", (-350, 250))
    r.color_ramp.elements[0].color = tuple(c * 0.85 for c in color) + (1,)
    r.color_ramp.elements[1].color = tuple(min(1, c * 1.12) for c in color) + (1,)
    nt.links.new(nz2.outputs["Fac"], r.inputs[0])
    nt.links.new(r.outputs[0], b.inputs["Base Color"])
    bp = _n(nt, "ShaderNodeBump", (-300, -200)); bp.inputs["Distance"].default_value = 0.0003
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs[0], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = 0.95
    return m


# ----------------------------------------------------------------------------------------------------------
# library of variants + instancing
# ----------------------------------------------------------------------------------------------------------
def _lib(tile_w, tile_h, n_variants, seed, res, thick):
    key = (round(tile_w, 5), round(tile_h, 5), n_variants, seed, res, thick)
    if key in _LIB_CACHE and _LIB_CACHE[key]["objs"][0].name in bpy.data.objects:
        return _LIB_CACHE[key]
    mat = material_limestone()
    objs, params = [], []
    for i in range(n_variants):
        P = variant_params(seed * 1000 + i, tile_w, tile_h)
        me = tile_mesh(f"stonetile_s{seed}_v{i:03d}", P, res=res, thick=thick)
        me.materials.append(mat)
        ob = bpy.data.objects.new(me.name, me)
        objs.append(ob); params.append(P)
    L = dict(key=key, objs=objs, params=params, cuts={}, res=res, thick=thick, seed=seed)
    _LIB_CACHE[key] = L
    return L


def _cut_obj(L, vi, rect_mm):
    k = (vi,) + rect_mm
    if k in L["cuts"]:
        return L["cuts"][k]
    P = L["params"][vi]
    rect = tuple(x / 1000.0 for x in rect_mm)
    nm = "stonetile_s%d_v%03d_c%+05d%+05d%+04d%+04d" % ((L["seed"], vi) + rect_mm)
    me = tile_mesh(nm, P, rect=rect, res=L["res"], thick=L["thick"])
    me.materials.append(material_limestone())
    ob = bpy.data.objects.new(nm, me)
    L["cuts"][k] = ob
    return ob


def _gn_tree(name, coll):
    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N = ng.nodes; Lk = ng.links.new
    gi = N.new("NodeGroupInput"); go = N.new("NodeGroupOutput")
    ci = N.new("GeometryNodeCollectionInfo")
    ci.inputs["Collection"].default_value = coll
    ci.inputs["Separate Children"].default_value = True
    ci.inputs["Reset Children"].default_value = True
    iop = N.new("GeometryNodeInstanceOnPoints")
    Lk(gi.outputs[0], iop.inputs["Points"])
    Lk(ci.outputs[0], iop.inputs["Instance"])
    iop.inputs["Pick Instance"].default_value = True
    na = N.new("GeometryNodeInputNamedAttribute"); na.data_type = "INT"; na.inputs["Name"].default_value = "variant"
    Lk(na.outputs["Attribute"], iop.inputs["Instance Index"])
    nr = N.new("GeometryNodeInputNamedAttribute"); nr.data_type = "FLOAT_VECTOR"; nr.inputs["Name"].default_value = "rot"
    e2r = N.new("FunctionNodeEulerToRotation")
    Lk(nr.outputs["Attribute"], e2r.inputs[0]); Lk(e2r.outputs[0], iop.inputs["Rotation"])
    ns = N.new("GeometryNodeInputNamedAttribute"); ns.data_type = "FLOAT_VECTOR"; ns.inputs["Name"].default_value = "scl"
    Lk(ns.outputs["Attribute"], iop.inputs["Scale"])
    Lk(iop.outputs[0], go.inputs[0])
    return ng


def _link(ob, collection):
    (collection or bpy.context.scene.collection).objects.link(ob)


def build_stone_wall(p0, p1, height, z0=0.0, base_height=0.10, base_material="carpet_edge_black",
                     base_depth=0.012, tile_w=TILE_W, tile_h=TILE_H, joint=JOINT, course_joint=COURSE_JOINT, thickness=THICK,
                     grout_depth=GROUT_DEPTH, body_thickness=0.10, n_variants=32, variant_seed=1, seed=0,
                     column_offset=1.0, offset_steps=8, tilt_deg=0.18, lippage=0.0003, flips=True,
                     res=0.0007, clip_top=True, clip_bottom=None, clip_ends=True, cut_pool=6,
                     name="stone_wall", collection=None):
    """Straight carved-stone tile wall from p0 to p1 (plan, m) with real tile geometry.

    Finished tile face on the line p0->p1 (room on the LEFT); tiles `thickness` deep, grout `grout_depth` below
    the face, wall body behind. Layout: stacked columns (straight vertical joints) of tile_w x tile_h landscape
    strips (vertical joints `joint`, near-butt horizontal joints `course_joint`), each column shifted by a random fraction (`column_offset`, quantised to `offset_steps`) of a course.
    Tiles crossing the wall ends/top/bottom are real cut tiles (sawn edge, no chips) unless that clip is off;
    clip_bottom defaults to off when a base hides the bottom course.
    Variants: `n_variants` carved tiles (seed `variant_seed`, shared between walls), each also used turned 180
    deg and mirrored (flips) -> 4x looks. Per tile: tilt +-tilt_deg, lippage +-lippage m.
    Returns dict(body=wall body object, tiles=instancer object, n_tiles=int, n_meshes=int)."""
    a, b = Vector((p0[0], p0[1])), Vector((p1[0], p1[1]))
    d = (b - a).normalized()
    n = Vector((-d.y, d.x))
    Lw = (b - a).length
    if clip_bottom is None:
        clip_bottom = base_height <= 0
    # wall body: its face is the grout plane
    import architecture as ARCH
    gb = n * (-grout_depth)
    body = ARCH.tiled_wall(tuple(a + gb), tuple(b + gb), height, material="stone_tile_sculpted",
                           base_height=base_height, base_material=base_material, thickness=body_thickness,
                           base_depth=base_depth + grout_depth, z0=z0, name=name + ".body", collection=collection)
    gm = material_grout()
    for i, s in enumerate(body.material_slots):
        if s.material and s.material.name.startswith("stone_tile_sculpted"):
            body.material_slots[i].material = gm
    # variants
    L = _lib(tile_w, tile_h, n_variants, variant_seed, res, thickness)
    rng = np.random.default_rng(seed)
    pu, pv = tile_w + joint, tile_h + course_joint
    ncols = int(math.ceil(Lw / pu))
    pts, var_names, rots, scls = [], [], [], []
    zb, zt = z0, z0 + height
    for ci in range(ncols):
        uc = joint / 2 + ci * pu + tile_w / 2
        off = (rng.integers(offset_steps) / offset_steps) * pv * column_offset
        vstart = zb + course_joint / 2 + tile_h / 2 - off
        k = 0
        while True:
            vc = vstart + k * pv
            k += 1
            if vc - tile_h / 2 > zt:
                break
            if vc + tile_h / 2 < zb:
                continue
            ru0, ru1, rv0, rv1 = -tile_w / 2, tile_w / 2, -tile_h / 2, tile_h / 2
            cut = False
            if clip_ends and uc + tile_w / 2 > Lw:
                ru1 = Lw - uc; cut = True
            if clip_ends and uc - tile_w / 2 < 0:
                ru0 = -uc; cut = True
            if clip_top and vc + tile_h / 2 > zt:
                rv1 = zt - vc; cut = True
            if clip_bottom and vc - tile_h / 2 < zb:
                rv0 = zb - vc; cut = True
            if ru1 - ru0 < 0.002 or rv1 - rv0 < 0.002:
                continue
            if cut:
                vi = int(rng.integers(min(cut_pool, n_variants)))
                rect_mm = tuple(int(round(x * 1000)) for x in (ru0, ru1, rv0, rv1))
                ob = _cut_obj(L, vi, rect_mm)
                spin, mir = 0.0, 1.0
            else:
                vi = int(rng.integers(n_variants))
                ob = L["objs"][vi]
                spin = math.pi if (flips and rng.random() < 0.5) else 0.0
                mir = -1.0 if (flips and rng.random() < 0.5) else 1.0
            tx = math.radians(tilt_deg) * rng.uniform(-1, 1)
            tz = math.radians(tilt_deg) * rng.uniform(-1, 1)
            ty = spin + math.radians(0.12) * rng.uniform(-1, 1)
            lip = lippage * rng.uniform(-1, 1)
            pts.append((uc, lip, vc)); var_names.append(ob.name); rots.append((tx, ty, tz)); scls.append((mir, 1, 1))
    # instance collection: children sorted by name (Collection Info "Separate Children" order)
    used = sorted(set(var_names), key=str.lower)
    index = {nm: i for i, nm in enumerate(used)}
    ic = bpy.data.collections.new(name + ".tileset")
    for nm in used:
        ic.objects.link(bpy.data.objects[nm])
    # point cloud in the wall frame (x along wall, y out of the wall, z up)
    me = bpy.data.meshes.new(name + ".tilepoints")
    P = np.array(pts, dtype=np.float32)
    me.vertices.add(len(P)); me.vertices.foreach_set("co", P.ravel())
    at = me.attributes.new("variant", "INT", "POINT")
    at.data.foreach_set("value", np.array([index[v] for v in var_names], dtype=np.int32))
    for nm, arr in (("rot", rots), ("scl", scls)):
        at = me.attributes.new(nm, "FLOAT_VECTOR", "POINT")
        at.data.foreach_set("vector", np.array(arr, dtype=np.float32).ravel())
    tiles = bpy.data.objects.new(name, me)
    tiles.matrix_world = Matrix(((d.x, n.x, 0, a.x), (d.y, n.y, 0, a.y), (0, 0, 1, 0), (0, 0, 0, 1)))
    _link(tiles, collection)
    mod = tiles.modifiers.new("tiles", "NODES")
    mod.node_group = _gn_tree(name + ".instancer", ic)
    tiles["stone_wall"] = True
    return dict(body=body, tiles=tiles, n_tiles=len(pts), n_meshes=len(used), collection=ic)


def replace_tiled_walls(names=("arch.wall_back", "arch.wall_left"), height=None, **kw):
    """Swap architecture.tiled_wall objects built by build_room*/tiled_wall for real-geometry stone walls.
    Reads each wall's ends/height/base from its mesh; keeps object names (the body gets the old name)."""
    out = {}
    for nm in names:
        ob = bpy.data.objects.get(nm)
        if ob is None:
            continue
        coll = ob.users_collection[0] if ob.users_collection else None
        p0, p1, h, z0, bh = _tiled_wall_frame(ob)
        bpy.data.objects.remove(ob, do_unlink=True)
        r = build_stone_wall(p0, p1, height or h, z0=z0, base_height=bh, name=nm, collection=coll, **kw)
        r["body"].name = nm
        r["tiles"].name = nm + ".tiles"
        out[nm] = r
    return out


def _tiled_wall_frame(ob):
    """Recover p0, p1, height, z0, base height from a tiled_wall mesh (finished face = first polygon)."""
    me = ob.data
    mw = ob.matrix_world
    f = me.polygons[0]
    vs = [mw @ me.vertices[i].co for i in f.vertices]
    # face listed reversed: [A0 top, B0 top, B0 z0, A0 z0][::-1] -> (A0,z0),(B0,z0),(B0,zt),(A0,zt) reversed
    zs = [v.z for v in vs]
    z0, zt = min(zs), max(zs)
    bottoms = [v for v in vs if abs(v.z - z0) < 1e-6]
    # orientation: face normal points to the room (left of p0->p1)
    nrm = (mw.to_3x3() @ f.normal).normalized()
    A, B = bottoms[0], bottoms[1]
    dvec = (B - A).normalized()
    if (dvec.y * -1 * nrm.x + dvec.x * nrm.y) < 0:   # left normal of d is (-dy, dx)
        A, B = B, A
    bh = 0.0
    if len(ob.material_slots) > 1:
        zb = [ (mw @ v.co).z for v in me.vertices]
        # base box top = second smallest distinct z
        uz = sorted(set(round(z, 5) for z in zb))
        bh = (uz[1] - z0) if len(uz) > 2 else 0.0
    return (A.x, A.y), (B.x, B.y), zt - z0, z0, bh


def build_room_stone_walls(spec=None, names=("arch.wall_back", "arch.wall_left"), **kw):
    """For architecture.build_room_measured(): replace its two tiled walls (desk wall y=D, lattice wall x=0)
    with real-geometry stone walls of the same extent. kw go to build_stone_wall()."""
    import architecture as ARCH
    s = dict(ARCH.ROOM_MEASURED, **(spec or {}))
    W, D, H, bh = s["width"], s["depth"], s["soffit_z"], s["base_h"]
    ends = {"arch.wall_back": ((W, D), (0.0, D)), "arch.wall_left": ((0.0, D), (0.0, 0.0))}
    out = {}
    for i, nm in enumerate(names):
        ob = bpy.data.objects.get(nm)
        coll = ob.users_collection[0] if ob and ob.users_collection else None
        if ob:
            bpy.data.objects.remove(ob, do_unlink=True)
        p0, p1 = ends[nm]
        r = build_stone_wall(p0, p1, H, base_height=bh, seed=17 + i, name=nm, collection=coll, **kw)
        r["body"].name = nm
        r["tiles"].name = nm + ".tiles"
        out[nm] = r
    return out
