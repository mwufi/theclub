"""SFO Club main room, M1: the perforated "star" ceiling ovals.

What the photos show (IMG_4975/4979/4983/4985/4986 + video, read at full resolution)
------------------------------------------------------------------------------------
* A shallow elliptical field of ~1.2 m satin-metal panels (warm pewter/champagne paint), hung ~3.6 m up. The field is
  flat in the middle and ROLLS DOWN toward its edge (hole ellipses compress near the rim), so the edge panels are
  curved and cut to the ellipse.
* Panel joints read as hair-lines: a ~3 mm reveal over a dark carrier.
* Holes are round, mostly 40-55 mm with smaller 15-35 mm ones, in little touching groups of 1..8 ("constellations")
  whose density drifts across the field in soft bands: dense milky patches, near-empty gaps.
* Most holes are NOT open: each frames a mirror-polished disc set ~1 cm behind the panel and tilted a few degrees,
  so it reflects a random bit of the room (warm light, red jackets, green chairs) and shows a dark parallax crescent
  at one side. A minority are open onto the warm-lit plenum. That is why the field sparkles and why a few holes
  read black (a disc tilted to a dark part of the room).
* Set into the field: round speakers (white trim ring, dark grille), concealed sprinkler cover plates (flush discs with
  a dark ring gap), smoke detectors (low white domes with a vented band), and wireless access points.
* Rim: the field edge tucks behind a white drywall lip. An LED tape in that slot washes the field edge (the bright
  line plus the silvery glow on the outer panels). Below and outside the lip there is a flat white soffit at ~3.2 m with
  a black shadow-gap reveal following the oval about 0.6 m out.
* The 2nd oval also has an inner elliptical DRUM: a white drywall puck hanging below the field, with an up-light in its
  top reveal washing the panels around it. The chandelier (M24) hangs from canopies on its underside.

Builders (all metres, z up; the local frame is centred on the oval, and the local +x is the major axis)
---------------------------------------------------------------------------------------------------------
star_oval(location, rotation_z, collection, seed, **params)   one complete oval (field + holes + mirrors + plenum +
                                                                 fixtures + rim + cove + optional drum). Returns root.
soffit_plane(outline, z, cutouts, collection)                   flat white ceiling at the soffit level with the
                                                                 elliptical openings that the ovals sit in.
build_main_ovals(collection, seed, big=..., small=...)          both ovals of the main room at the provisional layout
                                                                 (README.md), plus the soffit plane between them.
Helpers: hole_layout(...) (sampling only, no Blender), field_z(...) (the field height function).
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.geometry import delaunay_2d_cdt

try:
    import materials as M          # SFO library (lib/) on sys.path
except Exception:                  # pragma: no cover
    M = None

try:
    import lighting as L
except Exception:                  # pragma: no cover
    L = None


# ======================================================================================================
# geometry of the field
# ======================================================================================================
def _rho(x, y, a, b):
    return math.sqrt((x / a) ** 2 + (y / b) ** 2)


def edge_distance(x, y, a, b):
    """First-order distance from (x, y) to the ellipse edge (positive inside)."""
    r = _rho(x, y, a, b)
    if r < 1e-9:
        return min(a, b)
    g = math.sqrt((x / (a * a)) ** 2 + (y / (b * b)) ** 2) / r
    return (1.0 - r) / max(g, 1e-9)


def field_z(x, y, a, b, z_field=3.6, edge_w=1.0, edge_drop=0.22, edge_pow=2.0, dome=0.03):
    """Underside height of the field at local (x, y): flat (plus a faint `dome`) in the middle, rolling down by
    `edge_drop` over the last `edge_w` metres to the rim."""
    d = edge_distance(x, y, a, b)
    t = min(1.0, max(0.0, 1.0 - d / edge_w))
    r2 = min(1.0, (x / a) ** 2 + (y / b) ** 2)
    return z_field + dome * (1.0 - r2) - edge_drop * (t ** edge_pow)


def _normal(x, y, zf, h=0.01):
    dzx = (zf(x + h, y) - zf(x - h, y)) / (2 * h)
    dzy = (zf(x, y + h) - zf(x, y - h)) / (2 * h)
    return Vector((-dzx, -dzy, 1.0)).normalized()


def ellipse_pts(a, b, step=0.04, s=0.0):
    """CCW points of the ellipse offset outward by s (along the true normal), ~`step` apart; returns
    [(x, y, nx, ny)]."""
    per = math.pi * (3 * (a + b) - math.sqrt((3 * a + b) * (a + 3 * b)))
    n = max(64, int(per / step))
    out = []
    for k in range(n):
        t = 2 * math.pi * k / n
        px, py = a * math.cos(t), b * math.sin(t)
        nx, ny = b * math.cos(t), a * math.sin(t)
        L_ = math.hypot(nx, ny)
        nx, ny = nx / L_, ny / L_
        out.append((px + nx * s, py + ny * s, nx, ny))
    return out


# ======================================================================================================
# hole sampling (pure python)
# ======================================================================================================
def _density_field(rng, a, b, n_blobs, drift_deg, streaks):
    blobs = []
    for _ in range(n_blobs):
        blobs.append((rng.uniform(-a, a), rng.uniform(-b, b), rng.uniform(0.5, 2.4), rng.uniform(0.35, 1.0), 1.0, 0.0))
    th = math.radians(drift_deg)
    for _ in range(streaks):            # elongated drifts ("milky way" bands) along a common direction
        ang = th + rng.gauss(0, 0.35)
        blobs.append((rng.uniform(-a, a), rng.uniform(-b, b), rng.uniform(0.5, 1.0), rng.uniform(0.6, 1.0),
                      rng.uniform(3.0, 6.0), ang))
    # gaussian blobs on a coarse grid, looked up bilinearly
    cell = 0.1
    nx, ny = int(2 * a / cell) + 3, int(2 * b / cell) + 3
    grid = [[0.0] * ny for _ in range(nx)]
    for bx, by, br, bw, stretch, ang in blobs:
        ca, sa = math.cos(ang), math.sin(ang)
        reach = br * stretch * 2.6
        i0, i1 = max(0, int((bx - reach + a) / cell)), min(nx - 1, int((bx + reach + a) / cell) + 1)
        j0, j1 = max(0, int((by - reach + b) / cell)), min(ny - 1, int((by + reach + b) / cell) + 1)
        for i in range(i0, i1 + 1):
            x = -a + i * cell - bx
            for j in range(j0, j1 + 1):
                y = -b + j * cell - by
                u = (x * ca + y * sa) / (br * stretch)
                v = (-x * sa + y * ca) / br
                d2 = u * u + v * v
                if d2 < 7:
                    grid[i][j] += bw * math.exp(-d2)

    def f(x, y):
        gx, gy = (x + a) / cell, (y + b) / cell
        i, j = int(gx), int(gy)
        if i < 0 or j < 0 or i >= nx - 1 or j >= ny - 1:
            return 0.0
        fx, fy = gx - i, gy - j
        v = (grid[i][j] * (1 - fx) * (1 - fy) + grid[i + 1][j] * fx * (1 - fy) + grid[i][j + 1] * (1 - fx) * fy
             + grid[i + 1][j + 1] * fx * fy)
        return min(1.0, v)
    return f


def _pick_diameter(rng, d_min, d_max):
    r = rng.random()
    if r < 0.74:
        return rng.uniform(0.84, 0.97) * d_max             # the common 48-56 mm "stars"
    if r < 0.95:
        return rng.uniform(0.55, 0.75) * d_max             # medium
    return rng.uniform(d_min, max(d_min, 0.45 * d_max))    # pin holes


def hole_layout(a, b, seed=1, group_rate=95.0, group_mean=2.7, group_max=7, d_min=0.015, d_max=0.052,
                clearance=0.004, edge_keep=0.06, density_power=0.9, floor_density=0.22, blobs_per_m2=0.16,
                streaks=None, drift_deg=25.0, keepouts=(), panel=(1.2, 1.2), panel_angle=0.0, joint_keep=0.012,
                max_holes=60000):
    """Sample the hole pattern for an oval with semi-axes a, b (local frame).
    Groups ("constellations") are seeded at `group_rate` per m^2 and accepted with probability
    density^density_power (density = drifting gaussian blobs + streaks, floor `floor_density`); each group has
    1..group_max holes placed by a touching random walk, mostly of one size.  Holes keep `clearance` from each
    other, `joint_keep` (+ radius) from panel joints, `edge_keep` from the oval edge and stay out of `keepouts`
    [(x, y, r)].  Returns [(x, y, d, group_id)]."""
    rng = random.Random(seed)
    area = math.pi * a * b
    streaks = int(area / 18) + 2 if streaks is None else streaks
    dens = _density_field(rng, a, b, int(area * blobs_per_m2) + 3, drift_deg, streaks)
    pw, ph = panel
    ca, sa = math.cos(panel_angle), math.sin(panel_angle)
    cell = 0.08
    hashg = {}
    holes = []

    def ok(x, y, d):
        if edge_distance(x, y, a, b) < d / 2 + edge_keep:
            return False
        u, v = x * ca + y * sa, -x * sa + y * ca
        fu, fv = u % pw, v % ph
        if min(fu, pw - fu, fv, ph - fv) < d / 2 + joint_keep:
            return False
        for kx, ky, kr in keepouts:
            if math.hypot(x - kx, y - ky) < kr + d / 2 + 0.01:
                return False
        gx, gy = int(math.floor(x / cell)), int(math.floor(y / cell))
        for ox in (-1, 0, 1):
            for oy in (-1, 0, 1):
                for hx, hy, hd in hashg.get((gx + ox, gy + oy), ()):
                    if math.hypot(x - hx, y - hy) < (d + hd) / 2 + clearance:
                        return False
        return True

    def add(x, y, d, gid):
        hashg.setdefault((int(math.floor(x / cell)), int(math.floor(y / cell))), []).append((x, y, d))
        holes.append((x, y, d, gid))

    n_try = int(area * group_rate)
    gid = 0
    for _ in range(n_try):
        x, y = rng.uniform(-a, a), rng.uniform(-b, b)
        if _rho(x, y, a, b) > 1.0:
            continue
        p = floor_density + (1 - floor_density) * dens(x, y) ** density_power
        if rng.random() > p:
            continue
        d0 = _pick_diameter(rng, d_min, d_max)
        if not ok(x, y, d0):
            continue
        gid += 1
        add(x, y, d0, gid)
        members = [(x, y, d0)]
        k = 1
        while rng.random() < 1 - 1 / group_mean:
            k += 1
        k = min(k, group_max)
        mixed = rng.random() < 0.25
        tries = 0
        while len(members) < k and tries < 30:
            tries += 1
            px, py, pd = rng.choice(members)
            d = _pick_diameter(rng, d_min, d_max) if mixed else d0 * rng.uniform(0.93, 1.07)
            ang = rng.uniform(0, 2 * math.pi)
            r = (pd + d) / 2 + rng.uniform(0.006, 0.032)
            nx_, ny_ = px + r * math.cos(ang), py + r * math.sin(ang)
            if ok(nx_, ny_, d):
                add(nx_, ny_, d, gid)
                members.append((nx_, ny_, d))
        if len(holes) >= max_holes:
            break
    return holes


# ======================================================================================================
# materials
# ======================================================================================================
def _nodes_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for nd in list(nt.nodes):
        nt.nodes.remove(nd)
    return m, nt, nt.nodes.new("ShaderNodeOutputMaterial")


def _lin(c):
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c)


def mat_panel_metal(name="m1_star_panel", color=(0.52, 0.51, 0.53), metallic=0.55, roughness=0.42, tone_var=0.03):
    """Satin metallic paint (warm pewter). Per-panel tone from the face attribute `m1_panel` + soft cloudiness +
    faint roller marks (anisotropic sheen along local x)."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m, nt, out = _nodes_mat(name)
    N, Lk = nt.nodes, nt.links
    attr = N.new("ShaderNodeAttribute"); attr.attribute_name = "m1_panel"; attr.attribute_type = "GEOMETRY"
    wn = N.new("ShaderNodeTexWhiteNoise"); wn.noise_dimensions = "1D"
    Lk.new(attr.outputs["Fac"], wn.inputs["W"])
    tc = N.new("ShaderNodeTexCoord")
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.8; nz.inputs["Detail"].default_value = 4
    Lk.new(tc.outputs["Object"], nz.inputs["Vector"])
    # tone = 1 + tone_var*(wn-0.5)*2 + 0.06*(nz-0.5)
    t1 = N.new("ShaderNodeMath"); t1.operation = "MULTIPLY_ADD"
    Lk.new(wn.outputs["Value"], t1.inputs[0]); t1.inputs[1].default_value = 2 * tone_var
    t1.inputs[2].default_value = 1 - tone_var
    t2 = N.new("ShaderNodeMath"); t2.operation = "MULTIPLY_ADD"
    Lk.new(nz.outputs["Fac"], t2.inputs[0]); t2.inputs[1].default_value = 0.12; Lk.new(t1.outputs[0], t2.inputs[2])
    t3 = N.new("ShaderNodeMath"); t3.operation = "SUBTRACT"; Lk.new(t2.outputs[0], t3.inputs[0]); t3.inputs[1].default_value = 0.06
    rgb = N.new("ShaderNodeRGB"); rgb.outputs[0].default_value = (*_lin(color), 1); rgb.name = rgb.label = "param:color"
    mul = N.new("ShaderNodeVectorMath"); mul.operation = "SCALE"
    Lk.new(rgb.outputs[0], mul.inputs[0]); Lk.new(t3.outputs[0], mul.inputs["Scale"])
    # roughness: base + fine smudge noise
    nr = N.new("ShaderNodeTexNoise"); nr.inputs["Scale"].default_value = 9.0; nr.inputs["Detail"].default_value = 6
    Lk.new(tc.outputs["Object"], nr.inputs["Vector"])
    rr = N.new("ShaderNodeMapRange")
    Lk.new(nr.outputs["Fac"], rr.inputs["Value"])
    rr.inputs["To Min"].default_value = roughness - 0.06; rr.inputs["To Max"].default_value = roughness + 0.08
    # roller marks: stretched noise -> bump
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (2.0, 60.0, 1.0)
    Lk.new(tc.outputs["Object"], mp.inputs["Vector"])
    nb = N.new("ShaderNodeTexNoise"); nb.inputs["Scale"].default_value = 3.0; nb.inputs["Detail"].default_value = 2
    Lk.new(mp.outputs[0], nb.inputs["Vector"])
    bump = N.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.04; bump.inputs["Distance"].default_value = 0.0002
    Lk.new(nb.outputs["Fac"], bump.inputs["Height"])
    bs = N.new("ShaderNodeBsdfPrincipled")
    Lk.new(mul.outputs[0], bs.inputs["Base Color"])
    bs.inputs["Metallic"].default_value = metallic
    Lk.new(rr.outputs[0], bs.inputs["Roughness"])
    if "Anisotropic" in bs.inputs:
        bs.inputs["Anisotropic"].default_value = 0.25
    if "Coat Weight" in bs.inputs:
        bs.inputs["Coat Weight"].default_value = 0.15
        bs.inputs["Coat Roughness"].default_value = 0.25
    Lk.new(bump.outputs[0], bs.inputs["Normal"])
    Lk.new(bs.outputs[0], out.inputs["Surface"])
    m.diffuse_color = (*color, 1)
    return m


