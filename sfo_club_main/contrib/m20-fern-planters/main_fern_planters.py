"""SFO Club main room - M20 fern-planters: every planted trough and pot in the dining / lounge room.

Builders (all follow the contract (location, rotation_z, collection, seed, **params) -> root Empty):

  ledge_trough(...)      the long fern trough on the white marble ledge behind the fireplace banquette (IMG_4978,
                         4976). Marble-clad planter box along any polyline/curve, Boston-fern crowns planted in a
                         staggered pot rhythm, long fronds arching up and draping over the marble front.
  bookcase_crown(...)    the fern crown on top of the cube bookcase's veneered plinth wall (IMG_4990). Liner + mixed
                         planting: Boston fern, a chartreuse fern cultivar, maidenhair, asparagus fern (plumosa) and a
                         few tall upright sword fronds. box=True adds a stand-in veneer box for stand-alone use
                         (M21 owns the real plinth wall).
  tall_planter_box(...)  the tall dark free-standing planter boxes in the dining room (IMG_4979): slate-blue
                         powder-coated steel, folded edges, a shadow reveal and a recessed kick plinth, topped with
                         ferns and asparagus fern.
  buffet_palm(...)       small potted parlour palm (Chamaedorea) in a white cylinder, for the buffet (IMG_4979).
  succulent_bowl(...)    a low white bowl of echeveria rosettes on a gravel top dressing (buffet).
  buffet_fern(...)       a small Boston fern in a white pot (plants_real.potted_fern, scaled to a buffet pot).

The plants are built with sfo_club/lib/plants_real.py (Q7): every Boston-fern rachis is an Euler elastica under its
own weight, with alternate veined, sori-bearing pinnae; maidenhair sprigs are plants_real.adiantum_sprig. What is
new here:
  * PathVessel: a collision solid for a straight or curved box trough (plants_real.Vessel is a solid of
    revolution), so fronds lying over the rim bend around the real lip and front face.
  * crown planting: fronds come from discrete crowns (nursery pots set into the trough, staggered in two rows),
    which gives the clumped rhythm the photos show, not an even hedge.
  * leaf variants: chartreuse cultivar and ageing (yellow-olive / brown-tipped) fronds, as copies of
    plant_real_leaf with re-tinted colours.
  * asparagus fern (Asparagus setaceus): wiry zig-zag stems with flat lacy sprays of needle cladodes.
  * parlour palm fronds and echeveria rosettes for the buffet pots.
  * moss/soil strip for box troughs, white marble with veining, powder-coated steel, veneer stand-in.

Frame: metres, z up. Each builder's location is the floor point (or, for buffet pots, the counter point) under its
origin. Troughs run along local +x from the origin unless `path` is given.
"""
import math
import random

import numpy as np
import bpy
from mathutils import Vector, noise

import assets as A
import decor as D
import plants_real as PR
from assets import TAU, MB, _link

PR_KINDS = (PR.KIND_FERN, PR.KIND_MAIDEN, PR.KIND_YOUNG, PR.KIND_MOSS, PR.KIND_PEARL)
KIND_PLAIN = 5.0        # leaf_kind no plants_real material branch reacts to (no sori, no tint boosts)


# ==========================================================================================================
# helpers
# ==========================================================================================================
def _root(name, location, rotation_z, collection):
    prev = A._TARGET
    if collection is not None:
        A._TARGET = collection
    e = A._root(name)
    A._TARGET = prev
    e.location = location
    e.rotation_euler = (0, 0, rotation_z)
    return e


class _Into:
    """Context: route assets._link into a collection."""

    def __init__(self, coll):
        self.coll = coll

    def __enter__(self):
        self.prev = A._TARGET
        if self.coll is not None:
            A._TARGET = self.coll

    def __exit__(self, *a):
        A._TARGET = self.prev


def _densify(path, step=0.05, smooth=False):
    """Polyline (list of (x, y)) -> dense (n, 2) array. smooth=True: Catmull-Rom through the points."""
    P = np.array(path, float)
    if smooth and len(P) > 2:
        P = np.array([(v.x, v.y) for v in A.catmull([Vector((x, y, 0)) for x, y in P], seg=24)])
    out = [P[0]]
    for a, b in zip(P[:-1], P[1:]):
        n = max(1, int(math.ceil(np.linalg.norm(b - a) / step)))
        for k in range(1, n + 1):
            out.append(a + (b - a) * k / n)
    return np.array(out)


class PathVessel:
    """Collision solid of a box trough swept along a horizontal polyline (local xy).
    Section: outer half-width `wo` (lateral, both sides), rim at `rim_z`, inner half-width `wi`.
    collide(P, m) pushes points out of the solid grown by m: sideways off the faces, or up onto the rim top.
    back_d: optional vertical plane at lateral offset +back_d (a glass rail / wall behind the trough)."""

    def __init__(self, path, wo, wi, rim_z, bottom_z=-10.0, back_d=None):
        self.P = _densify(path, 0.02)
        seg = np.diff(self.P, axis=0)
        self.seglen = np.linalg.norm(seg, axis=1)
        self.T = seg / self.seglen[:, None]
        self.Nrm = np.stack([-self.T[:, 1], self.T[:, 0]], 1)     # left normal: +d side
        self.cum = np.concatenate([[0], np.cumsum(self.seglen)])
        self.length = self.cum[-1]
        self.wo, self.wi, self.rim_z, self.bottom_z, self.back_d = wo, wi, rim_z, bottom_z, back_d
        # compatibility with plants_real.Vessel (used by some helpers)
        self.in_r = wi

    def frame(self, XY):
        """XY (n,2) -> (s along, d lateral, seg index)."""
        A0 = self.P[:-1]
        rel = XY[:, None, :] - A0[None, :, :]
        t = np.clip(np.einsum("nsk,sk->ns", rel, self.T), 0, self.seglen[None, :])
        foot = A0[None] + t[..., None] * self.T[None]
        dist = np.linalg.norm(XY[:, None, :] - foot, axis=2)
        k = np.argmin(dist, axis=1)
        idx = np.arange(len(XY))
        d = np.einsum("nk,nk->n", XY - foot[idx, k], self.Nrm[k])
        s = self.cum[k] + t[idx, k]
        return s, d, k

    def at(self, s, d):
        """(s, d) -> XY and the lateral normal there."""
        s = np.clip(np.asarray(s, float), 0, self.length)
        k = np.clip(np.searchsorted(self.cum, s, side="right") - 1, 0, len(self.T) - 1)
        base = self.P[k] + self.T[k] * (s - self.cum[k])[..., None]
        return base + self.Nrm[k] * np.asarray(d, float)[..., None], self.Nrm[k], self.T[k]

    def collide(self, P, m):
        sh = P.shape
        Q = P.reshape(-1, 3)
        s, d, k = self.frame(Q[:, :2])
        z = Q[:, 2]
        ad = np.abs(d)
        inside_len = (s > 1e-4) & (s < self.length - 1e-4)
        mouth = (ad < self.wi - m) & (z > self.rim_z - 0.05)
        hit = inside_len & (ad < self.wo + m) & (z < self.rim_z + m) & (z > self.bottom_z) & ~mouth
        da = self.wo + m - ad
        db = self.rim_z + m - z
        up = hit & ((db < da) | (ad < self.wi))
        side = hit & ~up
        sgn = np.where(d >= 0, 1.0, -1.0)
        push = np.where(side, da * sgn, 0.0)
        Q[:, :2] += self.Nrm[k] * push[:, None]
        Q[:, 2] = np.where(up, self.rim_z + m, z)
        if self.back_d is not None:
            s2, d2, k2 = self.frame(Q[:, :2])
            over = d2 > self.back_d - m
            Q[over, :2] -= self.Nrm[k2[over]] * (d2[over] - (self.back_d - m))[:, None]
        P[...] = Q.reshape(sh)
        return hit


