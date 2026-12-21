"""main_cube_bookcase.py - M21: the wood box-grid bookcase of the bar zone (SFO Club main room, IMG_4990).

What it is (read from IMG_4990)
-------------------------------
* A long, low wall unit (~4.2 m x ~1.7 m to the planter top, + the fern crown) that faces the bar zone, next to
  the dark ribbed-tile column. Its face is a MOSAIC of open wood boxes of different sizes (about 0.3-1.3 m wide,
  0.3-0.75 m tall). The boxes are stacked like real separate cubes: every box has its own ~25 mm walls, so where
  two boxes meet the frame line is doubled (~50 mm) with a hairline reveal between them, and the rows do NOT line
  up from one stack to the next (the photo's left stack has three rows, the stack under the "SFO" box has a tall
  box beside two short ones, and so on).
* Box walls are a warm honey/orange veneer (cherry/anigre-like, satin), the grain wrapping round each box; the
  front edges show as clean banded edges with mitred corners. The BACK inside each box is inset and is a different,
  paler grey-beige rift veneer with fine vertical stripes.
* Above the boxes is a ~0.42 m PLINTH WALL in the same pale rift veneer (vertical grain, slip-matched leaves). It
  is the front of a planter: the fern crown (M20) grows out of a trough on top.
* It stands on a dark recessed toe kick.

How it is modelled (real joinery, no bump for the structure)
------------------------------------------------------------
* Box layout: by default LAYOUT_4990, read box by box off IMG_4990 (stretched to the grid). layout="packed" uses a
  seeded guillotine packing instead (bays first, then bands, then splits, with a chance of tall boxes spanning two
  bands) for other runs/lengths. Or pass `layout=[(x0, x1, z0, z1), ...]` by hand.
* Every box = 4 MITRED wall panels (45-degree corners, trapezoid prisms extruded through the depth) + an inset back
  panel in a rebate, with eased arrises (front 1.0 mm). Each box is cut from its own flitch (one wc_piece per box),
  wall grain runs along each wall, the front faces are edge banding (grain along the edge). Boxes get a 3 mm
  reveal between them and +-`proud_jitter` front set-back, so the grid reads as stacked cubes under grazing light.
* Carcass: 19 mm back panel over the full length (its outside is the pale veneer face toward the star room),
  optional end panels, recessed toe kick.
* Plinth/planter: 19 mm cores with 0.6 mm veneer LEAVES (slip-matched: every leaf restarts the same figure, so the
  faint vertical stripe pattern repeats leaf to leaf like real rift veneer), eased top arrises, a black steel
  liner trough and a soil surface for M20's ferns.
* Materials reuse woodcraft's joinery shader (wc_grain / wc_piece / wc_end / wc_dir -> SFO_WoodGrain); this
  module adds two presets (m21_box_veneer, m21_pale_rift) plus soil / liner / kick.

API
---
    import main_cube_bookcase as CB
    root = CB.build(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=21, **params)
    root = CB.build(**CB.plan_placement())            # at M0's plan position (front at x = -9, facing -x)
    CB.layout_boxes(length, z0, z1, seed, ...)  -> [(x0, x1, z0, z1), ...]   (pure python)
    CB.shelf_slots(root)   -> list of dicts, one per box: world-space interior (for M22's objets)
    CB.trough_info(root)   -> dict: world-space trough rectangle + soil height (for M20's fern crown)
Local frame: x = 0..length along the run, the FRONT face is at y = 0 and faces -y, the body runs to y = depth,
z up from the floor. Children: '<name>.boxes', '<name>.carcass', '<name>.planter', '<name>.liner', '<name>.soil',
'<name>.kick'. Root custom props: n_boxes, length, height, depth, boxes_json, trough_json.
"""
import json
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix

import materials as M
import woodcraft as WC