def mat_mirror(name="m1_mirror_disc", glow=2.5, kelvin=2600.0):
    """The disc behind each hole: mirror-polished metal (it picks up red/green reflections of the room) whose
    face also carries a warm luminous sheen (param:glow, blackbody `kelvin`) -- the uniform cream "star" the photos
    show even where the reflected room is dark.  Per-disc haze and brightness vary with face attr m1_disc.
    Emission is not light-sampled (thousands of tiny emitters); the plenum and coves carry the room light."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m, nt, out = _nodes_mat(name)
    N, Lk = nt.nodes, nt.links
    attr = N.new("ShaderNodeAttribute"); attr.attribute_name = "m1_disc"; attr.attribute_type = "GEOMETRY"
    wn = N.new("ShaderNodeTexWhiteNoise"); wn.noise_dimensions = "1D"
    Lk.new(attr.outputs["Fac"], wn.inputs["W"])
    rr = N.new("ShaderNodeMapRange"); Lk.new(wn.outputs["Value"], rr.inputs["Value"])
    rr.inputs["To Min"].default_value = 0.02; rr.inputs["To Max"].default_value = 0.09
    wn2 = N.new("ShaderNodeTexWhiteNoise"); wn2.noise_dimensions = "1D"
    Lk.new(attr.outputs["Fac"], wn2.inputs["W"]); wn2.inputs["W"].default_value = 0
    sh = N.new("ShaderNodeMath"); sh.operation = "ADD"; Lk.new(attr.outputs["Fac"], sh.inputs[0]); sh.inputs[1].default_value = 17.3
    Lk.new(sh.outputs[0], wn2.inputs["W"])
    gr = N.new("ShaderNodeMapRange"); Lk.new(wn2.outputs["Value"], gr.inputs["Value"])
    gr.inputs["To Min"].default_value = 0.55; gr.inputs["To Max"].default_value = 1.25
    g = N.new("ShaderNodeValue"); g.name = g.label = "param:glow"; g.outputs[0].default_value = glow
    gm = N.new("ShaderNodeMath"); gm.operation = "MULTIPLY"; Lk.new(gr.outputs[0], gm.inputs[0]); Lk.new(g.outputs[0], gm.inputs[1])
    bb = N.new("ShaderNodeBlackbody"); bb.inputs[0].default_value = kelvin
    bs = N.new("ShaderNodeBsdfPrincipled")
    bs.inputs["Base Color"].default_value = (*_lin((0.93, 0.91, 0.88)), 1)
    bs.inputs["Metallic"].default_value = 1.0
    Lk.new(rr.outputs[0], bs.inputs["Roughness"])
    Lk.new(bb.outputs[0], bs.inputs["Emission Color"])
    Lk.new(gm.outputs[0], bs.inputs["Emission Strength"])
    Lk.new(bs.outputs[0], out.inputs["Surface"])
    try:
        m.cycles.emission_sampling = "NONE"
    except Exception:
        pass
    m.diffuse_color = (0.9, 0.9, 0.9, 1)
    return m


def mat_plenum(name="m1_plenum", kelvin=3000.0, strength=1.2):
    """Warm-lit plenum seen through the open holes: a softly uneven emissive ceiling (param:glow)."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m, nt, out = _nodes_mat(name)
    N, Lk = nt.nodes, nt.links
    tc = N.new("ShaderNodeTexCoord")
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.6; nz.inputs["Detail"].default_value = 2
    Lk.new(tc.outputs["Object"], nz.inputs["Vector"])
    rr = N.new("ShaderNodeMapRange"); Lk.new(nz.outputs["Fac"], rr.inputs["Value"])
    rr.inputs["To Min"].default_value = 0.4; rr.inputs["To Max"].default_value = 1.5
    g = N.new("ShaderNodeValue"); g.name = g.label = "param:glow"; g.outputs[0].default_value = strength
    mu = N.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; Lk.new(rr.outputs[0], mu.inputs[0]); Lk.new(g.outputs[0], mu.inputs[1])
    bb = N.new("ShaderNodeBlackbody"); bb.inputs[0].default_value = kelvin
    em = N.new("ShaderNodeEmission"); Lk.new(bb.outputs[0], em.inputs["Color"]); Lk.new(mu.outputs[0], em.inputs["Strength"])
    Lk.new(em.outputs[0], out.inputs["Surface"])
    return m