# ==========================================================================================================
# materials
# ==========================================================================================================
def _variant_leaf(name, front, back, trans, dust=None):
    """Copy plant_real_leaf with new front/back/translucency colours (linear RGB)."""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    base = PR.mat("plant_real_leaf")
    m = base.copy()
    m.name = name
    F0, B0, T0 = (0.026, 0.078, 0.008), (0.050, 0.110, 0.024), (0.30, 0.42, 0.04)
    for n in m.node_tree.nodes:
        if n.bl_idname != "ShaderNodeMix":
            continue
        for i in (6, 7):
            s = n.inputs[i]
            if s.is_linked:
                continue
            v = tuple(s.default_value)[:3]
            for old, new in ((F0, front), (B0, back), (T0, trans)):
                if max(abs(a - b) for a, b in zip(v, old)) < 1e-4:
                    s.default_value = tuple(new) + (1.0,)
    m.diffuse_color = tuple(front) + (1.0,)
    return m


def _principled(name, color, rough=0.5, sss=0.0, coat=0.0, spec=0.5, trans=0.0):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m, None, None
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = tuple(color) + (1,)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Specular IOR Level"].default_value = spec
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (0.4, 0.8, 0.2)
        b.inputs["Subsurface Scale"].default_value = 0.004
    if coat:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.25
    if trans:
        b.inputs["Transmission Weight"].default_value = trans
    m.diffuse_color = tuple(color) + (1,)
    return m, nt, b


def _mat_marble(name="m20_marble_white"):
    """Honed white marble (Carrara-like): warm white body, soft grey cloud, wandering thin dark veins
    (domain-warped wave), faint golden secondary veins, honed (rough 0.22) with a fine sparkle of calcite grains.
    Object space, metres."""
    m, nt, b = _principled(name, (0.82, 0.80, 0.77), rough=0.22, sss=0.15)
    if nt is None:
        return m
    N, L = nt.nodes, nt.links
    tc = N.new("ShaderNodeTexCoord")
    warp = N.new("ShaderNodeTexNoise"); warp.inputs["Scale"].default_value = 1.6; warp.inputs["Detail"].default_value = 6
    warp.inputs["Roughness"].default_value = 0.6
    L.new(tc.outputs["Object"], warp.inputs["Vector"])
    vec = N.new("ShaderNodeVectorMath"); vec.operation = "MULTIPLY_ADD"
    L.new(warp.outputs["Color"], vec.inputs[0]); vec.inputs[1].default_value = (0.35, 0.35, 0.35)
    L.new(tc.outputs["Object"], vec.inputs[2])
    wave = N.new("ShaderNodeTexWave"); wave.inputs["Scale"].default_value = 2.2
    wave.inputs["Distortion"].default_value = 9.0; wave.inputs["Detail"].default_value = 8
    wave.inputs["Detail Roughness"].default_value = 0.62
    wave.bands_direction = "DIAGONAL"
    L.new(vec.outputs[0], wave.inputs["Vector"])
    vr = N.new("ShaderNodeMapRange"); vr.inputs[1].default_value = 0.0; vr.inputs[2].default_value = 0.045
    vr.inputs[3].default_value = 1.0; vr.inputs[4].default_value = 0.0
    L.new(wave.outputs["Fac"], vr.inputs[0])
    cloud = N.new("ShaderNodeTexNoise"); cloud.inputs["Scale"].default_value = 3.0; cloud.inputs["Detail"].default_value = 4
    L.new(tc.outputs["Object"], cloud.inputs["Vector"])
    cr = N.new("ShaderNodeMapRange"); cr.inputs[1].default_value = 0.45; cr.inputs[2].default_value = 0.75
    L.new(cloud.outputs["Fac"], cr.inputs[0])
    mix1 = N.new("ShaderNodeMix"); mix1.data_type = "RGBA"
    L.new(cr.outputs[0], mix1.inputs[0])
    mix1.inputs[6].default_value = (0.84, 0.82, 0.79, 1); mix1.inputs[7].default_value = (0.66, 0.66, 0.66, 1)
    mixv = N.new("ShaderNodeMix"); mixv.data_type = "RGBA"
    vm = N.new("ShaderNodeMath"); vm.operation = "MULTIPLY"; vm.inputs[1].default_value = 0.45
    L.new(vr.outputs[0], vm.inputs[0]); L.new(vm.outputs[0], mixv.inputs[0])
    L.new(mix1.outputs[2], mixv.inputs[6]); mixv.inputs[7].default_value = (0.38, 0.38, 0.39, 1)
    L.new(mixv.outputs[2], b.inputs["Base Color"])
    # calcite sparkle: tiny roughness dips
    sp = N.new("ShaderNodeTexVoronoi"); sp.inputs["Scale"].default_value = 900
    L.new(tc.outputs["Object"], sp.inputs["Vector"])
    spr = N.new("ShaderNodeMapRange"); spr.inputs[1].default_value = 0.0; spr.inputs[2].default_value = 0.08
    spr.inputs[3].default_value = 0.08; spr.inputs[4].default_value = 0.24
    L.new(sp.outputs["Distance"], spr.inputs[0]); L.new(spr.outputs[0], b.inputs["Roughness"])
    return m


def _mat_powdercoat(name="m20_powder_slate", color=(0.030, 0.042, 0.052)):
    """Fine-texture powder coat on steel, deep slate blue-grey (IMG_4979 box). Orange-peel bump, satin sheen,
    slightly glossier where hands never touch, a faint dust film on the top edges is done by the leaves."""
    m, nt, b = _principled(name, color, rough=0.42, spec=0.5)
    if nt is None:
        return m
    N, L = nt.nodes, nt.links
    tc = N.new("ShaderNodeTexCoord")
    op = N.new("ShaderNodeTexNoise"); op.inputs["Scale"].default_value = 420; op.inputs["Detail"].default_value = 3
    L.new(tc.outputs["Object"], op.inputs["Vector"])
    bump = N.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.12; bump.inputs["Distance"].default_value = 0.0004
    L.new(op.outputs["Fac"], bump.inputs["Height"]); L.new(bump.outputs["Normal"], b.inputs["Normal"])
    sm = N.new("ShaderNodeTexNoise"); sm.inputs["Scale"].default_value = 6
    L.new(tc.outputs["Object"], sm.inputs["Vector"])
    rr = N.new("ShaderNodeMapRange"); rr.inputs[3].default_value = 0.36; rr.inputs[4].default_value = 0.50
    L.new(sm.outputs["Fac"], rr.inputs[0]); L.new(rr.outputs[0], b.inputs["Roughness"])
    return m


def _mat_liner(name="m20_liner_black"):
    return _principled(name, (0.012, 0.012, 0.012), rough=0.55)[0]


def _mat_veneer(name="m20_veneer_standin"):
    """Stand-in for M21's veneer (only used with box=True): pale rift oak, vertical grain."""
    try:
        import woodcraft as W  # noqa: F401
        mm = A.mat("wood_slat_oak")
        if mm is not None:
            return mm
    except Exception:
        pass
    return _principled(name, (0.42, 0.27, 0.16), rough=0.45)[0]


def _mat_plumosa(name="m20_plumosa"):
    """Asparagus fern cladodes: bright fresh green, thin and translucent, matte-satin."""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    b = N["Principled BSDF"]
    out = N["Material Output"]
    attr = N.new("ShaderNodeAttribute"); attr.attribute_type = "GEOMETRY"; attr.attribute_name = "leaf_rand"
    ramp = N.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.040, 0.105, 0.012, 1)
    ramp.color_ramp.elements[1].color = (0.085, 0.170, 0.020, 1)
    L.new(attr.outputs["Fac"], ramp.inputs[0])
    L.new(ramp.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.5
    tr = N.new("ShaderNodeBsdfTranslucent")
    tr.inputs["Color"].default_value = (0.25, 0.42, 0.05, 1)
    mx = N.new("ShaderNodeMixShader"); mx.inputs[0].default_value = 0.3
    L.new(b.outputs[0], mx.inputs[1]); L.new(tr.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], out.inputs[0])
    m.diffuse_color = (0.06, 0.14, 0.02, 1)
    return m