# ==========================================================================================================
# materials
# ==========================================================================================================
# Tuned against IMG_4990 (warm ~2700-3000 K coffer light, phone WB): box walls read honey-orange, the backs and
# the plinth wall read pale pinkish grey-beige with fine straight vertical stripes.
PRESETS = {
    "m21_box_veneer": dict(light="b46e38", dark="74411f", ring=95, ring_c=0.34, fig_c=0.30, pore=0.24,
                           cathedral=0.25, pith=0.08, tone=0.06, hue=0.012, streak=0.0, knot=0.0, rough=0.42,
                           coat=0.8, coat_rough=0.30, slat_var=0.35, aniso=0.3),
    "m21_pale_rift": dict(light="bea18c", dark="8d705a", ring=150, ring_c=0.30, fig_c=0.45, pore=0.18,
                          cathedral=0.0, pith=0.16, tone=0.03, hue=0.006, streak=0.0, knot=0.0, rough=0.46,
                          coat=0.55, coat_rough=0.34, slat_var=0.18, aniso=0.25),
}
WC.WOOD_PRESETS.update(PRESETS)


def _simple(name, color, rough, metal=0.0, bump=0.0, bump_scale=400.0, coat=0.0):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m, t, b, out = M._new_material(name)
    col = M.srgb(color)
    M.P(b, Base_Color=col, Roughness=rough, Metallic=metal)
    if coat:
        M.P(b, Coat_Weight=coat, Coat_Roughness=0.3)
    if bump:
        tc = t.node("ShaderNodeTexCoord")
        n1, _ = t.noise(tc.outputs["Object"], scale=bump_scale, detail=4.0, rough=0.65)
        M.P(b, Normal=t.bump(t.mul(n1, bump)))
    m.diffuse_color = col
    return m


def _soil():
    """Dark potting mix: clumpy, matte, a few pale perlite flecks."""
    name = "m21_soil"
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m, t, b, out = M._new_material(name)
    tc = t.node("ShaderNodeTexCoord")
    p = tc.outputs["Object"]
    cl, _ = t.noise(p, scale=60.0, detail=5.0, rough=0.7)
    fl, _ = t.noise(p, scale=420.0, detail=1.0, rough=0.5)
    perl = t.math("GREATER_THAN", fl, 0.74)
    col = t.mixc(cl, M.srgb("1d140d"), M.srgb("3a2a1c"))
    col = t.mixc(perl, col, M.srgb("cfc8bd"))
    M.P(b, Base_Color=col, Roughness=0.95, Normal=t.bump(t.mul(cl, 0.006)))
    m.diffuse_color = M.srgb("2a1e14")
    return m


def material(name):
    """m21_* materials (woodcraft presets and the small helpers); other names fall through to woodcraft/library."""
    if name == "m21_soil":
        return _soil()
    if name == "m21_liner":
        return _simple(name, "1a1a1b", 0.45, metal=0.85, bump=0.0003, bump_scale=900.0)
    if name == "m21_kick":
        return _simple(name, "141313", 0.7, bump=0.00015, bump_scale=600.0)
    return WC.material(name)


def _ensure(*names):
    for n in names:
        material(n)


# ==========================================================================================================
# layout: guillotine packing of the face into boxes
# ==========================================================================================================
# IMG_4990, read left (column end, local x = 0) to right, as (x0, x1, z0, z1) on a 4.162 m x 0.05..1.30 m grid.
# Box edges were fitted together with the camera position (M0's rotation, 7 corners, 3.5 px rms); the last
# 0.69 m bay is out of frame in the photo and is invented to match.
LAYOUT_4990 = [
    # left bay, 1.08 m: three rows, each split differently
    (0.00, 0.47, 0.935, 1.30), (0.47, 1.08, 0.935, 1.30),
    (0.00, 0.69, 0.525, 0.935), (0.69, 1.08, 0.525, 0.935),
    (0.00, 0.32, 0.05, 0.525), (0.32, 1.08, 0.05, 0.525),
    # middle bay, 1.51 m: the wide "SFO" box on top, the tall Jenga box, two rows beside it
    (1.08, 2.59, 0.90, 1.30),
    (1.08, 1.42, 0.05, 0.90),
    (1.42, 2.17, 0.45, 0.90), (2.17, 2.59, 0.45, 0.90),
    (1.42, 1.80, 0.05, 0.45), (1.80, 2.59, 0.05, 0.45),
    # the tall snake-plant box over a low box
    (2.59, 2.99, 0.50, 1.30), (2.59, 2.99, 0.05, 0.50),
    # right column: air-plant box, book box, low box
    (2.99, 3.49, 0.88, 1.30), (2.99, 3.49, 0.45, 0.88), (2.99, 3.49, 0.05, 0.45),
    # out of frame (invented): wide top box, two over one
    (3.49, 4.162, 0.95, 1.30), (3.49, 3.79, 0.52, 0.95), (3.79, 4.162, 0.52, 0.95), (3.49, 4.162, 0.05, 0.52),
]
_L4990, _Z4990 = 4.162, (0.05, 1.30)


