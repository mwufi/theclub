"""main_diamond_wood_wall.py - M17: the carved "falling leaves" diamond wood wall of the fireplace nook
(SFO Club main room, IMG_4976 / IMG_4978).

What it is (read from the photos)
---------------------------------
* A run of tall wood panels (~0.9-1.3 m wide, floor/bench to soffit) set on a gently faceted curve. Each panel
  is a glue-up of VERTICAL reclaimed boards of mixed widths; every board column is made of several lengths
  butt-jointed end to end, and every length has its own tone (reclaimed oak / walnut / a few redder pieces).
* Scattered over the wall, small quadrilateral pockets are routed into the face: squares, rhombi and
  parallelograms 5-10 cm across, like leaves tumbling down - many near the top, fewer and fewer toward the
  bottom, in loose diagonal drifts. Their insides read dark; the lower lip of each catches the light.
* Between the panels are narrow vertical light slots (an LED line in the reveal lights the panel edges), and a
  concealed slot in the soffit grazes the whole wall from above.

How it is modelled (real geometry, no bump for the carving)
-----------------------------------------------------------
* Boards: every board length is a solid (22 mm) with a 0.4 mm eased front arris, its own +-0.4 mm proudness (so
  grazing light picks out board-to-board steps), 0.15 mm glue lines, on an 18 mm ply backer held off the wall by
  a 20 mm cleat. Species/tone per board length (weighted mix of three reclaimed presets).
* Leaves: each pocket is the imprint of a SQUARE CARD (the leaf) with a random 3D attitude: the outline is the
  card's orthographic projection onto the wall (that is why they are rhombi and parallelograms of different
  proportions), and the pocket FLOOR is the card's own plane (tilt scaled into a 3-18 mm depth range) - so every
  pocket faces a different way and catches the grazing light differently. Inner corners carry the router
  radius (1/4" bit -> 3.2 mm). Cut with one EXACT boolean per panel; pocket faces then get end-grain-aware wood
  attributes (walls that cut across the grain show end grain), a darker unfinished interior and ball-nose
  tool-path scallops (shader, 1.2 mm stepover) in a per-pocket direction.
* Scatter: dart throwing over the developed wall (one continuous pattern across panels), density rising with
  height (power curve) times a slanted "drift" noise field, minimum spacing, panel-edge margins.
* Light: vertical LED channels (aluminium + opal lens, photometric emission) at the back of every reveal, and the
  library's photometric grazer_slot() (lighting_physical) in the soffit above the wall.
* Wood shading reuses woodcraft's joinery attributes (wc_grain / wc_piece / wc_end / wc_dir -> SFO_WoodGrain);
  this module adds nail holes with iron-stain halos, fine checks, and the pocket interior look.

API
---
    import main_diamond_wood_wall as DW
    root = DW.build(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=17, **params)
    #   path=[(x, y), ...]   plan polyline, one PANEL per segment, interior (room) on the LEFT. Default: an arc
    #                        (radius `curve_radius`) of `n_panels` panels of random width `panel_w` range.
    #   z0, z1               bottom / top of the boards (m). slot_w: reveal between panels.
    #   leaf params: density_top, density_bottom, density_power, leaf_size, max_tilt_deg, depth_min, depth_max
    #   lighting: slot_lm_per_m, slot_kelvin, graze_lm_per_m, graze_kelvin, lights=True
    #   context: ceiling=True (a soffit strip above the wall carrying the grazer), back_wall=True
    DW.scatter_leaves(...)  -> list of Leaf (pure python, reusable for other carved surfaces)
    DW.material(name)       -> m17_oak_reclaimed | m17_walnut_reclaimed | m17_oak_red | m17_backer | m17_wall_dark
Children of root: '<name>.panel.<i>' (one mesh per panel), '<name>.backers', '<name>.slots', '<name>.graze', ...
Root custom props: n_leaves, panels (widths), developed length.
"""
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix

import materials as M
import woodcraft as WC

try:
    import lighting_physical as LP
except Exception:  # pragma: no cover
    LP = None

TAU = 2.0 * math.pi

