"""SFO Club main room, brief M10: the tan leather counter stools at the bar (IMG_4989, IMG_4991, IMG_4992).

An original counter stool in the spirit of the real one (no product is copied):
- an upholstered leather SHELL: a curved back, wider at the top than at the base (the trapezoid read from behind in
  IMG_4989), reclined a few degrees, that sweeps forward and down into the sides of the seat; the top edge is a
  rolled crown with a real welt (piping) cord and a row of topstitching just below it, on the outside;
- a separate loose-look SEAT CUSHION with a crowned top, a sitting dish, a welt round its top edge and a waterfall
  front;
- a slim black steel FRAME: four splayed solid-rod legs, an under-seat ring, a footring and nylon glides;
- an optional GRAB-HANDLE loop (a tall black hairpin rising behind the back, IMG_4991), on some stools only.

Everything is real geometry: the subdivision surfaces are applied, then creases are displaced into the mesh (pull
creases where the inner wall meets the seat, bunching at the cushion front, a few shallow random creases), and the
welts and stitches are built on the final surface. Only the leather grain (≈1.5 mm) is a shader bump.

    import sys; sys.path.insert(0, ".../contrib/m10-bar-stools")
    import main_bar_stools as BS
    root = BS.bar_stool(location=(x, y, 0), rotation_z=rz, collection=coll, seed=3)     # front faces local -Y
    BS.stools_along_bar(bar_root, collection=coll, seed=1)     # one stool at each M7 stool position, facing the bar

Frame: metres, z up, the origin is the floor point under the seat centre, the sitter faces local -Y (library
convention). Every part is a child of the root with an identity transform, so object-space materials stay at scale.
"""
import math
import random

import bmesh
import bpy
import numpy as np
from mathutils import Vector, noise
from mathutils.bvhtree import BVHTree

DEFAULTS = dict(
    color="9c6840",       # leather, sRGB hex (tan / light cognac)
    seat_h=0.765,         # crown of the cushion
    deck_z=0.700,         # top of the shell base = cushion underside
    shell_bot=0.652,      # underside of the shell
    back_top=1.065,       # top of the back at its centre (the bar top is 1.07)
    side_drop=0.050,      # the shell top at the arm tips, above the deck
    half_w_bot=0.182,     # plan half width of the shell at its underside
    half_w_top=0.240,     # ... at the top of the back (the taper seen from behind)
    half_d=0.215,         # plan half depth (seat centre to the back's inner face, and to the seat front)
    wrap_deg=118.0,       # how far round the shell wraps from the back centre (90 = level with the seat centre)
    flat_deg=40.0,        # the back keeps its full height this far either side of centre
    recline_deg=9.0,      # back recline
    squircle=2.6,         # plan superellipse exponent (2 = ellipse, higher = squarer)
    thick=0.046,          # shell wall thickness at the back
    welt_r=0.0032,        # welt cord radius
    stitch_pitch=0.0055,  # topstitch length (one stitch + gap)
    leg_r=0.0085,         # solid steel rod legs (17 mm)
    leg_top=(0.150, 0.135),   # leg top half spacing (x, y) under the seat
    leg_foot=(0.215, 0.205),  # leg foot half spacing on the floor
    ring_z=0.300,         # footring height (centreline)
    ring_r=0.0095,
    handle=False,         # grab-handle loop behind the back
    handle_top=1.205,
    handle_w=0.150,       # outer width of the loop
    wear=0.5,             # 0 new .. 1 well used: burnish, darkening and crease depth
    wrinkle=1.0,          # crease amplitude multiplier
    subdiv=2,             # subdivision levels baked into the upholstery
)


# ======================================================================================================
# small helpers
# ======================================================================================================

