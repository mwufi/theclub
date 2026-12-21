"""main_coffered_ceiling.py - M2: the wood coffered ceiling over the bar zone (IMG_4987, 4988, 4989, 4990).

What it builds (all real geometry, metres, z up)
------------------------------------------------
A grid of deep veneered coffers, read from the photos as cabinet joinery:

    lid  (cherry veneer, book-matched leaves, grain along the long axis)     z2 .. z2+t
     |   cove pocket: an amber 2200 K LED tape in an anodised channel, tilted ~30 deg toward the coffer centre,
     |   sitting on the step ledge behind a 12 mm lip; washes the lid from its edges (bright rim, darker middle).
     |   The individual SMD dots (5050, 60/m) are modelled and glow; they peek over the lip from oblique views.
    step ledge (19 mm board, ~50 mm deep) on the top of the wall              z1-t .. z1
    wall (19 mm vertical-grain fir, mitred corners, grain wraps the 4 sides)  z0 .. z2+t
    beam soffit strip (the narrow wood strip between two coffers)             z0 .. z0+t
       flanked by two BLACK SHADOW-GAP REVEALS (rv wide) that outline every coffer opening;
       strips along x run through the crossings, strips along y butt into them with a reveal.

Around the field: a thick wood-wrapped FASCIA (vertical-grain face in sequence-matched leaves, mitred corners,
wide wood soffit board, black reveal to the first coffers, black shadow gap where it meets the white ceiling).

Services: round ceiling speakers (perforated black grille, dark trim ring) in some lids, concealed sprinkler cover
plates in some lids, black pendant sprinklers on some beam crossings. Column cells: a coffer cell that a column
passes through becomes a flat veneered panel with a picture-framed opening (+ reveal) for the column.

Public API
----------
    import main_coffered_ceiling as CC
    root = CC.coffered_ceiling(location=(x, y, 0), rotation_z=0.0, collection=None, seed=7,
                               nx=6, ny=4, pitch=(1.5, 1.5), z0=3.0, ceiling_z=3.45, ...)
    CC.coffer_lights(root) -> list of the area lights (already built unless lights=False)
    CC.context_stub(root, ...) -> preview-only white ceiling / floor / column stubs (not part of the element)

`location` is the plan centre of the coffered field at floor level (z=0): heights are absolute.
Everything is parented to the returned root Empty; object-space materials need no scale (none is applied).
"""
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix

import materials as M
import woodcraft as WC
import lighting as L
from woodcraft import Joinery, Grain, bm_box, bm_prism, ease

# ==========================================================================================================
# materials
# ==========================================================================================================
# vertical-grain (rift) fir: tight straight lines, almost no cathedral, non-porous; saturated orange satin
WC.WOOD_PRESETS.setdefault("m2_coffer_fir", dict(
    light="d08f4f", dark="94561f", ring=320, ring_c=0.26, fig_c=0.38, pore=0.10, cathedral=0.06, pith=0.10,
    tone=0.07, hue=0.014, streak=0.0, knot=0.0, rough=0.44, coat=0.75, coat_rough=0.30, slat_var=0.35,
    aniso=0.35))
# flat-cut figured cherry for the lids: softer cathedrals, pinker, slightly lighter
WC.WOOD_PRESETS.setdefault("m2_coffer_cherry", dict(
    light="cf9a66", dark="8f5a32", ring=160, ring_c=0.24, fig_c=0.32, pore=0.15, cathedral=0.15, pith=0.08,
    tone=0.05, hue=0.010, streak=0.0, knot=0.0, rough=0.42, coat=0.8, coat_rough=0.28, slat_var=0.2,
    aniso=0.4))

LED_KELVIN = 2400.0


def _mat_simple(name, color, rough=0.5, metal=0.0, coat=0.0, spec=0.5):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m, t, b, out = M._new_material(name)
    M.P(b, Base_Color=color, Roughness=rough, Metallic=metal, Coat_Weight=coat, Specular_IOR_Level=spec)
    m.diffuse_color = color
    m.name = name
    return m


def _mat_reveal():
    """Black-painted shadow-gap channel: very dark, dead matte."""
    return _mat_simple("m2_reveal_black", (0.008, 0.007, 0.007, 1.0), rough=0.85, spec=0.3)


def _mat_alu():
    return _mat_simple("m2_alu_anodised", (0.62, 0.62, 0.63, 1.0), rough=0.32, metal=1.0)


def _mat_pcb():
    return _mat_simple("m2_led_pcb", (0.80, 0.80, 0.78, 1.0), rough=0.4, spec=0.4)


def _mat_led(strength=14.0):
    name = "m2_led_dot"
    m = bpy.data.materials.get(name)
    if m:
        return m
    m, t, b, out = M._new_material(name)
    col = L.kelvin_to_rgb(LED_KELVIN)
    M.P(b, Base_Color=(1.0, 0.85, 0.5, 1.0), Roughness=0.2, Emission_Color=(*col, 1.0),
        Emission_Strength=strength)
    # the real light comes from the hidden area lights: keep the dots out of light sampling (no extra noise)
    for holder in (m, getattr(m, "cycles", None)):
        if holder is not None and hasattr(holder, "emission_sampling"):
            holder.emission_sampling = "NONE"
    m.diffuse_color = (*col, 1.0)
    m.name = name
    return m


