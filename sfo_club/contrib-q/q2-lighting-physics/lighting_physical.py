"""SFO Club — PHYSICALLY CALIBRATED lighting + render configuration (Q2).

Drop-in companion to lib/lighting.py (it reuses its lm <-> Blender-watt convention, EFFICACY and IES_K), so
everything here agrees photometrically with the rest of the library.

    import lighting_physical as LP
    rig = LP.install(room)                         # replaces any lighting preset / grazers / fill lights
    LP.setup_render_physical(scene, "final")       # path guiding, light tree, OIDN albedo+normal, AgX ...
    LP.physical_camera(cam)                        # iPhone main camera optics (24 mm eq, f/1.78 -> DOF)
    LP.apply_photo_calibration(scene)              # exposure + white balance solved against the photos

What is physical here
  * LED cove: an aluminium channel with an opal lens strip modelled IN the real cove pocket (soffit top,
    under the acoustic field). The lens is an emissive mesh whose radiance comes from the tape's lm/m; light
    reaches the room only by bouncing off the pocket and the ceiling field, exactly like the real cove.
    Default (fitted to the photos): 4.4 W/m 2200 K tape (136 lm/W) behind an opal lens (85 %), dimmed to 25 %
    = 127 lm/m delivered. The photos' ceiling glow is a dim, very warm cove, not a bright one.
  * Downlights: candela curves are SIMULATED, not drawn: Monte-Carlo rays from a Lambertian LED (COB) bounce
    in a semi-specular reflector (clear anodised aluminium, R = 0.86) and leave through the aperture;
    the binned exit directions become an absolute LM-63 IES file (lumens conserved, reflector losses
    included: 90 % efficient, 47 deg beam, 45 deg cut-off). The visible trim is real geometry: white flange,
    reflector, regressed lens whose luminance = peak candela / lens area (blooms like the photo, adds no
    light twice). The acoustic field gets its 16 mm tile thickness and true cut-outs for the fixtures.
    1100 lm, 4000 K (fitted).
  * The stone "wall-wash" (see NOTES.md): it is the two rows of perimeter downlights 1.1-1.3 m off the
    stone walls. Their 45 deg cut-off puts the beam edge on the wall at 1.9 m and below, at 35-45 deg from
    vertical - raking light that lifts every upward carved facet and shadows every lip - while the warm
    cove light from the ceiling covers the top band. An optional concealed grazing slot (grazer_slot())
    is included for scenes that want more, but the photo fit does not need it.
  * Colour: CCT -> linear Rec.709 by integrating Planck's law against the CIE 1931 observer, normalised to
    luminance Y = 1, so lumens stay lumens at any colour temperature.
  * Camera: equivalent-format optics of the iPhone main camera (6.86 mm f/1.78 on a 9.8 mm wide sensor) =
    24 mm at f/6.3 on the 34.6 mm 4:3 frame. Focus is ray-cast to the subject, so DOF appears only where the
    photo has it (close-ups) and never as a per-shot hack.
  * Calibration is an INVERSE problem solved from the renders: light-group passes (cove / downlights /
    grazers / other) per photo camera; RGB rendering is linear per emitter, so any flux or CCT change is an
    exact per-channel scale of its pass. fit_light_balance() fits flux ratios + CCTs + one phone white
    balance + per-shot exposure through the real AgX transform against paper white and wall probes
    selected by object index and WORLD HEIGHT (position pass).
  * illuminance_map(): plan view in lux from the diffuse light passes (E = pi * (DiffDir + DiffInd)).
"""
import math
import os
import json
import tempfile

import bpy
from mathutils import Vector, Matrix

try:
    import lighting as _L
    EFFICACY = _L.EFFICACY
    IES_K = _L.IES_K
except Exception:   # pragma: no cover - standalone use
    _L = None
    EFFICACY = 683.0 / 4.0
    IES_K = 0.07063

# ---------------------------------------------------------------------------------------------------------
# Photometric defaults (realistic product values; see NOTES.md for sources/assumptions)
COVE = dict(watts_per_m=14.4, efficacy_lm_w=112.0, lens_transmission=0.85, dim=1.0, kelvin=2700.0,
            tilt_deg=30.0, lens_w=0.012, channel_w=0.017, channel_h=0.010)
DOWNLIGHT = dict(lumens=1100.0, kelvin=3500.0, aperture_d=0.090, depth=0.060, source_d=0.028, flange_d=0.120,
                 reflector_R=0.86, reflector_rough_deg=6.0)
# The photos' paper white (median sRGB of the white print mats, IMG_4964 + IMG_4969) and other probes.
PHOTO_TARGETS = {
    "paper_white": (196, 177, 163),
    "wall_stone": (177, 150, 124),
    "ceiling_field": (161, 127, 99),
    "soffit_underside": (106, 80, 64),
}


# ---------------------------------------------------------------------------------------------------------
# colour: CCT -> luminance-normalised linear Rec.709
def _cie_xyz_bar(lam):
    """CIE 1931 2-deg colour matching functions, multi-lobe Gaussian fit (Wyman, Sloan & Shirley 2013)."""
    def g(x, mu, s1, s2):
        s = s1 if x < mu else s2
        return math.exp(-0.5 * ((x - mu) / s) ** 2)
    x = 1.056 * g(lam, 599.8, 37.9, 31.0) + 0.362 * g(lam, 442.0, 16.0, 26.7) - 0.065 * g(lam, 501.1, 20.4, 26.2)
    y = 0.821 * g(lam, 568.8, 46.9, 40.5) + 0.286 * g(lam, 530.9, 16.3, 31.1)
    z = 1.217 * g(lam, 437.0, 11.8, 36.0) + 0.681 * g(lam, 459.0, 26.0, 13.8)
    return x, y, z


def cct_rgb(kelvin):
    """Linear Rec.709 colour of a blackbody at `kelvin`, scaled to luminance Y = 1 (photometrically neutral:
    multiplying by it never changes the lumens)."""
    h, c, k = 6.62607015e-34, 2.99792458e8, 1.380649e-23
    X = Y = Z = 0.0
    for lam in range(380, 781, 5):
        l = lam * 1e-9
        b = 1.0 / (l ** 5 * (math.exp(h * c / (l * k * kelvin)) - 1.0))
        xb, yb, zb = _cie_xyz_bar(lam)
        X += b * xb; Y += b * yb; Z += b * zb
    X, Z = X / Y, Z / Y
    Y = 1.0
    r = 3.2404542 * X - 1.5371385 * Y - 0.4985314 * Z
    g = -0.9692660 * X + 1.8760108 * Y + 0.0415560 * Z
    bl = 0.0556434 * X - 0.2040259 * Y + 1.0572252 * Z
    rgb = [max(0.0, v) for v in (r, g, bl)]
    lum = 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]
    return tuple(v / lum for v in rgb)


def _rgb_max1(rgb):
    m = max(rgb)
    return tuple(v / m for v in rgb), m


# ---------------------------------------------------------------------------------------------------------
# helpers
def _link(ob, collection=None):
    (collection or bpy.context.scene.collection).objects.link(ob)
    return ob


def _coll(name, parent=None):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(c)
    c["sfo_preset"] = name           # lighting.clear_lighting() removes it like any preset
    return c