def srgb(hexstr):
    h = hexstr.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(((v / 12.92) if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in c) + (1.0,)


def _smooth(e0, e1, x):
    t = min(1.0, max(0.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def _mesh_obj(name, verts, faces, coll, parent, mat=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.validate(clean_customdata=False)
    if smooth:
        me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    ob.parent = parent
    if mat is not None:
        me.materials.append(mat)
    return ob


def _apply_subsurf(ob, levels):
    if levels <= 0:
        return
    m = ob.modifiers.new("sub", "SUBSURF")
    m.levels = levels
    m.render_levels = levels
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    bpy.data.meshes.remove(old)
    me.shade_smooth()


def _tube(bm, pts, r, seg=10, closed=False, caps=True, twist_ref=Vector((0, 0, 1))):
    """Sweep a circle of radius r along pts (list of Vector) into bm. Parallel-transport frame."""
    n = len(pts)
    rings = []
    tan_prev = None
    ref = None
    for i in range(n):
        if closed:
            t = (pts[(i + 1) % n] - pts[(i - 1) % n])
        else:
            t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)])
        t.normalize()
        if ref is None:
            ref = twist_ref.cross(t)
            if ref.length < 1e-4:
                ref = Vector((1, 0, 0)).cross(t)
            ref.normalize()
        else:
            # parallel transport
            ref = ref - t * ref.dot(t)
            if ref.length < 1e-6:
                ref = Vector((1, 0, 0)).cross(t)
            ref.normalize()
        b = t.cross(ref)
        ring = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            ring.append(bm.verts.new(pts[i] + (ref * math.cos(a) + b * math.sin(a)) * r))
        rings.append(ring)
    m = n if closed else n - 1
    for i in range(m):
        r0, r1 = rings[i], rings[(i + 1) % n]
        for k in range(seg):
            bm.faces.new((r0[k], r0[(k + 1) % seg], r1[(k + 1) % seg], r1[k]))
    if caps and not closed:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    return rings


# ======================================================================================================
# materials (made once per colour / name and shared)
# ======================================================================================================

def _nodes(m):
    m.use_nodes = True
    nt = m.node_tree
    for nd in list(nt.nodes):
        nt.nodes.remove(nd)
    return nt


def leather_material(color=DEFAULTS["color"]):
    """Semi-aniline tan leather. Real pebble grain (Voronoi edge bump, ~1.5 mm) with pores, gentle colour mottling,
    darker dyed tone toward seams ('edge' attribute), and burnish where bodies and hands rub ('wear' attribute):
    darker, smoother, glossier. A thin satin finish coat."""
    name = f"m10_leather_{color}"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    nt = _nodes(m)
    N, L = nt.nodes, nt.links
    out = N.new("ShaderNodeOutputMaterial")
    bs = N.new("ShaderNodeBsdfPrincipled")
    L.new(bs.outputs[0], out.inputs["Surface"])
    tc = N.new("ShaderNodeTexCoord")
    # pebble grain: voronoi distance-to-edge at ~1.6 mm cells, slightly stretched (hide grain runs one way)
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 1.0, 1.25)
    L.new(tc.outputs["Object"], mp.inputs[0])
    vo = N.new("ShaderNodeTexVoronoi")
    vo.feature = "DISTANCE_TO_EDGE"
    vo.inputs["Scale"].default_value = 780.0
    vo.inputs["Randomness"].default_value = 0.9
    L.new(mp.outputs[0], vo.inputs["Vector"])
    # grain cell edges -> grooves
    gr = N.new("ShaderNodeMapRange")
    gr.inputs["From Min"].default_value = 0.0
    gr.inputs["From Max"].default_value = 0.22
    L.new(vo.outputs["Distance"], gr.inputs["Value"])
    # fine pores
    no_f = N.new("ShaderNodeTexNoise")
    no_f.inputs["Scale"].default_value = 2600.0
    no_f.inputs["Detail"].default_value = 2.0
    L.new(mp.outputs[0], no_f.inputs["Vector"])
    # macro mottling (hide variation) and soft creases in tone
    no_m = N.new("ShaderNodeTexNoise")
    no_m.inputs["Scale"].default_value = 9.0
    no_m.inputs["Detail"].default_value = 4.0
    no_m.inputs["Roughness"].default_value = 0.6
    L.new(tc.outputs["Object"], no_m.inputs["Vector"])

    wear = N.new("ShaderNodeAttribute"); wear.attribute_name = "wear"
    edge = N.new("ShaderNodeAttribute"); edge.attribute_name = "edge"
    tone = N.new("ShaderNodeAttribute"); tone.attribute_name = "m10_tone"; tone.attribute_type = "OBJECT"

    # colour: base * mottling * edge darkening * wear darkening, grain grooves slightly darker
    base = N.new("ShaderNodeRGB"); base.outputs[0].default_value = srgb(color)
    hsv = N.new("ShaderNodeHueSaturation")
    L.new(base.outputs[0], hsv.inputs["Color"])
    # per-stool dye lot: value jitter via object attribute (0.94..1.06)
    L.new(tone.outputs["Fac"], hsv.inputs["Value"])
    mot = N.new("ShaderNodeMapRange")
    mot.inputs["To Min"].default_value = 0.90
    mot.inputs["To Max"].default_value = 1.08
    L.new(no_m.outputs["Fac"], mot.inputs["Value"])
    c1 = N.new("ShaderNodeMix"); c1.data_type = "RGBA"; c1.blend_type = "MULTIPLY"
    c1.inputs["Factor"].default_value = 1.0
    L.new(hsv.outputs[0], c1.inputs["A"])
    cm = N.new("ShaderNodeCombineColor")
    for i in range(3):
        L.new(mot.outputs[0], cm.inputs[i])
    L.new(cm.outputs[0], c1.inputs["B"])
    # edges: darker, a touch redder (dye pools at seams)
    c2 = N.new("ShaderNodeMix"); c2.data_type = "RGBA"; c2.blend_type = "MULTIPLY"
    L.new(edge.outputs["Fac"], c2.inputs["Factor"])
    L.new(c1.outputs[2], c2.inputs["A"])
    c2.inputs["B"].default_value = (0.62, 0.56, 0.50, 1)
    # wear: body oils darken
    c3 = N.new("ShaderNodeMix"); c3.data_type = "RGBA"; c3.blend_type = "MULTIPLY"
    wf = N.new("ShaderNodeMath"); wf.operation = "MULTIPLY"; wf.inputs[1].default_value = 0.85
    L.new(wear.outputs["Fac"], wf.inputs[0])
    L.new(wf.outputs[0], c3.inputs["Factor"])
    L.new(c2.outputs[2], c3.inputs["A"])
    c3.inputs["B"].default_value = (0.66, 0.60, 0.54, 1)
    # grain grooves: slightly darker
    c4 = N.new("ShaderNodeMix"); c4.data_type = "RGBA"; c4.blend_type = "MULTIPLY"
    gi = N.new("ShaderNodeMath"); gi.operation = "SUBTRACT"; gi.inputs[0].default_value = 1.0
    L.new(gr.outputs[0], gi.inputs[1])
    gi2 = N.new("ShaderNodeMath"); gi2.operation = "MULTIPLY"; gi2.inputs[1].default_value = 0.35
    L.new(gi.outputs[0], gi2.inputs[0])
    L.new(gi2.outputs[0], c4.inputs["Factor"])
    L.new(c3.outputs[2], c4.inputs["A"])
    c4.inputs["B"].default_value = (0.78, 0.75, 0.71, 1)
    L.new(c4.outputs[2], bs.inputs["Base Color"])

    # roughness: 0.48 field, grooves rougher, wear smoother (burnish)
    r0 = N.new("ShaderNodeMapRange")
    r0.inputs["To Min"].default_value = 0.62
    r0.inputs["To Max"].default_value = 0.44
    L.new(gr.outputs[0], r0.inputs["Value"])
    r1 = N.new("ShaderNodeMix"); r1.data_type = "FLOAT"
    L.new(wear.outputs["Fac"], r1.inputs["Factor"])
    L.new(r0.outputs[0], r1.inputs["A"])
    r1.inputs["B"].default_value = 0.26
    L.new(r1.outputs[0], bs.inputs["Roughness"])
    bs.inputs["Coat Weight"].default_value = 0.18
    bs.inputs["Coat Roughness"].default_value = 0.32
    bs.inputs["Sheen Weight"].default_value = 0.0
    bs.inputs["Sheen Roughness"].default_value = 0.4
    bs.inputs["Subsurface Weight"].default_value = 0.0
    bs.inputs["Subsurface Radius"].default_value = (0.6, 0.3, 0.15)
    bs.inputs["Subsurface Scale"].default_value = 0.002

    # bump: grain + pores, the grain flattened where worn
    hb = N.new("ShaderNodeMath"); hb.operation = "MULTIPLY_ADD"
    L.new(no_f.outputs["Fac"], hb.inputs[0]); hb.inputs[1].default_value = 0.25
    L.new(gr.outputs[0], hb.inputs[2])
    bump = N.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.00035
    ws = N.new("ShaderNodeMapRange")
    ws.inputs["To Min"].default_value = 0.75
    ws.inputs["To Max"].default_value = 0.30
    L.new(wear.outputs["Fac"], ws.inputs["Value"])
    L.new(ws.outputs[0], bump.inputs["Strength"])
    L.new(hb.outputs[0], bump.inputs["Height"])
    L.new(bump.outputs[0], bs.inputs["Normal"])
    L.new(bump.outputs[0], bs.inputs["Coat Normal"])
    return m