def _mat_grille():
    """Perforated black speaker grille: dark metal with a hex dot pattern (holes read darker + bumped)."""
    name = "m2_speaker_grille"
    m = bpy.data.materials.get(name)
    if m:
        return m
    m, t, b, out = M._new_material(name)
    tc = t.node("ShaderNodeTexCoord")
    vor = t.node("ShaderNodeTexVoronoi", feature="F1", distance="EUCLIDEAN")
    t.set(vor.inputs["Vector"], tc.outputs["Object"])
    t.set(vor.inputs["Scale"], 260.0)
    t.set(vor.inputs["Randomness"], 0.0)
    hole = t.math("LESS_THAN", vor.outputs["Distance"], 0.30)
    col = t.mixc(hole, (0.035, 0.035, 0.037, 1.0), (0.002, 0.002, 0.002, 1.0))
    M.P(b, Base_Color=col, Metallic=0.6, Roughness=t.lerp(0.45, 0.9, hole), Normal=t.bump(t.mul(hole, -0.0006)))
    m.diffuse_color = (0.03, 0.03, 0.03, 1)
    m.name = name
    return m


def _mat_trim():
    return _mat_simple("m2_trim_charcoal", (0.05, 0.05, 0.052, 1.0), rough=0.45, spec=0.5)


def _mat_sprinkler_plate():
    return _mat_simple("m2_sprinkler_plate", (0.78, 0.76, 0.72, 1.0), rough=0.35, spec=0.5)


def _mat_sprinkler_black():
    return _mat_simple("m2_sprinkler_black", (0.02, 0.02, 0.02, 1.0), rough=0.35, metal=0.3)


def _mat_bulb():
    """Glass bulb of a sprinkler (red 68 C liquid)."""
    name = "m2_sprinkler_bulb"
    m = bpy.data.materials.get(name)
    if m:
        return m
    m, t, b, out = M._new_material(name)
    M.P(b, Base_Color=(0.9, 0.05, 0.03, 1.0), Roughness=0.05, Transmission_Weight=0.9, IOR=1.45)
    m.diffuse_color = (0.8, 0.05, 0.03, 1)
    m.name = name
    return m


# WC.Joinery only knows names: register our plain materials under their own names
_EXTRA = {"m2_reveal_black": _mat_reveal, "m2_alu_anodised": _mat_alu, "m2_led_pcb": _mat_pcb,
          "m2_led_dot": _mat_led, "m2_speaker_grille": _mat_grille, "m2_trim_charcoal": _mat_trim,
          "m2_sprinkler_plate": _mat_sprinkler_plate, "m2_sprinkler_black": _mat_sprinkler_black,
          "m2_sprinkler_bulb": _mat_bulb}
for _k, _f in _EXTRA.items():
    WC._MAT_FNS.setdefault(_k, lambda name, _f=_f: _f())


# ==========================================================================================================
# small geometry helpers
# ==========================================================================================================
class LeafGrain(Grain):
    """Book-matched veneer leaf: grain along `along`; the across coordinate is mirrored about the leaf joint on
    every other leaf, all leaves cut from the same flitch (same piece value) -> mirrored figure at each joint."""

    def __init__(self, along, across, depth, depth_ref, joint, mirror, offset):
        super().__init__(along, across, depth, depth_ref=depth_ref, end_thresh=0.95, offset=offset)
        self.joint = joint
        self.mirror = mirror

    def __call__(self, p, n):
        q = list(p)
        if self.mirror:
            q[self.c] = 2 * self.joint - q[self.c]
        return super().__call__(q, n)


def _trap_x(xa, xb, y_in, y_out, ma, mb):
    """Plan trapezoid of a mitred board running along x: inner edge y_in from xa..xb, outer edge y_out;
    ma/mb: mitre the a/b end outward (+1), inward (-1) or square (0)."""
    d = abs(y_out - y_in)
    return [(xa, y_in), (xb, y_in), (xb + mb * d, y_out), (xa - ma * d, y_out)]


def _ccw(poly):
    a = 0.0
    for i in range(len(poly)):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % len(poly)]
        a += x0 * y1 - x1 * y0
    return poly if a > 0 else poly[::-1]


def _rect_ring_sides(x0, x1, y0, y1, depth, outward):
    """The 4 mitred boards of a rectangular frame whose INNER (outward=True) or OUTER (outward=False) edge is the
    rectangle x0..x1, y0..y1 and that are `depth` wide. Returns [(poly, side)] with side in 'S','N','W','E'."""
    s = 1 if outward else -1
    d = depth * s
    out = []
    # south (y = y0) board, along x
    out.append(([(x0, y0), (x1, y0), (x1 + d, y0 - d), (x0 - d, y0 - d)], "S"))
    out.append(([(x0, y1), (x1, y1), (x1 + d, y1 + d), (x0 - d, y1 + d)], "N"))
    out.append(([(x0, y0), (x0, y1), (x0 - d, y1 + d), (x0 - d, y0 - d)], "W"))
    out.append(([(x1, y0), (x1, y1), (x1 + d, y1 + d), (x1 + d, y0 - d)], "E"))
    return [(_ccw(p), sd) for p, sd in out]


def _cyl(bm, cx, cy, z0, z1, r, seg=32):
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=abs(z1 - z0),
                                matrix=Matrix.Translation((cx, cy, (z0 + z1) / 2)))
    return res