def _mat_echeveria(name="m20_echeveria"):
    """Echeveria leaf: glaucous blue-green body under a waxy bloom (high roughness sheen), blushing pink-red at the
    tips and margins, subsurface through the fleshy leaf. Reads leaf_t (0 base .. 1 tip) and leaf_rand."""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    b = N["Principled BSDF"]
    t = N.new("ShaderNodeAttribute"); t.attribute_type = "GEOMETRY"; t.attribute_name = "leaf_t"
    uv = N.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"
    sep = N.new("ShaderNodeSeparateXYZ"); L.new(uv.outputs["UV"], sep.inputs[0])
    # tip blush: u along the leaf
    blush = N.new("ShaderNodeMapRange"); blush.inputs[1].default_value = 0.86; blush.inputs[2].default_value = 1.0
    L.new(sep.outputs["X"], blush.inputs[0])
    body = N.new("ShaderNodeMix"); body.data_type = "RGBA"
    L.new(t.outputs["Fac"], body.inputs[0])
    body.inputs[6].default_value = (0.13, 0.24, 0.22, 1)   # outer leaves: dusty blue-green
    body.inputs[7].default_value = (0.22, 0.33, 0.25, 1)   # inner: paler
    tip = N.new("ShaderNodeMix"); tip.data_type = "RGBA"
    L.new(blush.outputs[0], tip.inputs[0]); L.new(body.outputs[2], tip.inputs[6])
    tip.inputs[7].default_value = (0.42, 0.14, 0.15, 1)
    L.new(tip.outputs[2], b.inputs["Base Color"])
    L.new(tip.outputs[2], b.inputs["Subsurface Radius"]) if False else None
    b.inputs["Roughness"].default_value = 0.62
    b.inputs["Sheen Weight"].default_value = 0.5
    b.inputs["Sheen Tint"].default_value = (0.8, 0.85, 0.9, 1)
    b.inputs["Subsurface Weight"].default_value = 0.3
    b.inputs["Subsurface Radius"].default_value = (0.35, 0.6, 0.4)
    b.inputs["Subsurface Scale"].default_value = 0.003
    m.diffuse_color = (0.25, 0.36, 0.28, 1)
    return m


def _mat_palm(name="m20_palm_leaf"):
    """Chamaedorea leaflets: mid green, smooth, glossier than fern, no sori."""
    return _variant_leaf(name, (0.030, 0.090, 0.012), (0.060, 0.125, 0.030), (0.32, 0.45, 0.05))


def _mat_cane(name="m20_palm_cane"):
    return _principled(name, (0.10, 0.16, 0.05), rough=0.45)[0]


def _mat_gravel(name="m20_gravel"):
    """Small river gravel top dressing: per-stone tint from object-space cells."""
    m, nt, b = _principled(name, (0.45, 0.43, 0.40), rough=0.6)
    if nt is None:
        return m
    N, L = nt.nodes, nt.links
    tc = N.new("ShaderNodeTexCoord")
    v = N.new("ShaderNodeTexVoronoi"); v.inputs["Scale"].default_value = 90
    L.new(tc.outputs["Object"], v.inputs["Vector"])
    r = N.new("ShaderNodeValToRGB")
    r.color_ramp.elements[0].color = (0.22, 0.21, 0.19, 1)
    r.color_ramp.elements[1].color = (0.62, 0.60, 0.56, 1)
    L.new(v.outputs["Color"], r.inputs[0]); L.new(r.outputs[0], b.inputs["Base Color"])
    return m


LEAF_VARIANTS = {
    # name: (front, back, translucency) linear RGB
    "m20_leaf_gold": ((0.120, 0.200, 0.010), (0.150, 0.230, 0.040), (0.55, 0.62, 0.06)),     # chartreuse cultivar
    "m20_leaf_aged": ((0.080, 0.085, 0.012), (0.110, 0.100, 0.030), (0.45, 0.40, 0.05)),     # yellow-olive, ageing
    "m20_leaf_brown": ((0.090, 0.045, 0.012), (0.100, 0.060, 0.020), (0.35, 0.18, 0.04)),    # dry, crisp
    "m20_leaf_fresh": ((0.040, 0.110, 0.012), (0.065, 0.140, 0.030), (0.34, 0.48, 0.05)),    # lighter Boston
}

_MATS = {"m20_marble_white": _mat_marble, "m20_powder_slate": _mat_powdercoat, "m20_liner_black": _mat_liner,
         "m20_veneer_standin": _mat_veneer, "m20_plumosa": _mat_plumosa, "m20_echeveria": _mat_echeveria,
         "m20_palm_leaf": _mat_palm, "m20_palm_cane": _mat_cane, "m20_gravel": _mat_gravel}


def mat(name):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    if name in LEAF_VARIANTS:
        return _variant_leaf(name, *LEAF_VARIANTS[name])
    if name in _MATS:
        return _MATS[name](name)
    return PR.mat(name)


def install():
    """plants_real.install() (which installs decor) and register this module's materials with plants_real.mat,
    so Acc.finish resolves them."""
    PR.install()
    for k in list(_MATS) + list(LEAF_VARIANTS):
        PR._MATS[k] = (lambda nm: (lambda _n: mat(nm)))(k)
    A.BUILDERS.update(BUILDERS)
    A.INFO.update(INFO)
    return A


# ==========================================================================================================
# acc helpers: re-material the leaves of the last frond
# ==========================================================================================================
def _mark(acc):
    return len(acc.fa["mat"])


def _remat(acc, mark, new_mat, only="plant_real_leaf"):
    if new_mat is None:
        return
    if only not in acc.mats:
        return
    oi = acc.mats.index(only)
    ni = acc.mi(new_mat)
    for i in range(mark, len(acc.fa["mat"])):
        a = acc.fa["mat"][i]
        a[a == oi] = ni


def _set_kind(acc, mark, kind):
    for i in range(mark, len(acc.fa["leaf_kind"])):
        acc.fa["leaf_kind"][i][:] = kind