def layout_4990(length, z0, z1):
    """LAYOUT_4990 stretched to a grid of `length` x z0..z1."""
    sx = length / _L4990
    sz = (z1 - z0) / (_Z4990[1] - _Z4990[0])
    return [(a * sx, b * sx, z0 + (c - _Z4990[0]) * sz, z0 + (d - _Z4990[0]) * sz) for (a, b, c, d) in LAYOUT_4990]


def layout_boxes(length, z0, z1, seed=21, bay_w=(0.8, 1.7), band_h=(0.32, 0.62), box_w=(0.30, 1.6),
                 min_h=0.30, max_aspect=4.2, tall_chance=0.3, split_chance=0.45):
    """Pack the face x 0..length, z z0..z1 into box rectangles [(x0, x1, z0, z1), ...].
    1) cut the run into bays of `bay_w`; 2) cut each bay into horizontal bands of `band_h` (each bay its own,
    so rows don't line up across bays); 3) split each band into 1-3 boxes (>= box_w[0] wide); with
    `tall_chance` a box at the bay edge spans two bands (the photo's tall Jenga / snake-plant boxes)."""
    rng = random.Random(seed)
    H = z1 - z0
    # 1) bays
    xs = [0.0]
    while length - xs[-1] > bay_w[1]:
        rest = length - xs[-1]
        w = rng.uniform(*bay_w)
        if rest - w < bay_w[0]:
            w = rest / 2
        xs.append(xs[-1] + w)
    xs.append(length)
    boxes = []

    def bands_for(h):
        nb = max(1, round(h / ((band_h[0] + band_h[1]) / 2)))
        nb = max(nb, math.ceil(h / band_h[1]))
        while nb > 1 and h / nb < band_h[0]:
            nb -= 1
        cuts = sorted(rng.uniform(0.75, 1.3) for _ in range(nb))
        rng.shuffle(cuts)
        s = sum(cuts)
        hs = [h * c / s for c in cuts]
        return hs

    def split_row(x0, x1, za, zb):
        w = x1 - x0
        h = zb - za
        out = [(x0, x1)]
        if w >= 2 * box_w[0] and (w > box_w[1] or w / h > max_aspect * 0.55 or rng.random() < split_chance):
            n = 3 if (w >= 3 * box_w[0] + 0.25 and rng.random() < 0.15) else 2
            ws = [rng.uniform(0.6, 1.4) for _ in range(n)]
            s = sum(ws)
            cuts, acc = [x0], x0
            for k in range(n - 1):
                acc += w * ws[k] / s
                cuts.append(acc)
            cuts.append(x1)
            # enforce minimum width
            ok = all(cuts[i + 1] - cuts[i] >= box_w[0] for i in range(n))
            if ok:
                out = [(cuts[i], cuts[i + 1]) for i in range(n)]
        return out

    for bi in range(len(xs) - 1):
        bx0, bx1 = xs[bi], xs[bi + 1]
        hs = bands_for(H)
        zc = [z0]
        for h in hs:
            zc.append(zc[-1] + h)
        zc[-1] = z1
        nb = len(hs)
        # optional tall box down one side of the bay, spanning two adjacent bands
        tall = None
        if nb >= 2 and rng.random() < tall_chance and (bx1 - bx0) >= box_w[0] * 2 + 0.05:
            k = rng.randrange(nb - 1)
            tw = rng.uniform(box_w[0], min(0.5, (bx1 - bx0) - box_w[0]))
            side = rng.choice((0, 1))
            tall = (k, tw, side)
        for k in range(nb):
            za, zb = zc[k], zc[k + 1]
            x0, x1 = bx0, bx1
            if tall is not None and k in (tall[0], tall[0] + 1):
                k0, tw, side = tall
                if side == 0:
                    if k == k0:
                        boxes.append((bx0, bx0 + tw, zc[k0], zc[k0 + 2]))
                    x0 = bx0 + tw
                else:
                    if k == k0:
                        boxes.append((bx1 - tw, bx1, zc[k0], zc[k0 + 2]))
                    x1 = bx1 - tw
            for (a, b) in split_row(x0, x1, za, zb):
                boxes.append((a, b, za, zb))
    return boxes