def _ring(bm, cx, cy, z0, z1, r_in, r_out, seg=48):
    """Flat annulus solid (trim ring)."""
    verts = []
    for z in (z0, z1):
        for r in (r_in, r_out):
            verts.append([bm.verts.new((cx + r * math.cos(TAU * k / seg), cy + r * math.sin(TAU * k / seg), z))
                          for k in range(seg)])
    bi, bo, ti, to = verts
    for k in range(seg):
        j = (k + 1) % seg
        bm.faces.new((bo[k], bo[j], bi[j], bi[k]))       # bottom
        bm.faces.new((ti[k], ti[j], to[j], to[k]))       # top
        bm.faces.new((bo[j], bo[k], to[k], to[j]))       # outer
        bm.faces.new((bi[k], bi[j], ti[j], ti[k]))       # inner
    return bm


TAU = 2 * math.pi


def _empty(name, collection, parent=None, location=(0, 0, 0)):
    ob = bpy.data.objects.new(name, None)
    collection.objects.link(ob)
    ob.location = location
    if parent:
        ob.parent = parent
    return ob


# ==========================================================================================================
# the builder
# ==========================================================================================================
def coffered_ceiling(location=(0.0, 0.0, 0.0), rotation_z=0.0, collection=None, seed=7,
                     nx=6, ny=4, pitch=(2.15, 1.15), bond="running", z0=3.0, ceiling_z=3.45,
                     beam_w=0.15, reveal=0.022, reveal_depth=0.028, board_t=0.019,
                     wall_h=0.32, step_w=0.058, step_h=0.085, lip_h=0.020, lip_t=0.012,
                     leaf_w=0.32, fascia=True, fascia_sides="SNWE", fascia_soffit_w=0.34, fascia_leaf_w=0.46,
                     shadow_gap=0.020, column_cells=(), column_size=0.80, column_stubs=False,
                     speakers=0.18, plates=0.22, pendants=0.25, led=True, led_dots=True, lights=True,
                     led_lm_per_m=450.0, led_kelvin=LED_KELVIN, led_tilt=30.0, wood="m2_coffer_fir",
                     lid_wood="m2_coffer_cherry", ease_w=0.0012, name="coffered_ceiling"):
    """Build the coffered wood ceiling. Returns the root Empty.

    location     plan centre of the field (x, y) at floor level; z of location is added to all heights
    rotation_z   radians about the root
    nx, ny       coffers along local x / y;  pitch = (px, py) centre-to-centre module (m). M0 measured the real
                 field as RUNNING BOND coffers of about 2.15 x 1.15 m (the defaults)
    bond         'running': every other row (along y) is shifted half a pitch along x, so the beams along y
                 are staggered and meet the continuous x beams in T joints; those rows start and end with a
                 half coffer. 'stack': a plain aligned grid
    z0           underside of the beams (the lowest wood line); ceiling_z = white ceiling the fascia meets
    beam_w       beam width between coffer openings (incl. the 2 walls + 2 reveals + the soffit strip)
    reveal       black shadow-gap width each side of the soffit strip; reveal_depth = depth of the black backer
    wall_h       wall height from z0 to the step (z1); step_w/step_h: ledge depth and cove height above it
    leaf_w       lid veneer leaf width (book-matched); fascia_leaf_w = fascia face leaf width
    fascia_sides any of 'S','N','W','E' (local -y, +y, -x, +x); a side without fascia ends in a plain wall stop
    column_cells [(i, j), ...] cells that a column passes through -> flat panel with a framed opening
    speakers / plates / pendants  fraction of lids with a speaker / of lids with a concealed sprinkler plate /
                 of beam crossings with a black pendant sprinkler
    led          build the LED channel + tape (dots if led_dots);  lights: hidden area lights (led_lm_per_m, K)
    """
    rng = random.Random(seed)
    coll = collection or bpy.context.scene.collection
    root = _empty(name, coll)
    root.location = location
    root.rotation_euler = (0.0, 0.0, rotation_z)
    root["sfo_kind"] = "coffered_ceiling"
    px, py = pitch
    X0, Y0 = -nx * px / 2, -ny * py / 2
    xs = [X0 + k * px for k in range(nx + 1)]

    def rowx(j):
        """x grid lines of coffer row j (running bond: odd rows shifted half a pitch, half coffers at the ends)"""
        if bond == "running" and j % 2 == 1:
            return [X0] + [X0 + px / 2 + k * px for k in range(nx)] + [X0 + nx * px]
        return xs
    ys = [Y0 + k * py for k in range(ny + 1)]
    t = board_t
    z1 = z0 + wall_h
    z2 = z1 + step_h
    hb = beam_w / 2
    col_cells = set(tuple(c) for c in column_cells)

    W = Joinery()        # walls, ledges, lips (fir)
    S = Joinery()        # beam soffit strips + fascia (fir)
    Ld = Joinery()       # lids (cherry)
    K = Joinery()        # reveals, LED channels, services

    def add(J, bm, grain, mat, piece, do_ease=True):
        if do_ease and ease_w > 0:
            ease(bm, ease_w, 2)
        J.add_bm(bm, Matrix.Identity(4), grain, mat, piece)
        bm.free()

    coffer_rects = []
    flat_cells = []
    for j in range(ny):
        rx = rowx(j)
        for i in range(len(rx) - 1):
            # opening (inner face of the walls)
            ox0, ox1 = rx[i] + hb, rx[i + 1] - hb
            oy0, oy1 = ys[j] + hb, ys[j + 1] - hb
            if (i, j) in col_cells:
                flat_cells.append((i, j, ox0, ox1, oy0, oy1))
                continue
            coffer_rects.append((i, j, ox0, ox1, oy0, oy1))
            cp = rng.random()               # this coffer's flitch
            off = (rng.uniform(0, 5), rng.uniform(-0.1, 0.1), 0.0)
            # --- walls: mitred box, grain wraps the 4 sides continuously (one sequence of leaves)
            per = 0.0
            for poly, sd in _rect_ring_sides(ox0, ox1, oy0, oy1, t, outward=True):
                bm = bm_prism(poly, z0, z2 + t)
                if sd in "SN":
                    yref = oy0 if sd == "S" else oy1
                    g = Grain(0, 2, 1, depth_ref=yref, end_thresh=0.95, offset=(off[0] + (0 if sd == "S" else 2.1),
                                                                                off[1], 0))
                else:
                    xref = ox0 if sd == "W" else ox1
                    g = Grain(1, 2, 0, depth_ref=xref, end_thresh=0.95, offset=(off[0] + (1.3 if sd == "W" else 3.4),
                                                                                off[1], 0))
                add(W, bm, g, wood, (cp + {"S": 0, "N": 0.013, "W": 0.027, "E": 0.041}[sd]) % 1.0)
            # --- step ledge: 19 mm board on the wall top, projecting step_w into the coffer
            for poly, sd in _rect_ring_sides(ox0 + step_w, ox1 - step_w, oy0 + step_w, oy1 - step_w, step_w,
                                             outward=True):
                bm = bm_prism(poly, z1 - t, z1)
                if sd in "SN":
                    g = Grain(0, 1, 2, depth_ref=z1 - t, end_thresh=0.95, offset=(off[0] + 0.7, 0, 0))
                else:
                    g = Grain(1, 0, 2, depth_ref=z1 - t, end_thresh=0.95, offset=(off[0] + 0.9, 0, 0))
                add(W, bm, g, wood, (cp + 0.31) % 1.0)
            # --- lip: 12 mm upstand on the ledge's inner edge, hides the LED channel from steep views
            lx0, lx1, ly0, ly1 = ox0 + step_w, ox1 - step_w, oy0 + step_w, oy1 - step_w
            for poly, sd in _rect_ring_sides(lx0, lx1, ly0, ly1, lip_t, outward=True):
                bm = bm_prism(poly, z1 - 0.001, z1 + lip_h)
                if sd in "SN":
                    g = Grain(0, 2, 1, depth_ref=ly0 if sd == "S" else ly1, end_thresh=0.95,
                              offset=(off[0] + 1.7, 0, 0))
                else:
                    g = Grain(1, 2, 0, depth_ref=lx0 if sd == "W" else lx1, end_thresh=0.95,
                              offset=(off[0] + 1.9, 0, 0))
                add(W, bm, g, wood, (cp + 0.53) % 1.0, do_ease=True)
            # --- lid: book-matched leaves, grain along the longer side
            along_x = (ox1 - ox0) >= (oy1 - oy0)
            lp = rng.random()
            loff = (rng.uniform(0, 5), 0.0, 0.0)
            if along_x:
                span0, span1 = oy0, oy1
            else:
                span0, span1 = ox0, ox1
            nleaf = max(1, int(round((span1 - span0) / leaf_w)))
            lw = (span1 - span0) / nleaf
            for k in range(nleaf):
                a0 = span0 + k * lw + (0.00015 if k else 0.0)
                a1 = span0 + (k + 1) * lw - (0.00015 if k < nleaf - 1 else 0.0)
                joint = span0 + k * lw
                if along_x:
                    bm = bm_box(ox0 - 0.001, ox1 + 0.001, a0, a1, z2, z2 + t)
                    g = LeafGrain(0, 1, 2, z2, joint, k % 2 == 1, loff)
                else:
                    bm = bm_box(a0, a1, oy0 - 0.001, oy1 + 0.001, z2, z2 + t)
                    g = LeafGrain(1, 0, 2, z2, joint, k % 2 == 1, loff)
                add(Ld, bm, g, lid_wood, lp, do_ease=False)
            # --- LED channel + tape on the ledge, tilted toward the coffer centre
            if led:
                _led_ring(K, lx0, lx1, ly0, ly1, z1, lip_t, led_tilt, led_dots, step_w=step_w)
            # --- services in the lid
            cx, cy = (ox0 + ox1) / 2, (oy0 + oy1) / 2
            r = rng.random()
            if r < speakers:
                _speaker(K, cx + rng.uniform(-0.15, 0.15) * (ox1 - ox0) / 2, cy, z2)
            elif r < speakers + plates:
                _sprinkler_plate(K, cx + rng.choice((-1, 1)) * 0.22 * (ox1 - ox0) / 2,
                                 cy + rng.uniform(-0.2, 0.2) * (oy1 - oy0) / 2, z2)

    # ---------------------------------------------------------------- beam soffit strips + black reveals
    # interior grid lines are beams; perimeter lines are the fascia soffit (or a plain end stop)
    def strip_x(y, xa, xb, piece):       # strip running along x centred on grid line y
        w = beam_w - 2 * t - 2 * reveal
        bm = bm_box(xa, xb, y - w / 2, y + w / 2, z0, z0 + t)
        add(S, bm, Grain(0, 1, 2, depth_ref=z0, end_thresh=0.95, offset=(rng.uniform(0, 5), 0, 0),
                         bands={1: (0, 0.2)}), wood, piece)

    def strip_y(x, ya, yb, piece):
        w = beam_w - 2 * t - 2 * reveal
        bm = bm_box(x - w / 2, x + w / 2, ya, yb, z0, z0 + t)
        add(S, bm, Grain(1, 0, 2, depth_ref=z0, end_thresh=0.95, offset=(rng.uniform(0, 5), 0, 0),
                         bands={0: (1, 0.2)}), wood, piece)

    sw = beam_w - 2 * t - 2 * reveal
    x_in0 = xs[0] + hb - t - reveal        # outer face of the first wall minus the reveal = beam strip limit
    x_in1 = xs[-1] - hb + t + reveal
    y_in0 = ys[0] + hb - t - reveal
    y_in1 = ys[-1] - hb + t + reveal
    for k in range(1, ny):                 # continuous strips along x, through the crossings
        strip_x(ys[k], x_in0 + reveal, x_in1 - reveal, rng.random())
    for j in range(ny):                    # strips along y butt into them with a reveal (staggered in running bond)
        for xk in rowx(j)[1:-1]:
            ya = (ys[j] + sw / 2 + reveal) if j > 0 else y_in0 + reveal
            yb = (ys[j + 1] - sw / 2 - reveal) if j < ny - 1 else y_in1 - reveal
            strip_y(xk, ya, yb, rng.random())
    # black backer above every reveal: a strip over each beam (between the wall outer faces) and round the
    # perimeter, at z0 + reveal_depth; the coffer openings stay open
    bk = beam_w - 2 * t
    zb0, zb1 = z0 + reveal_depth, z0 + reveal_depth + 0.006
    for k in range(ny + 1):
        yc = ys[k]
        w0 = yc - bk / 2 if 0 < k < ny else (yc - 0.12 if k == 0 else yc - bk / 2)
        w1 = yc + bk / 2 if 0 < k < ny else (yc + bk / 2 if k == 0 else yc + 0.12)
        add(K, bm_box(xs[0] - 0.12, xs[-1] + 0.12, w0, w1, zb0, zb1), Grain(), "m2_reveal_black", 0.0, False)
    for j in range(ny):
        rx = rowx(j)
        ya = ys[j] - (0.12 if j == 0 else 0.0)
        yb = ys[j + 1] + (0.12 if j == ny - 1 else 0.0)
        for k, xc in enumerate(rx):
            last = len(rx) - 1
            w0 = xc - bk / 2 if 0 < k < last else (xc - 0.12 if k == 0 else xc - bk / 2)
            w1 = xc + bk / 2 if 0 < k < last else (xc + bk / 2 if k == 0 else xc + 0.12)
            add(K, bm_box(w0, w1, ya, yb, zb0 - 0.0005, zb1 - 0.0005), Grain(), "m2_reveal_black", 0.0, False)

    # ---------------------------------------------------------------- column cells: flat panel + framed opening
    for (i, j, ox0, ox1, oy0, oy1) in flat_cells:
        cx, cy = (ox0 + ox1) / 2, (oy0 + oy1) / 2
        hc = column_size / 2 + reveal
        # flat panel = 4 mitred boards from the column opening out to the cell's reveal line
        ex0, ex1, ey0, ey1 = ox0 - t, ox1 + t, oy0 - t, oy1 + t       # flush with where the walls would be
        fp = rng.random()
        boards = {
            "S": [(cx - hc, cy - hc), (cx + hc, cy - hc), (ex1, ey0), (ex0, ey0)],
            "N": [(cx - hc, cy + hc), (ex0, ey1), (ex1, ey1), (cx + hc, cy + hc)],
            "W": [(cx - hc, cy - hc), (ex0, ey0), (ex0, ey1), (cx - hc, cy + hc)],
            "E": [(cx + hc, cy - hc), (cx + hc, cy + hc), (ex1, ey1), (ex1, ey0)],
        }
        for sd, poly in boards.items():
            bm = bm_prism(_ccw(poly), z0, z0 + t)
            g = Grain(0, 1, 2, depth_ref=z0, end_thresh=0.95) if sd in "SN" else \
                Grain(1, 0, 2, depth_ref=z0, end_thresh=0.95)
            add(S, bm, g, wood, (fp + 0.1 * "SNWE".index(sd)) % 1.0)
        # reveal lining of the column opening (black), so the column dies into a shadow gap
        for poly, sd in _rect_ring_sides(cx - hc, cx + hc, cy - hc, cy + hc, 0.004, outward=True):
            bm = bm_prism(poly, z0 + 0.001, z0 + reveal_depth)
            add(K, bm, Grain(), "m2_reveal_black", 0.0, do_ease=False)
        if column_stubs:
            stub = bpy.data.objects.new(f"{name}.column_stub", bpy.data.meshes.new(f"{name}.column_stub"))
            b2 = bm_box(cx - column_size / 2, cx + column_size / 2, cy - column_size / 2, cy + column_size / 2,
                        0.0, z0 + reveal_depth)
            b2.to_mesh(stub.data)
            b2.free()
            stub.data.materials.append(_mat_simple("m2_column_stub", (0.015, 0.017, 0.022, 1.0), rough=0.25))
            coll.objects.link(stub)
            stub.parent = root

    # ---------------------------------------------------------------- pendant sprinklers on beam crossings
    for b in range(1, ny):                 # crossings / T joints: where row b's y beams meet the x beam ys[b]
        for xa in rowx(b)[1:-1]:
            if rng.random() < pendants:
                _pendant_sprinkler(K, xa, ys[b], z0)

    # ---------------------------------------------------------------- fascia
    if fascia:
        _fascia(S, K, xs, ys, hb, t, z0, ceiling_z, reveal, reveal_depth, fascia_sides, fascia_soffit_w,
                fascia_leaf_w, shadow_gap, wood, rng, add)
    else:
        fascia_sides = ""
    # plain end stops on sides without fascia: the outer half-beam as a soffit strip + an end board
    _end_stops(S, xs, ys, hb, t, reveal, z0, z2, fascia_sides, wood, rng, add)

    obs = []
    for J, nm in ((W, "walls"), (S, "soffits"), (Ld, "lids"), (K, "reveals_led_services")):
        if J.v:
            ob = J.finish(f"{name}.{nm}", coll, smooth_angle=35.0, parent=root)
            obs.append(ob)
    root["sfo_coffers"] = len(coffer_rects)
    root["sfo_z0"] = z0
    root["sfo_z2"] = z2
    if lights and led:
        _coffer_lights(root, coll, coffer_rects, step_w, lip_t, z1, led_lm_per_m, led_kelvin, name)
    return root