# ==========================================================================================================
# new species: asparagus fern, parlour palm, echeveria
# ==========================================================================================================
def plumosa_spray(acc, rng, base, az, L, e0, alpha, vessel, rand, density=1.0):
    """Asparagus setaceus: a wiry, slightly zig-zag main stem (elastica), alternate side branchlets held nearly
    horizontal in one plane, each carrying whorled clusters of 3-12 needle cladodes (4-7 mm), giving the flat,
    lacy, triangular 'fern' sprays."""
    x, z = PR.elastica(L, e0, rng.uniform(0.3, 0.9), alpha, n=30, load=lambda s: 0.5 + 0.5 * (1 - s))
    P = PR._place_frond(base, az, x, z, rng.uniform(-0.15, 0.15) * L)
    if vessel is not None:
        vessel.collide(P, 0.004)
    P, Lr = PR._resample(P, 40)
    # zig-zag: small alternating kinks at branch nodes
    side = np.array([-math.sin(az), math.cos(az), 0.0])
    T, B, N = PR._frames_np(P, side)
    kink = 0.004 * np.sin(np.arange(len(P)) * math.pi / 2.0)
    P = P + B * kink[:, None]
    PR.tube(acc, P, side, 0.0011, 0.0004, "plant_real_stem", rand, KIND_PLAIN, sides=4)
    nr = np.random.default_rng(rng.randrange(1 << 30))
    nb = int(32 * density * Lr / 0.35) + 6
    roots, dirs, Ls, nrms = [], [], [], []
    for q in range(nb):
        t = 0.18 + 0.8 * q / max(nb - 1, 1)
        k = int(t * (len(P) - 1))
        sg = 1 if q % 2 else -1
        bl = Lr * 0.22 * (1.0 - 0.8 * t) * nr.uniform(0.8, 1.15) + 0.012
        flat = N[k] if N[k][2] > 0 else -N[k]
        bdir = PR._nrm(B[k] * sg + T[k] * 0.55 - flat * 0.05)
        pts = P[k][None] + np.linspace(0, 1, 6)[:, None] * bl * bdir[None] \
            - np.array([0, 0, 1.0])[None] * (np.linspace(0, 1, 6) ** 2 * bl * 0.18)[:, None]
        PR.tube(acc, pts, flat, 0.00045, 0.0002, "plant_real_stem", rand, KIND_PLAIN, sides=3)
        # needle clusters along the branchlet (and a few on the main stem)
        ncl = max(3, int(bl / 0.0032))
        for j in range(ncl):
            u = (j + 0.5) / ncl
            c = pts[0] + (pts[-1] - pts[0]) * u - np.array([0, 0, 1.0]) * (u ** 2 * bl * 0.18)
            nn = int(nr.integers(6, 14))
            ang = nr.uniform(-1.25, 1.25, nn)
            ln = nr.uniform(0.0045, 0.0075, nn) * (1.05 - 0.35 * u)
            perp = np.cross(flat, bdir)
            d = PR._nrm(np.cos(ang)[:, None] * perp[None] * np.sign(nr.uniform(-1, 1, nn))[:, None]
                        + np.sin(ang)[:, None] * bdir[None] + flat[None] * nr.uniform(-0.25, 0.35, nn)[:, None])
            roots.append(np.repeat(c[None], nn, 0)); dirs.append(d); Ls.append(ln)
            nrms.append(np.repeat(flat[None], nn, 0))
    if not roots:
        return P
    R0, Dd, Ln, Nm = np.concatenate(roots), np.concatenate(dirs), np.concatenate(Ls), np.concatenate(nrms)
    n = len(R0)
    w = 0.0008
    sd = PR._nrm(np.cross(Dd, Nm))
    tip = R0 + Dd * Ln[:, None] - np.array([0, 0, 1.0]) * (Ln * 0.08)[:, None]
    mid = R0 + Dd * (Ln * 0.5)[:, None]
    V = np.stack([R0 - sd * w * 0.4, R0 + sd * w * 0.4, mid + sd * w * 0.5, tip, mid - sd * w * 0.5], 1).reshape(-1, 3)
    Fq = PR._batch_faces(np.array([[0, 1, 2, 4]]), n, 5)
    Ft = PR._batch_faces(np.array([[4, 2, 3]]), n, 5)
    rr = np.clip(rand + nr.normal(0, 0.15, n), 0, 1).astype(np.float32)
    acc.add(V, Fq, np.broadcast_to(np.array([[0, 0], [0, 1], [0.5, 1], [0.5, 0]], float), (n, 4, 2)),
            "m20_plumosa", rr, 0.5, KIND_PLAIN)
    b0 = acc.nv - len(V)
    acc.add_faces(Ft + b0, np.broadcast_to(np.array([[0.5, 0], [0.5, 1], [1, 0.5]], float), (n, 3, 2)),
                  "m20_plumosa", rr, 0.9, KIND_PLAIN)
    return P


def palm_frond(acc, rng, base, az, L, e0, alpha, rand, detail=2):
    """Chamaedorea elegans frond: a green petiole/rachis arching out (elastica), 9-15 pairs of sub-opposite
    lanceolate leaflets (narrow, long-acuminate, drooping tips)."""
    x, z = PR.elastica(L, e0, rng.uniform(0.2, 0.5), alpha, n=30, load=lambda s: 0.4 + np.clip(s / 0.3, 0, 1))
    P = PR._place_frond(base, az, x, z, rng.uniform(-0.1, 0.1) * L)
    P, Lr = PR._resample(P, 36)
    side = np.array([-math.sin(az), math.cos(az), 0.0])
    T, B, N = PR._frames_np(P, side)
    PR.tube(acc, P, side, 0.0026, 0.0008, "m20_palm_cane", rand, KIND_PLAIN, sides=6)
    nr = np.random.default_rng(rng.randrange(1 << 30))
    npair = rng.randint(9, 14)
    ts = 0.30 + 0.68 * (np.arange(npair) / max(npair - 1, 1))
    pts, dvs, nrms, Tts, Lp, W, tp = [], [], [], [], [], [], []
    for sgn in (-1, 1):
        t = np.clip(ts + sgn * 0.012 + nr.normal(0, 0.008, npair), 0, 0.99)
        k = (t * (len(P) - 1)).astype(int)
        shape = np.sin(np.clip((t - 0.25) / 0.78, 0.05, 1) * math.pi) ** 0.6
        lp = L * 0.42 * (0.45 + 0.55 * shape) * nr.uniform(0.9, 1.08, npair)
        phi = np.radians(40 + 25 * t + nr.uniform(-6, 6, npair))
        Nk = N[k]
        Nk = np.where(Nk[:, 2:3] < 0, -Nk, Nk)
        dv = B[k] * (sgn * np.cos(phi))[:, None] + T[k] * np.sin(phi)[:, None] + Nk * 0.12
        pts.append(P[k]); dvs.append(dv); nrms.append(Nk); Tts.append(T[k]); Lp.append(lp)
        W.append(lp * nr.uniform(0.11, 0.135, npair)); tp.append(t)
    p, dv, nm, Tt = map(np.concatenate, (pts, dvs, nrms, Tts))
    Lp, W, tp = np.concatenate(Lp), np.concatenate(W), np.concatenate(tp)
    mark = _mark(acc)
    PR.pinnae(acc, p, dv, nm, Tt, Lp, W, np.full(len(p), rand), tp, sag=nr.uniform(0.22, 0.38, len(p)),
              fold=np.full(len(p), 0.12), kind=KIND_PLAIN, detail=detail, crenate=0.0, auricle=0.0,
              wave_ph=nr.uniform(0, TAU, len(p)), mat_name="m20_palm_leaf")
    return P


def echeveria_rosette(acc, rng, center, R, nleaves=None, rand=0.5, open_=0.55):
    """Phyllotactic rosette (137.5 deg) of fleshy spatulate leaves: thick at the base, flat-topped, keeled
    underneath, a short acute mucro at the tip. Outer leaves larger and flatter, inner ones cupped up."""
    nleaves = nleaves or rng.randint(26, 38)
    nu, nv = 9, 7
    us = np.linspace(0, 1, nu)
    vs = np.linspace(-1, 1, nv)
    ga = math.radians(137.508)
    for i in range(nleaves):
        f = 1 - i / nleaves                         # 1 outer .. 0 inner
        az = i * ga + rng.uniform(-0.05, 0.05)
        Ll = R * (0.35 + 0.65 * f ** 0.8)
        Wl = Ll * rng.uniform(0.40, 0.48)
        th = Ll * 0.20
        elev = math.radians(8 + (1 - f) * 62) * (1.4 - open_)
        d = np.array([math.cos(az), math.sin(az), 0.0])
        sdv = np.array([-math.sin(az), math.cos(az), 0.0])
        # leaf centreline rises with elevation, tips curl up slightly
        dirv = d * math.cos(elev) + np.array([0, 0, 1.0]) * math.sin(elev)
        nrm = np.cross(sdv, dirv)
        nrm = nrm if nrm[2] > 0 else -nrm
        # spatulate outline: widest at 0.65, mucronate tip
        hw = np.sin(np.clip(us, 0, 1) * math.pi * 0.78 + 0.25) * (1 - np.clip((us - 0.82) / 0.18, 0, 1) ** 1.3)
        hw = np.maximum(hw, 0.02) * (0.55 + 0.45 * np.clip(us / 0.5, 0, 1))
        thick = th * (1 - 0.7 * us)
        Vt, Vb = [], []
        for a, u in enumerate(us):
            curl = 0.25 * Ll * u ** 3 * (0.4 + 0.6 * f)
            for b_, v in enumerate(vs):
                cup = 0.18 * Wl * v * v * (0.3 + (1 - f))
                pc = center + dirv * (u * Ll) + nrm * (curl + cup) + sdv * (v * hw[a] * Wl * 0.5)
                Vt.append(pc + nrm * thick[a] * 0.35 * (1 - v * v))
                Vb.append(pc - nrm * thick[a] * (0.65 * (1 - abs(v)) ** 0.7 + 0.05))
        Vt, Vb = np.array(Vt), np.array(Vb)
        V = np.concatenate([Vt, Vb])
        F = PR._grid_faces(nu, nv)
        Fb = F[:, ::-1] + nu * nv
        # edges: join top and bottom along both margins and the tip
        ed = []
        for a in range(nu - 1):
            for b_ in (0, nv - 1):
                t0, t1 = a * nv + b_, (a + 1) * nv + b_
                q = (t0, t1, t1 + nu * nv, t0 + nu * nv)
                ed.append(q if b_ == 0 else q[::-1])
        a = nu - 1
        for b_ in range(nv - 1):
            t0, t1 = a * nv + b_, a * nv + b_ + 1
            ed.append((t0, t1, t1 + nu * nv, t0 + nu * nv))
        Fall = np.concatenate([F, Fb, np.array(ed)])
        uu, vv = np.meshgrid(us, (vs + 1) / 2, indexing="ij")
        uv = np.stack([uu, vv], -1).reshape(-1, 2)
        uv = np.concatenate([uv, uv])
        acc.add(V, Fall, uv[Fall], "m20_echeveria", rand, 1 - f, KIND_PLAIN)


