"""SFO Club — decor v2: plants and shelf decor (piece P5).

Drop-in replacements for five builders of assets.py, with the same names and all of their old parameters:

    potted_fern, vase_ceramic, stacked_stones_decor, book_stack, small_framed_art

Use directly (each returns a root Empty, like the assets.py builders):

    import decor as D
    root = D.potted_fern(seed=4, habit="upright", trailers=8)

or route assets.build() through them (mesh sharing/caching keeps working):

    import assets as A, decor as D
    D.install()                       # A.BUILDERS[...] now point at the v2 functions
    A.build("potted_fern", location=(5.2, 4.7, 1.59), seed=21)

References: video_0.5.jpg / frames 0.75 s and 1.3 s of IMG_4962.mov (the two black floating shelves in the
back-right nook), IMG_4971 (pinned brief). See NOTES.md for what each builder matches.
"""
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix, noise

import assets as A
from assets import MB, TAU, catmull, _root, _link, _frames, _mitre_frame

# ----------------------------------------------------------------------------------------------------------
# local prop materials (prefix prop_, created on first use; shared SPEC materials come from materials.py)
# ----------------------------------------------------------------------------------------------------------
_PLAIN = {
    "prop_book_cover_white": dict(color=(0.84, 0.83, 0.79), rough=0.55),
    "prop_book_cover_cream": dict(color=(0.80, 0.75, 0.63), rough=0.55),
    "prop_book_cover_sand": dict(color=(0.70, 0.63, 0.50), rough=0.55),
    "prop_book_cover_grey": dict(color=(0.42, 0.42, 0.41), rough=0.6),
    "prop_ink_dark": dict(color=(0.04, 0.03, 0.025), rough=0.5),
    "prop_soil": dict(color=(0.05, 0.035, 0.025), rough=1.0),
}


