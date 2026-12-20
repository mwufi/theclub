"""Block-scale physical materials for the voxel house (V2).

Every SPEC block id gets a physically based Cycles material that reads correctly on a 1 m axis-aligned block,
from 0.5 m close-ups to 8 m wide shots. Built from the SFO library (materials.py: node DSL, SFO_WoodGrain,
SFO_StoneTile, quartz, moss, plant_leaf) where it fits; new materials where the library has nothing.

    import sys; sys.path.insert(0, LIB); sys.path.insert(0, V2)
    import block_materials as BM
    mat = BM.get("oak_planks")            # create once, reuse by name ("vx_oak_planks")
    BM.BLOCK_MATERIALS["brick"]           # -> "vx_brick" (material name); air -> None
    BM.get("oak_log", axis="x")           # horizontal beam variant ("vx_oak_log_x")
    BM.true_displacement(obj, "brick")    # hero close-up: real mortar/rubble relief

Mapping: WORLD space, no UVs. The block cell is floor(P - N_true * 2 mm), so it is right on every face,
including faces V1 merged across many blocks. Per-block randoms come from a hash of the cell
(+ the float attribute "block_rand" that V1 blocks.py writes, if present). See NOTES.md.
"""
import math
import os
import sys

import bpy

_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.environ.get("SFO_LIB"), "/home/claude/lib", "/mnt/project-files/sfo_club/lib"):
    if _p and os.path.exists(os.path.join(_p, "materials.py")):
        if _p not in sys.path:
            sys.path.insert(0, _p)
        break
import materials as M  # noqa: E402

T, srgb, P = M.T, M.srgb, M.P

PREFIX = "vx_"

# id -> one-line description (also the block id list for SPEC; ids marked * are V2 additions)
BLOCKS = {
    "oak_planks": "Oiled oak boards, 5 per block face, V-grooved seams, random butt joints, board-to-board tone (SFO_WoodGrain).",
    "dark_planks": "Smoked/dark-stained oak boards, same layout as oak_planks.",
    "oak_log": "Hewn oak timber, axis Z: long grain + adze scallops + checks + bark wane on the sides, end grain (rings, rays, radial checks, saw marks) on the ends. Variants oak_log_x / oak_log_y.",
    "oak_log_x": "* oak_log with its axis along X (beams).",
    "oak_log_y": "* oak_log with its axis along Y (beams).",
    "stone_rough": "Random rubble limestone in recessed lime mortar, domed irregular stones (SFO_StoneTile surface).",
    "stone_smooth": "Dressed limestone ashlar, 3 courses/m, 0.5 m stones, 3 mm joints, pillowed arris, claw tooling (SFO_StoneTile surface).",
    "stone_carved": "The SFO sculpted limestone strip tile re-gridded to 12.5 x 5 cm so joints land on block edges.",
    "brick": "Red clay brick, running bond 4 x 15 per block, 10 mm recessed sandy mortar, flashing and pits.",
    "clay_tile": "Handmade terracotta quarry tile 25 cm square, wobbly grout lines, burn spots, waxed patchy sheen.",
    "quartz": "Polished white quartz slab per block (SFO quartz_white veins, re-seeded per block), eased arris.",
    "wool_white": "Chunky knit wool, cream: stitch-column relief, fuzzy fibre sheen, dye-lot variation per block.",
    "wool_grey": "Chunky knit wool, mid grey.",
    "glass": "Clear float glass with faint green and slight waviness; shadow rays pass (sun gets in).",
    "moss_block": "Living cushion moss (SFO moss_preserved relief, re-tinted to live greens).",
    "leaves": "Leaf-litter cut-out canopy block: 3 layers of overlapping leaves with holes (SFO plant_leaf shading + translucency).",
    "packed_earth": "Rammed earth: wavy compaction strata, pebbles, ochre/brown bands on walls; tamped floor on tops.",
    "iron": "Blackened wrought iron: hammer dimples, mill-scale patches, polished wear on the arrises, rare rust.",
    "lantern": "Glowing lantern block: blackened-iron frame + cross bars around warm frosted glass panes (emissive 2100 K).",
    "hearth": "Buff firebrick in running bond with soot clouds rising up the block (param soot).",
    "window_frame": "* Oiled dark-oak window timber (low-contrast grain, so cross-grain on mullions doesn't show), for V1's framed glass.",
    "window_frame_steel": "* Blackened steel window frame alternative (iron without dimples, wear or rust).",
    "leaf": "* Single-leaf material for real leaf cards/meshes (SFO plant_leaf in world space, no cut-out). Use for V1 leaf cards.",
    "soot": "* Velvety black soot/char for firebox walls and log ends.",
    "wax": "* Candle wax: ivory, subsurface, slightly glossy.",
    "candle_flame": "* Candle flame emission (blackbody 1850 K, param strength).",
    "plaster": "* Warm lime plaster, trowelled, soft clouding.",
    "embers": "* Glowing coal/ember bed (blackbody 900-1300 K emission under dark crust).",
    "air": "No material.",
}
BLOCK_IDS = [k for k in BLOCKS if k != "air"]
BLOCK_MATERIALS = {k: (None if k == "air" else PREFIX + k) for k in BLOCKS}