def thread_material(color="6a4024"):
    name = f"m10_thread_{color}"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    nt = _nodes(m)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bs.inputs["Base Color"].default_value = srgb(color)
    bs.inputs["Roughness"].default_value = 0.6
    bs.inputs["Sheen Weight"].default_value = 0.15
    nt.links.new(bs.outputs[0], out.inputs[0])
    return m


def steel_black_material():
    """Satin black powder coat: fine orange-peel, slightly worn through to dark steel where shoes hit the footring
    ('wear' attribute)."""
    name = "m10_powder_black"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    nt = _nodes(m)
    N, L = nt.nodes, nt.links
    out = N.new("ShaderNodeOutputMaterial")
    pc = N.new("ShaderNodeBsdfPrincipled")
    pc.inputs["Base Color"].default_value = (0.018, 0.018, 0.019, 1)
    pc.inputs["Roughness"].default_value = 0.5
    pc.inputs["Coat Weight"].default_value = 0.12
    pc.inputs["Coat Roughness"].default_value = 0.2
    st = N.new("ShaderNodeBsdfPrincipled")
    st.inputs["Base Color"].default_value = (0.30, 0.29, 0.28, 1)
    st.inputs["Metallic"].default_value = 1.0
    st.inputs["Roughness"].default_value = 0.30
    tc = N.new("ShaderNodeTexCoord")
    op = N.new("ShaderNodeTexNoise"); op.inputs["Scale"].default_value = 900.0
    L.new(tc.outputs["Object"], op.inputs["Vector"])
    bump = N.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.08
    bump.inputs["Distance"].default_value = 0.0002
    L.new(op.outputs["Fac"], bump.inputs["Height"])
    L.new(bump.outputs[0], pc.inputs["Normal"])
    wear = N.new("ShaderNodeAttribute"); wear.attribute_name = "wear"
    sc = N.new("ShaderNodeTexNoise"); sc.inputs["Scale"].default_value = 160.0; sc.inputs["Detail"].default_value = 6
    L.new(tc.outputs["Object"], sc.inputs["Vector"])
    mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"
    L.new(wear.outputs["Fac"], mul.inputs[0]); L.new(sc.outputs["Fac"], mul.inputs[1])
    thr = N.new("ShaderNodeMapRange")
    thr.inputs["From Min"].default_value = 0.50
    thr.inputs["From Max"].default_value = 0.53
    L.new(mul.outputs[0], thr.inputs["Value"])
    mix = N.new("ShaderNodeMixShader")
    L.new(thr.outputs[0], mix.inputs[0])
    L.new(pc.outputs[0], mix.inputs[1]); L.new(st.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs[0])
    return m