def _simple(name, color, rough=0.5, metallic=0.0, emit=None, emit_strength=0.0, coat=0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m, nt, out = _nodes_mat(name)
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bs.inputs["Base Color"].default_value = (*_lin(color), 1)
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Metallic"].default_value = metallic
    if coat and "Coat Weight" in bs.inputs:
        bs.inputs["Coat Weight"].default_value = coat
    if emit:
        bs.inputs["Emission Color"].default_value = (*_lin(emit), 1)
        bs.inputs["Emission Strength"].default_value = emit_strength
    nt.links.new(bs.outputs[0], out.inputs["Surface"])
    m.diffuse_color = (*color, 1)
    return m


def mat_grille(name="m1_speaker_grille"):
    """Dark perforated steel grille: a fine round-hole pattern (3 mm pitch) as dark dots + bump."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m, nt, out = _nodes_mat(name)
    N, Lk = nt.nodes, nt.links
    tc = N.new("ShaderNodeTexCoord")
    vor = N.new("ShaderNodeTexVoronoi"); vor.inputs["Scale"].default_value = 330.0; vor.inputs["Randomness"].default_value = 0.0
    Lk.new(tc.outputs["Object"], vor.inputs["Vector"])
    st = N.new("ShaderNodeMath"); st.operation = "LESS_THAN"; Lk.new(vor.outputs["Distance"], st.inputs[0]); st.inputs[1].default_value = 0.33
    mix = N.new("ShaderNodeMix"); mix.data_type = "RGBA"
    Lk.new(st.outputs[0], mix.inputs["Factor"])
    mix.inputs["A"].default_value = (*_lin((0.30, 0.29, 0.28)), 1)
    mix.inputs["B"].default_value = (0.004, 0.004, 0.004, 1)
    bump = N.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.5
    Lk.new(st.outputs[0], bump.inputs["Height"]); bump.invert = True
    bs = N.new("ShaderNodeBsdfPrincipled")
    Lk.new(mix.outputs["Result"], bs.inputs["Base Color"])
    bs.inputs["Metallic"].default_value = 0.6
    bs.inputs["Roughness"].default_value = 0.45
    Lk.new(bump.outputs[0], bs.inputs["Normal"])
    Lk.new(bs.outputs[0], out.inputs["Surface"])
    return m


def _lib(name, fallback_color):
    if M is not None:
        try:
            return M.get(name)
        except Exception:
            pass
    return _simple("m1_" + name, fallback_color, 0.8)


def mat_led_tape(name="m1_led_tape", kelvin=2700.0, strength=40.0):
    """The visible LED tape (phosphor dots on a white strip). Emission is NOT light-sampled (the cove area lights
    carry the real flux), so the tape only adds the visible glow line."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m, nt, out = _nodes_mat(name)
    N, Lk = nt.nodes, nt.links
    bb = N.new("ShaderNodeBlackbody"); bb.inputs[0].default_value = kelvin
    em = N.new("ShaderNodeEmission"); Lk.new(bb.outputs[0], em.inputs["Color"])
    em.inputs["Strength"].default_value = strength
    Lk.new(em.outputs[0], out.inputs["Surface"])
    try:
        m.cycles.emission_sampling = "NONE"
    except Exception:
        pass
    return m


# ======================================================================================================
# mesh helpers
# ======================================================================================================
def _obj(name, bm, mats, collection, parent=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for mt in mats:
        me.materials.append(mt)
    ob = bpy.data.objects.new(name, me)
    collection.objects.link(ob)
    if parent is not None:
        ob.parent = parent
    return ob


def _clip(poly, nx, ny, c):
    """Sutherland-Hodgman: keep the side nx*x + ny*y <= c."""
    out = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        dp, dq = nx * p[0] + ny * p[1] - c, nx * q[0] + ny * q[1] - c
        if dp <= 0:
            out.append(p)
        if (dp <= 0) != (dq <= 0):
            t = dp / (dp - dq)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


def _inside_convex(poly, x, y, margin=0.0):
    n = len(poly)
    for i in range(n):
        (ax, ay), (bx, by) = poly[i], poly[(i + 1) % n]
        ex, ey = bx - ax, by - ay
        L_ = math.hypot(ex, ey)
        if L_ < 1e-12:
            continue
        if (ex * (y - ay) - ey * (x - ax)) / L_ < margin:     # CCW polygon: inside is the left
            return False
    return True


def _disc_frame(c, n):
    n = Vector(n).normalized()
    t = Vector((1, 0, 0)) if abs(n.x) < 0.9 else Vector((0, 1, 0))
    u = n.cross(t).normalized()
    v = n.cross(u)
    return Matrix(((u.x, v.x, n.x, c[0]), (u.y, v.y, n.y, c[1]), (u.z, v.z, n.z, c[2]), (0, 0, 0, 1)))


def _cyl(bm, c, r, depth, seg=24, r2=None, n=(0, 0, 1)):
    """Cylinder/cone centred at c along n."""
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r,
                          radius2=r if r2 is None else r2, depth=depth, matrix=_disc_frame(c, n))


# ======================================================================================================
# fixtures
# ======================================================================================================
FIXTURE_CUT = {"speaker": 0.122, "sprinkler": 0.046, "detector": 0.0, "access_point": 0.0, "pinlight": 0.032}
FIXTURE_KEEP = {"speaker": 0.155, "sprinkler": 0.07, "detector": 0.10, "access_point": 0.15, "pinlight": 0.05}


def plan_fixtures(a, b, rng, edge_w, counts=None, min_gap=1.1, drum=None):
    """Positions of the devices in the field, a jittered Poisson set kept off the rolled edge and the drum.
    counts: dict kind -> n (default scaled from the area: speakers 1/11 m^2, sprinklers 1/9 m^2 (light-hazard
    spacing), detectors 1/28 m^2, access points 1/60 m^2)."""
    area = math.pi * a * b
    counts = counts or {"speaker": max(1, round(area / 11)), "sprinkler": max(2, round(area / 9)),
                        "detector": max(1, round(area / 28)), "access_point": max(1, round(area / 60))}
    out = []
    for kind, n in counts.items():
        placed = 0
        for _ in range(4000):
            if placed >= n:
                break
            x, y = rng.uniform(-a, a), rng.uniform(-b, b)
            if edge_distance(x, y, a, b) < edge_w + 0.25:
                continue
            if drum and ((x - drum[0]) / (drum[2] + 0.4)) ** 2 + ((y - drum[1]) / (drum[3] + 0.4)) ** 2 < 1:
                continue
            gap = min_gap if kind != "sprinkler" else 0.8
            if any(math.hypot(x - ox, y - oy) < (gap if k2 == kind else 0.45) for ox, oy, k2 in out):
                continue
            out.append((x, y, kind))
            placed += 1
    return out


def _build_fixtures(fix, zf, coll, root, name, rng):
    bm_white, bm_grille, bm_dark, bm_led, bm_chrome = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()
    for (x, y, kind) in fix:
        z = zf(x, y)
        if kind == "speaker":
            # 270 mm trim ring (white), recessed grille, back can (dark)
            bmesh.ops.create_circle(bm_white, cap_ends=False, segments=48, radius=0.135, matrix=Matrix.Translation((x, y, z - 0.004)))
            ring = bmesh.new()
            r_out = [bm_white.verts.new((x + 0.135 * math.cos(2 * math.pi * k / 48), y + 0.135 * math.sin(2 * math.pi * k / 48), z - 0.004)) for k in range(48)]
            r_in = [bm_white.verts.new((x + 0.118 * math.cos(2 * math.pi * k / 48), y + 0.118 * math.sin(2 * math.pi * k / 48), z - 0.003)) for k in range(48)]
            r_top = [bm_white.verts.new((x + 0.118 * math.cos(2 * math.pi * k / 48), y + 0.118 * math.sin(2 * math.pi * k / 48), z + 0.012)) for k in range(48)]
            r_out_t = [bm_white.verts.new((x + 0.137 * math.cos(2 * math.pi * k / 48), y + 0.137 * math.sin(2 * math.pi * k / 48), z + 0.0005)) for k in range(48)]
            ring.free()
            for k in range(48):
                k1 = (k + 1) % 48
                bm_white.faces.new((r_out[k], r_out[k1], r_in[k1], r_in[k]))
                bm_white.faces.new((r_in[k], r_in[k1], r_top[k1], r_top[k]))
                bm_white.faces.new((r_out_t[k], r_out_t[k1], r_out[k1], r_out[k]))
            bmesh.ops.create_circle(bm_grille, cap_ends=True, segments=48, radius=0.119, matrix=Matrix.Translation((x, y, z + 0.010)))
            _cyl(bm_dark, (x, y, z + 0.09), 0.125, 0.16, 24)
        elif kind == "sprinkler":
            # concealed cover plate 80 mm, 3 mm below the panel in a 92 mm cut (dark ring), cup above
            _cyl(bm_white, (x, y, z - 0.0035), 0.040, 0.0025, 32)
            _cyl(bm_dark, (x, y, z + 0.03), 0.045, 0.06, 20)
            for k in range(3):     # tiny solder clips
                a_ = 2 * math.pi * k / 3 + 0.3
                _cyl(bm_chrome, (x + 0.041 * math.cos(a_), y + 0.041 * math.sin(a_), z - 0.002), 0.003, 0.004, 6)
        elif kind == "detector":
            # surface smoke detector: base disc, vented band, low dome; status LED
            _cyl(bm_white, (x, y, z - 0.008), 0.072, 0.016, 40)
            for k in range(20):
                a_ = 2 * math.pi * k / 20
                cx, cy = x + 0.058 * math.cos(a_), y + 0.058 * math.sin(a_)
                fin = bmesh.ops.create_cube(bm_dark, size=1.0)["verts"]
                bmesh.ops.transform(bm_dark, verts=fin, matrix=Matrix.Translation((cx, cy, z - 0.026)) @ Matrix.Rotation(a_, 4, "Z") @ Matrix.Diagonal((0.004, 0.012, 0.018, 1)))
            _cyl(bm_white, (x, y, z - 0.026), 0.054, 0.020, 40)
            dome = bmesh.ops.create_uvsphere(bm_white, u_segments=32, v_segments=12, radius=1.0)["verts"]
            dome = [v for v in dome]
            for v in dome:
                v.co.z = min(v.co.z, 0.0)
            bmesh.ops.transform(bm_white, verts=dome, matrix=Matrix.Translation((x, y, z - 0.036)) @ Matrix.Diagonal((0.056, 0.056, 0.018, 1)))
            _cyl(bm_led, (x + 0.03, y, z - 0.0545), 0.0025, 0.002, 8)
        elif kind == "access_point":
            ap = bmesh.ops.create_cube(bm_white, size=1.0)["verts"]
            bmesh.ops.transform(bm_white, verts=ap, matrix=Matrix.Translation((x, y, z - 0.018)) @ Matrix.Rotation(rng.uniform(0, 1.57), 4, "Z") @ Matrix.Diagonal((0.20, 0.20, 0.034, 1)))
            bmesh.ops.bevel(bm_white, geom=[e for e in bm_white.edges if all(v in set(ap) for v in e.verts)], offset=0.012, segments=3, affect="EDGES")
            _cyl(bm_led, (x, y, z - 0.0352), 0.004, 0.001, 12)
        elif kind == "pinlight":
            _cyl(bm_white, (x, y, z - 0.002), 0.032, 0.004, 32)
            _cyl(bm_led, (x, y, z + 0.004), 0.012, 0.002, 16)
    mats = {
        "white": _lib("plastic_white", (0.92, 0.92, 0.9)),
        "grille": mat_grille(),
        "dark": _simple("m1_dark_can", (0.03, 0.03, 0.03), 0.6),
        "led": _simple("m1_status_led", (0.1, 0.4, 0.1), 0.3, emit=(0.2, 1.0, 0.3), emit_strength=6.0),
        "chrome": _lib("metal_chrome", (0.9, 0.9, 0.9)),
    }
    obs = []
    for key, bm_ in (("white", bm_white), ("grille", bm_grille), ("dark", bm_dark), ("led", bm_led), ("chrome", bm_chrome)):
        if len(bm_.verts) == 0:
            bm_.free()
            continue
        obs.append(_obj(f"{name}.fixtures.{key}", bm_, [mats[key]], coll, root))
    return obs


# ======================================================================================================
# the oval
# ======================================================================================================
def star_oval(location=(0.0, 0.0, 0.0), rotation_z=0.0, collection=None, seed=11, *, name="star_oval",
              a=8.0, b=5.5, z_field=3.62, edge_w=1.0, edge_drop=0.22, edge_pow=2.0, dome=0.03,
              panel=(1.2, 1.2), panel_angle=0.0, reveal=0.003, thick=0.0015,
              holes=None, hole_kw=None, mirror_frac=0.93, mirror_gap=(0.006, 0.014), mirror_tilt_deg=6.0, disc_scale=(0.86, 1.0), disc_offset=0.35,
              disc_glow=1.0,
              plenum_h=0.22, plenum_glow=0.25, plenum_kelvin=3000.0,
              fixtures=True, fixture_counts=None,
              z_soffit=3.20, lip_s=0.06, lip_over=-0.07, lip_t=0.016, gap_s=0.62, gap_w=0.022, gap_d=0.035,
              s_outer=1.10, cove_lm_per_m=1000.0, cove_kelvin=2700.0, cove_tilt_deg=50.0, cove_tape=True,
              drum=None, drum_depth=0.20, drum_reveal=0.07, drum_lm_per_m=450.0, canopies=3,
              curve_step=0.06, edge_step=0.04):
    """One perforated star oval.  The local frame is centred on the ellipse (semi-axes a along x, b along y).
    Pieces (children of the returned Empty):
      .field        curved 1.5 mm panels (`panel` size, `panel_angle`) cut to the ellipse with every hole a real
                    bore (face attr m1_panel = panel id).  Underside height = field_z(...).
      .joints       dark carrier strips over the panel reveals (no light leaks between panels).
      .mirrors      one polished, faintly luminous disc behind each of `mirror_frac` of the holes, `mirror_gap`
                    above the panel, `disc_scale` x the bore, off-centre by up to `disc_offset` of the radius, tilted
                    ~N(0, mirror_tilt_deg) (face attr m1_disc = hole id; material param:glow = disc_glow).
      .plenum       dim warm emissive plenum `plenum_h` above the field (param:glow = plenum_glow) seen through the
                    open holes, with a black skirt.
      .fixtures.*   speakers, sprinkler plates, smoke detectors, access points (fixture_counts overrides).
      .rim          white drywall lip (its top lip_over relative to the field edge, i.e. below it by default, at
                    lip_s outside it), flat soffit at
                    z_soffit out to s_outer, with a black shadow gap at gap_s (all offsets along the oval normal).
      .cove         LED area lights on the lip top (cove_lm_per_m, aimed up/inward by cove_tilt_deg) that wash the
                    rolled field edge from below, + the visible tape (the bright line of the photos).
      .drum         (if drum=(cx, cy, da, db)) the white drywall puck, drum_depth deep, with an up-light in its top
                    reveal and `canopies` chandelier canopies under it (positions in root['m1_canopies']).
    holes: precomputed [(x, y, d, gid)] or None (hole_layout(a, b, seed, **hole_kw)).
    Returns the root Empty (custom props: m1_kind, m1_holes, m1_a, m1_b, m1_z_edge, m1_z_soffit)."""
    coll = collection or bpy.context.collection
    rng = random.Random(seed)
    root = bpy.data.objects.new(name, None)
    root.empty_display_size = 1.0
    root.location = Vector(location)
    root.rotation_euler = (0, 0, rotation_z)
    coll.objects.link(root)

    def zf(x, y):
        return field_z(x, y, a, b, z_field, edge_w, edge_drop, edge_pow, dome) + location[2]

    z_edge = zf(a, 0.0)

    # ---------- fixtures + holes ----------
    fix = plan_fixtures(a, b, rng, edge_w, fixture_counts, drum=drum) if fixtures else []
    keep = [(x, y, FIXTURE_KEEP[k]) for x, y, k in fix]
    if drum:
        dx, dy, da, db = drum
        # holes stop just outside the drum
        for k in range(48):
            t = 2 * math.pi * k / 48
            keep.append((dx + da * math.cos(t), dy + db * math.sin(t), 0.08))
    if holes is None:
        kw = dict(hole_kw or {})
        kw.setdefault("panel", panel)
        kw.setdefault("panel_angle", panel_angle)
        kw.setdefault("joint_keep", 0.012 + reveal)
        holes = hole_layout(a, b, seed=seed, keepouts=keep, **kw)
    if drum:
        dx, dy, da, db = drum
        holes = [h for h in holes if ((h[0] - dx) / da) ** 2 + ((h[1] - dy) / db) ** 2 > 1.0]

    # ---------- field panels ----------
    ca, sa = math.cos(panel_angle), math.sin(panel_angle)

    def to_uv(x, y):
        return (x * ca + y * sa, -x * sa + y * ca)

    def to_xy(u, v):
        return (u * ca - v * sa, u * sa + v * ca)

    ell = [to_uv(p[0], p[1]) for p in ellipse_pts(a, b, edge_step)]
    pw, ph = panel
    R = math.hypot(a, b) + 0.1
    by_tile = {}
    for i, (x, y, d, g) in enumerate(holes):
        u, v = to_uv(x, y)
        by_tile.setdefault((math.floor(u / pw), math.floor(v / ph)), []).append((u, v, d, i))
    cuts = [(to_uv(x, y), FIXTURE_CUT[k]) for x, y, k in fix if FIXTURE_CUT[k] > 0]
    bm = bmesh.new()
    pid_layer = bm.faces.layers.float.new("m1_panel")
    is_bottom = []
    n_panels = 0
    for ti in range(-int(R / pw) - 1, int(R / pw) + 2):
        for tj in range(-int(R / ph) - 1, int(R / ph) + 2):
            u0, v0 = ti * pw + reveal / 2, tj * ph + reveal / 2
            u1, v1 = (ti + 1) * pw - reveal / 2, (tj + 1) * ph - reveal / 2
            poly = ell
            for nx, ny, c in ((-1, 0, -u0), (1, 0, u1), (0, -1, -v0), (0, 1, v1)):
                poly = _clip(poly, nx, ny, c)
                if len(poly) < 3:
                    break
            if len(poly) < 3:
                continue
            area = 0.5 * sum(poly[k][0] * poly[(k + 1) % len(poly)][1] - poly[(k + 1) % len(poly)][0] * poly[k][1] for k in range(len(poly)))
            if area < 0.01:
                continue
            # merge near-duplicate polygon points
            clean = [poly[0]]
            for p in poly[1:]:
                if math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 1e-4:
                    clean.append(p)
            if math.hypot(clean[0][0] - clean[-1][0], clean[0][1] - clean[-1][1]) < 1e-4:
                clean.pop()
            # resample the outline (the straight joint edges cross the rolled zone: without points along them the
            # panel would tent between its corners)
            dense = []
            for k in range(len(clean)):
                (pu, pv), (qu, qv) = clean[k], clean[(k + 1) % len(clean)]
                nseg = max(1, int(math.ceil(math.hypot(qu - pu, qv - pv) / curve_step)))
                for m in range(nseg):
                    dense.append((pu + (qu - pu) * m / nseg, pv + (qv - pv) * m / nseg))
            pts = [Vector(p) for p in dense]
            faces = [list(range(len(pts)))]
            circles = []
            th = by_tile.get((ti, tj), [])
            for (hu, hv, hd, hi) in th:
                seg = 10 if hd < 0.025 else (14 if hd < 0.04 else 18)
                i0 = len(pts)
                pts += [Vector((hu + hd / 2 * math.cos(2 * math.pi * k / seg), hv + hd / 2 * math.sin(2 * math.pi * k / seg))) for k in range(seg)]
                faces.append(list(range(i0, i0 + seg)))
            for (cu, cv), cr in cuts:
                if u0 + cr < cu < u1 - cr and v0 + cr < cv < v1 - cr:
                    seg = 40
                    i0 = len(pts)
                    pts += [Vector((cu + cr * math.cos(2 * math.pi * k / seg), cv + cr * math.sin(2 * math.pi * k / seg))) for k in range(seg)]
                    faces.append(list(range(i0, i0 + seg)))
            # Steiner points where the field curves (so the roll-down is smooth)
            umin, umax = min(p[0] for p in clean), max(p[0] for p in clean)
            vmin, vmax = min(p[1] for p in clean), max(p[1] for p in clean)
            uu = umin + curve_step / 2
            while uu < umax:
                vv = vmin + curve_step / 2
                while vv < vmax:
                    x, y = to_xy(uu, vv)
                    if edge_distance(x, y, a, b) < edge_w + 0.1 and _inside_convex(clean, uu, vv, 0.01):
                        if all(math.hypot(uu - hu, vv - hv) > hd / 2 + 0.006 for hu, hv, hd, _ in th) and \
                                all(math.hypot(uu - cu, vv - cv) > cr + 0.01 for (cu, cv), cr in cuts):
                            pts.append(Vector((uu, vv)))
                    vv += curve_step
                uu += curve_step
            try:
                vs, _, fs, _, _, _ = delaunay_2d_cdt(pts, [], faces, 2, 1e-7)
            except Exception as e:     # pragma: no cover
                print("cdt failed", ti, tj, e)
                continue
            pval = n_panels * 0.6180339 % 1.0
            vb, vt = [], []
            for p in vs:
                x, y = to_xy(p.x, p.y)
                z = zf(x, y) - location[2]
                vb.append(bm.verts.new((x, y, z))); is_bottom.append(True)
                vt.append(bm.verts.new((x, y, z + thick))); is_bottom.append(False)
            for f in fs:
                try:
                    fc = bm.faces.new([vb[i] for i in f][::-1])      # underside faces down
                    fc[pid_layer] = pval
                    fc.smooth = True
                    ft = bm.faces.new([vt[i] for i in f])
                    ft[pid_layer] = pval
                except ValueError:
                    pass
            # walls: the panel edge (outward) and every bore (inward), as their own verts (radial auto normals)
            for fi, face in enumerate(faces):
                ring = [pts[i] for i in face]
                n = len(ring)
                lo, hi = [], []
                for p in ring:
                    x, y = to_xy(p.x, p.y)
                    z = zf(x, y) - location[2]
                    lo.append(bm.verts.new((x, y, z))); is_bottom.append(False)
                    hi.append(bm.verts.new((x, y, z + thick))); is_bottom.append(False)
                for k in range(n):
                    k1 = (k + 1) % n
                    q = (lo[k], lo[k1], hi[k1], hi[k])
                    try:
                        fc = bm.faces.new(q if fi == 0 else q[::-1])
                        fc[pid_layer] = pval
                        fc.smooth = fi > 0
                    except ValueError:
                        pass
            n_panels += 1
    field = _obj(name + ".field", bm, [mat_panel_metal()], coll, root)
    # analytic normals: the CDT has long thin triangles, so interpolated normals would show facets
    me = field.data
    try:      # the long CDT triangles are flat; keep their facets out of the grazing cove light
        field.cycles.shadow_terminator_geometry_offset = 0.6
    except Exception:
        pass
    nrm = []
    for v, bot in zip(me.vertices, is_bottom):
        if bot:
            n = _normal(v.co.x, v.co.y, zf)
            nrm.append((-n.x, -n.y, -n.z))
        else:
            nrm.append((0.0, 0.0, 0.0))
    try:
        me.normals_split_custom_set_from_vertices(nrm)
    except Exception as e:     # pragma: no cover
        print("custom normals skipped:", e)

    # ---------- joint carriers ----------
    bmj = bmesh.new()
    zj = thick + 0.003
    for axis in (0, 1):
        step_ = pw if axis == 0 else ph
        for k in range(-int(R / step_) - 1, int(R / step_) + 2):
            c = k * step_
            run = []
            s = -R
            while s <= R + 1e-6:
                u, v = (c, s) if axis == 0 else (s, c)
                x, y = to_xy(u, v)
                if _rho(x, y, a, b) < 0.995:
                    run.append((u, v))
                elif run:
                    break
                s += 0.1
            if len(run) < 2:
                continue
            prev = None
            for (u, v) in run:
                du, dv = (0.014, 0) if axis == 0 else (0, 0.014)
                pa = to_xy(u - du, v - dv); pb = to_xy(u + du, v + dv)
                va = bmj.verts.new((pa[0], pa[1], zf(*pa) - location[2] + zj))
                vb = bmj.verts.new((pb[0], pb[1], zf(*pb) - location[2] + zj))
                if prev:
                    bmj.faces.new((prev[0], prev[1], vb, va))
                prev = (va, vb)
    _obj(name + ".joints", bmj, [_simple("m1_joint_carrier", (0.02, 0.02, 0.02), 0.7)], coll, root)

    # ---------- mirror discs ----------
    bmm = bmesh.new()
    did = bmm.faces.layers.float.new("m1_disc")
    n_mirror = 0
    tilt = math.radians(mirror_tilt_deg)
    open_holes = 0
    for i, (x, y, d, g) in enumerate(holes):
        if rng.random() > mirror_frac:
            open_holes += 1
            continue
        n = _normal(x, y, zf)
        ax = Vector((rng.gauss(0, 1), rng.gauss(0, 1), 0)).normalized()
        n2 = (Matrix.Rotation(rng.gauss(0, tilt), 3, ax) @ n).normalized()
        # disc a touch smaller/larger than the bore and off-centre: the dark parallax crescent of the photos
        off = rng.uniform(0, disc_offset) * d / 2
        oa = rng.uniform(0, 2 * math.pi)
        c = Vector((x + off * math.cos(oa), y + off * math.sin(oa), zf(x, y) - location[2])) + n * (thick + rng.uniform(*mirror_gap))
        r = d / 2 * rng.uniform(*disc_scale)
        seg = 12 if d > 0.03 else 8
        fr = _disc_frame(c, n2)
        vs = [bmm.verts.new(fr @ Vector((r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg), 0))) for k in range(seg)]
        f = bmm.faces.new(vs[::-1])
        f[did] = (i * 0.7548776) % 1.0
        n_mirror += 1
    if n_mirror:
        _obj(name + ".mirrors", bmm, [mat_mirror(glow=disc_glow)], coll, root)
    else:
        bmm.free()

    # ---------- plenum ----------
    bmp = bmesh.new()
    rings = 28
    angs = ellipse_pts(a, b, 0.25)
    grid = []
    for ri in range(rings + 1):
        f_ = ri / rings
        row = []
        for (px, py, _, _) in angs:
            x, y = px * f_, py * f_
            row.append(bmp.verts.new((x, y, zf(x, y) - location[2] + plenum_h)))
        grid.append(row)
    na = len(angs)
    for ri in range(rings):
        for k in range(na):
            k1 = (k + 1) % na
            bmp.faces.new((grid[ri][k], grid[ri][k1], grid[ri + 1][k1], grid[ri + 1][k]))
    bmesh.ops.remove_doubles(bmp, verts=bmp.verts, dist=1e-6)
    pl = _obj(name + ".plenum", bmp, [mat_plenum(strength=plenum_glow, kelvin=plenum_kelvin)], coll, root)
    # black skirt around the plenum (field edge -> plenum)
    bms = bmesh.new()
    e1 = ellipse_pts(a, b, 0.1, s=0.004)
    lo = [bms.verts.new((px, py, z_edge - location[2] + 0.003)) for px, py, _, _ in e1]
    hi = [bms.verts.new((px, py, z_edge - location[2] + plenum_h + 0.05)) for px, py, _, _ in e1]
    for k in range(len(e1)):
        k1 = (k + 1) % len(e1)
        bms.faces.new((lo[k], lo[k1], hi[k1], hi[k]))
    _obj(name + ".plenum_skirt", bms, [_simple("m1_plenum_black", (0.01, 0.01, 0.01), 0.9)], coll, root)

    # ---------- fixtures ----------
    if fix:
        _build_fixtures(fix, lambda x, y: zf(x, y) - location[2], coll, root, name, rng)

    # ---------- rim: lip + flat soffit + shadow gap ----------
    zl_top = z_edge - location[2] + lip_over
    zs = z_soffit
    r_ = 0.012
    prof = [  # (s, z, material) ; material 0 drywall, 1 black gap
        (lip_s + lip_t, z_edge - location[2] + 0.14, 0),      # back of the cove pocket (closes it to the plenum)
        (lip_s + lip_t, zl_top, 0), (lip_s, zl_top, 0), (lip_s, zs + r_, 0),
        (lip_s + r_ * (1 - math.cos(math.pi / 4)), zs + r_ * (1 - math.sin(math.pi / 4)), 0), (lip_s + r_, zs, 0),
        (gap_s, zs, 1), (gap_s, zs + gap_d, 1), (gap_s + gap_w, zs + gap_d, 1), (gap_s + gap_w, zs, 0),
        (s_outer, zs, 0)]
    bmr = bmesh.new()
    epts = ellipse_pts(a, b, 0.03)
    rows = []
    for (s, z, _) in prof:
        rows.append([bmr.verts.new((px + nx * s, py + ny * s, z)) for px, py, nx, ny in epts])
    ne = len(epts)
    for pi in range(len(prof) - 1):
        mi = prof[pi][2]
        for k in range(ne):
            k1 = (k + 1) % ne
            f = bmr.faces.new((rows[pi][k], rows[pi][k1], rows[pi + 1][k1], rows[pi + 1][k]))
            f.material_index = mi
            f.smooth = 3 <= pi <= 4
    rim = _obj(name + ".rim", bmr, [_lib("drywall_white", (0.9, 0.9, 0.88)), _simple("m1_shadow_gap", (0.01, 0.01, 0.01), 0.8)], coll, root)

    # ---------- cove ----------
    cove_s = lip_s + lip_t * 0.5           # the tape lies on the lip top, below the field edge, aimed up/inward
    cove_z = zl_top + 0.004
    cov = []
    if L is not None and cove_lm_per_m > 0:
        path = [(px + nx * cove_s, py + ny * cove_s, cove_z) for px, py, nx, ny in ellipse_pts(a, b, 0.3)]
        cc = bpy.data.collections.new(name + ".cove")
        coll.children.link(cc)
        cov = L.led_cove(path, lumens_per_m=cove_lm_per_m, kelvin=cove_kelvin, tilt_deg=cove_tilt_deg,
                         seg_len=0.35, width=0.012, closed=True, name=name + ".cove", collection=cc, spread_deg=120.0)
        if cov:
            croot = cov[0].parent
            croot.parent = root
    if cove_tape:
        bmt = bmesh.new()
        e2 = ellipse_pts(a, b, 0.05)
        A_ = [bmt.verts.new((px + nx * (cove_s - 0.004), py + ny * (cove_s - 0.004), cove_z + 0.002)) for px, py, nx, ny in e2]
        B_ = [bmt.verts.new((px + nx * (cove_s + 0.004), py + ny * (cove_s + 0.004), cove_z - 0.004)) for px, py, nx, ny in e2]
        for k in range(len(e2)):
            k1 = (k + 1) % len(e2)
            bmt.faces.new((A_[k], A_[k1], B_[k1], B_[k]))
        tape = _obj(name + ".cove_tape", bmt, [mat_led_tape(kelvin=cove_kelvin)], coll, root)
        tape.visible_shadow = False

    # ---------- drum ----------
    canopy_pos = []
    if drum:
        dx, dy, da, db = drum
        zf_d = zf(dx, dy) - location[2]
        z_top = zf_d - drum_reveal
        z_bot = zf_d - drum_depth - drum_reveal + 0.07
        bmd = bmesh.new()
        e3 = [(dx + da * math.cos(2 * math.pi * k / 160), dy + db * math.sin(2 * math.pi * k / 160)) for k in range(160)]
        rr = 0.02
        dprof = [(0.0, z_top), (0.0, z_bot + rr), (-rr * (1 - math.cos(math.pi / 4)), z_bot + rr * (1 - math.sin(math.pi / 4))), (-rr, z_bot)]
        rowsd = []
        for (s, z) in dprof:
            row = []
            for k, (px, py) in enumerate(e3):
                t = 2 * math.pi * k / 160
                nx, ny = db * math.cos(t), da * math.sin(t)
                Ln = math.hypot(nx, ny)
                row.append(bmd.verts.new((px + nx / Ln * s, py + ny / Ln * s, z)))
            rowsd.append(row)
        for pi in range(len(dprof) - 1):
            for k in range(160):
                k1 = (k + 1) % 160
                f = bmd.faces.new((rowsd[pi][k1], rowsd[pi][k], rowsd[pi + 1][k], rowsd[pi + 1][k1]))
                f.smooth = pi > 0
        bmd.faces.new(rowsd[-1][::-1])        # bottom face
        bmd.faces.new(rowsd[0])               # top cap (hidden)
        drum_ob = _obj(name + ".drum", bmd, [_lib("drywall_white", (0.9, 0.9, 0.88))], coll, root)
        # canopies under the drum (chandelier hang points, M24)
        bmc = bmesh.new()
        for k in range(canopies):
            t = 2 * math.pi * k / max(1, canopies) + 0.5
            px = dx + (0.18 * math.cos(t) if canopies > 1 else 0.0)
            py = dy + (0.18 * math.sin(t) if canopies > 1 else 0.0)
            _cyl(bmc, (px, py, z_bot - 0.012), 0.055, 0.024, 32)
            canopy_pos.append((px, py, z_bot - 0.024))
        _obj(name + ".drum_canopies", bmc, [_lib("metal_chrome", (0.9, 0.9, 0.9))], coll, root)
        if L is not None and drum_lm_per_m > 0:
            pathd = [(dx + (da - 0.03) * math.cos(2 * math.pi * k / 40), dy + (db - 0.03) * math.sin(2 * math.pi * k / 40), z_top + 0.005) for k in range(40)]
            pathd = pathd[::-1]           # CW so 'left' points outward: the up-light washes the field around the drum
            cc = bpy.data.collections.new(name + ".drum_cove")
            coll.children.link(cc)
            dl = L.led_cove(pathd, lumens_per_m=drum_lm_per_m, kelvin=cove_kelvin, tilt_deg=55.0, seg_len=0.3,
                            width=0.012, closed=True, name=name + ".drum_cove", collection=cc, spread_deg=120.0)
            if dl:
                dl[0].parent.parent = root

    root["m1_kind"] = "star_oval"
    root["m1_holes"] = len(holes)
    root["m1_mirrors"] = n_mirror
    root["m1_open_holes"] = open_holes
    root["m1_panels"] = n_panels
    root["m1_a"], root["m1_b"] = a, b
    root["m1_z_edge"] = z_edge
    root["m1_z_soffit"] = z_soffit
    root["m1_s_outer"] = s_outer
    root["m1_canopies"] = [c for p in canopy_pos for c in p]
    root["m1_fixtures"] = len(fix)
    return root