# =========================================================================== coordinates group
def _group_coords():
    g = bpy.data.node_groups.new("VX_BlockCoords", "ShaderNodeTree")
    g.description = ("World-space voxel coordinates: block cell = floor(P - N*2mm); face-plane UVW (walls: horizontal, z, "
                     "depth; floors: x, y, z); in-block local coords; per-block randoms; axis one-hot; edge distance.")
    for n, typ in (("Pos", "NodeSocketVector"), ("UVW", "NodeSocketVector"), ("Local", "NodeSocketVector"),
                   ("Cell", "NodeSocketVector"), ("Rand", "NodeSocketVector"), ("Axis", "NodeSocketVector"),
                   ("Sign", "NodeSocketFloat"), ("Edge", "NodeSocketFloat"), ("Macro", "NodeSocketFloat")):
        M._iface(g, n, "OUTPUT", typ)
    t = T(g)
    go = t.node("NodeGroupOutput")
    geo = t.node("ShaderNodeNewGeometry")
    Pp = geo.outputs["Position"]
    Nn = geo.outputs["True Normal"]
    cell = t.vmath("FLOOR", t.vmath("SUBTRACT", Pp, t.vmath("SCALE", Nn, scale=0.002)))
    x, y, z = t.sep(Pp)
    nx, ny, nz = t.sep(Nn)
    cx, cy, cz = t.sep(cell)
    ax, ay, az = t.absv(nx), t.absv(ny), t.absv(nz)
    is_z = t.math("GREATER_THAN", az, t.mx(ax, ay))
    is_x = t.mul(t.math("GREATER_THAN", ax, ay), t.sub(1.0, is_z))
    is_y = t.mul(t.sub(1.0, is_x), t.sub(1.0, is_z))
    u = t.lerp(t.lerp(x, y, is_x), x, is_z)
    v = t.lerp(z, y, is_z)
    w = t.lerp(t.lerp(y, x, is_x), z, is_z)
    cu = t.lerp(t.lerp(cx, cy, is_x), cx, is_z)
    cv = t.lerp(cz, cy, is_z)
    lu, lv = t.sub(u, cu), t.sub(v, cv)
    attr = t.node("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name="block_rand")
    _, rc = t.white(cell)
    r1, r2, r3 = t.sep(rc)
    r1 = t.fract(t.add(r1, attr.outputs["Fac"]))
    sgn = t.math("SIGN", t.add(t.add(t.mul(nx, is_x), t.mul(ny, is_y)), t.mul(nz, is_z)))
    edge = t.mn(t.mn(lu, t.sub(1.0, lu)), t.mn(lv, t.sub(1.0, lv)))
    mac, _ = t.noise(Pp, scale=0.35, detail=2.0, rough=0.5)
    t.link(Pp, go.inputs["Pos"])
    t.link(t.comb(u, v, w), go.inputs["UVW"])
    t.link(t.comb(lu, lv, 0.0), go.inputs["Local"])
    t.link(cell, go.inputs["Cell"])
    t.link(t.comb(r1, r2, r3), go.inputs["Rand"])
    t.link(t.comb(is_x, is_y, is_z), go.inputs["Axis"])
    t.link(sgn, go.inputs["Sign"])
    t.link(edge, go.inputs["Edge"])
    t.link(mac, go.inputs["Macro"])
    return g


class _C:
    """Convenient handles on the coords group inside one material."""

    def __init__(self, t):
        g = bpy.data.node_groups.get("VX_BlockCoords") or _group_coords()
        nd = t.node("ShaderNodeGroup")
        nd.node_tree = g
        nd.name = nd.label = "Block Coords"
        o = nd.outputs
        self.pos = o["Pos"]
        self.uvw = o["UVW"]
        self.u, self.v, self.w = t.sep(o["UVW"])
        self.lu, self.lv, _ = t.sep(o["Local"])
        self.cell = o["Cell"]
        self.r1, self.r2, self.r3 = t.sep(o["Rand"])
        self.is_x, self.is_y, self.is_z = t.sep(o["Axis"])
        self.sign = o["Sign"]
        self.edge = o["Edge"]
        self.macro = o["Macro"]


# =========================================================================== shared helpers
def _seam(t, edge, width):
    """Fake rounded arris (bevel) at block edges as a height (m, <= 0)."""
    k = t.sub(1.0, t.smooth(edge, 0.0, width))
    return t.mul(t.mul(k, k), t.mul(width, -0.8))


def _vor2(t, vec, scale, feature="F1", rand=1.0):
    nd = t.voronoi(vec, scale=scale, feature=feature, rand=rand)
    nd.voronoi_dimensions = "2D"
    return nd


def _pick(t, fac, cols):
    """Constant-interpolation palette pick (fac 0..1 -> one of cols)."""
    nd = t.node("ShaderNodeValToRGB")
    cr = nd.color_ramp
    cr.interpolation = "CONSTANT"
    while len(cr.elements) < len(cols):
        cr.elements.new(0.5)
    for i, (el, c) in enumerate(zip(cr.elements, cols)):
        el.position = i / len(cols)
        el.color = srgb(c)
    t.set(nd.inputs[0], fac)
    return nd.outputs[0]


def _disp(t, out, height, mat):
    d = t.node("ShaderNodeDisplacement")
    t.set(d.inputs["Height"], height)
    d.inputs["Midlevel"].default_value = 0.0
    d.inputs["Scale"].default_value = 1.0
    d.name = d.label = "param:displacement_scale (Scale)"
    t.link(d.outputs[0], out.inputs["Displacement"])
    mat.displacement_method = "BUMP"


def _running_bond(t, u, v, W, H, joint, offset=0.5):
    """Brick-style layout. Returns (col, row, lu, lv, edge_dist_m, mortar01)."""
    row = t.floor(t.div(v, H))
    odd = t.math("FLOORED_MODULO", row, 2.0)
    bu = t.add(u, t.mul(odd, offset * W))
    col = t.floor(t.div(bu, W))
    lu = t.sub(bu, t.mul(col, W))
    lv = t.sub(v, t.mul(row, H))
    ed = t.mn(t.mn(lu, t.sub(W, lu)), t.mn(lv, t.sub(H, lv)))
    jw = joint * 0.5
    mortar = t.sub(1.0, t.smooth(ed, jw * 0.85, jw * 1.15 + 0.0004))
    return col, row, lu, lv, ed, mortar


def _stone_surface(t, vec, color, seed, mottle=0.7, pores=1.0, fossils=0.8, grey="a19f9a", rough_depth=0.0012):
    """SFO_StoneTile used only for its limestone surface (huge tiles, no carving)."""
    st = t.group("SFO_StoneTile", Vector=t.vmath("ADD", vec, (1000.0, 1000.0, 0.0)), Tile_Width=20.0,
                 Tile_Height=20.0, Joint_Width=0.0, Facet_Amount=0.0, Facet_Depth=0.0, Seed=seed, Color=color,
                 Color_Variation=0.0, Mottle=mottle, Pores=pores, Fossils=fossils, Grey_Color=srgb(grey),
                 Roughness_Depth=rough_depth)
    st.name = st.label = "SFO stone surface"
    return st


def _relink(m, pred, new_socket):
    """Re-point every link leaving an output socket matching pred(node, socket) to new_socket."""
    nt = m.node_tree
    for lk in list(nt.links):
        if pred(lk.from_node, lk.from_socket):
            to = lk.to_socket
            nt.links.remove(lk)
            nt.links.new(new_socket, to)


def _library_copy(lib_name, new_name):
    """Fresh copy of a library material (so we can rebase its coordinates without touching the original)."""
    src = M.get(lib_name)
    m = src.copy()
    m.name = new_name
    return m


def _principled(m):
    return next(n for n in m.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")


def _output(m):
    return next(n for n in m.node_tree.nodes if n.bl_idname == "ShaderNodeOutputMaterial")


def _chain_normal(t, bsdf, height):
    """Add a bump on top of whatever is already plugged into bsdf Normal."""
    prev = bsdf.inputs["Normal"].links[0].from_socket if bsdf.inputs["Normal"].is_linked else None
    P(bsdf, Normal=t.bump(height, normal=prev))


# =========================================================================== materials
def _planks(name, light, dark, rough=0.55, coat=0.0, boards=5, streak=0.15, knot=0.12, ring=90.0):
    m, t, b, out = M._new_material(name)
    C = _C(t)
    bw = 1.0 / boards
    row = t.floor(t.div(C.v, bw))
    ja, jb, jc = t.rand3(C.cell, w=t.add(row, 0.37))
    has = t.math("LESS_THAN", ja, t.value("butt_joint_chance", 0.55))
    jp = t.add(0.22, t.mul(jb, 0.56))
    seg = t.mul(t.math("GREATER_THAN", C.lu, jp), has)
    seed = t.add(t.add(t.mul(C.r1, 97.0), t.mul(seg, 17.3)), t.value("seed", 0.0))
    wood = t.group("SFO_WoodGrain", Vector=C.uvw, Light_Color=t.rgb("light_color", srgb(light)),
                   Dark_Color=t.rgb("dark_color", srgb(dark)), Ring_Density=ring, Ring_Contrast=0.45,
                   Figure_Contrast=0.3, Pore_Strength=0.4, Seed=seed, Cathedral=0.7, Pith_Depth=0.06,
                   Board_Width=bw, Board_Length=0.0, Board_Tone_Variation=t.value("tone_variation", 0.1),
                   Board_Hue_Variation=0.006, Streak_Amount=streak, Knot_Amount=knot)
    wood.name = wood.label = "Wood Grain (params)"
    # seams: along boards every bw, butt joints, block ends
    fv = t.fract(t.div(C.v, bw))
    d_board = t.mul(t.mn(fv, t.sub(1.0, fv)), bw)
    d_butt = t.lerp(1.0, t.absv(t.sub(C.lu, jp)), has)
    d_end = t.mn(C.lu, t.sub(1.0, C.lu))
    d = t.mn(d_board, t.mn(d_butt, d_end))
    groove = t.sub(1.0, t.smooth(d, 0.0004, 0.0013))
    ease = t.sub(1.0, t.smooth(d, 0.0, 0.0035))
    h = t.add(t.mul(groove, -0.0015), t.mul(t.mul(ease, ease), -0.0005))
    # per-board-piece cupping (tiny) + tone
    pr, _, _ = t.rand3(C.cell, w=t.add(t.add(row, t.mul(seg, 0.5)), 5.0))
    lvb = t.sub(fv, 0.5)
    h = t.add(h, t.mul(t.mul(lvb, lvb), t.mul(pr, -0.0012)))
    col = t.scalec(wood.outputs["Color"], t.add(0.9, t.mul(pr, 0.2)))
    col = t.scalec(col, t.add(0.93, t.mul(C.macro, 0.14)))
    col = t.mixc(t.mul(groove, 0.85), col, srgb("1a1009"))
    P(b, Base_Color=col,
      Roughness=t.add(t.add(t.value("roughness", rough), t.mul(t.sub(pr, 0.5), 0.12)),
                      t.mul(wood.outputs["Height"], -0.1)),
      Specular_IOR_Level=0.45)
    if coat:
        P(b, Coat_Weight=coat, Coat_Roughness=0.3)
    h = t.add(h, _seam(t, C.edge, 0.004))
    P(b, Normal=t.bump(t.add(h, t.mul(wood.outputs["Height"], 0.00012))))
    m.diffuse_color = srgb(light)
    return m


def m_oak_planks(name):
    return _planks(name, "c09460", "8c6034")


def m_dark_planks(name):
    return _planks(name, "6a4a30", "2e1d12", rough=0.5, coat=0.15, streak=0.2, ring=80.0)


def _log(name, axis):
    m, t, b, out = M._new_material(name)
    C = _C(t)
    px, py, pz = t.sep(C.pos)
    if axis == "z":
        end, along = C.is_z, pz
        across = C.u
    elif axis == "x":
        end, along = C.is_x, px
        across = t.lerp(pz, py, C.is_z)
    else:
        end, along = C.is_y, py
        across = t.lerp(pz, px, C.is_z)
    seed = t.add(t.mul(C.r1, 53.0), t.value("seed", 0.0))
    light = t.rgb("light_color", srgb("b48a5c")); dark = t.rgb("dark_color", srgb("7a5634"))
    la = t.fract(across)                                        # 0..1 across the face
    # ---------------- side: hewn long grain
    wood = t.group("SFO_WoodGrain", Vector=t.comb(along, t.sub(la, 0.5), C.w), Light_Color=light, Dark_Color=dark,
                   Ring_Density=110.0, Ring_Contrast=0.35, Figure_Contrast=0.3, Pore_Strength=0.45, Seed=seed,
                   Cathedral=0.5, Pith_Depth=0.12, Board_Hue_Variation=0.004, Board_Width=0.0, Board_Length=0.0, Board_Tone_Variation=0.15,
                   Streak_Amount=0.25, Knot_Amount=0.35)
    wood.name = wood.label = "Wood Grain (params)"
    # adze scallops: shallow dips every ~9 cm along the axis, wobbly
    an, _ = t.noise(t.comb(t.mul(along, 2.0), t.mul(across, 6.0), C.w), scale=3.0, detail=2.0, w=seed)
    sc = t.fract(t.add(t.mul(along, 11.0), t.mul(an, 1.4)))
    adze = t.mul(t.mul(t.sub(sc, 0.5), t.sub(sc, 0.5)), -0.006)
    # seasoning checks: a few long dark cracks along the grain
    ck, _ = t.noise(t.comb(t.mul(along, 0.6), t.mul(across, 9.0), C.w), scale=2.5, detail=3.0, w=t.add(seed, 3.0))
    crack = t.sub(1.0, t.smooth(t.absv(t.sub(ck, 0.5)), 0.0, 0.006))
    cg, _ = t.noise(t.comb(t.mul(along, 1.5), across, C.w), scale=2.0, w=t.add(seed, 7.0))
    crack = t.mul(crack, t.smooth(cg, 0.45, 0.6))
    # bark wane along the face edges (across direction)
    wn, _ = t.noise(t.comb(t.mul(along, 3.0), across, C.w), scale=2.0, detail=3.0, w=t.add(seed, 9.0))
    bwid = t.mul(t.value("bark_amount", 0.5), t.mul(t.smooth(wn, 0.45, 0.8), 0.07))
    de = t.mn(la, t.sub(1.0, la))
    bark = t.sub(1.0, t.smooth(de, t.mul(bwid, 0.8), t.add(bwid, 0.004)))
    bv = _vor2(t, t.comb(t.mul(along, 1.0), t.mul(across, 7.0), 0.0), scale=9.0, feature="DISTANCE_TO_EDGE")
    fiss = t.sub(1.0, t.smooth(bv.outputs["Distance"], 0.0, 0.12))
    bcn, _ = t.noise(t.comb(along, across, C.w), scale=40.0, detail=3.0)
    bcol = t.mixc(t.mul(fiss, 0.7), t.scalec(srgb("5e5040"), t.add(0.7, t.mul(bcn, 0.6))), srgb("261d16"))
    side_col = t.mixc(t.mul(crack, 0.9), wood.outputs["Color"], srgb("20140a"))
    side_col = t.mixc(bark, side_col, bcol)
    side_h = t.add(t.add(adze, t.mul(crack, -0.004)), t.mul(wood.outputs["Height"], 0.0002))
    side_h = t.lerp(side_h, t.add(-0.003, t.mul(fiss, -0.006)), bark)
    # ---------------- end: rings around an off-centre pith
    pr1, pr2, _ = t.rand3(C.cell, w=13.0)
    lu2 = t.sub(C.lu, t.add(0.5, t.mul(t.sub(pr1, 0.5), 0.25)))
    lv2 = t.sub(C.lv, t.add(0.5, t.mul(t.sub(pr2, 0.5), 0.25)))
    ang = t.math("ARCTAN2", lv2, lu2)
    rr = t.math("SQRT", t.add(t.mul(lu2, lu2), t.mul(lv2, lv2)))
    wa, _ = t.noise(t.comb(t.mul(t.math("COSINE", ang), 1.5), t.mul(t.math("SINE", ang), 1.5), seed), scale=1.0, detail=3.0)
    rw = t.add(rr, t.mul(t.sub(wa, 0.5), t.mul(rr, 0.12)))
    rings = t.mul(rw, t.value("end_ring_density", 170.0))
    rn, _ = t.noise(t.comb(rings, 0.0, seed), scale=0.25, detail=2.0)
    ph = t.fract(t.add(rings, t.mul(rn, 2.0)))
    late = t.mul(t.smooth(ph, 0.55, 0.85), t.sub(1.0, t.smooth(ph, 0.9, 1.0)))
    # oak rays: thin radial lines
    rays_n, _ = t.noise(t.comb(t.mul(ang, 40.0), t.mul(rr, 4.0), seed), scale=1.0, detail=1.0)
    rays = t.smooth(rays_n, 0.7, 0.8)
    # radial checks: 2-3 wedge cracks from the pith
    cn, _ = t.noise(t.comb(t.mul(ang, 1.2), 0.0, seed), scale=2.0, detail=1.0)
    chk = t.mul(t.sub(1.0, t.smooth(t.absv(t.sub(cn, 0.5)), 0.0, t.add(0.002, t.mul(rr, 0.01)))),
                t.smooth(rr, 0.05, 0.25))
    saw, _ = t.noise(t.comb(t.mul(C.lu, 2.0), t.mul(C.lv, 60.0), seed), scale=4.0, detail=1.0)
    heart = t.sub(1.0, t.smooth(rr, 0.28, 0.4))                  # heartwood darker than sapwood
    end_col = t.mixc(t.clamp01(t.add(t.mul(late, 0.7), t.mul(heart, 0.35))), srgb("c9a575"), srgb("7f5a36"))
    end_col = t.mixc(t.mul(rays, 0.35), end_col, srgb("d8bb8c"))
    end_col = t.scalec(end_col, t.add(0.92, t.mul(saw, 0.12)))
    end_col = t.mixc(t.mul(chk, 0.95), end_col, srgb("1a1008"))
    # bark ring at the very edge of the end face where the side shows bark (rough continuity)
    end_h = t.add(t.add(t.mul(late, -0.0004), t.mul(chk, -0.006)), t.mul(saw, 0.0004))
    col = t.mixc(end, side_col, end_col)
    col = t.scalec(col, t.add(0.9, t.mul(C.r2, 0.2)))
    h = t.lerp(side_h, end_h, end)
    h = t.add(h, _seam(t, C.edge, 0.006))
    rough = t.lerp(t.lerp(0.6, 0.85, bark), 0.8, end)
    P(b, Base_Color=col, Roughness=rough, Specular_IOR_Level=0.4)
    P(b, Normal=t.bump(h))
    m.diffuse_color = srgb("a07a50")
    return m


def m_oak_log(name): return _log(name, "z")
def m_oak_log_x(name): return _log(name, "x")
def m_oak_log_y(name): return _log(name, "y")


def m_stone_rough(name):
    m, t, b, out = M._new_material(name)
    C = _C(t)
    seed = t.value("seed", 0.0)
    _, wc = t.noise(C.uvw, scale=3.0, detail=2.0, w=seed)
    wu, wv, _ = t.sep(wc)
    sz = t.value("stone_scale", 5.5)                               # stones per metre (~24 cm)
    q = t.comb(t.add(C.u, t.mul(t.sub(wu, 0.5), 0.09)), t.mul(t.add(C.v, t.mul(t.sub(wv, 0.5), 0.09)), 1.35), 0.0)
    ve = _vor2(t, q, scale=sz, feature="DISTANCE_TO_EDGE", rand=0.9)
    vf = _vor2(t, q, scale=sz, feature="F1", rand=0.9)
    dm = t.div(ve.outputs["Distance"], sz)                         # metres to the stone edge
    sr, sg, sb = t.sep(vf.outputs["Color"])
    jw = t.value("joint_width", 0.012)
    stone = t.smooth(dm, t.mul(jw, 0.3), t.add(t.mul(jw, 0.5), 0.018))
    # stone body: domed, faceted (knapped)
    dome = t.smooth(dm, 0.0, t.add(0.04, t.mul(sg, 0.05)))
    fac, _ = t.noise(t.comb(C.u, C.v, t.mul(sr, 30.0)), scale=7.0, detail=3.0, rough=0.5)
    hs = t.add(t.mul(dome, t.add(0.005, t.mul(sb, 0.008))), t.mul(t.sub(fac, 0.5), 0.008))
    mn_, _ = t.noise(C.uvw, scale=220.0, detail=3.0, rough=0.7)
    hm = t.add(-0.005, t.mul(mn_, 0.002))
    h = t.lerp(hm, hs, stone)
    pal = _pick(t, sr, ["c9bda4", "b19d7c", "a39d90", "c4ad88", "d2c7b0", "958d80", "bba57f", "a8916f"])
    surf = _stone_surface(t, C.uvw, t.scalec(pal, t.add(0.82, t.mul(sg, 0.3))), t.mul(sr, 31.0), mottle=0.8)
    # mortar: lime, sandy, darker in the recess
    mcol = t.scalec(srgb("bdb5a5"), t.add(0.85, t.mul(mn_, 0.3)))
    col = t.mixc(stone, mcol, surf.outputs["Color"])
    col = t.scalec(col, t.add(0.94, t.mul(C.macro, 0.12)))
    P(b, Base_Color=col, Roughness=t.lerp(0.95, surf.outputs["Roughness"], stone), Specular_IOR_Level=0.35)
    _disp(t, out, h, m)
    m.node_tree.nodes["param:displacement_scale (Scale)"].inputs["Scale"].default_value = 0.5
    P(b, Normal=t.bump(t.mul(surf.outputs["Height"], stone)))
    m.diffuse_color = srgb("b8ae9c")
    return m


def m_stone_smooth(name):
    m, t, b, out = M._new_material(name)
    C = _C(t)
    W, H = 0.5, 1.0 / 3.0
    col_i, row, lu, lv, ed, mortar = _running_bond(t, C.u, C.v, W, H, 0.003)
    r1, r2, r3 = t.rand3(t.comb(col_i, row, t.floor(C.w)), w=t.value("seed", 0.0))
    base = t.mixc(r1, t.rgb("color", srgb("d6cdb9")), srgb("c9bea6"))
    base = t.scalec(base, t.add(0.93, t.mul(r2, 0.14)))
    surf = _stone_surface(t, C.uvw, base, t.mul(r3, 41.0), mottle=0.45, pores=0.8, fossils=0.6, grey="aaa69c")
    # pillowed arris + joint recess
    arris = t.sub(1.0, t.smooth(ed, 0.0015, 0.008))
    h = t.add(t.mul(t.mul(arris, arris), -0.0025), t.mul(mortar, -0.003))
    # claw-chisel tooling: fine diagonal striations, direction per stone
    th = t.mul(t.sub(r3, 0.5), 1.2)
    dirv = t.add(t.mul(lu, t.math("COSINE", t.add(th, 0.8))), t.mul(lv, t.math("SINE", t.add(th, 0.8))))
    tn, _ = t.noise(t.comb(lu, lv, r1), scale=12.0, detail=2.0)
    tool = t.math("SINE", t.add(t.mul(dirv, 420.0), t.mul(tn, 6.0)))
    h = t.add(h, t.mul(tool, 0.00012))
    col = t.mixc(t.mul(mortar, 0.9), surf.outputs["Color"], srgb("bdb4a2"))
    col = t.scalec(col, t.add(0.95, t.mul(C.macro, 0.1)))
    P(b, Base_Color=col, Roughness=t.add(surf.outputs["Roughness"], -0.04), Specular_IOR_Level=0.35)
    P(b, Normal=t.bump(t.add(t.add(h, surf.outputs["Height"]), _seam(t, C.edge, 0.003))))
    m.diffuse_color = srgb("d2c8b4")
    return m


def m_stone_carved(name):
    m = _library_copy("stone_tile_sculpted", name)
    t = T(m.node_tree)
    C = _C(t)
    _relink(m, lambda n, s: n.bl_idname == "ShaderNodeGroup" and n.node_tree and
            n.node_tree.name.startswith("SFO_BoxCoords") and s.name == "UVW", C.uvw)
    st = m.node_tree.nodes["Stone Tile (params)"]
    st.inputs["Tile Width"].default_value = 0.125              # 8 per block: joints land on block edges
    st.inputs["Tile Height"].default_value = 0.05              # 20 per block
    st.inputs["Column Offset"].default_value = 0.0             # keep rows aligned so block edges are joints
    b = _principled(m)
    _chain_normal(t, b, _seam(t, C.edge, 0.003))
    return m


def m_brick(name):
    m, t, b, out = M._new_material(name)
    C = _C(t)
    W, H, J = 0.25, 1.0 / 15.0, 0.01
    col_i, row, lu, lv, ed, mortar = _running_bond(t, C.u, C.v, W, H, J)
    seed = t.value("seed", 0.0)
    r1, r2, r3 = t.rand3(t.comb(col_i, row, t.floor(C.w)), w=seed)
    pal = _pick(t, r1, ["8a4430", "9a5038", "763a2a", "a35f44", "6a3326", "8f4a35", "a86a4e", "7f4535"])
    # flashing: darker, browner ends on some bricks
    du = t.sub(t.div(lu, W), 0.5)
    flash = t.mul(t.smooth(t.absv(du), 0.25, 0.5), t.math("GREATER_THAN", r2, 0.6))
    col = t.mixc(t.mul(flash, 0.6), pal, srgb("3e1d14"))
    sn, _ = t.noise(C.uvw, scale=120.0, detail=4.0, rough=0.6, w=seed)
    cl, _ = t.noise(C.uvw, scale=9.0, detail=3.0, w=t.add(seed, 3.0))
    col = t.scalec(col, t.add(0.75, t.add(t.mul(sn, 0.25), t.mul(cl, 0.25))))
    # pits + dark fire specks
    pv = t.voronoi(C.uvw, scale=160.0, feature="F1")
    pr_, _, _ = t.sep(pv.outputs["Color"])
    pit = t.mul(t.sub(1.0, t.smooth(pv.outputs["Distance"], 0.08, 0.2)), t.math("GREATER_THAN", pr_, 0.82))
    col = t.mixc(t.mul(pit, 0.7), col, srgb("2b140d"))
    # brick face: slightly pillowed, sandy
    pil = t.smooth(ed, J * 0.5, J * 0.5 + 0.006)
    hb = t.add(t.mul(pil, 0.002), t.add(t.mul(t.sub(sn, 0.5), 0.0012), t.mul(pit, -0.0015)))
    hb = t.add(hb, t.mul(t.sub(r3, 0.5), 0.002))                     # bricks not perfectly flush
    mn_, _ = t.noise(C.uvw, scale=300.0, detail=3.0, rough=0.7)
    hm = t.add(t.value("mortar_recess", -0.006), t.mul(mn_, 0.0012))
    h = t.lerp(hb, hm, mortar)
    mcol = t.scalec(srgb("aca395"), t.add(0.75, t.mul(mn_, 0.35)))
    col = t.mixc(mortar, col, mcol)
    col = t.scalec(col, t.add(0.94, t.mul(C.macro, 0.12)))
    P(b, Base_Color=col, Roughness=t.add(0.82, t.mul(mortar, 0.12)), Specular_IOR_Level=0.35)
    _disp(t, out, h, m)
    m.diffuse_color = srgb("8e4430")
    return m


def m_clay_tile(name):
    m, t, b, out = M._new_material(name)
    C = _C(t)
    seed = t.value("seed", 0.0)
    _, wc = t.noise(C.uvw, scale=4.0, detail=2.0, w=seed)
    wu, wv, _ = t.sep(wc)
    S = t.value("tile_size", 0.25)
    u = t.add(C.u, t.mul(t.sub(wu, 0.5), 0.006)); v = t.add(C.v, t.mul(t.sub(wv, 0.5), 0.006))
    iu, iv = t.floor(t.div(u, S)), t.floor(t.div(v, S))
    lu, lv = t.sub(u, t.mul(iu, S)), t.sub(v, t.mul(iv, S))
    ed = t.mn(t.mn(lu, t.sub(S, lu)), t.mn(lv, t.sub(S, lv)))
    jw = 0.003
    grout = t.sub(1.0, t.smooth(ed, jw * 0.8, jw * 1.2 + 0.0004))
    r1, r2, r3 = t.rand3(t.comb(iu, iv, t.floor(C.w)), w=seed)
    pal = _pick(t, r1, ["a8603e", "9a5434", "b4704c", "8c4a2e", "aa6a48", "965a3c"])
    cl, _ = t.noise(C.uvw, scale=6.0, detail=4.0, rough=0.6, w=t.add(seed, r2))
    col = t.scalec(pal, t.add(0.72, t.mul(cl, 0.45)))
    burn, _ = t.noise(C.uvw, scale=14.0, detail=3.0, w=t.add(seed, 7.0))
    col = t.mixc(t.mul(t.smooth(burn, 0.62, 0.75), t.mul(r3, 0.7)), col, srgb("4a2215"))
    lime, _ = t.noise(C.uvw, scale=40.0, detail=2.0, w=t.add(seed, 11.0))
    col = t.mixc(t.mul(t.smooth(lime, 0.72, 0.8), 0.3), col, srgb("d9b48e"))   # efflorescence/lighter spots
    edge = t.smooth(ed, jw, jw + 0.008)
    tn, _ = t.noise(C.uvw, scale=70.0, detail=3.0, w=seed)
    ht = t.add(t.mul(t.powr(edge, 0.5), 0.0025), t.mul(t.sub(tn, 0.5), 0.0008))
    ht = t.add(ht, t.mul(t.sub(r2, 0.5), 0.0015))
    h = t.lerp(ht, -0.004, grout)
    col = t.mixc(grout, col, srgb("8c8277"))
    wax, _ = t.noise(C.uvw, scale=3.0, detail=3.0, w=t.add(seed, 5.0))
    rough = t.lerp(t.add(0.32, t.mul(wax, 0.35)), 0.9, grout)
    P(b, Base_Color=col, Roughness=rough, Specular_IOR_Level=0.45)
    _disp(t, out, h, m)
    m.diffuse_color = srgb("b0603a")
    return m


def m_quartz(name):
    m = _library_copy("quartz_white", name)
    t = T(m.node_tree)
    C = _C(t)
    off = t.vmath("SCALE", t.vmath("SUBTRACT", t.comb(C.r1, C.r2, C.r3), (0.5, 0.5, 0.5)), scale=40.0)
    _relink(m, lambda n, s: n.bl_idname == "ShaderNodeTexCoord" and s.name == "Object",
            t.vmath("ADD", C.pos, off))
    b = _principled(m)
    _chain_normal(t, b, _seam(t, C.edge, 0.003))
    return m


def _wool(name, color, color2):
    m, t, b, out = M._new_material(name)
    C = _C(t)
    sw = t.value("stitch_width", 0.04)
    sh = t.value("stitch_height", 0.03)
    cu = t.div(C.u, sw)
    fu = t.sub(t.fract(cu), 0.5)
    afu = t.absv(fu)
    rowc = t.add(t.div(C.v, sh), t.mul(afu, 1.6))                 # V-shaped (chevron) stitch rows
    fv = t.sub(t.fract(rowc), 0.5)
    ex = t.div(t.sub(afu, 0.25), 0.17)
    ey = t.div(t.sub(fv, t.mul(t.sub(afu, 0.25), 1.2)), 0.75)
    d = t.math("SQRT", t.add(t.mul(ex, ex), t.mul(ey, ey)))
    lobe = t.sub(1.0, t.smooth(d, 0.35, 1.05))
    # plied yarn twist across each lobe
    tw = t.math("SINE", t.add(t.mul(t.add(t.mul(fu, 3.0), fv), 18.0), 0.0))
    fuzz, _ = t.noise(C.uvw, scale=900.0, detail=3.0, rough=0.7)
    fuzz2, _ = t.noise(t.comb(C.u, t.mul(C.v, 0.3), C.w), scale=250.0, detail=2.0)
    knit = t.value("knit", 1.0)
    h = t.mul(t.add(t.mul(lobe, 0.008), t.mul(t.mul(tw, lobe), 0.0003)), knit)
    h = t.add(h, t.add(t.mul(fuzz, 0.0003), t.mul(fuzz2, 0.0004)))
    lot = t.add(0.94, t.mul(C.r1, 0.1))                              # dye lot per block
    c = t.mixc(t.smooth(fuzz2, 0.3, 0.8), t.rgb("color", srgb(color)), srgb(color2))
    c = t.scalec(c, t.mul(lot, t.add(0.75, t.mul(lobe, t.mul(knit, 0.3)))))
    c = t.scalec(c, t.add(0.95, t.mul(C.macro, 0.1)))
    P(b, Base_Color=c, Roughness=0.95, Sheen_Weight=0.8, Sheen_Roughness=0.45, Specular_IOR_Level=0.25,
      Subsurface_Weight=0.15, Subsurface_Radius=(0.01, 0.008, 0.006), Subsurface_Scale=0.01)
    P(b, Normal=t.bump(t.add(h, _seam(t, C.edge, 0.012))))
    m.diffuse_color = srgb(color)
    return m


def m_wool_white(name): return _wool(name, "e6e1d4", "d8d1c0")
def m_wool_grey(name): return _wool(name, "8a8985", "75746f")


def m_glass(name):
    m, t, b, out = M._new_material(name)
    C = _C(t)
    wv, _ = t.noise(t.comb(C.u, t.mul(C.v, 0.3), C.w), scale=3.0, detail=2.0)
    P(b, Base_Color=t.rgb("tint", (0.95, 0.99, 0.97, 1.0)), Roughness=0.0, Transmission_Weight=1.0, IOR=1.52)
    P(b, Normal=t.bump(t.mul(wv, t.mul(t.value("waviness", 1.0), 0.0004))))
    # shadow rays pass straight through so sun/sky light enters (no caustics needed)
    lp = t.node("ShaderNodeLightPath")
    tr = t.node("ShaderNodeBsdfTransparent")
    t.set(tr.inputs["Color"], (0.92, 0.97, 0.94, 1.0))
    mix = t.node("ShaderNodeMixShader")
    t.set(mix.inputs[0], t.mul(lp.outputs["Is Shadow Ray"], t.value("shadow_transparent", 1.0)))
    t.link(b.outputs[0], mix.inputs[1]); t.link(tr.outputs[0], mix.inputs[2])
    t.link(mix.outputs[0], out.inputs["Surface"])
    m.diffuse_color = (0.8, 0.9, 0.9, 0.3)
    return m


def m_moss_block(name):
    m = _library_copy("moss_preserved", name)
    t = T(m.node_tree)
    C = _C(t)
    off = t.vmath("SCALE", t.comb(C.r1, C.r2, C.r3), scale=7.0)
    _relink(m, lambda n, s: n.bl_idname == "ShaderNodeTexCoord" and s.name == "Object", t.vmath("ADD", C.pos, off))
    nds = m.node_tree.nodes
    nds["param:dark_color"].outputs[0].default_value = srgb("3a5c1f")
    nds["param:tip_color"].outputs[0].default_value = srgb("94b040")
    nds["param:clump_scale"].outputs[0].default_value = 0.8
    return m


def m_leaves(name):
    m = _library_copy("plant_leaf", name)
    t = T(m.node_tree)
    C = _C(t)
    leaf = None
    cov = None
    # three layers of leaves (2D voronoi cells, one leaf per cell, random angle/size)
    for i, (sc, off) in enumerate(((13.0, (0.0, 0.0)), (11.0, (0.31, 0.57)), (15.0, (0.73, 0.19)))):
        vec = t.comb(t.add(C.u, off[0]), t.add(C.v, off[1]), 0.0)
        vo = _vor2(t, vec, scale=sc, feature="F1", rand=0.85)
        px, py, _ = t.sep(t.vmath("SUBTRACT", vec, vo.outputs["Position"]))
        rr, rg, rb = t.sep(vo.outputs["Color"])
        ang = t.mul(rr, 6.283)
        ca, sa = t.math("COSINE", ang), t.math("SINE", ang)
        x = t.add(t.mul(px, ca), t.mul(py, sa))
        y = t.sub(t.mul(py, ca), t.mul(px, sa))
        hl = t.div(t.add(0.55, t.mul(rg, 0.35)), sc)                 # half length (m)
        hw = t.mul(hl, 0.42)
        xn = t.div(x, hl)
        s = t.add(t.div(t.absv(y), t.mul(hw, t.mx(t.sub(1.0, t.mul(xn, xn)), 0.001))), 0.0)
        inside = t.mul(t.math("LESS_THAN", s, 1.0), t.math("LESS_THAN", t.absv(xn), 1.0))
        mid = t.mul(t.sub(1.0, t.smooth(t.absv(y), 0.0, 0.0012)), inside)
        rnd = t.fract(t.add(rb, t.mul(C.r1, 3.3)))
        if cov is None:
            cov, leaf, ribs = inside, rnd, mid
        else:
            nxt = t.mul(inside, t.sub(1.0, cov))
            leaf = t.lerp(leaf, rnd, nxt)
            ribs = t.lerp(ribs, mid, nxt)
            cov = t.mx(cov, inside)
    _relink(m, lambda n, s: n.bl_idname == "ShaderNodeNewGeometry" and s.name == "Random Per Island", leaf)
    _relink(m, lambda n, s: n.bl_idname == "ShaderNodeTexCoord" and s.name == "Object", C.pos)
    b = _principled(m)
    _chain_normal(t, b, t.mul(ribs, -0.0004))
    out = _output(m)
    surf = out.inputs["Surface"].links[0].from_socket
    tr = t.node("ShaderNodeBsdfTransparent")
    mix = t.node("ShaderNodeMixShader")
    t.set(mix.inputs[0], cov)
    t.link(tr.outputs[0], mix.inputs[1]); t.link(surf, mix.inputs[2])
    t.link(mix.outputs[0], out.inputs["Surface"])
    m.node_tree.nodes["param:base_color"].outputs[0].default_value = srgb("34561f")
    m.node_tree.nodes["param:variation"].outputs[0].default_value = 0.7
    return m


def m_packed_earth(name):
    m, t, b, out = M._new_material(name)
    C = _C(t)
    seed = t.value("seed", 0.0)
    wn, _ = t.noise(t.comb(t.mul(C.u, 0.6), C.v, C.w), scale=2.0, detail=3.0, w=seed)
    vv = t.add(C.v, t.mul(t.sub(wn, 0.5), 0.05))
    lift = t.floor(t.div(vv, 0.13))
    l1, l2, l3 = t.rand3(t.comb(lift, 3.0, 0.0), w=seed)
    band = _pick(t, l1, ["a37c52", "8e6a45", "b58e60", "7f6447", "9a7650", "ab8a66"])
    fine = t.math("SINE", t.mul(vv, 260.0))
    fn, _ = t.noise(t.comb(t.mul(C.u, 0.3), t.mul(vv, 6.0), C.w), scale=20.0, detail=3.0, w=seed)
    wall = t.scalec(band, t.add(0.85, t.add(t.mul(fine, 0.03), t.mul(fn, 0.2))))
    # compaction line at the bottom of each lift (denser, darker)
    lp = t.fract(t.div(vv, 0.13))
    cline = t.sub(1.0, t.smooth(lp, 0.0, 0.05))
    wall = t.scalec(wall, t.sub(1.0, t.mul(cline, 0.18)))
    # tamped floor on top faces: no strata, darker, burnished patches
    tn, _ = t.noise(C.uvw, scale=5.0, detail=4.0, w=t.add(seed, 3.0))
    floorc = t.scalec(srgb("7a5c3e"), t.add(0.8, t.mul(tn, 0.35)))
    col = t.mixc(C.is_z, wall, floorc)
    # pebbles and grit
    pv = t.voronoi(C.uvw, scale=45.0, feature="F1")
    pr_, pg, _ = t.sep(pv.outputs["Color"])
    peb = t.mul(t.sub(1.0, t.smooth(pv.outputs["Distance"], t.mul(pg, 0.15), t.add(t.mul(pg, 0.15), 0.12))),
                t.math("LESS_THAN", pr_, 0.1))
    col = t.mixc(peb, col, _pick(t, pg, ["6f675c", "857a68", "5a544c", "8f7f66"]))
    grit, _ = t.noise(C.uvw, scale=500.0, detail=2.0)
    h = t.add(t.add(t.mul(peb, 0.002), t.mul(t.sub(grit, 0.5), 0.0006)), t.mul(fine, 0.0002))
    h = t.add(h, t.mul(cline, -0.0008))
    col = t.scalec(col, t.add(0.94, t.mul(C.macro, 0.12)))
    rough = t.lerp(0.93, t.add(0.55, t.mul(tn, 0.35)), C.is_z)
    P(b, Base_Color=col, Roughness=rough, Specular_IOR_Level=0.3)
    P(b, Normal=t.bump(t.add(h, _seam(t, C.edge, 0.01))))
    m.diffuse_color = srgb("957250")
    return m


def _iron_bsdf(t, b, C, wear_edge=True):
    seed = t.value("seed", 0.0)
    hv = t.voronoi(C.uvw, scale=t.value("hammer_scale", 55.0), feature="F1", rand=0.9)
    dimple = t.powr(t.smooth(hv.outputs["Distance"], 0.0, 0.7), 2.0)
    scale_n, _ = t.noise(C.uvw, scale=9.0, detail=4.0, rough=0.6, w=seed)
    mill = t.smooth(scale_n, 0.45, 0.62)
    rust_n, _ = t.noise(C.uvw, scale=18.0, detail=4.0, w=t.add(seed, 5.0))
    rust = t.mul(t.smooth(rust_n, 0.72, 0.8), t.value("rust", 0.6))
    wear = t.sub(1.0, t.smooth(C.edge, 0.0, 0.012)) if wear_edge else 0.0
    base = t.mixc(mill, srgb("3a3835"), srgb("1c1b1a"))
    base = t.mixc(wear, base, srgb("8a8680"))
    base = t.mixc(rust, base, srgb("5a2e17"))
    metal = t.mul(t.sub(1.0, rust), 0.9)
    rough = t.add(t.add(t.lerp(0.42, 0.62, mill), t.mul(wear, -0.15)), t.mul(rust, 0.3))
    P(b, Base_Color=base, Metallic=metal, Roughness=rough)
    h = t.add(t.mul(dimple, 0.0006), t.mul(mill, 0.00015))
    return h


def m_iron(name):
    m, t, b, out = M._new_material(name)
    C = _C(t)
    h = _iron_bsdf(t, b, C)
    P(b, Normal=t.bump(t.add(h, _seam(t, C.edge, 0.003))))
    m.diffuse_color = srgb("2a2927")
    return m


def m_window_frame(name):
    m, t, b, out, wood = M._wood_material(name, "5e4430", "3a281a", ring=100, ring_c=0.25, fig_c=0.2, pore=0.3,
                                          rough=0.45, coat=0.2, tint_var=0.05, hue_var=0.005)
    return m


def m_leaf(name):
    m = _library_copy("plant_leaf", name)
    t = T(m.node_tree)
    C = _C(t)
    _relink(m, lambda n, s: n.bl_idname == "ShaderNodeTexCoord" and s.name == "Object", C.pos)
    return m


def m_soot(name):
    m, t, b, out = M._new_material(name)
    C = _C(t)
    n, _ = t.noise(C.uvw, scale=30.0, detail=5.0, rough=0.7)
    P(b, Base_Color=t.scalec(srgb("161412"), t.add(0.7, t.mul(n, 0.6))), Roughness=1.0, Specular_IOR_Level=0.15,
      Sheen_Weight=0.3, Sheen_Roughness=0.6)
    P(b, Normal=t.bump(t.mul(n, 0.0008)))
    m.diffuse_color = srgb("161412")
    return m


def m_wax(name):
    m, t, b, out = M._new_material(name)
    C = _C(t)
    n, _ = t.noise(C.uvw, scale=80.0, detail=3.0)
    P(b, Base_Color=srgb("efe4cc"), Roughness=t.add(0.3, t.mul(n, 0.15)), Subsurface_Weight=0.6,
      Subsurface_Radius=(0.012, 0.007, 0.004), Subsurface_Scale=0.5, Specular_IOR_Level=0.45)
    P(b, Normal=t.bump(t.mul(n, 0.0002)))
    m.diffuse_color = srgb("efe4cc")
    return m


def m_candle_flame(name):
    m, t, b, out = M._new_material(name)
    bb = t.node("ShaderNodeBlackbody")
    t.set(bb.inputs[0], t.value("temperature_K", 1850.0))
    em = t.node("ShaderNodeEmission")
    t.link(bb.outputs[0], em.inputs["Color"])
    t.set(em.inputs["Strength"], t.value("strength", 30.0))
    t.link(em.outputs[0], out.inputs["Surface"])
    m.diffuse_color = (1.0, 0.6, 0.25, 1.0)
    return m


def m_window_frame_steel(name):
    m, t, b, out = M._new_material(name)
    C = _C(t)
    h = _iron_bsdf(t, b, C, wear_edge=False)
    m.node_tree.nodes["param:hammer_scale"].outputs[0].default_value = 25.0
    m.node_tree.nodes["param:rust"].outputs[0].default_value = 0.0
    P(b, Normal=t.bump(t.mul(h, 0.3)))
    m.diffuse_color = srgb("222120")
    return m


def m_lantern(name):
    m, t, b, out = M._new_material(name)
    C = _C(t)
    fw = t.value("frame_width", 0.09)
    bar = t.value("bar_width", 0.03)
    dmid = t.mn(t.absv(t.sub(C.lu, 0.5)), t.absv(t.sub(C.lv, 0.5)))
    frame = t.clamp01(t.add(t.sub(1.0, t.smooth(C.edge, fw, t.add(fw, 0.002))),
                            t.sub(1.0, t.smooth(dmid, t.mul(bar, 0.5), t.add(t.mul(bar, 0.5), 0.002)))))
    h = _iron_bsdf(t, b, C, wear_edge=True)
    # glass pane: warm frosted, lit from inside (brightest in the centre of each pane)
    gl = t.node("ShaderNodeBsdfPrincipled")
    gn, _ = t.noise(C.uvw, scale=60.0, detail=2.0)
    P(gl, Base_Color=srgb("f3e2c2"), Roughness=0.35, Transmission_Weight=0.6, IOR=1.5)
    bb = t.node("ShaderNodeBlackbody")
    t.set(bb.inputs[0], t.value("temperature_K", 2100.0))
    r = t.math("SQRT", t.add(t.mul(t.sub(C.lu, 0.5), t.sub(C.lu, 0.5)), t.mul(t.sub(C.lv, 0.5), t.sub(C.lv, 0.5))))
    glow = t.add(0.35, t.mul(t.sub(1.0, t.smooth(r, 0.0, 0.7)), 0.65))
    P(gl, Emission_Color=bb.outputs[0], Emission_Strength=t.mul(t.mul(glow, t.value("strength", 1.5)),
                                                                   t.add(0.9, t.mul(gn, 0.2))))
    mix = t.node("ShaderNodeMixShader")
    t.set(mix.inputs[0], frame)
    t.link(gl.outputs[0], mix.inputs[1]); t.link(b.outputs[0], mix.inputs[2])
    t.link(mix.outputs[0], out.inputs["Surface"])
    nb = t.bump(t.add(t.mul(h, frame), t.add(t.mul(frame, 0.002), _seam(t, C.edge, 0.004))))
    P(b, Normal=nb)
    P(gl, Normal=nb)
    m.diffuse_color = (1.0, 0.7, 0.4, 1.0)
    return m


def m_hearth(name):
    m, t, b, out = M._new_material(name)
    C = _C(t)
    W, H, J = 0.25, 1.0 / 13.0, 0.006
    col_i, row, lu, lv, ed, mortar = _running_bond(t, C.u, C.v, W, H, J)
    seed = t.value("seed", 0.0)
    r1, r2, r3 = t.rand3(t.comb(col_i, row, t.floor(C.w)), w=seed)
    pal = _pick(t, r1, ["cfae78", "c09a62", "d8bd8f", "b88f5c", "c9a46e"])
    sn, _ = t.noise(C.uvw, scale=150.0, detail=4.0, rough=0.6)
    col = t.scalec(pal, t.add(0.85, t.mul(sn, 0.25)))
    sp = t.voronoi(C.uvw, scale=260.0, feature="F1")
    spr, _, _ = t.sep(sp.outputs["Color"])
    spk = t.mul(t.sub(1.0, t.smooth(sp.outputs["Distance"], 0.05, 0.15)), t.math("GREATER_THAN", spr, 0.85))
    col = t.mixc(t.mul(spk, 0.8), col, srgb("3a2a1c"))                 # iron specks
    col = t.mixc(mortar, col, srgb("9e978a"))
    # soot: rises up the block, cloudy, heavier over joints
    so, _ = t.noise(t.comb(C.u, t.mul(C.v, 0.5), C.w), scale=3.0, detail=5.0, rough=0.6, w=seed)
    soot = t.clamp01(t.mul(t.add(t.mul(t.smooth(C.lv, 0.0, 1.0), 0.25), t.sub(so, 0.4)),
                           t.mul(t.value("soot", 0.8), 1.6)))
    soot = t.clamp01(t.add(soot, t.mul(mortar, t.mul(soot, 0.3))))
    col = t.mixc(soot, col, srgb("151210"))
    pil = t.smooth(ed, J * 0.5, J * 0.5 + 0.004)
    h = t.lerp(-0.004, t.add(t.mul(pil, 0.0012), t.mul(t.sub(sn, 0.5), 0.0008)), t.sub(1.0, mortar))
    P(b, Base_Color=col, Roughness=t.add(0.85, t.mul(soot, 0.12)), Specular_IOR_Level=0.3)
    _disp(t, out, h, m)
    m.diffuse_color = srgb("b8955f")
    return m


def m_plaster(name):
    m, t, b, out = M._new_material(name)
    C = _C(t)
    seed = t.value("seed", 0.0)
    tr, _ = t.noise(t.comb(C.u, t.mul(C.v, 0.6), C.w), scale=4.0, detail=4.0, rough=0.55, w=seed)
    tr2, _ = t.noise(t.comb(t.mul(C.u, 1.6), C.v, C.w), scale=11.0, detail=3.0, w=t.add(seed, 2.0))
    sand, _ = t.noise(C.uvw, scale=700.0, detail=2.0)
    cl, _ = t.noise(C.uvw, scale=1.5, detail=4.0, w=t.add(seed, 5.0))
    col = t.scalec(t.rgb("color", srgb("e4dccb")), t.add(0.92, t.add(t.mul(cl, 0.1), t.mul(tr2, 0.04))))
    h = t.add(t.add(t.mul(tr, 0.0015), t.mul(t.smooth(tr2, 0.55, 0.7), 0.0004)), t.mul(sand, 0.00012))
    P(b, Base_Color=col, Roughness=t.add(0.78, t.mul(tr2, 0.12)), Specular_IOR_Level=0.3)
    P(b, Normal=t.bump(h))
    m.diffuse_color = srgb("e4dccb")
    return m


def m_embers(name):
    m, t, b, out = M._new_material(name)
    C = _C(t)
    vo = t.voronoi(C.uvw, scale=t.value("lump_scale", 18.0), feature="DISTANCE_TO_EDGE")
    crack = t.sub(1.0, t.smooth(vo.outputs["Distance"], 0.0, 0.05))
    hot, _ = t.noise(C.uvw, scale=4.0, detail=3.0, w=t.value("seed", 0.0))
    heat = t.clamp01(t.mul(t.add(t.mul(crack, 0.8), 0.2), t.smooth(hot, 0.3, 0.7)))
    bb = t.node("ShaderNodeBlackbody")
    t.set(bb.inputs[0], t.add(850.0, t.mul(heat, 450.0)))
    crust = t.mixc(t.smooth(hot, 0.3, 0.7), srgb("1a1714"), srgb("5c5650"))    # char + grey ash
    P(b, Base_Color=crust, Roughness=0.95, Emission_Color=bb.outputs[0],
      Emission_Strength=t.mul(t.powr(heat, 3.0), t.value("strength", 3.0)))
    P(b, Normal=t.bump(t.mul(t.sub(1.0, crack), 0.006)))
    m.diffuse_color = (0.8, 0.3, 0.1, 1.0)
    return m


_BUILDERS = {k: globals()["m_" + k] for k in BLOCK_IDS}


# =========================================================================== API
def get(block_id, axis=None):
    """Material for a block id (created once, then reused by name). axis='x'/'y' picks the beam variant
    of oak_log. Returns None for air."""
    if block_id in (None, "air", "."):
        return None
    if block_id == "oak_log" and axis in ("x", "y"):
        block_id = f"oak_log_{axis}"
    if block_id not in _BUILDERS:
        raise KeyError(f"unknown block id {block_id!r}; choose from BLOCK_IDS")
    name = PREFIX + block_id
    m = bpy.data.materials.get(name)
    if m is None:
        m = _BUILDERS[block_id](name)
        m.name = name
    return m


def build_all():
    return {k: get(k) for k in BLOCK_IDS}


def set_param(block_id, param, value):
    """Change a param:<name> node of a block material (e.g. set_param('hearth', 'soot', 0.3))."""
    m = get(block_id)
    nd = m.node_tree.nodes.get(f"param:{param}")
    if nd is None:
        raise KeyError(f"{m.name} has no param:{param}")
    nd.outputs[0].default_value = value
    return m


DISPLACE_IDS = ("stone_rough", "brick", "clay_tile", "hearth", "moss_block", "stone_carved")


def true_displacement(obj, block_id, edge_length=0.003, scale=1.0):
    """Hero close-up: give obj a displaced copy of the block material + adaptive subdivision.
    Only meaningful for DISPLACE_IDS (mortar/rubble/moss). Cubes need a geometry bevel (V1 does 3-6 mm) or the
    displaced edges open small cracks at block corners."""
    base = get(block_id)
    dname = base.name + "_disp"
    m = bpy.data.materials.get(dname)
    if m is None:
        m = base.copy(); m.name = dname
        m.displacement_method = "BOTH"
        for nd in m.node_tree.nodes:
            if nd.type == "DISPLACEMENT":
                nd.inputs["Scale"].default_value *= scale
    for i, ms in enumerate(obj.data.materials):
        if ms is base:
            obj.data.materials[i] = m
    mod = obj.modifiers.get("VX_Disp") or obj.modifiers.new("VX_Disp", "SUBSURF")
    mod.subdivision_type = "SIMPLE"
    mod.use_adaptive_subdivision = True
    mod.adaptive_space = "OBJECT"
    mod.adaptive_object_edge_length = edge_length
    return m
