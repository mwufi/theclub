"""SFO Club main room, M8: the white LED neon-flex pendant loops over the bar, and the curved soffit they hang from.

Reference: IMG_4988, 4989, 4991, 4992 (see NOTES.md for what was read off each).

    import sys; sys.path[:0] = ["<this folder>", "/path/to/sfo_club/lib", ".../q2-lighting-physics"]
    import main_neon_loops as NL
    root = NL.build(location=(-9.0, 9.0, 0.0), rotation_z=0.0, collection=None, seed=8)   # soffit + ~40 loops + cove
    # or the parts:
    sof = NL.bar_soffit(location, rotation_z, collection, seed, length=13.5, depth=2.4, ...)
    fld = NL.loop_field(location, rotation_z, collection, seed, length=13.5, depth=2.4, z_under=2.74, count=40)
    one = NL.neon_loop(location, rotation_z, collection, seed, span=0.35, drop=0.55, ...)

Frame of every builder: local +x runs along the bar (soffit length), local +y points from the back-bar wall (y = 0)
out into the room (the fascia is at y = depth), z up from the finished floor. `location` is the point on the
back-bar wall line at floor level where the soffit starts; `rotation_z` in radians.

What is physical
  * Loop shape: every loop is a heavy inextensible elastica (bending stiffness + self weight) clamped in its two
    ferrules, solved exactly (damped Newton on the KKT system, residual < 1e-9). The only shape knob is the
    bending length ell = (EI / q)^(1/3) of a ~30 mm silicone flex tube (0.12..0.20 m). Ends leave the ferrules
    straight, sides stay nearly parallel for a hand-span, the bottom is a true elastica U, never a parabola.
    Ferrules hang on cords of different lengths and tilt a few degrees, so loops are asymmetric and their
    planes lean slightly, which is what gives the photos their tangle in depth.
  * Layout: loops are placed down the bar with jittered spacing, in 2..3 depth bands, with plane angles mostly
    within +-25 deg of the bar line; any candidate whose tube comes within 15 mm of another tube, or whose
    ferrule lands within 70 mm of another, is redrawn (tubes cross in projection, never in space).
  * Light: the diffuser is the emitter. Radiance comes from lm per metre of tube (default 380 lm/m, 3500 K)
    spread over the tube's surface (S = lm/m / EFFICACY / (pi d) / pi, the lighting_physical convention), with
    a centre-bright profile (opal silicone over a top-emitting strip) normalised to keep the flux. Each loop
    carries a small batch variation in flux (+-4 %) and CCT (+-60 K). At the top of every ferrule a thin opal
    ring leaks the tube's light upward: that is what paints the bright plumes on the black soffit underside in
    IMG_4991.
  * Soffit: a curved, veneered fascia (walnut-look woodcraft veneer whose grain follows the curve through the
    rounded ends, cut into <= 2.44 m sheets with 2 mm joints over a black backer), a 10 mm black shadow reveal,
    a black satin underside that mirrors the loops softly, and an up-lighting cove (lighting_physical.cove_strip,
    2700 K, real channel + lens) hidden behind a 60 mm fascia upstand, washing the ceiling above.
"""
import math
import os
import random
import sys

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
from elastica import solve_elastica, length_for_drop  # noqa: E402

try:
    import woodcraft as WC
except Exception:      # pragma: no cover - woodcraft needs lib/ on sys.path
    WC = None
try:
    import lighting_physical as LP
except Exception:      # pragma: no cover
    LP = None

EFFICACY = LP.EFFICACY if LP else 683.0 / 4.0

# ----------------------------------------------------------------------------------------------------------
# defaults (metres)
TUBE = dict(diameter=0.030, lm_per_m=380.0, kelvin=3500.0, sides=24, spacing=0.008)
FERRULE = dict(radius=0.0180, length=0.062, ring_in=0.0062, ring_out=0.0128, cord_r=0.0024, canopy_r=0.024,
               canopy_h=0.007, insert=0.040)
SOFFIT = dict(length=13.5, depth=2.0, z_under=2.74, fascia_h=0.30, fascia_t=0.022, lip=0.05, reveal=0.010,
              r_start=0.95, r_end=0.20, sheet=2.44, joint=0.002, cove_lm_per_m=300.0, cove_kelvin=2700.0)
FIELD = dict(count=40, margin=0.45, y_bands=(0.50, 0.95, 1.40), y_jitter=0.18, span=(0.18, 0.78),
             drop=(0.28, 0.95), drop_ratio=(0.7, 1.45), cord=(0.004, 0.10), ell=(0.12, 0.20), tilt_deg=6.0, lean_deg=4.0,
             angle_sd_deg=17.0, wild_frac=0.12, clearance=0.015, ferrule_gap=0.07, tries=60)

FASCIA_WOOD = dict(light="7a4c2a", dark="4a2c18", ring=95, ring_c=0.42, fig_c=0.35, pore=0.36, cathedral=0.45,
                   pith=0.06, tone=0.05, hue=0.010, streak=0.0, knot=0.0, rough=0.40, coat=1.0, coat_rough=0.26,
                   slat_var=0.18, aniso=0.3)


# ==========================================================================================================
# small helpers
# ==========================================================================================================
def _coll(collection):
    return collection or bpy.context.scene.collection


def _root(name, location, rotation_z, collection):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "PLAIN_AXES"
    e.empty_display_size = 0.3
    e.location = location
    e.rotation_euler = (0.0, 0.0, rotation_z)
    _coll(collection).objects.link(e)
    return e