# ==========================================================================================================
# geometry helpers
# ==========================================================================================================
I4 = Matrix.Identity(4)


def _add(J, bm, grain, mat, piece, ease_w=0.0, seg=2):
    if ease_w > 0:
        WC.ease(bm, ease_w, seg)
    J.add_bm(bm, I4, grain, mat, piece)
    bm.free()


def _box_bm(x0, x1, y0, y1, z0, z1):
    return WC.bm_box(x0, x1, y0, y1, z0, z1)


def _mitred_box(J, X0, X1, Z0, Z1, yf, yr, t, piece, mat, ease_w, back_mat, back_inset, back_t, rng):
    """One open box: 4 mitred walls (trapezoid prisms through the depth yf..yr) + an inset back panel.
    Grain runs along each wall; front faces (normal -y) are banding along the wall."""
    polys = {
        "bottom": [(X0, Z0), (X1, Z0), (X1 - t, Z0 + t), (X0 + t, Z0 + t)],
        "top": [(X0 + t, Z1 - t), (X1 - t, Z1 - t), (X1, Z1), (X0, Z1)],
        "left": [(X0, Z0), (X0 + t, Z0 + t), (X0 + t, Z1 - t), (X0, Z1)],
        "right": [(X1 - t, Z0 + t), (X1, Z0), (X1, Z1), (X1 - t, Z1 - t)],
    }
    # one flitch per box; the top/bottom and the sides are consecutive leaves (along-offsets) so the figure
    # runs on round the corners
    off = rng.uniform(0, 5)
    for k, poly in polys.items():
        bm = WC.bm_prism(poly, yf, yr, axis="y")
        if k in ("bottom", "top"):
            ref = Z0 + t if k == "bottom" else Z1 - t
            g = WC.Grain(0, 1, 2, depth_ref=ref, bands={1: (0, 0.0)}, offset=(off, 0.0, 0.0))
        else:
            ref = X0 + t if k == "left" else X1 - t
            g = WC.Grain(2, 1, 0, depth_ref=ref, bands={1: (2, 0.0)}, offset=(off + 2.0, 0.0, 0.0))
        _add(J, bm, g, mat, piece, ease_w)
    # inset back panel (sits in a rebate; its front face is the box's visible back)
    yb = yr - back_inset
    bm = _box_bm(X0 + t - 0.004, X1 - t + 0.004, yb - back_t, yb, Z0 + t - 0.004, Z1 - t + 0.004)
    g = WC.Grain(2, 0, 1, depth_ref=yb - back_t, offset=(0.0, rng.uniform(0, 3), 0.0))
    J.add_bm(bm, I4, g, back_mat, (piece * 7.31 + 0.5) % 1.0)
    bm.free()


def _veneer_face(J, x0, x1, z0, z1, y_face, normal_sign, leaf_w, mat, piece, thick=0.0006, seam=0.00015):
    """Slip-matched veneer leaves on a face at y = y_face (normal_sign -1: face looks -y, +1: looks +y),
    grain vertical. Each leaf restarts the same figure (across-offset = -leaf x0)."""
    n = max(1, round((x1 - x0) / leaf_w))
    w = (x1 - x0) / n
    for i in range(n):
        a, b = x0 + i * w + seam / 2, x0 + (i + 1) * w - seam / 2
        if normal_sign < 0:
            ya, yb = y_face - thick, y_face
            ref = ya
        else:
            ya, yb = y_face, y_face + thick
            ref = yb
        bm = _box_bm(a, b, ya, yb, z0, z1)
        g = WC.Grain(2, 0, 1, depth_ref=ref, offset=(0.0, -a + 0.37, 0.0))
        J.add_bm(bm, I4, g, mat, piece)
        bm.free()


