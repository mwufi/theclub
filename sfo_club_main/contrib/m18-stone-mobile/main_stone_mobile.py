"""M18 stone-mobile: the spiral mobile hanging in the stair void (IMG_4976, IMG_4978, IMG_5039).

An ORIGINAL piece in the spirit of the photographed mobile: a forged black steel ring hung just under the ceiling, a
round steel bar spiralling down from it in a helix, and long strands of chain carrying river stones, hammered cast
bronze pebbles, ribbed seed pods, stacked stones, wooden beads and leaf-shaped metal blades. Every object is its own
seeded mesh (real geometry: hammer dimples, ribs, ruffles, drilled holes), so no two stones are alike.

    import sys; sys.path.insert(0, "/mnt/project-files/sfo_club_main/contrib/m18-stone-mobile")
    import main_stone_mobile as SM
    root = SM.build_stone_mobile(location=(14.5, 1.6, 3.0), rotation_z=0.0, collection=coll, seed=0)

`location` is the CEILING point above the ring centre (z = the ceiling the mobile hangs from). Everything else is
measured down from it. Only bpy / bmesh / mathutils are used; lib/ is not imported or edited.
"""
import math
import random

import bmesh
import bpy
from mathutils import Vector, Matrix, noise

TAU = 2.0 * math.pi

DEFAULTS = dict(
    drop=0.20,            # ceiling to ring centre
    ring_d=1.00,          # ring centreline diameter (IMG_4978 through M0's camera: 0.9-1.1 m)
    ring_bar=0.022,       # ring bar diameter
    rod_d=0.016,          # helix bar diameter
    helix_turns=2.2,      # turns of the helix below the ring (IMG_5039 shows ~2 full turns)
    helix_drop=4.10,      # vertical drop of the helix
    helix_taper=1.0,      # helix radius at the bottom / ring radius (photo: constant, so strands meet the bar)
    n_strands=5,          # chains hanging from the ring (IMG_4978 shows ~5)
    strand_len=(3.0, 4.7),  # min / max strand length below the ring
    n_hangers=3,          # suspension cables ring -> ceiling
    stone_frac=0.30,      # share of river stones among the big pieces (the rest is cast bronze)
    chain=True,           # chain links in the gaps (False = plain 1.5 mm cable, much lighter)
    detail=1.0,           # mesh density multiplier (0.5 for far shots)
)

# --------------------------------------------------------------------------------------------- helpers

def _coll(collection):
    return collection if collection is not None else bpy.context.scene.collection


def _empty(name, location, rotation_z, collection, parent=None, size=0.3):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = size
    e.location = location
    e.rotation_euler = (0.0, 0.0, rotation_z)
    _coll(collection).objects.link(e)
    if parent is not None:
        e.parent = parent
    return e


def _finish(bm, name, collection, parent, mats, smooth=True, location=(0, 0, 0), attrs=None):
    """bmesh -> object. attrs: {name: per-vertex list} written as POINT float attributes."""
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    if smooth:
        me.shade_smooth()
    if attrs:
        for an, vals in attrs.items():
            a = me.attributes.new(an, "FLOAT", "POINT")
            a.data.foreach_set("value", vals)
    ob = bpy.data.objects.new(name, me)
    ob.location = location
    _coll(collection).objects.link(ob)
    if parent is not None:
        ob.parent = parent
    return ob


def _tube(bm, pts, r, seg=10, mi=0, cap=True, attr=None, aval=0.0):
    """Sweep a circle of radius r along pts (list of Vector). Parallel-transport frames."""
    n = len(pts)
    if n < 2:
        return []
    tans = []
    for i in range(n):
        a = pts[max(i - 1, 0)]
        b = pts[min(i + 1, n - 1)]
        tans.append((b - a).normalized())
    up = Vector((0, 0, 1)) if abs(tans[0].z) < 0.9 else Vector((1, 0, 0))
    nrm = tans[0].cross(up).normalized()
    rings = []
    for i in range(n):
        if i > 0:
            ax = tans[i - 1].cross(tans[i])
            if ax.length > 1e-9:
                ang = tans[i - 1].angle(tans[i])
                nrm = Matrix.Rotation(ang, 3, ax.normalized()) @ nrm
        bn = tans[i].cross(nrm).normalized()
        ring = []
        for k in range(seg):
            a = TAU * k / seg
            v = bm.verts.new(pts[i] + (nrm * math.cos(a) + bn * math.sin(a)) * r)
            ring.append(v)
        rings.append(ring)
    faces = []
    for i in range(n - 1):
        for k in range(seg):
            f = bm.faces.new((rings[i][k], rings[i][(k + 1) % seg], rings[i + 1][(k + 1) % seg], rings[i + 1][k]))
            f.material_index = mi
            faces.append(f)
    if cap:
        for ring, rev in ((rings[0], True), (rings[-1], False)):
            f = bm.faces.new(list(reversed(ring)) if rev else ring)
            f.material_index = mi
            faces.append(f)
    return faces


def _torus(bm, center, R, r, normal, seg=24, rseg=8, mi=0, scale_xy=(1.0, 1.0)):
    """Closed torus / elongated link: centreline ellipse (R*sx, R*sy) in the plane with this normal."""
    nrm = Vector(normal).normalized()
    a = Vector((1, 0, 0)) if abs(nrm.x) < 0.9 else Vector((0, 1, 0))
    u = (a - nrm * a.dot(nrm)).normalized()
    v = nrm.cross(u)
    pts = []
    for k in range(seg):
        t = TAU * k / seg
        pts.append(center + u * (R * scale_xy[0] * math.cos(t)) + v * (R * scale_xy[1] * math.sin(t)))
    rings = []
    for k in range(seg):
        p0, p1 = pts[k - 1], pts[(k + 1) % seg]
        tan = (p1 - p0).normalized()
        out = tan.cross(nrm).normalized()
        ring = []
        for j in range(rseg):
            b = TAU * j / rseg
            ring.append(bm.verts.new(pts[k] + (out * math.cos(b) + nrm * math.sin(b)) * r))
        rings.append(ring)
    for k in range(seg):
        r0, r1 = rings[k], rings[(k + 1) % seg]
        for j in range(rseg):
            f = bm.faces.new((r0[j], r1[j], r1[(j + 1) % rseg], r0[(j + 1) % rseg]))
            f.material_index = mi