def _new(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, m.node_tree, m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes.get("Principled BSDF")


def _math(nt, op, a, b=0.0, c=None):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    for i, v in enumerate((a, b, c)):
        if v is None:
            continue
        if isinstance(v, bpy.types.NodeSocket):
            nt.links.new(v, n.inputs[i])
        else:
            n.inputs[i].default_value = v
    return n.outputs[0]


def _mad(nt, x, k, add):            # x*k + add
    return _math(nt, "MULTIPLY_ADD", x, k, add)


def _attr(nt, name):
    a = nt.nodes.new("ShaderNodeAttribute")
    a.attribute_type = "GEOMETRY"
    a.attribute_name = name
    return a.outputs["Fac"]


def _plain(name, color, rough=0.5):
    m, nt, n, l, b = _new(name)
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    m.diffuse_color = (*color, 1)
    return m


def _mat_fern_leaf():
    """plant_leaf (from materials.py, whatever version is installed) + per-leaf colour variation.
    Reads face attributes written by the plant builders:
      leaf_rand  0..1 per frond/sprig     -> hue/saturation/value jitter
      leaf_t     0..1 base->tip of frond  -> young tips lighter and yellower
      leaf_kind  0 fern, 1 broad leaf (lighter, yellower), 2 trailing strand (grey-green)
    and inserts an HSV node in front of every BSDF colour input."""
    base = A.mat("plant_leaf")
    m = base.copy()
    m.name = "prop_fern_leaf"
    nt = m.node_tree
    r, t, k = _attr(nt, "leaf_rand"), _attr(nt, "leaf_t"), _attr(nt, "leaf_kind")
    is1 = _math(nt, "COMPARE", k, 1.0, 0.5)
    is2 = _math(nt, "COMPARE", k, 2.0, 0.5)
    hue = _math(nt, "ADD", _mad(nt, r, 0.04, 0.48), _mad(nt, t, -0.012, 0.0))
    hue = _math(nt, "ADD", hue, _mad(nt, is1, -0.022, 0.0))
    sat = _math(nt, "ADD", _mad(nt, r, 0.3, 0.85), _mad(nt, is2, -0.4, 0.0))
    sat = _math(nt, "ADD", sat, _mad(nt, is1, 0.12, 0.0))
    val = _math(nt, "ADD", _mad(nt, r, 0.45, 0.72), _mad(nt, t, 0.25, 0.0))
    val = _math(nt, "ADD", val, _mad(nt, is1, 0.45, 0.0))
    val = _math(nt, "ADD", val, _mad(nt, is2, 0.3, 0.0))
    for node in list(nt.nodes):
        if node.bl_idname not in ("ShaderNodeBsdfPrincipled", "ShaderNodeBsdfTranslucent", "ShaderNodeBsdfDiffuse"):
            continue
        sock = node.inputs.get("Base Color") or node.inputs.get("Color")
        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        nt.links.new(hue, hsv.inputs["Hue"])
        nt.links.new(sat, hsv.inputs["Saturation"])
        nt.links.new(val, hsv.inputs["Value"])
        if sock.is_linked:
            src = sock.links[0].from_socket
            nt.links.new(src, hsv.inputs["Color"])
        else:
            hsv.inputs["Color"].default_value = sock.default_value
        nt.links.new(hsv.outputs["Color"], sock)
    return m


def _mat_ceramic_streak():
    """Matte white glaze with soft vertical grey drips (bulb of the stacked shelf vase, video_0.5)."""
    m, nt, n, l, b = _new("prop_ceramic_streak")
    tc = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (55.0, 55.0, 4.0)        # stretched along Z -> vertical streaks
    l.new(tc.outputs["Object"], mp.inputs["Vector"])
    nz = n.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 1.0
    nz.inputs["Detail"].default_value = 6.0
    nz.inputs["Roughness"].default_value = 0.6
    l.new(mp.outputs["Vector"], nz.inputs["Vector"])
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.52
    ramp.color_ramp.elements[0].color = (0.83, 0.82, 0.79, 1)
    ramp.color_ramp.elements[1].position = 0.74
    ramp.color_ramp.elements[1].color = (0.42, 0.42, 0.41, 1)
    l.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.45
    fine = n.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 900.0
    l.new(tc.outputs["Object"], fine.inputs["Vector"])
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    l.new(fine.outputs["Fac"], bump.inputs["Height"])
    l.new(bump.outputs["Normal"], b.inputs["Normal"])
    m.diffuse_color = (0.8, 0.8, 0.78, 1)
    return m


def _mat_stone_white():
    """Off-white honed stone / resin pebble: soft sheen, faint speckle and pits."""
    m, nt, n, l, b = _new("prop_stone_white")
    tc = n.new("ShaderNodeTexCoord")
    nz = n.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 60.0
    nz.inputs["Detail"].default_value = 4.0
    l.new(tc.outputs["Object"], nz.inputs["Vector"])
    vor = n.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 700.0
    l.new(tc.outputs["Object"], vor.inputs["Vector"])
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = (0.80, 0.79, 0.76, 1)
    ramp.color_ramp.elements[1].position = 0.7
    ramp.color_ramp.elements[1].color = (0.90, 0.89, 0.86, 1)
    l.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.42
    b.inputs["Subsurface Weight"].default_value = 0.1
    b.inputs["Subsurface Scale"].default_value = 0.003
    pits = n.new("ShaderNodeMath"); pits.operation = "LESS_THAN"; pits.inputs[1].default_value = 0.08
    l.new(vor.outputs["Distance"], pits.inputs[0])
    bump = n.new("ShaderNodeBump")
    bump.invert = True
    bump.inputs["Strength"].default_value = 0.25
    bump.inputs["Distance"].default_value = 0.0004
    l.new(pits.outputs[0], bump.inputs["Height"])
    l.new(bump.outputs["Normal"], b.inputs["Normal"])
    m.diffuse_color = (0.86, 0.85, 0.82, 1)
    return m


def _mat_book_pages():
    """Page block: warm off-white with fine page lines along object Z (books lie flat)."""
    m, nt, n, l, b = _new("prop_book_pages_v2")
    tc = n.new("ShaderNodeTexCoord")
    wv = n.new("ShaderNodeTexWave")
    wv.wave_type = "BANDS"
    wv.bands_direction = "Z"
    wv.inputs["Scale"].default_value = 1500.0        # object space metres -> ~0.4 mm lines
    wv.inputs["Distortion"].default_value = 2.0
    wv.inputs["Detail"].default_value = 2.0
    l.new(tc.outputs["Object"], wv.inputs["Vector"])
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.70, 0.67, 0.60, 1)
    ramp.color_ramp.elements[1].color = (0.90, 0.88, 0.82, 1)
    ramp.color_ramp.elements[0].position = 0.1
    ramp.color_ramp.elements[1].position = 0.6
    l.new(wv.outputs["Fac"], ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.85
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.15
    l.new(wv.outputs["Fac"], bump.inputs["Height"])
    l.new(bump.outputs["Normal"], b.inputs["Normal"])
    m.diffuse_color = (0.88, 0.86, 0.80, 1)
    return m


def _mat_cover_cloth(name, color):
    """Book cover with a faint linen weave so flat white covers don't read as plastic."""
    m, nt, n, l, b = _new(name)
    tc = n.new("ShaderNodeTexCoord")
    a = n.new("ShaderNodeTexWave"); a.wave_type = "BANDS"; a.bands_direction = "X"
    c = n.new("ShaderNodeTexWave"); c.wave_type = "BANDS"; c.bands_direction = "Y"
    for w in (a, c):
        w.inputs["Scale"].default_value = 2200.0
        l.new(tc.outputs["Object"], w.inputs["Vector"])
    mx = n.new("ShaderNodeMath"); mx.operation = "MULTIPLY"
    l.new(a.outputs["Fac"], mx.inputs[0]); l.new(c.outputs["Fac"], mx.inputs[1])
    blot = n.new("ShaderNodeTexNoise"); blot.inputs["Scale"].default_value = 25.0
    l.new(tc.outputs["Object"], blot.inputs["Vector"])
    hsv = n.new("ShaderNodeHueSaturation")
    hsv.inputs["Color"].default_value = (*color, 1)
    vv = _mad(nt, blot.outputs["Fac"], 0.12, 0.94)
    l.new(vv, hsv.inputs["Value"])
    l.new(hsv.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.62
    bump = n.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.05
    l.new(mx.outputs[0], bump.inputs["Height"]); l.new(bump.outputs["Normal"], b.inputs["Normal"])
    m.diffuse_color = (*color, 1)
    return m


def _mat_art_baymap():
    """Carved-wood bay map (video_0.5 top shelf): tan fibrous 'land' raised over charcoal 'water'.
    Reads point attribute `land` (0 water .. 1 land) written by small_framed_art."""
    m, nt, n, l, b = _new("prop_art_baymap")
    tc = n.new("ShaderNodeTexCoord")
    land = _attr(nt, "land")
    edge = n.new("ShaderNodeMapRange")
    edge.inputs["From Min"].default_value = 0.42
    edge.inputs["From Max"].default_value = 0.58
    l.new(land, edge.inputs["Value"])
    # fibrous carved texture on land: noise stretched along a diagonal
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0, 0, 0.6)
    mp.inputs["Scale"].default_value = (12.0, 90.0, 12.0)
    l.new(tc.outputs["UV"], mp.inputs["Vector"])
    fib = n.new("ShaderNodeTexNoise")
    fib.inputs["Scale"].default_value = 1.0
    fib.inputs["Detail"].default_value = 8.0
    fib.inputs["Roughness"].default_value = 0.65
    l.new(mp.outputs["Vector"], fib.inputs["Vector"])
    big = n.new("ShaderNodeTexNoise")
    big.inputs["Scale"].default_value = 6.0
    l.new(tc.outputs["UV"], big.inputs["Vector"])
    lr = n.new("ShaderNodeValToRGB")
    lr.color_ramp.elements[0].color = (0.10, 0.06, 0.03, 1)
    lr.color_ramp.elements[0].position = 0.3
    lr.color_ramp.elements[1].color = (0.42, 0.29, 0.15, 1)
    lr.color_ramp.elements[1].position = 0.72
    fmix = _math(nt, "ADD", _mad(nt, fib.outputs["Fac"], 0.75, 0.0), _mad(nt, big.outputs["Fac"], 0.35, -0.05))
    l.new(fmix, lr.inputs["Fac"])
    water = n.new("ShaderNodeTexNoise")
    water.inputs["Scale"].default_value = 18.0
    l.new(tc.outputs["UV"], water.inputs["Vector"])
    wr = n.new("ShaderNodeValToRGB")
    wr.color_ramp.elements[0].color = (0.012, 0.013, 0.015, 1)
    wr.color_ramp.elements[1].color = (0.035, 0.036, 0.036, 1)
    l.new(water.outputs["Fac"], wr.inputs["Fac"])
    mix = n.new("ShaderNodeMix"); mix.data_type = "RGBA"
    ca = [sk for sk in mix.inputs if sk.name == "A" and sk.type == "RGBA"][0]
    cb = [sk for sk in mix.inputs if sk.name == "B" and sk.type == "RGBA"][0]
    co = [sk for sk in mix.outputs if sk.type == "RGBA"][0]
    l.new(edge.outputs[0], mix.inputs["Factor"])
    l.new(wr.outputs["Color"], ca)
    l.new(lr.outputs["Color"], cb)
    l.new(co, b.inputs["Base Color"])
    rough = _mad(nt, edge.outputs[0], 0.2, 0.55)
    l.new(rough, b.inputs["Roughness"])
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.6
    bump.inputs["Distance"].default_value = 0.0015
    h = _math(nt, "MULTIPLY", edge.outputs[0], _mad(nt, fib.outputs["Fac"], 0.5, 0.75))
    l.new(h, bump.inputs["Height"])
    l.new(bump.outputs["Normal"], b.inputs["Normal"])
    m.diffuse_color = (0.45, 0.35, 0.24, 1)
    return m


_SPECIAL = {
    "prop_fern_leaf": _mat_fern_leaf,
    "prop_ceramic_streak": _mat_ceramic_streak,
    "prop_stone_white": _mat_stone_white,
    "prop_book_pages_v2": _mat_book_pages,
    "prop_art_baymap": _mat_art_baymap,
    "prop_book_cloth_white": lambda: _mat_cover_cloth("prop_book_cloth_white", (0.84, 0.83, 0.79)),
    "prop_book_cloth_cream": lambda: _mat_cover_cloth("prop_book_cloth_cream", (0.80, 0.76, 0.66)),
    "prop_book_cloth_grey": lambda: _mat_cover_cloth("prop_book_cloth_grey", (0.45, 0.45, 0.44)),
}


def mat(name):
    """Local v2 prop material, else assets.mat (shared SPEC material or assets.py prop)."""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    if name in _SPECIAL:
        m = _SPECIAL[name]()
        m.name = name
        return m
    if name in _PLAIN:
        return _plain(name, **_PLAIN[name])
    return A.mat(name)


def _mb_mat(mb, name):
    m = mat(name)
    if m not in mb.mats:
        mb.mats.append(m)
    return mb.mats.index(m)


# ----------------------------------------------------------------------------------------------------------
# vessels
# ----------------------------------------------------------------------------------------------------------
VASES = dict(A._VASES)
# Two-piece shelf vase from the video (both shelves): a lobed bowl sitting on a waisted cylindrical
# pedestal, total ~0.23 m. Normalised (r, z) profile; ribs/lobes are added on the bowl band.
VASES["stacked"] = [(0.0, 0.0), (0.043, 0.0), (0.045, 0.004), (0.045, 0.02), (0.041, 0.055), (0.039, 0.08),
                    (0.042, 0.100), (0.045, 0.108), (0.034, 0.114), (0.036, 0.120), (0.050, 0.134),
                    (0.057, 0.158), (0.058, 0.185), (0.053, 0.209), (0.047, 0.222), (0.046, 0.230)]
# (z0, z1) normalised band that carries lobes, and default lobe count/depth per style
_LOBES = {"stacked": (0.118, 0.228, 9, 0.07)}
_SPLIT = {"stacked": 0.113}   # z (normalised) above which the 'upper' material applies


def _vessel(mb, style, height, wall, m, inner_floor=None, lobes=None, lobe_depth=None, upper_m=None,
            segs=None):
    """Hollow lathe vessel. Returns (inner_rim_radius, rim_z, outer_radius_fn(z))."""
    raw = VASES[style]
    prof = [raw[0]] + [(p.x, p.y) for p in catmull([Vector(q) for q in raw[1:]], seg=4)]
    zmax = prof[-1][1]
    s = height / zmax
    outer = [(r * s, z * s) for r, z in prof]
    rim_r, rim_z = outer[-1]
    floor = inner_floor if inner_floor is not None else wall * 2
    inner = [(max(r - wall, 0.002), z) for r, z in reversed(outer[1:-1]) if z > floor + wall]
    inner.append((max(inner[-1][0] - wall, 0.002), floor))
    inner.append((0.0, floor))
    lip = [(rim_r - wall * 0.5, rim_z + wall * 0.3), (rim_r - wall, rim_z)]
    prof2 = outer + lip + inner
    n_out = len(outer)

    band = _LOBES.get(style)
    nl = lobes if lobes is not None else (band[2] if band else 0)
    ld = lobe_depth if lobe_depth is not None else (band[3] if band else 0.0)
    z0, z1 = ((band[0], band[1]) if band else (0.0, 1.0))
    z0, z1 = z0 * s, z1 * s
    segs = segs or (max(48, nl * 12) if nl else 48)

    def lobe(theta, z, outer_side):
        if not nl or not outer_side or z <= z0 or z >= z1:
            return 1.0
        env = math.sin(math.pi * (z - z0) / (z1 - z0)) ** 0.7
        f = abs(math.cos(nl * theta / 2)) ** 0.45            # rounded lobes, crisp grooves
        return 1.0 - ld * env * (1 - f)

    bm = mb.bm
    rings = []
    for i, (r, z) in enumerate(prof2):
        if r < 1e-6:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            ring = []
            for k in range(segs):
                th = TAU * k / segs
                rr = r * lobe(th, z, i < n_out)
                ring.append(bm.verts.new((rr * math.cos(th), rr * math.sin(th), z)))
            rings.append(ring)
    mi = _mb_mat(mb, m)
    mu = _mb_mat(mb, upper_m) if upper_m else mi
    split = _SPLIT.get(style, 99) * s
    for ri, (a, b) in enumerate(zip(rings, rings[1:])):
        if len(a) == 1 and len(b) == 1:
            continue
        outer_face = ri < n_out
        for k in range(segs):
            k1 = (k + 1) % segs
            if len(a) == 1:
                f = bm.faces.new((a[0], b[k1], b[k]))
            elif len(b) == 1:
                f = bm.faces.new((a[k], a[k1], b[0]))
            else:
                f = bm.faces.new((a[k], a[k1], b[k1], b[k]))
            zc = f.calc_center_median().z
            f.material_index = mu if (zc > split and outer_face) else mi
    # inner faces stay the base material
    rim_inner = rim_r - wall

    zs = [z for _, z in outer]
    rs = [r for r, _ in outer]

    def r_at(z):
        if z <= zs[0]:
            return rs[0]
        for (za, ra), (zb, rb) in zip(zip(zs, rs), zip(zs[1:], rs[1:])):
            if za <= z <= zb:
                return ra + (rb - ra) * (z - za) / max(zb - za, 1e-9)
        return 0.0

    return rim_inner, rim_z, r_at


def vase_ceramic(style="stacked", height=None, material="ceramic_white", lobes=None, lobe_depth=None,
                 glaze="streaked"):
    """Matte white ceramic vase. style: stacked (default, the two-piece shelf vase from the video),
    pedestal, bulb, bud, bowl, cylinder. height default: 0.23 for stacked, else 0.16.
    lobes/lobe_depth: vertical lobes on the bowl band (stacked: 9 / 0.07); any style accepts lobes>0
    (band = whole body). glaze: 'streaked' puts soft grey drips on the upper bowl (stacked only), 'matte' none."""
    if height is None:
        height = 0.23 if style == "stacked" else 0.16
    root = _root("vase_ceramic")
    m = MB()
    up = "prop_ceramic_streak" if (glaze == "streaked" and style in _SPLIT) else None
    _vessel(m, style, height, 0.006, material, lobes=lobes, lobe_depth=lobe_depth, upper_m=up)
    m.finish("vase", root, bevel=0.0, recalc=False)
    return root


# ----------------------------------------------------------------------------------------------------------
# plants
# ----------------------------------------------------------------------------------------------------------
class _Plant:
    """Accumulates leaf/stem geometry into one bmesh with per-face colour-variation attributes."""

    def __init__(self, mb):
        self.bm = mb.bm
        self.lr = self.bm.faces.layers.float.new("leaf_rand")
        self.lt = self.bm.faces.layers.float.new("leaf_t")
        self.lk = self.bm.faces.layers.float.new("leaf_kind")

    def _f(self, verts, r, t, k):
        f = self.bm.faces.new(verts)
        f[self.lr] = r
        f[self.lt] = t
        f[self.lk] = k
        return f

    def tube(self, pts, side, r0, r1, rand, kind):
        bm = self.bm
        sec = [(1.0, 0.0), (-0.5, 0.87), (-0.5, -0.87)]
        fr = _frames(pts, side)
        n = len(pts) - 1
        rings = []
        for i, (p, (t, b, nn)) in enumerate(zip(pts, fr)):
            rr = r0 + (r1 - r0) * i / max(n, 1)
            rings.append([bm.verts.new(p + b * (u * rr) + nn * (v * rr)) for u, v in sec])
        for i, (a, c) in enumerate(zip(rings, rings[1:])):
            for j in range(3):
                self._f((a[j], a[(j + 1) % 3], c[(j + 1) % 3], c[j]), rand, i / max(n, 1), kind)

    def leaf(self, p, dv, nrm, length, width, rand, t, kind, curl=0.15, fold=0.25, crenate=0.12,
             auricle=0.0, detail=2, shape="lance"):
        """One leaflet. p: attachment, dv: direction (unit), nrm: upper-side normal. Midrib droops by
        `curl`, edges fold by `fold` (fraction of half width, negative = edges down)."""
        bm = self.bm
        nrm = (nrm - dv * nrm.dot(dv)).normalized()
        perp = nrm.cross(dv).normalized()
        S = {0: (0.0, 0.3, 0.7, 1.0), 1: (0.0, 0.25, 0.55, 0.8, 1.0),
             2: (0.0, 0.12, 0.3, 0.5, 0.7, 0.86, 1.0)}[detail]
        mids, L, R = [], [], []
        for i, s in enumerate(S):
            mp = p + dv * (length * s) - nrm * (curl * length * s * s)
            mids.append(bm.verts.new(mp))
            if 0 < i < len(S) - 1:
                if shape == "lance":     # narrow pinna: quick rise, long taper to a blunt tip
                    hw = (min(s / 0.15, 1.0) ** 0.5) * (1 - max(0.0, (s - 0.15) / 0.85) ** 2.2)
                else:                    # ovate leaf: widest at ~40 %, pointed tip
                    hw = math.sin(math.pi * s ** 0.85) ** 0.8
                hw *= width * 0.5
                cr = 1 + crenate * (1 if i % 2 else -1)
                lift = nrm * (fold * hw)
                au = 1 + auricle * math.exp(-((s - 0.12) / 0.08) ** 2)
                L.append(bm.verts.new(mp + perp * (hw * cr * au) + lift))
                R.append(bm.verts.new(mp - perp * (hw * cr) + lift))
        n = len(S)
        # base and tip triangles, quads between
        self._f((mids[0], mids[1], L[0]), rand, t, kind)
        self._f((mids[0], R[0], mids[1]), rand, t, kind)
        for i in range(1, n - 2):
            self._f((mids[i], mids[i + 1], L[i], L[i - 1]), rand, t, kind)
            self._f((mids[i], R[i - 1], R[i], mids[i + 1]), rand, t, kind)
        self._f((mids[n - 2], mids[n - 1], L[-1]), rand, t, kind)
        self._f((mids[n - 2], R[-1], mids[n - 1]), rand, t, kind)


def _push_out(p, r_at, top_z, margin=0.006):
    """Keep plant points outside the pot: below the rim, push radially to the outer wall + margin."""
    if p.z >= top_z:
        return p
    rr = math.hypot(p.x, p.y)
    if p.z > top_z - 0.03 and rr < r_at(top_z) - 0.008:     # still inside the vessel mouth
        return p
    lim = r_at(max(p.z, 0.0)) + margin
    if rr < lim:
        if rr < 1e-6:
            return Vector((lim, 0, p.z))
        k = lim / rr
        return Vector((p.x * k, p.y * k, p.z))
    return p


def _frond(pl, rng, a, sr, base_z, L, e0, bend, droop, twist, r_at, rim_z, rand, detail, pinna_scale=1.0,
           density=1.0):
    """One fern frond: tapered rachis + alternate lance pinnae (Boston-fern style)."""
    N = 24
    side_curve = rng.uniform(-0.35, 0.35)
    pts = [Vector((math.cos(a) * sr, math.sin(a) * sr, base_z))]
    for k in range(1, N + 1):
        t = k / N
        e = e0 - bend * droop * t ** 1.5
        if t < 0.14:                          # rise out of the pot before arching over the rim
            e = max(e, math.radians(80) * (1 - t / 0.14) + e * (t / 0.14))
        aa = a + side_curve * t
        dv = Vector((math.cos(aa) * math.cos(e), math.sin(aa) * math.cos(e), math.sin(e)))
        pts.append(_push_out(pts[-1] + dv * (L / N), r_at, rim_z))
    side = Vector((-math.sin(a), math.cos(a), 0))
    pl.tube(pts, side, 0.0013, 0.0003, rand, 0)
    frames = _frames(pts, side)
    pmax = min(0.036, L * rng.uniform(0.105, 0.13)) * pinna_scale
    spacing = pmax * 0.24 / density
    npair = max(10, int(L * 0.86 / spacing))
    for q in range(npair):
        for sgn in (-1, 1):
            t = 0.12 + 0.86 * (q + (0.5 if sgn > 0 else 0.0)) / npair
            if t > 0.985:
                continue
            fi = t * N
            k0 = int(fi); k1 = min(k0 + 1, N); fr = fi - k0
            p = pts[k0].lerp(pts[k1], fr)
            T, B, Nn = frames[k0]
            tw = twist * t
            B = B * math.cos(tw) + Nn * math.sin(tw)
            Nn = T.cross(B)
            if Nn.z < 0:
                Nn = -Nn
            shape = min(1.0, (t - 0.08) / 0.25) ** 0.7 * (1 - t ** 2.6)
            Lp = pmax * max(shape, 0.14) * rng.uniform(0.85, 1.1)
            phi = math.radians(rng.uniform(18, 34) + 20 * t)       # pinnae sweep toward the tip near the end
            dv = (B * (sgn * math.cos(phi)) + T * math.sin(phi) - Nn * rng.uniform(0.12, 0.35)).normalized()
            pl.leaf(p, dv, Nn, Lp, Lp * rng.uniform(0.2, 0.26), rand, t, 0,
                    curl=rng.uniform(0.08, 0.25), fold=-0.3, crenate=0.13, auricle=0.35, detail=detail)


def _sprig(pl, rng, a, sr, base_z, L, e0, bend, r_at, rim_z, rand, detail):
    """Broad-leaf filler stem (the lighter rounded leaves mixed into the top-shelf arrangement)."""
    N = 12
    pts = [Vector((math.cos(a) * sr, math.sin(a) * sr, base_z))]
    for k in range(1, N + 1):
        t = k / N
        e = e0 - bend * t ** 1.3
        if t < 0.15:
            e = max(e, math.radians(80) * (1 - t / 0.15) + e * (t / 0.15))
        dv = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
        pts.append(_push_out(pts[-1] + dv * (L / N), r_at, rim_z))
    side = Vector((-math.sin(a), math.cos(a), 0))
    pl.tube(pts, side, 0.0016, 0.0007, rand, 1)
    frames = _frames(pts, side)
    nleaf = rng.randint(6, 10)
    for q in range(nleaf):
        t = 0.3 + 0.7 * q / max(nleaf - 1, 1)
        k0 = min(int(t * N), N - 1)
        p = pts[k0].lerp(pts[k0 + 1], t * N - k0)
        T, B, Nn = frames[k0]
        sgn = 1 if q % 2 else -1
        rot = rng.uniform(-0.6, 0.6)
        side_v = B * math.cos(rot) + Nn * math.sin(rot)
        dv = (side_v * sgn + T * 0.8 + Vector((0, 0, 0.3))).normalized()
        up = Vector((0, 0, 1))
        Ll = rng.uniform(0.028, 0.046) * (1.1 - 0.4 * t)
        if q == nleaf - 1:
            dv = T
        pl.leaf(p, dv, up, Ll, Ll * rng.uniform(0.48, 0.6), rand, t, 1, curl=rng.uniform(0.05, 0.2),
                fold=0.18, crenate=0.0, detail=detail, shape="ovate")


def _trailer(pl, rng, a, rim_r, rim_z, r_at, length, rand, detail):
    """Hanging strand over the rim (grey-green runners seen spilling from both shelf vases)."""
    out = Vector((math.cos(a), math.sin(a), 0))
    p0 = Vector((math.cos(a) * rim_r * 0.85, math.sin(a) * rim_r * 0.85, rim_z - 0.004))
    bulge = max(r_at(z) for z in [rim_z * f for f in (0.6, 0.7, 0.8, 0.9)]) - rim_r
    swing = Vector((-math.sin(a), math.cos(a), 0)) * rng.uniform(-0.02, 0.02)
    ctrl = [p0, p0 + out * 0.012 + Vector((0, 0, 0.012)), p0 + out * (0.022 + bulge * 0.6),
            p0 + out * (0.016 + bulge) + Vector((0, 0, -length * 0.35)) + swing * 0.4,
            p0 + out * (0.014 + bulge) + Vector((0, 0, -length * 0.7)) + swing,
            p0 + out * (0.02 + bulge) + Vector((0, 0, -length)) + swing * 1.3]
    pts = [_push_out(p, r_at, rim_z, 0.005) for p in catmull(ctrl, seg=6)]
    side = Vector((-math.sin(a), math.cos(a), 0))
    pl.tube(pts, side, 0.0009, 0.0005, rand, 2)
    fr = _frames(pts, side)
    acc = 0.0
    nxt = 0.006
    for i in range(1, len(pts)):
        acc += (pts[i] - pts[i - 1]).length
        if acc < nxt:
            continue
        nxt = acc + rng.uniform(0.006, 0.010)
        T, B, Nn = fr[i]
        sgn = 1 if (i % 2) else -1
        dv = (B * sgn + T * 0.6 + out * 0.6).normalized()
        Ll = rng.uniform(0.008, 0.014)
        pl.leaf(pts[i], dv, out, Ll, Ll * 0.45, rand, acc / length, 2, curl=0.2, fold=0.2, crenate=0.0,
                detail=0, shape="ovate")


def potted_fern(pot="stacked", pot_height=None, fronds=84, frond_len=(0.15, 0.27), droop=1.0, seed=11,
                pot_material="ceramic_white", habit="boston", trailers=8, broadleaf=None, leaf_detail=2,
                glaze="streaked"):
    """Fern in a white ceramic vase (both floating shelves, video_0.5 / frames 0.75-1.3 s).

    habit: 'boston'  - arching Boston fern, outer fronds droop over the pot (lower shelf)
           'upright' - taller, more vertical fronds mixed with light broad-leaf sprigs (top shelf)
    fronds: frond count (default 84, ~35 alternate pinna pairs each); seed: per-instance variation of
    everything (angles, lengths, curl, colours); trailers: hanging grey-green strands over the rim;
    broadleaf: number of broad-leaf sprigs (default 0 boston / 7 upright); leaf_detail 0..2 (2 = 7-point
    crenate pinnae, ~110k tris at defaults; 1 ~ 75k). Pot styles as vase_ceramic (default 'stacked')."""
    if pot_height is None:
        pot_height = 0.23 if pot == "stacked" else 0.19
    if broadleaf is None:
        broadleaf = 7 if habit == "upright" else 0
    root = _root("potted_fern")
    rng = random.Random(seed)
    pm = MB()
    up = "prop_ceramic_streak" if (glaze == "streaked" and pot in _SPLIT) else None
    in_r, rim_z, r_at = _vessel(pm, pot, pot_height, 0.006, pot_material, upper_m=up)
    pm.finish("fern.pot", root, bevel=0.0, recalc=False)
    soil = MB()
    soil.cyl(in_r * 0.98, 0.004, (0, 0, rim_z - 0.012), "prop_soil", segs=32)
    soil.finish("fern.soil", root, smooth=False)

    lf = MB()
    lf.mats = [mat("prop_fern_leaf")]
    pl = _Plant(lf)
    base_z = rim_z - 0.01
    for i in range(fronds):
        a = TAU * i / fronds + rng.uniform(-0.35, 0.35)
        rand = rng.random()
        inner = rng.random()
        if habit == "upright":
            e0 = math.radians(rng.uniform(62, 88) if inner < 0.7 else rng.uniform(35, 60))
            bend = math.radians(rng.uniform(25, 70) if inner < 0.7 else rng.uniform(70, 130))
            L = rng.uniform(*frond_len) * (1.4 if inner < 0.7 else 1.0)
        else:
            e0 = math.radians(rng.uniform(52, 85) if inner < 0.45 else rng.uniform(18, 50))
            bend = math.radians(rng.uniform(60, 110) if inner < 0.45 else rng.uniform(100, 185))
            L = rng.uniform(*frond_len) * (0.75 if inner < 0.2 else 1.0)
        sr = in_r * rng.uniform(0.05, 0.75)
        _frond(pl, rng, a, sr, base_z, L, e0, bend, droop, rng.uniform(-0.5, 0.5), r_at, rim_z, rand,
               leaf_detail)
    for i in range(broadleaf):
        a = rng.uniform(0, TAU)
        _sprig(pl, rng, a, in_r * rng.uniform(0.0, 0.6), base_z, rng.uniform(0.13, 0.24),
               math.radians(rng.uniform(55, 85)), math.radians(rng.uniform(15, 55)), r_at, rim_z,
               rng.random(), leaf_detail)
    for i in range(trailers):
        a = TAU * (i + rng.uniform(-0.3, 0.3)) / max(trailers, 1) + seed
        tl = (0.12, 0.24) if habit == "upright" else (0.10, 0.22)
        _trailer(pl, rng, a, in_r, rim_z, r_at, min(rng.uniform(*tl) * (pot_height / 0.23), rim_z * 0.9), rng.random(),
                 leaf_detail)
    lf.finish("fern.fronds", root, recalc=False)
    return root


# ----------------------------------------------------------------------------------------------------------
# stones, books, art
# ----------------------------------------------------------------------------------------------------------
def stacked_stones_decor(count=5, base=0.052, seed=3, material="prop_stone_white", taper=0.11, thickness=0.29,
                         jitter=0.004):
    """Stacked white pebble sculpture (top shelf right, frame 1.3 s): `count` flattened, slightly irregular
    discs, largest at the bottom. base: bottom radius; thickness: half-height / radius; taper: radius loss
    per stone; jitter: lateral offset (m). ~0.10 m wide, ~0.09 m tall at defaults."""
    root = _root("stacked_stones_decor")
    rng = random.Random(seed)
    m = MB()
    mi = _mb_mat(m, material)
    z = 0.0
    off = Vector((0, 0))
    for k in range(count):
        r = base * (1 - taper * k) * rng.uniform(0.94, 1.06)
        ry = r * rng.uniform(0.82, 0.95)
        hz = r * thickness * rng.uniform(0.85, 1.15)
        res = bmesh.ops.create_uvsphere(m.bm, u_segments=40, v_segments=20, radius=1.0)
        vs = res["verts"]
        ns = Vector((rng.uniform(0, 100), rng.uniform(0, 100), rng.uniform(0, 100)))
        tilt = Matrix.Rotation(rng.uniform(-0.06, 0.06), 3, "X") @ Matrix.Rotation(rng.uniform(-0.06, 0.06), 3, "Y")
        rotz = Matrix.Rotation(rng.uniform(0, TAU), 3, "Z")
        off = off + Vector((rng.uniform(-jitter, jitter), rng.uniform(-jitter, jitter)))
        for v in vs:
            x, y, zz = v.co
            # flatten the poles into soft contact faces (pebble, not a lens)
            zf = max(-1.0, min(1.0, zz * 1.22))
            d = 1 + 0.05 * noise.noise(Vector((x, y, zz)) * 1.3 + ns)
            co = Vector((x * r * d, y * ry * d, zf * hz))
            v.co = rotz @ (tilt @ co) + Vector((off.x, off.y, z + hz))
        for f in {f for v in vs for f in v.link_faces}:
            f.material_index = mi
        z += hz * 1.9
    zmin = min(v.co.z for v in m.bm.verts)
    bmesh.ops.translate(m.bm, vec=(0, 0, -zmin), verts=m.bm.verts)
    z -= zmin
    m.finish("stones", root, recalc=True)
    root["height"] = z
    return root


def book_stack(count=4, seed=7, covers=("prop_book_cloth_white", "prop_book_cloth_cream", "prop_book_cloth_white",
                                        "prop_book_cloth_grey"), size=(0.27, 0.19), titles=True):
    """Stack of hardbacks lying flat (lower shelf, frame 0.75 s): boards overhang the page block by 3 mm,
    rounded spine facing front (-Y) with dark title strokes, fine page lines, each book slightly rotated.
    size: mean (width, depth) in m; books vary +-8 %. covers: material names cycled bottom->top (any
    prop_book_cover_* / prop_book_cloth_* / SPEC name)."""
    root = _root("book_stack")
    rng = random.Random(seed)
    m = MB()
    z = 0.0
    for k in range(count):
        w = size[0] * rng.uniform(0.92, 1.08)
        d = size[1] * rng.uniform(0.92, 1.06)
        th = rng.uniform(0.016, 0.030)
        bt = 0.0025                     # board thickness
        oh = 0.003                      # board overhang
        sp = min(th * 0.35, 0.007)      # spine bulge depth
        cv = mat(covers[k % len(covers)])
        pages, ink = mat("prop_book_pages_v2"), mat("prop_ink_dark")
        y0 = -d / 2
        vs = []
        # boards (start at the spine hinge)
        vs += m.box2(-w / 2, w / 2, y0 + sp * 0.5, d / 2, z, z + bt, cv)
        vs += m.box2(-w / 2, w / 2, y0 + sp * 0.5, d / 2, z + th - bt, z + th, cv)
        # rounded spine: crescent section swept along X
        arc_o, arc_i = [], []
        for j in range(9):
            ang = -math.pi / 2 + math.pi * j / 8
            arc_o.append((-sp * math.cos(ang), (th / 2) * math.sin(ang)))
            arc_i.append((-(sp - bt) * math.cos(ang) + 0.0002, (th / 2 - bt) * math.sin(ang)))
        sec = arc_o + list(reversed(arc_i))
        path = [Vector((-w / 2, y0 + sp * 0.5, z + th / 2)), Vector((w / 2, y0 + sp * 0.5, z + th / 2))]
        vs += m.sweep(path, sec, cv, side=(0, 1, 0))
        # page block, slightly concave fore-edge is skipped (box)
        vs += m.box2(-w / 2 + oh, w / 2 - oh, y0 + sp * 0.5, d / 2 - oh, z + bt, z + th - bt, pages)
        if titles:
            ys = y0 + sp * 0.5 - sp - 0.0003
            tx = rng.uniform(-0.3, -0.1) * w
            tl = rng.uniform(0.25, 0.4) * w
            vs += m.box2(tx - tl / 2, tx + tl / 2, ys, ys + 0.0012, z + th * 0.44, z + th * 0.56, ink)
            vs += m.box2(w * 0.3, w * 0.38, ys, ys + 0.0012, z + th * 0.42, z + th * 0.58, ink)
        rot = Matrix.Rotation(rng.uniform(-0.06, 0.06), 4, "Z")
        mv = Matrix.Translation((rng.uniform(-0.006, 0.006), rng.uniform(-0.005, 0.005), 0))
        bmesh.ops.transform(m.bm, matrix=mv @ rot, verts=list(set(vs)))
        z += th
    m.finish("books", root, bevel=0.0006, bseg=1, angle=50)
    return root


def _baymap_mask(u, v, seed):
    """0..1 land mask for the carved bay-map art: a meandering vertical water channel opening to a
    wide bay at the lower left, broken by noise headlands (matches the top-shelf piece)."""
    o = Vector((seed * 13.1, seed * 7.7, seed * 3.3))
    c = 0.40 + 0.13 * math.sin(v * 5.0 + seed) + 0.08 * noise.noise(Vector((0.3, v * 2.5, 0)) + o)
    width = 0.10 + 0.14 * max(0.0, 0.5 - v) * 2 + 0.03 * noise.noise(Vector((v * 4, 1.7, 0)) + o)
    ch = math.exp(-((u - c) / width) ** 2)
    bay = math.exp(-(((u - 0.15) / 0.28) ** 2 + ((v - 0.12) / 0.22) ** 2))
    n = noise.fractal(Vector((u * 3.2, v * 3.2, 0.5)) + o, 0.6, 2.1, 5) * 0.55
    water = ch * 1.1 + bay * 0.9 + n
    return 1.0 - max(0.0, min(1.0, (water - 0.30) / 0.16))


def small_framed_art(w=0.22, h=0.34, frame_w=0.014, depth=0.022, lean_deg=8.0, art="baymap", relief=0.0025,
                     seed=1, grid=0.003):
    """Small black-framed art leaning back against the wall on the top shelf (video_0.5): a carved-wood
    bay map, tan fibrous raised land over charcoal water. Origin bottom-centre; frame back touches y=+depth.
    art: 'baymap' (v2, real relief of `relief` m on a `grid` m mesh, seeded coastline) or any material name
    (flat plane, e.g. 'prop_art_map' for the v1 look)."""
    root = _root("small_framed_art")
    piv = bpy.data.objects.new("small_art.pivot", None)
    piv.empty_display_size = 0.03
    _link(piv, root)
    piv.rotation_euler = (-math.radians(lean_deg), 0, 0)
    piv.location = (0, depth, 0)
    fr = MB()
    _mitre_frame(fr, w, h, frame_w, -depth, 0, 0, "metal_black")
    fr.box2(-w / 2 + frame_w, w / 2 - frame_w, -depth * 0.35, -depth * 0.2, frame_w, h - frame_w, "metal_black")
    fr.finish("small_art.frame", piv, bevel=0.0012, bseg=2)
    x0, x1, z0, z1 = -w / 2 + frame_w, w / 2 - frame_w, frame_w, h - frame_w
    ya = -depth * 0.36
    if art != "baymap":
        a = MB()
        a.quad([(x0, ya, z0), (x1, ya, z0), (x1, ya, z1), (x0, ya, z1)], art)
        a.finish("small_art.art", piv, smooth=False, uv="fit_xz", recalc=False)
        return root
    a = MB()
    a.mats = [mat("prop_art_baymap")]
    bm = a.bm
    nu = max(8, int((x1 - x0) / grid))
    nv = max(8, int((z1 - z0) / grid))
    land_l = bm.verts.layers.float.new("land")
    rows = []
    for j in range(nv + 1):
        v = j / nv
        row = []
        for i in range(nu + 1):
            u = i / nu
            lm = _baymap_mask(u, v, seed)
            edge = 0.0 if (i in (0, nu) or j in (0, nv)) else 1.0
            hgt = relief * (lm ** 1.5) * edge
            vv = bm.verts.new((x0 + (x1 - x0) * u, ya - hgt, z0 + (z1 - z0) * v))
            vv[land_l] = lm
            row.append(vv)
        rows.append(row)
    for j in range(nv):
        for i in range(nu):
            bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
    # light smoothing of the carved edge so relief reads as chiselled, not stair-stepped
    bmesh.ops.smooth_vert(bm, verts=[v for r in rows[1:-1] for v in r[1:-1]], factor=0.5, use_axis_y=True)
    a.finish("small_art.art", piv, smooth=True, uv="fit_xz", recalc=False)
    return root


# ----------------------------------------------------------------------------------------------------------
# registration with assets.py
# ----------------------------------------------------------------------------------------------------------
BUILDERS = {
    "potted_fern": potted_fern,
    "vase_ceramic": vase_ceramic,
    "stacked_stones_decor": stacked_stones_decor,
    "book_stack": book_stack,
    "small_framed_art": small_framed_art,
}
INFO = {
    "potted_fern": ("Fern in a white two-piece ceramic vase: dense arching fronds with alternate crenate pinnae, "
                    "per-frond colour variation, hanging strands; habit boston|upright, seed varies instances",
                    ["plant", "fern", "decor"]),
    "vase_ceramic": ("Matte white ceramic vase; default 'stacked' lobed bowl on a waisted pedestal with grey drips",
                     ["decor", "vase", "ceramic"]),
    "stacked_stones_decor": ("Stack of five flattened white pebbles", ["decor", "sculpture", "stone"]),
    "book_stack": ("Stack of cloth hardbacks with rounded spines and page lines", ["decor", "books"]),
    "small_framed_art": ("Small black frame leaning on a shelf: carved-wood bay map with real relief",
                         ["decor", "art", "frame"]),
}


def install():
    """Route assets.build(...) for the five decor names through the v2 builders (and drop cached v1 prototypes)."""
    A.BUILDERS.update(BUILDERS)
    A.INFO.update(INFO)
    A._VASES["stacked"] = VASES["stacked"]
    for key in [k for k in A._CACHE if k[0] in BUILDERS]:
        del A._CACHE[key]
    return A
