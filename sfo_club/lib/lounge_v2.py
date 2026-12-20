"""SFO Club, quality pass Q9: storefront glazing as real glass + a much richer lounge beyond it.

Builds on lib/backdrop.py (P6). Nothing in the library is edited: this module adds new builders and a
`build_lounge_v2()` that builds the P6 lounge and then swaps its simple parts for physically built ones.

Glazing (physically based)
--------------------------
storefront_glass_material(...)      12 mm soda-lime glass: IOR 1.52, iron-green VOLUME absorption (thin faces read
                                    almost clear, the pane edges read deep green, exactly as real float glass), an
                                    acid-etched film on the ROOM face only (face attribute `q9_film`) whose etch
                                    fades with world height (smoothstep z_full -> z_clear) plus faint smudges.
upgrade_storefront(root, ...)       turns an architecture.storefront() into that: merges the frosted/clear split
                                    into one solid pane per bay, tags the film face, swaps the material, replaces
                                    the box lever with real door hardware. Returns the panes changed.
door_hardware(leaf, ...)            lever handles + roses (both faces), lock cylinder + thumb turn, top/bottom
                                    offset-pivot hinges, overhead closer arm, a small safety label.

Lounge (IMG_4963)
-----------------
perforated_ceiling(...)             the "starry" ceiling as REAL holes: a 1.5 mm metal panel field (1.2 m panels
                                    with 4 mm reveals) cut by thousands of round holes (Manifold boolean), lit
                                    from a warm LED plenum above. Light reaches the lounge only through the holes.
chandelier_v2(...)                  tiered crystal chandelier: ~400 faceted lead-crystal drops (IOR 1.62,
                                    dispersion Abbe 30) on chrome rings, candle bulbs + point lights flagged as
                                    caustic lights (MNEE) so the ceiling above gets real refracted caustics.
lounge_chair_v2(...)                upholstered tub chair: subdivided padded shell with a rolled top, welt piping,
                                    loose seat cushion, woven boucle-ish fabric with sheen, 4-star swivel base.
figure(...)                         tasteful low-detail people (skin-modifier skeletons, subdivided): stand /
                                    phone / walk / sit / child, clothing split by bone, hair, shoes, bags.
suitcase(...), backpack(...)        rounded hard-shell spinner and soft backpack.
planter_v2(...)                     planter troughs with leaf-card shrubs (thousands of curved leaves).
build_lounge_v2(...)                the whole lounge; same keyword args as backdrop.build_lounge_backdrop plus
                                    the v2 options. Returns the root Empty (sfo_kind='lounge_backdrop_v2').

All dimensions in metres. Every material is made on first use and reused by name (prefix q9_).
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

import materials as M
import backdrop as BD
from architecture import _empty, _parent

GLASS_NAME = "q9_glass_storefront"


# ======================================================================================================
# tiny node helper (raw nodes, so this module does not depend on materials.T internals)
# ======================================================================================================
class _N:
    def __init__(self, mat):
        self.m = mat
        self.nt = mat.node_tree
        self.x = 0

    def n(self, kind, **props):
        nd = self.nt.nodes.new(kind)
        for k, v in props.items():
            setattr(nd, k, v)
        nd.location = (self.x, 0)
        self.x -= 10
        return nd

    def link(self, a, b):
        self.nt.links.new(a, b)

    def val(self, name, v):
        nd = self.n("ShaderNodeValue")
        nd.name = nd.label = f"param:{name}"
        nd.outputs[0].default_value = v
        return nd.outputs[0]

    def math(self, op, a, b=None, c=None, clamp=False):
        nd = self.n("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, bpy.types.NodeSocket):
                self.link(v, nd.inputs[i])
            else:
                nd.inputs[i].default_value = v
        return nd.outputs[0]

    def attr(self, name, kind="GEOMETRY"):
        nd = self.n("ShaderNodeAttribute", attribute_name=name, attribute_type=kind)
        return nd.outputs["Fac"]


def _new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for nd in list(nt.nodes):
        nt.nodes.remove(nd)
    h = _N(m)
    out = h.n("ShaderNodeOutputMaterial")
    return m, h, out


def _set(sock, v, h):
    if isinstance(v, bpy.types.NodeSocket):
        h.link(v, sock)
    else:
        sock.default_value = v


def _principled(h, **kw):
    b = h.n("ShaderNodeBsdfPrincipled")
    for k, v in kw.items():
        _set(b.inputs[k.replace("_", " ")], v, h)
    return b


# ======================================================================================================
# glazing
# ======================================================================================================
def storefront_glass_material(name=GLASS_NAME, z_full=0.85, z_clear=1.40, floor_z=0.0, curve=1.6,
                              film_roughness=0.38, film_milk=0.22, iron=(6.0, 2.5, 4.3), ior=1.52,
                              smudge=0.035):
    """Clear tempered float glass with an acid-etched gradient film.

    iron     absorption coefficients (1/m, R G B) of the glass body: 12 mm -> ~93/97/95 % transmission
             (plus Fresnel), 1 m along an edge -> deep green. Physically a soda-lime float glass.
    film     etch is on faces whose `q9_film` face attribute is 1 (the room face, set by upgrade_storefront);
             amount f = 1 below z_full, 0 above z_clear (world z - floor_z), smoothstep^curve between.
             roughness = f*film_roughness (+ a micro-pit noise), milky diffuse transmission = f*film_milk.
    smudge   max extra roughness of faint hand smudges around 0.9-1.5 m on the clear part (0 = off).
    All values are 'param:' nodes."""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m, h, out = _new_mat(name)
    geo = h.n("ShaderNodeNewGeometry")
    sep = h.n("ShaderNodeSeparateXYZ")
    h.link(geo.outputs["Position"], sep.inputs[0])
    zr = h.math("SUBTRACT", sep.outputs[2], h.val("floor_z", floor_z))
    sm = h.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    h.link(zr, sm.inputs["Value"])
    h.link(h.val("z_full", z_full), sm.inputs["From Min"])
    h.link(h.val("z_clear", z_clear), sm.inputs["From Max"])
    sm.inputs["To Min"].default_value = 1.0
    sm.inputs["To Max"].default_value = 0.0
    f = h.math("POWER", sm.outputs[0], h.val("curve", curve))
    film = h.attr("q9_film")
    f = h.math("MULTIPLY", f, film)
    # micro-pitting of the etch (sub-mm) -> slight roughness variation + bump
    tc = h.n("ShaderNodeTexCoord")
    pit = h.n("ShaderNodeTexNoise")
    pit.inputs["Scale"].default_value = 900.0
    pit.inputs["Detail"].default_value = 2.0
    h.link(geo.outputs["Position"], pit.inputs["Vector"])
    # smudges: low-frequency blotches, only on the clear part of the room face, around hand height
    sn = h.n("ShaderNodeTexNoise")
    sn.inputs["Scale"].default_value = 7.0
    sn.inputs["Detail"].default_value = 5.0
    sn.inputs["Roughness"].default_value = 0.65
    h.link(geo.outputs["Position"], sn.inputs["Vector"])
    sband = h.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    h.link(sn.outputs["Fac"], sband.inputs["Value"])
    sband.inputs["From Min"].default_value = 0.58
    sband.inputs["From Max"].default_value = 0.72
    zb = h.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    h.link(zr, zb.inputs["Value"])
    zb.inputs["From Min"].default_value = 0.9
    zb.inputs["From Max"].default_value = 1.15
    zt = h.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    h.link(zr, zt.inputs["Value"])
    zt.inputs["From Min"].default_value = 1.7
    zt.inputs["From Max"].default_value = 1.35
    smud = h.math("MULTIPLY", h.math("MULTIPLY", sband.outputs[0], zb.outputs[0]), zt.outputs[0])
    smud = h.math("MULTIPLY", h.math("MULTIPLY", smud, film), h.val("smudge", smudge))
    rough = h.math("ADD", h.math("MULTIPLY", f, h.math("MULTIPLY_ADD", pit.outputs["Fac"], 0.25,
                                                       h.val("film_roughness", film_roughness))), smud)
    bump = h.n("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.00002
    h.link(h.math("MULTIPLY", pit.outputs["Fac"], f), bump.inputs["Height"])
    b = _principled(h, Base_Color=(1.0, 1.0, 1.0, 1.0), Roughness=rough, Transmission_Weight=1.0,
                    IOR=h.val("ior", ior), Normal=bump.outputs["Normal"])
    tr = h.n("ShaderNodeBsdfTranslucent")
    tr.inputs["Color"].default_value = (0.93, 0.95, 0.95, 1.0)
    mix = h.n("ShaderNodeMixShader")
    h.link(h.math("MULTIPLY", f, h.val("film_milk", film_milk)), mix.inputs[0])
    h.link(b.outputs[0], mix.inputs[1])
    h.link(tr.outputs[0], mix.inputs[2])
    h.link(mix.outputs[0], out.inputs["Surface"])
    # iron-green body absorption.  Cycles: sigma_a = density * (1 - color)
    va = h.n("ShaderNodeVolumeAbsorption")
    dens = 10.0
    va.inputs["Color"].default_value = (1 - iron[0] / dens, 1 - iron[1] / dens, 1 - iron[2] / dens, 1.0)
    va.inputs["Density"].default_value = dens
    h.link(va.outputs[0], out.inputs["Volume"])
    m.diffuse_color = (0.85, 0.92, 0.9, 0.35)
    return m


_GLASS_NAMES = ("glass_clear", "glass_frosted", "glass_frost_gradient", GLASS_NAME)


def _room_point_default():
    for o in bpy.data.objects:
        if o.name.startswith("arch.floor") and o.type == "MESH":
            cs = [o.matrix_world @ Vector(c) for c in o.bound_box]
            return Vector((sum(c.x for c in cs) / 8, sum(c.y for c in cs) / 8, 0))
    return None


def _extract_panes(ob, material, frosted_h, room_point, tol=0.003):
    """Move the glass faces of one storefront mesh into a NEW world-space object (identity transform, outward
    normals, one closed solid per bay; the frosted/clear split is welded), material `material`, face attribute
    q9_film = 1 on the face that looks at room_point (both faces if room_point is None).
    Storefront meshes carry a mirroring matrix_world; rebuilding the glass in world space keeps the volume
    absorption's inside/outside unambiguous for Cycles."""
    me = ob.data
    slots = [i for i, mm in enumerate(me.materials) if mm and mm.name in _GLASS_NAMES]
    if not slots:
        return None
    mw = ob.matrix_world.copy()
    bm = bmesh.new()
    bm.from_mesh(me)
    glass = [f for f in bm.faces if f.material_index in slots]
    gb = bmesh.new()
    vmap = {}
    for f in glass:
        vs = []
        for v in f.verts:
            if v not in vmap:
                vmap[v] = gb.verts.new(mw @ v.co)
            vs.append(vmap[v])
        try:
            gb.faces.new(vs)
        except ValueError:
            pass
    bmesh.ops.delete(bm, geom=glass, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(me)
    bm.free()
    me.update()
    # weld the frosted/clear split: drop internal horizontal faces at frosted_h, merge
    gb.normal_update()
    kill = [f for f in gb.faces if abs(f.normal.z) > 0.9 and abs(f.calc_center_median().z - frosted_h) < tol]
    bmesh.ops.delete(gb, geom=kill, context="FACES_ONLY")
    bmesh.ops.remove_doubles(gb, verts=gb.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(gb, faces=gb.faces)
    lay = gb.faces.layers.float.new("q9_film")
    for f in gb.faces:
        if room_point is None:
            f[lay] = 1.0
        else:
            c = f.calc_center_median()
            d = Vector((room_point.x - c.x, room_point.y - c.y, 0)).normalized()
            f[lay] = 1.0 if f.normal.dot(d) > 0.5 else 0.0
    gme = bpy.data.meshes.new(ob.name + ".glass")
    gb.to_mesh(gme)
    gb.free()
    gme.materials.append(material)
    go = bpy.data.objects.new(gme.name, gme)
    for c in ob.users_collection:
        c.objects.link(go)
    # keep it with its frame (moves with a re-parented door leaf etc.)
    go.parent = ob
    go.matrix_parent_inverse = mw.inverted()
    return go


def upgrade_storefront(root, material=None, frosted_h=1.10, hardware=True, hinge="start", label=True,
                       room_point=None, **mat_kw):
    """Make an architecture.storefront() physically glazed (see module doc). mat_kw -> storefront_glass_material.
    room_point (x, y): a point inside the room; the etched film goes on the pane faces looking at it
    (default: centre of the 'arch.floor*' object; False = film on both faces).
    Works on the measured room's 'arch.storefront' and 'arch.storefront_return'. Returns glass objects made."""
    material = material or storefront_glass_material(**mat_kw)
    if room_point is None:
        room_point = _room_point_default()
    elif room_point is not False:
        room_point = Vector((room_point[0], room_point[1], 0))
    else:
        room_point = None
    obs = [root] + list(root.children_recursive)
    n = 0
    for ob in obs:
        if ob.type == "MESH" and not ob.name.endswith(".glass"):
            if _extract_panes(ob, material, frosted_h, room_point):
                n += 1
    if hardware:
        for ob in obs:
            if ob.type == "MESH" and ob.name.endswith(".door_leaf"):
                door_hardware(ob, hinge=hinge, label=label)
    return n


# ------------------------------------------------------------------------------------------------------
def _hw_materials():
    blk = bpy.data.materials.get("q9_hw_black")
    if blk is None:
        blk, h, out = _new_mat("q9_hw_black")
        tc = h.n("ShaderNodeTexCoord")
        nz = h.n("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 2500.0
        h.link(tc.outputs["Object"], nz.inputs["Vector"])
        bump = h.n("ShaderNodeBump")
        bump.inputs["Distance"].default_value = 0.00003
        h.link(nz.outputs["Fac"], bump.inputs["Height"])
        b = _principled(h, Base_Color=M.srgb("121213"), Metallic=0.0, Roughness=0.36, Coat_Weight=0.35,
                        Coat_Roughness=0.25, Normal=bump.outputs["Normal"])
        h.link(b.outputs[0], out.inputs["Surface"])
        blk.diffuse_color = M.srgb("121213")
    ss = bpy.data.materials.get("q9_hw_steel")
    if ss is None:
        ss, h, out = _new_mat("q9_hw_steel")
        b = _principled(h, Base_Color=M.srgb("c9cbcd"), Metallic=1.0, Roughness=0.22, Anisotropic=0.6)
        h.link(b.outputs[0], out.inputs["Surface"])
        ss.diffuse_color = M.srgb("c9cbcd")
    lab = bpy.data.materials.get("q9_label")
    if lab is None:
        lab, h, out = _new_mat("q9_label")
        b = _principled(h, Base_Color=M.srgb("eeeeea"), Roughness=0.5, Coat_Weight=0.3)
        h.link(b.outputs[0], out.inputs["Surface"])
    return blk, ss, lab


def _tube(bm, pts, r, seg=12, mi=0, cap=True):
    """Swept circular tube along a polyline (parallel-transport frames)."""
    pts = [Vector(p) for p in pts]
    rings = []
    prev_n = None
    for i, p in enumerate(pts):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = ((pts[i + 1] - pts[i]).normalized() + (pts[i] - pts[i - 1]).normalized()).normalized()
        if prev_n is None:
            a = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
            nrm = t.cross(a).normalized()
        else:
            nrm = (prev_n - t * prev_n.dot(t)).normalized()
        prev_n = nrm
        bi = t.cross(nrm)
        rr = r(i / max(1, len(pts) - 1)) if callable(r) else r
        ring = [bm.verts.new(p + rr * (math.cos(2 * math.pi * k / seg) * nrm + math.sin(2 * math.pi * k / seg) * bi))
                for k in range(seg)]
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for k in range(seg):
            k2 = (k + 1) % seg
            f = bm.faces.new((a[k], a[k2], b[k2], b[k]))
            f.material_index = mi
    if cap:
        f = bm.faces.new(rings[0][::-1]); f.material_index = mi
        f = bm.faces.new(rings[-1]); f.material_index = mi
    return rings


def _cyl_local(bm, c, axis, r, length, seg=24, mi=0):
    axis = Vector(axis).normalized()
    c = Vector(c)
    return _tube(bm, [c, c + axis * length], r, seg=seg, mi=mi)


def door_hardware(leaf, hinge="start", handle_z=1.05, label=True, closer=True, name=None):
    """Real hardware on a storefront door leaf (architecture.storefront door_leaf object, leaf-local frame:
    x 0..w along the leaf, y = thickness (room side -Y), z up). Removes the leaf's box lever, adds:
    19 mm lever handles with 52 mm roses on both faces, a 32 mm lock cylinder + thumb turn below, top + bottom
    offset-pivot hinge plates, a slim overhead closer arm on the room face, and a small white safety label."""
    me = leaf.data
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    w = max(xs)
    lt = max(ys) - min(ys)
    half = lt / 2
    hx = w - 0.075 if hinge == "start" else 0.075
    # remove the old box lever (anything outside the leaf faces around 1.03-1.06 m)
    bm = bmesh.new()
    bm.from_mesh(me)
    kill = []
    for f in bm.faces:
        c = f.calc_center_median()
        if all(abs(v.co.y) > half - 1e-4 for v in f.verts) and all(1.025 < v.co.z < 1.065 for v in f.verts) \
                and max(abs(v.co.y) for v in f.verts) > half + 1e-4:
            kill.append(f)
        elif all(1.025 < v.co.z < 1.065 for v in f.verts) and all(abs(v.co.y) >= half - 1e-4 for v in f.verts) \
                and abs(c.y) > half + 1e-4:
            kill.append(f)
    bmesh.ops.delete(bm, geom=list(set(kill)), context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(me)
    bm.free()
    blk, ss, lab = _hw_materials()
    hb = bmesh.new()
    sgn_free = -1 if hinge == "start" else 1        # lever points back toward the hinge
    for side in (-1, 1):
        y0 = side * half
        # rose
        _cyl_local(hb, (hx, y0, handle_z), (0, side, 0), 0.026, 0.009, seg=32, mi=0)
        # lever: out from the rose 55 mm, then along the door 135 mm, tip returning 15 mm toward the glass
        out = y0 + side * 0.060
        pts = [(hx, y0 + side * 0.006, handle_z)]
        for k in range(1, 7):
            a = (math.pi / 2) * k / 6
            pts.append((hx + sgn_free * 0.025 * (1 - math.cos(a)), out - side * 0.025 * (1 - math.sin(a)),
                        handle_z))
        pts.append((hx + sgn_free * 0.140, out, handle_z))
        pts.append((hx + sgn_free * 0.150, out - side * 0.010, handle_z))
        _tube(hb, pts, 0.0095, seg=14, mi=0)
        # lock cylinder escutcheon + cylinder (room side: thumb turn)
        cz = handle_z - 0.095
        _cyl_local(hb, (hx, y0, cz), (0, side, 0), 0.020, 0.007, seg=28, mi=0)
        _cyl_local(hb, (hx, y0 + side * 0.007, cz), (0, side, 0), 0.0135, 0.004, seg=24, mi=1)
        if side == -1:
            tb = Matrix.Translation((hx, y0 + side * 0.016, cz))
            bmesh.ops.create_cube(hb, size=1.0, matrix=tb @ Matrix.Diagonal((0.008, 0.018, 0.030, 1)))
    # pivot hinge plates top + bottom (on the hinge stile)
    px = 0.03 if hinge == "start" else w - 0.03
    for z0, z1 in ((0.0, 0.012), (max(v.co.z for v in me.vertices) - 0.012, max(v.co.z for v in me.vertices))):
        mtx = Matrix.Translation((px, 0, (z0 + z1) / 2)) @ Matrix.Diagonal((0.10, lt + 0.004, z1 - z0, 1))
        res = bmesh.ops.create_cube(hb, size=1.0, matrix=mtx)
        for f in {f for v in res["verts"] for f in v.link_faces}:
            f.material_index = 1
    if closer:
        top = max(v.co.z for v in me.vertices)
        cx0 = 0.10 if hinge == "start" else w - 0.55
        mtx = Matrix.Translation((cx0 + 0.22, -half - 0.025, top - 0.04)) @ Matrix.Diagonal((0.44, 0.05, 0.055, 1))
        bmesh.ops.create_cube(hb, size=1.0, matrix=mtx)
        arm = [(cx0 + 0.40, -half - 0.05, top - 0.02), (cx0 + 0.62, -half - 0.20, top + 0.03)]
        _tube(hb, arm, 0.008, seg=8, mi=0)
    if label:
        lx = hx - sgn_free * 0.0 - 0.012
        mtx = Matrix.Translation((w - 0.028 if hinge == "start" else 0.028, -half - 0.0004, 0.30)) @ \
            Matrix.Diagonal((0.030, 0.0006, 0.045, 1))
        res = bmesh.ops.create_cube(hb, size=1.0, matrix=mtx)
        for f in {f for v in res["verts"] for f in v.link_faces}:
            f.material_index = 2
    hme = bpy.data.meshes.new((name or leaf.name) + ".hardware")
    hb.to_mesh(hme)
    hb.free()
    for mm in (blk, ss, lab):
        hme.materials.append(mm)
    hme.shade_smooth()
    ho = bpy.data.objects.new(hme.name, hme)
    for c in leaf.users_collection:
        c.objects.link(ho)
    ho.parent = leaf
    ho.matrix_parent_inverse = Matrix.Identity(4)
    bv = ho.modifiers.new("bevel", "BEVEL")
    bv.width = 0.0012
    bv.segments = 2
    bv.limit_method = "ANGLE"
    return ho


# ======================================================================================================
# perforated "starry" ceiling with real holes
# ======================================================================================================
def _perf_materials(glow_strength, kelvin):
    pm = bpy.data.materials.get("q9_perf_metal")
    if pm is None:
        pm, h, out = _new_mat("q9_perf_metal")
        tc = h.n("ShaderNodeTexCoord")
        nz = h.n("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 1.3
        nz.inputs["Detail"].default_value = 3.0
        h.link(tc.outputs["Object"], nz.inputs["Vector"])
        # per-panel tone via 1.2 m cell id
        sep = h.n("ShaderNodeSeparateXYZ")
        h.link(tc.outputs["Object"], sep.inputs[0])
        cx = h.math("FLOOR", h.math("DIVIDE", sep.outputs[0], 1.2))
        cy = h.math("FLOOR", h.math("DIVIDE", sep.outputs[1], 1.2))
        cmb = h.n("ShaderNodeCombineXYZ")
        h.link(cx, cmb.inputs[0]); h.link(cy, cmb.inputs[1])
        wn = h.n("ShaderNodeTexWhiteNoise", noise_dimensions="3D")
        h.link(cmb.outputs[0], wn.inputs["Vector"])
        tone = h.math("MULTIPLY_ADD", wn.outputs["Value"], 0.10, 0.62)
        tone = h.math("MULTIPLY_ADD", nz.outputs["Fac"], 0.08, tone)
        rgb = h.n("ShaderNodeCombineColor")
        for i in range(3):
            h.link(tone, rgb.inputs[i])
        b = _principled(h, Base_Color=rgb.outputs[0], Metallic=0.55, Roughness=0.38)
        h.link(b.outputs[0], out.inputs["Surface"])
        pm.diffuse_color = (0.6, 0.6, 0.6, 1)
    pl = bpy.data.materials.get("q9_plenum_led")
    if pl is None:
        pl, h, out = _new_mat("q9_plenum_led")
        tc = h.n("ShaderNodeTexCoord")
        nz = h.n("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 0.9
        nz.inputs["Detail"].default_value = 2.0
        h.link(tc.outputs["Object"], nz.inputs["Vector"])
        var = h.math("MULTIPLY_ADD", nz.outputs["Fac"], 0.9, 0.55)
        bb = h.n("ShaderNodeBlackbody")
        bb.inputs[0].default_value = kelvin
        em = h.n("ShaderNodeEmission")
        h.link(bb.outputs[0], em.inputs["Color"])
        h.link(h.math("MULTIPLY", var, h.val("glow", glow_strength)), em.inputs["Strength"])
        h.link(em.outputs[0], out.inputs["Surface"])
    return pm, pl


def perforated_ceiling(center, a, b, z, collection, seed=11, panel=1.2, reveal=0.004, thick=0.0015,
                       density=200.0, d_min=0.016, d_max=0.060, cluster_scale=0.24, plenum_h=0.18,
                       glow=6.0, kelvin=4300.0, margin=0.35, name="lounge.perf_ceiling", max_holes=40000,
                       cluster_power=3.0):
    """Oval field (semi-axes a, b, plus margin) of 1.2 m perforated metal panels at height z, cut by real
    round holes, with an emissive LED plenum `plenum_h` above.  Holes cluster in drifting "constellations":
    local density = density * cluster(x, y)^cluster_power (holes per m^2 at the densest), diameters d_min..d_max
    (bigger where denser).  Returns (panel_obj, plenum_obj)."""
    rng = random.Random(seed)
    cx, cy = center
    A, B = a + margin, b + margin
    x0, x1, y0, y1 = cx - A, cx + A, cy - B, cy + B
    # cluster field: sum of random gaussian blobs + streaks
    blobs = [(rng.uniform(x0, x1), rng.uniform(y0, y1), rng.uniform(0.6, 2.2), rng.uniform(0.4, 1.0))
             for _ in range(int((x1 - x0) * (y1 - y0) * cluster_scale))]

    def cluster(x, y):
        s = 0.0
        for bx, by, br, bw in blobs:
            d2 = ((x - bx) ** 2 + (y - by) ** 2) / (br * br)
            if d2 < 9:
                s += bw * math.exp(-d2)
        return min(1.0, s)

    holes = []
    grid = {}
    # rejection-sample on a jittered grid (Poisson-ish), with a spatial hash so holes never overlap
    step = 1.0 / math.sqrt(density)
    nx, ny = int((x1 - x0) / step), int((y1 - y0) / step)
    for i in range(nx):
        for j in range(ny):
            x = x0 + (i + rng.uniform(0.1, 0.9)) * step
            y = y0 + (j + rng.uniform(0.1, 0.9)) * step
            if ((x - cx) / A) ** 2 + ((y - cy) / B) ** 2 > 1.0:
                continue
            c = cluster(x, y)
            if rng.random() > c ** cluster_power:
                continue
            d = d_min + (d_max - d_min) * (rng.random() ** 2.2) * (0.5 + 0.5 * c)
            fx, fy = (x - x0) % panel, (y - y0) % panel
            if min(fx, panel - fx, fy, panel - fy) < d / 2 + 0.02:      # keep off the panel reveals
                continue
            gk = (int(x / 0.1), int(y / 0.1))
            if any(math.hypot(x - hx, y - hy) < (d + hd) / 2 + 0.006
                   for ox in (-1, 0, 1) for oy in (-1, 0, 1) for hx, hy, hd in grid.get((gk[0] + ox, gk[1] + oy), ())):
                continue
            grid.setdefault(gk, []).append((x, y, d))
            holes.append((x, y, d))
    holes = holes[:max_holes]
    # panels: per 1.2 m tile, a constrained Delaunay triangulation of the square minus its hole circles
    # (mathutils.geometry.delaunay_2d_cdt, output 2 = regions with the holes left out), as a 1.5 mm plate with
    # real hole walls. Much faster and cleaner than a boolean with thousands of cutters.
    from mathutils.geometry import delaunay_2d_cdt
    by_tile = {}
    for (x, y, d) in holes:
        by_tile.setdefault((int((x - x0) // panel), int((y - y0) // panel)), []).append((x, y, d))
    pbm = bmesh.new()
    ntx, nty = int(math.ceil((x1 - x0) / panel)), int(math.ceil((y1 - y0) / panel))
    ztop = z + thick
    for ti in range(ntx):
        for tj in range(nty):
            xx, yy = x0 + ti * panel, y0 + tj * panel
            qx = min(max(cx, xx), xx + panel); qy = min(max(cy, yy), yy + panel)
            if ((qx - cx) / A) ** 2 + ((qy - cy) / B) ** 2 > 1.0:
                continue
            r = reveal / 2
            sq = [(xx + r, yy + r), (xx + panel - r, yy + r), (xx + panel - r, yy + panel - r), (xx + r, yy + panel - r)]
            pts = [Vector(p) for p in sq]
            faces = [[0, 1, 2, 3]]
            circles = []
            for (hx, hy, hd) in by_tile.get((ti, tj), ()):
                seg = 10 if hd < 0.03 else 14
                i0 = len(pts)
                ring = [(hx + hd / 2 * math.cos(2 * math.pi * k / seg), hy + hd / 2 * math.sin(2 * math.pi * k / seg))
                        for k in range(seg)]
                pts += [Vector(p) for p in ring]
                faces.append(list(range(i0, i0 + seg)))
                circles.append(ring)
            vs, _, fs, _, _, _ = delaunay_2d_cdt(pts, [], faces, 2, 1e-7)
            vb = [pbm.verts.new((v.x, v.y, z)) for v in vs]
            vt = [pbm.verts.new((v.x, v.y, ztop)) for v in vs]
            for f in fs:
                try:
                    pbm.faces.new([vb[i] for i in f][::-1])     # underside faces down
                    pbm.faces.new([vt[i] for i in f])
                except ValueError:
                    pass
            # walls: panel perimeter (outward) + hole bores (inward)
            for ring, outward in [(sq, True)] + [(c, False) for c in circles]:
                n = len(ring)
                for k in range(n):
                    (ax, ay), (bx, by) = ring[k], ring[(k + 1) % n]
                    q = [pbm.verts.new((ax, ay, z)), pbm.verts.new((bx, by, z)), pbm.verts.new((bx, by, ztop)),
                         pbm.verts.new((ax, ay, ztop))]
                    pbm.faces.new(q if outward else q[::-1])
    # dark backer strips over the reveals (in reality the T-bar carrier): no plenum light leaks between panels
    for ti in range(ntx + 1):
        xx = x0 + ti * panel
        mtx = Matrix.Translation((xx, (y0 + y1) / 2, ztop + 0.002)) @ Matrix.Diagonal((0.024, y1 - y0, 0.003, 1))
        bmesh.ops.create_cube(pbm, size=1.0, matrix=mtx)
    for tj in range(nty + 1):
        yy = y0 + tj * panel
        mtx = Matrix.Translation(((x0 + x1) / 2, yy, ztop + 0.002)) @ Matrix.Diagonal((x1 - x0, 0.024, 0.003, 1))
        bmesh.ops.create_cube(pbm, size=1.0, matrix=mtx)
    bmesh.ops.remove_doubles(pbm, verts=pbm.verts, dist=1e-6)
    pme = bpy.data.meshes.new(name)
    pbm.to_mesh(pme)
    pbm.free()
    pm, pl = _perf_materials(glow, kelvin)
    pme.materials.append(pm)
    pob = bpy.data.objects.new(name, pme)
    collection.objects.link(pob)
    # plenum: LED light box above (faces down), dark sides so nothing leaks around the field
    mbm = bmesh.new()
    vs = [mbm.verts.new((px, py, z + plenum_h)) for px, py in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    mbm.faces.new(vs[::-1])
    lme = bpy.data.meshes.new(name + ".plenum")
    mbm.to_mesh(lme)
    mbm.free()
    lme.materials.append(pl)
    lob = bpy.data.objects.new(name + ".plenum", lme)
    collection.objects.link(lob)
    pob["n_holes"] = len(holes)
    return pob, lob


# ======================================================================================================
# crystal chandelier
# ======================================================================================================
def _crystal_mats():
    cr = bpy.data.materials.get("q9_lead_crystal")
    if cr is None:
        cr, h, out = _new_mat("q9_lead_crystal")
        b = _principled(h, Base_Color=(1, 1, 1, 1), Roughness=0.0, Transmission_Weight=1.0, IOR=1.62,
                        Transmission_Dispersion_Scale=1.0, Transmission_Dispersion_Abbe_Number=30.0)
        h.link(b.outputs[0], out.inputs["Surface"])
        cr.diffuse_color = (0.95, 0.95, 1.0, 0.3)
    bulb = bpy.data.materials.get("q9_candle_bulb")
    if bulb is None:
        bulb, h, out = _new_mat("q9_candle_bulb")
        bb = h.n("ShaderNodeBlackbody")
        bb.inputs[0].default_value = 2700.0
        em = h.n("ShaderNodeEmission")
        h.link(bb.outputs[0], em.inputs["Color"])
        h.link(h.val("strength", 40.0), em.inputs["Strength"])
        h.link(em.outputs[0], out.inputs["Surface"])
    return cr, bulb, M.get("metal_chrome")


def _drop(bm, c, size, kind, mi):
    """One faceted crystal: 'octagon' bead (flat 8-sided bipyramid) or 'teardrop' pendalogue (long 8-facet)."""
    c = Vector(c)
    if kind == "octagon":
        r, hh = size * 0.5, size * 0.22
        ring = [bm.verts.new(c + Vector((r * math.cos(k * math.pi / 4), 0.0, r * math.sin(k * math.pi / 4))))
                for k in range(8)]
        f0 = bm.verts.new(c + Vector((0, hh, 0)))
        f1 = bm.verts.new(c + Vector((0, -hh, 0)))
        for k in range(8):
            a, b = ring[k], ring[(k + 1) % 8]
            bm.faces.new((a, b, f0)).material_index = mi
            bm.faces.new((b, a, f1)).material_index = mi
    else:
        L = size * 2.4
        r = size * 0.42
        top = bm.verts.new(c + Vector((0, 0, 0)))
        mid = [bm.verts.new(c + Vector((r * math.cos(k * math.pi / 4), r * math.sin(k * math.pi / 4), -L * 0.68)))
               for k in range(8)]
        bot = bm.verts.new(c + Vector((0, 0, -L)))
        for k in range(8):
            a, b = mid[k], mid[(k + 1) % 8]
            bm.faces.new((top, b, a)).material_index = mi
            bm.faces.new((a, b, bot)).material_index = mi


def chandelier_v2(location, radius=0.55, tiers=5, height=0.9, drops_per_m=55.0, rng=None, collection=None,
                  name="chandelier_v2", drop=0.4, bulbs=8, bulb_watts=25.0, caustics=True):
    """Tiered crystal chandelier, top at `location` (hangs `drop` m on a chrome rod from the ceiling above).
    `tiers` chrome rings from radius down to ~0.35*radius over `height`, each hung with strands of octagon beads
    ending in a teardrop. `bulbs` candle bulbs in the core, each with a small point light (bulb_watts, 2700 K)
    flagged as a caustics light; the crystal object is a caustics caster (Cycles MNEE) when caustics=True.
    Returns [crystal_obj, metal_obj, bulb_obj, *lights]."""
    rng = rng or random.Random(3)
    coll = collection or bpy.context.collection
    cr, bulb_m, chrome = _crystal_mats()
    loc = Vector(location)
    cbm, mbm, bbm = bmesh.new(), bmesh.new(), bmesh.new()
    _tube(mbm, [(0, 0, 0), (0, 0, drop)], 0.006, seg=8)
    _tube(mbm, [(0, 0, 0), (0, 0, -height * 0.85)], 0.010, seg=10)
    for t in range(tiers):
        f = t / max(1, tiers - 1)
        rr = radius * (1.0 - 0.62 * f ** 1.3)
        zt = -height * 0.85 * f
        ring = [(rr * math.cos(2 * math.pi * k / 48), rr * math.sin(2 * math.pi * k / 48), zt) for k in range(49)]
        _tube(mbm, ring, 0.004, seg=6, cap=False)
        for k in range(3):   # spokes
            a = 2 * math.pi * k / 3 + t
            _tube(mbm, [(0, 0, zt), (rr * math.cos(a), rr * math.sin(a), zt)], 0.0025, seg=5)
        n = max(8, int(2 * math.pi * rr * drops_per_m / 3))
        strand_len = height * (0.20 + 0.12 * (1 - f))
        for k in range(n):
            a = 2 * math.pi * (k + 0.5 * (t % 2)) / n
            px, py = rr * math.cos(a), rr * math.sin(a)
            nb = max(2, int(strand_len / 0.032 * rng.uniform(0.8, 1.15)))
            zz = zt - 0.012
            for j in range(nb):
                s = 0.016 + 0.004 * rng.random()
                bm_c = Vector((px, py, zz))
                rot = Matrix.Rotation(a + rng.uniform(-0.3, 0.3), 4, "Z")
                pre = len(cbm.verts)
                _drop(cbm, (0, 0, 0), s, "octagon", 0)
                cbm.verts.ensure_lookup_table()
                for v in cbm.verts[pre:]:
                    v.co = rot @ v.co + bm_c
                zz -= s * 1.12
            pre = len(cbm.verts)
            _drop(cbm, (px, py, zz), 0.022 + 0.008 * rng.random(), "teardrop", 0)
    # candle bulbs in the core
    lights = []
    for k in range(bulbs):
        a = 2 * math.pi * k / bulbs
        rr = radius * 0.32
        p = Vector((rr * math.cos(a), rr * math.sin(a), -height * 0.35))
        mtx = Matrix.Translation(p) @ Matrix.Diagonal((1, 1, 1.6, 1))
        bmesh.ops.create_uvsphere(bbm, u_segments=10, v_segments=6, radius=0.014, matrix=mtx)
        ld = bpy.data.lights.new(f"{name}.bulb", "POINT")
        ld.energy = bulb_watts
        ld.shadow_soft_size = 0.012
        from lighting import kelvin_to_rgb
        ld.color = kelvin_to_rgb(2700.0)
        if caustics:
            ld.cycles.is_caustics_light = True
        lo = bpy.data.objects.new(f"{name}.bulb", ld)
        lo.location = loc + p + Vector((0, 0, 0.03))
        coll.objects.link(lo)
        lights.append(lo)
    out = []
    for bm_, nm, mm in ((cbm, "crystal", cr), (mbm, "metal", chrome), (bbm, "bulbs", bulb_m)):
        me = bpy.data.meshes.new(f"{name}.{nm}")
        bm_.to_mesh(me)
        bm_.free()
        me.materials.append(mm)
        if nm == "metal":
            me.shade_smooth()
        ob = bpy.data.objects.new(me.name, me)
        ob.location = loc
        coll.objects.link(ob)
        if nm == "crystal" and caustics:
            ob.cycles.is_caustics_caster = True
        if nm == "bulbs":
            ob.visible_shadow = False
        out.append(ob)
    return out + lights


# ======================================================================================================
# upholstered lounge chair
# ======================================================================================================
def _fabric_mat(name, hexcol):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m, h, out = _new_mat(name)
    tc = h.n("ShaderNodeTexCoord")
    # boucle: voronoi loops + fine noise; colour heathering
    vo = h.n("ShaderNodeTexVoronoi", feature="F1")
    vo.inputs["Scale"].default_value = 450.0
    h.link(tc.outputs["Object"], vo.inputs["Vector"])
    nz = h.n("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 1500.0
    h.link(tc.outputs["Object"], nz.inputs["Vector"])
    lo = h.n("ShaderNodeTexNoise")
    lo.inputs["Scale"].default_value = 3.0
    h.link(tc.outputs["Object"], lo.inputs["Vector"])
    hm = h.math("MULTIPLY_ADD", vo.outputs["Distance"], 0.5, h.math("MULTIPLY", nz.outputs["Fac"], 0.5))
    base = M.srgb(hexcol)
    tone = h.math("MULTIPLY_ADD", hm, 0.30, 0.82)
    tone = h.math("MULTIPLY_ADD", lo.outputs["Fac"], 0.10, tone)
    rgb = h.n("ShaderNodeCombineColor")
    for i in range(3):
        h.link(h.math("MULTIPLY", tone, base[i]), rgb.inputs[i])
    bump = h.n("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.0008
    h.link(hm, bump.inputs["Height"])
    b = _principled(h, Base_Color=rgb.outputs[0], Roughness=0.9, Sheen_Weight=0.8, Sheen_Roughness=0.35,
                    Sheen_Tint=(1, 1, 1, 1), Normal=bump.outputs["Normal"])
    h.link(b.outputs[0], out.inputs["Surface"])
    m.diffuse_color = base
    return m


def lounge_chair_v2(location=(0, 0, 0), rot_z=0.0, collection=None, name="lounge_chair_v2", color="8e9270",
                    seat_h=0.44, width=0.80, back_h=0.38, arm_h=0.20, swivel_base=True, subdiv=2):
    """Upholstered tub armchair: padded shell (rolled top, back higher than the arms), welt piping along the
    top, loose seat cushion, black 4-star swivel base. Front faces local -Y. Subdivision-surface cage."""
    coll = collection or bpy.context.collection
    fab = _fabric_mat(f"q9_fabric_{color}", color)
    weltm = _fabric_mat(f"q9_fabric_{color}_welt", "%02x%02x%02x" % tuple(
        max(0, int(int(color[i:i + 2], 16) * 0.78)) for i in (0, 2, 4)))
    s = width / 0.80
    ro, th = 0.40 * s, 0.10 * s
    ri = ro - th
    span = math.radians(128.0)
    n = 18
    zb = seat_h - 0.20
    bm = bmesh.new()
    rings = []
    tops = []
    for k in range(n + 1):
        a = math.radians(90.0) - span + 2 * span * k / n
        w = max(0.0, math.cos(a - math.radians(90)))   # 1 at the back
        zt = seat_h + arm_h + (back_h - arm_h) * w ** 1.5
        c, sn = math.cos(a), math.sin(a)
        prof = [(ro - 0.01, zb), (ro, zb + 0.10), (ro + 0.005, zt - 0.06), (ro - 0.02, zt), (ri + 0.02, zt),
                (ri, zt - 0.06), (ri - 0.01, seat_h - 0.03), (ri - 0.005, zb)]
        rings.append([bm.verts.new((r * c, r * sn - 0.03, z)) for r, z in prof])
        tops.append(Vector(((ro + ri) / 2 * c, (ro + ri) / 2 * sn - 0.03, zt + 0.012)))
    for A_, B_ in zip(rings, rings[1:]):
        for j in range(len(A_)):
            j2 = (j + 1) % len(A_)
            bm.faces.new((A_[j], B_[j], B_[j2], A_[j2])).material_index = 0
    bm.faces.new(rings[0][::-1]).material_index = 0
    bm.faces.new(rings[-1]).material_index = 0
    # seat cushion (rounded by the subsurf)
    cush = bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=ri + 0.02, radius2=ri + 0.01, depth=0.13,
                                 matrix=Matrix.Translation((0, -0.05, seat_h - 0.065)) @
                                 Matrix.Diagonal((1.0, 1.08, 1, 1)))
    # platform under the cushion
    plat = bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=ro - 0.01, radius2=ro - 0.01, depth=0.07,
                                 matrix=Matrix.Translation((0, -0.03, zb + 0.035)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(fab)
    me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    sd = ob.modifiers.new("sub", "SUBSURF")
    sd.levels = 1
    sd.render_levels = subdiv
    # welt piping along the rolled top
    wbm = bmesh.new()
    _tube(wbm, tops, 0.006, seg=8)
    cushion_front = [Vector(((ri + 0.012) * math.cos(a), (ri + 0.012) * 1.08 * math.sin(a) - 0.05, seat_h))
                     for a in [math.radians(-180 + 180 * k / 24) for k in range(25)]]
    _tube(wbm, cushion_front, 0.005, seg=6)
    wme = bpy.data.meshes.new(name + ".welt")
    wbm.to_mesh(wme)
    wbm.free()
    wme.materials.append(weltm)
    wme.shade_smooth()
    wo = bpy.data.objects.new(wme.name, wme)
    coll.objects.link(wo)
    # base
    bbm = bmesh.new()
    _tube(bbm, [(0, -0.03, 0.10), (0, -0.03, zb)], 0.028 * s, seg=16)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        tip = Vector((0.34 * s * math.cos(a), 0.34 * s * math.sin(a) - 0.03, 0.025))
        _tube(bbm, [(0, -0.03, 0.10), (tip.x * 0.5, tip.y * 0.5 - 0.015, 0.07), tip], lambda u: 0.018 - 0.008 * u,
              seg=8)
        _tube(bbm, [tip, tip - Vector((0, 0, 0.022))], 0.012, seg=8)
    bme = bpy.data.meshes.new(name + ".base")
    bbm.to_mesh(bme)
    bbm.free()
    bme.materials.append(_hw_materials()[0])
    bme.shade_smooth()
    bo = bpy.data.objects.new(bme.name, bme)
    coll.objects.link(bo)
    for c in (wo, bo):
        c.parent = ob
    ob.location = location
    ob.rotation_euler = (0, 0, rot_z)
    return ob


# ======================================================================================================
# people (tasteful low-detail figures) + luggage
# ======================================================================================================
CLOTH = ["15161a", "1d2026", "22252b", "2b2f36", "3a3f47", "4b5059", "6b6f76", "1f2a3c", "2d3b52", "4a3a2c",
         "6e5a44", "8b7d6b", "a7a29a", "c9c4bb", "5a2a2a", "7a6a3a", "2f4a3a", "3e2f4a", "b25a3c", "d8d2c8"]
PANTS = ["15161a", "1b1d22", "23324a", "2e3a52", "3b3f45", "4a4d52", "5d564c", "8a8174", "1f1f24"]
SKIN = ["f1cfb4", "e0b896", "c99a74", "a8764f", "7a5236", "5a3a26"]
HAIR = ["1a1512", "2b1f17", "3d2b1e", "5a4330", "8a6a48", "b8b2a8", "0f0f10"]


def _matte(name, hexcol, rough=0.75, sheen=0.4, sss=0.0):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m, h, out = _new_mat(name)
    kw = dict(Base_Color=M.srgb(hexcol), Roughness=rough, Sheen_Weight=sheen, Sheen_Roughness=0.5)
    if sss:
        kw.update(Subsurface_Weight=sss, Subsurface_Radius=(0.9, 0.45, 0.25), Subsurface_Scale=0.01)
    b = _principled(h, **kw)
    h.link(b.outputs[0], out.inputs["Surface"])
    m.diffuse_color = M.srgb(hexcol)
    return m


def _skeleton(pose, h, seat_h, rng):
    """Joints (name -> Vector) and bones [(a, b, region)] for a pose, figure facing local -Y."""
    s = h / 1.72
    J = {}
    if pose == "sit":
        hip = Vector((0, 0.02, seat_h + 0.08))
        J.update(pelvis=hip, chest=hip + Vector((0, 0.05, 0.36 * s)), neck=hip + Vector((0, 0.06, 0.50 * s)))
        for sx, nm in ((-1, "l"), (1, "r")):
            kx = sx * 0.11 * s * rng.uniform(0.9, 1.4)
            J[f"hip_{nm}"] = hip + Vector((sx * 0.09 * s, 0, -0.02))
            J[f"knee_{nm}"] = Vector((kx, -0.42 * s, seat_h + 0.10))
            J[f"ankle_{nm}"] = Vector((kx * 1.05, -0.46 * s + rng.uniform(-0.05, 0.08), 0.07))
            J[f"toe_{nm}"] = J[f"ankle_{nm}"] + Vector((0, -0.15 * s, -0.04))
            J[f"sh_{nm}"] = J["chest"] + Vector((sx * 0.175 * s, 0.01, 0.07 * s))
            J[f"el_{nm}"] = hip + Vector((sx * 0.22 * s, -0.08, 0.20 * s))
            J[f"wr_{nm}"] = hip + Vector((sx * 0.14 * s, -0.33 * s, 0.14 * s))
    else:
        walk = pose == "walk"
        hip = Vector((0, 0, 0.53 * h))
        J.update(pelvis=hip, chest=hip + Vector((0, 0.01, 0.27 * s)), neck=hip + Vector((0, 0.0, 0.42 * s)))
        for sx, nm in ((-1, "l"), (1, "r")):
            st = (0.16 * s * sx) if walk else rng.uniform(-0.04, 0.04)
            J[f"hip_{nm}"] = hip + Vector((sx * 0.09 * s, 0, -0.03))
            J[f"knee_{nm}"] = Vector((sx * 0.095 * s, -st * 0.6, 0.28 * h))
            J[f"ankle_{nm}"] = Vector((sx * 0.10 * s, -st, 0.06))
            J[f"toe_{nm}"] = J[f"ankle_{nm}"] + Vector((0, -0.16 * s, -0.04))
            J[f"sh_{nm}"] = J["chest"] + Vector((sx * 0.175 * s, 0.0, 0.07 * s))
            if pose == "phone" and nm == "r":
                J[f"el_{nm}"] = J[f"sh_{nm}"] + Vector((0.03, 0.02, -0.28 * s))
                J[f"wr_{nm}"] = J[f"el_{nm}"] + Vector((-0.10 * s, -0.22 * s, 0.10 * s))
            else:
                sw = (-st * 0.8) if walk else 0.0
                J[f"el_{nm}"] = J[f"sh_{nm}"] + Vector((sx * 0.03, sw * 0.5, -0.29 * s))
                J[f"wr_{nm}"] = J[f"el_{nm}"] + Vector((sx * 0.005, sw, -0.26 * s))
    J["head"] = J["neck"] + Vector((0, -0.02 if pose == "phone" else 0.0, 0.095 * s))
    J["crown"] = J["neck"] + Vector((0, -0.04 if pose == "phone" else 0.005, 0.19 * s))
    bones = [("pelvis", "chest", "top"), ("chest", "neck", "top"), ("neck", "head", "skin"), ("head", "crown", "head")]
    for nm in ("l", "r"):
        bones += [("pelvis", f"hip_{nm}", "pants"), (f"hip_{nm}", f"knee_{nm}", "pants"),
                  (f"knee_{nm}", f"ankle_{nm}", "pants"), (f"ankle_{nm}", f"toe_{nm}", "shoe"),
                  ("chest", f"sh_{nm}", "top"), (f"sh_{nm}", f"el_{nm}", "top"), (f"el_{nm}", f"wr_{nm}", "sleeve")]
    return J, bones


def figure(location=(0, 0, 0), rot_z=0.0, pose="stand", height=1.72, rng=None, collection=None, name="figure",
           seat_h=0.44, bag=None, build=1.0, coat=None):
    """Low-detail person (no face, no likeness), built from a skin-modifier skeleton + subdivision, so the
    silhouette is soft and continuous. pose: stand | phone | walk | sit. build scales girth (0.85..1.25).
    coat: None (random) / True (puffer: thicker torso). bag: None | 'backpack' | 'suitcase'.
    Materials: top/sleeve, pants, shoes, skin (subsurface), hair. Returns [body, *bags]."""
    rng = rng or random.Random()
    coll = collection or bpy.context.collection
    s = height / 1.72
    J, bones = _skeleton(pose, height, seat_h, rng)
    coat = (rng.random() < 0.45) if coat is None else coat
    g = build * (1.18 if coat else 1.0)
    radius = {"pelvis": (0.145, 0.105), "chest": (0.165, 0.11), "neck": (0.050, 0.050), "head": (0.080, 0.092),
              "crown": (0.066, 0.070)}
    names = list(J.keys())
    me = bpy.data.meshes.new(name)
    verts = [tuple(J[k]) for k in names]
    edges = [(names.index(a), names.index(b)) for a, b, _ in bones]
    me.from_pydata(verts, edges, [])
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    sk = ob.modifiers.new("skin", "SKIN")
    sk.use_smooth_shade = True
    sk.branch_smoothing = 0.6
    sv = me.skin_vertices[0].data
    for i, k in enumerate(names):
        if k in radius:
            rx, ry = radius[k]
            if k in ("pelvis", "chest"):
                rx, ry = rx * g * s, ry * g * s
            else:
                rx, ry = rx * s, ry * s
        elif k.startswith("hip"):
            rx = ry = 0.085 * s * build
        elif k.startswith("knee"):
            rx = ry = 0.058 * s * build
        elif k.startswith("ankle"):
            rx = ry = 0.042 * s
        elif k.startswith("toe"):
            rx, ry = 0.040 * s, 0.030 * s
        elif k.startswith("sh"):
            rx = ry = 0.062 * s * g
        elif k.startswith("el"):
            rx = ry = 0.045 * s * g
        elif k.startswith("wr"):
            rx = ry = 0.034 * s
        else:
            rx = ry = 0.05 * s
        sv[i].radius = (rx, ry)
    sv[names.index("pelvis")].use_root = True
    sd = ob.modifiers.new("sub", "SUBSURF")
    sd.levels = sd.render_levels = 2
    dg = bpy.context.evaluated_depsgraph_get()
    newme = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear()
    old = ob.data
    ob.data = newme
    bpy.data.meshes.remove(old)
    newme.name = name
    # hands as small spheres
    bm = bmesh.new()
    bm.from_mesh(newme)
    for nm in ("l", "r"):
        wr, el = J[f"wr_{nm}"], J[f"el_{nm}"]
        hc = wr + (wr - el).normalized() * 0.05 * s
        fa = (wr - el).normalized()
        rot = fa.to_track_quat("Z", "Y").to_matrix().to_4x4()
        bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=0.034 * s,
                                  matrix=Matrix.Translation(wr + fa * 0.045 * s) @ rot @
                                  Matrix.Diagonal((0.75, 0.45, 1.35, 1)))
    # material per face: nearest bone region
    top_hex = rng.choice(CLOTH)
    pants_hex = rng.choice(PANTS)
    mats = {"top": _matte(f"q9_cloth_{top_hex}", top_hex, 0.8 if not coat else 0.55, 0.5),
            "pants": _matte(f"q9_cloth_{pants_hex}", pants_hex, 0.85, 0.3),
            "shoe": _matte("q9_shoe_" + (s_hex := rng.choice(["111113", "e8e6e0", "3a2a1e", "2a2c30"])), s_hex,
                           0.5, 0.0),
            "skin": _matte("q9_skin_" + (k_hex := rng.choice(SKIN)), k_hex, 0.5, 0.0, sss=0.4),
            "hair": _matte("q9_hair_" + (h_hex := rng.choice(HAIR)), h_hex, 0.45, 0.6)}
    order = ["top", "pants", "shoe", "skin", "hair"]
    for k in order:
        newme.materials.append(mats[k])
    segs = [(J[a], J[b], reg, a) for a, b, reg in bones]
    hc = J["head"] + (J["crown"] - J["head"]) * 0.3
    hair_long = rng.random() < 0.4
    bald = rng.random() < 0.08
    fwd = (J["crown"] - J["neck"]).cross(Vector((1, 0, 0))).normalized()   # ~ -Y, follows a bowed head
    if fwd.y > 0:
        fwd = -fwd
    for f in bm.faces:
        c = f.calc_center_median()
        if min((c - J["wr_l"]).length, (c - J["wr_r"]).length) < 0.03 * s or \
                min((c - (J["wr_l"] + (J["wr_l"] - J["el_l"]).normalized() * 0.045 * s)).length,
                    (c - (J["wr_r"] + (J["wr_r"] - J["el_r"]).normalized() * 0.045 * s)).length) < 0.06 * s:
            reg = "skin"
        else:
            best, reg, bone = 1e9, "top", ""
            for a, b, rg, an in segs:
                ab = b - a
                t = max(0.0, min(1.0, (c - a).dot(ab) / max(ab.length_squared, 1e-9)))
                d = (a + ab * t - c).length
                if d < best:
                    best, reg, bone = d, rg, an
            if reg == "sleeve":
                reg = "top"
            if bone == "pelvis" and reg == "top" and c.z < J["pelvis"].z + 0.05 * s:
                reg = "pants"
            headish = bone == "head" or (bone == "neck" and c.z > J["head"].z - 0.03 * s)
            if reg == "head":
                reg = "skin"
            if headish and not bald:
                d = c - hc
                front = d.dot(fwd)
                face = front > 0.015 * s and -0.10 * s < d.z < 0.03 * s and abs(d.x) < 0.07 * s
                if not face and d.z > (-0.11 * s if hair_long else -0.035 * s):
                    reg = "hair"
        f.material_index = order.index(reg)
        f.smooth = True
    if not bald:   # hair volume: a cap a little larger than the skull, open over the face
        cap_c = hc + Vector((0, 0.012 * s, 0.012 * s)) - fwd * 0.0
        res = bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=0.083 * s,
                                        matrix=Matrix.Translation(cap_c) @ Matrix.Diagonal(
                                            (0.98, 1.08, 1.05 if not hair_long else 1.25, 1)))
        cv = res["verts"]
        def _drop(v):
            d = v.co - cap_c
            fr = d.dot(fwd)
            if hair_long:
                return (fr > 0.03 * s and d.z < 0.03 * s) or d.z < -0.15 * s
            return (fr > -0.015 * s and d.z < 0.025 * s) or d.z < -0.05 * s
        drop = [v for v in cv if _drop(v)]
        bmesh.ops.delete(bm, geom=drop, context="VERTS")
        if hair_long:
            for v in cv:
                if v.is_valid and (v.co - cap_c).z < 0:
                    v.co.z -= 0.06 * s
        for v in cv:
            if v.is_valid:
                for ff in v.link_faces:
                    ff.material_index = order.index("hair")
                    ff.smooth = True
    if bag == "backpack":
        back = J["chest"] + Vector((0, 0.17 * s * g, -0.06 * s))
        res = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(back) @
                                    Matrix.Diagonal((0.28 * s, 0.14 * s, 0.40 * s, 1)))
        for v in res["verts"]:
            for ff in v.link_faces:
                ff.material_index = 0
    bm.to_mesh(newme)
    bm.free()
    ob.location = location
    ob.rotation_euler = (0, 0, rot_z)
    out = [ob]
    if bag == "suitcase":
        side = 0.40 if rng.random() < 0.5 else -0.40
        so = suitcase(Vector(location) + Matrix.Rotation(rot_z, 3, "Z") @ Vector((side, 0.08, 0)),
                      rot_z + rng.uniform(-0.4, 0.4), coll, rng=rng, name=name + ".suitcase")
        out += so
    return out


def suitcase(location, rot_z=0.0, collection=None, rng=None, name="suitcase", size=(0.40, 0.25, 0.62)):
    """Hard-shell spinner: rounded subdivided shell with ribs, zip line, telescoping handle, 4 spinner wheels."""
    rng = rng or random.Random()
    coll = collection or bpy.context.collection
    w, d, h = size
    col = rng.choice(["1c1d20", "2a2d33", "3b4250", "8d8f93", "b9b4aa", "5b3a2b", "1f3050", "c7c2b6"])
    shell = bpy.data.materials.get("q9_shell_" + col)
    if shell is None:
        shell, hh, out = _new_mat("q9_shell_" + col)
        b = _principled(hh, Base_Color=M.srgb(col), Roughness=0.32, Coat_Weight=0.5, Coat_Roughness=0.15)
        hh.link(b.outputs[0], out.inputs["Surface"])
        shell.diffuse_color = M.srgb(col)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, 0, 0.06 + h / 2)) @ Matrix.Diagonal((w, d, h, 1)))
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=True)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(shell)
    me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    md = ob.modifiers.new("sub", "SUBSURF")
    md.levels = md.render_levels = 2
    hb = bmesh.new()
    blk = _hw_materials()[0]
    for sx in (-1, 1):
        _tube(hb, [(sx * 0.10, d / 2 + 0.008, 0.06 + h), (sx * 0.10, d / 2 + 0.008, 0.06 + h + 0.38)], 0.008, seg=8)
        for sy in (-1, 1):
            _cyl_local(hb, (sx * (w / 2 - 0.04), sy * (d / 2 - 0.04), 0.03), (1, 0, 0), 0.028, 0.02, seg=12)
    _tube(hb, [(-0.11, d / 2 + 0.008, 0.06 + h + 0.38), (0.11, d / 2 + 0.008, 0.06 + h + 0.38)], 0.012, seg=8)
    hme = bpy.data.meshes.new(name + ".hw")
    hb.to_mesh(hme)
    hb.free()
    hme.materials.append(blk)
    ho = bpy.data.objects.new(hme.name, hme)
    coll.objects.link(ho)
    ho.parent = ob
    ob.location = location
    ob.rotation_euler = (0, 0, rot_z)
    return [ob, ho]


# ======================================================================================================
# planters with leaf-card shrubs
# ======================================================================================================
def _leaf(bm, base, direction, up, length, width, uvl, curl=0.25):
    """One curved leaf as a 2x4 strip with a leaf_uv layer (u base->tip, v across)."""
    d = direction.normalized()
    side = d.cross(up).normalized()
    nrm = side.cross(d).normalized()
    rows = []
    for i in range(5):
        u = i / 4
        wdt = width * math.sin(math.pi * min(1.0, u * 1.05)) * (1.0 - 0.3 * u) + 0.002
        p = base + d * (length * u) - nrm * (curl * length * u * u)
        rows.append((p - side * wdt / 2, p, p + side * wdt / 2, u))
    vs = [[bm.verts.new(r[0]), bm.verts.new(r[1]), bm.verts.new(r[2])] for r in rows]
    for i in range(4):
        for j in range(2):
            f = bm.faces.new((vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]))
            for lp, (ii, jj) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[uvl].uv = (ii / 4, jj / 2)


def planter_v2(p0, p1, collection=None, height=0.55, depth=0.45, rng=None, name="planter_v2",
               leaves_per_m=650, leaf_len=(0.07, 0.15)):
    """Dark planter trough p0->p1 (plan points) with dense shrubs of real leaf geometry (curved leaf strips,
    leaf_uv for veins, per-leaf colour via 'Random Per Island' in materials.plant_leaf)."""
    rng = rng or random.Random(5)
    coll = collection or bpy.context.collection
    a, b = Vector((*p0, 0)), Vector((*p1, 0))
    L = (b - a).length
    ang = math.atan2(b.y - a.y, b.x - a.x)
    bm = bmesh.new()
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((L / 2, 0, height / 2)) @
                                Matrix.Diagonal((L, depth, height, 1)))
    me_box = bpy.data.meshes.new(name + ".box")
    bm.to_mesh(me_box)
    bm.free()
    me_box.materials.append(M.get("plastic_black"))
    box = bpy.data.objects.new(me_box.name, me_box)
    coll.objects.link(box)
    lb = bmesh.new()
    uvl = lb.loops.layers.uv.new("leaf_uv")
    # bush centres along the trough
    k = max(1, int(L / 0.35))
    centres = [Vector((L * (i + 0.5) / k + rng.uniform(-0.06, 0.06), rng.uniform(-0.08, 0.08),
                       height + rng.uniform(0.16, 0.28))) for i in range(k)]
    n = int(L * leaves_per_m)
    for _ in range(n):
        c = rng.choice(centres)
        th = rng.uniform(0, 2 * math.pi)
        ph = math.acos(rng.uniform(-0.25, 1.0))
        r = rng.uniform(0.12, 0.30)
        dirv = Vector((math.sin(ph) * math.cos(th), math.sin(ph) * math.sin(th) * 0.8, math.cos(ph)))
        base = c + dirv * r * 0.55
        if base.z < height + 0.02:
            base.z = height + 0.02
        d = (dirv + Vector((rng.gauss(0, 0.35), rng.gauss(0, 0.35), rng.uniform(0.0, 0.3)))).normalized()
        _leaf(lb, base, d, Vector((0, 0, 1)) if abs(d.z) < 0.95 else Vector((1, 0, 0)),
              rng.uniform(*leaf_len), rng.uniform(0.03, 0.055), uvl, curl=rng.uniform(0.1, 0.4))
    lme = bpy.data.meshes.new(name + ".leaves")
    lb.to_mesh(lme)
    lb.free()
    leaf = M.get("plant_leaf")
    if leaf.node_tree.nodes.get("param:use_uv"):
        leaf.node_tree.nodes["param:use_uv"].outputs[0].default_value = 1.0
    lme.materials.append(leaf)
    lme.shade_smooth()
    lo = bpy.data.objects.new(lme.name, lme)
    coll.objects.link(lo)
    lo.parent = box
    box.location = a
    box.rotation_euler = (0, 0, ang)
    return box


# ======================================================================================================
# the lounge, v2
# ======================================================================================================
def _delete(obs):
    for o in obs:
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)


def build_lounge_v2(collection=None, center_x=1.5, front_y=-0.08, seed=7, people=58, seated_frac=0.55,
                    chair_color="8e9270", ceiling_holes=True, hole_density=200.0, plenum_glow=6.0,
                    chandeliers=True, chandelier_caustics=True, plants=True, figures=True, **kw):
    """The lounge beyond the storefront, built with the v2 parts. kw go to backdrop.build_lounge_backdrop
    (width, depth, door, field_z, rings, ring_center, carpet, hex_zone, chair_groups, bar, lights,
    light_watts, light_kelvin, ceiling_glow). Returns the root Empty."""
    rng = random.Random(seed + 101)
    root = BD.build_lounge_backdrop(collection, center_x=center_x, front_y=front_y, seed=seed, people=0, **kw)
    coll = root.users_collection[0]
    kids = list(root.children)
    width = kw.get("width", 24.0)
    depth = kw.get("depth", 15.0)
    field_z = kw.get("field_z", 3.75)
    rings = kw.get("rings") or [(7.5, 5.6, 3.30), (10.0, 7.6, 3.00)]
    rc = kw.get("ring_center") or (center_x + 0.5, front_y - 5.2)
    zc = rings[-1][2]
    new = []
    # ---- ceiling: drop the painted perforation field, add real holes + plenum
    if ceiling_holes:
        ce = next(o for o in kids if o.name.startswith("lounge.ceiling"))
        bm = bmesh.new()
        bm.from_mesh(ce.data)
        mi = [i for i, mm in enumerate(ce.data.materials) if mm and mm.name == "lounge_perforated_ceiling"]
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in mi], context="FACES")
        bm.to_mesh(ce.data)
        bm.free()
        a0, b0, _ = rings[0]
        panel, plenum = perforated_ceiling(rc, a0, b0, field_z, coll, seed=seed, density=hole_density,
                                           glow=plenum_glow)
        new += [panel, plenum]
    # ---- chairs -> v2 (remember transforms; seats for people)
    seats = []
    chairs = [o for o in kids if o.name.startswith("lounge.chair")]
    for o in chairs:
        seats.append((o.location.x, o.location.y, o.rotation_euler.z))
    _delete(chairs)
    for (x, y, rz) in seats:
        new.append(lounge_chair_v2((x, y, 0.0), rz, coll, name="lounge.chair_v2", color=chair_color))
    # ---- chandeliers
    if chandeliers:
        kids = list(root.children)
        _delete([o for o in kids if o.name.startswith("lounge.chandelier")])
        for (cxp, cyp, cz) in ((center_x - 0.8, front_y - 11.0, 2.55), (center_x + 5.0, front_y - 10.6, 2.5),
                               (center_x - 6.0, front_y - 9.5, 2.5)):
            new += chandelier_v2((cxp, cyp, cz + 0.1), rng=rng, collection=coll, name="lounge.chandelier_v2",
                                 drop=max(0.1, zc - cz - 0.1), caustics=chandelier_caustics)
    # ---- planters
    if plants:
        kids = list(root.children)
        _delete([o for o in kids if o.name.startswith("lounge.planter")])
        new.append(planter_v2((center_x - 3.0, front_y - 9.6), (center_x + 3.5, front_y - 9.6), coll, rng=rng,
                              name="lounge.planter_back_v2"))
        new.append(planter_v2((center_x + 2.0, front_y - 6.2), (center_x + 3.6, front_y - 6.2), coll, rng=rng,
                              name="lounge.planter_mid_v2", height=0.45))
    # ---- people
    if figures and people:
        rng.shuffle(seats)
        n_seated = min(len(seats), int(round(people * seated_frac)))
        for i in range(n_seated):
            sx, sy, rz = seats[i]
            new += figure((sx, sy - 0.0, 0.0), rz, "sit", rng.uniform(1.55, 1.88), rng, coll, "lounge.figure",
                          bag="backpack" if rng.random() < 0.2 else None, build=rng.uniform(0.9, 1.2))
            if rng.random() < 0.35:
                off = Matrix.Rotation(rz, 3, "Z") @ Vector((rng.choice([-0.55, 0.55]), 0.1, 0))
                new += suitcase(Vector((sx, sy, 0)) + off, rz + rng.uniform(-0.5, 0.5), coll, rng=rng,
                                name="lounge.suitcase")
        occupied = [(s[0], s[1]) for s in seats]
        placed, tries = 0, 0
        n_stand = people - n_seated
        while placed < n_stand and tries < 4000:
            tries += 1
            if rng.random() < 0.3:
                px_, py_ = center_x + 6.0 + rng.uniform(-1.6, 1.4), front_y - 6.8 + rng.uniform(1.3, 2.6)
            else:
                px_ = rng.uniform(center_x - 7.0, center_x + 7.5)
                py_ = rng.uniform(front_y - 12.0, front_y - 2.0)
            if any((px_ - ox) ** 2 + (py_ - oy) ** 2 < 0.7 ** 2 for ox, oy in occupied):
                continue
            pose = rng.choices(["stand", "phone", "walk"], [0.45, 0.35, 0.2])[0]
            hgt = rng.uniform(1.55, 1.92) if rng.random() > 0.08 else rng.uniform(1.05, 1.3)
            new += figure((px_, py_, 0.0), rng.uniform(0, 2 * math.pi), pose, hgt, rng, coll, "lounge.figure",
                          bag=rng.choice([None, None, "backpack", "suitcase"]), build=rng.uniform(0.9, 1.2))
            occupied.append((px_, py_))
            placed += 1
    _parent([o for o in new if o.parent is None], root)
    root["sfo_kind"] = "lounge_backdrop_v2"
    return root
