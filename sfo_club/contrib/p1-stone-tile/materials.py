"""SFO Club material library — procedural, scale-correct (meters), UV-free.

Usage (any scene):
    import sys; sys.path.insert(0, "/home/claude/sfo_club/lib")
    import materials as M
    mat = M.get("stone_tile_sculpted")      # creates once, reuses datablock by name
    M.build_all()                             # every material in NAMES

Mapping convention
------------------
Everything is driven by *object-space* coordinates (Texture Coordinate > Object), so apply
scale on objects (real meters) and the materials need no UVs. Tiled/planar materials use the
shared node group ``SFO_BoxCoords`` which picks a planar projection from the dominant
object-space normal:
    wall facing ±X  -> (u, v, w) = (y, z, x)
    wall facing ±Y  -> (u, v, w) = (x, z, y)
    floor/ceiling   -> (u, v, w) = (x, y, z)
so "u" is horizontal along a wall, "v" is up (z) on walls.
Wood grain runs along **u** (horizontal) except wood_slat_oak (grain along v = vertical).
print_tree_ring uses Generated coords (0..1 square over the object's bounding box) so a frame
asset can put it on any plane.

Tweakable parameters: each material exposes clearly named nodes. Value / RGB nodes are named
``param:<name>`` (also used as label); the stone tile and wood use node-group inputs.
See README_materials.md.
"""
import math
import bpy

NAMES = [
    "stone_tile_sculpted", "wood_slat_oak", "wood_lattice_teak", "wood_desk_walnut",
    "wood_cabinet_oak", "lvp_floor_oak", "carpet_grey", "carpet_edge_black", "quartz_white",
    "acoustic_ceiling", "drywall_white", "metal_black", "metal_chrome", "leather_black",
    "glass_clear", "glass_frosted", "moss_preserved", "print_tree_ring", "ceramic_white",
    "plastic_white", "plastic_black", "fabric_black", "plant_leaf", "led_warm_emission",
]

DESCRIPTIONS = {
    "stone_tile_sculpted": "Greyish carved-limestone 3D wall tile v2 (~11.5x4.8 cm strips in stacked columns; each tile carved with a whole-tile arc scoop or steep straight facet; pores, fossil specks, grey mottling). Bump by default; stone_tile_true_displacement(obj) for real relief.",
    "wood_slat_oak": "Honey oak acoustic slat; grain vertical; per-slat tone variation. param:stripe_mask=1 turns it into a material-only slat panel on black felt.",
    "wood_lattice_teak": "Orange-brown satin teak veneer (triangle lattice members).",
    "wood_desk_walnut": "Medium-brown satin desk veneer with fine straight grain.",
    "wood_cabinet_oak": "Warm honey/cherry oak cabinet veneer for credenza.",
    "lvp_floor_oak": "Wood-look vinyl plank floor, 18 cm x 1.22 m staggered planks, warm mid-brown, low sheen.",
    "carpet_grey": "Grey cloudy-mottled loop-pile carpet tile, rough with sheen.",
    "carpet_edge_black": "Black rubber carpet transition strip.",
    "quartz_white": "Polished white quartz with thin grey veins.",
    "acoustic_ceiling": "White acoustic ceiling tile, fine speckle, 2x2 ft grid seams.",
    "drywall_white": "Matte white painted drywall with faint orange-peel.",
    "metal_black": "Black powder-coated metal.",
    "metal_chrome": "Polished chrome / bright aluminium.",
    "leather_black": "Black leather/vinyl with fine grain.",
    "glass_clear": "Clear architectural float glass (slight green tint).",
    "glass_frosted": "Acid-etched frosted glass.",
    "moss_preserved": "Preserved reindeer moss, deep green, very bumpy (height also on displacement).",
    "print_tree_ring": "Black-ink tree-ring stamp print with radial cracks on white paper (Generated 0..1 square).",
    "ceramic_white": "Matte white ceramic glaze.",
    "plastic_white": "White plastic (outlet plates, detectors).",
    "plastic_black": "Black plastic (casters, electronics).",
    "fabric_black": "Black nylon fabric with weave.",
    "plant_leaf": "Fern-leaf green, thin translucent.",
    "led_warm_emission": "Warm 2700 K LED strip emission (param:strength).",
}

TAGS = {
    "stone_tile_sculpted": ["stone", "tile", "wall", "3d", "limestone", "sfo"],
    "wood_slat_oak": ["wood", "oak", "slat", "acoustic", "wall"],
    "wood_lattice_teak": ["wood", "teak", "veneer"],
    "wood_desk_walnut": ["wood", "walnut", "veneer", "furniture"],
    "wood_cabinet_oak": ["wood", "oak", "veneer", "cabinet"],
    "lvp_floor_oak": ["floor", "vinyl", "wood", "plank"],
    "carpet_grey": ["floor", "carpet", "textile"],
    "carpet_edge_black": ["floor", "rubber", "trim"],
    "quartz_white": ["stone", "quartz", "counter"],
    "acoustic_ceiling": ["ceiling", "acoustic"],
    "drywall_white": ["paint", "wall", "ceiling"],
    "metal_black": ["metal", "powdercoat"],
    "metal_chrome": ["metal", "chrome"],
    "leather_black": ["leather", "upholstery"],
    "glass_clear": ["glass"],
    "glass_frosted": ["glass", "frosted"],
    "moss_preserved": ["moss", "plant", "green wall"],
    "print_tree_ring": ["art", "print", "paper"],
    "ceramic_white": ["ceramic", "decor"],
    "plastic_white": ["plastic"],
    "plastic_black": ["plastic"],
    "fabric_black": ["fabric", "textile"],
    "plant_leaf": ["plant", "foliage"],
    "led_warm_emission": ["light", "emission", "led"],
}