# ==========================================================================================================
# trough geometry
# ==========================================================================================================
def _sweep_section(mb, path_xy, section, m):
    """Sweep a closed (d, z) section along a horizontal path (dense (n,2)). d = lateral offset (+ = left)."""
    pts = [Vector((x, y, 0.0)) for x, y in path_xy]
    # MB.sweep frames: B ~ side (projected), N = T x B. With side = +z: B = up, N = T x up = right. We want
    # (u, v) = (z, -d) so that the section's d is to the left.
    sec = [(z, -d) for d, z in section]
    return mb.sweep(pts, sec, m, side=(0, 0, 1), cap=True, closed=True)


def _u_section(wo, wall, z0, z1, floor_t, lip_r=0.0):
    """Closed U-shaped trough section (d, z), CCW-ish: outer walls up to the rim, inner cavity down to floor."""
    wi = wo - wall
    pts = [(-wo, z0), (wo, z0), (wo, z1 - lip_r)]
    if lip_r > 0:
        for k in range(1, 4):
            a = math.pi / 2 * k / 4
            pts.append((wo - lip_r + lip_r * math.cos(a), z1 - lip_r + lip_r * math.sin(a)))
    pts += [(wi, z1), (wi, z0 + floor_t), (-wi, z0 + floor_t), (-wi, z1)]
    if lip_r > 0:
        for k in range(1, 4):
            a = math.pi / 2 + math.pi / 2 * k / 4
            pts.append((-wo + lip_r + lip_r * math.cos(a), z1 - lip_r + lip_r * math.sin(a)))
    pts.append((-wo, z1 - lip_r))
    return pts


def _moss_strip(acc, rng, vessel, z, sprigs_per_m2=9000, mat_name="plant_real_moss"):
    """Sheet-moss cushion strip filling the trough mouth (noise-displaced), plus fibrous sprigs."""
    wi = vessel.wi * 0.985
    L = vessel.length
    ns = max(4, int(L / 0.02))
    nv = max(5, int(2 * wi / 0.02))
    s = np.linspace(0.005, L - 0.005, ns)
    d = np.linspace(-wi, wi, nv)
    S, Dd = np.meshgrid(s, d, indexing="ij")
    XY, _, _ = vessel.at(S.ravel(), Dd.ravel())
    off = rng.uniform(0, 100)
    h = np.array([0.008 * noise.noise(Vector((x * 12 + off, y * 12, 0.3)))
                  + 0.004 * noise.noise(Vector((x * 45, y * 45 + off, 1.7))) for x, y in XY])
    edge = np.abs(Dd.ravel()) / wi
    Z = z + 0.008 + h - 0.006 * edge ** 6
    V = np.concatenate([XY, Z[:, None]], 1)
    F = PR._grid_faces(ns, nv)
    uv = np.stack([S.ravel() / 0.3, (Dd.ravel() + wi) / 0.3], 1)
    acc.add(V, F, uv[F], mat_name, 0.5, 0.0, PR.KIND_MOSS)
    # sprigs
    g = np.random.default_rng(int(off * 1000))
    n = int(sprigs_per_m2 * L * 2 * wi)
    ss = g.uniform(0.01, L - 0.01, n)
    dd = g.uniform(-wi * 0.95, wi * 0.95, n)
    xy, _, _ = vessel.at(ss, dd)
    zz = z + 0.008 + np.array([0.008 * noise.noise(Vector((x * 12 + off, y * 12, 0.3)))
                               + 0.004 * noise.noise(Vector((x * 45, y * 45 + off, 1.7))) for x, y in xy])
    root = np.concatenate([xy, zz[:, None] - 0.0005], 1)
    dv = PR._nrm(np.stack([g.normal(0, 0.6, n), g.normal(0, 0.6, n), np.ones(n)], 1))
    ln = g.uniform(0.003, 0.007, n)
    w = ln * 0.35
    sd = PR._nrm(np.cross(dv, g.normal(0, 1, (n, 3))))
    tip = root + dv * ln[:, None]
    mid = root + dv * (ln * 0.5)[:, None]
    Vs = np.stack([root - sd * (w * 0.3)[:, None], root + sd * (w * 0.3)[:, None], mid + sd * (w * 0.5)[:, None],
                   tip, mid - sd * (w * 0.5)[:, None]], 1).reshape(-1, 3)
    Ft = PR._batch_faces(np.array([[0, 1, 2, 4]]), n, 5)
    Ftri = PR._batch_faces(np.array([[4, 2, 3]]), n, 5)
    acc.add(Vs, Ft, np.broadcast_to(np.array([[0, 0], [1, 0], [1, 0.5], [0, 0.5]], float), (n, 4, 2)),
            mat_name, g.uniform(0, 1, n), 1.0, PR.KIND_MOSS)
    b0 = acc.nv - len(Vs)
    acc.add_faces(Ftri + b0, np.broadcast_to(np.array([[0, 0.5], [1, 0.5], [0.5, 1.0]]), (n, 3, 2)),
                  mat_name, g.uniform(0, 1, n), 1.0, PR.KIND_MOSS)


# ==========================================================================================================
# planting along a trough
# ==========================================================================================================
MIXES = {
    # share of crowns by species; frond length range; per-crown fronds; alpha (floppiness) scale
    "boston": dict(boston=1.0),
    "crown": dict(boston=0.62, gold=0.14, plumosa=0.10, maiden=0.08, sword=0.06),
    "box": dict(boston=0.84, plumosa=0.10, gold=0.06),
}


def _crowns(vessel, spacing, rng, rows=2):
    """Nursery-pot crowns along the trough: staggered rows, jittered."""
    n = max(1, int(round(vessel.length / spacing)))
    out = []
    for i in range(n):
        s = (i + 0.5) * vessel.length / n + rng.uniform(-0.25, 0.25) * spacing
        if rows >= 2 and vessel.wi > 0.12:
            d = (vessel.wi * 0.45) * (1 if i % 2 else -1) + rng.uniform(-0.03, 0.03)
        else:
            d = rng.uniform(-0.3, 0.3) * vessel.wi
        out.append((min(max(s, 0.08), vessel.length - 0.08), d))
    return out