# ----------------------------------------------------------------------------------------------- LED parts
def _led_ring(K, lx0, lx1, ly0, ly1, z1, lip_t, tilt_deg, dots, step_w=None, ch_w=0.016, ch_h=0.008, pitch=1 / 60.0,
              dot=0.005):
    """Anodised U channel + white PCB + SMD dots along the 4 sides, set just behind the lip, tilted toward the
    coffer centre by tilt_deg."""
    tilt = math.radians(tilt_deg)
    # channel centreline 4 mm off the wall's inner face (the back of the cove), i.e. step_w from the lip line
    gap = (step_w - lip_t - 0.004 - ch_w) if step_w else 0.006
    sides = [
        # (start, end, inward normal) in plan; the channel centreline runs `gap + ch_w/2` behind the lip
        ((lx0 - lip_t - gap - ch_w / 2, ly0 - lip_t - gap - ch_w / 2), (lx1 + lip_t + gap + ch_w / 2, ly0 - lip_t - gap - ch_w / 2), (0, 1)),
        ((lx1 + lip_t + gap + ch_w / 2, ly1 + lip_t + gap + ch_w / 2), (lx0 - lip_t - gap - ch_w / 2, ly1 + lip_t + gap + ch_w / 2), (0, -1)),
        ((lx0 - lip_t - gap - ch_w / 2, ly1 + lip_t + gap + ch_w / 2), (lx0 - lip_t - gap - ch_w / 2, ly0 - lip_t - gap - ch_w / 2), (1, 0)),
        ((lx1 + lip_t + gap + ch_w / 2, ly0 - lip_t - gap - ch_w / 2), (lx1 + lip_t + gap + ch_w / 2, ly1 + lip_t + gap + ch_w / 2), (-1, 0)),
    ]
    for a, b, nin in sides:
        a, b = Vector((a[0], a[1], 0)), Vector((b[0], b[1], 0))
        L_ = (b - a).length - 0.03                    # stop short of the corners (tape is cut per side)
        X = (b - a).normalized()
        nv = Vector((nin[0], nin[1], 0))
        Zl = (Vector((0, 0, 1)) * math.cos(tilt) + nv * math.sin(tilt)).normalized()   # channel "up"
        Yl = Zl.cross(X).normalized()
        c = (a + b) / 2
        org = Vector((c.x, c.y, z1 + 0.004))
        mx = WC._frame(org, X, Yl, Zl)
        # channel: floor + 2 walls
        for (y0, y1, zz0, zz1) in ((-ch_w / 2, ch_w / 2, 0.0, 0.0012), (-ch_w / 2, -ch_w / 2 + 0.0012, 0.0, ch_h),
                                   (ch_w / 2 - 0.0012, ch_w / 2, 0.0, ch_h)):
            bm = bm_box(-L_ / 2, L_ / 2, y0, y1, zz0, zz1)
            K.add_bm(bm, mx, Grain(), "m2_alu_anodised", 0.0)
            bm.free()
        # PCB tape 10 mm
        bm = bm_box(-L_ / 2 + 0.002, L_ / 2 - 0.002, -0.005, 0.005, 0.0012, 0.0015)
        K.add_bm(bm, mx, Grain(), "m2_led_pcb", 0.0)
        bm.free()
        if dots:
            n = int(L_ / pitch)
            bm = bmesh.new()
            for k in range(n):
                x = -L_ / 2 + (k + 0.5) * (L_ / n)
                bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.LocRotScale(
                    Vector((x, 0.0, 0.0022)), None, Vector((dot, dot, 0.0014))))
            K.add_bm(bm, mx, Grain(), "m2_led_dot", 0.0)
            bm.free()