# ======================================================================================================
# the soffit plane between and around the ovals
# ======================================================================================================
def soffit_plane(outline, z, cutouts=(), collection=None, name="m1_soffit_plane", thickness=0.0):
    """Flat white ceiling at height z over polygon `outline` [(x, y)] (world), with elliptical openings.
    cutouts: [(cx, cy, rot_z, a, b, s)] = an oval of semi-axes a, b at (cx, cy) rotated rot_z, opened up to its
    outward offset s (pass the oval's s_outer so the plane meets its rim).  Root objects from star_oval can be
    passed instead of tuples."""
    coll = collection or bpy.context.collection
    pts = [Vector(p) for p in outline]
    faces = [list(range(len(pts)))]
    for c in cutouts:
        if isinstance(c, bpy.types.Object):
            c = (c.location.x, c.location.y, c.rotation_euler.z, c["m1_a"], c["m1_b"], c["m1_s_outer"])
        cx, cy, rz, a, b, s = c
        cr, sr = math.cos(rz), math.sin(rz)
        ring = []
        for px, py, nx, ny in ellipse_pts(a, b, 0.05, s=s - 0.001):
            ring.append(Vector((cx + px * cr - py * sr, cy + px * sr + py * cr)))
        i0 = len(pts)
        pts += ring
        faces.append(list(range(i0, i0 + len(ring))))
    vs, _, fs, _, _, _ = delaunay_2d_cdt(pts, [], faces, 2, 1e-7)
    bm = bmesh.new()
    vv = [bm.verts.new((p.x, p.y, z)) for p in vs]
    for f in fs:
        try:
            bm.faces.new([vv[i] for i in f][::-1])
        except ValueError:
            pass
    ob = _obj(name, bm, [_lib("drywall_white", (0.9, 0.9, 0.88))], coll)
    return ob