def plant_trough(acc, rng, vessel, crown_z, mix="boston", spacing=0.30, fronds_per_crown=26,
                 frond_len=(0.42, 0.70), drape=1.0, front_bias=0.48, detail=2, aged=0.06, back_d=None, cascade=0.12):
    """Fill a PathVessel with crowns of mixed species.
    cascade: share of fronds that are long front drapers hanging over the rim.
    front_bias: share of each crown's fronds aimed at the -d (front, viewer) side; the rest go to the back or
    along the trough. drape scales gravity. aged: share of Boston fronds that are yellowing or brown-tipped."""
    shares = MIXES[mix] if isinstance(mix, str) else dict(mix)
    names, w = zip(*shares.items())
    w = np.array(w, float) / sum(w)
    crowns = _crowns(vessel, spacing, rng)
    for (s, d) in crowns:
        sp = names[int(np.searchsorted(np.cumsum(w), rng.random()))]
        xy, nrm, tng = vessel.at(np.array([s]), np.array([d]))
        c = np.array([xy[0, 0], xy[0, 1], crown_z])
        front_az = math.atan2(-nrm[0, 1], -nrm[0, 0])        # -d side
        along_az = math.atan2(tng[0, 1], tng[0, 0])
        if sp in ("boston", "gold", "sword"):
            nf = int(fronds_per_crown * rng.uniform(0.8, 1.15) * (0.55 if sp == "sword" else 1.0))
            for i in range(nf):
                r = rng.random()
                if r < front_bias:
                    a = front_az + rng.gauss(0, 0.6)
                elif r < front_bias + (1 - front_bias) * 0.4:
                    a = front_az + math.pi + rng.gauss(0, 0.6)
                else:
                    a = along_az + rng.choice((0, math.pi)) + rng.gauss(0, 0.45)
                casc = sp != "sword" and rng.random() < cascade
                if casc:
                    a = front_az + rng.gauss(0, 0.5)
                outer = casc or rng.random() < 0.5
                L = rng.uniform(*frond_len) * (1.05 if casc else (1.0 if outer else 0.8))
                if sp == "sword":
                    L *= 1.25
                sr = rng.uniform(0.03, 0.14) if outer else rng.uniform(0.0, 0.06)
                base = c + np.array([math.cos(a) * sr, math.sin(a) * sr, 0.0])
                e0 = math.radians(rng.uniform(55, 82) if outer else rng.uniform(74, 89))
                if casc:
                    e0 = math.radians(rng.uniform(35, 65))
                    turn, alpha = math.radians(rng.uniform(40, 70)), rng.uniform(5, 10)
                elif sp == "sword":
                    e0 = math.radians(rng.uniform(75, 88))
                    turn, alpha = math.radians(rng.uniform(0, 12)), rng.uniform(0.8, 2.0)
                elif outer:
                    turn, alpha = math.radians(rng.uniform(12, 40)), rng.uniform(2.2, 6.5)
                else:
                    turn, alpha = math.radians(rng.uniform(0, 18)), rng.uniform(0.6, 2.0)
                mark = _mark(acc)
                young = (not outer) and rng.random() < 0.08
                PR.nephrolepis_frond(acc, rng, base, a, L, e0, turn, alpha * drape, vessel, None, rng.random(),
                                     detail, pinna_k=(0.85 if sp == "sword" else 1.0) * rng.uniform(0.92, 1.08)
                                     * min(max(L / 0.42, 1.0), 1.45),
                                     twist=rng.uniform(-0.6, 0.6), young=young)
                if sp == "gold":
                    _remat(acc, mark, "m20_leaf_gold")
                elif outer and rng.random() < aged:
                    _remat(acc, mark, rng.choice(("m20_leaf_aged", "m20_leaf_aged", "m20_leaf_brown")))
                elif rng.random() < 0.15:
                    _remat(acc, mark, "m20_leaf_fresh")
            for i in range(rng.randint(0, 2)):
                a = rng.uniform(0, TAU)
                PR.crozier(acc, rng, c + np.array([math.cos(a) * 0.02, math.sin(a) * 0.02, 0]), a,
                           rng.uniform(0.07, 0.13), rng.random(), detail)
        elif sp == "plumosa":
            for i in range(rng.randint(5, 9)):
                a = front_az + rng.gauss(0, 1.1)
                plumosa_spray(acc, rng, c + np.array([rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), 0]), a,
                              rng.uniform(0.25, 0.48), math.radians(rng.uniform(35, 70)),
                              rng.uniform(1.5, 4.0) * drape, vessel, rng.random())
        elif sp == "maiden":
            for i in range(rng.randint(8, 14)):
                a = front_az + rng.gauss(0, 1.2)
                sr = rng.uniform(0.0, 0.05)
                PR.adiantum_sprig(acc, rng, c + np.array([math.cos(a) * sr, math.sin(a) * sr, 0]), a,
                                  rng.uniform(0.20, 0.34), math.radians(rng.uniform(50, 80)),
                                  rng.uniform(2, 6) * drape, vessel, None, rng.random(), detail)


# ==========================================================================================================
# builders
# ==========================================================================================================
LEDGE_DEFAULTS = dict(length=6.8, path=None, smooth=False, width=0.44, top_z=1.22, body_bottom=0.92,
                      marble_t=0.02, liner_wall=0.012, soil_drop=0.035, back_d=None, spacing=0.24,
                      fronds_per_crown=38, frond_len=(0.48, 0.82), drape=1.0, detail=2, aged=0.06,
                      moss=True, marble=True, cascade=0.12)


def ledge_trough(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=20, **params):
    """Fern trough on the white marble ledge behind the fireplace banquette (IMG_4978).
    Local frame: the trough runs along +x from the origin (or along `path`, a list of local (x, y) points; set
    smooth=True for a Catmull-Rom curve). The FRONT (banquette / viewer side) is local -y (right of travel).
    top_z: marble rim height above the floor. body_bottom: where the box starts (the banquette back hides it).
    back_d: lateral distance to a glass rail / wall behind (fronds are kept in front of it), None = open.
    Fronds: Boston fern crowns every `spacing` m in two staggered rows, `fronds_per_crown` each."""
    p = dict(LEDGE_DEFAULTS); p.update(params)
    install()
    rng = random.Random(seed)
    root = _root("M20_ledge_trough", location, rotation_z, collection)
    path = p["path"] or [(0.0, 0.0), (p["length"], 0.0)]
    dense = _densify(path, 0.05, smooth=p["smooth"])
    wo = p["width"] / 2
    with _Into(collection):
        if p["marble"]:
            mb = MB()
            sec = _u_section(wo, p["marble_t"], p["body_bottom"], p["top_z"], 0.03, lip_r=0.004)
            _sweep_section(mb, dense, sec, mat("m20_marble_white"))
            mb.finish("M20_ledge_marble", root, smooth=False, bevel=0.0015, bseg=2, angle=50, uv="box")
        lm = MB()
        wi_m = wo - p["marble_t"] - 0.002
        sec = _u_section(wi_m, p["liner_wall"], p["top_z"] - 0.30, p["top_z"] - 0.012, 0.01)
        _sweep_section(lm, dense, sec, mat("m20_liner_black"))
        lm.finish("M20_ledge_liner", root, smooth=False)
        vessel = PathVessel(dense, wo, wi_m - p["liner_wall"], p["top_z"], p["body_bottom"],
                            back_d=p["back_d"])
        soil_z = p["top_z"] - p["soil_drop"]
        sm = MB()
        _sweep_section(sm, dense, [(-vessel.wi, soil_z - 0.02), (vessel.wi, soil_z - 0.02), (vessel.wi, soil_z),
                                   (-vessel.wi, soil_z)], mat("prop_soil"))
        sm.finish("M20_ledge_soil", root, smooth=False)
        acc = PR.Acc()
        plant_trough(acc, rng, vessel, soil_z + 0.004, mix="boston", spacing=p["spacing"],
                     fronds_per_crown=p["fronds_per_crown"], frond_len=p["frond_len"], drape=p["drape"],
                     detail=p["detail"], aged=p["aged"], cascade=p["cascade"])
        if p["moss"]:
            _moss_strip(acc, rng, vessel, soil_z)
        acc.finish("M20_ledge_ferns", root)
    root["m20_params"] = str({k: v for k, v in p.items() if k != "path"})
    return root


CROWN_DEFAULTS = dict(length=4.16, width=0.36, rim_z=1.72, soil_z=None, liner=True, box=False, box_height=0.62,
                      spacing=0.25, fronds_per_crown=36, frond_len=(0.40, 0.70), drape=1.0, detail=2, aged=0.05,
                      mix="crown", moss=True, cascade=0.22)


def crown_params_from_m21(bookcase_root):
    """Read M21's planter (main_cube_bookcase: root["trough_json"], root-local metres, front = -Y, x along the run)
    and return kwargs for bookcase_crown (liner/soil off: M21 builds them). Place the crown with the same
    location/rotation as the bookcase root, offset by the returned 'offset' (root-local)."""
    import json
    tj = bookcase_root.get("trough_json")
    if not tj:
        return {}
    t = json.loads(tj)
    out = dict(liner=False, box=False)
    for k in ("length", "width", "rim_z", "soil_z"):
        if k in t:
            out[k] = t[k]
    for k in ("origin", "start", "x0"):
        if k in t:
            out["offset"] = t[k]
    return out