def _coffer_lights(root, coll, rects, step_w, lip_t, z1, lm, kelvin, name):
    """Hidden area-light cove per coffer (lighting.led_cove): on the ledge behind the lip, tilted inward."""
    lights = []
    for (i, j, ox0, ox1, oy0, oy1) in rects:
        lx0, lx1, ly0, ly1 = ox0 + step_w, ox1 - step_w, oy0 + step_w, oy1 - step_w
        g = step_w - 0.012                     # at the LED channel, against the wall
        path = [(lx0 - g, ly0 - g, z1 + 0.0), (lx1 + g, ly0 - g, z1), (lx1 + g, ly1 + g, z1),
                (lx0 - g, ly1 + g, z1)]   # CCW -> left = inside the coffer
        ls = L.led_cove(path, lumens_per_m=lm, kelvin=kelvin, tilt_deg=35.0, seg_len=0.5, width=0.012,
                        closed=True, name=f"{name}.led_{i}_{j}", collection=coll)
        if ls:
            ls[0].parent.parent = root
        lights += ls
    root["sfo_lights"] = len(lights)
    return lights


def coffer_lights(root):
    return [o for o in root.children_recursive if o.type == "LIGHT"]


# ----------------------------------------------------------------------------------------------- services
def _speaker(K, cx, cy, z2, r=0.125):
    """Round in-ceiling speaker: charcoal trim ring just under the lid + recessed perforated grille."""
    bm = _ring(bmesh.new(), cx, cy, z2 - 0.004, z2 + 0.0005, r - 0.014, r + 0.006, seg=64)
    ease(bm, 0.0012, 2)
    K.add_bm(bm, Matrix.Identity(4), Grain(), "m2_trim_charcoal", 0.0)
    bm.free()
    bm = bmesh.new()
    _cyl(bm, cx, cy, z2 - 0.001, z2 + 0.004, r - 0.013, seg=64)
    K.add_bm(bm, Matrix.Identity(4), Grain(), "m2_speaker_grille", 0.0)
    bm.free()