def _mesh_obj(name, verts, faces, mats, collection, parent=None, mat_idx=None, smooth=True, uv=None,
              sharp_deg=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    for m in mats:
        me.materials.append(m)
    if mat_idx is not None:
        me.polygons.foreach_set("material_index", list(mat_idx))
    if uv is not None:
        lay = me.uv_layers.new(name="UVMap")
        lay.data.foreach_set("uv", [c for co in uv for c in co])
    me.validate()
    me.update()
    if smooth:
        me.shade_smooth()
        if sharp_deg is not None:
            try:
                me.set_sharp_from_angle(angle=math.radians(sharp_deg))
            except Exception:
                pass
    ob = bpy.data.objects.new(name, me)
    _coll(collection).objects.link(ob)
    if parent is not None:
        ob.parent = parent
    return ob


class _NT:
    """Tiny node-tree helper."""

    def __init__(self, mat):
        mat.use_nodes = True
        self.nt = mat.node_tree
        self.nt.nodes.clear()
        self.out = self.nt.nodes.new("ShaderNodeOutputMaterial")

    def n(self, kind, **kw):
        nd = self.nt.nodes.new(kind)
        for k, v in kw.items():
            if k in nd.inputs.keys() if hasattr(nd.inputs, "keys") else False:
                nd.inputs[k].default_value = v
            else:
                setattr(nd, k, v)
        return nd

    def link(self, a, b):
        self.nt.links.new(a, b)

    def math(self, op, a, b=None):
        nd = self.nt.nodes.new("ShaderNodeMath")
        nd.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                nd.inputs[i].default_value = v
            else:
                self.link(v, nd.inputs[i])
        return nd.outputs[0]


def _cct_rgb(kelvin):
    if LP:
        rgb = LP.cct_rgb(kelvin)
    else:   # rough fallback
        rgb = (1.0, 0.8, 0.6)
    m = max(rgb)
    return tuple(v / m for v in rgb), m


# ==========================================================================================================
# materials
# ==========================================================================================================
def mat_tube(kelvin=TUBE["kelvin"], lm_per_m=TUBE["lm_per_m"], diameter=TUBE["diameter"], lit=True):
    """Opal silicone LED neon-flex diffuser.  Lit: emission from photometry with a centre-bright profile;
    unlit (lit=False): milky white silicone with a soft sheen.  Per-object custom props m8_gain / m8_dk
    (flux factor, CCT offset in K) give the batch variation without extra materials."""
    name = f"m8_neon_tube_{int(kelvin)}K_{int(lm_per_m)}lm" + ("" if lit else "_off")
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    t = _NT(m)
    bs = t.n("ShaderNodeBsdfPrincipled")
    bs.inputs["Base Color"].default_value = (0.86, 0.86, 0.84, 1)
    bs.inputs["Roughness"].default_value = 0.42
    bs.inputs["Subsurface Weight"].default_value = 0.6
    bs.inputs["Subsurface Radius"].default_value = (0.01, 0.01, 0.01)
    bs.inputs["Subsurface Scale"].default_value = 0.01
    bs.inputs["Coat Weight"].default_value = 0.25
    bs.inputs["Coat Roughness"].default_value = 0.18
    t.link(bs.outputs[0], t.out.inputs["Surface"])
    if lit:
        rgb, mx = _cct_rgb(kelvin)
        # flux -> radiance: exitance M = lm/m / EFFICACY / (pi d); Cycles strength S = M / pi (LP convention)
        S = lm_per_m / EFFICACY / (math.pi * diameter) / math.pi * mx
        # centre-bright profile: f = 1 at the facing centre, falls to ~0.55 at the silhouette.
        # Mean of (0.55 + 0.45 cos) over the projected disc ~= 0.85 -> divide to conserve the flux.
        lw = t.n("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.5
        prof = t.math("MULTIPLY_ADD", lw.outputs["Facing"], -0.45)
        t.nt.nodes[-1].inputs[2].default_value = 1.0
        prof = t.math("DIVIDE", prof, 0.85)
        ga = t.n("ShaderNodeAttribute")
        ga.attribute_type = "OBJECT"
        ga.attribute_name = "m8_gain"
        gain = t.math("MAXIMUM", ga.outputs["Fac"], 0.0)
        # objects without the prop read 0 -> treat as 1
        has = t.math("GREATER_THAN", ga.outputs["Fac"], 0.0)
        gain = t.math("ADD", gain, t.math("SUBTRACT", 1.0, has))
        strength = t.math("MULTIPLY", t.math("MULTIPLY", prof, gain), S)
        # CCT jitter as a small blackbody-ish tint around the nominal white
        da = t.n("ShaderNodeAttribute")
        da.attribute_type = "OBJECT"
        da.attribute_name = "m8_dk"
        warm = t.math("MULTIPLY", da.outputs["Fac"], -1.0 / 3000.0)
        col = t.n("ShaderNodeCombineColor")
        t.link(t.math("ADD", rgb[0], t.math("MULTIPLY", warm, -0.10)), col.inputs[0])
        t.link(t.math("ADD", rgb[1], 0.0), col.inputs[1])
        t.link(t.math("ADD", rgb[2], t.math("MULTIPLY", warm, 0.18)), col.inputs[2])
        t.link(col.outputs[0], bs.inputs["Emission Color"])
        t.link(strength, bs.inputs["Emission Strength"])
    m["sfo_lumens_per_m"] = lm_per_m if lit else 0.0
    m.diffuse_color = (1, 1, 0.95, 1)
    return m


def mat_ferrule():
    """Turned, brushed aluminium (circumferential lathe marks -> anisotropic highlight along the axis).
    Uses the UV map (u = around) for the tangent."""
    m = bpy.data.materials.get("m8_ferrule_alu")
    if m:
        return m
    m = bpy.data.materials.new("m8_ferrule_alu")
    t = _NT(m)
    bs = t.n("ShaderNodeBsdfPrincipled")
    bs.inputs["Base Color"].default_value = (0.80, 0.80, 0.80, 1)
    bs.inputs["Metallic"].default_value = 1.0
    bs.inputs["Roughness"].default_value = 0.30
    bs.inputs["Anisotropic"].default_value = 0.75
    tg = t.n("ShaderNodeTangent")
    tg.direction_type = "UV_MAP"
    tg.uv_map = "UVMap"
    t.link(tg.outputs[0], bs.inputs["Tangent"])
    # fine turning rings: wave along v (axis) -> bump
    tc = t.n("ShaderNodeTexCoord")
    sep = t.n("ShaderNodeSeparateXYZ")
    t.link(tc.outputs["UV"], sep.inputs[0])
    wave = t.n("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "Y"
    wave.inputs["Scale"].default_value = 900.0
    wave.inputs["Distortion"].default_value = 2.0
    wave.inputs["Detail"].default_value = 1.0
    t.link(tc.outputs["UV"], wave.inputs["Vector"])
    bump = t.n("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    bump.inputs["Distance"].default_value = 0.0002
    t.link(wave.outputs["Fac"], bump.inputs["Height"])
    t.link(bump.outputs[0], bs.inputs["Normal"])
    t.link(bs.outputs[0], t.out.inputs["Surface"])
    m.diffuse_color = (0.8, 0.8, 0.8, 1)
    return m


def mat_ring(kelvin=TUBE["kelvin"], lm_per_m=TUBE["lm_per_m"], diameter=TUBE["diameter"]):
    """Opal leak ring at the ferrule top: the tube end seen through the annulus, same luminance as the tube
    (it is the same diffuser), so it lights the soffit above exactly as much as a real leak would."""
    name = f"m8_ferrule_leak_{int(kelvin)}K_{int(lm_per_m)}lm"
    m = bpy.data.materials.get(name)
    if m:
        return m
    rgb, mx = _cct_rgb(kelvin)
    S = lm_per_m / EFFICACY / (math.pi * diameter) / math.pi * mx * 0.35   # end leak through the opal stop
    m = bpy.data.materials.new(name)
    t = _NT(m)
    em = t.n("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*rgb, 1)
    em.inputs["Strength"].default_value = S
    t.link(em.outputs[0], t.out.inputs["Surface"])
    return m


def mat_black_satin(name="m8_soffit_black", rough=0.30, color=(0.008, 0.008, 0.009)):
    """Black satin-lacquered soffit underside (soft mirror of the loops, IMG_4991)."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    t = _NT(m)
    bs = t.n("ShaderNodeBsdfPrincipled")
    bs.inputs["Base Color"].default_value = (*color, 1)
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Specular IOR Level"].default_value = 0.45
    # faint orange-peel / roller texture
    nz = t.n("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 220.0
    nz.inputs["Detail"].default_value = 3.0
    bump = t.n("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.04
    t.link(nz.outputs["Fac"], bump.inputs["Height"])
    t.link(bump.outputs[0], bs.inputs["Normal"])
    t.link(bs.outputs[0], t.out.inputs["Surface"])
    m.diffuse_color = (*color, 1)
    return m


def mat_matte(name, color, rough=0.8):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    t = _NT(m)
    bs = t.n("ShaderNodeBsdfPrincipled")
    bs.inputs["Base Color"].default_value = (*color, 1)
    bs.inputs["Roughness"].default_value = rough
    t.link(bs.outputs[0], t.out.inputs["Surface"])
    m.diffuse_color = (*color, 1)
    return m


def mat_fascia():
    """Walnut-look veneer from the woodcraft shader (grain read from per-corner attributes)."""
    if WC is None:
        return mat_matte("m8_fascia_fallback", (0.33, 0.18, 0.09), 0.45)
    WC.WOOD_PRESETS.setdefault("m8_fascia_walnut", FASCIA_WOOD)
    return WC.material("m8_fascia_walnut")


# ==========================================================================================================
# geometry: tube, ferrule
# ==========================================================================================================
def _frames(P):
    """Parallel-transport frames along a polyline (tangent, normal, binormal)."""
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    ref = np.array([0.0, 1.0, 0.0]) if abs(T[0][1]) < 0.9 else np.array([1.0, 0.0, 0.0])
    N = np.zeros_like(P)
    n = np.cross(T[0], ref)
    n /= np.linalg.norm(n)
    for i in range(len(P)):
        if i:
            n = n - T[i] * np.dot(n, T[i])
            n /= np.linalg.norm(n)
        N[i] = n
    Bn = np.cross(T, N)
    return T, N, Bn


def _resample(P, spacing):
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    k = max(4, int(math.ceil(s[-1] / spacing)) + 1)
    ss = np.linspace(0.0, s[-1], k)
    out = np.stack([np.interp(ss, s, P[:, j]) for j in range(3)], axis=1)
    return out, ss


def tube_mesh(P, radius, sides=24, spacing=0.008, caps=True):
    """Swept circular tube along centre-line P (n,3). Returns verts, faces, uv (per corner)."""
    P, s = _resample(np.asarray(P, float), spacing)
    T, N, Bn = _frames(P)
    ang = np.linspace(0, 2 * math.pi, sides, endpoint=False)
    ca, sa = np.cos(ang), np.sin(ang)
    V = (P[:, None, :] + radius * (ca[None, :, None] * N[:, None, :] + sa[None, :, None] * Bn[:, None, :]))
    verts = V.reshape(-1, 3)
    faces, uv = [], []
    n = len(P)
    for i in range(n - 1):
        for j in range(sides):
            j1 = (j + 1) % sides
            faces.append((i * sides + j, i * sides + j1, (i + 1) * sides + j1, (i + 1) * sides + j))
            u0, u1 = j / sides, (j + 1) / sides
            uv += [(u0, s[i]), (u1, s[i]), (u1, s[i + 1]), (u0, s[i + 1])]
    if caps:
        verts = np.vstack([verts, P[0], P[-1]])
        c0, c1 = len(verts) - 2, len(verts) - 1
        for j in range(sides):
            j1 = (j + 1) % sides
            faces.append((c0, j1, j))
            uv += [(0.5, 0), (0.5, 0), (0.5, 0)]
            faces.append((c1, (n - 1) * sides + j, (n - 1) * sides + j1))
            uv += [(0.5, 1), (0.5, 1), (0.5, 1)]
    return verts, faces, uv


def _lathe(profile, sides, M4):
    """Revolve [(r, z)] about local z; returns verts (world by M4), faces, uv (u around, v = profile length)."""
    prof = np.asarray(profile, float)
    vlen = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))])
    verts, faces, uv = [], [], []
    for j in range(sides):
        a = 2 * math.pi * j / sides
        for (r, z) in prof:
            verts.append(M4 @ Vector((r * math.cos(a), r * math.sin(a), z)))
    m = len(prof)
    for j in range(sides):
        j1 = (j + 1) % sides
        for i in range(m - 1):
            faces.append((j * m + i, j * m + i + 1, j1 * m + i + 1, j1 * m + i))
            u0, u1 = j / sides, (j + 1) / sides
            uv += [(u0, vlen[i]), (u0, vlen[i + 1]), (u1, vlen[i + 1]), (u1, vlen[i])]
    return verts, faces, uv


def ferrule_parts(top, axis, cord_top, F=FERRULE, sides=40):
    """Lists for one ferrule hanging from `cord_top` (soffit underside point) with its top at `top`, axis = unit
    vector pointing DOWN the ferrule.  Returns dict(metal=(v,f,uv), ring=(v,f,uv), cord=(v,f,uv), canopy=...)"""
    axis = Vector(axis).normalized()
    # frame: local -z along axis
    z = -axis
    x = Vector((1, 0, 0)) if abs(z.x) < 0.9 else Vector((0, 1, 0))
    y = z.cross(x).normalized()
    x = y.cross(z).normalized()
    M4 = Matrix(((x.x, y.x, z.x, top[0]), (x.y, y.y, z.y, top[1]), (x.z, y.z, z.z, top[2]), (0, 0, 0, 1)))
    R, L, ri, ro = F["radius"], F["length"], F["ring_in"], F["ring_out"]
    e = 0.0012          # edge round
    g = 0.0004          # turned groove depth
    prof = [
        (ro, -0.0010), (ro + 0.0006, 0.0), (R - e, 0.0), (R - e * 0.3, -e * 0.3), (R, -e),     # top rim, round
        (R, -0.014), (R - g, -0.0145), (R - g, -0.0155), (R, -0.016),                         # turned groove
        (R, -L + 0.006), (R - 0.0012, -L + 0.0012), (R - 0.0030, -L),                         # bottom chamfer
        (0.0156, -L), (0.0156, -L + 0.012),                                                   # bore lip
    ]
    metal = _lathe(prof, sides, M4)
    # centre boss through which the cord enters (metal), then the opal ring between boss and rim
    boss = _lathe([(0.0, 0.0030), (ri * 0.55, 0.0030), (ri, 0.0006), (ri, -0.0010)], sides, M4)
    ring = _lathe([(ri, -0.0010), (ro, -0.0010)], sides, M4)
    # cord: canopy point straight down to the boss top (cords hang plumb; the ferrule may tilt below it)
    ct = Vector(cord_top)
    cb = M4 @ Vector((0, 0, 0.0030))
    cl = (ct - cb).length
    cord = None
    if cl > 0.002:
        cd = (cb - ct).normalized()
        P = np.array([tuple(ct + cd * (cl * k / 6)) for k in range(7)])
        cord = tube_mesh(P, F["cord_r"], sides=10, spacing=0.01, caps=True)
    # canopy: low black disc on the underside
    cz = Matrix.Translation(ct)
    canopy = _lathe([(0.0, -F["canopy_h"]), (F["canopy_r"] - 0.002, -F["canopy_h"]),
                     (F["canopy_r"], -F["canopy_h"] + 0.002), (F["canopy_r"], -0.0005), (F["canopy_r"] + 0.0005, 0.0)],
                    sides, cz)
    return dict(metal=metal, boss=boss, ring=ring, cord=cord, canopy=canopy, M4=M4)


class _Acc:
    def __init__(self):
        self.v, self.f, self.uv, self.mi = [], [], [], []

    def add(self, part, mi):
        if part is None:
            return
        v, f, uv = part
        b = len(self.v)
        self.v += [tuple(p) for p in v]
        self.f += [tuple(i + b for i in face) for face in f]
        self.uv += list(uv)
        self.mi += [mi] * len(f)


# ==========================================================================================================
# 1. one loop
# ==========================================================================================================
def _loop_geometry(p0, p1, drop, ell, tilt0, tilt1, lean, rng, length=None):
    """Centre-line (world-ish local coords) of a loop whose ferrule bottoms are p0, p1 (3-vectors).
    tilt0/1: ferrule tilt in the loop plane (deg, + = splayed outward); lean: rotation of the loop plane about
    the p0-p1 chord (deg). Returns (points (n,3), length, dir0, dir1)."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    h = p1 - p0
    hx = np.array([h[0], h[1], 0.0])
    span = float(np.linalg.norm(hx))
    ex = hx / span if span > 1e-6 else np.array([1.0, 0.0, 0.0])
    dz = float(h[2])
    a0 = -90.0 - tilt0          # leave p0 going down, splayed away from p1
    a1 = 90.0 - tilt1           # arrive at p1 going up, splayed away from p0
    if length is None:
        length = length_for_drop(span, drop, dz=dz, ell=ell) if span > 1e-4 else 2 * drop
    pts2, res = solve_elastica(span, dz, length, ell=ell, m=120, a0=a0, a1=a1)
    P = p0[None, :] + pts2[:, 0:1] * ex[None, :] + pts2[:, 1:2] * np.array([0, 0, 1.0])[None, :]
    if abs(lean) > 1e-6:
        # rotate about the chord p0->p1
        ax = (p1 - p0) / max(np.linalg.norm(p1 - p0), 1e-9)
        R = np.array(Matrix.Rotation(math.radians(lean), 3, Vector(ax)))
        P = (P - p0) @ R.T + p0
    d0 = P[1] - P[0]
    d1 = P[-2] - P[-1]
    # reject non-physical branches (a curl / loop-the-loop): the tangent angle of a hanging U must turn
    # monotonically from the first clamp to the second, and stay well below the tube's kink curvature
    ang = np.unwrap(np.arctan2(np.diff(pts2[:, 1]), np.diff(pts2[:, 0])))
    dth = np.diff(ang)
    ds = length / (len(pts2) - 1)
    if dth.min() < -0.01 or (np.abs(dth) / ds).max() > 1.0 / 0.045 or res > 1e-6:
        res = float("inf")
    return P, length, d0 / np.linalg.norm(d0), d1 / np.linalg.norm(d1), res


def _loop_objects(name, P, d0, d1, cords, z_under, collection, parent, lit, tube_kw, gain, dk):
    """Make the tube object (with hidden inserts up into the ferrules) and the hardware object of one loop."""
    F = FERRULE
    d0v, d1v = np.asarray(d0), np.asarray(d1)
    # extend the tube up inside each ferrule (hidden) so the joint is a real insertion, not a butt
    ext0 = [P[0] - d0v * F["insert"] * k / 4 for k in range(4, 0, -1)]
    ext1 = [P[-1] - d1v * F["insert"] * k / 4 for k in range(1, 5)]
    C = np.vstack([ext0, P, ext1])
    r = tube_kw["diameter"] / 2
    v, f, uv = tube_mesh(C, r, sides=tube_kw["sides"], spacing=tube_kw["spacing"])
    tm = mat_tube(tube_kw["kelvin"], tube_kw["lm_per_m"], tube_kw["diameter"], lit=lit)
    tube = _mesh_obj(name + ".tube", v, f, [tm], collection, parent, uv=uv)
    tube["m8_gain"] = gain
    tube["m8_dk"] = dk
    tube["sfo_kind"] = "neon_flex_tube"
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1).sum()
    tube["sfo_length_m"] = float(seg)
    tube["sfo_lumens"] = float(seg * tube_kw["lm_per_m"] * gain) if lit else 0.0
    # hardware
    acc = _Acc()
    for end, d, cl in ((P[0], d0v, cords[0]), (P[-1], d1v, cords[1])):
        top = Vector(end) - Vector(d) * F["length"]
        cord_top = (top.x, top.y, z_under)
        parts = ferrule_parts(top, Vector(d), cord_top)
        acc.add(parts["metal"], 0)
        acc.add(parts["boss"], 0)
        acc.add(parts["ring"], 1)
        acc.add(parts["cord"], 2)
        acc.add(parts["canopy"], 3)
    mats = [mat_ferrule(), mat_ring(tube_kw["kelvin"], tube_kw["lm_per_m"], tube_kw["diameter"]) if lit
            else mat_matte("m8_ring_off", (0.8, 0.8, 0.78), 0.4),
            mat_matte("m8_cord_black", (0.012, 0.012, 0.012), 0.55), mat_black_satin()]
    hw = _mesh_obj(name + ".hardware", acc.v, acc.f, mats, collection, parent, mat_idx=acc.mi, uv=acc.uv,
                   sharp_deg=40)
    return tube, hw


def neon_loop(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, span=0.35, drop=0.55, dz=0.0,
              z_under=2.74, cord=(0.05, 0.05), ell=0.16, tilt=(0.0, 0.0), lean=0.0, lit=True, length=None,
              **tube_kw):
    """One pendant loop. `location` = soffit-underside point midway between the two canopies, projected to the
    floor (x, y, 0): the canopies sit at z_under. span = horizontal distance between the ferrules (along local
    +x), dz = height difference of the second ferrule bottom, cord = cord lengths (canopy -> ferrule top),
    drop = how far the lowest point hangs below the first ferrule bottom (ignored if `length` given).
    Returns the root Empty (children: <name>.tube, <name>.hardware)."""
    tk = dict(TUBE)
    tk.update(tube_kw)
    root = _root(f"m8_neon_loop.{seed:03d}", location, rotation_z, collection)
    F = FERRULE
    zb0 = z_under - cord[0] - F["length"]
    zb1 = z_under - cord[1] - F["length"] + dz
    p0 = (-span / 2, 0.0, zb0)
    p1 = (span / 2, 0.0, zb1)
    rng = random.Random(seed)
    P, L, d0, d1, res = _loop_geometry(p0, p1, drop, ell, tilt[0], tilt[1], lean, rng, length)
    _loop_objects(root.name, P, d0, d1, cord, z_under, collection, root, lit, tk, 1.0, 0.0)
    root["sfo_tube_length_m"] = L
    root["sfo_elastica_residual"] = res
    return root


# ==========================================================================================================
# 2. the field of ~40 loops
# ==========================================================================================================
def plan_loops(seed=8, length=SOFFIT["length"], depth=SOFFIT["depth"], z_under=SOFFIT["z_under"],
               outline=None, **kw):
    """Draw and solve the whole field, with collision rejection. Pure numpy (no bpy objects).
    Returns a list of dicts (p0, p1, P, d0, d1, cords, ell, gain, dk, length)."""
    Fp = dict(FIELD)
    Fp.update(kw)
    rng = random.Random(seed)
    F = FERRULE
    n = Fp["count"]
    x0, x1 = Fp["margin"], length - Fp["margin"]
    pitch = (x1 - x0) / n
    loops = []
    clouds = []
    ferrules = []
    r_t = TUBE["diameter"] / 2
    min_d = 2 * r_t + Fp["clearance"]
    inside = outline_contains(outline) if outline is not None else None
    for k in range(n):
        for attempt in range(Fp["tries"]):
            xc = x0 + (k + 0.5) * pitch + rng.uniform(-0.45, 0.45) * pitch
            band = rng.choice(Fp["y_bands"])
            yc = min(depth - 0.3, max(0.3, band + rng.gauss(0, Fp["y_jitter"])))
            # span: log-uniform; drop correlated with span (long loops are wide) + noise
            s_lo, s_hi = Fp["span"]
            span = math.exp(rng.uniform(math.log(s_lo), math.log(s_hi)))
            # drop follows the span (IMG_4989/4991: wide loops hang about as deep as they are wide)
            d_lo, d_hi = Fp["drop"]
            drop = span * rng.uniform(*Fp["drop_ratio"]) + rng.uniform(0.03, 0.16)
            drop = min(d_hi, max(d_lo, drop))
            if rng.random() < Fp["wild_frac"]:
                ang = math.radians(rng.uniform(35, 90)) * rng.choice((-1, 1))
            else:
                ang = math.radians(rng.gauss(0, Fp["angle_sd_deg"]))
            ex = np.array([math.cos(ang), math.sin(ang), 0.0])
            c0 = rng.uniform(*Fp["cord"])
            c1 = rng.uniform(*Fp["cord"]) if rng.random() < 0.7 else c0 + rng.uniform(-0.02, 0.02)
            c1 = min(max(c1, Fp["cord"][0]), Fp["cord"][1])
            zb0 = z_under - c0 - F["length"]
            zb1 = z_under - c1 - F["length"]
            p0 = np.array([xc, yc, 0.0]) - ex * span / 2
            p1 = np.array([xc, yc, 0.0]) + ex * span / 2
            p0[2], p1[2] = zb0, zb1
            if inside is not None and not (inside(p0[:2]) and inside(p1[:2])):
                continue
            if any(np.linalg.norm(p[:2] - q[:2]) < Fp["ferrule_gap"] for p in (p0, p1) for q in ferrules):
                continue
            ell = rng.uniform(*Fp["ell"])
            t0 = rng.gauss(0, Fp["tilt_deg"] / 2)
            t1 = rng.gauss(0, Fp["tilt_deg"] / 2)
            lean = rng.gauss(0, Fp["lean_deg"] / 2)
            drop_rel = drop + (zb0 - min(zb0, zb1))   # drop is measured from the higher... first ferrule
            P, L, d0, d1, res = _loop_geometry(p0, p1, drop_rel, ell, t0, t1, lean, rng)
            if P[:, 2].min() < z_under - 1.25 or not math.isfinite(res):
                continue
            Pc, _ = _resample(np.vstack([P[0] - d0 * F["length"], P, P[-1] - d1 * F["length"]]), 0.012)
            ok = True
            for C in clouds:
                # quick bbox reject first
                if (Pc[:, 0].min() > C[:, 0].max() + min_d or Pc[:, 0].max() < C[:, 0].min() - min_d or
                        Pc[:, 1].min() > C[:, 1].max() + min_d or Pc[:, 1].max() < C[:, 1].min() - min_d):
                    continue
                d = np.linalg.norm(Pc[:, None, :] - C[None, :, :], axis=2).min()
                # ferrule hardware is fatter than the tube
                if d < min_d + (F["radius"] - r_t):
                    ok = False
                    break
            if not ok:
                continue
            clouds.append(Pc)
            ferrules += [p0, p1]
            loops.append(dict(p0=p0, p1=p1, P=P, d0=d0, d1=d1, cords=(c0, c1), ell=ell, length=L, residual=res,
                              gain=1.0 + rng.uniform(-0.04, 0.04), dk=rng.uniform(-60, 60), angle=ang, span=span))
            break
    return loops


def outline_contains(poly):
    poly = np.asarray(poly, float)

    def inside(p):
        x, y = p
        c = False
        j = len(poly) - 1
        for i in range(len(poly)):
            xi, yi = poly[i]
            xj, yj = poly[j]
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi:
                c = not c
            j = i
        return c
    return inside


def loop_field(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=8, length=SOFFIT["length"],
               depth=SOFFIT["depth"], z_under=SOFFIT["z_under"], lit=True, r_start=SOFFIT["r_start"],
               r_end=SOFFIT["r_end"], tube=None, **field_kw):
    """~40 loops under a soffit footprint (see bar_soffit for the frame). Extra kwargs override FIELD
    (count, y_bands, span, drop, cord, ell, tilt_deg, lean_deg, angle_sd_deg, wild_frac, clearance ...).
    Returns the root Empty; root['sfo_total_lumens'] holds the field's flux."""
    tk = dict(TUBE)
    tk.update(tube or {})
    root = _root("m8_neon_loops", location, rotation_z, collection)
    out = soffit_outline(length, depth, r_start, r_end)
    inset = _offset_poly(out, -0.20)
    poly = np.vstack([inset, [[length - 0.2, 0.25], [0.2, 0.25]]])
    loops = plan_loops(seed, length, depth, z_under, outline=poly, **field_kw)
    total = 0.0
    for i, lp in enumerate(loops):
        t, hw = _loop_objects(f"m8_loop.{i:02d}", lp["P"], lp["d0"], lp["d1"], lp["cords"], z_under, collection,
                              root, lit, tk, lp["gain"], lp["dk"])
        total += t["sfo_lumens"]
    root["sfo_loop_count"] = len(loops)
    root["sfo_total_lumens"] = total
    root["sfo_kind"] = "neon_loop_field"
    return root


# ==========================================================================================================
# 3. the soffit
# ==========================================================================================================
def soffit_outline(length, depth, r_start, r_end, step=0.02):
    """Open plan path of the fascia: from the wall at x=0, out to the front (y=depth) round r_start, along the
    bar, round r_end, back to the wall at x=length. Points (n,2); outward normal is the LEFT of travel."""
    pts = []

    def line(a, b):
        a, b = np.asarray(a, float), np.asarray(b, float)
        L = np.linalg.norm(b - a)
        k = max(1, int(math.ceil(L / 0.25)))
        for i in range(k):
            pts.append(a + (b - a) * i / k)

    def arc(c, r, a0, a1):
        k = max(2, int(math.ceil(abs(a1 - a0) * r / step)))
        for i in range(k):
            a = a0 + (a1 - a0) * i / k
            pts.append(np.array([c[0] + r * math.cos(a), c[1] + r * math.sin(a)]))

    rs, re = max(r_start, 0.0), max(r_end, 0.0)
    line((0.0, 0.0), (0.0, depth - rs))
    if rs > 0:
        arc((rs, depth - rs), rs, math.pi, math.pi / 2)
    line((rs, depth), (length - re, depth))
    if re > 0:
        arc((length - re, depth - re), re, math.pi / 2, 0.0)
    line((length, depth - re), (length, 0.0))
    pts.append(np.array([length, 0.0]))
    out = [pts[0]]
    for p in pts[1:]:
        if np.linalg.norm(p - out[-1]) > 1e-6:
            out.append(p)
    return np.array(out)


def _normals2(P):
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    # corners: average is fine (path is G1 except at the wall ends)
    N = np.stack([-T[:, 1], T[:, 0]], axis=1)      # left of travel = outward
    return T, N


def _offset_poly(P, d):
    T, N = _normals2(P)
    return P + N * d


def _sweep_into(J, P2, s, section, z_fn, mat, piece, closed_section=True, cap=True, grain=True):
    """Sweep a 2D section [(o, z)] (o = outward offset from the path) along plan path P2 (n,2) with arc
    lengths s; writes faces + woodcraft attributes into Joinery J."""
    T, N = _normals2(P2)
    m = len(section)
    base = len(J.v)
    for i in range(len(P2)):
        for (o, z) in section:
            J.v.append((P2[i, 0] + N[i, 0] * o, P2[i, 1] + N[i, 1] * o, z))
    mi = J._mi(mat)
    jr = range(m) if closed_section else range(m - 1)
    for i in range(len(P2) - 1):
        for j in jr:
            j1 = (j + 1) % m
            idx = (base + i * m + j, base + i * m + j1, base + (i + 1) * m + j1, base + (i + 1) * m + j)
            J.f.append(idx[::-1])
            J.fm.append(mi)
            for (ii, jj) in ((i + 1, j), (i + 1, j1), (i, j1), (i, j)):
                o, z = section[jj]
                J.cg.extend((s[ii], z, abs(o)))
            J.fp.append(piece)
            J.fe.append(0.0)
            J.fd.extend((T[i, 0], T[i, 1], 0.0))
    if cap and closed_section:
        for i, flip in ((0, False), (len(P2) - 1, True)):
            idx = [base + i * m + j for j in range(m)]
            J.f.append(tuple(idx if not flip else idx[::-1]))
            J.fm.append(mi)
            for j in (range(m) if not flip else reversed(range(m))):
                o, z = section[j]
                J.cg.extend((z, o, s[i]))
            J.fp.append(piece)
            J.fe.append(1.0)
            J.fd.extend((0.0, 0.0, 1.0))


def _rounded_rect(o0, o1, z0, z1, r_out=0.0015, seg=2):
    """Closed section (o, z), CCW in (o, z), with the two OUTER (o = o1) corners eased."""
    pts = [(o0, z0)]
    for k in range(seg + 1):                       # bottom-outer corner
        a = -math.pi / 2 + (math.pi / 2) * k / seg
        pts.append((o1 - r_out + r_out * math.cos(a), z0 + r_out + r_out * math.sin(a)))
    for k in range(seg + 1):                       # top-outer corner
        a = (math.pi / 2) * k / seg
        pts.append((o1 - r_out + r_out * math.cos(a), z1 - r_out + r_out * math.sin(a)))
    pts.append((o0, z1))
    return pts


def bar_soffit(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=8, length=SOFFIT["length"],
               depth=SOFFIT["depth"], z_under=SOFFIT["z_under"], fascia_h=SOFFIT["fascia_h"],
               fascia_t=SOFFIT["fascia_t"], lip=SOFFIT["lip"], reveal=SOFFIT["reveal"], r_start=SOFFIT["r_start"],
               r_end=SOFFIT["r_end"], sheet=SOFFIT["sheet"], joint=SOFFIT["joint"], cove=True,
               cove_lm_per_m=SOFFIT["cove_lm_per_m"], cove_kelvin=SOFFIT["cove_kelvin"]):
    """The curved bar soffit: veneered fascia sheets (grain follows the curve), black backer, black shadow
    reveal, black satin underside, white pocket floor and an LED up-light cove behind the fascia upstand.
    Fascia: outer face on the outline, bottom at z_under - 0 (flush with the reveal), top at
    z_under + fascia_h; the soffit box top (pocket floor) is at z_under + fascia_h - lip.
    Returns the root Empty (children: .fascia (woodcraft attrs), .cove channel + lens)."""
    if WC is None:
        raise RuntimeError("woodcraft (sfo_club/lib) must be importable")
    root = _root("m8_bar_soffit", location, rotation_z, collection)
    P2 = soffit_outline(length, depth, r_start, r_end)
    seg = np.linalg.norm(np.diff(P2, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    S = s[-1]
    fas = mat_fascia()
    black = mat_black_satin()
    backer = mat_matte("m8_backer_black", (0.01, 0.01, 0.01), 0.9)
    white = WC.material("drywall_white") if WC else mat_matte("m8_white", (0.8, 0.8, 0.78))
    J = WC.Joinery()
    for m_ in (fas, black, backer, white):
        J._mi(m_.name)
    z0 = z_under
    z1 = z_under + fascia_h
    z_top = z1 - lip
    t = fascia_t
    rng = random.Random(seed)
    # --- veneer sheets (<= sheet long), separated by real joints over the black backer
    nsheet = max(1, int(math.ceil(S / sheet)))
    bounds = np.linspace(0, S, nsheet + 1)
    sec = _rounded_rect(-t, 0.0, z0, z1)
    for k in range(nsheet):
        a = bounds[k] + (joint / 2 if k else 0.0)
        b = bounds[k + 1] - (joint / 2 if k < nsheet - 1 else 0.0)
        ss = np.concatenate([[a], s[(s > a) & (s < b)], [b]])
        pts = np.stack([np.interp(ss, s, P2[:, 0]), np.interp(ss, s, P2[:, 1])], axis=1)
        _sweep_into(J, pts, ss, sec, None, fas.name, rng.random())
    # --- black backer behind the sheets (shows only in the joints) and the reveal return
    bk = [(-t - 0.012, z0 + reveal), (-t - 0.0005, z0 + reveal), (-t - 0.0005, z_top), (-t - 0.012, z_top)]
    _sweep_into(J, P2, s, bk, None, backer.name, 0.0)
    # --- shadow reveal: a 10 mm black channel between the fascia bottom and the underside panel
    inner = _offset_poly(P2, -(t + 0.012))
    rv = [(-t - 0.0005, z0 + reveal), (-t - 0.012, z0 + reveal)]
    _sweep_into(J, P2, s, rv, None, backer.name, 0.0, closed_section=False, cap=False)
    # --- underside panel and pocket floor: the footprint polygon (closed along the wall y = 0)
    for z, mname, flip in ((z0 + reveal, black.name, True), (z_top, white.name, False)):
        poly = inner
        bm = bmesh.new()
        vs = [bm.verts.new((p[0], p[1], z)) for p in poly]
        f = bm.faces.new(vs)
        bmesh.ops.triangulate(bm, faces=[f], quad_method="BEAUTY", ngon_method="EAR_CLIP")
        bm.normal_update()
        mi = J._mi(mname)
        base = len(J.v)
        for v in bm.verts:
            J.v.append(tuple(v.co))
        bm.verts.index_update()
        for f in bm.faces:
            idx = [v.index + base for v in f.verts]
            nz = f.normal.z
            if (nz > 0) == flip:
                idx = idx[::-1]
            J.f.append(tuple(idx))
            J.fm.append(mi)
            for i_ in idx:
                p = J.v[i_]
                J.cg.extend((p[0], p[1], 0.0))
            J.fp.append(0.0)
            J.fe.append(0.0)
            J.fd.extend((1.0, 0.0, 0.0))
        bm.free()
    ob = J.finish("m8_bar_soffit.fascia", collection=collection, smooth_angle=30.0, parent=root)
    ob["sfo_kind"] = "bar_soffit"
    # --- cove: LED channel on the pocket floor, 45 mm behind the fascia, tilted toward the room
    if cove and LP is not None:
        led = _offset_poly(P2, -(t + 0.045))[1:-1]
        path = [Vector((p[0], p[1], z_top)) for p in led]
        c = LP.cove_strip(path, lumens_per_m=cove_lm_per_m, kelvin=cove_kelvin, tilt_deg=25.0, closed=False,
                          name="m8_bar_soffit.cove", collection=_coll(collection))
        for o in (c["lens"], c["channel"]):
            o.parent = root
        root["sfo_cove_lumens"] = c["total_lumens"]
    root["sfo_outline_len"] = float(S)
    return root


# ==========================================================================================================
# 4. everything
# ==========================================================================================================
def build(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=8, lit=True, soffit=None, field=None,
          tube=None):
    """Soffit + loop field + cove under one root. soffit/field/tube: dicts overriding SOFFIT / FIELD / TUBE."""
    sp = dict(SOFFIT)
    sp.update(soffit or {})
    root = _root("m8_neon_bar", location, rotation_z, collection)
    so = bar_soffit((0, 0, 0), 0.0, collection, seed, **sp)
    so.parent = root
    keep = ("length", "depth", "z_under", "r_start", "r_end")
    fl = loop_field((0, 0, 0), 0.0, collection, seed, lit=lit, tube=tube, **{k: sp[k] for k in keep},
                    **(field or {}))
    fl.parent = root
    root["sfo_kind"] = "neon_bar"
    root["sfo_total_lumens"] = fl["sfo_total_lumens"]
    return root