def _smooth(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


# --------------------------------------------------------------------------------------------- materials

def _nodes(name):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m, None
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    return m, nt


def _attr(nt, name):
    a = nt.nodes.new("ShaderNodeAttribute")
    a.attribute_name = name
    a.attribute_type = "GEOMETRY"
    return a


def _ramp(nt, stops, interp="LINEAR"):
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.interpolation = interp
    els = r.color_ramp.elements
    while len(els) > 1:
        els.remove(els[-1])
    els[0].position = stops[0][0]
    els[0].color = (*stops[0][1], 1.0)
    for p, c in stops[1:]:
        e = els.new(p)
        e.color = (*c, 1.0)
    return r


def _math(nt, op, a=None, b=None, clamp=False):
    m = nt.nodes.new("ShaderNodeMath")
    m.operation = op
    m.use_clamp = clamp
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            m.inputs[i].default_value = v
        else:
            nt.links.new(v, m.inputs[i])
    return m.outputs[0]


def _mix(nt, fac, a, b):
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type = "RGBA"
    for sock, v in ((m.inputs[0], fac), (m.inputs[6], a), (m.inputs[7], b)):
        if isinstance(v, (tuple, list)):
            sock.default_value = (*v, 1.0) if len(v) == 3 else v
        elif isinstance(v, (int, float)):
            sock.default_value = v
        else:
            nt.links.new(v, sock)
    return m.outputs[2]


def _obj_coords(nt, scale=1.0, rand=None, offset_amt=37.0):
    """Object-space coordinates, shifted per piece by the m18_rand attribute so pieces never share texture."""
    tc = nt.nodes.new("ShaderNodeTexCoord")
    v = tc.outputs["Object"]
    if rand is not None:
        off = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(_math(nt, "MULTIPLY", rand, offset_amt), off.inputs[0])
        nt.links.new(_math(nt, "MULTIPLY", rand, offset_amt * 1.7), off.inputs[1])
        nt.links.new(_math(nt, "MULTIPLY", rand, offset_amt * 0.6), off.inputs[2])
        add = nt.nodes.new("ShaderNodeVectorMath")
        add.operation = "ADD"
        nt.links.new(v, add.inputs[0])
        nt.links.new(off.outputs[0], add.inputs[1])
        v = add.outputs[0]
    if scale != 1.0:
        s = nt.nodes.new("ShaderNodeVectorMath")
        s.operation = "SCALE"
        nt.links.new(v, s.inputs[0])
        s.inputs[3].default_value = scale
        v = s.outputs[0]
    return v


def _noise(nt, vec, scale, detail=4.0, rough=0.55, dist=0.0):
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    n.inputs["Distortion"].default_value = dist
    nt.links.new(vec, n.inputs["Vector"])
    return n


def _vor(nt, vec, scale, feature="F1", rand=1.0):
    v = nt.nodes.new("ShaderNodeTexVoronoi")
    v.feature = feature
    v.inputs["Scale"].default_value = scale
    v.inputs["Randomness"].default_value = rand
    nt.links.new(vec, v.inputs["Vector"])
    return v


def _bump(nt, height, strength, dist=0.001, normal=None):
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = strength
    b.inputs["Distance"].default_value = dist
    nt.links.new(height, b.inputs["Height"])
    if normal is not None:
        nt.links.new(normal, b.inputs["Normal"])
    return b.outputs["Normal"]


def _bsdf(nt):
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(b.outputs[0], o.inputs[0])
    return b


def _set(nt, sock, v):
    if isinstance(v, (int, float)):
        sock.default_value = v
    elif isinstance(v, tuple):
        sock.default_value = (*v, 1.0) if len(v) == 3 else v
    else:
        nt.links.new(v, sock)


def mat_bronze():
    """Cast bronze, hammered. Uses mesh attributes m18_rand (per piece) and m18_cav (0 = high point, 1 = recess).
    High points are rubbed back to warm gold; recesses hold a dark brown-black liver-of-sulphur patina with a faint
    green verdigris bloom in the deepest pits. Per piece: gilded / honey / dark-chocolate finishes."""
    m, nt = _nodes("M18_bronze")
    if nt is None:
        return m
    rnd = _attr(nt, "m18_rand").outputs["Fac"]
    cav = _attr(nt, "m18_cav").outputs["Fac"]
    vec = _obj_coords(nt, 1.0, rnd)
    # per-piece finish: 0..1 -> gilded, honey, olive-brown, chocolate
    fin = _ramp(nt, [(0.0, (0.78, 0.55, 0.25)), (0.35, (0.56, 0.36, 0.16)), (0.70, (0.33, 0.21, 0.11)),
                     (1.0, (0.13, 0.085, 0.055))])
    nt.links.new(_attr(nt, "m18_fin").outputs["Fac"], fin.inputs[0])
    n1 = _noise(nt, vec, 45.0, 6.0, 0.6)
    n2 = _noise(nt, vec, 6.0, 3.0, 0.5)
    pat = _ramp(nt, [(0.0, (0.05, 0.035, 0.022)), (0.55, (0.11, 0.075, 0.045)), (1.0, (0.16, 0.13, 0.07))])
    nt.links.new(n2.outputs["Fac"], pat.inputs[0])
    verd = _mix(nt, _math(nt, "MULTIPLY", _math(nt, "POWER", cav, 3.0), _math(nt, "SUBTRACT", n2.outputs["Fac"], 0.45, clamp=True)),
                pat.outputs[0], (0.16, 0.22, 0.15))
    # patina amount: recess + mottling; gilded pieces are rubbed harder
    amt = _math(nt, "ADD", _math(nt, "MULTIPLY", cav, 1.25), _math(nt, "MULTIPLY", n1.outputs["Fac"], 0.45))
    amt = _math(nt, "SUBTRACT", amt, 0.30, clamp=True)
    col = _mix(nt, amt, fin.outputs[0], verd)
    b = _bsdf(nt)
    _set(nt, b.inputs["Base Color"], col)
    _set(nt, b.inputs["Metallic"], _math(nt, "SUBTRACT", 1.0, _math(nt, "MULTIPLY", amt, 0.75)))
    rough = _math(nt, "ADD", 0.16, _math(nt, "MULTIPLY", amt, 0.32))
    _set(nt, b.inputs["Roughness"], _math(nt, "ADD", rough, _math(nt, "MULTIPLY", n1.outputs["Fac"], 0.10)))
    # casting skin: fine sand-cast grain + micro hammer chatter (the dimples themselves are geometry)
    grain = _noise(nt, vec, 900.0, 2.0, 0.5)
    _set(nt, b.inputs["Normal"], _bump(nt, grain.outputs["Fac"], 0.12, 0.0004))
    return m


def mat_stone():
    """Polished river stone. Per piece (m18_rand) the lithology changes: charcoal basalt, blue-grey granodiorite,
    cream quartzite, warm jasper, white marble. Speckle = two voronoi mineral-grain layers; some stones carry quartz
    veins; tumbled polish = clear coat over a satin base, with a duller chalky skin in the hollows (m18_cav)."""
    m, nt = _nodes("M18_stone")
    if nt is None:
        return m
    rnd = _attr(nt, "m18_rand").outputs["Fac"]
    cav = _attr(nt, "m18_cav").outputs["Fac"]
    vec = _obj_coords(nt, 1.0, rnd)
    pick = _math(nt, "FRACT", _math(nt, "MULTIPLY", rnd, 13.7))
    base = _ramp(nt, [(0.0, (0.035, 0.035, 0.038)), (0.20, (0.16, 0.165, 0.17)), (0.38, (0.50, 0.46, 0.40)),
                      (0.54, (0.30, 0.19, 0.12)), (0.70, (0.66, 0.65, 0.62)), (0.82, (0.09, 0.085, 0.08)),
                      (0.92, (0.24, 0.21, 0.17))], "CONSTANT")
    nt.links.new(pick, base.inputs[0])
    spk_c = _ramp(nt, [(0.0, (0.80, 0.78, 0.75)), (0.20, (0.02, 0.02, 0.02)), (0.38, (0.20, 0.15, 0.10)),
                       (0.54, (0.62, 0.52, 0.42)), (0.70, (0.25, 0.26, 0.28)), (0.82, (0.55, 0.52, 0.48)),
                       (0.92, (0.05, 0.045, 0.04))], "CONSTANT")
    nt.links.new(pick, spk_c.inputs[0])
    # mottling / clouding
    cloud = _noise(nt, vec, 14.0, 5.0, 0.6, 0.6)
    tone = _mix(nt, _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", cloud.outputs["Fac"], 0.5), 0.9), base.outputs[0],
                (0.0, 0.0, 0.0))
    tone = _mix(nt, _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", 0.5, cloud.outputs["Fac"], clamp=True), 0.22), tone,
                (0.9, 0.88, 0.84))
    # speckle: coarse grains (feldspar / hornblende) + fine grains
    v1 = _vor(nt, vec, 260.0)
    s1 = _math(nt, "LESS_THAN", v1.outputs["Distance"], _math(nt, "ADD", 0.10, _math(nt, "MULTIPLY", pick, 0.18)))
    gate = _noise(nt, vec, 9.0, 2.0)
    s1 = _math(nt, "MULTIPLY", s1, _math(nt, "GREATER_THAN", _math(nt, "FRACT", _math(nt, "MULTIPLY", v1.outputs["Color"], 1.0)), 0.55))
    v2 = _vor(nt, vec, 900.0)
    s2 = _math(nt, "MULTIPLY", _math(nt, "LESS_THAN", v2.outputs["Distance"], 0.16),
               _math(nt, "GREATER_THAN", gate.outputs["Fac"], 0.42))
    col = _mix(nt, _math(nt, "MULTIPLY", s1, 0.85), tone, spk_c.outputs[0])
    col = _mix(nt, _math(nt, "MULTIPLY", s2, 0.6), col, spk_c.outputs[0])
    # quartz veins on ~45 % of stones
    # thin quartz veins: a contour line of a warped noise field (never blobs)
    vn = _noise(nt, vec, 3.5, 3.0, 0.5, 0.3)
    vein = _math(nt, "LESS_THAN", _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", vn.outputs["Fac"], 0.5)), 0.0022)
    has = _math(nt, "GREATER_THAN", _math(nt, "FRACT", _math(nt, "MULTIPLY", rnd, 5.13)), 0.68)
    col = _mix(nt, _math(nt, "MULTIPLY", vein, _math(nt, "MULTIPLY", has, 0.85)), col, (0.88, 0.87, 0.84))
    # chalky skin in hollows
    col = _mix(nt, _math(nt, "MULTIPLY", cav, 0.12), col, (0.55, 0.53, 0.50))
    b = _bsdf(nt)
    _set(nt, b.inputs["Base Color"], col)
    _set(nt, b.inputs["Roughness"], _math(nt, "ADD", 0.30, _math(nt, "MULTIPLY", cav, 0.35)))
    _set(nt, b.inputs["Coat Weight"], _math(nt, "SUBTRACT", 0.85, _math(nt, "MULTIPLY", cav, 0.35)))
    _set(nt, b.inputs["Coat Roughness"], _math(nt, "ADD", 0.07, _math(nt, "MULTIPLY", cloud.outputs["Fac"], 0.08)))
    pits = _vor(nt, vec, 400.0)
    h = _math(nt, "ADD", _math(nt, "MULTIPLY", _math(nt, "LESS_THAN", pits.outputs["Distance"], 0.07), -1.0),
              _math(nt, "MULTIPLY", cloud.outputs["Fac"], 0.3))
    _set(nt, b.inputs["Normal"], _bump(nt, h, 0.15, 0.0003))
    return m


def mat_wood():
    """Oiled turned-wood beads: walnut to ash by piece, end-grain rings across the bore axis (local z)."""
    m, nt = _nodes("M18_wood")
    if nt is None:
        return m
    rnd = _attr(nt, "m18_rand").outputs["Fac"]
    vec = _obj_coords(nt, 1.0, rnd, 3.0)
    wv = nt.nodes.new("ShaderNodeTexWave")
    wv.wave_type = "RINGS"
    wv.rings_direction = "X"
    wv.inputs["Scale"].default_value = 60.0
    wv.inputs["Distortion"].default_value = 3.0
    wv.inputs["Detail"].default_value = 3.0
    nt.links.new(vec, wv.inputs["Vector"])
    lite = _ramp(nt, [(0.0, (0.40, 0.25, 0.14)), (0.5, (0.22, 0.12, 0.065)), (1.0, (0.62, 0.46, 0.30))])
    nt.links.new(_math(nt, "FRACT", _math(nt, "MULTIPLY", rnd, 3.7)), lite.inputs[0])
    col = _mix(nt, _math(nt, "MULTIPLY", wv.outputs["Fac"], 0.45), lite.outputs[0], (0.08, 0.045, 0.025))
    b = _bsdf(nt)
    _set(nt, b.inputs["Base Color"], col)
    _set(nt, b.inputs["Roughness"], 0.42)
    _set(nt, b.inputs["Coat Weight"], 0.25)
    _set(nt, b.inputs["Coat Roughness"], 0.3)
    _set(nt, b.inputs["Normal"], _bump(nt, wv.outputs["Fac"], 0.05, 0.0004))
    return m


def mat_forged_steel():
    """Blackened forged steel for ring and helix: near-black oxide with grey mill-scale patches, satin wax,
    lighter worn high spots, faint hammer peen."""
    m, nt = _nodes("M18_forged_steel")
    if nt is None:
        return m
    vec = _obj_coords(nt)
    n1 = _noise(nt, vec, 30.0, 6.0, 0.6)
    n2 = _noise(nt, vec, 220.0, 3.0, 0.5)
    col = _mix(nt, _math(nt, "GREATER_THAN", n1.outputs["Fac"], 0.58), (0.028, 0.027, 0.026), (0.075, 0.072, 0.068))
    b = _bsdf(nt)
    _set(nt, b.inputs["Base Color"], col)
    _set(nt, b.inputs["Metallic"], 0.75)
    _set(nt, b.inputs["Roughness"], _math(nt, "ADD", 0.32, _math(nt, "MULTIPLY", n2.outputs["Fac"], 0.18)))
    pe = _vor(nt, vec, 160.0)
    _set(nt, b.inputs["Normal"], _bump(nt, pe.outputs["Distance"], 0.08, 0.0005))
    return m


def mat_cable():
    """Stainless chain / cable / hooks: a slightly dull, warm-grey steel (dark in the photos)."""
    m, nt = _nodes("M18_chain")
    if nt is None:
        return m
    b = _bsdf(nt)
    _set(nt, b.inputs["Base Color"], (0.30, 0.28, 0.25))
    _set(nt, b.inputs["Metallic"], 1.0)
    _set(nt, b.inputs["Roughness"], 0.35)
    return m


def materials():
    return dict(bronze=mat_bronze(), stone=mat_stone(), wood=mat_wood(), steel=mat_forged_steel(), chain=mat_cable())


MAT_ORDER = ("bronze", "stone", "wood", "steel", "chain")
MI = {k: i for i, k in enumerate(MAT_ORDER)}


# --------------------------------------------------------------------------------------------- piece meshes
# Each piece builder adds geometry to bm in LOCAL piece space (cord along z through the origin) and returns
# (top_z, bottom_z) of the piece along the cord, plus per-vertex cavity values via the shared lists.

class _Acc:
    """Writes per-vertex attributes into bmesh float layers (they become mesh attributes in to_mesh).
    NOTE: bmesh ops such as create_icosphere invalidate earlier BMVert refs in Blender 5.x, so every piece is
    tagged right after it is made, never later."""
    def __init__(self, bm):
        self.bm = bm
        self.l_rand = bm.verts.layers.float.new("m18_rand")
        self.l_cav = bm.verts.layers.float.new("m18_cav")
        self.l_fin = bm.verts.layers.float.new("m18_fin")
        self.fin = None   # set before a piece to force its bronze finish (0 gilded .. 1 chocolate)

    def tag(self, verts, rnd, cav=None):
        lr, lc, lf = self.l_rand, self.l_cav, self.l_fin
        fin = self.fin if self.fin is not None else math.fmod(rnd * 7.31, 1.0)
        for i, v in enumerate(verts):
            v[lr] = rnd
            v[lc] = 0.0 if cav is None else cav[i]
            v[lf] = fin


def _icosphere(bm, subdiv):
    r = bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    return r["verts"]


def _hammer(p, cell, seed):
    """Hammer-dimple field at point p: returns 0 on ridges .. 1 at dimple centre."""
    q = p / cell + Vector((seed * 3.1, seed * 1.7, seed * 2.3))
    d = noise.voronoi(q, distance_metric="DISTANCE")[0]
    return max(0.0, 1.0 - (d[0] / 0.75) ** 2)


def _shape_stone(verts, rng, kind, size, det):
    """Deform a unit icosphere into a pebble.
    size = (sx, sy, sz) full extents (z = along the cord). Returns per-vertex cavity list."""
    sx, sy, sz = size
    seed = rng.random() * 100.0
    flat = sz / max(sx, sy)
    lump = 0.05 + 0.05 * rng.random()
    hammered = kind in ("bronze_lentil", "bronze_sphere", "bronze_ruffle")
    cell = rng.uniform(0.007, 0.013)
    ddepth = rng.uniform(0.0016, 0.0030)
    asym = Vector((rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12), 0.0))
    ruff_n = rng.randint(14, 24)
    cav = []
    for v in verts:
        d = v.co.normalized()
        # superellipsoid-ish pebble: flat faces stay domed, rims stay round
        e = 2.0 + 1.4 * (1.0 - flat) if kind.endswith("lentil") else 2.0
        k = (abs(d.x) ** e + abs(d.y) ** e + abs(d.z) ** e) ** (-1.0 / e)
        p = Vector((d.x * k * sx * 0.5, d.y * k * sy * 0.5, d.z * k * sz * 0.5))
        # egg / tilt asymmetry and low-frequency lumps (water-worn, never spherical)
        p.x *= 1.0 + asym.x * d.x
        p.y *= 1.0 + asym.y * d.y
        n = noise.noise(d * 1.3 + Vector((seed, 0, 0)))
        n2 = noise.noise(d * 3.1 + Vector((0, seed, 0)))
        p *= 1.0 + lump * n + 0.25 * lump * n2
        c = 0.0
        if kind == "bronze_ruffle":
            # a wavy crimped flange round the equator (the ruffled seed pod in IMG_5039)
            eq = math.exp(-(d.z / 0.22) ** 2)
            ang = math.atan2(d.y, d.x)
            w = math.sin(ruff_n * ang + 2.0 * n)
            p += Vector((d.x, d.y, 0)).normalized() * (eq * (0.10 * max(sx, sy)) * (0.6 + 0.4 * w)) if (d.x or d.y) else Vector()
            p.z += eq * 0.045 * max(sx, sy) * w
            c = max(c, (1.0 - eq) * 0.25 + 0.5 * max(0.0, -w) * eq)
        if hammered and det > 0.4:
            h = _hammer(p, cell, seed)
            p -= d * (h * ddepth)
            c = max(c, 0.55 * h ** 1.6)  # the pits hold the dark patina; the ridges are rubbed bright
        # recess value from the low-frequency lumps (patina / chalk collects in hollows)
        c = max(c, _smooth(0.5 - n * 1.6) * (0.8 if hammered or kind == "bronze_ruffle" else 0.35))
        v.co = p
        cav.append(min(1.0, c))
    return cav


def piece_pebble(acc, kind, size, rng, det, mat, z0):
    """A pebble/pod whose top sits at z0 on the cord. Returns the bottom z."""
    bm = acc.bm
    big = max(size) > 0.16
    sub = 5 if (big and det >= 1.0) else (4 if max(size) > 0.07 or det >= 1.0 else 3)
    if det < 0.6:
        sub = max(2, sub - 1)
    verts = _icosphere(bm, sub)
    faces = {f for v in verts for f in v.link_faces}
    cav = _shape_stone(verts, rng, kind, size, det)
    zs = [v.co.z for v in verts]
    top, bot = max(zs), min(zs)
    rotz = rng.uniform(0, TAU)
    tilt = Matrix.Rotation(rng.uniform(-0.06, 0.06), 3, "X") @ Matrix.Rotation(rotz, 3, "Z")
    for v in verts:
        v.co = tilt @ v.co
        v.co.z += z0 - top
    for f in faces:
        f.material_index = MI[mat]
    acc.tag(verts, rng.random(), cav)
    return z0 - (top - bot)


def piece_pod(acc, size, rng, det, z0, mat="bronze"):
    """Ribbed seed pod / cone: ellipsoid along the cord with rows of raised scales (IMG_5039, dark pieces)."""
    bm = acc.bm
    sx, sz = size
    nu = int(48 * (det if det > 0.5 else 0.5))
    nv = int(64 * (det if det > 0.5 else 0.5))
    rows = rng.randint(7, 12)
    per = rng.randint(7, 11)
    seed = rng.random() * 50
    grid = []
    cav = []
    for j in range(1, nv):
        t = j / nv
        th = math.pi * t
        row = []
        for i in range(nu):
            ph = TAU * i / nu
            rr = math.sin(th) ** 0.9
            # scale pattern: rows along the pod, staggered bumps
            # overlapping scales (pine-cone like): staggered rows, each scale a lip thickening downwards
            rowf = t * rows + 0.25 * noise.noise(Vector((ph * 0.8, seed, 0)))
            ri = int(math.floor(rowf))
            lf = rowf - ri
            cf = (per * ph / TAU + 0.5 * (ri % 2) + 0.15 * noise.noise(Vector((ri, seed, 1)))) % 1.0
            dx, dz = cf - 0.5, lf - 0.62
            bump = max(0.0, 1.0 - (dx / 0.52) ** 2 - (dz / 0.62) ** 2) ** 0.6
            amp = 0.16 * math.sin(th) ** 0.7
            r = 0.5 * sx * rr * (1.0 + amp * bump + 0.04 * noise.noise(Vector((ph, t * 4, seed))))
            z = -0.5 * sz * math.cos(th)
            row.append(bm.verts.new((r * math.cos(ph), r * math.sin(ph), z)))
            cav.append(1.0 - bump)
        grid.append(row)
    for j in range(len(grid) - 1):
        for i in range(nu):
            f = bm.faces.new((grid[j][i], grid[j][(i + 1) % nu], grid[j + 1][(i + 1) % nu], grid[j + 1][i]))
            f.material_index = MI[mat]
    p_top = bm.verts.new((0, 0, -0.5 * sz))
    p_bot = bm.verts.new((0, 0, 0.5 * sz))
    for pole, row, flip in ((p_top, grid[0], False), (p_bot, grid[-1], True)):
        for i in range(nu):
            tri = (pole, row[(i + 1) % nu], row[i]) if not flip else (pole, row[i], row[(i + 1) % nu])
            bm.faces.new(tri).material_index = MI[mat]
    verts = [v for row in grid for v in row] + [p_top, p_bot]
    cav += [0.0, 0.0]
    zs = [v.co.z for v in verts]
    top, bot = max(zs), min(zs)
    for v in verts:
        v.co.z += z0 - top
    acc.tag(verts, rng.random(), cav)
    return z0 - (top - bot)


def piece_stack(acc, rng, det, z0, mat):
    """3-5 small flat stones/discs stacked on the cord, touching (the 'stacked' pieces in IMG_5039)."""
    z = z0
    n = rng.randint(3, 5)
    w = rng.uniform(0.08, 0.12)
    for k in range(n):
        ww = w * rng.uniform(0.85, 1.1)
        z = piece_pebble(acc, "stone_lentil" if mat == "stone" else "bronze_lentil",
                         (ww, ww * rng.uniform(0.85, 1.0), ww * rng.uniform(0.28, 0.4)), rng, det * 0.7, mat, z + 0.002)
    return z


def piece_leaf(acc, rng, det, z0, mat="bronze"):
    """Leaf / feather blade, lying roughly horizontal, threaded through its middle. Thin cast metal with a midrib,
    tapered edges and both tips curling up (the crescent pieces in IMG_5039)."""
    bm = acc.bm
    L = rng.uniform(0.16, 0.28)
    W = L * rng.uniform(0.16, 0.26)
    T = rng.uniform(0.0035, 0.006)
    curl = rng.uniform(0.04, 0.12) * L
    nu, nv = int(40 * max(det, 0.5)), 10
    top_rows, bot_rows = [], []
    for i in range(nu + 1):
        u = i / nu
        x = (u - 0.5) * L
        prof = math.sin(math.pi * u) ** 0.75 * (1.0 + 0.15 * math.sin(TAU * u))
        bend = curl * (2 * u - 1) ** 2 + 0.02 * L * math.sin(math.pi * u * 0.5)
        tr, br = [], []
        for j in range(nv + 1):
            v = j / nv * 2 - 1
            y = v * 0.5 * W * prof
            th = T * (1 - v * v) ** 0.5 * (0.4 + 0.6 * prof) + 0.0004
            rib = 0.0012 * math.exp(-(v / 0.12) ** 2) * prof
            veins = 0.0004 * abs(math.sin(16 * u * math.pi + 6 * abs(v)))
            zc = bend - 0.004 * L * v * v
            tr.append(bm.verts.new((x, y, zc + 0.5 * th + rib + veins)))
            br.append(bm.verts.new((x, y, zc - 0.5 * th)))
        top_rows.append(tr)
        bot_rows.append(br)
    for i in range(nu):
        for j in range(nv):
            bm.faces.new((top_rows[i][j], top_rows[i + 1][j], top_rows[i + 1][j + 1], top_rows[i][j + 1])).material_index = MI[mat]
            bm.faces.new((bot_rows[i][j + 1], bot_rows[i + 1][j + 1], bot_rows[i + 1][j], bot_rows[i][j])).material_index = MI[mat]
    for i in range(nu):  # side walls
        for j in (0, nv):
            a, b, c, d = top_rows[i][j], top_rows[i + 1][j], bot_rows[i + 1][j], bot_rows[i][j]
            bm.faces.new((a, d, c, b) if j == 0 else (a, b, c, d)).material_index = MI[mat]
    verts = [v for r in top_rows + bot_rows for v in r]
    rot = Matrix.Rotation(rng.uniform(0, TAU), 3, "Z") @ Matrix.Rotation(rng.uniform(-0.12, 0.12), 3, "X")
    for v in verts:
        v.co = rot @ v.co
    zs = [v.co.z for v in verts]
    top, bot = max(zs), min(zs)
    for v in verts:
        v.co.z += z0 - top
    sd = rng.random() * 40
    # cast-metal mottle: patina pools in a soft noise field and along the edges
    cav = [min(1.0, 0.15 + 0.6 * max(0.0, noise.noise(v.co * 45.0 + Vector((sd, 0, 0)))) +
               0.3 * _smooth((abs(v.co.y) / (0.5 * W) - 0.6) / 0.4)) for v in verts]
    acc.tag(verts, rng.random(), cav)
    return z0 - (top - bot)


def piece_bead(acc, rng, det, z0):
    """Turned wooden bead with a bore and chamfered ends."""
    bm = acc.bm
    d = rng.uniform(0.03, 0.055)
    h = d * rng.uniform(0.75, 1.1)
    bore = 0.0035
    seg = int(28 * max(det, 0.6))
    prof = []
    for k in range(9):
        t = k / 8
        z = h * 0.5 - t * h
        r = bore + (0.5 * d - bore) * (math.sin(math.pi * t) ** 0.45)
        prof.append((r, z))
    rings = [None]
    for (r, z) in prof[1:-1]:
        rings.append([bm.verts.new((r * math.cos(TAU * i / seg), r * math.sin(TAU * i / seg), z)) for i in range(seg)])
    inner = [[bm.verts.new((bore * math.cos(TAU * i / seg), bore * math.sin(TAU * i / seg), z)) for i in range(seg)]
             for z in (h * 0.5, -h * 0.5)]
    allr = [inner[0]] + rings[1:] + [inner[1]]
    # outer skin from top bore edge to bottom bore edge, then the bore back up
    seq = allr + [inner[0]]
    for a, b in zip(seq[:-1], seq[1:]):
        for i in range(seg):
            bm.faces.new((a[i], a[(i + 1) % seg], b[(i + 1) % seg], b[i])).material_index = MI["wood"]
    verts = [v for r in allr for v in r]
    for v in verts:
        v.co.z += z0 - h * 0.5
    acc.tag(verts, rng.random(), [0.0] * len(verts))
    return z0 - h


def piece_knot(acc, rng, det, z0):
    """Small cast knobby cluster (twig / berry bits between the big pieces)."""
    bm = acc.bm
    n = rng.randint(3, 5)
    rnd = rng.random()
    z = z0
    for k in range(n):
        r = rng.uniform(0.007, 0.013)
        vs = _icosphere(bm, 2)
        c = Vector((rng.uniform(-0.010, 0.010), rng.uniform(-0.010, 0.010), z - r * 0.9))
        for v in vs:
            v.co = c + v.co * r * (1 + 0.15 * noise.noise(v.co * 2 + c * 50))
            for f in v.link_faces:
                f.material_index = MI["bronze"]
        acc.tag(vs, rnd, [0.5] * len(vs))
        z = c.z - r * 0.5
    return z - 0.008


# --------------------------------------------------------------------------------------------- strand

def _chain(bm, ztop, zbot, rng, link_len=0.011, wire=0.0011):
    """Short chain run from ztop down to zbot on the z axis (alternating link planes)."""
    z = ztop
    k = int(rng.random() * 2)
    while z - link_len * 0.75 > zbot:
        c = Vector((0, 0, z - link_len * 0.5))
        nrm = (1, 0, 0) if k % 2 == 0 else (0, 1, 0)
        _torus(bm, c, link_len * 0.5 - wire, wire, nrm, seg=12, rseg=6, mi=MI["chain"], scale_xy=(0.62, 1.0)
               if k % 2 == 0 else (1.0, 0.62))
        z -= link_len * 0.78
        k += 1
    return z


def _cable(bm, ztop, zbot, r=0.0008):
    if ztop - zbot < 0.002:
        return
    _tube(bm, [Vector((0, 0, ztop)), Vector((0, 0, zbot))], r, seg=6, mi=MI["chain"], cap=False)


def _plan_strand(rng, length, stone_frac):
    """Choose the piece sequence for one strand. Big hero pieces are spaced out by small fillers."""
    seq = []
    since_big = 9
    z = 0.0
    while z < length:
        r = rng.random()
        if since_big >= 1 and r < 0.34:
            kind = "big"
            since_big = 0
        elif r < 0.72:
            kind = rng.choice(["sphere", "pod", "pod", "sphere", "stack", "ruffle"])
            since_big += 1
        elif r < 0.85:
            kind = "leaf"
            since_big += 1
        elif r < 0.94:
            kind = "bead"
            since_big += 1
        else:
            kind = "knot"
            since_big += 1
        seq.append(kind)
        z += {"big": 0.16, "sphere": 0.12, "pod": 0.15, "stack": 0.10, "ruffle": 0.12, "leaf": 0.06,
              "bead": 0.05, "knot": 0.05}[kind] + 0.06
    return seq


EST_H = {"big": 0.30, "sphere": 0.21, "pod": 0.23, "stack": 0.17, "ruffle": 0.20, "leaf": 0.06,
         "bead": 0.06, "knot": 0.07}


def build_strand(name, length, rng, mats, collection, parent, p, clips=(), location=(0, 0, 0)):
    """One hanging strand. Local origin = the hook point on the ring bar; the strand hangs down -z.
    clips: z values (local) where the helix bar crosses this strand; a clip ring is added and pieces keep clear."""
    bm = bmesh.new()
    acc = _Acc(bm)
    det = p["detail"]
    sf = p["stone_frac"]
    r_bar = p["ring_bar"] * 0.5
    # S-hook over the ring bar: a bent rod hooked from the top of the bar down to the strand
    hk = []
    for k in range(25):
        a = math.pi * 1.25 * k / 24 - math.pi * 0.25
        hk.append(Vector((-(r_bar + 0.005) * math.sin(a), 0, (r_bar + 0.005) * math.cos(a))))
    for k in range(1, 12):
        t = k / 11
        hk.append(Vector(((r_bar + 0.005) * (0.7 - t * 0.7), 0, -(r_bar + 0.005) - 0.035 * t)))
    _tube(bm, hk, 0.0022, seg=8, mi=MI["chain"])
    z = -(r_bar + 0.045)
    # lead chain from the hook to the first piece (IMG_5039: 0.1-0.25 m of bare chain under the ring)
    lead = z - rng.uniform(0.10, 0.24)
    if p["chain"]:
        _chain(bm, z, lead, rng)
    _cable(bm, z, lead, 0.0006)
    z = lead
    seq = _plan_strand(rng, length * 2.0, sf)  # over-plan; the loop stops at the strand length
    clips = sorted(clips, reverse=True)
    for kind in seq:
        if z < -length:
            break
        gap = rng.uniform(0.03, 0.10)
        acc.fin = None
        zz = z - gap
        # keep the helix crossings clear: if the next piece would straddle a clip, chain past the clip first
        est = EST_H[kind]
        for cz in clips:
            if zz > cz - 0.03 and zz - est < cz + 0.03:
                zz = cz - 0.035
        if p["chain"]:
            _chain(bm, z, zz, rng)
            _cable(bm, z, zz, 0.0006)
        else:
            _cable(bm, z, zz)
        z = zz
        if kind == "big":
            use_stone = rng.random() < sf
            w = rng.uniform(0.20, 0.34)
            if rng.random() < 0.65:
                size = (w, w * rng.uniform(0.6, 0.85), w * rng.uniform(0.26, 0.42))
                z = piece_pebble(acc, "stone_lentil" if use_stone else "bronze_lentil", size, rng, det,
                                 "stone" if use_stone else "bronze", z)
            else:
                s = w * rng.uniform(0.5, 0.65)
                size = (s, s * rng.uniform(0.85, 1.0), s * rng.uniform(0.85, 1.05))
                z = piece_pebble(acc, "stone_sphere" if use_stone else "bronze_sphere", size, rng, det,
                                 "stone" if use_stone else "bronze", z)
        elif kind == "sphere":
            use_stone = rng.random() < sf
            s = rng.uniform(0.08, 0.18)
            z = piece_pebble(acc, "stone_sphere" if use_stone else "bronze_sphere",
                             (s, s * rng.uniform(0.85, 1.0), s * rng.uniform(0.8, 1.0)), rng, det,
                             "stone" if use_stone else "bronze", z)
        elif kind == "pod":
            acc.fin = rng.uniform(0.72, 1.0)
            z = piece_pod(acc, (rng.uniform(0.07, 0.105), rng.uniform(0.14, 0.22)), rng, det, z)
        elif kind == "stack":
            z = piece_stack(acc, rng, det, z, "stone" if rng.random() < 0.5 else "bronze")
        elif kind == "ruffle":
            s = rng.uniform(0.11, 0.19)
            acc.fin = rng.uniform(0.6, 1.0)
            z = piece_pebble(acc, "bronze_ruffle", (s, s * 0.9, s * 0.75), rng, det, "bronze", z)
        elif kind == "leaf":
            acc.fin = rng.uniform(0.55, 1.0)
            z = piece_leaf(acc, rng, det, z)
        elif kind == "bead":
            z = piece_bead(acc, rng, det, z)
        else:
            z = piece_knot(acc, rng, det, z)
        # the cord through the piece (drilled), visible only at the ends
    # end: a small cast drop on the last link
    z2 = z - 0.012
    if p["chain"]:
        _chain(bm, z, z2, rng)
    z = piece_pebble(acc, "bronze_sphere", (0.03, 0.03, 0.045), rng, det, "bronze", z2)
    # clip rings where the helix crosses
    for cz in clips:
        _torus(bm, Vector((0, 0, cz)), p["rod_d"] * 0.5 + 0.004, 0.0018, (0, 1, 0), seg=16, rseg=6,
               mi=MI["chain"])
    # attributes
    ob = _finish(bm, name, collection, parent, [mats[k] for k in MAT_ORDER], True, location)
    return ob, z


# --------------------------------------------------------------------------------------------- frame

HELIX_EASE = 0.10


def helix_z(p, t):
    """Helix height below the ring at parameter t (0..1). The bar leaves the ring level and eases into its pitch."""
    t0 = HELIX_EASE
    g = t * t / (2 * t0) if t < t0 else t - t0 / 2
    return -p["helix_drop"] * g / (1 - t0 / 2)


def ring_and_helix(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, parent=None, **params):
    """The forged ring and the helix bar welded to it. Origin = ring centre. Returns the object."""
    p = dict(DEFAULTS, **params)
    mats = materials()
    bm = bmesh.new()
    R = p["ring_d"] * 0.5
    seg = int(160 * max(p["detail"], 0.5))
    ring = [Vector((R * math.cos(TAU * k / seg), R * math.sin(TAU * k / seg), 0)) for k in range(seg + 1)]
    _tube(bm, ring, p["ring_bar"] * 0.5, seg=14, mi=0, cap=False)
    theta0 = 0.0
    n = int(500 * max(p["detail"], 0.5))
    pts = []
    # lead-in: leave the ring tangentially, ease from horizontal into the helix pitch over the first 12 %
    for k in range(n + 1):
        t = k / n
        th = theta0 - TAU * p["helix_turns"] * t
        rr = R * (1.0 + (p["helix_taper"] - 1.0) * t)
        z = helix_z(p, t)
        pts.append(Vector((rr * math.cos(th), rr * math.sin(th), z)))
    _tube(bm, pts, p["rod_d"] * 0.5, seg=12, mi=0, cap=True)
    # weld bead where the bar meets the ring
    vs = _icosphere(bm, 2)
    for v in vs:
        v.co = pts[0] + v.co * Vector((0.016, 0.022, 0.016))
    # forged end of the bar: a teardrop finial
    end = pts[-1]
    vs = _icosphere(bm, 3)
    for v in vs:
        d = v.co.normalized()
        rr = 0.016 * (1.0 + 0.6 * max(0.0, -d.z))
        v.co = end + Vector((d.x * rr, d.y * rr, d.z * 0.03 - 0.012))
    ob = _finish(bm, "M18_ring_helix", collection, parent, [mats["steel"]], True, location)
    ob.rotation_euler = (0, 0, rotation_z)
    return ob


def hangers(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, parent=None, **params):
    """Suspension: ceiling canopies, 1.5 mm cables, swivel snap hooks onto the ring. Origin = ring centre;
    the ceiling is p['drop'] above it."""
    p = dict(DEFAULTS, **params)
    mats = materials()
    bm = bmesh.new()
    R = p["ring_d"] * 0.5
    rb = p["ring_bar"] * 0.5
    for k in range(p["n_hangers"]):
        a = TAU * (k + 0.5) / p["n_hangers"] + 0.2
        c = Vector((R * math.cos(a), R * math.sin(a), 0))
        top = c + Vector((0, 0, p["drop"]))
        # ceiling canopy: a shallow turned cup with an eye
        prof = [(0.0, 0.0), (0.028, 0.0), (0.030, -0.004), (0.026, -0.012), (0.008, -0.016), (0.0, -0.016)]
        cs = 32
        rings = [[bm.verts.new(top + Vector((r * math.cos(TAU * i / cs), r * math.sin(TAU * i / cs), z)))
                  for i in range(cs)] for r, z in prof]
        for r0, r1 in zip(rings[:-1], rings[1:]):
            for i in range(cs):
                bm.faces.new((r0[i], r0[(i + 1) % cs], r1[(i + 1) % cs], r1[i])).material_index = 0
        _torus(bm, top + Vector((0, 0, -0.024)), 0.007, 0.0016, (math.cos(a), math.sin(a), 0), 16, 6, 0)
        # cable with crimp ferrules
        z_hook = c.z + rb + 0.045
        _tube(bm, [top + Vector((0, 0, -0.03)), Vector((c.x, c.y, z_hook + 0.01))], 0.00075, seg=6, mi=0, cap=False)
        for zf in (top.z - 0.045, z_hook + 0.02):
            _tube(bm, [Vector((c.x, c.y, zf + 0.008)), Vector((c.x, c.y, zf - 0.008))], 0.0022, seg=10, mi=0)
        # snap hook: an elongated link closed round the ring bar
        _torus(bm, Vector((c.x, c.y, c.z + 0.022)), 0.025, 0.0022, (-math.sin(a), math.cos(a), 0), 24, 8, 0,
               scale_xy=(0.45, 1.0))
    ob = _finish(bm, "M18_hangers", collection, parent, [mats["chain"]], True, location)
    ob.rotation_euler = (0, 0, rotation_z)
    return ob


# --------------------------------------------------------------------------------------------- assembly

def strand_layout(p, rng):
    """Angles and lengths of the strands round the ring, and where the helix crosses each one."""
    n = p["n_strands"]
    R = p["ring_d"] * 0.5
    out = []
    lo, hi = p["strand_len"]
    for i in range(n):
        a = TAU * i / n + rng.uniform(-0.12, 0.12)
        L = lo + (hi - lo) * rng.random() ** 0.7
        clips = []
        # helix angle theta(t) = -TAU*turns*t; crossings where theta == a (mod TAU)
        turns = p["helix_turns"]
        for m in range(-1, int(turns) + 3):
            # theta(t) = -TAU*turns*t == a - TAU*m  ->  t = (TAU*m - a) / (TAU*turns)
            t = (TAU * m - a) / (TAU * turns)
            if 0.06 < t <= 1.0:
                z = helix_z(p, t)
                if -z < L:
                    clips.append(z)
        out.append((a, L, clips))
    return out


def build_stone_mobile(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, **params):
    """Build the whole mobile. location = ceiling point above the ring centre. Returns the root Empty
    'M18_stone_mobile' (children: M18_ring_helix, M18_hangers, M18_strand_00..)."""
    p = dict(DEFAULTS, **params)
    rng = random.Random(seed * 7919 + 18)
    mats = materials()
    root = _empty("M18_stone_mobile", location, rotation_z, collection, size=0.5)
    ring_c = (0, 0, -p["drop"])
    ring_and_helix(ring_c, 0.0, collection, seed, root, **p)
    hangers(ring_c, 0.0, collection, seed, root, **p)
    R = p["ring_d"] * 0.5
    for i, (a, L, clips) in enumerate(strand_layout(p, rng)):
        srng = random.Random(seed * 1013 + i * 101 + 7)
        # helix radius tapers; strands hang plumb from the ring, so put the clip slightly in/out by the taper
        ob, _ = build_strand(f"M18_strand_{i:02d}", L, srng, mats, collection, root, p, clips=clips,
                             location=(R * math.cos(a), R * math.sin(a), ring_c[2]))
        ob.rotation_euler = (0, 0, a)
    root["m18_params"] = str(p)
    return root


def bounds_hint(params=None):
    """Rough local bounding box below the ceiling point, for integrators."""
    p = dict(DEFAULTS, **(params or {}))
    R = p["ring_d"] * 0.5 + 0.18
    return (-R, -R, -(p["drop"] + max(p["strand_len"][1], p["helix_drop"]) + 0.3)), (R, R, 0.0)