def _sprinkler_plate(K, cx, cy, z2, r=0.042):
    """Concealed pendant sprinkler cover plate: thin domed disc 3 mm below the lid, with a 2 mm gap ring."""
    bm = bmesh.new()
    _cyl(bm, cx, cy, z2 - 0.006, z2 - 0.0035, r, seg=48)
    ease(bm, 0.0012, 2)
    K.add_bm(bm, Matrix.Identity(4), Grain(), "m2_sprinkler_plate", 0.0)
    bm.free()
    bm = bmesh.new()                                    # the cup behind it, dark
    _cyl(bm, cx, cy, z2 - 0.0035, z2 + 0.002, r * 0.85, seg=32)
    K.add_bm(bm, Matrix.Identity(4), Grain(), "m2_reveal_black", 0.0)
    bm.free()


def _pendant_sprinkler(K, cx, cy, z0):
    """Black pendant sprinkler on a beam soffit: escutcheon, threaded body, two frame arms, red bulb, deflector."""
    bm = bmesh.new()
    _cyl(bm, cx, cy, z0 - 0.006, z0, 0.030, seg=40)                 # escutcheon
    _cyl(bm, cx, cy, z0 - 0.020, z0 - 0.006, 0.011, seg=24)          # body
    for s in (-1, 1):                                                 # frame arms
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.LocRotScale(
            Vector((cx + s * 0.008, cy, z0 - 0.034)), None, Vector((0.003, 0.004, 0.028))))
    _cyl(bm, cx, cy, z0 - 0.050, z0 - 0.047, 0.013, seg=24)           # deflector
    K.add_bm(bm, Matrix.Identity(4), Grain(), "m2_sprinkler_black", 0.0)
    bm.free()
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=1.0, matrix=Matrix.LocRotScale(
        Vector((cx, cy, z0 - 0.033)), None, Vector((0.0025, 0.0025, 0.010))))
    K.add_bm(bm, Matrix.Identity(4), Grain(), "m2_sprinkler_bulb", 0.0)
    bm.free()