# ==========================================================================================================
# materials
# ==========================================================================================================
# Reclaimed board presets, tuned against the IMG_4978 crop under ~2700 K grazing light (camera WB ~3500 K):
# warm red-brown overall, individual lengths from honey to deep brown, a few redder pieces.
SPECIES = {
    "m17_oak_reclaimed": (0.50, dict(light="8a5530", dark="573218", ring=45, ring_c=0.32, fig_c=0.75, pore=0.45,
                                     cathedral=0.6, pith=0.04, tone=0.11, hue=0.015, streak=0.5, knot=0.06,
                                     rough=0.52, coat=0.35, coat_rough=0.4, slat_var=0.35, aniso=0.2)),
    "m17_walnut_reclaimed": (0.30, dict(light="5e3820", dark="361d0e", ring=55, ring_c=0.3, fig_c=0.7, pore=0.45,
                                        cathedral=0.55, pith=0.05, tone=0.1, hue=0.012, streak=0.45, knot=0.04,
                                        rough=0.5, coat=0.35, coat_rough=0.4, slat_var=0.6, aniso=0.22)),
    "m17_oak_red": (0.20, dict(light="8c5530", dark="5a3017", ring=50, ring_c=0.32, fig_c=0.7, pore=0.4,
                               cathedral=0.5, pith=0.05, tone=0.12, hue=0.02, streak=0.1, knot=0.05,
                               rough=0.5, coat=0.35, coat_rough=0.4, slat_var=0.6, aniso=0.2)),
}


def _find(nt, typ):
    for n in nt.nodes:
        if n.bl_idname == typ:
            return n
    return None


def _src(sock):
    return sock.links[0].from_socket if sock.is_linked else None


def _reclaimed_wood(name, light, dark, **kw):
    """woodcraft wood shader + reclaimed details + routed-pocket interior (face attr m17_pocket / m17_tool)."""
    m = WC._wood(name, light, dark, **kw)
    nt = m.node_tree
    t = M.T(nt)
    t.n = 400
    b = _find(nt, "ShaderNodeBsdfPrincipled")
    g = WC._attr(t, "wc_grain").outputs["Vector"]
    pocket = WC._attr(t, "m17_pocket").outputs["Fac"]
    tool = WC._attr(t, "m17_tool").outputs["Vector"]
    pid = WC._attr(t, "wc_piece").outputs["Fac"]
    gx, gy, gz = t.sep(g)
    surf = t.comb(gx, gy, 0.0)
    # --- nail holes: sparse cells (12 cm), 1.6 mm hole + 7 mm iron-tannin stain halo ---
    vor = t.voronoi(surf, scale=1.0 / 0.12, w=t.mul(pid, 50.0))
    vor.voronoi_dimensions = "4D"
    t.set(vor.inputs["W"], t.mul(pid, 50.0))
    d = vor.outputs["Distance"]
    cr, _, _ = t.sep(vor.outputs["Color"])
    has = t.math("LESS_THAN", cr, t.value("nail_hole_rate", 0.07))
    dm = t.mul(d, 0.12)                                   # metres
    hole = t.mul(has, t.math("LESS_THAN", dm, 0.0016))
    halo = t.mul(has, t.sub(1.0, t.smooth(dm, 0.0015, 0.0075)))
    # --- fine checks along the grain (stretched noise, thresholded) ---
    chk_v = t.comb(t.mul(gx, 3.0), t.mul(gy, 90.0), t.mul(pid, 13.0))
    chk, _ = t.noise(chk_v, scale=1.0, detail=3.0, rough=0.6)
    gate, _ = t.noise(t.comb(t.mul(gx, 1.5), t.mul(gy, 6.0), t.mul(pid, 7.0)), scale=1.0, detail=1.0)
    check = t.mul(t.mul(t.smooth(t.absv(t.sub(chk, 0.5)), 0.006, 0.0), t.smooth(gate, 0.6, 0.7)),
                  t.value("check_amount", 0.8))
    # --- colour chain ---
    col = _src(b.inputs["Base Color"])
    col = t.mixc(t.mul(halo, 0.55), col, M.srgb("2a2520"), blend="MULTIPLY")
    col = t.mixc(t.mul(check, 0.7), col, M.srgb("2a1a10"))
    col = t.mixc(hole, col, M.srgb("0d0a08"))
    # pocket interior: routed after finishing -> raw, darker (fresh cut takes the oiled stain unevenly), matte
    inner = t.mixc(0.25, t.scalec(col, 0.85), M.srgb("6a5040"), blend="MULTIPLY")
    col = t.mixc(t.mul(pocket, t.value("pocket_darken", 1.0)), col, inner)
    t.link(col, b.inputs["Base Color"])
    rough = _src(b.inputs["Roughness"])
    rough = t.lerp(rough, 0.78, t.mx(pocket, hole))
    t.link(rough, b.inputs["Roughness"])
    cw = _src(b.inputs["Coat Weight"])
    t.link(t.mul(cw, t.sub(1.0, pocket)), b.inputs["Coat Weight"])
    # --- normal: pores (woodcraft) + checks + nail holes + tool-path scallops inside pockets ---
    tc = t.texco()
    po = tc.outputs["Object"]
    phase = t.mul(t.vmath("DOT_PRODUCT", po, tool), TAU / 0.0012)
    scal = t.mul(t.mul(t.math("SINE", phase), 0.5), pocket)
    old_n = _src(b.inputs["Normal"])
    h = t.add(t.mul(scal, 0.00006), t.add(t.mul(check, -0.00012), t.mul(hole, -0.0008)))
    t.link(t.bump(h, normal=old_n), b.inputs["Normal"])
    m["m17"] = True
    return m