def bookcase_crown(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=21, **params):
    """Fern crown on top of the cube bookcase's veneered plinth wall (IMG_4990).
    Local frame: runs along +x from the origin, front (bar-zone side, the photo's view) = local -y.
    rim_z: top of the plinth wall (M21: ~1.72). The liner sits inside a width x length opening; M21 provides the
    veneer box, its own black steel liner and soil (pass liner=False, soil_z=..., see crown_params_from_m21). box=True builds a stand-in veneer box of box_height
    under the rim (for previews / stand-alone use). mix: 'crown' (default mix) or a dict of species shares
    among boston, gold, plumosa, maiden, sword."""
    p = dict(CROWN_DEFAULTS); p.update(params)
    install()
    rng = random.Random(seed)
    root = _root("M20_bookcase_crown", location, rotation_z, collection)
    x0 = p.get("offset", (0.0, 0.0))
    x0 = (x0[0], x0[1]) if isinstance(x0, (list, tuple)) else (float(x0), 0.0)
    dense = _densify([(x0[0], x0[1]), (x0[0] + p["length"], x0[1])], 0.05)
    wo = p["width"] / 2
    with _Into(collection):
        if p["box"]:
            bm = MB()
            sec = _u_section(wo, 0.019, p["rim_z"] - p["box_height"], p["rim_z"], 0.02)
            _sweep_section(bm, dense, sec, _mat_veneer())
            bm.finish("M20_crown_standin_box", root, smooth=False, bevel=0.001, uv="box")
        wl = wo - (0.021 if p["liner"] else 0.004)
        if p["liner"]:
            lm = MB()
            sec = _u_section(wl, 0.01, p["rim_z"] - 0.28, p["rim_z"] - 0.015, 0.01)
            _sweep_section(lm, dense, sec, mat("m20_liner_black"))
            lm.finish("M20_crown_liner", root, smooth=False)
        vessel = PathVessel(dense, wo, wl - (0.01 if p["liner"] else 0.0), p["rim_z"], p["rim_z"] - p["box_height"])
        soil_z = p["soil_z"] if p["soil_z"] is not None else p["rim_z"] - 0.035
        if p["liner"]:
            sm = MB()
            _sweep_section(sm, dense, [(-vessel.wi, soil_z - 0.02), (vessel.wi, soil_z - 0.02), (vessel.wi, soil_z),
                                       (-vessel.wi, soil_z)], mat("prop_soil"))
            sm.finish("M20_crown_soil", root, smooth=False)
        acc = PR.Acc()
        plant_trough(acc, rng, vessel, soil_z + 0.004, mix=p["mix"], spacing=p["spacing"],
                     fronds_per_crown=p["fronds_per_crown"], frond_len=p["frond_len"], drape=p["drape"],
                     detail=p["detail"], aged=p["aged"], front_bias=0.6, cascade=p["cascade"])
        if p["moss"]:
            _moss_strip(acc, rng, vessel, soil_z)
        acc.finish("M20_crown_plants", root)
    return root


BOX_DEFAULTS = dict(length=2.4, depth=0.56, height=1.06, sheet=0.003, fold_r=0.004, reveal_z=0.62, reveal=0.012,
                    kick=0.06, kick_inset=0.025, spacing=0.26, fronds_per_crown=34, frond_len=(0.38, 0.64),
                    drape=1.0, detail=2, aged=0.06, mix="box", color=(0.024, 0.038, 0.058), moss=True, cascade=0.16)


def tall_planter_box(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=22, **params):
    """Tall dark free-standing planter box from the dining room (IMG_4979): folded powder-coated steel shell,
    centred on the origin, long axis local x. A horizontal shadow reveal splits the face at reveal_z, the box
    floats on a recessed kick plinth, the rim is a folded 4 mm-radius edge with the inner liner set below it."""
    p = dict(BOX_DEFAULTS); p.update(params)
    install()
    rng = random.Random(seed)
    root = _root("M20_tall_planter_box", location, rotation_z, collection)
    Lx, Dy, H = p["length"], p["depth"], p["height"]
    pc = _mat_powdercoat("m20_powder_slate_%02x%02x%02x" % tuple(int(c * 255) for c in p["color"]), tuple(p["color"]))
    with _Into(collection):
        mb = MB()
        # kick plinth (recessed, black)
        ki = p["kick_inset"]
        mb.box2(-Lx / 2 + ki, Lx / 2 - ki, -Dy / 2 + ki, Dy / 2 - ki, 0.0, p["kick"], mat("m20_liner_black"))
        mb.finish("M20_box_kick", root, smooth=False)
        # lower and upper shells, split by the reveal; each a closed rounded-rect ring tube (hollow top)
        rv0, rv1 = p["reveal_z"] - p["reveal"] / 2, p["reveal_z"] + p["reveal"] / 2
        for nm, z0, z1, top in (("lower", p["kick"], rv0, False), ("upper", rv1, H, True)):
            sh = MB()
            outer = A._rrect(Lx, Dy, p["fold_r"], seg=3)
            inner = A._rrect(Lx - 2 * p["sheet"], Dy - 2 * p["sheet"], max(p["fold_r"] - p["sheet"], 0.0005), seg=3)
            bm = sh.bm
            def ring(pts, z):
                return [bm.verts.new((x, y, z)) for x, y in pts]
            o0, o1 = ring(outer, z0), ring(outer, z1)
            i0, i1 = ring(inner, z0), ring(inner, z1)
            n = len(outer)
            for k in range(n):
                k1 = (k + 1) % n
                bm.faces.new((o0[k], o0[k1], o1[k1], o1[k]))
                bm.faces.new((i0[k1], i0[k], i1[k], i1[k1]))
                bm.faces.new((o1[k], o1[k1], i1[k1], i1[k]))
                bm.faces.new((i0[k], i0[k1], o0[k1], o0[k]))
            sh._tag(o0 + o1 + i0 + i1, pc)
            sh.finish(f"M20_box_{nm}", root, smooth=False, bevel=0.0012, bseg=2, angle=40)
        # the reveal's dark inner band (the frame behind the gap)
        rb = MB()
        rb.box2(-Lx / 2 + 0.006, Lx / 2 - 0.006, -Dy / 2 + 0.006, Dy / 2 - 0.006, rv0 - 0.004, rv1 + 0.004,
                mat("m20_liner_black"))
        rb.finish("M20_box_reveal_core", root, smooth=False)
        # liner + soil
        wi = Dy / 2 - p["sheet"] - 0.012
        dense = _densify([(-Lx / 2 + 0.02, 0), (Lx / 2 - 0.02, 0)], 0.05)
        lm = MB()
        _sweep_section(lm, dense, _u_section(wi + 0.008, 0.008, H - 0.32, H - 0.02, 0.01), mat("m20_liner_black"))
        lm.finish("M20_box_liner", root, smooth=False)
        vessel = PathVessel(dense, Dy / 2, wi, H, p["kick"])
        soil_z = H - 0.045
        sm = MB()
        _sweep_section(sm, dense, [(-wi, soil_z - 0.02), (wi, soil_z - 0.02), (wi, soil_z), (-wi, soil_z)],
                       mat("prop_soil"))
        sm.finish("M20_box_soil", root, smooth=False)
        acc = PR.Acc()
        plant_trough(acc, rng, vessel, soil_z + 0.004, mix=p["mix"], spacing=p["spacing"],
                     fronds_per_crown=p["fronds_per_crown"], frond_len=p["frond_len"], drape=p["drape"],
                     detail=p["detail"], aged=p["aged"], front_bias=0.45, cascade=p["cascade"])
        if p["moss"]:
            _moss_strip(acc, rng, vessel, soil_z)
        acc.finish("M20_box_plants", root)
    return root