# ==========================================================================================================
# builder
# ==========================================================================================================
DEFAULTS = dict(
    length=4.2,            # m, along the run (M0: y 9.0..13.2)
    depth=0.40,            # m, front of the boxes to the back face
    height=1.72,           # m, top of the plinth wall (fern crown above -> ~1.85+)
    box_top=1.30,          # m, top of the box grid = bottom of the plinth wall
    kick_h=0.05, kick_recess=0.045,
    wall_t=0.025,          # box wall thickness (doubled where boxes meet)
    reveal=0.003,          # gap between neighbouring boxes
    proud_jitter=0.0025,   # max random set-back of a box front
    ease=0.0010,           # front arris round-over
    back_inset=0.012, back_t=0.009,
    carcass_t=0.019,
    end_panels=True,
    plinth=True, plinth_t=0.019, plinth_setback=0.004, leaf_w=0.19,
    trough=True, trough_depth=0.24, soil_drop=0.035,
    layout="4990",         # "4990" (read from the photo, stretched to the grid) | "packed" (seeded packing) |
                           # explicit [(x0, x1, z0, z1), ...] in grid metres (x from the grid's left edge)
    layout_seed=None,      # seed for the packing (default: `seed`)
    pack=None,             # dict of extra layout_boxes() kwargs
    box_material="m21_box_veneer", pale_material="m21_pale_rift",
)


def _root(name, location, rotation_z, collection):
    coll = collection or bpy.context.scene.collection
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "PLAIN_AXES"
    e.empty_display_size = 0.3
    e.location = location
    e.rotation_euler = (0.0, 0.0, rotation_z)
    coll.objects.link(e)
    return e, coll


def _finish(J, name, root, coll, smooth=35.0):
    ob = J.finish(name, coll, smooth_angle=smooth)
    ob.parent = root
    return ob