# ======================================================================================================
# the main room's two ovals at the provisional layout (README.md); M0's plan.json can override every number
# ======================================================================================================
BIG = dict(location=(1.0, 6.6, 0.0), rotation_z=0.0, a=7.4, b=4.7, s_outer=0.85, gap_s=0.5, z_field=3.62, z_soffit=3.20, panel_angle=math.radians(18))
SMALL = dict(location=(-3.0, 14.7, 0.0), rotation_z=0.0, a=4.0, b=2.2, s_outer=0.85, gap_s=0.5, z_field=3.55, z_soffit=3.20,
             panel_angle=math.radians(-12), drum=(-0.9, -0.2, 1.05, 0.62), edge_w=0.7, edge_drop=0.16)


def build_main_ovals(collection=None, seed=11, big=None, small=None, outline=None, soffit=True):
    """Both star ovals + the soffit plane around them. Returns (big_root, small_root, soffit_plane_or_None)."""
    coll = collection or bpy.context.collection
    bk = dict(BIG); bk.update(big or {})
    sk = dict(SMALL); sk.update(small or {})
    r1 = star_oval(collection=coll, seed=seed, name="star_oval_main", **bk)
    r2 = star_oval(collection=coll, seed=seed + 101, name="star_oval_2nd", **sk)
    sp = None
    if soffit:
        outline = outline or [(-9.5, 0.2), (10.0, 0.2), (10.0, 17.6), (-9.5, 17.6)]
        sp = soffit_plane(outline, bk["z_soffit"], [r1, r2], coll)
    return r1, r2, sp