def _pebbles(acc, C, S, rotz, mat_name, nu=8, nv=5):
    """Batch of ellipsoids: centres C (n,3), semi-axes S (n,3), z-rotations rotz (n,)."""
    th = np.linspace(0, math.pi, nv + 1)[1:-1]
    ph = np.arange(nu) / nu * TAU
    U = [(0, 0, -1.0)] + [(math.sin(a) * math.cos(b), math.sin(a) * math.sin(b), -math.cos(a)) for a in th for b in ph] \
        + [(0, 0, 1.0)]
    U = np.array(U)
    F = []
    for j in range(nu):
        F.append((0, 1 + (j + 1) % nu, 1 + j, 1 + j))
    for i in range(nv - 2):
        for j in range(nu):
            a, b = 1 + i * nu + j, 1 + i * nu + (j + 1) % nu
            F.append((a, b, b + nu, a + nu))
    top = len(U) - 1
    for j in range(nu):
        a, b = 1 + (nv - 2) * nu + j, 1 + (nv - 2) * nu + (j + 1) % nu
        F.append((a, b, top, top))
    F = np.array(F)
    n = len(C)
    cz, sz = np.cos(rotz), np.sin(rotz)
    Ul = U[None] * S[:, None, :]
    X = Ul[..., 0] * cz[:, None] - Ul[..., 1] * sz[:, None]
    Y = Ul[..., 0] * sz[:, None] + Ul[..., 1] * cz[:, None]
    V = np.stack([X, Y, Ul[..., 2]], -1) + C[:, None, :]
    Fb = PR._batch_faces(F, n, len(U))
    # quads with a repeated vertex -> make the caps proper triangles
    tri = Fb[:, 2] == Fb[:, 3]
    acc.add(V.reshape(-1, 3), Fb[~tri], np.zeros(((~tri).sum(), 4, 2)), mat_name, 0.5, 0.0, KIND_PLAIN)
    base = acc.nv - n * len(U)
    acc.add_faces(Fb[tri][:, :3] + base, np.zeros((tri.sum(), 3, 2)), mat_name, 0.5, 0.0, KIND_PLAIN)


def _pot(root, style, height, material, collection):
    with _Into(collection):
        pm = MB()
        in_r, rim_z, r_at = D._vessel(pm, style, height, 0.006, material)
        pm.finish("M20_pot", root, bevel=0.0, recalc=False)
    return in_r, rim_z, r_at


def buffet_palm(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=23, height=0.17, canes=5,
                frond_len=(0.22, 0.34), pot_style="cylinder", pot_material="ceramic_white", detail=2):
    """Parlour palm (Chamaedorea elegans) in a white cylinder pot, buffet size (IMG_4979 counter, left).
    location = counter point under the pot. Canes: several seedlings per pot, as nurseries plant them; each cane
    carries 2-4 fronds, older ones lower and more arched."""
    install()
    rng = random.Random(seed)
    root = _root("M20_buffet_palm", location, rotation_z, collection)
    style = pot_style if pot_style in D.VASES else "stacked"
    in_r, rim_z, r_at = _pot(root, style, height, pot_material, collection)
    vessel = PR.Vessel(r_at, rim_z, in_r)
    with _Into(collection):
        acc = PR.Acc()
        PR.moss_topping(acc, rng, vessel, rim_z - 0.012, sprigs=1200)
        for c in range(canes):
            a = rng.uniform(0, TAU)
            sr = in_r * rng.uniform(0.1, 0.6)
            base = np.array([math.cos(a) * sr, math.sin(a) * sr, rim_z - 0.01])
            ch = rng.uniform(0.03, 0.07)
            lean = np.array([math.cos(a), math.sin(a), 0]) * rng.uniform(0.0, 0.25)
            top = base + PR._nrm(np.array([0, 0, 1.0]) + lean) * ch
            PR.tube(acc, np.linspace(base, top, 6), np.array([1.0, 0, 0]), 0.0045, 0.0035, "m20_palm_cane",
                    rng.random(), KIND_PLAIN, sides=7)
            for f in range(rng.randint(2, 4)):
                az = a + rng.gauss(0, 0.9) + f * 2.1
                L = rng.uniform(*frond_len) * (1.0 - 0.15 * f)
                palm_frond(acc, rng, top, az, L, math.radians(rng.uniform(55, 80) + 6 * f),
                           rng.uniform(1.5, 3.5), rng.random(), detail)
        acc.finish("M20_palm_plant", root)
    return root


def succulent_bowl(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=24, diameter=0.22, height=0.07,
                   rosettes=None, pot_material="ceramic_white"):
    """Low white bowl of echeveria rosettes on fine grey gravel (buffet)."""
    install()
    rng = random.Random(seed)
    root = _root("M20_succulent_bowl", location, rotation_z, collection)
    R = diameter / 2
    with _Into(collection):
        mb = MB()
        prof = [(0.0, 0.0), (R * 0.55, 0.0), (R * 0.62, 0.004), (R * 0.86, height * 0.4), (R * 0.98, height * 0.85),
                (R, height), (R - 0.006, height + 0.001), (R - 0.008, height * 0.88), (R * 0.84, height * 0.42),
                (R * 0.56, 0.010), (0.0, 0.010)]
        mb.lathe(prof, mat(pot_material) if pot_material in _MATS else D.mat(pot_material), segs=64)
        mb.finish("M20_bowl", root, smooth=True, recalc=True)
        # gravel: small flattened pebbles (one batched mesh)
        gz = height * 0.82
        gr = np.random.default_rng(seed)
        n = int(900 * (R / 0.11) ** 2)
        r = R * 0.9 * np.sqrt(gr.uniform(0, 1, n))
        t = gr.uniform(0, TAU, n)
        C = np.stack([r * np.cos(t), r * np.sin(t), gz + gr.uniform(-0.001, 0.0015, n)], 1)
        S = gr.uniform(0.0025, 0.0055, n)[:, None] * np.stack([np.ones(n), gr.uniform(0.7, 1.0, n),
                                                                 gr.uniform(0.45, 0.7, n)], 1)
        gacc = PR.Acc()
        _pebbles(gacc, C, S, gr.uniform(0, TAU, n), "m20_gravel")
        gacc.finish("M20_bowl_gravel", root)
        acc = PR.Acc()
        rosettes = rosettes or rng.randint(3, 5)
        for k in range(rosettes):
            a = k / rosettes * TAU + rng.uniform(-0.3, 0.3)
            rr = R * (0.45 if rosettes > 1 else 0.0) * rng.uniform(0.8, 1.05)
            Rr = R * rng.uniform(0.38, 0.55)
            echeveria_rosette(acc, rng, np.array([rr * math.cos(a), rr * math.sin(a), gz + 0.004]), Rr,
                              rand=rng.random(), open_=rng.uniform(0.45, 0.7))
        acc.finish("M20_bowl_plants", root)
    return root


def buffet_fern(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=25, pot="stacked", pot_height=0.15,
                fronds=40, frond_len=(0.16, 0.28), detail=2):
    """Small Boston fern for the buffet: plants_real.potted_fern at buffet scale (no string-of-pearls)."""
    install()
    with _Into(collection):
        r = PR.potted_fern(pot=pot, pot_height=pot_height, fronds=fronds, frond_len=frond_len, seed=seed,
                           habit="boston", trailers=0, maidenhair=4, wall_clearance=None, leaf_detail=detail)
    r.name = "M20_buffet_fern"
    r.location = location
    r.rotation_euler = (0, 0, rotation_z)
    return r


def buffet_greens(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=26, spacing=0.34):
    """Convenience: palm, fern and succulent bowl in a row along local +x (a buffet end group)."""
    install()
    root = _root("M20_buffet_greens", location, rotation_z, collection)
    for i, (fn, s) in enumerate(((buffet_palm, 0), (buffet_fern, 1), (succulent_bowl, 2))):
        o = fn((i * spacing, 0, 0), 0.0, collection, seed + s)
        o.parent = root
    return root


BUILDERS = {"m20_ledge_trough": ledge_trough, "m20_bookcase_crown": bookcase_crown,
            "m20_tall_planter_box": tall_planter_box, "m20_buffet_palm": buffet_palm,
            "m20_succulent_bowl": succulent_bowl, "m20_buffet_fern": buffet_fern}
INFO = {k: (v.__doc__.strip().splitlines()[0], ["plant", "planter", "fern", "sfo_main"]) for k, v in BUILDERS.items()}