def build(location=(0.0, 0.0, 0.0), rotation_z=0.0, collection=None, seed=21, name="cube_bookcase", **params):
    """Build the cube bookcase. Returns the root Empty (see module doc for the frame and children)."""
    unknown = set(params) - set(DEFAULTS)
    if unknown:
        raise TypeError(f"unknown params: {sorted(unknown)}")
    p = dict(DEFAULTS, **params)
    rng = random.Random(seed)
    root, coll = _root(name, location, rotation_z, collection)
    L, D = p["length"], p["depth"]
    ct = p["carcass_t"]
    ep = ct if p["end_panels"] else 0.0
    bm_, pm_ = p["box_material"], p["pale_material"]
    _ensure(bm_, pm_, "m21_soil", "m21_liner", "m21_kick")

    # ---- box grid ------------------------------------------------------------------------------------
    gx0, gx1 = ep, L - ep
    gz0, gz1 = p["kick_h"], p["box_top"]
    lay = p["layout"]
    if lay == "4990":
        rects = layout_4990(gx1 - gx0, gz0, gz1)
    elif lay in (None, "packed"):
        rects = layout_boxes(gx1 - gx0, gz0, gz1, seed=p["layout_seed"] if p["layout_seed"] is not None else seed,
                             **(p["pack"] or {}))
    else:
        rects = [tuple(r) for r in lay]
    rects = [(a + gx0, b + gx0, c, d) for (a, b, c, d) in rects]
    yr = D - ct                                     # boxes stop at the carcass back panel
    J = WC.Joinery()
    t, rv = p["wall_t"], p["reveal"]
    slots = []
    for i, (a, b, c, d) in enumerate(rects):
        X0, X1 = a + rv / 2, b - rv / 2
        Z0, Z1 = c + rv / 2, d - rv / 2
        if abs(c - gz0) < 1e-6:
            Z0 = c                                  # bottom row sits right on the kick
        yf = rng.uniform(0.0, p["proud_jitter"])
        _mitred_box(J, X0, X1, Z0, Z1, yf, yr, t, rng.random(), bm_, p["ease"], pm_, p["back_inset"],
                    p["back_t"], rng)
        slots.append(dict(index=i, x0=X0 + t, x1=X1 - t, z_floor=Z0 + t, z_ceiling=Z1 - t, y_front=yf,
                          y_back=yr - p["back_inset"] - p["back_t"], outer=(X0, X1, Z0, Z1)))
    _finish(J, f"{name}.boxes", root, coll)

    # ---- carcass: back panel (pale outside face), end panels ----------------------------------------
    C = WC.Joinery()
    top_back = p["height"] if p["plinth"] else gz1
    bk = _box_bm(0.0, L, D - ct, D - 0.0006, p["kick_h"], top_back - (0.0 if not p["plinth"] else 0.0))
    _add(C, bk, WC.Grain(0, 2, 1, depth_ref=D - ct), "wc_mdf", 0.1)
    _veneer_face(C, 0.0, L, p["kick_h"], top_back, D - 0.0006, +1, p["leaf_w"], pm_, rng.random())
    if p["end_panels"]:
        for xa in (0.0, L - ct):
            bm = _box_bm(xa, xa + ct, 0.0, D - ct, p["kick_h"], top_back)
            g = WC.Grain(2, 1, 0, depth_ref=xa if xa > 0 else xa + ct, bands={1: (2, 0.0), 2: (1, 0.0)})
            _add(C, bm, g, pm_, rng.random(), p["ease"])
    _finish(C, f"{name}.carcass", root, coll)

    # ---- plinth wall / planter -------------------------------------------------------------------------
    trough = None
    if p["plinth"]:
        P = WC.Joinery()
        pt, sb = p["plinth_t"], p["plinth_setback"]
        z0, z1 = gz1, p["height"]
        xa, xb = (ct if p["end_panels"] else 0.0), (L - ct if p["end_panels"] else L)
        yfront = sb
        # core + front veneer leaves (the visible plinth face)
        core = _box_bm(xa, xb, yfront + 0.0006, yfront + pt, z0, z1 - 0.0006)
        _add(P, core, WC.Grain(0, 2, 1, depth_ref=yfront + pt), "wc_mdf", 0.2)
        _veneer_face(P, xa, xb, z0, z1 - 0.0006, yfront + 0.0006, -1, p["leaf_w"], pm_, rng.random())
        # top edge: a solid lipping, eased (front + back of the planter wall)
        lip = _box_bm(xa, xb, yfront, yfront + pt, z1 - 0.0006 - 0.004, z1)
        _add(P, lip, WC.Grain(0, 1, 2, depth_ref=z1), pm_, rng.random(), 0.0015)
        # bottom plate (sits on the box tops) - closes the planter
        bot = _box_bm(xa, xb, yfront + pt, D - ct, z0, z0 + pt)
        _add(P, bot, WC.Grain(0, 1, 2, depth_ref=z0 + pt), "wc_mdf", 0.3)
        # the back wall of the planter is the carcass back panel; the ends are the end panels (or caps)
        if not p["end_panels"]:
            for xe in (xa, xb - pt):
                bm = _box_bm(xe, xe + pt, yfront, D - ct, z0, z1)
                _add(P, bm, WC.Grain(2, 1, 0, depth_ref=xe), pm_, rng.random(), 0.0015)
        _finish(P, f"{name}.planter", root, coll)
        if p["trough"]:
            ix0, ix1 = xa + (0.0 if p["end_panels"] else pt), xb - (0.0 if p["end_panels"] else pt)
            iy0, iy1 = yfront + pt, D - ct
            lt = 0.0015
            td = min(p["trough_depth"], z1 - z0 - pt - 0.01)
            zt = z1 - 0.003
            Lm = WC.Joinery()
            # liner: floor + 4 walls (1.5 mm steel) + a small top return flange over the wood edges
            for bx in ((ix0 + 0.002, ix1 - 0.002, iy0 + 0.002, iy1 - 0.002, zt - td, zt - td + lt),
                       (ix0 + 0.002, ix1 - 0.002, iy0 + 0.002, iy0 + 0.002 + lt, zt - td, zt),
                       (ix0 + 0.002, ix1 - 0.002, iy1 - 0.002 - lt, iy1 - 0.002, zt - td, zt),
                       (ix0 + 0.002, ix0 + 0.002 + lt, iy0 + 0.002, iy1 - 0.002, zt - td, zt),
                       (ix1 - 0.002 - lt, ix1 - 0.002, iy0 + 0.002, iy1 - 0.002, zt - td, zt)):
                bm = _box_bm(*bx)
                _add(Lm, bm, WC.Grain(), "m21_liner", 0.0, 0.0006)
            _finish(Lm, f"{name}.liner", root, coll)
            zs = z1 - p["soil_drop"]
            S = WC.Joinery()
            sbm = bmesh.new()
            # soil surface: a gently lumpy grid
            nx = max(8, int((ix1 - ix0) / 0.03))
            ny = max(3, int((iy1 - iy0) / 0.03))
            vs = []
            for j in range(ny + 1):
                row = []
                for i in range(nx + 1):
                    x = ix0 + 0.004 + (ix1 - ix0 - 0.008) * i / nx
                    y = iy0 + 0.004 + (iy1 - iy0 - 0.008) * j / ny
                    edge = min(i, nx - i, j, ny - j)
                    h = 0.0 if edge == 0 else rng.uniform(-0.006, 0.008)
                    row.append(sbm.verts.new((x, y, zs + h)))
                vs.append(row)
            for j in range(ny):
                for i in range(nx):
                    sbm.faces.new((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]))
            S.add_bm(sbm, I4, WC.Grain(), "m21_soil", 0.0)
            sbm.free()
            _finish(S, f"{name}.soil", root, coll, smooth=80.0)
            trough = dict(x0=ix0, x1=ix1, y0=iy0, y1=iy1, rim_z=z1, soil_z=zs, liner_floor_z=zt - td)

    # ---- toe kick ----------------------------------------------------------------------------------------
    K = WC.Joinery()
    kr = p["kick_recess"]
    kb = _box_bm(kr * 0.5 if p["end_panels"] else kr, L - (kr * 0.5 if p["end_panels"] else kr), kr, D - kr,
                 0.0, p["kick_h"] + 0.001)
    _add(K, kb, WC.Grain(), "m21_kick", 0.0, 0.001)
    _finish(K, f"{name}.kick", root, coll)

    root["n_boxes"] = len(rects)
    root["length"] = L
    root["height"] = p["height"]
    root["depth"] = D
    root["boxes_json"] = json.dumps(slots)
    # M22 contract (shelf objets): root-local metres, front = -Y, x along the run
    root["cells"] = json.dumps([dict(id=f"c{s['index']:02d}", x0=s["x0"], x1=s["x1"], z=s["z_floor"],
                                     h=s["z_ceiling"] - s["z_floor"], y_back=s["y_back"], y_front=s["y_front"])
                                for s in slots])
    root["trough_json"] = json.dumps(trough) if trough else ""
    root["frame"] = "local: x along run 0..length, front at y=0 facing -y, body to y=depth, z up"
    return root