def _flat(name, color, rough, bump=0.0):
    m, t, b, out = M._new_material(name)
    tc = t.texco()
    n, _ = t.noise(tc.outputs["Object"], scale=300.0, detail=2.0, rough=0.5)
    M.P(b, Base_Color=M.srgb(color), Roughness=rough)
    if bump:
        M.P(b, Normal=t.bump(t.mul(n, bump)))
    m.diffuse_color = M.srgb(color)
    return m


def material(name):
    mt = bpy.data.materials.get(name)
    if mt is not None:
        return mt
    if name in SPECIES:
        mt = _reclaimed_wood(name, **SPECIES[name][1])
    elif name == "m17_backer":        # birch ply edge / back, rarely seen
        mt = _flat(name, "6e5a44", 0.8, 0.00005)
    elif name == "m17_wall_dark":     # matte charcoal paint inside the reveals and behind the panels
        mt = _flat(name, "1c1a19", 0.85, 0.00003)
    elif name == "m17_alu":
        mt = _flat(name, "b8b8bc", 0.35)
        mt.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 1.0
    else:
        return WC.material(name)
    mt.name = name
    return mt


# ==========================================================================================================
# leaf scatter (pure python)
# ==========================================================================================================
class Leaf:
    """A routed pocket. u, v: centre on the developed wall (m). poly: outline [(du, dv)...] around the centre
    (router-filleted). depth(du, dv): pocket floor depth (m, positive into the wood). tool: stepover direction."""
    __slots__ = ("u", "v", "poly", "plane", "tool", "size", "panel")

    def depth(self, du, dv):
        a, bu, bv = self.plane
        return a + bu * du + bv * dv


def _vnoise(seed):
    rnd = random.Random(seed)
    perm = [rnd.random() for _ in range(4096)]

    def h(i, j):
        return perm[(i * 73856093 ^ j * 19349663) & 4095]

    def f(x, y):
        i, j = math.floor(x), math.floor(y)
        fx, fy = x - i, y - j
        sx, sy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        a = h(i, j) + (h(i + 1, j) - h(i, j)) * sx
        b = h(i, j + 1) + (h(i + 1, j + 1) - h(i, j + 1)) * sx
        return a + (b - a) * sy
    return f


def _rot(ax, ang):
    return Matrix.Rotation(ang, 3, ax)


def _fillet(poly, r, seg=3):
    """Round every corner of a convex CCW polygon with radius r (router bit)."""
    out = []
    n = len(poly)
    for i in range(n):
        p0, p1, p2 = Vector(poly[i - 1]), Vector(poly[i]), Vector(poly[(i + 1) % n])
        a, b = (p0 - p1).normalized(), (p2 - p1).normalized()
        ang = math.acos(max(-1.0, min(1.0, a.dot(b))))
        dist = r / math.tan(ang / 2)
        dist = min(dist, (p0 - p1).length * 0.45, (p2 - p1).length * 0.45)
        rr = dist * math.tan(ang / 2)
        t0, t1 = p1 + a * dist, p1 + b * dist
        bis = (a + b).normalized()
        c = p1 + bis * (rr / math.sin(ang / 2))
        s0, s1 = t0 - c, t1 - c
        a0, a1 = math.atan2(s0.y, s0.x), math.atan2(s1.y, s1.x)
        da = (a1 - a0 + math.pi) % TAU - math.pi
        for k in range(seg + 1):
            aa = a0 + da * k / seg
            out.append((c.x + rr * math.cos(aa), c.y + rr * math.sin(aa)))
    return out


