"""office_chair_sling v2 — aluminium-group style management chair (SFO Club work room, piece P4).

    import sys; sys.path.insert(0, LIB)
    import assets as A, chair
    chair.install()                                   # assets.build("office_chair_sling", ...) now uses v2
    A.build("office_chair_sling", location=(0.39, 4.05, 0), rotation_z=math.pi, recline_deg=6)
    # or directly (no cache / no root metadata):
    chair.build_office_chair_sling(tilt_deg=4)

Same conventions as assets.py: meters, Z up, origin at floor centre of the base, chair front faces -Y.
All v1 parameters are kept (seat_height, back_top, arms, sling_width, rib_spacing, base_radius, swivel);
new ones are documented in NOTES.md / the builder docstring.

Part hierarchy (all children of the root Empty "office_chair_sling"):
    chair.base, chair.wheels, chair.caster_hoods                 fixed to the floor
    chair.swivel (Empty, rotation Z = swivel)
      chair.tilt (Empty at the tilt pivot, rotation X = -tilt)    pose / animate these two empties
        chair.sling, chair.rolls, chair.rails, chair.frame, chair.arms, chair.armpads, chair.mechanism
"""
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix

import assets as A

TAU = math.tau


# ------------------------------------------------------------------------------------------------------------
# helpers
# ------------------------------------------------------------------------------------------------------------
def _ibeam(w, d, tf, tw):
    """I-section (u across = X, v along sling normal). Flanges face front/back, channels open to +-u."""
    a, b = w / 2, d / 2
    return [(-a, -b), (a, -b), (a, -b + tf), (tw / 2, -b + tf), (tw / 2, b - tf), (a, b - tf), (a, b),
            (-a, b), (-a, b - tf), (-tw / 2, b - tf), (-tw / 2, -b + tf), (-a, -b + tf)]


def _sweep_closed(mb, path, section, m, side=(1, 0, 0)):
    """Sweep `section` along a CLOSED path (no caps, last ring joins the first)."""
    bm = mb.bm
    n = len(path)
    side = Vector(side)
    rings = []
    for i in range(n):
        t = (path[(i + 1) % n] - path[i - 1]).normalized()
        b = (side - side.dot(t) * t).normalized()
        nr = t.cross(b)
        rings.append([bm.verts.new(path[i] + b * u + nr * v) for u, v in section])
    ns = len(section)
    faces = []
    for i in range(n):
        a, c = rings[i], rings[(i + 1) % n]
        for j in range(ns):
            j1 = (j + 1) % ns
            faces.append(bm.faces.new((a[j], a[j1], c[j1], c[j])))
    return mb._tag([v for r in rings for v in r], m, faces)