# ==========================================================================================================
# helpers for other pieces
# ==========================================================================================================
def plan_placement(front_x=-9.0, y0=9.0, y1=13.2):
    """build() kwargs that put the unit on M0's line (x = front_x, y0..y1), front facing -x (the bar zone).
    Local +x maps to world -y, local -y (front normal) to world -x."""
    return dict(location=(front_x, y1, 0.0), rotation_z=-math.pi / 2, length=y1 - y0)


def _world(root, x, y, z):
    return tuple(root.matrix_world @ Vector((x, y, z)))


def shelf_slots(root):
    """One dict per box: index, world-space corners of its interior floor (front-left, front-right, back-right,
    back-left), floor height, clear height, width, depth and the box's local interior bounds."""
    out = []
    for s in json.loads(root["boxes_json"]):
        zf = s["z_floor"]
        corners = [_world(root, s["x0"], s["y_front"], zf), _world(root, s["x1"], s["y_front"], zf),
                   _world(root, s["x1"], s["y_back"], zf), _world(root, s["x0"], s["y_back"], zf)]
        out.append(dict(index=s["index"], floor_corners=corners, floor_z=corners[0][2],
                        clear_h=s["z_ceiling"] - zf, width=s["x1"] - s["x0"], depth=s["y_back"] - s["y_front"],
                        local=s))
    return out


def trough_info(root):
    """World-space trough opening (4 corners at the rim), soil height and liner floor, for M20's fern crown."""
    if not root.get("trough_json"):
        return None
    t = json.loads(root["trough_json"])
    corners = [_world(root, t["x0"], t["y0"], t["rim_z"]), _world(root, t["x1"], t["y0"], t["rim_z"]),
               _world(root, t["x1"], t["y1"], t["rim_z"]), _world(root, t["x0"], t["y1"], t["rim_z"])]
    return dict(rim_corners=corners, soil_z=t["soil_z"] + root.matrix_world.translation.z,
                rim_z=t["rim_z"] + root.matrix_world.translation.z, liner_floor_z=t["liner_floor_z"],
                length=t["x1"] - t["x0"], width=t["y1"] - t["y0"], local=t)