def scatter_leaves(length, z0, z1, panels, seed=17, density_top=34.0, density_bottom=5.0, density_power=1.6,
                   leaf_size=(0.050, 0.092), max_tilt_deg=62.0, depth_min=0.003, depth_max=0.018,
                   min_gap=0.022, edge_margin=0.035, drift_angle_deg=28.0, drift_scale=0.55, drift_amount=0.85,
                   router_r=0.0032):
    """Falling-leaf scatter over a developed wall [0, length] x [z0, z1].
    panels: list of (u0, u1) spans (leaves never cross a panel edge). Density (leaves/m^2) goes from
    density_bottom to density_top with (height fraction)^density_power, modulated by a slanted drift field.
    Returns [Leaf]."""
    rnd = random.Random(seed)
    noise = _vnoise(seed + 101)
    noise2 = _vnoise(seed + 202)
    H = z1 - z0
    ca, sa = math.cos(math.radians(drift_angle_deg)), math.sin(math.radians(drift_angle_deg))
    dmax = density_top * (1.0 + drift_amount)

    def density(u, v):
        f = max(0.0, min(1.0, (v - z0) / H))
        base = density_bottom + (density_top - density_bottom) * f ** density_power
        # drift: stretched noise along a slanted axis (leaves drifting down-wind in loose streams)
        a = (u * ca + v * sa) / drift_scale
        b = (-u * sa + v * ca) / (drift_scale * 3.0)
        s = 0.65 * noise(a, b) + 0.35 * noise2(a * 2.3, b * 2.3)
        return base * max(0.08, 1.0 + drift_amount * (2.0 * s - 1.0))

    area = length * H
    n_try = int(dmax * area * 6)
    leaves, grid, cell = [], {}, 0.12

    def near(u, v, rad):
        ci, cj = int(u / cell), int(v / cell)
        for i in range(ci - 1, ci + 2):
            for j in range(cj - 1, cj + 2):
                for (lu, lv, lr) in grid.get((i, j), ()):
                    if (lu - u) ** 2 + (lv - v) ** 2 < (lr + rad + min_gap) ** 2:
                        return True
        return False

    tilt_max = math.radians(max_tilt_deg)
    for _ in range(n_try):
        u, v = rnd.uniform(0, length), rnd.uniform(z0, z1)
        if rnd.random() * dmax > density(u, v):
            continue
        pi = None
        for k, (p0, p1) in enumerate(panels):
            if p0 <= u <= p1:
                pi = k
                break
        if pi is None:
            continue
        # the leaf: a square card, spun in-plane, then tilted about a random in-plane axis
        s = rnd.uniform(*leaf_size)
        spin = rnd.uniform(0, TAU)
        tilt = tilt_max * rnd.random() ** 1.3
        ax_ang = rnd.uniform(0, TAU)
        R = _rot(Vector((math.cos(ax_ang), math.sin(ax_ang), 0.0)), tilt) @ _rot("Z", spin)
        corners = [R @ Vector((x * s / 2, y * s / 2, 0.0)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        poly = [(c.x, c.y) for c in corners]
        # CCW
        ar = sum(poly[i][0] * poly[(i + 1) % 4][1] - poly[(i + 1) % 4][0] * poly[i][1] for i in range(4))
        if ar < 0:
            poly = poly[::-1]
        ext_u = max(abs(p[0]) for p in poly)
        ext_v = max(abs(p[1]) for p in poly)
        if min(ext_u, ext_v) < 0.012 or abs(ar) / 2 < 0.0009:      # edge-on cards are not carved
            continue
        p0, p1 = panels[pi]
        if u - ext_u < p0 + edge_margin or u + ext_u > p1 - edge_margin:
            continue
        if v - ext_v < z0 + edge_margin * 1.5 or v + ext_v > z1 - edge_margin:
            continue
        rad = math.hypot(ext_u, ext_v) * 0.8
        if near(u, v, rad):
            continue
        # pocket floor = the card's plane: z_card(du, dv) = -(n.x du + n.y dv) / n.z ; scaled into depth range
        nrm = R @ Vector((0, 0, 1))
        gu, gv = -nrm.x / nrm.z, -nrm.y / nrm.z
        zs = [gu * p[0] + gv * p[1] for p in poly]
        span = max(zs) - min(zs)
        target = depth_min + (depth_max - depth_min) * rnd.uniform(0.35, 1.0)
        k = (target - depth_min) / span if span > 1e-6 else 0.0
        bu, bv = gu * k, gv * k
        a = depth_min - min(bu * p[0] + bv * p[1] for p in poly)
        lf = Leaf()
        lf.u, lf.v = u, v
        lf.poly = _fillet(poly, router_r)
        lf.plane = (a, bu, bv)
        ta = rnd.uniform(0, TAU)
        lf.tool = (math.cos(ta), math.sin(ta))
        lf.size = s
        lf.panel = pi
        leaves.append(lf)
        grid.setdefault((int(u / cell), int(v / cell)), []).append((u, v, rad))
    return leaves


# ==========================================================================================================
# geometry
# ==========================================================================================================
def default_path(n_panels=8, panel_w=(0.95, 1.25), slot_w=0.045, curve_radius=14.0, seed=17):
    """Faceted arc, interior on the LEFT (+y); the ends come toward the room (concave to the room).
    Returns (points, widths)."""
    rnd = random.Random(seed + 7)
    widths = [rnd.uniform(*panel_w) for _ in range(n_panels)]
    pts = [Vector((0.0, 0.0))]
    total = sum(widths) + slot_w * (n_panels - 1)
    # heading so that the arc is symmetric: total turning = total / R
    turn = total / curve_radius if curve_radius else 0.0
    head = -turn / 2
    cur = Vector((0.0, 0.0))
    pts = []
    for i, w in enumerate(widths):
        d = Vector((math.cos(head), math.sin(head)))
        a = cur.copy()
        b = cur + d * w
        pts.append((a, b))
        dh = (w + slot_w) / curve_radius if curve_radius else 0.0
        head += dh / 2
        d2 = Vector((math.cos(head), math.sin(head)))
        cur = b + d2 * slot_w
        head += dh / 2
    return pts, widths


def _seg_box(bm, x0, x1, y0, y1, z0, z1, ease):
    """Board length as a box; front face (y = y1, room side) edges eased by a small chamfer."""
    vs = [bm.verts.new(c) for c in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                                     (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
    fs = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    faces = [bm.faces.new([vs[i] for i in f]) for f in fs]
    front = faces[4]
    if ease > 0:
        bmesh.ops.bevel(bm, geom=list(front.edges), offset=ease, segments=1, profile=0.5, affect="EDGES",
                        clamp_overlap=True)
    return faces


def _cutter_bm(leaf, u_off, y_front):
    """Closed prism: top outline in front of the panel, floor on the tilted leaf plane. Panel-local coords:
    x along the panel, z up, y toward the room (front face ~0)."""
    bm = bmesh.new()
    top, bot = [], []
    for (du, dv) in leaf.poly:
        x, z = leaf.u - u_off + du, leaf.v + dv
        top.append(bm.verts.new((x, y_front + 0.006, z)))
        bot.append(bm.verts.new((x, -leaf.depth(du, dv), z)))
    n = len(top)
    bm.faces.new(top[::-1])
    bm.faces.new(bot)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bot[i], bot[j], top[j], top[i]))
    bm.normal_update()
    # make normals point outward
    c = sum((v.co for v in bm.verts), Vector()) / len(bm.verts)
    for f in bm.faces:
        if (f.calc_center_median() - c).dot(f.normal) < 0:
            f.normal_flip()
    return bm


def _species_pick(rnd):
    r = rnd.random()
    acc = 0.0
    for name, (w, _) in SPECIES.items():
        acc += w
        if r <= acc:
            return name
    return list(SPECIES)[-1]


def _panel(name, width, z0, z1, leaves, u_off, rnd, coll, board_t=0.022, widths=(0.085, 0.11, 0.135, 0.16, 0.19),
           seg_len=(0.6, 2.4), glue=0.00015, ease=0.0004, proud=0.0004, rim_ease=0.0007):
    """One glued-up panel (boards only) with its pockets cut. Returns (object, segment table)."""
    bm = bmesh.new()
    segs = []          # (x0, x1, z0, z1, y_front, species, piece)
    x = 0.0
    col = 0
    while x < width - 1e-4:
        w = rnd.choice(widths)
        if width - (x + w) < 0.06:
            w = width - x
        z = z0
        while z < z1 - 1e-4:
            L = rnd.uniform(*seg_len)
            if z1 - (z + L) < 0.25:
                L = z1 - z
            yf = rnd.uniform(-proud, proud)
            sp = _species_pick(rnd)
            segs.append((x, x + w, z, z + L, yf, sp, rnd.random()))
            gx0 = x + (glue / 2 if x > 0 else 0.0)
            gx1 = x + w - (glue / 2 if x + w < width - 1e-6 else 0.0)
            gz0 = z + (glue / 2 if z > z0 else 0.0)
            gz1 = z + L - (glue / 2 if z + L < z1 - 1e-6 else 0.0)
            _seg_box(bm, gx0, gx1, -board_t, yf, gz0, gz1, ease)
            z += L
        x += w
        col += 1
    me = bpy.data.meshes.new(name + ".raw")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    # cutters
    cbm = bmesh.new()
    for lf in leaves:
        c = _cutter_bm(lf, u_off, proud)
        tmp = bpy.data.meshes.new("tmp")
        c.to_mesh(tmp)
        c.free()
        cbm.from_mesh(tmp)
        bpy.data.meshes.remove(tmp)
    cme = bpy.data.meshes.new(name + ".cutters")
    cbm.to_mesh(cme)
    cbm.free()
    pa = cme.attributes.new("m17_pk", "FLOAT", "FACE")
    pa.data.foreach_set("value", [1.0] * len(cme.polygons))
    pa2 = me.attributes.new("m17_pk", "FLOAT", "FACE")
    pa2.data.foreach_set("value", [0.0] * len(me.polygons))
    cut = bpy.data.objects.new(name + ".cutters", cme)
    coll.objects.link(cut)
    mod = ob.modifiers.new("carve", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "EXACT"
    mod.object = cut
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    ev = ob.evaluated_get(dg)
    new = bpy.data.meshes.new_from_object(ev)
    ob.modifiers.clear()
    old = ob.data
    ob.data = new
    new.name = name
    bpy.data.meshes.remove(old)
    bpy.data.objects.remove(cut)
    bpy.data.meshes.remove(cme)
    if rim_ease > 0:
        _ease_rims(new, rim_ease)
    return ob, segs


def _ease_rims(me, r):
    """Soften the routed rim (edge between the board face and a pocket wall) with a small round-over, so the
    lip of every pocket catches the grazing light like the sanded real ones."""
    bm = bmesh.new()
    bm.from_mesh(me)
    lay = bm.faces.layers.float.get("m17_pk")
    if lay is None:
        bm.free()
        return
    rims = []
    for e in bm.edges:
        if len(e.link_faces) != 2:
            continue
        f0, f1 = e.link_faces
        if (f0[lay] > 0.5) != (f1[lay] > 0.5):
            front = f1 if f0[lay] > 0.5 else f0
            if front.normal.y > 0.9 and e.calc_face_angle(0.0) > 0.5:
                rims.append(e)
    if rims:
        try:
            bmesh.ops.bevel(bm, geom=rims, offset=r, segments=2, profile=0.5, affect="EDGES", clamp_overlap=True)
        except Exception as ex:   # pragma: no cover
            print("rim ease skipped:", ex)
    bm.to_mesh(me)
    bm.free()


def _write_attrs(ob, segs, leaves, u_off, mats_order):
    """Joinery attributes (woodcraft convention) + pocket flags + material per face."""
    me = ob.data
    n = len(me.polygons)
    pk = [0.0] * n
    if "m17_pk" in me.attributes:
        me.attributes["m17_pk"].data.foreach_get("value", pk)
    # spatial hash of segments by x
    def seg_of(x, z):
        best, bd = 0, 1e9
        for i, (x0, x1, z0, z1, *_r) in enumerate(segs):
            dx = max(x0 - x, 0.0, x - x1)
            dz = max(z0 - z, 0.0, z - z1)
            d = dx + dz
            if d < bd:
                best, bd = i, d
                if d == 0.0:
                    break
        return best

    # leaf lookup for the tool direction
    lgrid = {}
    for lf in leaves:
        lgrid.setdefault((int((lf.u - u_off) / 0.15), int(lf.v / 0.15)), []).append(lf)

    def leaf_of(x, z):
        ci, cj = int(x / 0.15), int(z / 0.15)
        best, bd = None, 1e9
        for i in range(ci - 1, ci + 2):
            for j in range(cj - 1, cj + 2):
                for lf in lgrid.get((i, j), ()):
                    d = (lf.u - u_off - x) ** 2 + (lf.v - z) ** 2
                    if d < bd:
                        best, bd = lf, d
        return best

    grain = [0.0] * (len(me.loops) * 3)
    piece = [0.0] * n
    endv = [0.0] * n
    dirv = [0.0] * (n * 3)
    pocket = [0.0] * n
    toolv = [0.0] * (n * 3)
    mati = [0] * n
    verts = me.vertices
    for p in me.polygons:
        c = p.center
        nn = p.normal
        si = seg_of(c.x, c.z)
        x0, x1, z0, z1, yf, sp, pc = segs[si]
        piece[p.index] = pc
        mati[p.index] = mats_order.index(sp)
        dirv[p.index * 3 + 2] = 1.0
        is_pk = pk[p.index] > 0.5
        e = abs(nn.z)
        if is_pk:
            pocket[p.index] = 1.0
            endv[p.index] = min(1.0, e * 1.2)
            lf = leaf_of(c.x, c.z)
            if lf is not None:
                toolv[p.index * 3] = lf.tool[0]
                toolv[p.index * 3 + 2] = lf.tool[1]
        else:
            endv[p.index] = 1.0 if e > 0.6 else 0.0
        off_a = pc * 37.0
        off_c = pc * 11.0
        for li in p.loop_indices:
            co = verts[me.loops[li].vertex_index].co
            grain[li * 3] = co.z + off_a
            grain[li * 3 + 1] = co.x + off_c
            grain[li * 3 + 2] = max(0.0, yf - co.y)
    for nm, dom, typ, data, key in (("wc_grain", "CORNER", "FLOAT_VECTOR", grain, "vector"),
                                    ("wc_piece", "FACE", "FLOAT", piece, "value"),
                                    ("wc_end", "FACE", "FLOAT", endv, "value"),
                                    ("wc_dir", "FACE", "FLOAT_VECTOR", dirv, "vector"),
                                    ("m17_pocket", "FACE", "FLOAT", pocket, "value"),
                                    ("m17_tool", "FACE", "FLOAT_VECTOR", toolv, "vector")):
        if nm in me.attributes:
            me.attributes.remove(me.attributes[nm])
        a = me.attributes.new(nm, typ, dom)
        a.data.foreach_set(key, data)
    if "m17_pk" in me.attributes:
        me.attributes.remove(me.attributes["m17_pk"])
    me.materials.clear()
    for nm in mats_order:
        me.materials.append(material(nm))
    me.polygons.foreach_set("material_index", mati)
    for p in me.polygons:
        p.use_smooth = False
    me.update()


def _quad_mesh(name, verts, faces, mat, coll, parent=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.validate()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if parent:
        ob.parent = parent
    return ob


def _box_verts(x0, x1, y0, y1, z0, z1, M4):
    vs = [M4 @ Vector(c) for c in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                                   (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
    fs = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return vs, fs


class _Acc:
    def __init__(self):
        self.v, self.f = [], []

    def add(self, vs, fs):
        b = len(self.v)
        self.v += vs
        self.f += [tuple(i + b for i in f) for f in fs]


def build(location=(0.0, 0.0, 0.0), rotation_z=0.0, collection=None, seed=17, name="diamond_wood_wall",
          path=None, n_panels=8, panel_w=(0.95, 1.25), curve_radius=14.0, z0=0.10, z1=3.02, slot_w=0.045,
          board_t=0.022, backer_t=0.018, standoff=0.020,
          density_top=21.0, density_bottom=2.0, density_power=1.7, leaf_size=(0.036, 0.064), max_tilt_deg=62.0,
          depth_min=0.003, depth_max=0.014,
          lights=True, slot_lm_per_m=130.0, slot_kelvin=2700.0, graze_lm_per_m=2000.0, graze_kelvin=2700.0,
          ceiling=True, ceiling_z=3.05, ceiling_depth=1.2, back_wall=True, base_reveal=True):
    """Build the carved diamond wood wall. Returns the root Empty. See module docstring for parameters."""
    rnd = random.Random(seed)
    coll = collection or bpy.context.scene.collection
    root = bpy.data.objects.new(name, None)
    root.empty_display_type = "PLAIN_AXES"
    coll.objects.link(root)
    root.location = location
    root.rotation_euler = (0.0, 0.0, rotation_z)

    if path is None:
        spans, widths = default_path(n_panels, panel_w, slot_w, curve_radius, seed)
    else:
        P = [Vector(p[:2]) for p in path]
        spans = [(P[i], P[i + 1]) for i in range(len(P) - 1)]
        # shorten each segment by half a slot at the inner joints
        out = []
        for i, (a, b) in enumerate(spans):
            d = (b - a).normalized()
            a2 = a + d * (slot_w / 2 if i > 0 else 0.0)
            b2 = b - d * (slot_w / 2 if i < len(spans) - 1 else 0.0)
            out.append((a2, b2))
        spans = out
        widths = [(b - a).length for a, b in spans]

    # developed coordinates
    pan_u, u = [], 0.0
    for i, w in enumerate(widths):
        pan_u.append((u, u + w))
        u += w + slot_w
    length = u - slot_w
    leaves = scatter_leaves(length, z0, z1, pan_u, seed=seed, density_top=density_top,
                            density_bottom=density_bottom, density_power=density_power, leaf_size=leaf_size,
                            max_tilt_deg=max_tilt_deg, depth_min=depth_min, depth_max=depth_max)
    mats_order = list(SPECIES)
    frames = []
    for i, ((a, b), w) in enumerate(zip(spans, widths)):
        d = (b - a).normalized()
        X = Vector((d.x, d.y, 0.0))
        Y = Vector((-d.y, d.x, 0.0))          # toward the room (interior LEFT)
        Z = Vector((0.0, 0.0, 1.0))
        M4 = Matrix((X, Y, Z)).transposed().to_4x4()
        M4.translation = Vector((a.x, a.y, 0.0))
        frames.append(M4)
        pl = [lf for lf in leaves if lf.panel == i]
        ob, segs = _panel(f"{name}.panel.{i:02d}", w, z0, z1, pl, pan_u[i][0], rnd, coll, board_t=board_t)
        _write_attrs(ob, segs, pl, pan_u[i][0], mats_order)
        ob.matrix_world = M4
        ob.parent = root
        ob["m17_leaves"] = len(pl)

    # backers, cleats, back wall, reveal liners
    bk, wl = _Acc(), _Acc()
    yb0, yb1 = -board_t - backer_t, -board_t
    ywall = yb0 - standoff
    for i, (M4, w) in enumerate(zip(frames, widths)):
        bk.add(*_box_verts(0.002, w - 0.002, yb0, yb1 - 0.0002, z0 + 0.002, z1 - 0.002, M4))
        # French cleat / standoff strips (dark, mostly hidden)
        for zc in (z0 + 0.25, (z0 + z1) / 2, z1 - 0.25):
            wl.add(*_box_verts(0.05, w - 0.05, ywall, yb0 - 0.0002, zc - 0.04, zc + 0.04, M4))
        if back_wall:
            ext = slot_w / 2 + 0.004
            wl.add([M4 @ Vector(c) for c in ((-ext, ywall, 0.0), (w + ext, ywall, 0.0),
                                              (w + ext, ywall, ceiling_z), (-ext, ywall, ceiling_z))],
                   [(0, 1, 2, 3)])
        if base_reveal and z0 > 0.02:
            # recessed dark plinth (shadow-gap base)
            wl.add(*_box_verts(0.0, w, ywall, -0.03, 0.0, z0 - 0.003, M4))
    bko = _quad_mesh(name + ".backers", bk.v, bk.f, material("m17_backer"), coll, root)
    wlo = _quad_mesh(name + ".wall", wl.v, wl.f, material("m17_wall_dark"), coll, root)

    # light slots in the reveals: aluminium channel + opal lens on the wall, the lens is the emitter
    if lights and LP is not None and len(frames) > 1:
        lw, cw, chd = 0.012, 0.018, 0.012
        acc_c, acc_l = _Acc(), _Acc()
        for i in range(len(frames) - 1):
            pa = frames[i] @ Vector((widths[i], 0, 0))
            pb = frames[i + 1] @ Vector((0, 0, 0))
            c = (pa + pb) / 2
            nrm = (frames[i].col[1].xyz + frames[i + 1].col[1].xyz).normalized()
            tng = (pb - pa).normalized()
            Ms = Matrix((tng, nrm, Vector((0, 0, 1)))).transposed().to_4x4()
            Ms.translation = c + nrm * 0.0
            yw = ywall
            acc_c.add(*_box_verts(-cw / 2, cw / 2, yw, yw + chd, z0 + 0.02, z1 - 0.02, Ms))
            yl = yw + chd + 0.0005
            acc_l.add([Ms @ Vector(q) for q in ((-lw / 2, yl, z0 + 0.03), (lw / 2, yl, z0 + 0.03),
                                                (lw / 2, yl, z1 - 0.03), (-lw / 2, yl, z1 - 0.03))],
                      [(0, 1, 2, 3)])
        rgb, mx = LP._rgb_max1(LP.cct_rgb(slot_kelvin))
        lens_m = LP._emission_mat(f"m17_slot_lens_{int(slot_kelvin)}K", rgb,
                                  slot_lm_per_m / LP.EFFICACY / lw / math.pi * mx)
        _quad_mesh(name + ".slot_channels", acc_c.v, acc_c.f, material("m17_alu"), coll, root)
        lo = _quad_mesh(name + ".slot_lenses", acc_l.v, acc_l.f, lens_m, coll, root)
        lo.visible_shadow = False
        lo["sfo_kind"] = "m17_slot"
        lo["sfo_lumens_per_m"] = slot_lm_per_m

    # soffit strip + concealed grazing slot along every panel
    if ceiling:
        acc = _Acc()
        for M4, w in zip(frames, widths):
            ext = slot_w / 2 + 0.01
            acc.add([M4 @ Vector(c) for c in ((-ext, ywall, ceiling_z), (w + ext, ywall, ceiling_z),
                                              (w + ext, ceiling_depth, ceiling_z),
                                              (-ext, ceiling_depth, ceiling_z))], [(3, 2, 1, 0)])
        _quad_mesh(name + ".soffit", acc.v, acc.f, M.get("drywall_white"), coll, root)
    if lights and LP is not None and graze_lm_per_m > 0:
        gcol = bpy.data.collections.new(name + ".graze")
        coll.children.link(gcol)
        for i, (M4, w) in enumerate(zip(frames, widths)):
            p0 = M4 @ Vector((0, 0.0, 0))
            p1 = M4 @ Vector((w, 0.0, 0))
            g = LP.grazer_slot((p0.x, p0.y), (p1.x, p1.y), ceiling_z, lumens_per_m=graze_lm_per_m,
                               kelvin=graze_kelvin, offset=0.05, name=f"{name}.graze.{i:02d}", collection=gcol,
                               inset=0.0)
            for o in (g["lens"], g["fin"]):
                o.parent = root
    root["n_leaves"] = len(leaves)
    root["panel_widths"] = [round(w, 4) for w in widths]
    root["developed_length"] = round(length, 4)
    return root