def simple_material(name, color, rough=0.6, sheen=0.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    nt = _nodes(m)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bs.inputs["Base Color"].default_value = srgb(color)
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Sheen Weight"].default_value = sheen
    nt.links.new(bs.outputs[0], out.inputs[0])
    return m


# ======================================================================================================
# shell geometry
# ======================================================================================================

class _Shell:
    """Analytic description of the shell: plan curve (a squircle that tapers with height and reclines at the back)
    and the top-edge height along it."""

    def __init__(self, p):
        self.p = p
        self.yc = 0.0
        self.n = p["squircle"]
        self.phimax = math.radians(p["wrap_deg"])
        self.phi0 = math.radians(p["flat_deg"])

    def half(self, z):
        p = self.p
        t = min(1.0, max(0.0, (z - p["shell_bot"]) / (p["back_top"] - p["shell_bot"])))
        a = p["half_w_bot"] + (p["half_w_top"] - p["half_w_bot"]) * t
        b = p["half_d"] + 0.012 * t
        return a, b

    def plan(self, phi, z):
        a, b = self.half(z)
        s, c = math.sin(phi), math.cos(phi)
        e = 2.0 / self.n
        x = a * math.copysign(abs(s) ** e, s)
        y = self.yc + b * math.copysign(abs(c) ** e, c)
        # recline: the back leans toward +Y with height, fading toward the sides
        rec = math.tan(math.radians(self.p["recline_deg"])) * max(0.0, z - self.p["deck_z"]) * max(0.0, c) ** 1.5
        return Vector((x, y + rec, z))

    def normal(self, phi, z):
        d = 1e-3
        t = self.plan(phi + d, z) - self.plan(phi - d, z)
        t.z = 0
        t.normalize()
        # phi runs clockwise seen from above (from +Y toward +X), so the outward normal is t rotated +90 about z
        return Vector((-t.y, t.x, 0.0))

    def top(self, phi):
        p = self.p
        u = _smooth(self.phi0, self.phimax, abs(phi))
        # ease: the drop is mostly in the forward half, like a scooped arm
        u = u ** 1.25
        z_end = p["deck_z"] + p["side_drop"]
        # a slight dip in the very centre of the back (the top edge is gently concave seen from behind)
        dip = 0.006 * math.cos(min(abs(phi) / self.phi0, 1.0) * math.pi / 2) ** 2
        return p["back_top"] - dip + (z_end - p["back_top"]) * u

    def thick(self, phi):
        p = self.p
        return p["thick"] * (1.0 - 0.22 * _smooth(0.0, self.phimax, abs(phi)))


def _section(th, zt, zb, zd):
    """Closed section (r outward, z), counter-clockwise seen with outward to the right. Points are the
    subdivision cage; their spacing sets how sharp the subdivided corners are."""
    h = zt - zd
    zt = max(zt, zd + th * 0.9)
    pts = [
        (-th * 0.30, zb + 0.002),   # underside, inner
        (-th * 0.50, zb + 0.012),
        (-th * 0.50, zd + 0.004),   # meets the deck
        (-th * 0.50 - 0.002, zd + 0.35 * max(h, 0)),
        (-th * 0.50, zt - th * 0.75),
        (-th * 0.46, zt - th * 0.32),
        (-th * 0.20, zt - th * 0.04),
        (th * 0.10, zt),
        (th * 0.38, zt - th * 0.10),     # welt shoulder
        (th * 0.50, zt - th * 0.42),
        (th * 0.52, zt - th * 0.95),
        (th * 0.53, zd + 0.30 * max(h, 0)),
        (th * 0.52, zd - 0.004),
        (th * 0.50, zb + 0.014),
        (th * 0.30, zb + 0.002),
        (0.0, zb),
    ]
    # inner side starts at the underside going up; reorder so the loop is consistent
    return pts


WELT_SHOULDER = 8     # index of the welt shoulder in _section


def _build_shell_mesh(S, p, NS=150):
    zb, zd = p["shell_bot"], p["deck_z"]
    verts, faces = [], []
    sec0 = _section(0.04, 1.0, zb, zd)
    NJ = len(sec0)
    tip0 = 0.88   # fraction of the wrap where the arm tip starts to round off
    stations = []
    for i in range(NS):
        t = -1.0 + 2.0 * i / (NS - 1)
        phi = t * S.phimax
        th = S.thick(phi)
        zt = S.top(phi)
        sec = _section(th, zt, zb, zd)
        # round the arm tips: shrink the section toward a point near the deck
        at = abs(t)
        k = 1.0
        if at > tip0:
            k = math.sqrt(max(0.0, 1.0 - ((at - tip0) / (1.0 - tip0)) ** 2))
            k = max(k, 0.06)
        cz = zd + 0.01
        ring = []
        for (r, z) in sec:
            r2 = r * (0.35 + 0.65 * k)
            z2 = cz + (z - cz) * k
            P = S.plan(phi, z2)
            n = S.normal(phi, z2)
            ring.append(P + n * r2)
        stations.append((phi, th, zt))
        verts.extend(ring)
    for i in range(NS - 1):
        for j in range(NJ):
            a = i * NJ + j
            b = i * NJ + (j + 1) % NJ
            c = (i + 1) * NJ + (j + 1) % NJ
            d = (i + 1) * NJ + j
            faces.append((a, b, c, d))
    faces.append(tuple(reversed(range(NJ))))
    faces.append(tuple((NS - 1) * NJ + j for j in range(NJ)))
    return verts, faces, stations, NJ


def _shell_base_mesh(S, p, NR=48):
    """The upholstered base pan the wall stands on and the cushion sits in: a rounded slab whose outline follows
    the shell's inner face, closed across the front."""
    zb, zd = p["shell_bot"] + 0.004, p["deck_z"]
    bm = bmesh.new()
    a, b = S.half(zd)
    a -= 0.035
    b -= 0.030
    e = 2.0 / S.n
    rings = []
    levels = [(0.60, zb - 0.003), (0.98, zb - 0.003), (1.0, zb + 0.001), (0.97, zb + 0.006)]
    for (s, z) in levels:
        ring = []
        for k in range(NR):
            ph = 2 * math.pi * k / NR
            sn, cs = math.sin(ph), math.cos(ph)
            x = a * s * math.copysign(abs(sn) ** e, sn)
            y = S.yc + b * s * math.copysign(abs(cs) ** e, cs)
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for k in range(NR):
            bm.faces.new((rings[i][k], rings[i][(k + 1) % NR], rings[i + 1][(k + 1) % NR], rings[i + 1][k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    return bm


def _cushion_mesh(S, p, NR=72, rng=None):
    """Seat cushion: squircle plan, inset from the shell's inner wall at the back and sides, its front proud of
    the shell base by 12 mm with a rolled waterfall. Concentric rings on the top for the crown and sitting dish;
    two close rings at the top edge for a firm welted arris."""
    zd, zc, zb = p["deck_z"], p["seat_h"], p["shell_bot"]
    a, b = S.half(zd + 0.03)
    a -= p["thick"] * 0.5 + 0.004
    bb = b - p["thick"] * 0.5 - 0.004
    front_extra = 0.024
    e = 2.0 / S.n
    edge_z = zc - 0.016
    bm = bmesh.new()

    def outline(ph, s):
        sn, cs = math.sin(ph), math.cos(ph)
        x = a * s * math.copysign(abs(sn) ** e, sn)
        bq = bb + (front_extra if cs < 0 else 0.0) * min(1.0, abs(cs) * 1.6)
        y = S.yc + bq * s * math.copysign(abs(cs) ** e, cs)
        return x, y

    # (scale, z offset kind) from the bottom up to the centre top
    prof = [
        (0.93, zb + 0.006),
        (0.99, zb + 0.014),
        (1.0, zb + 0.034),
        (1.0, edge_z - 0.010),
        (0.997, edge_z - 0.002),   # welt arris
        (0.985, edge_z + 0.003),
        (0.93, None), (0.78, None), (0.58, None), (0.36, None), (0.16, None),
    ]
    rings = []
    for (s, z) in prof:
        ring = []
        for k in range(NR):
            ph = 2 * math.pi * k / NR
            x, y = outline(ph, s)
            if z is None:
                # crown + sitting dish (slightly behind centre)
                r = s
                crown = (zc - edge_z) * (1.0 - r ** 2.4) + edge_z
                dish = 0.010 * math.exp(-((x / 0.11) ** 2 + ((y - 0.03) / 0.10) ** 2)) * (0.6 + 0.8 * p["wear"])
                zz = crown - dish
            else:
                zz = z
            ring.append(bm.verts.new((x, y, zz)))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for k in range(NR):
            bm.faces.new((rings[i][k], rings[i][(k + 1) % NR], rings[i + 1][(k + 1) % NR], rings[i + 1][k]))
    # top centre and bottom caps
    cx, cy = outline(0.0, 0.0)
    ctr = bm.verts.new((0.0, S.yc + 0.0, zc - 0.010 * (0.6 + 0.8 * p["wear"]) * math.exp(-((0.03 / 0.10) ** 2))))
    for k in range(NR):
        bm.faces.new((rings[-1][k], rings[-1][(k + 1) % NR], ctr))
    bm.faces.new(list(reversed(rings[0])))
    return bm, edge_z, (a, bb, front_extra, e)


# ======================================================================================================
# creases, wear and edge attributes
# ======================================================================================================

def _creases_shell(ob, S, p, seed):
    """Displace real creases into the applied shell surface:
    - vertical pull creases on the inner wall just above the deck, strongest round the back corners where the
      leather is drawn round the curve;
    - shallow diagonal relaxation creases on the inner back, from sitting;
    - a few slack ripples on the outer back near the base."""
    me = ob.data
    zd = p["deck_z"]
    amp = 0.0035 * p["wrinkle"] * (0.6 + 0.8 * p["wear"])
    off = Vector((seed * 1.37, seed * 0.71, seed * 0.23))
    nrm = [v.normal.copy() for v in me.vertices]
    for v, n in zip(me.vertices, nrm):
        co = v.co
        if co.z < zd - 0.002:
            continue
        horiz = Vector((n.x, n.y, 0))
        # inner face: normal points toward the seat centre
        to_c = Vector((-co.x, S.yc - co.y, 0))
        inner = horiz.length > 0.5 and to_c.length > 1e-6 and horiz.normalized().dot(to_c.normalized()) > 0.3
        h = co.z - zd
        if inner:
            # pull creases: wavelength ~ 18 mm along the wall, fading up to ~ 70 mm above the deck
            phi = math.atan2(co.x, co.y - S.yc)
            corner = 0.45 + 0.55 * math.sin(min(abs(phi), math.pi / 2) * 2) ** 2
            f = math.exp(-h / 0.035) * corner
            g = noise.noise(Vector((co.x * 55, co.y * 55, co.z * 9)) + off)
            ridge = (1.0 - abs(g)) ** 3
            d = -amp * 1.3 * f * ridge
            # sitting relaxation: long soft diagonals on the inner back
            back = max(0.0, math.cos(phi)) ** 2
            q = noise.noise(Vector((co.x * 14 + co.z * 10, co.y * 14, co.z * 14 - co.x * 8)) + off * 2)
            d += -amp * 0.8 * back * _smooth(0.02, 0.10, h) * (1 - _smooth(0.22, 0.34, h)) * (1 - abs(q)) ** 4
            v.co = co + n * d
        else:
            q = noise.noise(Vector((co.x * 30, co.y * 30, co.z * 6)) + off * 3)
            f = math.exp(-max(h, 0) / 0.05)
            v.co = co + n * (-amp * 0.2 * f * (1 - abs(q)) ** 4)
    me.update()


def _creases_cushion(ob, p, edge_z, seed):
    """Cushion: bunching folds along the front waterfall (leather gathers where the cushion is compressed at the
    knees) and soft radial creases in the seat dish."""
    me = ob.data
    amp = 0.0035 * p["wrinkle"] * (0.6 + 0.8 * p["wear"])
    off = Vector((seed * 2.1, seed * 0.3, seed * 1.1))
    ymin = min(v.co.y for v in me.vertices)
    for v in me.vertices:
        co, n = v.co, v.normal
        # front band: from the welt down the waterfall, across ~60% of the width
        fy = math.exp(-((co.y - ymin) / 0.045) ** 2)
        if fy > 0.01:
            g = noise.noise(Vector((co.x * 70, co.y * 6, co.z * 6)) + off)
            fold = (1.0 - abs(g)) ** 2.5
            v.co = co + n * (-amp * fold * fy * (1 - abs(co.x) / 0.26))
        # top dish: soft radial creases
        if n.z > 0.7:
            r = math.hypot(co.x, co.y)
            ang = math.atan2(co.y, co.x)
            q = noise.noise(Vector((math.cos(ang) * 3, math.sin(ang) * 3, r * 18)) + off * 2)
            w = _smooth(0.04, 0.11, r) * (1 - _smooth(0.15, 0.20, r))
            v.co = v.co + n * (-amp * 0.6 * w * (1 - abs(q)) ** 6)
    me.update()


def _set_attr(ob, name, values):
    me = ob.data
    if name in me.attributes:
        me.attributes.remove(me.attributes[name])
    at = me.attributes.new(name, "FLOAT", "POINT")
    at.data.foreach_set("value", np.asarray(values, dtype=np.float32))


def _shell_attrs(ob, S, p, seed):
    """'wear' (burnish) on the crown of the top edge at the back centre (hands, leaning) and on the arm tips;
    'edge' (dye darkening) in a band along the welt line."""
    rng = random.Random(seed)
    wear, edge = [], []
    for v in ob.data.vertices:
        co = v.co
        phi = math.atan2(co.x, co.y - S.yc)
        zt = S.top(max(-S.phimax, min(S.phimax, phi)))
        dtop = zt - co.z
        crown = math.exp(-(max(dtop, 0) / 0.010) ** 2)
        w = crown * (0.35 + 0.65 * max(0.0, math.cos(phi)) ** 2)
        tip = _smooth(0.75, 1.0, abs(phi) / S.phimax)
        w = max(w, tip * math.exp(-(max(dtop, 0) / 0.03) ** 2))
        n = noise.noise(Vector((co.x * 20, co.y * 20, co.z * 20 + seed)))
        wear.append(min(1.0, max(0.0, p["wear"] * w * (0.75 + 0.5 * n))))
        e = math.exp(-(max(dtop, 0) / 0.022) ** 2) * 0.55
        # base seam band too
        e = max(e, math.exp(-((co.z - p["shell_bot"]) / 0.010) ** 2) * 0.5)
        edge.append(e)
    _set_attr(ob, "wear", wear)
    _set_attr(ob, "edge", edge)


def _cushion_attrs(ob, p, edge_z, seed):
    wear, edge = [], []
    ymin = min(v.co.y for v in ob.data.vertices)
    for v in ob.data.vertices:
        co = v.co
        de = abs(co.z - edge_z)
        front = math.exp(-((co.y - ymin) / 0.05) ** 2) * math.exp(-(de / 0.015) ** 2)
        seat = math.exp(-((co.x / 0.12) ** 2 + ((co.y - 0.02) / 0.12) ** 2)) * (1 if co.z > edge_z else 0)
        n = noise.noise(Vector((co.x * 25, co.y * 25, co.z * 25 + seed)))
        wear.append(min(1.0, p["wear"] * max(front * 1.0, seat * 0.45) * (0.8 + 0.4 * n)))
        edge.append(math.exp(-(de / 0.012) ** 2) * 0.5)
    _set_attr(ob, "wear", wear)
    _set_attr(ob, "edge", edge)


# ======================================================================================================
# welts and stitches on the final surface
# ======================================================================================================

def _project(bvh, pts, push):
    out, nrm = [], []
    for q in pts:
        loc, n, _, _ = bvh.find_nearest(q)
        if loc is None:
            loc, n = q, Vector((0, 0, 1))
        out.append(loc + n * push)
        nrm.append(n)
    return out, nrm


def _bvh(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    t = BVHTree.FromBMesh(bm)
    bm.free()
    return t


def _resample(pts, step):
    """Uniform arc-length resample of a polyline."""
    P = np.array([tuple(q) for q in pts])
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    n = max(2, int(s[-1] / step) + 1)
    ss = np.linspace(0, s[-1], n)
    out = np.stack([np.interp(ss, s, P[:, k]) for k in range(3)], axis=1)
    return [Vector(q) for q in out], s[-1]


def _stitches(bm, pts, nrms, pitch, r=0.0006, seg=4, rng=None):
    """Lock-stitch dashes along a polyline: each stitch is a short capsule-ish tube lying on the surface, with a
    gap (where the thread dives into the hole). pts already sit on the surface."""
    P, total = _resample(pts, pitch / 4)
    # nearest normals for resampled points
    N = []
    src = np.array([tuple(q) for q in pts])
    for q in P:
        i = int(np.argmin(np.sum((src - np.array(tuple(q))) ** 2, axis=1)))
        N.append(nrms[i])
    i = 0
    while i + 3 < len(P):
        a, b = P[i], P[i + 3]
        nn = N[i + 1]
        mid = (a + b) * 0.5 + nn * (r * 0.6)
        jit = (rng.random() - 0.5) * 0.0003 if rng else 0
        _tube(bm, [a + nn * (r * 0.2), mid + nn * jit, b + nn * (r * 0.2)], r, seg=seg, caps=True, twist_ref=nn)
        i += 4


# ======================================================================================================
# frame
# ======================================================================================================

def _leg_line(p, sx, sy):
    (tx, ty), (fx, fy) = p["leg_top"], p["leg_foot"]
    top = Vector((sx * tx, sy * ty, p["shell_bot"] - 0.024))
    foot = Vector((sx * fx, sy * fy, 0.016))
    return top, foot


def _leg_at(top, foot, z):
    t = (z - foot.z) / (top.z - foot.z)
    return foot + (top - foot) * t


def _squircle_loop(cx, cy, a, b, z, n=4.0, N=64):
    e = 2.0 / n
    pts = []
    for k in range(N):
        ph = 2 * math.pi * k / N
        s, c = math.sin(ph), math.cos(ph)
        pts.append(Vector((cx + a * math.copysign(abs(s) ** e, s), cy + b * math.copysign(abs(c) ** e, c), z)))
    return pts


def _build_frame(p, coll, root, rng, name):
    bm = bmesh.new()
    wear_vals = []
    legs = [(sx, sy) for sx in (-1, 1) for sy in (-1, 1)]
    r = p["leg_r"]
    for sx, sy in legs:
        top, foot = _leg_line(p, sx, sy)
        # solid rod with a slight taper to the foot (two segments let subsurf-free shading stay smooth)
        pts = [foot + (top - foot) * t for t in np.linspace(0, 1, 12)]
        _tube(bm, pts, r, seg=14, caps=True)
    # under-seat ring: a squircle of 16 mm rod through the leg tops, plus a 3 mm seat plate
    zt = p["shell_bot"] - 0.024
    tx, ty = p["leg_top"]
    _tube(bm, _squircle_loop(0, 0, tx, ty, zt, n=5.0, N=72), 0.008, seg=12, closed=True)
    # 4 mounting tabs (plate) under the shell
    for sx, sy in legs:
        c = Vector((sx * (tx - 0.01), sy * (ty - 0.01), zt + 0.0085))
        bmesh.ops.create_cube(bm, size=1.0, matrix=_mat_tr(c, (0.05, 0.04, 0.004)))
    # cross straps under the seat (stiffeners) front-back
    for sx in (-1, 1):
        _tube(bm, [Vector((sx * tx * 0.55, -ty, zt)), Vector((sx * tx * 0.55, ty, zt))], 0.006, seg=10)
    # footring: a rounded square ring welded to the legs (inside face of the legs)
    zr = p["ring_z"]
    tl, fl = _leg_line(p, 1, 1)
    q = _leg_at(tl, fl, zr)
    ring = _squircle_loop(0, 0, q.x, q.y, zr, n=3.2, N=96)
    nb_before = len(bm.verts)
    _tube(bm, ring, p["ring_r"], seg=14, closed=True)
    ring_vert_range = (nb_before, len(bm.verts))
    # weld beads where the ring meets the legs (small tori-ish lumps)
    for sx, sy in legs:
        tl, fl = _leg_line(p, sx, sy)
        c = _leg_at(tl, fl, zr)
        bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=p["ring_r"] * 1.02,
                                  matrix=_mat_tr(c, (1, 1, 0.7)))
    # optional grab handle: hairpin rising behind the back, its feet bolted to a bracket off the rear frame
    if p["handle"]:
        hw = p["handle_w"] / 2 - 0.009
        S = _Shell(p)
        yb = S.plan(0.0, p["back_top"]).y + p["thick"] * 0.55 + 0.032
        ybase = S.plan(0.0, p["shell_bot"]).y + p["thick"] * 0.55 + 0.022
        top = p["handle_top"] - hw
        for sx in (-1, 1):
            # a bracket runs back from the under-seat ring, turns up through a 25 mm bend radius, and the upright
            # then follows the back's recline up to the loop
            rb = 0.025
            x = sx * hw
            pts = [Vector((x, ty * 0.55, zt))]
            pts += [Vector((x, ybase - rb + rb * math.sin(a), zt + rb - rb * math.cos(a)))
                    for a in np.linspace(0, math.pi / 2, 9)]
            up0 = Vector((x, ybase, zt + rb))
            up1 = Vector((x, yb, top))
            pts += [up0 + (up1 - up0) * t for t in np.linspace(0.05, 1.0, 20)]
            _tube(bm, pts, 0.0095, seg=14, caps=True)
        arc = [Vector((hw * math.cos(a), yb, top + hw * math.sin(a))) for a in np.linspace(0, math.pi, 25)]
        _tube(bm, arc, 0.0095, seg=14, caps=False)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name + ".frame")
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    ob = bpy.data.objects.new(name + ".frame", me)
    coll.objects.link(ob)
    ob.parent = root
    ob.data.materials.append(steel_black_material())
    # wear on the footring top front (shoes) and leg feet
    w = []
    for i, v in enumerate(me.vertices):
        co = v.co
        x = 0.0
        if ring_vert_range[0] <= i < ring_vert_range[1] and v.normal.z > 0.2:
            x = _smooth(0.0, -0.15, co.y) * p["wear"] * 1.15
        if co.z < 0.05:
            x = max(x, 0.6 * p["wear"])
        w.append(min(1.0, x))
    _set_attr(ob, "wear", w)
    # glides: domed black nylon caps
    bmg = bmesh.new()
    for sx, sy in legs:
        tl, fl = _leg_line(p, sx, sy)
        c = Vector((fl.x, fl.y, 0.0))
        bmesh.ops.create_cone(bmg, cap_ends=True, segments=20, radius1=r * 1.25, radius2=r * 1.05, depth=0.018,
                              matrix=_mat_tr(c + Vector((0, 0, 0.009)), (1, 1, 1)))
    gl = bpy.data.meshes.new(name + ".glides")
    bmg.to_mesh(gl)
    bmg.free()
    og = bpy.data.objects.new(name + ".glides", gl)
    coll.objects.link(og)
    og.parent = root
    og.data.materials.append(simple_material("m10_nylon", "1a1a1a", 0.55))
    bev = og.modifiers.new("bev", "BEVEL")
    bev.width = 0.002
    bev.segments = 2
    return ob


def _mat_tr(c, s):
    from mathutils import Matrix
    return Matrix.Translation(c) @ Matrix.Diagonal((s[0], s[1], s[2], 1.0))


def _catmull(pts, n):
    out = []
    P = [pts[0]] + list(pts) + [pts[-1]]
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 +
                              (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(pts[-1])
    return out


# ======================================================================================================
# public builders
# ======================================================================================================

def bar_stool(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, name="bar_stool", **params):
    """Build one stool. Returns the root Empty (at floor level under the seat centre, front = local -Y).

    Children: <name>.shell (leather shell, applied subdivision + creases), .base (upholstered pan), .cushion,
    .welts (piping cords), .stitches, .frame (legs, rings, plate, handle), .glides, .dustcover."""
    p = dict(DEFAULTS)
    p.update(params)
    coll = collection or bpy.context.scene.collection
    rng = random.Random(seed)
    root = bpy.data.objects.new(name, None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.2
    coll.objects.link(root)
    root.location = location
    root.rotation_euler = (0, 0, rotation_z)
    root["m10_params"] = repr({k: v for k, v in params.items()})
    tone = 1.0 + (rng.random() - 0.5) * 0.10
    leather = leather_material(p["color"])
    S = _Shell(p)

    # -- shell wall
    v, f, stations, NJ = _build_shell_mesh(S, p)
    sh = _mesh_obj(name + ".shell", v, f, coll, root, leather)
    _apply_subsurf(sh, p["subdiv"])
    _creases_shell(sh, S, p, seed)
    _shell_attrs(sh, S, p, seed)

    # -- dust cover: a black cambric-covered board closing the underside
    bm = _shell_base_mesh(S, p)
    me = bpy.data.meshes.new(name + ".base")
    bm.to_mesh(me)
    bm.free()
    base = bpy.data.objects.new(name + ".base", me)
    coll.objects.link(base)
    base.parent = root
    me.materials.append(simple_material("m10_cambric", "141414", 0.9, sheen=0.5))
    _apply_subsurf(base, 1)
    _set_attr(base, "wear", [0.0] * len(base.data.vertices))
    _set_attr(base, "edge", [0.3] * len(base.data.vertices))

    # -- cushion
    cbm, edge_z, (ca, cb, cfx, ce) = _cushion_mesh(S, p)
    me = bpy.data.meshes.new(name + ".cushion")
    cbm.to_mesh(me)
    cbm.free()
    cu = bpy.data.objects.new(name + ".cushion", me)
    coll.objects.link(cu)
    cu.parent = root
    me.materials.append(leather)
    _apply_subsurf(cu, p["subdiv"])
    _creases_cushion(cu, p, edge_z, seed)
    _cushion_attrs(cu, p, edge_z, seed)

    # -- welts (piping): shell top edge on the outside shoulder; cushion top arris
    wb = bmesh.new()
    bvh_sh = _bvh(sh)
    zb, zd = p["shell_bot"], p["deck_z"]
    guide = []
    NS = len(stations)
    for i, (phi, th, zt) in enumerate(stations):
        t = -1.0 + 2.0 * i / (NS - 1)
        if abs(t) > 0.965:
            continue
        r, z = _section(th, zt, zb, zd)[WELT_SHOULDER]
        Pp = S.plan(phi, z)
        guide.append(Pp + S.normal(phi, z) * (r * 0.92))
    guide, _ = _resample(guide, 0.004)
    wpts, wn = _project(bvh_sh, guide, p["welt_r"] * 0.55)
    _tube(wb, wpts, p["welt_r"], seg=10, caps=True)
    welt_shell = (wpts, wn)
    # cushion welt: ring at edge_z, projected
    bvh_cu = _bvh(cu)
    cpts = []
    for k in range(240):
        ph = 2 * math.pi * k / 240
        sn, cs = math.sin(ph), math.cos(ph)
        bq = cb + (cfx if cs < 0 else 0.0) * min(1.0, abs(cs) * 1.6)
        cpts.append(Vector((ca * 1.02 * math.copysign(abs(sn) ** ce, sn),
                            S.yc + bq * 1.02 * math.copysign(abs(cs) ** ce, cs), edge_z)))
    cw, cwn = _project(bvh_cu, cpts, p["welt_r"] * 0.5)
    _tube(wb, cw, p["welt_r"] * 0.95, seg=10, closed=True)
    # base seam welt (bottom of the shell wall), only the outer arc
    bpts = []
    for i, (phi, th, zt) in enumerate(stations):
        t = -1.0 + 2.0 * i / (NS - 1)
        if abs(t) > 0.86:
            continue
        z = zb + 0.010
        bpts.append(S.plan(phi, z) + S.normal(phi, z) * (th * 0.55))
    bpts, _ = _resample(bpts, 0.005)
    bw, bwn = _project(bvh_sh, bpts, p["welt_r"] * 0.5)
    _tube(wb, bw, p["welt_r"] * 0.9, seg=10, caps=True)
    me = bpy.data.meshes.new(name + ".welts")
    wb.to_mesh(me)
    wb.free()
    me.shade_smooth()
    we = bpy.data.objects.new(name + ".welts", me)
    coll.objects.link(we)
    we.parent = root
    me.materials.append(leather)
    _set_attr(we, "wear", [min(1.0, p["wear"] * 0.6 * max(0.0, (v.co.y > 0.1) * 1.0 + (v.co.z > 0.9) * 0.5))
                           for v in me.vertices])
    _set_attr(we, "edge", [0.85] * len(me.vertices))

    # -- topstitching: one row on the outer face 7 mm below the shell welt, one row on the cushion side wall
    sb = bmesh.new()
    st_guide = [q - Vector((0, 0, 0.0075)) for q in welt_shell[0]]
    sp, sn_ = _project(bvh_sh, st_guide, 0.0)
    _stitches(sb, sp, sn_, p["stitch_pitch"], rng=rng)
    st2 = [q - Vector((0, 0, 0.0065)) for q in cw]
    sp2, sn2 = _project(bvh_cu, st2, 0.0)
    _stitches(sb, sp2 + sp2[:1], sn2 + sn2[:1], p["stitch_pitch"], rng=rng)
    me = bpy.data.meshes.new(name + ".stitches")
    sb.to_mesh(me)
    sb.free()
    me.shade_smooth()
    so = bpy.data.objects.new(name + ".stitches", me)
    coll.objects.link(so)
    so.parent = root
    me.materials.append(thread_material())

    # -- frame
    _build_frame(p, coll, root, rng, name)

    for ob in root.children:
        ob["m10_tone"] = tone
    root["m10_tone"] = tone
    return root


def stool_positions_from_bar(bar_root):
    """M7's stool positions [(x, y, heading)], converted to this module's rotation_z (front = local -Y)."""
    import main_bar_counter as BC
    out = []
    for (x, y, hd) in BC.stool_positions(bar_root):
        out.append((x, y, hd))
    return out


def stools_along_bar(bar_root=None, positions=None, collection=None, seed=1, handle_every=None,
                     handle_ends=True, jitter=True, **params):
    """Place a stool at each position, facing the bar.

    positions: [(x, y, heading)] as M7's stool_positions() returns them (if omitted, they are read from
    bar_root through main_bar_counter, which must be importable). heading is M7's: the stool's front faces the
    bar. Some stools get the grab-handle loop: the last one at each end (IMG_4991 shows it on the end stool by the
    kitchen doors) when handle_ends, plus every `handle_every`-th if given. jitter adds the small offsets and
    twists real stools have after people get up (±25 mm, ±6°), so the row does not look machine-placed.
    Returns the list of roots."""
    if positions is None:
        positions = stool_positions_from_bar(bar_root)
    rng = random.Random(seed)
    roots = []
    n = len(positions)
    for i, (x, y, hd) in enumerate(positions):
        h = (handle_ends and i in (0, n - 1)) or (handle_every and i % handle_every == handle_every // 2)
        dx = dy = dr = 0.0
        if jitter:
            dx, dy = rng.uniform(-0.025, 0.025), rng.uniform(-0.03, 0.02)
            dr = math.radians(rng.uniform(-6, 6))
        kw = dict(params)
        kw.setdefault("handle", bool(h))
        kw.setdefault("wear", min(1.0, max(0.0, rng.gauss(0.5, 0.15))))
        # M7's heading turns local +Y toward the bar; our front is -Y, so add pi.
        r = bar_stool(location=(x + dx, y + dy, 0.0), rotation_z=hd + math.pi + dr, collection=collection,
                      seed=seed * 101 + i, name=f"bar_stool_{i:02d}", **kw)
        roots.append(r)
    return roots