def _rounded_loop(y0, y1, z0, z1, r, seg=8):
    """Closed rounded rectangle in the YZ plane (x=0), CCW seen from +X."""
    r = min(r, (y1 - y0) / 2 - 1e-4, (z1 - z0) / 2 - 1e-4)
    pts = []
    for cy, cz, a0 in ((y1 - r, z0 + r, -90), (y1 - r, z1 - r, 0), (y0 + r, z1 - r, 90), (y0 + r, z0 + r, 180)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            pts.append(Vector((0, cy + r * math.cos(a), cz + r * math.sin(a))))
    return pts


def _smooth(e0, e1, x):
    t = min(1.0, max(0.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def _stitched_leather(pitch, s0, stitch_offset, stitch_len, stitch=True):
    """Copy of the shared leather_black with UV-driven stitch rows either side of every welt.
    The sling's UVMap is (x across in m, arc length in m), so stitches stay aligned with the geometry welts."""
    name = "prop_chair_leather_p%03d_s%03d" % (round(pitch * 1000), round(s0 * 1000)) if stitch else "prop_chair_leather"
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    base = A.mat("leather_black")
    m = base.copy()
    m.name = name
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    bsdf = next(n for n in N if n.type == "BSDF_PRINCIPLED")
    # the photos read near-black with soft highlights: damp the shared material's sheen a little
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.06
    if "Specular IOR Level" in bsdf.inputs and not bsdf.inputs["Specular IOR Level"].links:
        bsdf.inputs["Specular IOR Level"].default_value = 0.38
    if not stitch:
        return m

    def node(t, **kw):
        n = N.new(t)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    def math_(op, a, b=None, clamp=False):
        n = node("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L.new(v, n.inputs[i])
        return n.outputs[0]

    uvn = node("ShaderNodeUVMap", uv_map="UVMap")
    sep = node("ShaderNodeSeparateXYZ")
    L.new(uvn.outputs["UV"], sep.inputs[0])
    u, v = sep.outputs[0], sep.outputs[1]
    # signed distance (m) to nearest welt
    f = math_("DIVIDE", math_("SUBTRACT", v, s0), pitch)
    d = math_("MULTIPLY", math_("SUBTRACT", math_("FRACT", math_("ADD", f, 0.5)), 0.5), pitch)
    rowd = math_("ABSOLUTE", math_("SUBTRACT", math_("ABSOLUTE", d), stitch_offset))
    row = math_("SUBTRACT", 1.0, math_("DIVIDE", math_("SUBTRACT", rowd, 0.00025), 0.0005, clamp=False))
    row = math_("MINIMUM", math_("MAXIMUM", row, 0.0), 1.0)
    dash = math_("SINE", math_("MULTIPLY", u, TAU / stitch_len))
    dash = math_("MINIMUM", math_("MAXIMUM", math_("MULTIPLY", math_("SUBTRACT", dash, -0.1), 3.0), 0.0), 1.0)
    st = math_("MULTIPLY", row, dash)
    bump = node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = 0.0006
    L.new(math_("MULTIPLY", st, -1.0), bump.inputs["Height"])
    old = bsdf.inputs["Normal"].links
    if old:
        L.new(old[0].from_socket, bump.inputs["Normal"])
    L.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    # thread is a touch glossier than the hide
    r_in = bsdf.inputs["Roughness"]
    if r_in.links:
        src = r_in.links[0].from_socket
        L.new(math_("SUBTRACT", src, math_("MULTIPLY", st, 0.12)), r_in)
    return m


# ------------------------------------------------------------------------------------------------------------
# builder
# ------------------------------------------------------------------------------------------------------------
def office_chair_sling(seat_height=0.46, back_top=0.93, arms=True, sling_width=0.456, rib_spacing=0.05,
                       base_radius=0.33, swivel=0.0, tilt_deg=0.0, recline_deg=0.0, padding=0.0045,
                       stitches=True, arm_height=0.67, arm_style="loop", rail_depth=0.034, caster_seed=1,
                       detail=1.0):
    """Aluminium-group style management chair v2.

    seat_height   top of the seat sling at the front-centre (m)       back_top   top of the back roll (m, before recline)
    sling_width   sling width between the rails                       rib_spacing  welt pitch along the sling (m)
    padding       cushion puff between welts (m, 0 = flat sling)      stitches   stitch rows beside each welt (material)
    tilt_deg      whole seat+back+arms tilt back about the mechanism pivot (pose: chair.tilt empty)
    recline_deg   extra back-only recline about the seat/back crease (bends the rails and sling)
    swivel        upper part rotation about Z, radians (pose: chair.swivel empty)
    arm_height    top of the arm pads (m); keep <= desk underside for chairs tucked under desks
    arm_style     "loop" (closed polished-aluminium loop arm, as in the photos) | "none"; arms=False == "none"
    rail_depth    front-to-back depth of the I-beam side rails       caster_seed  per-caster swivel angle (None = radial)
    detail        mesh density multiplier (0.5 for background chairs)
    """
    root = A._root("office_chair_sling")
    dz = seat_height - 0.46
    hw = sling_width / 2
    rail_w, tw, tf = 0.019, 0.0065, 0.005
    rail_x = hw + 0.0055                      # sling edge sits inside the rail's inner channel
    use_arms = arms and arm_style != "none"

    swv = bpy.data.objects.new("chair.swivel", None)
    swv.empty_display_size = 0.05
    A._link(swv, root)
    swv.rotation_euler = (0, 0, swivel)
    pivot = Vector((0, 0.03, 0.395 + dz))
    tilt = bpy.data.objects.new("chair.tilt", None)
    tilt.empty_display_type = "ARROWS"
    tilt.empty_display_size = 0.08
    A._link(tilt, swv)
    tilt.location = pivot
    tilt.rotation_euler = (-math.radians(tilt_deg), 0, 0)
    pinv = Matrix.Translation(-pivot)

    def part(mb, name, **kw):
        ob = mb.finish(name, tilt, **kw)
        ob.matrix_parent_inverse = pinv
        return ob

    # ---- sling centre-line (side profile).  Seat: front roll -> crease; back: crease -> top.
    seat_ctrl = [(-0.236, 0.462), (-0.205, 0.471), (-0.08, 0.466), (0.06, 0.456), (0.15, 0.449)]
    hinge = Vector((0, 0.192, 0.468))
    back_ctrl = [(0.204, 0.50), (0.218, 0.56), (0.236, 0.68), (0.255, 0.80), (0.272, back_top - 0.045),
                 (0.279, back_top - 0.028)]
    ra = math.radians(recline_deg)
    bc = []
    for y, z in back_ctrl:
        dy, dzz = y - hinge.y, z - hinge.z
        bc.append((hinge.y + dy * math.cos(ra) + dzz * math.sin(ra), hinge.z - dy * math.sin(ra) + dzz * math.cos(ra)))
    ctrl = seat_ctrl + [(hinge.y, hinge.z + 0.01)] + bc
    seg = max(8, int(30 * detail))
    path = A.catmull([Vector((0, y, z + dz)) for y, z in ctrl], seg=seg)
    s_acc = [0.0]
    for a, b in zip(path, path[1:]):
        s_acc.append(s_acc[-1] + (b - a).length)
    Ls = s_acc[-1]
    frames = A._frames(path, (1, 0, 0))     # (T along sling, B = +X, N = T x B: N points AWAY from the sitter)

    def at(s):
        """position + frame at arc length s (nearest sample)."""
        i = min(range(len(s_acc)), key=lambda k: abs(s_acc[k] - s))
        return path[i], frames[i], i

    # ---- sling: padded cushions between fused welts, sagging between the rails
    s0 = 0.03
    welts = [s0 + k * rib_spacing for k in range(int(Ls / rib_spacing) + 2) if s0 + k * rib_spacing < Ls - 0.02]
    sl = A.MB()
    bm = sl.bm
    cols = max(9, int(31 * detail)) | 1
    grid, uvs = [], []
    for p, (t, b, nr), s in zip(path, frames, s_acc):
        dw = min(abs(s - w) for w in welts)
        # cushion: 0 at a welt, rising to 1 mid-way (rounded), with a slim fused bead right on the welt
        ph = min(1.0, dw / (rib_spacing * 0.5))
        cushion = math.sin(ph * math.pi / 2) ** 0.55
        bead = math.exp(-(dw / 0.0014) ** 2)
        ends = min(1.0, s / 0.04, (Ls - s) / 0.05)
        row, urow = [], []
        for c in range(cols):
            uu = -hw + 2 * hw * c / (cols - 1)
            e = 1 - (uu / hw) ** 2
            sag = 0.012 * e * ends
            puff = padding * cushion * e ** 0.35 * ends - 0.0012 * bead * e ** 0.35 - 0.0015 * (1 - cushion) * e ** 0.35 * ends
            row.append(bm.verts.new(p + b * uu + nr * (sag - puff)))
            urow.append((uu, s))
        grid.append(row)
        uvs.append(urow)
    faces = []
    for a, c in zip(grid, grid[1:]):
        for j in range(cols - 1):
            faces.append(bm.faces.new((a[j], c[j], c[j + 1], a[j + 1])))
    hide = _stitched_leather(rib_spacing, s0, 0, 0, stitch=False)    # rolls, pads (no UV stitches)
    leather = _stitched_leather(rib_spacing, s0, 0.0042, 0.0042) if stitches else hide
    sl._tag([v for r in grid for v in r], leather)
    ob = part(sl, "chair.sling", solidify=0.005, recalc=False, uv="none")
    uvl = ob.data.uv_layers["UVMap"].data
    flat = [uv for r in uvs for uv in r]
    for poly in ob.data.polygons:
        for li in poly.loop_indices:
            uvl[li].uv = flat[ob.data.loops[li].vertex_index]

    # ---- rolls: thick padded top roll (covers the rail ends) + front seat roll
    rolls = A.MB()
    pt, (tt, bt, nt_), _ = at(Ls)
    roll_w = 2 * (rail_x + rail_w / 2) + 0.008
    xs = [-roll_w / 2 + roll_w * k / 16 for k in range(17)]
    top_c = pt - tt * 0.022 + nt_ * 0.004
    rolls.sweep([top_c + Vector((x, 0, 0)) for x in xs], A._rrect(0.06, rail_depth + 0.01, 0.016, seg=5),
                hide, side=tt)
    pf, (tf_, bf, nf), _ = at(0.0)
    front_c = pf + nf * 0.006 + tf_ * 0.006
    rolls.sweep([front_c + Vector((x, 0, 0)) for x in xs], A._rrect(0.034, 0.03, 0.0145, seg=5),
                hide, side=tf_)
    part(rolls, "chair.rolls", bevel=0.006, bseg=3, angle=30)

    # ---- I-beam side rails
    rails = A.MB()
    i0 = max(i for i, s in enumerate(s_acc) if s <= 0.012)
    i1 = min(i for i, s in enumerate(s_acc) if s >= Ls - 0.035)
    sec = _ibeam(rail_w, rail_depth, tf, tw)
    for sx in (-1, 1):
        rp = [p + Vector((sx * rail_x, 0, 0)) for p in path[i0:i1 + 1]]
        rails.sweep(rp, sec, "metal_chrome", side=(1, 0, 0))
    part(rails, "chair.rails", bevel=0.0012, bseg=2, angle=40, smooth=True)

    # ---- frame: back bow, under-seat spider, arm yokes
    fr = A.MB()
    bow_s = Ls - 0.105
    pb, (tb, bb, nb), _ = at(bow_s)
    xr = rail_x + 0.002
    bow = []
    for k in range(41):
        uu = xr * (-1 + 2 * k / 40)
        q = abs(uu / xr)
        drop = 0.034 * (1 - q ** 4)                       # flat in the middle, sweeping up into the rails
        bow.append(pb + Vector((uu, 0, 0)) + nb * (rail_depth / 2 + 0.004 + 0.012 * (1 - q * q)) - tb * drop)
    fr.sweep(bow, A._rrect(0.02, 0.0065, 0.003), "metal_chrome", side=tb)
    for sx in (-1, 1):                                    # bow end blocks clamped to the rail back flange
        p_, (t_, b_, n_), _ = at(bow_s)
        c = p_ + Vector((sx * rail_x, 0, 0)) + n_ * (rail_depth / 2 + 0.003)
        fr.sweep([c - t_ * 0.016, c + t_ * 0.016], A._rrect(rail_w + 0.002, 0.008, 0.003), "metal_chrome",
                 side=(1, 0, 0))
    zr = 0.418 + dz
    for yb in (-0.10, 0.13):
        fr.box2(-rail_x - 0.004, rail_x + 0.004, yb - 0.015, yb + 0.015, zr - 0.01, zr + 0.012, "metal_chrome")
        for sx in (-1, 1):                               # drop links from the rails down to the cross bars
            fr.box2(sx * rail_x - 0.006, sx * rail_x + 0.006, yb - 0.012, yb + 0.012, zr, 0.446 + dz, "metal_chrome")
    fr.box2(-0.028, 0.028, -0.115, 0.145, zr - 0.018, zr + 0.004, "metal_chrome")
    part(fr, "chair.frame", bevel=0.0025, bseg=2, angle=50)

    # ---- arms: closed polished loop + black pad, yoked to the rail
    if use_arms:
        arm_x = rail_x + 0.042
        ztop = arm_height - 0.024 + dz
        zbot = 0.455 + dz
        loop = _rounded_loop(-0.152, 0.205, zbot, ztop, 0.05, seg=max(4, int(10 * detail)))
        am = A.MB()
        for sx in (-1, 1):
            pts = [p + Vector((sx * arm_x, 0, 0)) for p in loop]
            _sweep_closed(am, pts, A._rrect(0.013, 0.024, 0.0055), "metal_chrome")
            # yokes: upper one at the back upright, lower one at the back-bottom corner
            for zc, yc in ((0.56 + dz, 0.213), (zbot + 0.012, 0.172)):
                x0, x1 = sorted((sx * (rail_x + rail_w / 2 - 0.002), sx * (arm_x - 0.004)))
                am.box2(x0, x1, yc - 0.013, yc + 0.013, zc - 0.011, zc + 0.011, "metal_chrome")
        part(am, "chair.arms", bevel=0.003, bseg=2, angle=40)
        pad = A.MB()
        for sx in (-1, 1):
            pad.box((0.048, 0.25, 0.022), (sx * arm_x, -0.05, ztop + 0.012 + 0.011), hide)
        part(pad, "chair.armpads", bevel=0.009, bseg=4, angle=30)

    # ---- mechanism (black) + tilt knob
    mech = A.MB()
    mech.box2(-0.062, 0.062, -0.07, 0.12, 0.372 + dz, 0.402 + dz, "plastic_black")
    mech.cyl(0.0135, 0.07, (0.09, 0.0, 0.384 + dz), "plastic_black", axis="X", segs=16)
    mech.cyl(0.022, 0.018, (0.13, 0.0, 0.384 + dz), "plastic_black", axis="X", segs=20)
    mech.cyl(0.006, 0.07, (-0.085, -0.02, 0.388 + dz), "metal_chrome", axis="X", segs=10)   # height lever
    part(mech, "chair.mechanism", bevel=0.004, bseg=2)

    # ---- base (fixed): piston, hub, 5 tapered legs, twin-wheel casters
    bs = A.MB()
    col_h = 0.372 + dz - 0.13
    bs.cyl(0.0145, col_h, (0, 0, 0.13 + col_h / 2), "metal_chrome", segs=24)
    bs.lathe([(0.0, 0.085), (0.04, 0.085), (0.045, 0.098), (0.038, 0.132), (0.026, 0.145), (0.024, 0.27),
              (0.018, 0.282), (0.0, 0.282)], "metal_chrome", segs=40)
    R = base_radius
    leg_ctrl = [(0.03, 0.124), (0.11, 0.116), (0.22, 0.103), (R - 0.02, 0.094), (R + 0.004, 0.09)]
    rng = random.Random(caster_seed if caster_seed is not None else 0)
    for k in range(5):
        a = -math.pi / 2 + k * TAU / 5
        d = Vector((math.cos(a), math.sin(a), 0))
        side = Vector((-d.y, d.x, 0))
        pts = A.catmull([d * r + Vector((0, 0, z)) for r, z in leg_ctrl], seg=5)
        nn = len(pts)
        scales = [(1.0 - 0.38 * i / (nn - 1), 1.0 - 0.3 * i / (nn - 1)) for i in range(nn)]
        bs.sweep(pts, A._rrect(0.042, 0.028, 0.011), "metal_chrome", side=side, scales=scales)
        tip = d * R
        bs.cyl(0.0125, 0.026, (tip.x, tip.y, 0.077), "metal_chrome", segs=16)
    bs.finish("chair.base", root, bevel=0.002, bseg=2, angle=50)

    cs, hood = A.MB(), A.MB()
    for k in range(5):
        a = -math.pi / 2 + k * TAU / 5
        tip = Vector((math.cos(a), math.sin(a), 0)) * R
        phi = a if caster_seed is None else rng.uniform(0, TAU)       # trailing direction of this caster
        dd = Vector((math.cos(phi), math.sin(phi), 0))
        sd = Vector((-dd.y, dd.x, 0))
        c = tip + dd * 0.02
        for s in (-1, 1):
            wc = c + sd * (s * 0.0125)
            cs.cyl(0.025, 0.012, (wc.x, wc.y, 0.025), "plastic_black", rot=(0, math.pi / 2, phi + math.pi / 2), segs=28)
        hood.box((0.056, 0.013, 0.03), (c.x - dd.x * 0.006, c.y - dd.y * 0.006, 0.049), "metal_chrome", rot=(0, 0, phi))
        hood.cyl(0.009, 0.022, (tip.x, tip.y, 0.064), "metal_chrome", segs=12)
    cs.finish("chair.wheels", root, bevel=0.004, bseg=3)
    hood.finish("chair.caster_hoods", root, bevel=0.005, bseg=3)
    return root


def build_office_chair_sling(**params):
    """Build the v2 chair directly (no cache). Returns the root Empty."""
    return office_chair_sling(**params)


def install():
    """Make assets.build('office_chair_sling', ...) use v2 (drops cached v1 prototypes)."""
    A.BUILDERS["office_chair_sling"] = office_chair_sling
    for k in [k for k in A._CACHE if k[0] == "office_chair_sling"]:
        del A._CACHE[k]
    A.INFO["office_chair_sling"] = (
        "Aluminium-group management chair v2: padded stitched black sling with welts on chrome I-beam rails, "
        "loop arms with pads, back bow, 5-star base; tilt/recline/swivel params",
        ["furniture", "chair", "office", "chrome", "leather"])