# ----------------------------------------------------------------------------------------------- fascia
def _fascia(S, K, xs, ys, hb, t, z0, ceiling_z, reveal, reveal_depth, sides, soffit_w, leaf_w, shadow_gap,
            wood, rng, add):
    """Thick wood-wrapped fascia: a soffit board from the first coffers' reveal out to the face, a vertical face
    up to the ceiling's shadow gap, both mitred at the arris and at the outside corners."""
    # inner limit = outer face of the first walls + reveal
    ix0, ix1 = xs[0] + hb - t - reveal, xs[-1] - hb + t + reveal
    iy0, iy1 = ys[0] + hb - t - reveal, ys[-1] - hb + t + reveal
    # outer face line
    fx0, fx1 = xs[0] - soffit_w + hb, xs[-1] + soffit_w - hb
    fy0, fy1 = ys[0] - soffit_w + hb, ys[-1] + soffit_w - hb
    face_top = ceiling_z - shadow_gap
    fp = rng.random()
    # soffit boards (picture frame, mitred), grain along their length; they stop at the face board's inner side
    # (the face runs down over their outer edge: its banded bottom edge is the arris you see)
    fx0, fx1, fy0, fy1 = fx0 + t, fx1 - t, fy0 + t, fy1 - t
    out = {"S": [(ix0, iy0), (ix1, iy0), (fx1, fy0), (fx0, fy0)],
           "N": [(ix0, iy1), (fx0, fy1), (fx1, fy1), (ix1, iy1)],
           "W": [(ix0, iy0), (fx0, fy0), (fx0, fy1), (ix0, iy1)],
           "E": [(ix1, iy0), (ix1, iy1), (fx1, fy1), (fx1, fy0)]}
    for sd in "SNWE":
        if sd not in sides:
            continue
        poly = [list(p) for p in out[sd]]
        # where the neighbouring side has no fascia, square the board off at the field edge
        bm = bm_prism(_ccw([tuple(p) for p in poly]), z0, z0 + t)
        g = Grain(0, 1, 2, depth_ref=z0, end_thresh=0.95, offset=(rng.uniform(0, 5), 0, 0)) if sd in "SN" else \
            Grain(1, 0, 2, depth_ref=z0, end_thresh=0.95, offset=(rng.uniform(0, 5), 0, 0))
        add(S, bm, g, wood, (fp + 0.07 * "SNWE".index(sd)) % 1.0)
    # face: vertical-grain leaves, sequence-matched (consecutive leaves of one flitch), hairline joints
    fx0, fx1, fy0, fy1 = fx0 - t, fx1 + t, fy0 - t, fy1 + t
    runs = {"S": ((fx0, fy0), (fx1, fy0), (0, -1)), "N": ((fx1, fy1), (fx0, fy1), (0, 1)),
            "W": ((fx0, fy1), (fx0, fy0), (-1, 0)), "E": ((fx1, fy0), (fx1, fy1), (1, 0))}
    flitch = rng.random()
    for sd in "SNWE":
        if sd not in sides:
            continue
        (ax, ay), (bx, by), (nx_, ny_) = runs[sd]
        a, b = Vector((ax, ay, 0)), Vector((bx, by, 0))
        Lr = (b - a).length
        X = (b - a).normalized()
        Nout = Vector((nx_, ny_, 0))
        nleaf = max(1, int(round(Lr / leaf_w)))
        lw = Lr / nleaf
        for k in range(nleaf):
            s0 = k * lw + (0.0002 if k else 0.0)
            s1 = (k + 1) * lw - (0.0002 if k < nleaf - 1 else 0.0)
            # board in (s, n, z): n = 0 outer face, -t inward; the first/last leaf is mitred at the corner
            m0 = t if (k == 0) else 0.0
            m1 = t if (k == nleaf - 1) else 0.0
            poly = [(s0, 0.0), (s1, 0.0), (s1 - m1, -t), (s0 + m0, -t)]
            bm = bm_prism(_ccw(poly), z0, face_top, axis="z")
            # local frame: x = s along the run, y = outward normal (board from y=-t to the face at y=0), z up
            mx = WC._frame(a, X, Nout, Vector((0, 0, 1)))
            g = Grain(2, 0, 1, depth_ref=0.0, end_thresh=0.95, offset=(rng.uniform(-0.02, 0.02), 0.0, 0.0))
            ease(bm, 0.0012, 2)
            S.add_bm(bm, mx, g, wood, (flitch + k * 0.0031) % 1.0)
            bm.free()
        # black shadow gap at the ceiling: a black return set back behind the face top
        mx = WC._frame(a, X, Nout, Vector((0, 0, 1)))
        bm2 = bm_box(0.0, Lr, -0.03, -t, face_top - 0.001, ceiling_z + 0.002)
        K.add_bm(bm2, mx, Grain(), "m2_reveal_black", 0.0)
        bm2.free()