# --------------------------------------------------------------------------- helpers
def srgb(hexstr, a=1.0):
    hexstr = hexstr.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(hexstr[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, a)


class T:
    """Tiny node-building DSL. Inputs may be constants or sockets."""

    def __init__(self, nt):
        self.nt = nt
        self.n = 0

    def node(self, typ, **props):
        nd = self.nt.nodes.new(typ)
        for k, v in props.items():
            setattr(nd, k, v)
        self.n += 1
        nd.location = ((self.n % 12) * 220 - 2000, -(self.n // 12) * 260)
        return nd

    def link(self, a, b):
        self.nt.links.new(a, b)

    def set(self, sock, val):
        if isinstance(val, bpy.types.NodeSocket):
            self.link(val, sock)
        elif val is not None:
            try:
                sock.default_value = val
            except (ValueError, TypeError):
                sock.default_value = val[:len(sock.default_value)]

    # math -----------------------------------------------------------------
    def math(self, op, a, b=None, c=None, clamp=False):
        nd = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        self.set(nd.inputs[0], a)
        if b is not None:
            self.set(nd.inputs[1], b)
        if c is not None:
            self.set(nd.inputs[2], c)
        return nd.outputs[0]

    def add(self, a, b): return self.math("ADD", a, b)
    def sub(self, a, b): return self.math("SUBTRACT", a, b)
    def mul(self, a, b): return self.math("MULTIPLY", a, b)
    def div(self, a, b): return self.math("DIVIDE", a, b)
    def mad(self, a, b, c): return self.math("MULTIPLY_ADD", a, b, c)
    def mn(self, a, b): return self.math("MINIMUM", a, b)
    def mx(self, a, b): return self.math("MAXIMUM", a, b)
    def floor(self, a): return self.math("FLOOR", a)
    def fract(self, a): return self.math("FRACT", a)
    def absv(self, a): return self.math("ABSOLUTE", a)
    def clamp01(self, a): return self.math("ADD", a, 0.0, clamp=True)
    def powr(self, a, b): return self.math("POWER", a, b)

    def lerp(self, a, b, t):  # a + (b-a)*t
        return self.mad(self.sub(b, a), t, a)

    def smooth(self, x, lo, hi):
        nd = self.node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP", clamp=True)
        self.set(nd.inputs[0], x); self.set(nd.inputs[1], lo); self.set(nd.inputs[2], hi)
        nd.inputs[3].default_value = 0.0; nd.inputs[4].default_value = 1.0
        return nd.outputs[0]

    def remap(self, x, a, b, c, d, clamp=True):
        nd = self.node("ShaderNodeMapRange", clamp=clamp)
        for i, v in enumerate((x, a, b, c, d)):
            self.set(nd.inputs[i], v)
        return nd.outputs[0]

    # vectors ----------------------------------------------------------------
    def comb(self, x, y, z=0.0):
        nd = self.node("ShaderNodeCombineXYZ")
        self.set(nd.inputs[0], x); self.set(nd.inputs[1], y); self.set(nd.inputs[2], z)
        return nd.outputs[0]

    def sep(self, v):
        nd = self.node("ShaderNodeSeparateXYZ")
        self.set(nd.inputs[0], v)
        return nd.outputs[0], nd.outputs[1], nd.outputs[2]

    def vmath(self, op, a, b=None, scale=None):
        nd = self.node("ShaderNodeVectorMath", operation=op)
        self.set(nd.inputs[0], a)
        if b is not None:
            self.set(nd.inputs[1], b)
        if scale is not None:
            self.set(nd.inputs[3], scale)
        return nd.outputs[1] if op in ("LENGTH", "DOT_PRODUCT", "DISTANCE") else nd.outputs[0]

    # textures ---------------------------------------------------------------
    def noise(self, vec, scale=5.0, detail=2.0, rough=0.5, lac=2.0, dist=0.0, w=None,
              ntype="FBM", normalize=True):
        nd = self.node("ShaderNodeTexNoise", noise_type=ntype, normalize=normalize)
        if w is not None:
            nd.noise_dimensions = "4D"
            self.set(nd.inputs["W"], w)
        self.set(nd.inputs["Vector"], vec)
        for k, v in (("Scale", scale), ("Detail", detail), ("Roughness", rough),
                     ("Lacunarity", lac), ("Distortion", dist)):
            self.set(nd.inputs[k], v)
        return nd.outputs["Factor"], nd.outputs["Color"]

    def voronoi(self, vec, scale=5.0, feature="F1", rand=1.0, w=None, metric="EUCLIDEAN"):
        nd = self.node("ShaderNodeTexVoronoi", feature=feature, distance=metric)
        if w is not None:
            nd.voronoi_dimensions = "4D"
            self.set(nd.inputs["W"], w)
        self.set(nd.inputs["Vector"], vec)
        self.set(nd.inputs["Scale"], scale)
        self.set(nd.inputs["Randomness"], rand)
        return nd

    def white(self, vec, w=None):
        nd = self.node("ShaderNodeTexWhiteNoise")
        if w is not None:
            nd.noise_dimensions = "4D"
            self.set(nd.inputs["W"], w)
        self.set(nd.inputs["Vector"], vec)
        return nd.outputs["Value"], nd.outputs["Color"]

    def rand3(self, vec, w=None):
        """three independent randoms in 0..1"""
        _, col = self.white(vec, w)
        return self.sep(col)

    def mixc(self, t, a, b, blend="MIX"):
        nd = self.node("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        ins = {s.identifier: s for s in nd.inputs}
        self.set(ins["Factor_Float"], t)
        self.set(ins["A_Color"], a)
        self.set(ins["B_Color"], b)
        return {s.identifier: s for s in nd.outputs}["Result_Color"]

    def scalec(self, col, s):
        return self.vmath("SCALE", col, scale=s)

    def ramp(self, fac, stops):
        nd = self.node("ShaderNodeValToRGB")
        cr = nd.color_ramp
        while len(cr.elements) < len(stops):
            cr.elements.new(0.5)
        for el, (pos, col) in zip(cr.elements, stops):
            el.position = pos
            el.color = col if len(col) == 4 else (*col, 1.0)
        self.set(nd.inputs[0], fac)
        return nd.outputs[0]

    def value(self, name, v):
        nd = self.node("ShaderNodeValue")
        nd.name = nd.label = f"param:{name}"
        nd.outputs[0].default_value = v
        return nd.outputs[0]

    def rgb(self, name, c):
        nd = self.node("ShaderNodeRGB")
        nd.name = nd.label = f"param:{name}"
        nd.outputs[0].default_value = c
        return nd.outputs[0]

    def texco(self):
        if not hasattr(self, "_tc"):
            self._tc = self.node("ShaderNodeTexCoord")
        return self._tc

    def group(self, gname, **inputs):
        nd = self.node("ShaderNodeGroup")
        nd.node_tree = _groups()[gname]
        for k, v in inputs.items():
            self.set(nd.inputs[k.replace("_", " ")], v)
        return nd

    def box(self):
        return self.group("SFO_BoxCoords").outputs["UVW"]

    def bump(self, height, strength=1.0, distance=1.0, normal=None):
        nd = self.node("ShaderNodeBump")
        self.set(nd.inputs["Height"], height)
        self.set(nd.inputs["Strength"], strength)
        self.set(nd.inputs["Distance"], distance)
        if normal is not None:
            self.set(nd.inputs["Normal"], normal)
        return nd.outputs[0]


def _new_material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    t = T(nt)
    out = t.node("ShaderNodeOutputMaterial")
    out.location = (600, 0)
    bsdf = t.node("ShaderNodeBsdfPrincipled")
    bsdf.location = (300, 0)
    t.link(bsdf.outputs[0], out.inputs["Surface"])
    return m, t, bsdf, out


def P(bsdf, **kw):
    """Set principled inputs by python-friendly names (underscores -> spaces)."""
    for k, v in kw.items():
        name = k.replace("_", " ")
        sock = bsdf.inputs[name]
        if isinstance(v, bpy.types.NodeSocket):
            bsdf.id_data.links.new(v, sock)
        else:
            sock.default_value = v


# --------------------------------------------------------------------------- node groups
def _iface(g, name, io, typ, default=None, lo=None, hi=None):
    s = g.interface.new_socket(name, in_out=io, socket_type=typ)
    if default is not None:
        s.default_value = default
    if lo is not None:
        s.min_value = lo
    if hi is not None:
        s.max_value = hi
    return s


def _group_box():
    g = bpy.data.node_groups.new("SFO_BoxCoords", "ShaderNodeTree")
    g.description = "Object-space planar projection chosen by dominant normal: walls -> (horizontal, z, depth); floors -> (x, y, z)."
    _iface(g, "UVW", "OUTPUT", "NodeSocketVector")
    _iface(g, "Is Floor", "OUTPUT", "NodeSocketFloat")
    t = T(g)
    gout = t.node("NodeGroupOutput")
    tc = t.node("ShaderNodeTexCoord")
    x, y, z = t.sep(tc.outputs["Object"])
    nx, ny, nz = t.sep(tc.outputs["Normal"])
    ax, ay, az = t.absv(nx), t.absv(ny), t.absv(nz)
    is_floor = t.math("GREATER_THAN", az, t.mx(ax, ay))
    is_x = t.math("GREATER_THAN", ax, ay)          # wall facing X
    u_wall = t.lerp(x, y, is_x)
    w_wall = t.lerp(y, x, is_x)
    u = t.lerp(u_wall, x, is_floor)
    v = t.lerp(z, y, is_floor)
    w = t.lerp(w_wall, z, is_floor)
    t.link(t.comb(u, v, w), gout.inputs["UVW"])
    t.link(is_floor, gout.inputs["Is Floor"])
    return g


def _group_wood():
    """Procedural wood: grain runs along X of the input vector (meters)."""
    g = bpy.data.node_groups.new("SFO_WoodGrain", "ShaderNodeTree")
    g.description = "Procedural wood grain, grain along input X. Outputs color, pore height, figure."
    _iface(g, "Vector", "INPUT", "NodeSocketVector")
    _iface(g, "Light Color", "INPUT", "NodeSocketColor", srgb("c08a55"))
    _iface(g, "Dark Color", "INPUT", "NodeSocketColor", srgb("8a5a30"))
    _iface(g, "Ring Density", "INPUT", "NodeSocketFloat", 90.0, 1.0, 1000.0)   # rings per meter
    _iface(g, "Ring Contrast", "INPUT", "NodeSocketFloat", 0.55, 0.0, 1.0)
    _iface(g, "Figure Contrast", "INPUT", "NodeSocketFloat", 0.5, 0.0, 1.0)
    _iface(g, "Pore Strength", "INPUT", "NodeSocketFloat", 0.35, 0.0, 1.0)
    _iface(g, "Waviness", "INPUT", "NodeSocketFloat", 1.0, 0.0, 5.0)
    _iface(g, "Seed", "INPUT", "NodeSocketFloat", 0.0)
    _iface(g, "Color", "OUTPUT", "NodeSocketColor")
    _iface(g, "Height", "OUTPUT", "NodeSocketFloat")
    _iface(g, "Figure", "OUTPUT", "NodeSocketFloat")
    t = T(g)
    gin = t.node("NodeGroupInput")
    gout = t.node("NodeGroupOutput")
    x, y, z = t.sep(gin.outputs["Vector"])
    seed = gin.outputs["Seed"]
    # stretched coords: features long along X
    q = t.comb(t.mul(x, 0.25), y, z)
    warp, _ = t.noise(q, scale=2.0, detail=3.0, rough=0.55, w=seed)
    q2 = t.comb(t.mul(x, 0.25), y, z)
    warp2, _ = t.noise(q2, scale=9.0, detail=3.0, rough=0.55, w=t.add(seed, 7.0))
    wv = gin.outputs["Waviness"]
    ringc = t.add(t.add(t.mul(y, 0.75), z), t.mul(t.add(t.mul(t.sub(warp, 0.5), 0.12), t.mul(t.sub(warp2, 0.5), 0.03)), wv))
    ringc = t.add(ringc, t.mul(x, 0.004))
    ringc = t.mul(ringc, gin.outputs["Ring Density"])
    ph = t.fract(ringc)
    # latewood: sharp-ish band near end of each ring
    late = t.mul(t.smooth(ph, 0.35, 0.9), t.sub(1.0, t.smooth(ph, 0.9, 1.0)))
    # figure / streaks
    fig, _ = t.noise(t.comb(t.mul(x, 0.12), t.mul(y, 3.0), t.mul(z, 3.0)), scale=3.0, detail=4.0, rough=0.6, w=t.add(seed, 3.0))
    fig = t.smooth(fig, 0.3, 0.75)
    # pores: fine long dark dashes
    pq = t.comb(t.mul(x, 0.035), y, z)
    pn, _ = t.noise(pq, scale=900.0, detail=1.0, rough=0.5, w=seed)
    pores = t.smooth(pn, 0.58, 0.75)
    d = t.add(t.mul(late, gin.outputs["Ring Contrast"]), t.mul(fig, gin.outputs["Figure Contrast"]))
    d = t.clamp01(t.add(d, t.mul(pores, gin.outputs["Pore Strength"])))
    col = t.mixc(d, gin.outputs["Light Color"], gin.outputs["Dark Color"])
    t.link(col, gout.inputs["Color"])
    h = t.sub(0.0, t.add(t.mul(pores, 1.0), t.mul(late, 0.25)))
    t.link(h, gout.inputs["Height"])
    t.link(fig, gout.inputs["Figure"])
    return g


def _group_stone():
    """Sculpted stone strip tile v2. Works in meters on a (u, v) plane, v = up.

    Layout: stacked columns of landscape strips (vertical joints continuous, each column shifted up/down by a
    random fraction of a tile), or the v1 "sheet" layout (Layout = 1).
    Carving: every tile gets one primary cut that spans the whole tile -- either a large shallow arc crease
    (cylinder cut, centre beyond the tile) or a straight steep diagonal crease -- and some tiles get a second
    cut from the opposite side. Carved surfaces are crisp planes / gentle ramps that run out to the tile edge.
    Surface: fine sandy limestone grain, pores, fossil specks, grey cloudy mottling, per-tile tone."""
    g = bpy.data.node_groups.new("SFO_StoneTile", "ShaderNodeTree")
    g.description = ("Carved limestone 3D tile v2: stacked columns of ~11.5x4.8 cm strips; each tile carved with a "
                     "whole-tile arc scoop or steep straight facet (crisp planes), greyish mottled limestone with "
                     "pores and fossil specks. Height output in meters (0 = tile face).")
    _iface(g, "Vector", "INPUT", "NodeSocketVector")
    _iface(g, "Tile Width", "INPUT", "NodeSocketFloat", 0.115, 0.01, 2.0)
    _iface(g, "Tile Height", "INPUT", "NodeSocketFloat", 0.048, 0.01, 2.0)
    _iface(g, "Joint Width", "INPUT", "NodeSocketFloat", 0.0018, 0.0, 0.02)
    _iface(g, "Rows Per Sheet", "INPUT", "NodeSocketFloat", 5.0, 1.0, 50.0)
    _iface(g, "Facet Depth", "INPUT", "NodeSocketFloat", 0.008, 0.0, 0.05)
    _iface(g, "Facet Amount", "INPUT", "NodeSocketFloat", 0.92, 0.0, 1.0)
    _iface(g, "Roughness Depth", "INPUT", "NodeSocketFloat", 0.0014, 0.0, 0.01)
    _iface(g, "Seed", "INPUT", "NodeSocketFloat", 0.0)
    _iface(g, "Color", "INPUT", "NodeSocketColor", srgb("d8d4cc"))
    _iface(g, "Color Variation", "INPUT", "NodeSocketFloat", 0.06, 0.0, 0.5)
    # v2 inputs (appended, so v1 callers keep working)
    _iface(g, "Layout", "INPUT", "NodeSocketFloat", 0.0, 0.0, 1.0)          # 0 stacked columns, 1 v1 sheets
    _iface(g, "Column Offset", "INPUT", "NodeSocketFloat", 0.5, 0.0, 1.0)   # random column shift (x tile height)
    _iface(g, "Arc Ratio", "INPUT", "NodeSocketFloat", 0.6, 0.0, 1.0)       # share of arc vs straight cuts
    _iface(g, "Second Cut", "INPUT", "NodeSocketFloat", 0.35, 0.0, 1.0)     # chance of a 2nd cut
    _iface(g, "Mottle", "INPUT", "NodeSocketFloat", 1.0, 0.0, 3.0)          # grey cloud strength
    _iface(g, "Pores", "INPUT", "NodeSocketFloat", 1.0, 0.0, 3.0)
    _iface(g, "Fossils", "INPUT", "NodeSocketFloat", 1.0, 0.0, 3.0)
    _iface(g, "Grey Color", "INPUT", "NodeSocketColor", srgb("a19f9a"))
    _iface(g, "Color", "OUTPUT", "NodeSocketColor")
    _iface(g, "Height", "OUTPUT", "NodeSocketFloat")
    _iface(g, "Roughness", "OUTPUT", "NodeSocketFloat")
    _iface(g, "Joint", "OUTPUT", "NodeSocketFloat")
    _iface(g, "Carved", "OUTPUT", "NodeSocketFloat")                         # 0 face .. 1 deepest cut
    t = T(g)
    gin = t.node("NodeGroupInput")
    gout = t.node("NodeGroupOutput")
    I = gin.outputs
    W = I["Tile Width"]; H = I["Tile Height"]; seed = I["Seed"]; D = I["Facet Depth"]
    u, v, _w = t.sep(I["Vector"])
    # ---- layout ------------------------------------------------------------------------------------
    colA = t.floor(t.div(u, W))
    rc, _, _ = t.rand3(t.comb(colA, 5.1, 2.7), w=seed)
    vA = t.add(v, t.mul(t.mul(rc, I["Column Offset"]), H))
    sheet = t.floor(t.div(v, t.mul(H, I["Rows Per Sheet"])))
    so, _, _ = t.rand3(t.comb(sheet, 3.7, 1.3), w=seed)
    uB = t.add(u, t.mul(so, W))
    lay = I["Layout"]
    ue = t.lerp(u, uB, lay); ve = t.lerp(vA, v, lay)
    ix = t.floor(t.div(ue, W)); iy = t.floor(t.div(ve, H))
    lu = t.sub(ue, t.mul(ix, W)); lv = t.sub(ve, t.mul(iy, H))
    du = t.sub(lu, t.mul(W, 0.5)); dv = t.sub(lv, t.mul(H, 0.5))      # from tile centre
    R = [t.rand3(t.comb(ix, iy, k), w=seed) for k in (0.0, 11.0, 23.0, 37.0, 51.0)]
    r = [c for trio in R for c in trio]                                 # 15 per-tile randoms
    amt = I["Facet Amount"]; arc_ratio = I["Arc Ratio"]

    def cut(ra, rb, rc_, rd, re, rf, flip=None):
        """one whole-tile cut. returns (height<=0, s/L carved fraction)."""
        is_arc = t.math("LESS_THAN", rf, arc_ratio)
        # straight crease: carved side normal within +-45 deg of horizontal -> steep diagonal crease line
        phi_s = t.add(t.mul(t.sub(ra, 0.5), 2.0), t.mul(t.math("GREATER_THAN", rb, 0.5), math.pi))
        # arc: centre mostly above/below (shallow arc across the tile), 25 % sideways
        side = t.math("LESS_THAN", rc_, 0.2)
        phi_v = t.add(t.add(math.pi / 2, t.mul(t.sub(ra, 0.5), 1.5)), t.mul(t.math("GREATER_THAN", rb, 0.5), math.pi))
        phi_a = t.lerp(phi_v, phi_s, side)
        phi = t.lerp(phi_s, phi_a, is_arc)
        if flip is not None:
            phi = t.add(phi, flip)
        cs = t.math("COSINE", phi); sn = t.math("SINE", phi)
        acs = t.absv(cs); asn = t.absv(sn)
        hx = t.mul(t.add(t.mul(W, acs), t.mul(H, asn)), 0.5)          # half extent along n
        hp = t.mul(t.add(t.mul(W, asn), t.mul(H, acs)), 0.5)          # half extent across n
        k = t.mul(hx, t.add(-0.55, t.mul(rd, 0.85)))                  # crease offset from centre
        L = t.sub(hx, k)                                              # carved run to the tile edge
        proj = t.add(t.mul(du, cs), t.mul(dv, sn))
        s_str = t.sub(proj, k)
        # arc: radius so the chord spans the tile; centre beyond the crease
        # concave crease (centre beyond it, carved inside the circle) or convex (centre behind, carved outside)
        Rr = t.mul(hp, t.add(1.5, t.mul(re, 2.5)))
        sg = t.sub(t.mul(t.math("GREATER_THAN", rc_, 0.6), 2.0), 1.0)    # +1 concave / -1 convex
        off = t.add(k, t.mul(Rr, sg))
        cx = t.mul(cs, off); cy = t.mul(sn, off)
        ddx = t.sub(du, cx); ddy = t.sub(dv, cy)
        dist = t.math("SQRT", t.add(t.mul(ddx, ddx), t.mul(ddy, ddy)))
        s_arc = t.mul(t.sub(Rr, dist), sg)
        s = t.lerp(s_str, s_arc, is_arc)
        x = t.div(t.mx(s, 0.0), L)
        x = t.mn(x, 1.4)
        xa = t.mn(x, 1.0)
        g_arc = t.mul(xa, t.sub(2.0, xa))                            # concave scoop: steep at crease, flat at edge
        prof = t.lerp(x, g_arc, is_arc)
        # depth limited by a max facet slope so short runs stay shallow (crisp but low-contrast planes)
        slope = t.mul(t.add(0.13, t.mul(rd, 0.12)), t.div(D, 0.008))
        depth = t.mn(t.mul(D, t.add(0.75, t.mul(re, 0.55))), t.mul(slope, L))
        return t.mul(t.mul(prof, depth), -1.0), x

    h1, x1 = cut(r[0], r[1], r[2], r[3], r[4], r[5])
    h2, x2 = cut(r[6], r[7], r[8], r[9], r[10], r[11], flip=t.add(math.pi, t.mul(t.sub(r[12], 0.5), 1.2)))
    e1 = t.math("LESS_THAN", r[13], amt)
    e2 = t.mul(e1, t.math("LESS_THAN", r[14], I["Second Cut"]))
    cutv = t.mn(t.mul(h1, e1), t.mul(h2, e2))
    cutv = t.mx(cutv, t.mul(D, -1.6))
    carved = t.clamp01(t.div(t.sub(0.0, cutv), t.mul(D, 1.3)))
    # tiles are not perfectly coplanar: tiny per-tile tilt + offset
    tilt = t.add(t.mul(du, t.mul(t.sub(r[12], 0.5), 0.02)), t.mul(dv, t.mul(t.sub(r[9], 0.5), 0.03)))
    hgt = t.add(t.add(cutv, tilt), t.mul(t.sub(r[4], 0.5), 0.0006))
    # joints with a small rounded arris
    jw = t.mul(I["Joint Width"], 0.5)
    edge = t.mn(t.mn(lu, t.sub(W, lu)), t.mn(lv, t.sub(H, lv)))
    face = t.smooth(edge, jw, t.add(jw, 0.0009))
    joint = t.sub(1.0, t.smooth(edge, t.mul(jw, 0.6), t.add(jw, 0.0002)))
    hgt = t.lerp(t.sub(0.0, t.add(t.mul(D, 0.5), 0.0015)), hgt, face)
    # ---- limestone surface -------------------------------------------------------------------------
    P0 = I["Vector"]
    sand, _ = t.noise(P0, scale=650.0, detail=3.0, rough=0.6, w=seed)
    lump, _ = t.noise(P0, scale=160.0, detail=4.0, rough=0.55, w=t.add(seed, 1.0))
    # pores: small dark pits, density varies in clouds
    pv = t.voronoi(P0, scale=420.0, feature="F1", w=t.add(seed, 3.0))
    pdens, _ = t.noise(P0, scale=30.0, detail=2.0, w=t.add(seed, 5.0))
    pthr = t.mul(t.add(0.06, t.mul(t.smooth(pdens, 0.35, 0.75), 0.2)), I["Pores"])
    pores = t.sub(1.0, t.smooth(pv.outputs["Distance"], t.mul(pthr, 0.6), pthr))
    RD = I["Roughness Depth"]
    micro = t.add(t.mul(t.sub(sand, 0.5), RD), t.mul(t.sub(lump, 0.5), t.mul(RD, 1.2)))
    micro = t.sub(micro, t.mul(pores, 0.0008))
    hgt = t.add(hgt, t.mul(micro, face))
    # ---- colour ------------------------------------------------------------------------------------
    var = I["Color Variation"]
    base = I["Color"]
    k = t.add(1.0, t.mul(t.add(t.mul(t.sub(r[3], 0.5), 1.6), t.mul(t.sub(lump, 0.5), 0.8)), var))
    col = t.scalec(base, k)
    # grey cloudy mottling (two scales), stronger on some tiles
    c1, _ = t.noise(P0, scale=7.0, detail=6.0, rough=0.62, dist=0.4, w=t.add(seed, 13.0))
    c2, _ = t.noise(P0, scale=38.0, detail=6.0, rough=0.7, dist=0.2, w=t.add(seed, 17.0))
    cloud = t.add(t.mul(t.smooth(c1, 0.38, 0.75), 0.7), t.mul(t.smooth(c2, 0.42, 0.78), 0.9))
    cloud = t.mul(cloud, t.add(0.35, t.mul(t.smooth(sand, 0.3, 0.7), 1.0)))
    cloud = t.mul(t.mul(cloud, t.add(0.55, t.mul(r[8], 0.9))), I["Mottle"])
    col = t.mixc(t.clamp01(t.mul(cloud, 1.1)), col, I["Grey Color"])
    # pores: darker grey
    col = t.mixc(t.mul(pores, 0.6), col, t.scalec(I["Grey Color"], 0.55))
    # fossil specks: small elongated flecks, randomly darker (shell fragments) or lighter (calcite)
    fq = t.comb(t.mul(u, 1.0), t.mul(v, 2.6), 0.0)
    fv = t.voronoi(t.add(fq, t.mul(seed, 0.37)), scale=110.0, feature="F1")
    fr, _, _ = t.sep(fv.outputs["Color"])
    fspk = t.mul(t.sub(1.0, t.smooth(fv.outputs["Distance"], 0.07, 0.15)), t.math("GREATER_THAN", fr, 0.6))
    fspk = t.mul(fspk, I["Fossils"])
    dark_or_light = t.math("GREATER_THAN", fr, 0.86)
    fcol = t.mixc(dark_or_light, t.scalec(I["Grey Color"], 0.62), t.scalec(base, 1.08))
    col = t.mixc(t.clamp01(t.mul(fspk, 0.85)), col, fcol)
    # tiny dark grains in the sand
    gr = t.voronoi(P0, scale=1300.0, feature="F1", w=t.add(seed, 7.0))
    grain = t.mul(t.sub(1.0, t.smooth(gr.outputs["Distance"], 0.04, 0.1)), t.smooth(c2, 0.3, 0.8))
    col = t.mixc(t.mul(grain, 0.5), col, t.scalec(I["Grey Color"], 0.5))
    # joint: grey grout in shadow
    col = t.mixc(joint, col, t.scalec(I["Grey Color"], 0.72))
    t.link(col, gout.inputs["Color"])
    t.link(hgt, gout.inputs["Height"])
    t.link(t.add(0.86, t.mul(t.sub(lump, 0.5), 0.12)), gout.inputs["Roughness"])
    t.link(joint, gout.inputs["Joint"])
    t.link(carved, gout.inputs["Carved"])
    return g


_GROUP_BUILDERS = {"SFO_BoxCoords": _group_box, "SFO_WoodGrain": _group_wood, "SFO_StoneTile": _group_stone}


def _groups():
    out = {}
    for name, fn in _GROUP_BUILDERS.items():
        out[name] = bpy.data.node_groups.get(name) or fn()
    return out


# --------------------------------------------------------------------------- materials
def m_stone_tile_sculpted(name):
    m, t, b, out = _new_material(name)
    st = t.group("SFO_StoneTile", Vector=t.box())
    st.name = st.label = "Stone Tile (params)"
    P(b, Base_Color=st.outputs["Color"], Roughness=st.outputs["Roughness"], Specular_IOR_Level=0.35)
    P(b, Diffuse_Roughness=0.5)
    disp = t.node("ShaderNodeDisplacement")
    t.set(disp.inputs["Height"], st.outputs["Height"])
    disp.inputs["Midlevel"].default_value = 0.0
    disp.inputs["Scale"].default_value = 1.0
    disp.name = disp.label = "param:displacement_scale (Scale)"
    t.link(disp.outputs[0], out.inputs["Displacement"])
    m.displacement_method = "BUMP"
    m.diffuse_color = srgb("d8d4cc")
    return m


def stone_tile_true_displacement(obj, mat_name="stone_tile_sculpted", edge_length=0.002, pixel_size=None,
                                 make_copy=True, depth_scale=0.7):
    """Close-up variant: real geometry relief for the carved tile (Cycles shader displacement).

    Adds an adaptive Subdivision modifier (Simple) to ``obj`` and gives it a copy of the stone material
    (``<mat_name>_disp``) whose displacement method is 'DISPLACEMENT' + bump detail ('BOTH').
    edge_length: target micro-polygon size in meters (object space, 2 mm default), or pass pixel_size
    (e.g. 1.0) for camera-space dicing. Expensive: use for hero close-ups only, keep the bump version elsewhere.
    depth_scale: Displacement node Scale on the copy (real relief reads deeper than bump; 0.7 matches photos).
    Returns the material used."""
    base = get(mat_name)
    m = base
    if make_copy:
        dname = mat_name + "_disp"
        m = bpy.data.materials.get(dname) or base.copy()
        m.name = dname
    m.displacement_method = "BOTH"
    if make_copy:
        for nd in m.node_tree.nodes:
            if nd.type == "DISPLACEMENT":
                nd.inputs["Scale"].default_value = depth_scale
    if obj.data.materials:
        for i, ms in enumerate(obj.data.materials):
            if ms is None or ms.name in (mat_name, m.name):
                obj.data.materials[i] = m
    else:
        obj.data.materials.append(m)
    mod = obj.modifiers.get("StoneDisp") or obj.modifiers.new("StoneDisp", "SUBSURF")
    mod.subdivision_type = "SIMPLE"
    mod.use_adaptive_subdivision = True
    if pixel_size:
        mod.adaptive_space = "PIXEL"; mod.adaptive_pixel_size = pixel_size
    else:
        mod.adaptive_space = "OBJECT"; mod.adaptive_object_edge_length = edge_length
    return m


def _wood_material(name, light, dark, axis="u", ring=90.0, ring_c=0.5, fig_c=0.5, pore=0.35,
                   rough=0.45, coat=0.0, board_len=None, board_w=None, tint_var=0.12):
    m, t, b, out = _new_material(name)
    uvw = t.box()
    u, v, w = t.sep(uvw)
    if axis == "v":
        u, v = v, u
    seed = t.value("seed", 0.0)
    lc = t.rgb("light_color", srgb(light)); dc = t.rgb("dark_color", srgb(dark))
    vec = t.comb(u, v, t.mul(w, 1.0))
    wood = t.group("SFO_WoodGrain", Vector=vec, Light_Color=lc, Dark_Color=dc, Ring_Density=ring,
                   Ring_Contrast=ring_c, Figure_Contrast=fig_c, Pore_Strength=pore, Seed=seed)
    col = wood.outputs["Color"]
    P(b, Base_Color=col)
    rv = t.value("roughness", rough)
    P(b, Roughness=t.add(rv, t.mul(wood.outputs["Height"], -0.08)))
    if coat:
        P(b, Coat_Weight=coat, Coat_Roughness=0.25)
    P(b, Normal=t.bump(t.mul(wood.outputs["Height"], 0.00015)))
    m.diffuse_color = srgb(light)
    return m, t, b, out, wood


def m_wood_lattice_teak(name):
    return _wood_material(name, "b97c42", "86501f", ring=70, ring_c=0.45, fig_c=0.45, pore=0.3, rough=0.38, coat=0.25)[0]


def m_wood_desk_walnut(name):
    return _wood_material(name, "6e4a30", "432a1a", ring=140, ring_c=0.5, fig_c=0.35, pore=0.45, rough=0.4, coat=0.3)[0]


def m_wood_cabinet_oak(name):
    return _wood_material(name, "b27a44", "7c4c22", ring=80, ring_c=0.45, fig_c=0.4, pore=0.3, rough=0.4, coat=0.25)[0]


def m_wood_slat_oak(name):
    m, t, b, out = _new_material(name)
    u, v, w = t.sep(t.box())
    period = t.value("slat_period", 0.06)
    width = t.value("slat_width", 0.04)
    mask_on = t.value("stripe_mask", 0.0)
    seed = t.value("seed", 0.0)
    sid = t.floor(t.div(u, period))
    lu = t.sub(u, t.mul(sid, period))
    r1, r2, r3 = t.rand3(t.comb(sid, 1.0, 0.0), w=seed)
    # board segments along the slat (finger-jointed lengths)
    seglen = 2.4
    seg = t.floor(t.div(t.add(v, t.mul(r1, seglen)), seglen))
    s1, s2, s3 = t.rand3(t.comb(sid, seg, 5.0), w=seed)
    vec = t.comb(v, t.add(lu, t.mul(s1, 3.7)), t.add(w, t.mul(s2, 2.3)))
    lc = t.rgb("light_color", srgb("c28a4c")); dc = t.rgb("dark_color", srgb("845226"))
    wood = t.group("SFO_WoodGrain", Vector=vec, Light_Color=lc, Dark_Color=dc, Ring_Density=60.0,
                   Ring_Contrast=0.45, Figure_Contrast=0.55, Pore_Strength=0.35, Seed=t.add(seed, t.mul(s3, 50.0)))
    # per-slat/segment brightness + hue drift (photo shows strong board-to-board variation)
    bright = t.add(0.55, t.mul(t.add(t.mul(s1, 0.6), t.mul(r2, 0.4)), 0.6))
    col = t.scalec(wood.outputs["Color"], bright)
    warm = t.mixc(0.5, col, srgb("a8622a"), blend="MULTIPLY")
    col = t.mixc(t.mul(s3, 0.5), col, warm)
    # occasional dark mineral streaks
    st, _ = t.noise(t.comb(t.mul(v, 0.3), t.mul(u, 25.0), w), scale=4.0, detail=3.0, w=t.add(seed, 4.0))
    streak = t.mul(t.smooth(st, 0.62, 0.8), t.math("GREATER_THAN", r3, 0.6))
    col = t.mixc(t.mul(streak, 0.5), col, srgb("5a3418"))
    # stripe mask: black felt in gaps (material-only fallback)
    in_slat = t.mul(t.smooth(lu, 0.0, 0.0015), t.sub(1.0, t.smooth(lu, t.sub(width, 0.0015), width)))
    gap = t.mul(t.sub(1.0, in_slat), mask_on)
    col = t.mixc(gap, col, srgb("0b0b0c"))
    P(b, Base_Color=col, Roughness=t.add(0.5, t.mul(gap, 0.4)))
    P(b, Coat_Weight=t.mul(t.sub(1.0, gap), 0.15), Coat_Roughness=0.3)
    h = t.add(t.mul(wood.outputs["Height"], 0.00012), t.mul(t.mul(gap, -0.02), 1.0))
    P(b, Normal=t.bump(h))
    m.diffuse_color = srgb("c08a55")
    return m


def m_lvp_floor_oak(name):
    m, t, b, out = _new_material(name)
    u, v, w = t.sep(t.box())
    pw = t.value("plank_width", 0.18)
    pl = t.value("plank_length", 1.22)
    seed = t.value("seed", 0.0)
    row = t.floor(t.div(v, pw))
    ro, _, _ = t.rand3(t.comb(row, 2.0, 0.0), w=seed)
    u2 = t.add(u, t.mul(ro, pl))
    pid = t.floor(t.div(u2, pl))
    lu = t.sub(u2, t.mul(pid, pl)); lv = t.sub(v, t.mul(row, pw))
    r1, r2, r3 = t.rand3(t.comb(pid, row, 3.0), w=seed)
    # printed decor repeats among ~8 designs (like real LVP)
    design = t.floor(t.mul(r1, 8.0))
    vec = t.comb(lu, t.add(lv, t.mul(design, 0.53)), t.mul(design, 0.71))
    lc = t.rgb("light_color", srgb("a8744a")); dc = t.rgb("dark_color", srgb("6a4226"))
    wood = t.group("SFO_WoodGrain", Vector=vec, Light_Color=lc, Dark_Color=dc, Ring_Density=45.0,
                   Ring_Contrast=0.4, Figure_Contrast=0.8, Pore_Strength=0.25, Seed=t.add(seed, design))
    col = t.scalec(wood.outputs["Color"], t.add(0.78, t.mul(r2, 0.4)))
    # small knots
    kn = t.voronoi(t.comb(t.mul(lu, 0.6), lv, design), scale=9.0, feature="F1", w=seed)
    knot = t.mul(t.sub(1.0, t.smooth(kn.outputs["Distance"], 0.02, 0.07)), t.math("GREATER_THAN", r3, 0.55))
    col = t.mixc(t.mul(knot, 0.8), col, srgb("3e2314"))
    # bevel grooves at plank ends/sides
    ed = t.mn(t.mn(lu, t.sub(pl, lu)), t.mn(lv, t.sub(pw, lv)))
    groove = t.sub(1.0, t.smooth(ed, 0.0, 0.0015))
    col = t.mixc(t.mul(groove, 0.6), col, srgb("3a2416"))
    rough = t.value("roughness", 0.5)
    P(b, Base_Color=col, Roughness=t.add(rough, t.mul(t.sub(wood.outputs["Figure"], 0.5), 0.1)))
    P(b, Specular_IOR_Level=0.45)
    emb, _ = t.noise(t.comb(t.mul(lu, 0.05), lv, 0.0), scale=600.0, detail=2.0)
    h = t.add(t.mul(groove, -0.0008), t.add(t.mul(wood.outputs["Height"], 0.0001), t.mul(emb, 0.00006)))
    P(b, Normal=t.bump(h))
    m.diffuse_color = srgb("a06a45")
    return m


def m_carpet_grey(name):
    m, t, b, out = _new_material(name)
    u, v, w = t.sep(t.box())
    seed = t.value("seed", 0.0)
    light = t.rgb("light_color", srgb("a3a3a1")); dark = t.rgb("dark_color", srgb("55575a"))
    scale = t.value("cloud_scale", 1.0)
    p = t.comb(t.mul(u, scale), t.mul(t.mul(v, scale), 1.8), 0.0)
    c1, _ = t.noise(p, scale=1.2, detail=6.0, rough=0.62, dist=0.4, w=seed)
    c2, _ = t.noise(p, scale=5.0, detail=4.0, rough=0.6, w=t.add(seed, 3.0))
    cl = t.smooth(t.add(t.mul(c1, 0.7), t.mul(c2, 0.3)), 0.35, 0.65)
    # loops: fine dot grid + yarn variation
    lp = t.voronoi(t.comb(u, v, 0.0), scale=280.0, feature="F1", rand=0.35)
    loop = t.sub(1.0, t.smooth(lp.outputs["Distance"], 0.1, 0.55))
    yn, _ = t.white(lp.outputs["Position"])
    tone = t.clamp01(t.add(cl, t.mul(t.sub(yn, 0.5), 0.55)))
    col = t.mixc(tone, dark, light)
    col = t.scalec(col, t.add(0.8, t.mul(loop, 0.3)))
    P(b, Base_Color=col, Roughness=0.95, Sheen_Weight=0.6, Sheen_Roughness=0.4, Specular_IOR_Level=0.2)
    P(b, Normal=t.bump(t.mul(loop, 0.0012)))
    m.diffuse_color = srgb("7d7e7e")
    return m


def m_carpet_edge_black(name):
    m, t, b, out = _new_material(name)
    u, v, w = t.sep(t.box())
    n, _ = t.noise(t.box(), scale=300.0, detail=3.0)
    P(b, Base_Color=srgb("141414"), Roughness=t.add(0.55, t.mul(n, 0.15)), Specular_IOR_Level=0.4)
    P(b, Normal=t.bump(t.mul(n, 0.0001)))
    m.diffuse_color = srgb("141414")
    return m


def m_quartz_white(name):
    m, t, b, out = _new_material(name)
    vec = t.texco().outputs["Object"]
    seed = t.value("seed", 0.0)
    vs = t.value("vein_scale", 1.0)
    p = t.vmath("SCALE", vec, scale=vs)
    # thin veins: iso-line of a distorted noise
    n1, _ = t.noise(t.vmath("MULTIPLY", p, (0.35, 1.0, 1.0)), scale=1.6, detail=4.0, rough=0.5, dist=0.2, w=seed)
    vein = t.sub(1.0, t.smooth(t.absv(t.sub(n1, 0.5)), 0.0, 0.0035))
    n2, _ = t.noise(t.vmath("MULTIPLY", p, (0.5, 1.0, 1.0)), scale=3.5, detail=5.0, rough=0.55, dist=0.25, w=t.add(seed, 4.0))
    vein2 = t.sub(1.0, t.smooth(t.absv(t.sub(n2, 0.5)), 0.0, 0.003))
    gate, _ = t.noise(p, scale=2.0, detail=2.0, w=t.add(seed, 8.0))
    vein2 = t.mul(vein2, t.smooth(gate, 0.45, 0.6))
    haze = t.mul(t.sub(1.0, t.smooth(t.absv(t.sub(n1, 0.5)), 0.0, 0.05)), 0.25)
    cloud, _ = t.noise(p, scale=6.0, detail=4.0, w=t.add(seed, 2.0))
    v_amt = t.value("vein_strength", 0.75)
    vk = t.mul(t.clamp01(t.add(t.add(vein, t.mul(vein2, 0.6)), haze)), v_amt)
    base = t.rgb("base_color", srgb("f0eeea"))
    col = t.scalec(base, t.add(0.97, t.mul(cloud, 0.04)))
    sp, _ = t.noise(p, scale=400.0, detail=1.0)
    col = t.scalec(col, t.sub(1.0, t.mul(t.smooth(sp, 0.7, 0.8), 0.05)))
    col = t.mixc(vk, col, srgb("8f9398"))
    P(b, Base_Color=col, Roughness=0.06, Specular_IOR_Level=0.55, Coat_Weight=0.3, Coat_Roughness=0.03,
      Subsurface_Weight=0.08, Subsurface_Radius=(0.02, 0.02, 0.02), Subsurface_Scale=0.01)
    m.diffuse_color = srgb("f0eeea")
    return m


def m_acoustic_ceiling(name):
    m, t, b, out = _new_material(name)
    u, v, w = t.sep(t.box())
    ts = t.value("tile_size", 0.6096)
    lu = t.math("FLOORED_MODULO", u, ts); lv = t.math("FLOORED_MODULO", v, ts)
    ed = t.mn(t.mn(lu, t.sub(ts, lu)), t.mn(lv, t.sub(ts, lv)))
    seam = t.sub(1.0, t.smooth(ed, 0.0005, 0.0025))
    sp, _ = t.noise(t.box(), scale=500.0, detail=2.0, rough=0.7)
    fis, _ = t.noise(t.box(), scale=90.0, detail=6.0, rough=0.7)
    base = t.rgb("base_color", srgb("ecebe6"))
    col = t.scalec(base, t.add(0.97, t.mul(t.sub(sp, 0.5), 0.12)))
    col = t.mixc(t.mul(seam, 0.55), col, srgb("8a8986"))
    P(b, Base_Color=col, Roughness=0.95, Specular_IOR_Level=0.2)
    P(b, Normal=t.bump(t.add(t.mul(seam, -0.003), t.add(t.mul(sp, 0.0002), t.mul(fis, 0.0003)))))
    m.diffuse_color = srgb("ecebe6")
    return m


def m_drywall_white(name):
    m, t, b, out = _new_material(name)
    n, _ = t.noise(t.texco().outputs["Object"], scale=250.0, detail=3.0, rough=0.6)
    base = t.rgb("base_color", srgb("e9e8e3"))
    P(b, Base_Color=base, Roughness=0.88, Specular_IOR_Level=0.3)
    P(b, Normal=t.bump(t.mul(n, 0.00008)))
    m.diffuse_color = srgb("e9e8e3")
    return m


def m_metal_black(name):
    m, t, b, out = _new_material(name)
    n, _ = t.noise(t.texco().outputs["Object"], scale=350.0, detail=3.0, rough=0.5)
    base = t.rgb("base_color", srgb("161617"))
    P(b, Base_Color=base, Roughness=0.42, Metallic=0.0, Specular_IOR_Level=0.5, Coat_Weight=0.2, Coat_Roughness=0.35)
    P(b, Normal=t.bump(t.mul(n, 0.00004)))
    m.diffuse_color = srgb("161617")
    return m


def m_metal_chrome(name):
    m, t, b, out = _new_material(name)
    n, _ = t.noise(t.texco().outputs["Object"], scale=40.0, detail=2.0)
    P(b, Base_Color=srgb("e4e6ea"), Metallic=1.0, Roughness=t.add(0.04, t.mul(n, 0.04)))
    m.diffuse_color = srgb("d8dadc")
    return m


def m_leather_black(name):
    m, t, b, out = _new_material(name)
    vec = t.texco().outputs["Object"]
    vo = t.voronoi(vec, scale=900.0, feature="DISTANCE_TO_EDGE")
    cr = t.smooth(vo.outputs["Distance"], 0.0, 0.12)
    n, _ = t.noise(vec, scale=20.0, detail=3.0)
    P(b, Base_Color=t.scalec(srgb("161514"), t.add(0.85, t.mul(n, 0.3))), Roughness=t.add(0.38, t.mul(t.sub(1.0, cr), 0.25)),
      Specular_IOR_Level=0.5, Sheen_Weight=0.15)
    P(b, Normal=t.bump(t.mul(cr, 0.00015)))
    m.diffuse_color = srgb("161514")
    return m


def m_glass_clear(name):
    m, t, b, out = _new_material(name)
    P(b, Base_Color=(0.96, 1.0, 0.98, 1.0), Roughness=0.0, Transmission_Weight=1.0, IOR=1.52)
    m.diffuse_color = (0.8, 0.9, 0.9, 0.3)
    return m


def m_glass_frosted(name):
    m, t, b, out = _new_material(name)
    n, _ = t.noise(t.texco().outputs["Object"], scale=600.0, detail=2.0)
    P(b, Base_Color=(0.97, 0.99, 0.99, 1.0), Roughness=t.value("frost_roughness", 0.4), Transmission_Weight=1.0, IOR=1.52)
    P(b, Normal=t.bump(t.mul(n, 0.00003)))
    m.diffuse_color = (0.9, 0.93, 0.93, 0.7)
    return m


def m_moss_preserved(name):
    m, t, b, out = _new_material(name)
    vec = t.texco().outputs["Object"]
    seed = t.value("seed", 0.0)
    cs = t.value("clump_scale", 1.0)
    p = t.vmath("ADD", t.vmath("SCALE", vec, scale=cs), t.comb(seed, t.mul(seed, 1.7), 0.0))
    # reindeer moss: packed puffy clumps (~2-3 cm) made of finer sub-balls with frizzy tips
    v1 = t.voronoi(p, scale=38.0, feature="F1")
    v2 = t.voronoi(t.vmath("ADD", p, (3.1, 1.7, 0.4)), scale=110.0, feature="F1")
    c1 = t.sub(1.0, t.powr(t.clamp01(t.div(v1.outputs["Distance"], 0.75)), 2.0))
    c2 = t.sub(1.0, t.powr(t.clamp01(t.div(v2.outputs["Distance"], 0.75)), 2.0))
    tips, _ = t.noise(p, scale=700.0, detail=3.0, rough=0.7)
    big, _ = t.noise(p, scale=6.0, detail=3.0)
    h = t.add(t.add(t.mul(c1, 0.6), t.mul(c2, 0.3)), t.add(t.mul(tips, 0.25), t.mul(big, 0.35)))
    hn = t.clamp01(t.remap(h, 0.3, 1.25, 0.0, 1.0))
    dark = t.rgb("dark_color", srgb("10260f")); lightc = t.rgb("tip_color", srgb("3a6a26"))
    col = t.mixc(t.smooth(hn, 0.0, 0.55), srgb("020502"), dark)
    col = t.mixc(t.mul(t.smooth(t.add(hn, t.mul(t.sub(tips, 0.5), 0.8)), 0.6, 1.05), 0.8), col, lightc)
    hue, _ = t.noise(p, scale=2.5, detail=2.0)
    col = t.mixc(t.mul(t.smooth(hue, 0.55, 0.75), 0.4), col, srgb("1c3010"))
    P(b, Base_Color=col, Roughness=0.9, Sheen_Weight=0.25, Sheen_Roughness=0.6, Sheen_Tint=srgb("6f9a4a"),
      Specular_IOR_Level=0.2)
    hm = t.mul(hn, t.value("depth_m", 0.02))
    P(b, Normal=t.bump(hm))
    m.diffuse_color = srgb("17331a")
    return m


def m_print_tree_ring(name):
    m, t, b, out = _new_material(name)
    tc = t.texco()
    gen = tc.outputs["Generated"]
    ga, gb, gc = t.sep(gen)
    # pick the plane of the print from the dominant object-space normal (works for XY, XZ, YZ planes)
    nx, ny, nz = t.sep(tc.outputs["Normal"])
    ax, ay, az = t.absv(nx), t.absv(ny), t.absv(nz)
    is_z = t.math("GREATER_THAN", az, t.mx(ax, ay))
    is_x = t.math("GREATER_THAN", ax, ay)
    gx = t.lerp(t.lerp(ga, gb, is_x), ga, is_z)
    gy = t.lerp(gc, gb, is_z)
    # optional: use the mesh UV map instead (param:use_uv = 1)
    use_uv = t.value("use_uv", 0.0)
    uu, uv_, _ = t.sep(tc.outputs["UV"])
    gx = t.lerp(gx, uu, use_uv); gy = t.lerp(gy, uv_, use_uv)
    seed = t.value("seed", 0.0)
    size = t.value("ring_radius", 0.33)       # outer radius as fraction of the square
    nrings = t.value("ring_count", 38.0)
    ink = t.rgb("ink_color", srgb("0b0c14"))
    paper = t.rgb("paper_color", srgb("f3f2ee"))
    px = t.sub(gx, 0.5); py = t.sub(gy, 0.5)
    p = t.comb(px, py, 0.0)
    r = t.vmath("LENGTH", p)
    ang = t.math("ARCTAN2", py, px)
    dirv = t.comb(t.math("COSINE", ang), t.math("SINE", ang), 0.0)
    # irregular outline + off-centre pith
    on, _ = t.noise(t.vmath("SCALE", dirv, scale=1.2), scale=1.0, detail=3.0, rough=0.6, w=seed)
    on2, _ = t.noise(t.vmath("SCALE", dirv, scale=4.0), scale=1.0, detail=2.0, w=t.add(seed, 1.0))
    R = t.mul(size, t.add(0.82, t.add(t.mul(on, 0.32), t.mul(on2, 0.08))))
    pc = t.comb(t.sub(px, 0.03), t.add(py, 0.02), 0.0)
    rp = t.vmath("LENGTH", pc)
    rn = t.div(rp, R)                         # 0 at pith, 1 at bark
    # rings with warp
    wn, _ = t.noise(t.vmath("SCALE", p, scale=3.0), scale=2.0, detail=4.0, rough=0.55, w=t.add(seed, 2.0))
    wn2, _ = t.noise(t.vmath("SCALE", p, scale=3.0), scale=9.0, detail=3.0, rough=0.6, w=t.add(seed, 12.0))
    ringc = t.mul(t.add(t.powr(rn, 0.8), t.add(t.mul(t.sub(wn, 0.5), 0.1), t.mul(t.sub(wn2, 0.5), 0.03))), nrings)
    ph = t.fract(ringc)
    gap_line = t.mul(t.smooth(ph, 0.0, 0.04), t.sub(1.0, t.smooth(ph, 0.07, 0.14)))  # thin light lines
    # uneven ink (stamp texture)
    in1, _ = t.noise(t.vmath("SCALE", p, scale=1.0), scale=60.0, detail=6.0, rough=0.65, w=t.add(seed, 3.0))
    in2, _ = t.noise(t.vmath("SCALE", p, scale=1.0), scale=7.0, detail=4.0, rough=0.6, w=t.add(seed, 4.0))
    dry = t.smooth(t.add(in1, t.mul(t.sub(in2, 0.5), 0.8)), 0.62, 0.78)
    light_region = t.smooth(in2, 0.62, 0.8)    # large lighter washes (paler grey ink)
    # radial cracks: one candidate per angular sector, wedge-shaped (wider toward the bark)
    K = 11.0
    jit, _ = t.noise(t.vmath("SCALE", p, scale=6.0), scale=1.0, detail=3.0, w=t.add(seed, 5.0))
    a01 = t.add(t.div(t.add(ang, math.pi), 2 * math.pi), t.mul(t.sub(jit, 0.5), 0.02))
    sector = t.floor(t.mul(a01, K))
    q1, q2, q3 = t.rand3(t.comb(sector, 7.0, 0.0), w=seed)
    off = t.add(0.2, t.mul(q1, 0.6))
    dang = t.mul(t.absv(t.sub(t.fract(t.mul(a01, K)), off)), t.mul(t.div(2 * math.pi, K), rp))
    cw = t.add(0.0008, t.mul(t.mul(rn, rn), t.mul(t.add(0.004, t.mul(q3, 0.01)), size)))
    present = t.math("LESS_THAN", q2, t.value("crack_amount", 0.6))
    start = t.mul(q3, 0.5)
    crack = t.mul(t.mul(present, t.sub(1.0, t.smooth(dang, t.mul(cw, 0.4), cw))), t.smooth(rn, start, t.add(start, 0.1)))
    # inside wood mask with ragged bark edge; dark bark band
    edge_n, _ = t.noise(t.vmath("SCALE", p, scale=1.0), scale=90.0, detail=3.0, w=t.add(seed, 6.0))
    inside = t.sub(1.0, t.smooth(t.add(rn, t.mul(t.sub(edge_n, 0.5), 0.06)), 0.985, 1.0))
    bark = t.smooth(rn, 0.9, 0.97)
    # pith: pale spots near centre
    pith = t.sub(1.0, t.smooth(rn, 0.02, 0.07))
    pale = t.smooth(in2, 0.55, 0.8)                    # large washed-out grey zones
    density = t.sub(1.0, t.mul(gap_line, t.add(0.3, t.mul(pale, 0.5))))
    density = t.sub(density, t.mul(pale, 0.3))
    # bark band with occasional breaks
    bb, _ = t.noise(t.vmath("SCALE", dirv, scale=5.0), scale=1.0, detail=2.0, w=t.add(seed, 11.0))
    density = t.mx(density, t.mul(bark, t.smooth(bb, 0.35, 0.45)))
    density = t.mul(density, t.sub(1.0, t.mul(dry, 0.45)))
    density = t.mul(density, t.sub(1.0, t.clamp01(t.add(crack, pith))))
    density = t.clamp01(t.mul(density, inside))
    # paper fibre
    pf, _ = t.noise(gen, scale=400.0, detail=2.0)
    paperc = t.scalec(paper, t.add(0.98, t.mul(pf, 0.03)))
    col = t.mixc(density, paperc, ink)
    P(b, Base_Color=col, Roughness=t.lerp(0.85, 0.55, density), Specular_IOR_Level=0.3)
    m.diffuse_color = srgb("e0e0e0")
    return m


def m_ceramic_white(name):
    m, t, b, out = _new_material(name)
    n, _ = t.noise(t.texco().outputs["Object"], scale=120.0, detail=3.0)
    P(b, Base_Color=t.rgb("base_color", srgb("ecebe6")), Roughness=0.5, Specular_IOR_Level=0.5,
      Subsurface_Weight=0.05, Subsurface_Scale=0.002)
    P(b, Normal=t.bump(t.mul(n, 0.00006)))
    m.diffuse_color = srgb("ecebe6")
    return m


def m_plastic_white(name):
    m, t, b, out = _new_material(name)
    P(b, Base_Color=t.rgb("base_color", srgb("eeede8")), Roughness=0.32, Specular_IOR_Level=0.5,
      Subsurface_Weight=0.05, Subsurface_Scale=0.002)
    m.diffuse_color = srgb("eeede8")
    return m


def m_plastic_black(name):
    m, t, b, out = _new_material(name)
    P(b, Base_Color=t.rgb("base_color", srgb("151515")), Roughness=0.4, Specular_IOR_Level=0.5)
    m.diffuse_color = srgb("151515")
    return m


def m_fabric_black(name):
    m, t, b, out = _new_material(name)
    u, v, w = t.sep(t.texco().outputs["Object"])
    wx = t.math("SINE", t.mul(t.add(u, w), 2 * math.pi * 900))
    wy = t.math("SINE", t.mul(v, 2 * math.pi * 900))
    weave = t.mul(t.add(wx, wy), 0.5)
    P(b, Base_Color=srgb("121314"), Roughness=0.75, Sheen_Weight=0.6, Sheen_Roughness=0.35, Specular_IOR_Level=0.3)
    P(b, Normal=t.bump(t.mul(weave, 0.00008)))
    m.diffuse_color = srgb("121314")
    return m


def m_plant_leaf(name):
    m, t, b, out = _new_material(name)
    vec = t.texco().outputs["Object"]
    n, _ = t.noise(vec, scale=30.0, detail=3.0)
    base = t.rgb("base_color", srgb("2e4f1e"))
    col = t.scalec(base, t.add(0.8, t.mul(n, 0.4)))
    P(b, Base_Color=col, Roughness=0.45, Specular_IOR_Level=0.45, Subsurface_Weight=0.0)
    tr = t.node("ShaderNodeBsdfTranslucent")
    t.set(tr.inputs["Color"], t.mixc(0.4, col, srgb("6f9a2a")))
    mix = t.node("ShaderNodeMixShader")
    mix.inputs[0].default_value = 0.3
    t.link(b.outputs[0], mix.inputs[1]); t.link(tr.outputs[0], mix.inputs[2])
    t.link(mix.outputs[0], out.inputs["Surface"])
    m.diffuse_color = srgb("3c6e22")
    return m


def m_led_warm_emission(name):
    m, t, b, out = _new_material(name)
    for n in list(m.node_tree.nodes):
        if n.bl_idname == "ShaderNodeBsdfPrincipled":
            m.node_tree.nodes.remove(n)
    bb = t.node("ShaderNodeBlackbody")
    t.set(bb.inputs[0], t.value("temperature_K", 2700.0))
    em = t.node("ShaderNodeEmission")
    t.link(bb.outputs[0], em.inputs["Color"])
    t.set(em.inputs["Strength"], t.value("strength", 25.0))
    t.link(em.outputs[0], out.inputs["Surface"])
    m.diffuse_color = (1.0, 0.75, 0.45, 1.0)
    return m


_BUILDERS = {n: globals()["m_" + n] for n in NAMES}


# --------------------------------------------------------------------------- API
def get(name):
    if name not in _BUILDERS:
        raise KeyError(f"unknown material {name!r}; choose from NAMES")
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = _BUILDERS[name](name)
    m.name = name
    return m


def build_all():
    return [get(n) for n in NAMES]


def _set_preview_from_png(idblock, png):
    """Use a rendered PNG as the asset thumbnail (works headless, unlike asset_generate_preview)."""
    import os
    if not os.path.exists(png):
        return False
    img = bpy.data.images.load(png, check_existing=False)
    try:
        w, h = img.size
        side = min(w, h)
        px = list(img.pixels[:])
        # centre-crop to square, nearest-sample down to 256
        N = 256
        x0, y0 = (w - side) // 2, (h - side) // 2
        out = [0.0] * (N * N * 4)
        for j in range(N):
            sy = y0 + j * side // N
            for i in range(N):
                sx = x0 + i * side // N
                k = (sy * w + sx) * 4
                o = (j * N + i) * 4
                out[o:o + 4] = px[k:k + 4]
        prev = idblock.preview_ensure()
        prev.image_size = (N, N)
        prev.image_pixels_float = out
        return True
    finally:
        bpy.data.images.remove(img)


def mark_assets(generate_previews=False, preview_dir=None):
    """asset_mark every library material + shared node groups (for the library .blend).
    Thumbnails come from preview_dir/mat_<name>.png when available; generate_previews=True additionally
    tries asset_generate_preview() (needs a GPU context, so it is off by default in background mode)."""
    import os
    preview_dir = preview_dir or os.path.join(os.path.dirname(os.path.abspath(__file__)), "previews")
    for n in NAMES:
        m = get(n)
        m.asset_mark()
        m.use_fake_user = True
        ad = m.asset_data
        ad.description = DESCRIPTIONS.get(n, "")
        ad.author = "sfo_club lib"
        for tag in TAGS.get(n, []) + ["sfo_club"]:
            if tag not in ad.tags:
                ad.tags.new(tag)
        if not _set_preview_from_png(m, os.path.join(preview_dir, f"mat_{n}.png")) and generate_previews:
            try:
                m.asset_generate_preview()
            except Exception:
                pass
    for g in _groups().values():
        g.asset_mark()
        g.use_fake_user = True
        g.asset_data.description = g.description
        g.asset_data.tags.new("sfo_club")