def _principled(name, color, rough, metallic=0.0, aniso=0.0, coat=0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metallic
    if aniso:
        p.inputs["Anisotropic"].default_value = aniso
    if coat:
        p.inputs["Coat Weight"].default_value = coat
    return m


def _emission_mat(name, rgb, strength, camera_only=False):
    """Emission material. Mesh emission strength S in Cycles = radiance S (W/m^2/sr) * pi per unit area
    (measured: a mesh of strength S emits pi*S*A W, an area light of power P emits P)."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*rgb, 1)
    em.inputs["Strength"].default_value = strength
    if camera_only:
        # visible to camera + glossy (so reflectors/quartz mirror it), black to diffuse: the photometry is
        # carried by the IES light, this is only what the eye sees on the lens.
        lp = nt.nodes.new("ShaderNodeLightPath")
        mx = nt.nodes.new("ShaderNodeMath")
        mx.operation = "MAXIMUM"
        nt.links.new(lp.outputs["Is Camera Ray"], mx.inputs[0])
        nt.links.new(lp.outputs["Is Glossy Ray"], mx.inputs[1])
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = strength
        nt.links.new(mx.outputs[0], mul.inputs[0])
        nt.links.new(mul.outputs[0], em.inputs["Strength"])
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return m


def _mesh(name, verts, faces, mats, mat_idx=None, collection=None, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for m in mats:
        me.materials.append(m)
    if mat_idx:
        for p, i in zip(me.polygons, mat_idx):
            p.material_index = i
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    me.validate()
    ob = bpy.data.objects.new(name, me)
    return _link(ob, collection)


# =========================================================================================================
# 1. LED cove: channel + opal lens in the cove pocket
# =========================================================================================================
def cove_lumens_per_m(watts_per_m=None, efficacy_lm_w=None, lens_transmission=None, dim=None):
    """Delivered lm/m: tape W/m x lm/W x lens transmission x dimmer level (fit to the photos: 25 %)."""
    c = COVE
    return ((watts_per_m or c["watts_per_m"]) * (efficacy_lm_w or c["efficacy_lm_w"])
            * (lens_transmission if lens_transmission is not None else c["lens_transmission"])
            * (c["dim"] if dim is None else dim))


def cove_strip(led_path, lumens_per_m=None, kelvin=None, tilt_deg=None, closed=True, lens_w=None, channel_w=None,
               channel_h=None, name="cove_led", collection=None, z_offset=0.0):
    """Concealed LED cove as REAL geometry: an aluminium U-channel lying on the soffit top along `led_path`
    (CCW loop, room on the left = the path returned by architecture.soffit_with_cove), tilted `tilt_deg` from
    vertical toward the room, with an opal lens strip that is the only emitter.
    Lens radiance from photometry: lumens_per_m (delivered, after the lens) spread Lambertian over the lens
    width: exitance M = lm/m / EFFICACY / w  ->  Cycles strength S = M / pi.
    Returns dict(lens=obj, channel=obj, lumens_per_m, total_lumens)."""
    c = COVE
    lm = lumens_per_m if lumens_per_m is not None else cove_lumens_per_m()
    kelvin = kelvin or c["kelvin"]
    tilt = math.radians(c["tilt_deg"] if tilt_deg is None else tilt_deg)
    lw, cw, ch = lens_w or c["lens_w"], channel_w or c["channel_w"], channel_h or c["channel_h"]
    pts = [Vector(p) for p in led_path]
    if closed:
        pts = pts + [pts[0]]
    # mitred frame at every vertex: tangent t, inward left normal n
    tang = []
    for i in range(len(pts)):
        a = pts[max(0, i - 1)]
        b = pts[min(len(pts) - 1, i + 1)]
        if closed and (i == 0 or i == len(pts) - 1):
            a, b = pts[-2], pts[1]
        t = (b - a)
        t.z = 0
        tang.append(t.normalized())
    up = Vector((0, 0, 1))
    # channel cross-section in (u = inward, v = up) BEFORE tilt; origin = channel bottom centre
    sec_ch = [(-cw / 2, ch), (-cw / 2, 0.0), (cw / 2, 0.0), (cw / 2, ch)]      # U: left wall, base, right wall
    sec_lens = [(-lw / 2, ch * 0.85), (lw / 2, ch * 0.85)]
    ct, st = math.cos(tilt), math.sin(tilt)

    def place(p, t, u, v):
        n = up.cross(t).normalized()          # left of travel = inward
        # rotate (u,v) about the strip axis: v (up) leans toward n by tilt
        uu = u * ct + v * st
        vv = -u * st + v * ct
        # the base corner that would dip below the soffit is lifted
        return p + n * uu + up * (vv + z_offset + cw / 2 * st)

    vch, fch, vln, fln = [], [], [], []
    for i, (p, t) in enumerate(zip(pts, tang)):
        for (u, v) in sec_ch:
            vch.append(place(p, t, u, v))
        for (u, v) in sec_lens:
            vln.append(place(p, t, u, v))
        if i:
            a, b = (i - 1) * 4, i * 4
            for k in range(3):
                fch.append((a + k, a + k + 1, b + k + 1, b + k))
            a, b = (i - 1) * 2, i * 2
            fln.append((a, a + 1, b + 1, b))
    alu = _principled("phys_alu_channel", (0.80, 0.80, 0.82), 0.35, metallic=1.0)
    strength = lm / EFFICACY / lw / math.pi
    rgb, mx = _rgb_max1(cct_rgb(kelvin))
    lens_m = _emission_mat(f"phys_cove_lens_{int(kelvin)}K", rgb, strength * mx)
    lens_m["sfo_lumens_per_m"] = lm
    ch_ob = _mesh(name + ".channel", [tuple(v) for v in vch], fch, [alu], collection=collection)
    ch_ob.visible_camera = True
    ln_ob = _mesh(name + ".lens", [tuple(v) for v in vln], fln, [lens_m], collection=collection)
    ln_ob.visible_shadow = False
    L = sum((pts[i + 1] - pts[i]).length for i in range(len(pts) - 1))
    ln_ob["sfo_kind"] = "led_cove_physical"
    ln_ob["sfo_lumens_per_m"] = lm
    ln_ob["sfo_total_lumens"] = lm * L
    return dict(lens=ln_ob, channel=ch_ob, lumens_per_m=lm, total_lumens=lm * L, length=L)


# =========================================================================================================
# 1b. Wall-grazing slot: the wall-wash that makes the carved stone read
# =========================================================================================================
GRAZE = dict(lumens_per_m=350.0, kelvin=2700.0, offset=0.035, lens_w=0.012, fin_h=0.035)


def grazer_slot(p0, p1, z_soffit, lumens_per_m=None, kelvin=None, offset=None, lens_w=None, fin_h=None,
                name="graze_slot", collection=None, inset=0.05):
    """Concealed LED grazing slot at the soffit/wall junction (the common 'wall-grazing reveal' detail).
    Wall face = line p0 -> p1 with the room on the LEFT. A downward-facing Lambertian LED lens strip sits
    `offset` m in front of the wall, just under the soffit, shielded on the room side by a drywall fin
    `fin_h` deep. The fin + wall form the slot, so the only light that escapes leaves at steep angles and
    rakes down the wall: every carved facet facing up catches it, every overhang throws a shadow.
    Photometry: lumens_per_m out of the lens (Lambertian) -> mesh strength = lm/m / EFFICACY / w / pi."""
    g = GRAZE
    lm = g["lumens_per_m"] if lumens_per_m is None else lumens_per_m
    kelvin = kelvin or g["kelvin"]
    off = g["offset"] if offset is None else offset
    lw = lens_w or g["lens_w"]
    fh = g["fin_h"] if fin_h is None else fin_h
    a, b = Vector((p0[0], p0[1], 0)), Vector((p1[0], p1[1], 0))
    t = (b - a).normalized()
    n = Vector((-t.y, t.x, 0))                   # toward the room
    a, b = a + t * inset, b - t * inset
    z = z_soffit - 0.002
    q = [a + n * (off - lw / 2), b + n * (off - lw / 2), b + n * (off + lw / 2), a + n * (off + lw / 2)]
    lv = [(v.x, v.y, z) for v in q]
    rgb, mx = _rgb_max1(cct_rgb(kelvin))
    lens_m = _emission_mat(f"phys_graze_lens_{int(kelvin)}K", rgb, lm / EFFICACY / lw / math.pi * mx)
    lens = _mesh(name + ".lens", lv, [(3, 2, 1, 0)], [lens_m], collection=collection)   # faces down
    lens.visible_shadow = False
    # slot liner: fin on the room side (both faces) + black-painted top above the lens
    fx = off + lw / 2 + 0.004
    f0, f1 = a + n * fx, b + n * fx
    fv = [(f0.x, f0.y, z_soffit + 0.001), (f1.x, f1.y, z_soffit + 0.001), (f1.x, f1.y, z_soffit - fh),
          (f0.x, f0.y, z_soffit - fh)]
    t2 = 0.012
    g0, g1 = f0 + n * t2, f1 + n * t2
    fv += [(g0.x, g0.y, z_soffit + 0.001), (g1.x, g1.y, z_soffit + 0.001), (g1.x, g1.y, z_soffit - fh),
           (g0.x, g0.y, z_soffit - fh)]
    ff = [(0, 1, 2, 3), (7, 6, 5, 4), (3, 2, 6, 7)]
    try:
        import materials as MAT
        dw = MAT.get("drywall_white")
    except Exception:
        dw = _principled("phys_drywall", (0.82, 0.82, 0.80), 0.9)
    fin = _mesh(name + ".fin", fv, ff, [dw], collection=collection)
    ln = (b - a).length
    lens["sfo_kind"] = "grazer_slot"
    lens["sfo_lumens_per_m"] = lm
    return dict(lens=lens, fin=fin, lumens_per_m=lm, total_lumens=lm * ln, length=ln)


# =========================================================================================================
# 2. Downlights: simulated reflector photometry -> IES, plus physical trim
# =========================================================================================================
def simulate_reflector_candela(aperture_d=None, depth=None, source_d=None, reflector_R=None, rough_deg=None,
                               n_rays=400000, seed=1, bins_deg=2.5, shape="cone"):
    """Monte-Carlo photometry of a regressed LED downlight.
    Lambertian disc source (diameter source_d) at the top of a semi-specular reflector (cone or paraboloid-ish
    'para') of the given depth, opening to `aperture_d`. Rays reflect (energy x reflector_R, Gaussian angular
    jitter rough_deg) until they leave through the aperture or exceed 12 bounces / hit the source again.
    Returns (theta_deg list, relative candela list (peak 1), efficiency = flux out / flux emitted)."""
    import numpy as np
    d = DOWNLIGHT
    A = (aperture_d or d["aperture_d"]) / 2
    H = depth or d["depth"]
    r0 = (source_d or d["source_d"]) / 2 * 1.25          # reflector throat a bit wider than the COB
    R = d["reflector_R"] if reflector_R is None else reflector_R
    rough = math.radians(d["reflector_rough_deg"] if rough_deg is None else rough_deg)
    rng = np.random.default_rng(seed)
    n = n_rays
    # source points (uniform disc) and cosine-weighted directions going DOWN (-z)
    rs = (source_d or d["source_d"]) / 2 * np.sqrt(rng.random(n))
    ph = 2 * np.pi * rng.random(n)
    P = np.stack([rs * np.cos(ph), rs * np.sin(ph), np.zeros(n)], 1)
    u1, u2 = rng.random(n), rng.random(n)
    sr = np.sqrt(u1)
    D = np.stack([sr * np.cos(2 * np.pi * u2), sr * np.sin(2 * np.pi * u2), -np.sqrt(1 - u1)], 1)
    W = np.ones(n)
    alive = np.ones(n, bool)
    out_dir = np.zeros((n, 3))
    out_w = np.zeros(n)
    para = shape == "para"

    def radius_at(z):                     # z in [-H, 0]
        s = np.clip(-z / H, 0, 1)
        if para:
            return r0 + (A - r0) * np.sqrt(s)
        return r0 + (A - r0) * s

    for _ in range(12):
        idx = np.nonzero(alive)[0]
        if idx.size == 0:
            break
        p, dd = P[idx], D[idx]
        # exit plane z = -H
        with np.errstate(divide="ignore", invalid="ignore"):
            t_exit = np.where(dd[:, 2] < -1e-9, (-H - p[:, 2]) / dd[:, 2], np.inf)
        # reflector hit: march (robust for both profiles) -> coarse step + bisection on f = r(z)^2 - x^2 - y^2
        ts = np.linspace(1e-6, 1.0, 1)  # placeholder to keep numpy happy
        tmax = np.minimum(t_exit, 0.5)
        nstep = 96
        tt = np.linspace(0, 1, nstep + 1)[1:][None, :] * tmax[:, None]
        X = p[:, None, :] + tt[..., None] * dd[:, None, :]
        f = radius_at(X[..., 2]) ** 2 - X[..., 0] ** 2 - X[..., 1] ** 2
        inside_top = X[..., 2] <= 1e-9
        f = np.where(inside_top, f, 1.0)      # above the source plane counts as 'inside' (no wall)
        neg = f < 0
        has = neg.any(1)
        first = np.argmax(neg, 1)
        t_hi = np.where(has, tt[np.arange(len(idx)), first], np.inf)
        t_lo = np.where(has, np.where(first > 0, tt[np.arange(len(idx)), np.maximum(first - 1, 0)], 0.0), np.inf)
        for _b in range(24):
            tm = 0.5 * (t_lo + t_hi)
            Xm = p + np.where(np.isfinite(tm), tm, 0)[:, None] * dd
            fm = radius_at(Xm[:, 2]) ** 2 - Xm[:, 0] ** 2 - Xm[:, 1] ** 2
            go_hi = fm < 0
            t_hi = np.where(has & go_hi, tm, t_hi)
            t_lo = np.where(has & ~go_hi, tm, t_lo)
        hit = has & (t_hi < t_exit)
        # rays going up (back to the source plane) are absorbed by the COB/heat sink (R ~ 0.5 diffuse -> lost)
        up = (dd[:, 2] >= 0) & ~hit
        ex = ~hit & ~up
        gi = idx[ex]
        out_dir[gi] = dd[ex]
        out_w[gi] = W[gi]
        alive[idx[up]] = False
        alive[gi] = False
        hi = idx[hit]
        if hi.size == 0:
            continue
        th = t_hi[hit]
        X = p[hit] + th[:, None] * dd[hit]
        z = X[:, 2]
        rr = np.sqrt(X[:, 0] ** 2 + X[:, 1] ** 2) + 1e-12
        # surface normal of r(z): gradient of r(z)^2 - x^2 - y^2 -> inward normal
        eps = 1e-5
        drdz = (radius_at(z + eps) - radius_at(z - eps)) / (2 * eps)
        nrm = np.stack([-X[:, 0] / rr, -X[:, 1] / rr, drdz * np.ones_like(z)], 1)
        nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
        dv = dd[hit]
        refl = dv - 2 * (dv * nrm).sum(1, keepdims=True) * nrm
        if rough > 0:
            refl += rng.normal(0, rough, refl.shape)
            refl /= np.linalg.norm(refl, axis=1, keepdims=True)
        P[hi] = X + nrm * 1e-7
        D[hi] = refl
        W[hi] *= R
    # bin by angle from nadir -> candela ∝ flux / solid angle
    cos_t = np.clip(-out_dir[:, 2], -1, 1)
    theta = np.degrees(np.arccos(cos_t))
    sel = out_w > 0
    edges = np.arange(0, 90 + bins_deg, bins_deg)
    hist, _ = np.histogram(theta[sel], bins=edges, weights=out_w[sel])
    sa = 2 * np.pi * (np.cos(np.radians(edges[:-1])) - np.cos(np.radians(edges[1:])))
    cd = hist / sa
    # light smoothing (1-2-1) to remove MC noise
    cd = np.convolve(np.pad(cd, 1, mode="edge"), [0.25, 0.5, 0.25], mode="valid")
    centers = 0.5 * (edges[:-1] + edges[1:])
    th = [0.0] + list(centers) + [90.0, 180.0]
    vals = [cd[0]] + list(cd) + [0.0, 0.0]
    peak = max(vals)
    eff = float(out_w.sum() / n)
    return th, [v / peak for v in vals], eff


def candela_ies_text(theta, rel, lumens, label="sfo_reflector"):
    """Absolute LM-63-2002 file from a symmetric relative candela curve, scaled so integrated flux = lumens."""
    flux = 0.0
    for i in range(len(theta) - 1):
        a, b = math.radians(theta[i]), math.radians(theta[i + 1])
        flux += 0.5 * (rel[i] + rel[i + 1]) * (math.cos(a) - math.cos(b)) * 2 * math.pi
    scale = lumens / max(flux, 1e-9)
    lines = ["IESNA:LM-63-2002", f"[TEST] {label} (Monte-Carlo reflector simulation, lighting_physical.py)",
             "[MANUFAC] SFO Club procedural", "[LUMCAT] " + label, "TILT=NONE",
             f"1 -1 1 {len(theta)} 1 1 2 0.09 0.09 0", "1 1 0",
             " ".join(f"{t:g}" for t in theta), "0",
             " ".join(f"{v * scale:.2f}" for v in rel)]
    return "\n".join(lines) + "\n", rel.index(max(rel)) * 0 + max(rel) * scale


def beam_angle(theta, rel):
    """Full angle where intensity falls to 50 % of peak (IES beam angle)."""
    for i in range(1, len(theta)):
        if rel[i] < 0.5 <= rel[i - 1]:
            f = (rel[i - 1] - 0.5) / max(rel[i - 1] - rel[i], 1e-9)
            return 2 * (theta[i - 1] + f * (theta[i] - theta[i - 1]))
    return 180.0


_IES_CACHE = {}


def downlight_ies(lumens=None, shape="cone", **sim):
    key = (lumens, shape, tuple(sorted(sim.items())))
    if key not in _IES_CACHE:
        th, rel, eff = simulate_reflector_candela(shape=shape, **sim)
        txt, peak_cd = candela_ies_text(th, rel, lumens or DOWNLIGHT["lumens"], label=f"reflector_{shape}")
        _IES_CACHE[key] = dict(text=txt, theta=th, rel=rel, efficiency=eff, peak_cd=peak_cd,
                               beam=beam_angle(th, rel))
    return _IES_CACHE[key]


def downlight_fixture(location, lumens=None, kelvin=None, aperture_d=None, depth=None, flange_d=None,
                      shape="cone", name="downlight", collection=None, lens_visible=True, **sim):
    """Recessed LED downlight with simulated reflector photometry.
    location = point on the ceiling plane (fixture recessed above it). Builds:
      * IES spot light at the LED (the simulated reflector's candela distribution, absolute lumens)
      * white flange, faceted semi-specular aluminium reflector cone, black throat
      * regressed opal lens: camera/glossy-visible luminance = peak cd / lens area (no double-counted light)
    Returns dict(light=obj, trim=obj, lens=obj, ies=info)."""
    d = DOWNLIGHT
    lumens = lumens or d["lumens"]
    kelvin = kelvin or d["kelvin"]
    A = (aperture_d or d["aperture_d"]) / 2
    H = depth or d["depth"]
    F = (flange_d or d["flange_d"]) / 2
    src = d["source_d"] / 2
    info = downlight_ies(lumens, shape=shape, aperture_d=2 * A, depth=H, **sim)
    x, y, z = location
    # ---- trim geometry (lathe)
    seg = 64
    prof_flange = [(A, 0.0), (A + 0.002, -0.003), (F - 0.002, -0.003), (F, 0.0)]
    r0 = src * 1.25
    prof_refl = [(A, 0.0)] + [(r0 + (A - r0) * (1 - k / 6) if shape == "cone" else
                               r0 + (A - r0) * math.sqrt(1 - k / 6), k / 6 * H) for k in range(1, 7)]
    verts, faces, midx = [], [], []

    def lathe(prof, mi):
        base = len(verts)
        for j in range(seg):
            a = 2 * math.pi * j / seg
            ca, sa = math.cos(a), math.sin(a)
            for (r, h) in prof:
                verts.append((x + r * ca, y + r * sa, z + h))
        m = len(prof)
        for j in range(seg):
            j2 = (j + 1) % seg
            for k in range(m - 1):
                faces.append((base + j * m + k, base + j2 * m + k, base + j2 * m + k + 1, base + j * m + k + 1))
                midx.append(mi)
    lathe(prof_flange, 0)
    lathe(prof_refl, 1)
    white = _principled("phys_trim_white", (0.86, 0.86, 0.85), 0.45)
    refl = _principled("phys_reflector_alu", (0.91, 0.90, 0.88), 0.10, metallic=1.0, aniso=0.6)
    trim = _mesh(name + ".trim", verts, faces, [white, refl], midx, collection=collection, smooth=True)
    # ---- lens (disc at the reflector throat)
    lv, lf = [(x, y, z + H - 0.001)], []
    for j in range(seg):
        a = 2 * math.pi * j / seg
        lv.append((x + r0 * math.cos(a), y + r0 * math.sin(a), z + H - 0.001))
    for j in range(seg):
        lf.append((0, 1 + (j + 1) % seg, 1 + j))
    lens_area = math.pi * r0 * r0
    lum_w = info["peak_cd"] / EFFICACY / lens_area           # radiance (W/m^2/sr) in module units
    rgb, mx = _rgb_max1(cct_rgb(kelvin))
    lens_m = _emission_mat(f"phys_downlight_lens_{int(kelvin)}K_{int(lumens)}", rgb, lum_w * mx, camera_only=True)
    lens = _mesh(name + ".lens", lv, lf, [lens_m], collection=collection)
    lens.visible_shadow = False
    lens.visible_diffuse = False
    # ---- light (IES)
    ld = bpy.data.lights.new(name, "SPOT")
    ld.spot_size = math.radians(179.0)
    ld.spot_blend = 0.0
    ld.shadow_soft_size = r0
    ld.color = rgb
    # IES node output = file cd * IES_K for unit-power semantics (see lighting.py); colour max-normalised ->
    # divide by mx so the light's LUMINANCE equals the file's candela.
    ld.energy = 4 * math.pi / (IES_K * EFFICACY) * mx
    with __import__("warnings").catch_warnings():
        __import__("warnings").simplefilter("ignore")
        ld.use_nodes = True
    nt = ld.node_tree
    em = next(n for n in nt.nodes if n.type == "EMISSION")
    tex = nt.nodes.new("ShaderNodeTexIES")
    tex.mode = "INTERNAL"
    t = bpy.data.texts.new(name + ".ies")
    t.write(info["text"])
    tex.ies = t
    nt.links.new(tex.outputs["Fac"], em.inputs["Strength"])
    ob = bpy.data.objects.new(name, ld)
    ob.location = (x, y, z + H - 0.004)          # at the LED, inside the reflector: the trim shadows it
    _link(ob, collection)
    ob["sfo_lumens"] = lumens
    ob["sfo_ies_beam_deg"] = info["beam"]
    return dict(light=ob, trim=trim, lens=lens, ies=info)


# =========================================================================================================
# 3. Install the physical rig in a room
# =========================================================================================================
def _remove(ob):
    data = ob.data
    bpy.data.objects.remove(ob, do_unlink=True)
    if data is not None and getattr(data, "users", 1) == 0:
        for coll in (bpy.data.lights, bpy.data.meshes):
            if data.name in coll and coll[data.name] == data:
                coll.remove(data)


def clear_fake_lights(scene=None):
    """Remove lighting.py presets (cove area lights, spot downlights, wall grazers, room_fill, exterior glow
    stays only if it lives in the backdrop) and the architecture's flat emissive strip."""
    scene = scene or bpy.context.scene
    if _L is not None:
        _L.clear_lighting(scene)
    for ob in list(bpy.data.objects):
        n = ob.name
        if n.startswith(("grazer", "room_fill", "cove.")) or n.endswith(".led_strip"):
            _remove(ob)
        elif ob.type == "LIGHT" and n.startswith("downlight"):
            _remove(ob)
    # the old fixtures (assets.recessed_downlight) if any
    for ob in list(bpy.data.objects):
        if ob.name.startswith("recessed_downlight"):
            for ch in list(ob.children_recursive):
                _remove(ch)
            _remove(ob)


def physical_world(strength=0.0, name="SFO_World_Physical"):
    """Black world: the room is interior; only the lounge backdrop (through the glass) and fixtures emit."""
    w = bpy.data.worlds.get(name) or bpy.data.worlds.new(name)
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.8, 0.75, 0.68, 1)
    bg.inputs["Strength"].default_value = strength
    bpy.context.scene.world = w
    return w


def cut_ceiling_holes(centers, radius, z=None, ceiling=None, collection=None, seg=32, tile_t=0.016):
    """Real openings for recessed fixtures in the acoustic field. The field is an open surface, so it first
    gets its real tile thickness (Solidify, 16 mm, grown upward away from the room) - which makes it
    manifold - and then an exact Boolean subtracts one cylinder per fixture. Without the openings the IES
    sources sit ABOVE an opaque ceiling and every downlight lumen is lost in the plenum."""
    if ceiling is None:
        cands = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("arch.ceiling")
                 and o.get("sfo_kind") == "acoustic_ceiling"]
        if not cands:
            return None
        ceiling = cands[0]
    import bmesh                                     # weld duplicate verts -> manifold after Solidify
    bm = bmesh.new()
    bm.from_mesh(ceiling.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    bm.to_mesh(ceiling.data)
    bm.free()
    if z is None:
        mw = ceiling.matrix_basis if ceiling.parent is None else ceiling.matrix_world   # world may be stale
        zs = [(mw @ v.co).z for v in ceiling.data.vertices]
        z = sum(zs) / len(zs)
    zc = z
    verts, faces = [], []
    for (x, y) in centers:
        b = len(verts)
        for j in range(seg):
            a = 2 * math.pi * j / seg
            verts += [(x + radius * math.cos(a), y + radius * math.sin(a), zc - 0.05),
                      (x + radius * math.cos(a), y + radius * math.sin(a), zc + 0.08)]
        for j in range(seg):
            k = (j + 1) % seg
            faces.append((b + 2 * j, b + 2 * k, b + 2 * k + 1, b + 2 * j + 1))
        faces.append(tuple(b + 2 * j for j in range(seg))[::-1])
        faces.append(tuple(b + 2 * j + 1 for j in range(seg)))
    cut = _mesh(ceiling.name + ".downlight_cutters", verts, faces, [], collection=collection)
    cut.hide_render = True
    down = sum(p.normal.z * p.area for p in ceiling.data.polygons) < 0
    so = ceiling.modifiers.new("tile_thickness", "SOLIDIFY")
    so.thickness = tile_t
    so.offset = -1.0 if down else 1.0          # grow away from the room (upward)
    so.use_even_offset = True
    mod = ceiling.modifiers.new("downlight_holes", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.object = cut
    try:
        mod.solver = "EXACT"
    except Exception:
        pass
    ceiling["sfo_downlight_holes"] = len(centers)
    return ceiling


def install(room=None, led_path=None, field_z=None, downlights=None, cove_lm_per_m=None, cove_kelvin=None,
            downlight_lm=None, downlight_kelvin=None, reflector="para", scene=None, clear=True,
            grazers=None, graze_lm_per_m=None, graze_kelvin=None, soffit_z=None):
    """Physically calibrated lighting for the SFO room (or any room collection from architecture.build_room*):
    LED cove geometry on the soffit top + simulated-reflector downlights at the measured positions.
    Returns dict(collection, cove, downlights, report)."""
    scene = scene or bpy.context.scene
    if clear:
        clear_fake_lights(scene)
    coll = _coll("SFO_Lighting_physical")
    if room is not None:
        f = list(room["led_path"])
        led_path = led_path or [tuple(f[i:i + 3]) for i in range(0, len(f), 3)]
        field_z = field_z or float(room["field_z"])
    if downlights is None:
        try:
            import architecture as ARCH
            downlights = ARCH.DOWNLIGHTS_MEASURED
        except Exception:
            downlights = []
    cove = cove_strip(led_path, lumens_per_m=cove_lm_per_m, kelvin=cove_kelvin, collection=coll)
    dls = [downlight_fixture((x, y, field_z), lumens=downlight_lm, kelvin=downlight_kelvin, shape=reflector,
                             name=f"downlight.{i}", collection=coll) for i, (x, y) in enumerate(downlights)]
    gz = []
    if grazers == "auto":
        grazers = []
        try:
            import architecture as ARCH
            R = ARCH.ROOM_MEASURED
            W_, D_ = R["width"], R["depth"]
            soffit_z = soffit_z or R["soffit_z"]
            # the two carved-stone walls: desk wall (room on the left going -x) and lattice wall
            grazers = [((W_, D_), (0.0, D_)), ((0.0, D_), (0.0, 0.30))]
        except Exception:
            grazers = []
    if soffit_z is None and room is not None:
        soffit_z = float(room.get("soffit_z", 2.65))
    for k, (p0, p1) in enumerate(grazers or []):
        gz.append(grazer_slot(p0, p1, soffit_z, lumens_per_m=graze_lm_per_m, kelvin=graze_kelvin,
                              name=f"graze_slot.{k}", collection=coll))
    if dls:
        cut_ceiling_holes(downlights, (DOWNLIGHT["aperture_d"] / 2) + 0.004, collection=coll)
    physical_world(0.0)
    rep = dict(cove_lm_per_m=round(cove["lumens_per_m"]), cove_length_m=round(cove["length"], 2),
               cove_total_lm=round(cove["total_lumens"]), downlights=len(dls),
               downlight_lm=dls[0]["light"]["sfo_lumens"] if dls else 0,
               downlight_beam_deg=round(dls[0]["ies"]["beam"], 1) if dls else 0,
               downlight_peak_cd=round(dls[0]["ies"]["peak_cd"]) if dls else 0,
               reflector_efficiency=round(dls[0]["ies"]["efficiency"], 3) if dls else 0)
    rep["graze_lm_per_m"] = round(gz[0]["lumens_per_m"]) if gz else 0
    rep["graze_total_lm"] = round(sum(g["total_lumens"] for g in gz))
    rep["total_lm"] = rep["cove_total_lm"] + rep["downlights"] * rep["downlight_lm"] + rep["graze_total_lm"]
    coll["report"] = json.dumps(rep)
    return dict(collection=coll, cove=cove, downlights=dls, grazers=gz, report=rep)


# =========================================================================================================
# 4. Render configuration
# =========================================================================================================
RENDER_PRESETS = {
    # samples, adaptive threshold, min samples, guiding training samples
    "preview": dict(samples=128, threshold=0.03, min_samples=16, training=64),
    "final": dict(samples=1024, threshold=0.008, min_samples=64, training=128),
    "hero": dict(samples=4096, threshold=0.004, min_samples=128, training=256),
}


def setup_render_physical(scene=None, quality="final", resolution=None, threads=0, look="AgX - Base Contrast"):
    """Cycles (CPU) set up for a physically lit interior:
      * path guiding (surface, parallax-aware VMM, guided direct light + MIS weights): the room is lit almost
        entirely by light that went through a 12 cm cove slot and bounced off the ceiling - exactly the
        'hard-to-find indirect' case guiding fixes;
      * light tree (many emitters: 5 IES + a 25 m emissive strip + lounge backdrop);
      * clamping: direct unclamped (energy-correct), indirect 10 (only kills rare caustic spikes from chrome/
        glass; guiding keeps the rest), filter glossy 0.5, reflective caustics ON (quartz, chrome bounce light),
        refractive OFF;
      * bounces: diffuse 6 (cove light needs 3+), glossy 4, transmission 8, transparent 16;
      * OIDN with albedo + normal passes, ACCURATE prefilter, high quality;
      * adaptive sampling; Blackman-Harris 1.5 px pixel filter; AgX view."""
    scene = scene or bpy.context.scene
    q = RENDER_PRESETS[quality] if isinstance(quality, str) else quality
    scene.render.engine = "CYCLES"
    cy = scene.cycles
    cy.device = "CPU"
    cy.samples = q["samples"]
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = q["threshold"]
    cy.adaptive_min_samples = q["min_samples"]
    cy.use_light_tree = True
    cy.light_sampling_threshold = 0.0           # light tree decides; threshold>0 drops dim emitters (cove!)
    cy.use_guiding = True
    cy.use_surface_guiding = True
    cy.use_volume_guiding = False
    cy.use_guiding_direct_light = True
    cy.use_guiding_mis_weights = True
    cy.guiding_training_samples = q["training"]
    for k, v in (("guiding_distribution_type", "PARALLAX_AWARE_VMM"),
                 ("guiding_directional_sampling_type", "RIS"), ("sampling_pattern", "TABULATED_SOBOL")):
        try:
            setattr(cy, k, v)
        except Exception:
            pass
    cy.max_bounces = 16
    cy.diffuse_bounces = 6
    cy.glossy_bounces = 4
    cy.transmission_bounces = 8
    cy.transparent_max_bounces = 16
    cy.volume_bounces = 0
    cy.caustics_reflective = True
    cy.caustics_refractive = False
    cy.blur_glossy = 0.5
    cy.sample_clamp_direct = 0.0
    cy.sample_clamp_indirect = 10.0
    cy.pixel_filter_type = "BLACKMAN_HARRIS"
    cy.filter_width = 1.5
    cy.use_denoising = True
    cy.denoiser = "OPENIMAGEDENOISE"
    cy.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    cy.denoising_prefilter = "ACCURATE"
    try:
        cy.denoising_quality = "HIGH"
    except Exception:
        pass
    r = scene.render
    if hasattr(r, "compositor_device"):
        r.compositor_device = "CPU"
    if threads:
        r.threads_mode = "FIXED"
        r.threads = threads
    else:
        r.threads_mode = "AUTO"
    if resolution:
        r.resolution_x, r.resolution_y = resolution
        r.resolution_percentage = 100
    r.film_transparent = False
    vs = scene.view_settings
    vs.view_transform = "AgX"
    try:
        vs.look = look
    except Exception:
        pass
    scene.display_settings.display_device = "sRGB"
    return scene


# =========================================================================================================
# 5. Physical camera (iPhone main camera, equivalent format)
# =========================================================================================================
PHONE = dict(focal_mm=6.86, f_number=1.78, sensor_w_mm=9.8, eq_sensor_w_mm=34.6)


def phone_equivalent_fstop(phone=PHONE):
    """f-number that gives the phone's depth of field on the 34.6 mm-wide equivalent frame (crop factor)."""
    return phone["f_number"] * phone["eq_sensor_w_mm"] / phone["sensor_w_mm"]


def physical_camera(cam, lens_mm=None, focus="auto", fstop=None, blades=7, rotation_deg=0.0):
    """iPhone-like optics on a Blender camera framed in 35-mm-equivalent units (sensor_width 34.6).
    focus='auto' ray-casts the frame centre (and a 3x3 grid, nearest wins = phone face/near priority off ->
    centre-weighted) to set the focus distance. DOF is always ON with the phone-equivalent aperture, so it is
    visible only where the real photo would show it (close-ups)."""
    cd = cam.data
    if lens_mm:
        cd.lens = lens_mm
    cd.sensor_fit = "AUTO"
    cd.sensor_width = PHONE["eq_sensor_w_mm"]
    cd.dof.use_dof = True
    cd.dof.aperture_fstop = fstop or phone_equivalent_fstop()
    cd.dof.aperture_blades = blades
    cd.dof.aperture_rotation = math.radians(rotation_deg)
    if focus == "auto":
        cd.dof.focus_distance = autofocus_distance(cam)
    elif isinstance(focus, (int, float)):
        cd.dof.focus_distance = float(focus)
    return cd.dof.focus_distance


def autofocus_distance(cam, grid=((0, 0), (-0.15, 0), (0.15, 0), (0, -0.15), (0, 0.15))):
    """Centre-weighted phone AF: median distance of ray hits around the frame centre."""
    scene = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    mw = cam.matrix_world
    o = mw.translation
    hits = []
    for (u, v) in grid:
        dl = mw.to_3x3() @ Vector((u, v, -1.0 * cam.data.lens / cam.data.sensor_width)).normalized()
        ok, loc, *_ = scene.ray_cast(dg, o, dl.normalized())
        if ok:
            hits.append((loc - o).dot((mw.to_3x3() @ Vector((0, 0, -1))).normalized()))
    hits.sort()
    return hits[len(hits) // 2] if hits else 3.0


# =========================================================================================================
# 6. Calibration: exposure + white balance against the photos' paper white
# =========================================================================================================
def _view_transform_srgb(scene, rgb_list):
    """Push linear scene colours through the scene's CURRENT colour management (AgX, look, exposure, WB) by
    saving a tiny float image with save_render, return sRGB 0..255 tuples."""
    import numpy as np
    n = len(rgb_list)
    img = bpy.data.images.new("_vt_probe", n, 1, float_buffer=True)
    px = []
    for c in rgb_list:
        px += [c[0], c[1], c[2], 1.0]
    img.pixels[:] = px
    fd, path = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    s = scene.render.image_settings
    keep = (s.file_format, s.color_mode, s.color_depth)
    s.file_format, s.color_mode, s.color_depth = "PNG", "RGB", "16"
    img.save_render(path, scene=scene)
    s.file_format, s.color_mode, s.color_depth = keep
    bpy.data.images.remove(img)
    im2 = bpy.data.images.load(path)
    im2.colorspace_settings.name = "Non-Color"
    a = np.array(im2.pixels[:]).reshape(-1, 4)[:, :3] * 255.0
    bpy.data.images.remove(im2)
    os.remove(path)
    return [tuple(v) for v in a]


def render_probe_passes(scene, camera=None, size=320, samples=96):
    """Low-res linear render of `camera` with Object Index, Diffuse Color, Diffuse Direct/Indirect passes.
    Returns dict of numpy arrays (H, W, C)."""
    import numpy as np
    cam = camera or scene.camera
    r = scene.render
    vl = scene.view_layers[0]
    keep = dict(rx=r.resolution_x, ry=r.resolution_y, pct=r.resolution_percentage, s=scene.cycles.samples,
                fp=r.filepath, ff=r.image_settings.file_format, comp=r.use_compositing, cam=scene.camera,
                dn=scene.cycles.use_denoising, idx=vl.use_pass_object_index, dc=vl.use_pass_diffuse_color,
                dd=vl.use_pass_diffuse_direct, di=vl.use_pass_diffuse_indirect, cd=r.image_settings.color_depth,
                ad=scene.cycles.use_adaptive_sampling, mt=getattr(r.image_settings, "media_type", None))
    try:
        scene.camera = cam
        k = size / max(r.resolution_x, r.resolution_y)
        r.resolution_x, r.resolution_y = int(r.resolution_x * k), int(r.resolution_y * k)
        r.resolution_percentage = 100
        scene.cycles.samples = samples
        scene.cycles.use_adaptive_sampling = False
        scene.cycles.use_denoising = False
        r.use_compositing = False
        vl.use_pass_object_index = vl.use_pass_diffuse_color = True
        vl.use_pass_diffuse_direct = vl.use_pass_diffuse_indirect = True
        vl.use_pass_position = True
        if hasattr(r.image_settings, "media_type"):          # Blender 5.x
            r.image_settings.media_type = "MULTI_LAYER_IMAGE"
        r.image_settings.file_format = "OPEN_EXR_MULTILAYER"
        r.image_settings.color_depth = "32"
        fd, path = tempfile.mkstemp(suffix=".exr")
        os.close(fd)
        r.filepath = path
        bpy.ops.render.render(write_still=True)
        out = _read_multilayer(path)
        os.remove(path)
    finally:
        r.resolution_x, r.resolution_y, r.resolution_percentage = keep["rx"], keep["ry"], keep["pct"]
        scene.cycles.samples, r.filepath = keep["s"], keep["fp"]
        if keep["mt"] is not None:
            r.image_settings.media_type = keep["mt"]
        r.image_settings.file_format, r.use_compositing, scene.camera = keep["ff"], keep["comp"], keep["cam"]
        r.image_settings.color_depth = keep["cd"]
        scene.cycles.use_denoising, scene.cycles.use_adaptive_sampling = keep["dn"], keep["ad"]
        vl.use_pass_object_index, vl.use_pass_diffuse_color = keep["idx"], keep["dc"]
        vl.use_pass_diffuse_direct, vl.use_pass_diffuse_indirect = keep["dd"], keep["di"]
    return out


def _read_multilayer(path):
    """Read a multilayer EXR written by Cycles -> {pass: array(H,W,C)} (uses Blender's image API)."""
    import numpy as np
    out = {}
    # bpy has no per-pass pixel access for multilayer EXR: use OpenImageIO, else the OpenEXR wheel
    try:
        import OpenImageIO as oiio
        inp = oiio.ImageInput.open(path)
        spec = inp.spec()
        data = inp.read_image(0, 0, 0, spec.nchannels, oiio.FLOAT)
        inp.close()
        names = list(spec.channelnames)
        arr = np.asarray(data).reshape(spec.height, spec.width, spec.nchannels)
        groups = {}
        for i, nm in enumerate(names):
            layer, _, ch = nm.rpartition(".")
            groups.setdefault(layer, []).append((ch, i))
        for layer, chs in groups.items():
            key = layer.split(".")[-1]
            order = {"R": 0, "G": 1, "B": 2, "A": 3, "X": 0, "Y": 1, "Z": 2, "V": 0}
            chs.sort(key=lambda c: order.get(c[0], 9))
            out[key] = arr[..., [i for _, i in chs]]
        return out
    except ImportError:
        pass
    try:
        import OpenEXR                       # pip install OpenEXR (3.x)
    except ImportError as e:  # pragma: no cover
        raise RuntimeError("needs OpenImageIO or `pip install OpenEXR` to read render passes") from e
    alias = {"Object Index": "IndexOB", "Diffuse Color": "DiffCol", "Diffuse Direct": "DiffDir",
             "Diffuse Indirect": "DiffInd", "Image": "Combined", "Position": "Position"}
    order = {"R": 0, "G": 1, "B": 2, "A": 3, "X": 0, "Y": 1, "Z": 2, "V": 0}
    with OpenEXR.File(path, separate_channels=True) as f:      # Blender 5 writes multi-PART EXR
        for part in f.parts:
            groups = {}
            for nm, c in part.channels.items():
                layer, _, cn = nm.rpartition(".")
                groups.setdefault(layer, []).append((cn, np.array(c.pixels, dtype=np.float32)))
            for layer, chs in groups.items():
                chs.sort(key=lambda c: order.get(c[0], 9))
                key = layer.split(".")[-1]
                out[alias.get(key, key)] = np.stack([a for _, a in chs], -1)
    return out


def tag_calibration_objects(scene=None):
    """Object pass indices: 1 = framed print parts, 2 = stone walls, 3 = ceiling field, 4 = soffit."""
    for ob in (scene or bpy.context.scene).objects:
        if ob.type != "MESH":
            continue
        n = ob.name
        mats = [m.name for m in ob.data.materials if m]
        if any(m.startswith("print_tree_ring") for m in mats) or "framed_print" in n:
            ob.pass_index = 1
        elif n in ("arch.wall_back", "arch.wall_left"):
            ob.pass_index = 2
        elif n.startswith("arch.ceiling"):
            ob.pass_index = 3
        elif n == "arch.soffit":
            ob.pass_index = 4
        elif n == "arch.floor":
            ob.pass_index = 5          # LVP
        elif n == "arch.floor.carpet":
            ob.pass_index = 6


def measure_regions(passes):
    """Mean linear RGB per calibration region. Paper white = print pixels whose diffuse albedo > 0.7 and
    near-neutral (the mats / unprinted paper). Also vertical illuminance on the walls in lux."""
    import numpy as np
    img = passes["Combined"][..., :3]
    idx = passes["IndexOB"][..., 0]
    alb = passes["DiffCol"][..., :3]
    light = passes["DiffDir"][..., :3] + passes["DiffInd"][..., :3]
    res = {}
    lum_alb = alb @ np.array([0.2126, 0.7152, 0.0722])
    sat = alb.max(-1) - alb.min(-1)
    masks = {"paper_white": (np.abs(idx - 1) < 0.5) & (lum_alb > 0.70) & (sat < 0.08),
             "wall_stone": np.abs(idx - 2) < 0.5, "ceiling_field": np.abs(idx - 3) < 0.5,
             "soffit_underside": np.abs(idx - 4) < 0.5}
    for k, m in masks.items():
        if m.sum() < 8:
            continue
        res[k] = dict(rgb=[float(v) for v in np.median(img[m], 0)], n=int(m.sum()),
                      lux=float(np.median((light[m] @ np.array([0.2126, 0.7152, 0.0722]))) * math.pi * EFFICACY))
    return res


def solve_exposure_wb(scene, linear_white, target_srgb=PHOTO_TARGETS["paper_white"], iters=60):
    """Fit view exposure + white balance temperature + tint so `linear_white` displays as `target_srgb`
    through the scene's AgX transform. Coordinate descent with shrinking steps (each eval ~ms)."""
    vs = scene.view_settings
    vs.use_white_balance = True

    def err(e, t, ti):
        vs.exposure, vs.white_balance_temperature, vs.white_balance_tint = e, t, ti
        o = _view_transform_srgb(scene, [linear_white])[0]
        return sum((a - b) ** 2 for a, b in zip(o, target_srgb)), o

    x = [vs.exposure, vs.white_balance_temperature or 4000.0, vs.white_balance_tint]
    step = [0.5, 400.0, 8.0]
    lo, hi = [-8.0, 1800.0, -100.0], [8.0, 12000.0, 100.0]
    best, _ = err(*x)
    for _ in range(iters):
        improved = False
        for i in range(3):
            for sgn in (1, -1):
                y = list(x)
                y[i] = min(hi[i], max(lo[i], y[i] + sgn * step[i]))
                e, _ = err(*y)
                if e < best:
                    best, x, improved = e, y, True
        if not improved:
            step = [s * 0.5 for s in step]
            if step[0] < 0.004:
                break
    e, out = err(*x)
    return dict(exposure=x[0], white_balance_k=x[1], tint=x[2], residual=math.sqrt(e / 3), displayed=out)


def calibrate(scene=None, camera=None, size=320, samples=96, targets=PHOTO_TARGETS):
    """Full calibration: probe render -> paper white -> solve exposure/WB -> report predicted vs photo values
    for wall / ceiling / soffit (the light-balance check). Leaves the solved settings on the scene."""
    scene = scene or bpy.context.scene
    tag_calibration_objects(scene)
    passes = render_probe_passes(scene, camera, size=size, samples=samples)
    reg = measure_regions(passes)
    if "paper_white" not in reg:
        raise RuntimeError("no paper-white pixels in view (needs a framed print in frame)")
    sol = solve_exposure_wb(scene, reg["paper_white"]["rgb"], targets["paper_white"])
    names = [k for k in reg]
    disp = _view_transform_srgb(scene, [reg[k]["rgb"] for k in names])
    report = dict(solution=sol, regions={})
    for k, d in zip(names, disp):
        report["regions"][k] = dict(render_srgb=[round(v) for v in d], photo_srgb=list(targets.get(k, ())),
                                    lux=round(reg[k]["lux"], 1), pixels=reg[k]["n"])
    return report


def apply_photo_calibration(scene=None, exposure=None, white_balance_k=None, tint=None):
    """Apply a calibration result (defaults = the values solved for the measured SFO room, see NOTES.md)."""
    scene = scene or bpy.context.scene
    vs = scene.view_settings
    vs.use_white_balance = True
    vs.exposure = CALIBRATED["exposure"] if exposure is None else exposure
    vs.white_balance_temperature = CALIBRATED["white_balance_k"] if white_balance_k is None else white_balance_k
    vs.white_balance_tint = CALIBRATED["tint"] if tint is None else tint
    return vs


# solved on cam_4964 + cam_4969 with the default rig by fit_light_balance (per-shot EV 1.05 / 1.34; see NOTES.md)
CALIBRATED = dict(exposure=1.2, white_balance_k=3410.0, tint=2.25)


# =========================================================================================================
# 7. Photometric plan: horizontal illuminance (lux)
# =========================================================================================================
def illuminance_map(scene=None, z_cam=2.9, px_per_m=40, samples=128, bounds=None, out_png=None):
    """Orthographic top-down probe render: lux on every visible upward surface (floor, desks, counter, bench)
    = pi * (DiffDir + DiffInd) * EFFICACY. Returns (lux array HxW, extent (x0,x1,y0,y1)). Writes an annotated
    false-colour PNG with the system python if out_png (via numpy -> PNG through bpy image)."""
    import numpy as np
    scene = scene or bpy.context.scene
    if bounds is None:
        try:
            import architecture as ARCH
            R = ARCH.ROOM_MEASURED
            bounds = (0.0, R["width"], 0.0, R["depth"])
        except Exception:
            bounds = (0.0, 6.0, 0.0, 6.0)
    x0, x1, y0, y1 = bounds
    cd = bpy.data.cameras.new("_lux_cam")
    cd.type = "ORTHO"
    cd.ortho_scale = max(x1 - x0, y1 - y0)
    cd.clip_start = 0.01
    cd.clip_end = 10
    co = bpy.data.objects.new("_lux_cam", cd)
    scene.collection.objects.link(co)
    co.location = ((x0 + x1) / 2, (y0 + y1) / 2, z_cam)
    r = scene.render
    keep = (r.resolution_x, r.resolution_y)
    r.resolution_x = int((x1 - x0) * px_per_m)
    r.resolution_y = int((y1 - y0) * px_per_m)
    # hide everything above the camera (ceiling, soffit, fixtures) from the camera only
    hid = []
    for ob in scene.objects:
        if ob.type == "MESH" and ob.visible_camera:
            zmin = min((ob.matrix_world @ Vector(c)).z for c in ob.bound_box)
            if zmin > z_cam - 0.02:
                ob.visible_camera = False
                hid.append(ob)
    try:
        p = render_probe_passes(scene, co, size=max(r.resolution_x, r.resolution_y), samples=samples)
    finally:
        for ob in hid:
            ob.visible_camera = True
        r.resolution_x, r.resolution_y = keep
        bpy.data.objects.remove(co)
        bpy.data.cameras.remove(cd)
    light = p["DiffDir"][..., :3] + p["DiffInd"][..., :3]
    lux = (light @ np.array([0.2126, 0.7152, 0.0722])) * math.pi * EFFICACY
    return lux, (x0, x1, y0, y1)


# =========================================================================================================
# 8. Inverse lighting: fit cove/downlight balance + colour temperatures to the photos (light-group passes)
# =========================================================================================================
# Photo probes: normalised boxes (x0, y0, x1, y1; top-left origin) + median sRGB measured on the 1200 px refs.
# 'mask' = calibration object index the box is intersected with (None = whole mask, no box).
PHOTO_PROBES = {
    # region: (object-index mask, world z band or None, photo median sRGB)
    "4964": {"paper_white": (1, None, (194, 177, 167)),
             "wall_upper": (2, (2.20, 2.90), (178, 147, 119)),     # under the soffit: cove-dominated
             "wall_lower": (2, (0.95, 1.15), (189, 171, 156)),     # below the prints: downlight-dominated
             # central field only (photo box x 0-580, y 0-290 ray-cast through the solved camera -> plan box)
             "ceiling_field": (3, None, (154, 122, 99), (1.2, 3.4, 3.2, 5.8)),
             # floor patches (photo boxes ray-cast to z = 0 through the solved camera)
             "floor_lvp": (5, None, (184, 132, 104), (2.9, 3.3, 3.7, 4.5)),
             "floor_carpet": (6, None, (158, 149, 147), (1.6, 2.1, 4.1, 5.0))},
    "4969": {"paper_white": (1, None, (205, 186, 172)),
             "wall_upper": (2, (2.05, 2.90), (187, 156, 128)),
             "wall_lower": (2, (0.90, 1.15), (183, 162, 143))},
}


def assign_lightgroups(scene=None):
    """Light groups: 'cove' (LED lens), 'down' (downlights incl. lens), 'other' (lounge backdrop, world...)."""
    scene = scene or bpy.context.scene
    vl = scene.view_layers[0]
    for g in ("cove", "down", "graze", "other"):
        if g not in vl.lightgroups:
            vl.lightgroups.add(name=g)
    for ob in scene.objects:
        if ob.type not in ("MESH", "LIGHT", "CURVE"):
            continue
        if ob.name.startswith("cove_led"):
            ob.lightgroup = "cove"
        elif ob.name.startswith("downlight"):
            ob.lightgroup = "down"
        elif ob.name.startswith("graze_slot"):
            ob.lightgroup = "graze"
        else:
            ob.lightgroup = "other"
    if scene.world:
        scene.world.lightgroup = "other"


def _region_means(passes, probes):
    import numpy as np
    idx = passes["IndexOB"][..., 0]
    alb = passes["DiffCol"][..., :3]
    H, W = idx.shape
    lum_alb = alb @ np.array([0.2126, 0.7152, 0.0722])
    sat = alb.max(-1) - alb.min(-1)
    out = {}
    pz = passes["Position"][..., 2] if "Position" in passes else None
    for name, spec in probes.items():
        oi, zb, _t = spec[:3]
        xy = spec[3] if len(spec) > 3 else None
        m = np.abs(idx - oi) < 0.5
        if name == "paper_white":
            m &= (lum_alb > 0.70) & (sat < 0.08)
        if zb is not None and pz is not None:
            m &= (pz >= zb[0]) & (pz <= zb[1])
        if xy is not None and "Position" in passes:
            px_, py_ = passes["Position"][..., 0], passes["Position"][..., 1]
            m &= (px_ >= xy[0]) & (px_ <= xy[1]) & (py_ >= xy[2]) & (py_ <= xy[3])
        if m.sum() < 4:
            continue
        out[name] = {g: passes[g][..., :3][m].mean(0) for g in ("Combined_cove", "Combined_down", "Combined_graze", "Combined_other")
                     if g in passes}
        out[name]["_n"] = int(m.sum())
    return out


def fit_light_balance(scene, cameras, size=320, samples=128, iters=80, probes=PHOTO_PROBES, weights=None,
                      data=None, bounds=None, base_kelvin=None, fixed=("down",)):
    """Inverse lighting. One light-group probe render per camera; then, because RGB rendering is linear per
    channel and per emitter, any change of a group's flux or colour temperature is an exact per-channel scale
    of its pass. Fits per group (cove, graze, down): flux scale (log2; groups in `fixed` keep their flux and
    anchor the absolute level) + CCT, one shared phone white balance (temperature, tint) and one exposure per
    shot, minimising the sRGB error of the probes through the real AgX transform.
    Returns the fitted values, per-probe render-vs-photo, per-group luminances and the raw `data` (pass it
    back as data= to refit without rendering)."""
    import numpy as np
    weights = weights or {"paper_white": 2.0, "wall_upper": 1.5, "wall_lower": 1.5, "ceiling_field": 1.0,
                          "floor_lvp": 1.0, "floor_carpet": 1.0}
    base_kelvin = base_kelvin or {"cove": COVE["kelvin"], "down": DOWNLIGHT["kelvin"], "graze": GRAZE["kelvin"]}
    if data is None:
        tag_calibration_objects(scene)
        assign_lightgroups(scene)
        data = {}
        for cam in cameras:
            key = cam.name.replace("cam_", "")
            p = render_probe_passes(scene, cam, size=size, samples=samples)
            data[key] = _region_means(p, probes[key])
    else:
        data = {k: {n: {g: (np.array(v) if not g.startswith("_") else v) for g, v in r.items()}
                    for n, r in reg.items()} for k, reg in data.items()}
    groups = [g for g in ("cove", "down", "graze") if any("Combined_" + g in r for reg in data.values()
                                                          for r in reg.values())]
    keys = list(data)
    vs = scene.view_settings
    vs.use_white_balance = True
    base_rgb = {g: np.array(cct_rgb(base_kelvin[g])) for g in groups}
    LUM = np.array([0.2126, 0.7152, 0.0722])
    # parameter vector
    names, x, step, lo, hi = [], [], [], [], []

    def add(n, v, st, l, h):
        names.append(n); x.append(v); step.append(st); lo.append(l); hi.append(h)
    kb = {"cove": (1900.0, 3000.0), "down": (2700.0, 4500.0), "graze": (2200.0, 4000.0)}
    for g in groups:
        if g not in fixed:
            add("log2_" + g, 0.0, 0.5, -5.0, 5.0)
        add("K_" + g, base_kelvin[g], 200.0, *kb[g])
    add("wb_K", 3300.0, 300.0, 1800.0, 9000.0)
    add("wb_tint", 0.0, 6.0, -60.0, 60.0)
    for k in keys:
        add("ev_" + k, 2.5, 0.5, -8.0, 8.0)
    for n, (l, h) in (bounds or {}).items():
        i = names.index(n)
        lo[i], hi[i] = l, h
        x[i] = min(h, max(l, x[i]))
    P = lambda x, n, d=0.0: x[names.index(n)] if n in names else d

    def predict(x, key):
        out = {}
        for rn, v in data[key].items():
            acc = np.array(v.get("Combined_other", np.zeros(3)), dtype=float)
            for g in groups:
                if "Combined_" + g in v:
                    sc = 2 ** P(x, "log2_" + g)
                    acc = acc + sc * (np.array(cct_rgb(P(x, "K_" + g))) / base_rgb[g]) * v["Combined_" + g]
            out[rn] = acc
        return out

    def display(x, key):
        vs.white_balance_temperature, vs.white_balance_tint = P(x, "wb_K"), P(x, "wb_tint")
        vs.exposure = P(x, "ev_" + key)
        pr = predict(x, key)
        rn = list(pr)
        return dict(zip(rn, _view_transform_srgb(scene, [tuple(pr[n]) for n in rn])))

    def err(x):
        e = 0.0
        for key in keys:
            for n, d in display(x, key).items():
                e += weights.get(n, 1.0) * sum((a - b) ** 2 for a, b in zip(d, probes[key][n][2]))
        return e

    best = err(x)
    for _ in range(iters):
        improved = False
        for i in range(len(x)):
            for sgn in (1, -1):
                y = list(x)
                y[i] = min(hi[i], max(lo[i], y[i] + sgn * step[i]))
                e = err(y)
                if e < best:
                    best, x, improved = e, y, True
        if not improved:
            step = [st * 0.5 for st in step]
            if max([st / (h - l) for st, l, h in zip(step, lo, hi) if h > l] or [0.0]) < 0.002:
                break
    nprobe = sum(len(data[k]) for k in keys)
    res = dict(params=dict(zip(names, x)), rms=math.sqrt(best / max(1, 3 * nprobe)), cameras={})
    for g in groups:
        res["params"]["scale_" + g] = 2 ** P(x, "log2_" + g)
    for key in keys:
        res["cameras"][key] = {n: dict(render=[round(v) for v in d], photo=list(probes[key][n][2]),
                                       pixels=data[key][n]["_n"]) for n, d in display(x, key).items()}
    res["groups_luminance"] = {k: {n: {g: round(float(np.asarray(v[g]) @ LUM), 5) for g in v
                                       if not g.startswith("_")} for n, v in data[k].items()} for k in keys}
    res["data"] = {k: {n: {g: ([float(t) for t in v] if not g.startswith("_") else v) for g, v in r.items()}
                       for n, r in reg.items()} for k, reg in data.items()}
    return res