def _end_stops(S, xs, ys, hb, t, reveal, z0, z2, fascia_sides, wood, rng, add):
    """Sides without fascia: an outer beam strip + a closing end board up to the lid level."""
    sw = hb * 2 - 2 * t - 2 * reveal
    for sd in "SNWE":
        if sd in fascia_sides:
            continue
        if sd in "SN":
            y = ys[0] if sd == "S" else ys[-1]
            sgn = -1 if sd == "S" else 1
            yi = y + (-sgn) * (hb - t - reveal)          # reveal line by the first coffers
            ya, yb = sorted((yi, y + sgn * (hb * 0.6)))
            bm = bm_box(xs[0] - hb * 0.6, xs[-1] + hb * 0.6, ya, yb, z0, z0 + t)
            add(S, bm, Grain(0, 1, 2, depth_ref=z0, end_thresh=0.95), wood, rng.random())
        else:
            x = xs[0] if sd == "W" else xs[-1]
            sgn = -1 if sd == "W" else 1
            xi = x + (-sgn) * (hb - t - reveal)
            xa, xb = sorted((xi, x + sgn * (hb * 0.6)))
            bm = bm_box(xa, xb, ys[0] - hb * 0.6, ys[-1] + hb * 0.6, z0, z0 + t)
            add(S, bm, Grain(1, 0, 2, depth_ref=z0, end_thresh=0.95), wood, rng.random())


# ==========================================================================================================
# preview-only context (NOT part of the element: M3 owns the white ceiling, M4 the columns, M5 the floor)
# ==========================================================================================================
def context_stub(root, margin=4.0, ceiling_z=3.45, floor=True, collection=None):
    coll = collection or bpy.context.scene.collection
    # world-space bounds of the root's meshes
    pts = []
    for o in root.children_recursive:
        if o.type == "MESH":
            pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    x0 = min(p.x for p in pts); x1 = max(p.x for p in pts)
    y0 = min(p.y for p in pts); y1 = max(p.y for p in pts)
    obs = []
    bm = bmesh.new()
    # white ceiling with a hole for the field (4 boards)
    for (a0, a1, b0, b1) in ((x0 - margin, x1 + margin, y0 - margin, y0), (x0 - margin, x1 + margin, y1, y1 + margin),
                             (x0 - margin, x0, y0, y1), (x1, x1 + margin, y0, y1)):
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.LocRotScale(
            Vector(((a0 + a1) / 2, (b0 + b1) / 2, ceiling_z + 0.008)), None, Vector((a1 - a0, b1 - b0, 0.016))))
    me = bpy.data.meshes.new("ctx_ceiling")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("ctx_ceiling", me)
    me.materials.append(M.get("drywall_white"))
    coll.objects.link(ob)
    obs.append(ob)
    if floor:
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.LocRotScale(
            Vector(((x0 + x1) / 2, (y0 + y1) / 2, -0.01)), None, Vector((x1 - x0 + 2 * margin, y1 - y0 + 2 * margin,
                                                                         0.02))))
        me = bpy.data.meshes.new("ctx_floor")
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new("ctx_floor", me)
        me.materials.append(_mat_simple("m2_ctx_floor", (0.06, 0.055, 0.05, 1.0), rough=0.35))
        coll.objects.link(ob)
        obs.append(ob)
    return obs
