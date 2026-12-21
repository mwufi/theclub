"""main_walls.py - M6: the main room's vertical surfaces that are not features (SFO Club main room).

References: IMG_4979 / 4985 (shimmer wall, louvered wood panels, menu totem, buffet back wall), IMG_4985 / 4991
(phone-room fronts with tree-ring etched glass), IMG_4991 (kitchen double swing doors on the green tile wall by the
bar), IMG_4985 (painted walls, wall TV in a frame).

What it builds (real geometry, real-world metres, z up from the finished floor)
-------------------------------------------------------------------------------
* shimmer_wall()      the shimmering textured wallcovering behind the buffet: a true displaced relief (vertically
                      drawn "rivulet" ripples + droplet dimples, 3-5 mm deep, meshed at 4-5 mm) in a pearl-silver
                      metallic glaze, hung in 1 m drops with butt seams, raked by a concealed LED grazing slot at
                      its head so every ripple throws a glint - the sparkle in the photos is that grazer.
* louvered_panel()    wood-clad panel (cherry veneer, woodcraft joinery: grain per piece, eased arrises) with
                      inset louvered access doors: mortised stiles/rails, 45 deg blades, 3 mm door reveals, a
                      black cavity behind, cam-lock cylinders.
* phone_room_front()  black anodised storefront: 50 mm face mullions, head, floor shoe, glass doors with wide
                      stiles and tall offset pulls, a bronze room plaque, and 12 mm acid-etched glass carrying an
                      ORIGINAL tree-ring line graphic (generated here: several ring systems with uneven growth
                      years, wobbly outlines, dry breaks in the lines, radial checks) printed in olive-gold.
                      Optional lit rooms behind (partitions, back wall, ceiling light, chair, desk ledge) so the
                      frosted glass glows the way it does in the photos.
* kitchen_doors()     double-acting impact doors: 25 mm black polyethylene leaves with rounded edges, rounded-rect
                      view windows in black rubber gaskets, stainless edge guards and pivot cover plates,
                      textured kick plates, stainless jamb trim, a bright back-of-house corridor behind.
* painted_wall()      drywall (orange-peel white paint) with a dark recessed base, optional openings and corner
                      guards.
* thermostat(), outlet(), wall_tv(), menu_totem()   wall furniture: a generic digital thermostat (lit digits),
                      decorator outlets / USB / switch plates, a wall TV in a white lacquered (or black) frame and a
                      free-standing digital menu totem; screen content is invented (no logos, no real brands).
* buffet_back_wall(), place_in_main_room()   assemblies in the M0 measured frame.

Conventions (shared with M9): every builder works in a LOCAL frame where the wall face is the plane y = 0 and the
room is on +y; x runs along the wall from x = 0; z up from the floor. `location` is where local (0, 0, 0) goes,
`rotation_z` turns local +y to face the room. Every builder takes (location, rotation_z, collection, seed,
**params) and returns its root Empty; parts are children of the root.

Dependencies: materials.py, woodcraft.py (cherry joinery), lighting_physical.py (grazer photometry, CCT colour).
"""
import math
import os
import random

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

import materials as M

try:
    import woodcraft as WC
except Exception:  # pragma: no cover
    WC = None
try:
    import lighting_physical as LP
except Exception:  # pragma: no cover
    LP = None

TAU = 2.0 * math.pi
EFFICACY = LP.EFFICACY if LP else 683.0 / 4.0

if WC is not None:
    # IMG_4979 / 4985: the louvered panels and the buffet bulkhead are a warm orange cherry, satin lacquer
    WC.WOOD_PRESETS.setdefault("m6_cherry", dict(
        light="b4703f", dark="7a4220", ring=95, ring_c=0.36, fig_c=0.34, pore=0.22, cathedral=0.45, pith=0.06,
        tone=0.07, hue=0.012, streak=0.0, knot=0.0, rough=0.42, coat=1.0, coat_rough=0.24, slat_var=0.2,
        aniso=0.3))


# ==================================================================================================================
# small utilities
# ==================================================================================================================
def _srgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple((v / 12.92) if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)


def _cct(kelvin):
    if LP:
        rgb = LP.cct_rgb(kelvin)
        m = max(rgb)
        return tuple(v / m for v in rgb), m
    return (1.0, 0.8, 0.6), 1.0


def _root(name, location, rotation_z, collection):
    coll = collection or bpy.context.scene.collection
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.3
    coll.objects.link(e)
    e.location = Vector(location)
    e.rotation_euler = (0.0, 0.0, rotation_z)
    e["m6_piece"] = name
    return e, coll


def _parent(ob, root):
    ob.parent = root
    return ob


class Acc:
    """Accumulates bmesh pieces (local coordinates) with per-piece materials and optional UVs into one mesh."""

    def __init__(self):
        self.v, self.f, self.fm, self.uv = [], [], [], []
        self.mats = []
        self.has_uv = False

    def mi(self, mat):
        if isinstance(mat, str):
            mat = get_mat(mat)
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def add(self, bm, mat, matrix=None, uv_fn=None):
        idx = self.mi(mat)
        bm.normal_update()
        base = len(self.v)
        mx = matrix or Matrix.Identity(4)
        lookup = {}
        for i, vv in enumerate(bm.verts):
            lookup[vv] = base + i
            self.v.append(tuple(mx @ vv.co))
        flip = mx.determinant() < 0
        for fc in bm.faces:
            loops = list(fc.loops)[::-1] if flip else list(fc.loops)
            self.f.append(tuple(lookup[l.vert] for l in loops))
            self.fm.append(idx)
            for l in loops:
                if uv_fn is not None:
                    self.has_uv = True
                    self.uv.append(uv_fn(mx @ l.vert.co, fc.normal))
                else:
                    self.uv.append((0.0, 0.0))
        bm.free()

    def finish(self, name, coll, root=None, smooth=False, sharp_deg=35.0):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        for m in self.mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", self.fm)
        if self.has_uv:
            uvl = me.uv_layers.new(name="UVMap")
            flat = [c for p in self.uv for c in p]
            uvl.data.foreach_set("uv", flat)
        me.update()
        if smooth:
            me.shade_smooth()
            try:
                me.set_sharp_from_angle(angle=math.radians(sharp_deg))
            except Exception:
                pass
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        if root is not None:
            ob.parent = root
        return ob


def box(x0, x1, y0, y1, z0, z1):
    bm = bmesh.new()
    mx = Matrix.LocRotScale(Vector(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)), None,
                            Vector((max(x1 - x0, 1e-6), max(y1 - y0, 1e-6), max(z1 - z0, 1e-6))))
    bmesh.ops.create_cube(bm, size=1.0, matrix=mx)
    return bm


def ease(bm, width=0.0012, segments=2, angle=30.0):
    bm.normal_update()
    edges = [e for e in bm.edges if len(e.link_faces) == 2 and
             e.link_faces[0].normal.angle(e.link_faces[1].normal, 0.0) > math.radians(angle)]
    if edges and width > 0:
        bmesh.ops.bevel(bm, geom=edges, offset=width, offset_type="OFFSET", segments=segments, profile=0.5,
                        affect="EDGES", clamp_overlap=True)
    return bm


def rrect(w, h, r, seg=6, cx=0.0, cz=0.0):
    """CCW rounded rectangle outline (x, z) centred on (cx, cz); 4*(seg+1) points."""
    r = min(r, w / 2 - 1e-5, h / 2 - 1e-5)
    pts = []
    corners = [(w / 2 - r, h / 2 - r, 0.0), (-w / 2 + r, h / 2 - r, 0.5 * math.pi),
               (-w / 2 + r, -h / 2 + r, math.pi), (w / 2 - r, -h / 2 + r, 1.5 * math.pi)]
    for (ox, oz, a0) in corners:
        for i in range(seg + 1):
            a = a0 + 0.5 * math.pi * i / seg
            pts.append((cx + ox + r * math.cos(a), cz + oz + r * math.sin(a)))
    return pts


def prism_xz(poly, y0, y1):
    """Extrude a CCW (x, z) outline along y from y0 to y1 (closed solid)."""
    bm = bmesh.new()
    a = [bm.verts.new((p[0], y0, p[1])) for p in poly]
    b = [bm.verts.new((p[0], y1, p[1])) for p in poly]
    bm.faces.new(a)
    bm.faces.new(b[::-1])
    n = len(poly)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], b[i], b[j], a[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def ring_xz(outer, inner, y0, y1):
    """Solid between two outlines with the same point count (a gasket / frame with a hole)."""
    bm = bmesh.new()
    n = len(outer)
    oa = [bm.verts.new((p[0], y0, p[1])) for p in outer]
    ob = [bm.verts.new((p[0], y1, p[1])) for p in outer]
    ia = [bm.verts.new((p[0], y0, p[1])) for p in inner]
    ib = [bm.verts.new((p[0], y1, p[1])) for p in inner]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((oa[i], oa[j], ia[j], ia[i]))
        bm.faces.new((ob[j], ob[i], ib[i], ib[j]))
        bm.faces.new((oa[j], oa[i], ob[i], ob[j]))
        bm.faces.new((ia[i], ia[j], ib[j], ib[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def cyl_y(cx, cz, y0, y1, r, seg=24):
    pts = [(cx + r * math.cos(TAU * i / seg), cz + r * math.sin(TAU * i / seg)) for i in range(seg)]
    return prism_xz(pts, y0, y1)


def tube(points, r, seg=12):
    """Swept circle along a polyline (closed ends)."""
    bm = bmesh.new()
    pts = [Vector(p) for p in points]
    rings = []
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        u = t.cross(up).normalized()
        w = t.cross(u).normalized()
        rings.append([bm.verts.new(p + r * (math.cos(TAU * k / seg) * u + math.sin(TAU * k / seg) * w))
                      for k in range(seg)])
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(seg):
            kk = (k + 1) % seg
            bm.faces.new((a[k], a[kk], b[kk], b[k]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def _boolean_cut(ob, cutters):
    """Apply EXACT difference with each cutter (cutters are deleted). Leave 0.1 mm gaps on coplanar faces."""
    for c in cutters:
        c.parent = ob.parent
        c.matrix_parent_inverse = Matrix.Identity(4)
        c.matrix_basis = ob.matrix_basis.copy()
        mod = ob.modifiers.new("cut", "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.solver = "EXACT"
        mod.object = c
        c.hide_render = True
        c.hide_viewport = True
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    bpy.data.meshes.remove(old)
    for c in cutters:
        cm = c.data
        bpy.data.objects.remove(c)
        if cm and cm.users == 0:
            bpy.data.meshes.remove(cm)
    return ob


def _bm_object(name, bm, mat, coll):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(get_mat(mat) if isinstance(mat, str) else mat)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


# ==================================================================================================================
# 2D fields (numpy) - smooth noise for relief and artwork
# ==================================================================================================================
def fft_noise(shape, lx_px, lz_px, seed, octave_mix=0.0):
    """Gaussian-filtered white noise, std 1. shape=(rows=z, cols=x); lx/lz = correlation lengths in pixels.
    Periodic (wraps), which is harmless at our sizes."""
    rng = np.random.default_rng(seed)
    w = rng.standard_normal(shape).astype(np.float32)
    F = np.fft.rfft2(w)
    kz = np.fft.fftfreq(shape[0])[:, None]
    kx = np.fft.rfftfreq(shape[1])[None, :]
    g = np.exp(-2.0 * (math.pi ** 2) * ((kx * lx_px) ** 2 + (kz * lz_px) ** 2))
    if octave_mix > 0:
        g = g + octave_mix * np.exp(-2.0 * (math.pi ** 2) * ((kx * lx_px * 0.35) ** 2 + (kz * lz_px * 0.35) ** 2))
    out = np.fft.irfft2(F * g, s=shape).astype(np.float32)
    out -= out.mean()
    out /= (out.std() + 1e-9)
    return out


# ==================================================================================================================
# materials
# ==================================================================================================================
class _T:
    """Tiny node-tree helper."""

    def __init__(self, mat):
        self.m = mat
        self.nt = mat.node_tree
        self.N = self.nt.nodes
        self.L = self.nt.links

    def n(self, typ, **kw):
        nd = self.N.new(typ)
        for k, v in kw.items():
            setattr(nd, k, v)
        return nd

    def link(self, a, b):
        self.L.new(a, b)

    def math(self, op, *args, clamp=False):
        nd = self.n("ShaderNodeMath", operation=op)
        nd.use_clamp = clamp
        for i, x in enumerate(args):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                nd.inputs[i].default_value = x
            else:
                self.link(x, nd.inputs[i])
        return nd.outputs[0]

    def noise(self, vec, scale, detail=3.0, rough=0.55):
        nd = self.n("ShaderNodeTexNoise")
        nd.inputs["Scale"].default_value = scale
        nd.inputs["Detail"].default_value = detail
        nd.inputs["Roughness"].default_value = rough
        if vec is not None:
            self.link(vec, nd.inputs["Vector"])
        return nd

    def obj(self):
        return self.n("ShaderNodeTexCoord").outputs["Object"]

    def mapping(self, vec, scale=(1, 1, 1)):
        nd = self.n("ShaderNodeMapping")
        nd.inputs["Scale"].default_value = scale
        self.link(vec, nd.inputs["Vector"])
        return nd.outputs[0]

    def bump(self, h, strength=1.0, distance=1.0):
        nd = self.n("ShaderNodeBump")
        nd.inputs["Strength"].default_value = strength
        nd.inputs["Distance"].default_value = distance
        self.link(h, nd.inputs["Height"])
        return nd.outputs[0]

    def mix_shader(self, fac, a, b):
        nd = self.n("ShaderNodeMixShader")
        if isinstance(fac, (int, float)):
            nd.inputs[0].default_value = fac
        else:
            self.link(fac, nd.inputs[0])
        self.link(a, nd.inputs[1])
        self.link(b, nd.inputs[2])
        return nd.outputs[0]

    def out(self, sh):
        o = [n for n in self.N if n.type == "OUTPUT_MATERIAL"][0]
        self.link(sh, o.inputs["Surface"])


def _new(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, _T(m), m.node_tree.nodes["Principled BSDF"]


def _P(b, **kw):
    for k, v in kw.items():
        key = k.replace("_", " ")
        if isinstance(v, bpy.types.NodeSocket):
            b.id_data.links.new(v, b.inputs[key])
        else:
            if isinstance(v, tuple) and len(v) == 3:
                v = (*v, 1.0)
            b.inputs[key].default_value = v


def _shadow_transparent(t, surface, tint=(1, 1, 1)):
    """Thin sheets: visible normally, transparent to shadow rays (caustics are off, see project notes)."""
    lp = t.n("ShaderNodeLightPath")
    tr = t.n("ShaderNodeBsdfTransparent")
    tr.inputs[0].default_value = (*tint, 1)
    return t.mix_shader(lp.outputs["Is Shadow Ray"], surface, tr.outputs[0])


def m_shimmer(name):
    """Pearl-silver glaze of the shimmer wallcovering (the relief is geometry): a pale silver-white body,
    a glassy clear coat (the wet look) and metallic mica flakes (per-cell random normal tilt) that sparkle."""
    m, t, b = _new(name)
    o = t.obj()
    n1 = t.noise(o, 1.6, 3.0)
    ramp = t.n("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*_srgb("c3c9ce"), 1)
    ramp.color_ramp.elements[1].color = (*_srgb("dfe0de"), 1)
    t.link(n1.outputs["Fac"], ramp.inputs[0])
    vor = t.n("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 600.0        # ~1.5 mm flakes
    t.link(o, vor.inputs["Vector"])
    # flake normal: random colour -> vector in [-1,1], mixed weakly into the geometric normal
    vm = t.n("ShaderNodeVectorMath", operation="MULTIPLY_ADD")
    vm.inputs[1].default_value = (2.0, 2.0, 2.0)
    vm.inputs[2].default_value = (-1.0, -1.0, -1.0)
    t.link(vor.outputs["Color"], vm.inputs[0])
    geo = t.n("ShaderNodeNewGeometry")
    mixn = t.n("ShaderNodeMix", data_type="VECTOR")
    mixn.inputs["Factor"].default_value = 0.09
    t.link(geo.outputs["Normal"], mixn.inputs[4])
    t.link(vm.outputs[0], mixn.inputs[5])
    nrm = t.n("ShaderNodeVectorMath", operation="NORMALIZE")
    t.link(mixn.outputs[1], nrm.inputs[0])
    _P(b, Base_Color=ramp.outputs[0], Metallic=0.8, Roughness=0.2, Coat_Weight=1.0, Coat_Roughness=0.03,
       Coat_IOR=1.5, Specular_IOR_Level=0.6)
    t.link(nrm.outputs[0], b.inputs["Normal"])
    m.diffuse_color = (*_srgb("d6d6d3"), 1)
    return m


def m_stainless(name):
    """Brushed #4 stainless: anisotropic, grain streaks in the roughness."""
    m, t, b = _new(name)
    o = t.mapping(t.obj(), (1.0, 1.0, 60.0))
    n = t.noise(o, 300.0, 4.0, 0.6)
    rough = t.math("MULTIPLY_ADD", n.outputs["Fac"], 0.14, 0.16)
    tg = t.n("ShaderNodeTangent", direction_type="RADIAL", axis="Z")
    _P(b, Base_Color=_srgb("c9cbcd"), Metallic=1.0, Roughness=rough, Anisotropic=0.55)
    t.link(tg.outputs[0], b.inputs["Tangent"])
    m.diffuse_color = (*_srgb("b8babc"), 1)
    return m


def m_anodized_black(name):
    m, t, b = _new(name)
    n = t.noise(t.obj(), 400.0, 3.0)
    _P(b, Base_Color=_srgb("1a1a1c"), Metallic=0.75, Roughness=t.math("MULTIPLY_ADD", n.outputs["Fac"], 0.08, 0.30),
       Anisotropic=0.2)
    m.diffuse_color = (*_srgb("141415"), 1)
    return m


def m_door_poly(name, color="161718"):
    """Impact-door leaf: high-density polyethylene, satin, faint orange-peel moulding texture."""
    m, t, b = _new(name)
    n = t.noise(t.obj(), 900.0, 2.0)
    _P(b, Base_Color=_srgb(color), Roughness=0.48, Specular_IOR_Level=0.45,
       Normal=t.bump(t.math("MULTIPLY", n.outputs["Fac"], 0.00006)))
    m.diffuse_color = (*_srgb(color), 1)
    return m


def m_kick_texture(name):
    """Textured (leather-grain) kick plate on the black leaves."""
    m, t, b = _new(name)
    v = t.n("ShaderNodeTexVoronoi")
    v.inputs["Scale"].default_value = 450.0
    t.link(t.obj(), v.inputs["Vector"])
    _P(b, Base_Color=_srgb("101112"), Roughness=0.62,
       Normal=t.bump(t.math("MULTIPLY", v.outputs["Distance"], 0.00025)))
    m.diffuse_color = (*_srgb("101112"), 1)
    return m


def m_rubber(name):
    m, t, b = _new(name)
    _P(b, Base_Color=_srgb("0c0c0c"), Roughness=0.7, Specular_IOR_Level=0.35)
    m.diffuse_color = (0.01, 0.01, 0.01, 1)
    return m


def m_glass_thin(name, tint=(0.94, 0.97, 0.95)):
    """Clear 6-12 mm glass rendered as a solid slab for the camera, transparent for shadow rays."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = _T(m)
    t.N.remove(t.N["Principled BSDF"])
    g = t.n("ShaderNodeBsdfGlass")
    g.inputs["IOR"].default_value = 1.52
    g.inputs["Roughness"].default_value = 0.0
    g.inputs["Color"].default_value = (*tint, 1)
    t.out(_shadow_transparent(t, g.outputs[0], tint))
    m.diffuse_color = (0.8, 0.9, 0.9, 0.3)
    return m


def m_paint(name, color="ebe8e1", rough=0.86):
    """Eggshell latex paint on drywall: faint orange-peel roller texture."""
    m, t, b = _new(name)
    n = t.noise(t.obj(), 260.0, 3.0, 0.6)
    n2 = t.noise(t.obj(), 3.0, 2.0)
    ramp = t.n("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    ramp.inputs["Factor"].default_value = 1.0
    ramp.inputs[6].default_value = (*_srgb(color), 1)
    t.link(t.math("MULTIPLY_ADD", n2.outputs["Fac"], 0.04, 0.98), ramp.inputs[7])
    _P(b, Base_Color=ramp.outputs[2], Roughness=rough, Specular_IOR_Level=0.32,
       Normal=t.bump(t.math("MULTIPLY", n.outputs["Fac"], 0.00009)))
    m.diffuse_color = (*_srgb(color), 1)
    return m


def m_base_dark(name):
    """Dark recessed base: satin charcoal paint on MDF."""
    m, t, b = _new(name)
    n = t.noise(t.obj(), 300.0, 2.0)
    _P(b, Base_Color=_srgb("1d1c1b"), Roughness=0.45, Specular_IOR_Level=0.45,
       Normal=t.bump(t.math("MULTIPLY", n.outputs["Fac"], 0.00004)))
    m.diffuse_color = (*_srgb("1d1c1b"), 1)
    return m


def m_lacquer(name, color="e7e4dc", rough=0.28):
    m, t, b = _new(name)
    _P(b, Base_Color=_srgb(color), Roughness=rough, Coat_Weight=0.5, Coat_Roughness=0.12)
    m.diffuse_color = (*_srgb(color), 1)
    return m


def m_gloss_black(name):
    m, t, b = _new(name)
    _P(b, Base_Color=_srgb("0b0b0c"), Roughness=0.12, Coat_Weight=0.6, Coat_Roughness=0.03)
    m.diffuse_color = (0.01, 0.01, 0.01, 1)
    return m


def m_bronze(name):
    m, t, b = _new(name)
    o = t.mapping(t.obj(), (1.0, 1.0, 40.0))
    n = t.noise(o, 250.0, 3.0)
    _P(b, Base_Color=_srgb("9c7a4c"), Metallic=1.0, Roughness=t.math("MULTIPLY_ADD", n.outputs["Fac"], 0.12, 0.22))
    m.diffuse_color = (*_srgb("8a6a40"), 1)
    return m


def m_cavity(name):
    m, t, b = _new(name)
    _P(b, Base_Color=_srgb("0a0a0a"), Roughness=0.9)
    m.diffuse_color = (0.01, 0.01, 0.01, 1)
    return m


def m_leather_tan(name):
    m, t, b = _new(name)
    v = t.n("ShaderNodeTexVoronoi")
    v.inputs["Scale"].default_value = 220.0
    t.link(t.obj(), v.inputs["Vector"])
    _P(b, Base_Color=_srgb("b88a5c"), Roughness=0.5, Coat_Weight=0.2, Coat_Roughness=0.3,
       Normal=t.bump(t.math("MULTIPLY", v.outputs["Distance"], 0.0003)))
    m.diffuse_color = (*_srgb("b88a5c"), 1)
    return m


def m_tile_green(name):
    """Stand-in for M9's dark green tile when the kitchen doors are previewed on their own."""
    m, t, b = _new(name)
    _P(b, Base_Color=_srgb("1f2e28"), Roughness=0.25, Coat_Weight=0.3)
    m.diffuse_color = (*_srgb("1f2e28"), 1)
    return m


def m_etched_glass(name, image, ink=(0.34, 0.31, 0.10), frost=(0.95, 0.95, 0.94), clear=0.14):
    """Acid-etched 12 mm glass with a printed ring graphic. image R = ink coverage (0..1).
    Front: thin glossy glass layer (Fresnel) over the etched body. Body = translucent frost (glows when the room
    behind is lit) with a little straight-through transparency; ink = a dense olive-gold ceramic frit (diffuse,
    weakly translucent). Shadow rays pass (transparent sheet)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = _T(m)
    t.N.remove(t.N["Principled BSDF"])
    uv = t.n("ShaderNodeUVMap")
    tex = t.n("ShaderNodeTexImage")
    tex.image = image
    tex.interpolation = "Cubic"
    tex.extension = "EXTEND"
    t.link(uv.outputs[0], tex.inputs[0])
    sep = t.n("ShaderNodeSeparateColor")
    t.link(tex.outputs["Color"], sep.inputs[0])
    inkf = sep.outputs[0]
    tl = t.n("ShaderNodeBsdfTranslucent")
    tl.inputs[0].default_value = (*frost, 1)
    tr = t.n("ShaderNodeBsdfTransparent")
    tr.inputs[0].default_value = (0.95, 0.97, 0.96, 1)
    df = t.n("ShaderNodeBsdfDiffuse")
    df.inputs[0].default_value = (*frost, 1)
    body_a = t.mix_shader(0.35, tl.outputs[0], df.outputs[0])       # etched face scatters both ways
    body = t.mix_shader(clear, body_a, tr.outputs[0])
    ik = t.n("ShaderNodeBsdfDiffuse")
    ik.inputs[0].default_value = (*ink, 1)
    ikt = t.n("ShaderNodeBsdfTranslucent")
    ikt.inputs[0].default_value = tuple(c * 0.5 for c in ink) + (1,)
    inks = t.mix_shader(0.25, ik.outputs[0], ikt.outputs[0])
    sh = t.mix_shader(inkf, body, inks)
    lw = t.n("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.08
    gl = t.n("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = 0.02
    fr = t.n("ShaderNodeFresnel")
    fr.inputs["IOR"].default_value = 1.52
    top = t.mix_shader(fr.outputs[0], sh, gl.outputs[0])
    t.out(_shadow_transparent(t, top, (0.9, 0.92, 0.9)))
    m.diffuse_color = (0.9, 0.9, 0.88, 1)
    return m


def m_screen(name, image, nits=250.0):
    """Display: emission from the image (nits ~ cd/m2 -> W/m2/sr via EFFICACY) under a glossy AR glass."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = _T(m)
    t.N.remove(t.N["Principled BSDF"])
    uv = t.n("ShaderNodeUVMap")
    tex = t.n("ShaderNodeTexImage")
    tex.image = image
    t.link(uv.outputs[0], tex.inputs[0])
    em = t.n("ShaderNodeEmission")
    t.link(tex.outputs["Color"], em.inputs["Color"])
    # Cycles emission strength 1 on white = radiance 1 W/m2/sr ~ EFFICACY cd/m2 (project convention)
    em.inputs["Strength"].default_value = nits / EFFICACY
    gl = t.n("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = 0.08
    gl.inputs["Color"].default_value = (0.35, 0.35, 0.35, 1)
    df = t.n("ShaderNodeBsdfDiffuse")
    df.inputs["Color"].default_value = (0.004, 0.004, 0.004, 1)
    fr = t.n("ShaderNodeFresnel")
    fr.inputs["IOR"].default_value = 1.5
    surf = t.mix_shader(fr.outputs[0], df.outputs[0], gl.outputs[0])
    add = t.n("ShaderNodeAddShader")
    t.link(em.outputs[0], add.inputs[0])
    t.link(surf, add.inputs[1])
    t.out(add.outputs[0])
    m.diffuse_color = (0.1, 0.1, 0.1, 1)
    return m


def m_emit(name, kelvin=3000.0, strength=5.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = _T(m)
    t.N.remove(t.N["Principled BSDF"])
    em = t.n("ShaderNodeEmission")
    rgb, _ = _cct(kelvin)
    em.inputs["Color"].default_value = (*rgb, 1)
    em.inputs["Strength"].default_value = strength
    t.out(em.outputs[0])
    return m


_MAT_FNS = {
    "m6_shimmer": m_shimmer,
    "m6_stainless": m_stainless,
    "m6_anodized_black": m_anodized_black,
    "m6_door_poly": m_door_poly,
    "m6_kick": m_kick_texture,
    "m6_rubber": m_rubber,
    "m6_glass": m_glass_thin,
    "m6_paint_white": m_paint,
    "m6_base_dark": m_base_dark,
    "m6_lacquer_white": m_lacquer,
    "m6_gloss_black": m_gloss_black,
    "m6_bronze": m_bronze,
    "m6_cavity": m_cavity,
    "m6_leather_tan": m_leather_tan,
    "m6_tile_green": m_tile_green,
    "m6_plastic_white": lambda n: (M.get("plastic_white")),
    "m6_plastic_black": lambda n: (M.get("plastic_black")),
}


def get_mat(name):
    """m6_* materials (built once and reused); woodcraft / library names fall through."""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    if name in _MAT_FNS:
        m = _MAT_FNS[name](name)
        if m.name != name and name.startswith("m6_") and not name.startswith("m6_plastic"):
            m.name = name
        return m
    if WC is not None and (name in WC.WOOD_PRESETS or name.startswith("wc_")):
        return WC.material(name)
    return M.get(name)


# ==================================================================================================================
# 1. shimmer wallcovering
# ==================================================================================================================
def shimmer_heightfield(nx, nz, res, seed=3, cell=0.016, stretch=3.5, relief=0.0045, panel_w=1.0, seam_depth=0.0006,
                        x_offset=0.0):
    """Height (m, toward the room) on an nz x nx grid at `res` m spacing.
    Look (IMG_4979 / 4985): sheeting water frozen on a wall - smooth vertical rivulets (elongated `stretch` x),
    beaded with droplets and their menisci, glassy smooth between. A grazing light turns every crest into a
    glint and every trough into a soft shadow."""
    lx, lz = cell / res, cell * stretch / res
    riv = fft_noise((nz, nx), lx, lz, seed)                                   # rivulets
    drop = fft_noise((nz, nx), 0.32 * cell / res, 0.42 * cell / res, seed + 1)  # droplets
    slow = fft_noise((nz, nx), 6 * cell / res, 20 * cell / res, seed + 2)       # drift of the relief depth
    # rivulets: ridged (|n| folded) so they read as flowing channels with rounded crests
    r = 1.0 - np.abs(riv)
    r = r * r
    # droplets: only the positive lobes, as rounded beads (smooth max with the channels)
    d = np.clip(drop - 0.6, 0.0, None)
    d = d / (d.max() + 1e-9)
    d = np.sqrt(d)
    h = 0.75 * (r - r.mean()) / (r.std() + 1e-9) * 0.35 + 0.55 * d
    h = h / (np.abs(h).max() + 1e-9)
    h = h * relief * (0.7 + 0.3 * np.tanh(slow))
    # butt seams between drops of wallcovering: a 1-2 px V groove
    xs = np.arange(nx) * res + x_offset
    dd = np.abs(((xs + panel_w / 2) % panel_w) - panel_w / 2)
    groove = np.clip(1.0 - dd / (1.5 * res), 0.0, 1.0)
    h = h - seam_depth * groove[None, :]
    return h.astype(np.float32)


def shimmer_wall(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=3, width=4.0, height=2.75, z0=0.0,
                 panel_w=1.0, res=0.004, relief=0.006, cell=0.016, stretch=3.5, grazer=True,
                 grazer_lm_per_m=3000.0, grazer_kelvin=4000.0, grazer_offset=0.045, soffit=True,
                 name="shimmer_wall"):
    """Shimmering textured wallcovering on a substrate, from z0 to z0+height, x 0..width, face at y ~ 0.

    res: mesh spacing (m). 4.5 mm resolves the droplets at hero distance; 8 mm is enough beyond ~4 m.
    relief: peak relief depth (m). cell: droplet size (m); stretch: vertical elongation of the rivulets.
    grazer: concealed LED slot at the head (lighting_physical.grazer_slot photometry), lm/m and CCT.
    soffit: a 0.15 m deep white return at the head so the slot has a ceiling to hide in (M3 owns the real one).
    Cost: ~ width*height/res^2 vertices (4 x 2.75 m at 4.5 mm = 0.54 M)."""
    root, coll = _root(name, location, rotation_z, collection)
    nx = int(round(width / res)) + 1
    nz = int(round(height / res)) + 1
    rx = width / (nx - 1)
    rz = height / (nz - 1)
    h = shimmer_heightfield(nx, nz, rx, seed, cell, stretch, relief, panel_w)
    # taper relief to zero within 6 mm of the edges (finished edge / returns)
    ex = np.minimum(np.arange(nx) * rx, (nx - 1 - np.arange(nx)) * rx)
    ez = np.minimum(np.arange(nz) * rz, (nz - 1 - np.arange(nz)) * rz)
    taper = np.clip(np.minimum(ex[None, :], ez[:, None]) / 0.006, 0, 1)
    h = h * taper + relief  # front face sits at y in [0, 2*relief]
    X, Z = np.meshgrid(np.arange(nx, dtype=np.float32) * rx, np.arange(nz, dtype=np.float32) * rz + z0)
    verts = np.stack([X, h, Z], axis=-1).reshape(-1, 3)
    ii = np.arange(nz - 1)[:, None] * nx + np.arange(nx - 1)[None, :]
    quads = np.stack([ii, ii + 1, ii + 1 + nx, ii + nx], axis=-1).reshape(-1, 4)
    me = bpy.data.meshes.new(name + ".relief")
    me.vertices.add(len(verts))
    me.vertices.foreach_set("co", verts.ravel())
    nq = len(quads)
    me.loops.add(nq * 4)
    me.loops.foreach_set("vertex_index", quads.ravel().astype(np.int32))
    me.polygons.add(nq)
    me.polygons.foreach_set("loop_start", (np.arange(nq) * 4).astype(np.int32))
    me.update(calc_edges=True)
    me.shade_smooth()
    me.materials.append(get_mat("m6_shimmer"))
    ob = bpy.data.objects.new(name + ".relief", me)
    coll.objects.link(ob)
    ob.parent = root
    # substrate behind + thin returns on the edges
    acc = Acc()
    acc.add(box(0.0, width, -0.016, 0.0005, z0, z0 + height), "m6_shimmer")
    if soffit:
        acc.add(box(-0.02, width + 0.02, -0.02, 0.16, z0 + height, z0 + height + 0.03), "m6_paint_white")
    acc.finish(name + ".substrate", coll, root)
    if grazer and LP is not None:
        g = LP.grazer_slot((0.0, 0.0), (width, 0.0), z0 + height, lumens_per_m=grazer_lm_per_m,
                           kelvin=grazer_kelvin, offset=grazer_offset, name=name + ".graze", collection=coll,
                           inset=0.02)
        for k in ("lens", "fin"):
            g[k].parent = root
    root["m6_width"] = width
    root["m6_height"] = height
    return root


# ==================================================================================================================
# 2. louvered wood panel
# ==================================================================================================================
def louvered_panel(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=5, width=1.40, height=2.75,
                   doors=2, louver_z=(1.30, 2.56), margin=0.07, mullion=0.05, depth=0.032, door_gap=0.003,
                   stile=0.052, rail=0.062, blade_w=0.034, blade_t=0.0065, blade_pitch=0.027, blade_deg=42.0,
                   wood="m6_cherry", board_w=0.47, name="louvered_panel"):
    """Wood-clad wall panel with inset louvered access doors (IMG_4979 / 4985, left of the shimmer wall).
    Cladding: vertical-grain veneer boards (board_w) with 3 mm shadow reveals; the louver zone (louver_z) holds
    `doors` doors, each a stile-and-rail frame with angled blades housed in the stiles (front edges lower, so
    the closet behind is screened), 3 mm reveals, a cam lock. A black cavity sits behind the blades."""
    root, coll = _root(name, location, rotation_z, collection)
    if WC is None:
        raise RuntimeError("woodcraft.py is required for louvered_panel")
    J = WC.Joinery()
    rng = random.Random(seed)
    zA, zB = louver_z
    d = depth
    vert = WC.Grain(along=2, across=0, depth=1, depth_ref=0.0)
    horiz = WC.Grain(along=0, across=2, depth=1, depth_ref=0.0)

    def piece(bm, grain, ew=0.0012):
        ease(bm, ew)
        J.add_bm(bm, Matrix.Identity(4), grain, wood, rng.random())
        bm.free()

    rev = 0.003
    # lower cladding boards (vertical grain) with shadow reveals
    nb = max(1, int(round(width / board_w)))
    bw = width / nb
    for i in range(nb):
        piece(box(i * bw + (rev / 2 if i else 0), (i + 1) * bw - (rev / 2 if i < nb - 1 else 0), -d, 0.0, 0.0,
                  zA - rev), vert)
    # surround of the louver zone: side margins and top band
    piece(box(0.0, margin, -d, 0.0, zA, zB), vert)
    piece(box(width - margin, width, -d, 0.0, zA, zB), vert)
    piece(box(0.0, width, -d, 0.0, zB + rev, height), horiz)
    # doors
    inner_w = width - 2 * margin - (doors - 1) * mullion
    dw = inner_w / doors
    cav = Acc()
    hw = Acc()
    for k in range(doors):
        x0 = margin + k * (dw + mullion) + door_gap
        x1 = x0 + dw - 2 * door_gap
        z0, z1 = zA + door_gap, zB - door_gap
        if k < doors - 1:
            piece(box(x1 + door_gap, x1 + door_gap + mullion, -d, 0.0, zA, zB), vert)
        yd0, yd1 = -d + 0.002, -0.001        # door face 1 mm proud of nothing: flush, slightly back
        piece(box(x0, x0 + stile, yd0, yd1, z0, z1), vert)
        piece(box(x1 - stile, x1, yd0, yd1, z0, z1), vert)
        piece(box(x0 + stile + 0.0002, x1 - stile - 0.0002, yd0, yd1, z0, z0 + rail), horiz)
        piece(box(x0 + stile + 0.0002, x1 - stile - 0.0002, yd0, yd1, z1 - rail, z1), horiz)
        # blades between the rails
        bx0, bx1 = x0 + stile - 0.006, x1 - stile + 0.006      # housed 6 mm into the stiles
        zz = z0 + rail + blade_pitch * 0.6
        a = math.radians(blade_deg)
        ym = (yd0 + yd1) / 2
        while zz < z1 - rail - blade_pitch * 0.4:
            # blade cross-section: rectangle blade_w x blade_t, rotated: front (room, +y) edge lower
            c, s = math.cos(a), math.sin(a)
            hwid, ht = blade_w / 2, blade_t / 2
            corners = [(-hwid, -ht), (hwid, -ht), (hwid, ht), (-hwid, ht)]
            # local u along the blade width (from back to front), v across thickness
            poly = []
            for (u, v) in corners:
                yy = ym + u * c - v * s
                zv = zz - u * s - v * c
                poly.append((yy, zv))
            bm = bmesh.new()
            vs0 = [bm.verts.new((bx0, p[0], p[1])) for p in poly]
            vs1 = [bm.verts.new((bx1, p[0], p[1])) for p in poly]
            bm.faces.new(vs0)
            bm.faces.new(vs1[::-1])
            for i in range(4):
                j = (i + 1) % 4
                bm.faces.new((vs0[i], vs0[j], vs1[j], vs1[i]))
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            ease(bm, 0.0012, 2)
            J.add_bm(bm, Matrix.Identity(4), horiz, wood, rng.random())
            bm.free()
            zz += blade_pitch
        # cam lock on the meeting stile
        lx = x1 - stile / 2 if k == 0 else x0 + stile / 2
        hw.add(cyl_y(lx, z0 + 0.16, yd1 - 0.001, yd1 + 0.0025, 0.011, 28), "metal_chrome")
        hw.add(box(lx - 0.0012, lx + 0.0012, yd1 + 0.0025, yd1 + 0.0028, z0 + 0.153, z0 + 0.167), "m6_cavity")
    cav.add(box(margin, width - margin, -0.30, -d - 0.0005, zA, zB), "m6_cavity")
    J.finish(name + ".wood", coll, parent=root)
    cav.finish(name + ".cavity", coll, root)
    hw.finish(name + ".hardware", coll, root, smooth=True)
    root["m6_width"] = width
    return root


# ==================================================================================================================
# 3. tree-ring graphic + phone-room fronts
# ==================================================================================================================
def tree_ring_graphic(length, height, ppm=360, seed=21, systems=None, ring_step=0.045, line_w=0.0032,
                      max_radius=(1.3, 1.9)):
    """ORIGINAL tree-ring line graphic for the etched glass (returns float32 array rows=z (bottom first) x cols).
    Each ring system: a pith somewhere along the front (often off the glass), annual rings with uneven growth
    (wide wet years, tight dry ones, a slow trend), an outline wobble in angle plus a 2D warp, dry-brush breaks
    in the lines, a few radial checks, and a bark limit where the rings stop. Systems overlap like the photos."""
    W, H = int(length * ppm), int(height * ppm)
    rng = np.random.default_rng(seed)
    xs = (np.arange(W, dtype=np.float32) + 0.5) / ppm
    zs = (np.arange(H, dtype=np.float32) + 0.5) / ppm
    X, Z = np.meshgrid(xs, zs)
    ink = np.zeros((H, W), np.float32)
    warp_x = fft_noise((H, W), 0.5 * ppm, 0.5 * ppm, seed + 7)
    warp_z = fft_noise((H, W), 0.5 * ppm, 0.5 * ppm, seed + 8)
    brk = fft_noise((H, W), 0.06 * ppm, 0.06 * ppm, seed + 9)
    if systems is None:
        n = max(1, int(round(length / 2.6)))
        systems = []
        for i in range(n):
            cx = (i + rng.uniform(0.25, 0.75)) * length / n
            cz = rng.uniform(0.25, 0.85) * height
            systems.append((float(cx), float(cz), float(rng.uniform(*max_radius))))
    for si, (cx, cz, rmax) in enumerate(systems):
        dx = X - cx + 0.025 * warp_x
        dz = Z - cz + 0.025 * warp_z
        r = np.sqrt(dx * dx + dz * dz)
        th = np.arctan2(dz, dx)
        wob = np.zeros_like(th)
        for k in range(1, 7):
            wob += rng.normal(0, 0.05 / k) * np.cos(k * th + rng.uniform(0, TAU))
        # eccentric growth: one side of the trunk grew faster
        ecc = rng.uniform(0.0, 0.18)
        e_ang = rng.uniform(0, TAU)
        r_eff = r / (1.0 + wob + ecc * np.cos(th - e_ang) * np.clip(r / rmax, 0, 1))
        # annual radii: uneven years and a slow trend
        nring = int(rmax / ring_step * 1.4) + 4
        inc = ring_step * rng.lognormal(0.0, 0.35, nring)
        trend = 1.0 + 0.35 * np.sin(np.linspace(0, rng.uniform(2, 5), nring) + rng.uniform(0, TAU))
        inc = inc * trend
        inc[:3] *= 0.5                                    # tight pith rings
        radii = np.concatenate([[0.0], np.cumsum(inc)])
        radii = radii[radii < rmax]
        if len(radii) < 3:
            continue
        idx = np.interp(r_eff, radii, np.arange(len(radii), dtype=np.float32))
        k = np.clip(np.round(idx), 1, len(radii) - 1).astype(np.int32)
        dist = np.abs(r_eff - radii[k])
        lw = line_w * (0.7 + 0.6 * rng.random(len(radii)))[k]
        aa = 0.6 / ppm
        line = np.clip((lw / 2 + aa - dist) / (2 * aa), 0, 1)
        # dry breaks: the line drops out where the break noise is high (more often in the outer rings)
        keep = np.clip((1.9 - brk - 0.6 * (r_eff / rmax)) * 4.0, 0, 1)
        line *= keep
        line *= (r_eff < rmax - 0.5 * ring_step)
        # bark band: a doubled heavier outermost line
        bark = np.clip((0.0035 + aa - np.abs(r_eff - (radii[-1] + 0.012))) / (2 * aa), 0, 1) * keep
        # radial checks (drying cracks): a few thin straight lines from near the pith outward
        chk = np.zeros_like(line)
        for _ in range(int(rng.integers(1, 4))):
            a0 = rng.uniform(-math.pi, math.pi)
            r0, r1 = rng.uniform(0.05, 0.3) * rmax, rng.uniform(0.5, 0.95) * rmax
            dth = np.angle(np.exp(1j * (th - a0)))
            dperp = np.abs(dth) * r
            width_c = 0.0018 * np.clip(1.0 - (r - r0) / max(r1 - r0, 1e-3), 0, 1)
            chk = np.maximum(chk, np.clip((width_c + aa - dperp) / (2 * aa), 0, 1) * (r > r0) * (r < r1))
        ink = np.maximum(ink, np.maximum(np.maximum(line, bark), chk))
    return ink


def _image_from_array(name, arr_rgb, tex_dir=None):
    """arr_rgb: (H, W, 3) float 0..1, row 0 = bottom. Saved to tex_dir/name.png if given, else packed."""
    H, W = arr_rgb.shape[:2]
    img = bpy.data.images.get(name)
    if img is not None:
        bpy.data.images.remove(img)
    img = bpy.data.images.new(name, W, H, alpha=False)
    rgba = np.ones((H, W, 4), np.float32)
    rgba[..., :3] = arr_rgb
    img.pixels.foreach_set(rgba.ravel())
    if tex_dir:
        os.makedirs(tex_dir, exist_ok=True)
        path = os.path.join(tex_dir, name + ".png")
        img.filepath_raw = path
        img.file_format = "PNG"
        img.save()
    else:
        img.pack()
    img.colorspace_settings.name = "Non-Color"
    return img


DEFAULT_PHONE_BAYS = [
    # one room = narrow fixed lite, door, wide fixed lite; rooms separated by a clad post (partition behind)
    dict(kind="fixed", w=0.42), dict(kind="door", w=0.94), dict(kind="fixed", w=0.86), dict(kind="post", w=0.14),
    dict(kind="fixed", w=0.42), dict(kind="door", w=0.94), dict(kind="fixed", w=0.86), dict(kind="post", w=0.14),
    dict(kind="fixed", w=0.42), dict(kind="door", w=0.94), dict(kind="fixed", w=0.86),
]


def phone_room_front(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=21, bays=None, height=2.44,
                     head_to=3.0, face=0.05, frame_d=0.10, glass_t=0.012, shoe=0.04, header=True, rooms=True,
                     room_depth=1.7, room_h=2.7, room_lm=1600.0, room_kelvin=3500.0, ppm=360, tex_dir=None,
                     ink=(0.34, 0.31, 0.10), ring_step=0.045, chairs=True, name="phone_room_front"):
    """Row of phone rooms: black anodised storefront with acid-etched tree-ring glass (IMG_4985 / 4991).
    bays: list of dicts {kind: fixed|door|post, w}; default 3 rooms (DEFAULT_PHONE_BAYS, 6.8 m).
    Frame face at y = 0, glass centred at y = -frame_d/2, rooms behind (y < 0) when rooms=True.
    height: storefront head; header: white drywall band from the head up to head_to.
    The tree-ring artwork is generated for the whole front (doors included) and mapped by UV."""
    bays = bays or DEFAULT_PHONE_BAYS
    root, coll = _root(name, location, rotation_z, collection)
    L = sum(b["w"] for b in bays)
    yc = -frame_d / 2
    gy0, gy1 = yc - glass_t / 2, yc + glass_t / 2
    art = tree_ring_graphic(L, height, ppm=ppm, seed=seed, ring_step=ring_step)
    rgb = np.repeat(art[..., None], 3, axis=2)
    img = _image_from_array(f"m6_treering_{seed}", rgb, tex_dir)
    gmat = m_etched_glass(f"m6_etched_glass_{seed}", img, ink=ink)

    def uv_fn(p, n):
        return (1.0 - p[0] / L, p[2] / height)

    fr = Acc()        # black aluminium
    gl = Acc()        # etched glass faces (UV)
    ed = Acc()        # glass edges (clear)
    hw = Acc()        # hardware
    x = 0.0
    posts = []
    doors = []
    head_z0 = height - face
    # head and shoe run full length
    fr.add(box(-face / 2, L + face / 2, -frame_d, 0.0, head_z0, height), "m6_anodized_black")
    fr.add(box(-face / 2, L + face / 2, -frame_d, 0.0, 0.0, shoe), "m6_anodized_black")

    def glass(x0, x1, z0, z1):
        bm = box(x0, x1, gy0, gy1, z0, z1)
        # front + back faces use the etched material; the 4 edges get clear glass
        faces_front = [f for f in bm.faces if abs(f.normal.y) > 0.9]
        bmf = bmesh.new()
        bme = bmesh.new()
        for f in bm.faces:
            tgt = bmf if f in faces_front else bme
            vs = [tgt.verts.new(v.co) for v in f.verts]
            tgt.faces.new(vs)
        bm.free()
        gl.add(bmf, gmat, uv_fn=uv_fn)
        ed.add(bme, "m6_glass")

    for i, b in enumerate(bays):
        w = b["w"]
        x0, x1 = x, x + w
        # vertical mullion at the left edge of every bay (and the right end)
        fr.add(box(x0 - face / 2, x0 + face / 2, -frame_d, 0.0, shoe, head_z0), "m6_anodized_black")
        if b["kind"] == "fixed":
            glass(x0 + face / 2 - 0.012, x1 - face / 2 + 0.012, shoe - 0.012, head_z0 + 0.012)
        elif b["kind"] == "post":
            fr.add(box(x0, x1, -frame_d - 0.001, 0.002, shoe, head_z0), "m6_anodized_black")
            posts.append((x0, x1))
        elif b["kind"] == "door":
            doors.append((x0, x1))
            dg = 0.004
            stile, trail, brail = 0.075, 0.09, 0.14
            dx0, dx1 = x0 + face / 2 + dg, x1 - face / 2 - dg
            dz0, dz1 = 0.012, head_z0 - dg
            dy0, dy1 = -frame_d + 0.03, -0.012
            for (a0, a1, c0, c1) in ((dx0, dx0 + stile, dz0, dz1), (dx1 - stile, dx1, dz0, dz1),
                                     (dx0 + stile, dx1 - stile, dz0, dz0 + brail),
                                     (dx0 + stile, dx1 - stile, dz1 - trail, dz1)):
                bm = box(a0, a1, dy0, dy1, c0, c1)
                ease(bm, 0.0015, 2)
                fr.add(bm, "m6_anodized_black")
            glass(dx0 + stile - 0.01, dx1 - stile + 0.01, dz0 + brail - 0.01, dz1 - trail + 0.01)
            # stops (door stop on the frame head/jambs)
            fr.add(box(x0 + face / 2, x0 + face / 2 + 0.012, -frame_d, dy0, shoe, head_z0), "m6_anodized_black")
            fr.add(box(x1 - face / 2 - 0.012, x1 - face / 2, -frame_d, dy0, shoe, head_z0), "m6_anodized_black")
            # tall pull (both sides) on the latch stile: 25 mm round bar on two stand-offs, 0.9 m centres
            hand_right = (len(doors) % 2 == 1)
            px = dx1 - stile / 2 if hand_right else dx0 + stile / 2
            for side, yb in ((1, dy1), (-1, dy0)):
                yo = yb + side * 0.065
                hw.add(tube([(px, yo, 0.62), (px, yo, 1.68)], 0.0125, 20), "m6_bronze")
                for zz in (0.75, 1.55):
                    hw.add(tube([(px, yb, zz), (px, yo, zz)], 0.008, 14), "m6_bronze")
            # pivot / closer cover at the head
            hw.add(box(dx0 + 0.02, dx0 + 0.11, dy0 - 0.001, dy1 + 0.001, dz1 - 0.018, dz1 - 0.004), "m6_anodized_black")
            # room plaque on the fixed lite next to the door (bronze, two engraved lines)
            pxp = x1 + 0.16 if i + 1 < len(bays) and bays[i + 1]["kind"] == "fixed" else x0 - 0.16
            hw.add(box(pxp - 0.08, pxp + 0.08, gy1 + 0.0002, gy1 + 0.0032, 1.47, 1.53), "m6_bronze")
            for zz in (1.508, 1.488):
                hw.add(box(pxp - 0.055, pxp + 0.03 + (0.02 if zz > 1.5 else -0.01), gy1 + 0.0032, gy1 + 0.0036,
                           zz - 0.0025, zz + 0.0025), "m6_cavity")
        x = x1
    fr.add(box(L - face / 2, L + face / 2, -frame_d, 0.0, shoe, head_z0), "m6_anodized_black")
    for i, a in enumerate((fr, gl, ed, hw)):
        nm = (".frame", ".glass", ".glass_edges", ".hardware")[i]
        if a.v:
            a.finish(name + nm, coll, root, smooth=(nm == ".hardware"))
    if header and head_to > height:
        hd = Acc()
        hd.add(box(-face / 2, L + face / 2, -0.12, 0.0, height, head_to), "m6_paint_white")
        hd.finish(name + ".header", coll, root)
    if rooms:
        _phone_rooms(root, coll, L, bays, posts, doors, frame_d, room_depth, room_h, room_lm, room_kelvin, chairs,
                     seed, name)
    root["m6_length"] = L
    root["m6_tex"] = img.name
    return root


def _phone_rooms(root, coll, L, bays, posts, doors, frame_d, depth, h, lm, kelvin, chairs, seed, name):
    rng = random.Random(seed)
    if bpy.data.materials.get("m6_emit_panel") is None:
        m_emit("m6_emit_panel", kelvin, 0.5 * lm / EFFICACY / 0.27 / math.pi)
    if bpy.data.materials.get("m6_cherry_simple") is None:
        m_lacquer("m6_cherry_simple", "8a4a22", 0.4)
    a = Acc()
    yb = -frame_d - depth
    # back wall, floor (carpet), ceiling
    a.add(box(-0.1, L + 0.1, yb - 0.12, yb, 0.0, h), "m6_paint_white")
    a.add(box(-0.1, L + 0.1, yb, -frame_d, -0.02, 0.0), "carpet_grey")
    a.add(box(-0.1, L + 0.1, yb, -frame_d, h, h + 0.02), "acoustic_ceiling")
    # partitions behind the posts and at both ends
    walls = [(-0.06, 0.0)] + [(p0 + 0.01, p1 - 0.01) for p0, p1 in posts] + [(L, L + 0.06)]
    for w0, w1 in walls:
        a.add(box(w0, w1, yb, -frame_d - 0.001, 0.0, h), "m6_paint_white")
    a.finish(name + ".rooms", coll, root)
    # each room: one ceiling light, a desk ledge on the back wall, a lounge chair
    edges = [0.0] + [p1 for p0, p1 in posts] + [L]
    starts = [0.0] + [p1 for p0, p1 in posts]
    ends = [p0 for p0, p1 in posts] + [L]
    fu = Acc()
    rgb, _ = _cct(kelvin)
    for k, (r0, r1) in enumerate(zip(starts, ends)):
        cx = (r0 + r1) / 2
        ld = bpy.data.lights.new(f"{name}.room{k}", "AREA")
        ld.shape = "SQUARE"
        ld.size = 0.5
        ld.energy = lm / EFFICACY
        ld.color = rgb
        lo = bpy.data.objects.new(f"{name}.room{k}.light", ld)
        lo.location = (cx, (yb - frame_d) / 2, h - 0.01)
        coll.objects.link(lo)
        lo.parent = root
        fu.add(box(cx - 0.26, cx + 0.26, (yb - frame_d) / 2 - 0.26, (yb - frame_d) / 2 + 0.26, h - 0.012, h), "m6_emit_panel")
        # desk ledge
        fu.add(box(r0 + 0.25, r1 - 0.25, yb, yb + 0.42, 0.74, 0.77), "m6_cherry_simple")
        if chairs:
            ch = cx + rng.uniform(-0.25, 0.25)
            cy = yb + 0.75
            fu.add(box(ch - 0.32, ch + 0.32, cy - 0.30, cy + 0.32, 0.0, 0.42), "m6_leather_tan")
            fu.add(box(ch - 0.32, ch + 0.32, cy + 0.32, cy + 0.42, 0.0, 1.05), "m6_leather_tan")
            fu.add(box(ch - 0.38, ch - 0.30, cy - 0.30, cy + 0.42, 0.0, 0.66), "m6_leather_tan")
            fu.add(box(ch + 0.30, ch + 0.38, cy - 0.30, cy + 0.42, 0.0, 0.66), "m6_leather_tan")
    fu.finish(name + ".furniture", coll, root)


# ==================================================================================================================
# 4. kitchen double swing doors
# ==================================================================================================================
def _sign_image(name, text_lines, w_px=600, h_px=300, bg=(0.92, 0.92, 0.9), fg=(0.75, 0.08, 0.06)):
    """Generic service sign (red bars standing in for text) - nothing legible, nothing branded."""
    a = np.ones((h_px, w_px, 3), np.float32) * np.array(bg, np.float32)
    rng = np.random.default_rng(len(text_lines))
    y = h_px - 60
    for i, ln in enumerate(text_lines):
        hgt = 34 if i == 0 else 16
        col = np.array(fg if i == 0 else (0.15, 0.15, 0.15), np.float32)
        x = 40
        for word in ln.split():
            wl = int(len(word) * (hgt * 0.62))
            a[y - hgt:y, x:x + wl] = col
            x += wl + int(hgt * 0.5)
        y -= hgt + 22
    return _image_from_array(name, a)


def kitchen_doors(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=11, width=1.02, height=2.15,
                  leaves=2, leaf_t=0.025, finish="black", window=(0.21, 0.31), window_r=0.055, window_z=1.42,
                  kick_h=0.36, open_deg=(0.0, 0.0), wall_t=0.15, frame=True, corridor=True, corridor_lm=2500.0,
                  name="kitchen_doors"):
    """Double-acting impact doors (IMG_4991). Opening x 0..width, z 0..height, wall face at y = 0 (room +y).
    finish: 'black' (black polyethylene leaves, stainless edge guards, textured kick plates - as photographed)
    or 'stainless' (brushed stainless leaves and kick plates). open_deg: swing per leaf (+ toward the room).
    corridor: a bright back-of-house corridor behind (walls, light, a generic service sign) seen through the
    windows; wall_t: wall thickness (the stainless jamb trim wraps it)."""
    root, coll = _root(name, location, rotation_z, collection)
    leaf_mat = "m6_door_poly" if finish == "black" else "m6_stainless"
    kick_mat = "m6_kick" if finish == "black" else "m6_stainless"
    gap_c, gap_s, gap_b, gap_t = 0.006, 0.008, 0.012, 0.010
    lw = (width - 2 * gap_s - (leaves - 1) * gap_c) / leaves
    lh = height - gap_b - gap_t
    yc = -wall_t / 2
    for k in range(leaves):
        hinge_left = (k == 0)
        x_h = gap_s if hinge_left else width - gap_s       # hinge line
        sgn = 1 if hinge_left else -1
        # leaf in its own frame: x from 0 (hinge) to lw (latch) along sgn, y about 0, z from gap_b
        lf = Acc()
        slab = box(0.0, lw, -leaf_t / 2, leaf_t / 2, 0.0, lh)
        ease(slab, 0.006, 3)
        leaf_ob = Acc()
        leaf_ob.add(slab, leaf_mat)
        lob = leaf_ob.finish(f"{name}.leaf{k}", coll, root, smooth=True, sharp_deg=50)
        # window cut
        wx = lw / 2 + (0.0 if leaves == 1 else 0.0)
        wz = window_z - gap_b
        cutter = _bm_object("cut", prism_xz(rrect(window[0], window[1], window_r, 8, wx, wz),
                                             -leaf_t, leaf_t), "m6_cavity", coll)
        _boolean_cut(lob, [cutter])
        # gasket (black rubber, proud both faces) + glass
        outer = rrect(window[0] + 0.044, window[1] + 0.044, window_r + 0.022, 8, wx, wz)
        inner = rrect(window[0] - 0.012, window[1] - 0.012, max(window_r - 0.006, 0.004), 8, wx, wz)
        g = ring_xz(outer, inner, -leaf_t / 2 - 0.004, leaf_t / 2 + 0.004)
        ease(g, 0.002, 2, 25)
        lf.add(g, "m6_rubber")
        lf.add(prism_xz(rrect(window[0], window[1], window_r, 8, wx, wz), -0.003, 0.003), "m6_glass")
        # stainless edge guards on hinge and latch edges (U channel, 22 mm faces)
        for ex, sx in ((0.0, 1), (lw, -1)):
            a0, a1 = (ex - 0.002, ex + 0.022) if sx > 0 else (ex - 0.022, ex + 0.002)
            lf.add(ease(box(a0, a1, -leaf_t / 2 - 0.0015, leaf_t / 2 + 0.0015, 0.0, lh), 0.001, 1), "m6_stainless")
        # pivot cover plate at the top hinge corner (both faces) with a white instruction label
        for sy in (1, -1):
            y0 = sy * (leaf_t / 2 + 0.0015)
            y1 = y0 + sy * 0.0025
            lf.add(ease(box(0.022, 0.13, min(y0, y1), max(y0, y1), lh - 0.095, lh - 0.015), 0.0008, 1),
                   "m6_stainless")
            yl = y1 + sy * 0.0003
            lf.add(box(0.035, 0.115, min(y1, yl), max(y1, yl), lh - 0.08, lh - 0.03), "m6_plastic_white")
        # kick plates both faces
        for sy in (1, -1):
            y0 = sy * leaf_t / 2
            y1 = y0 + sy * 0.0015
            lf.add(ease(box(0.024, lw - 0.024, min(y0, y1), max(y0, y1), 0.0, kick_h), 0.0006, 1), kick_mat)
        hob = lf.finish(f"{name}.leaf{k}.parts", coll, root, smooth=True, sharp_deg=40)
        # place: mirror for the right leaf
        mx = Matrix.Translation((x_h, yc, gap_b)) @ Matrix.Rotation(math.radians(open_deg[k] if k < len(open_deg) else 0) * (-sgn), 4, "Z")
        if sgn < 0:
            mx = mx @ Matrix.Scale(-1, 4, (1, 0, 0))
        for ob in (lob, hob):
            ob.matrix_parent_inverse = Matrix.Identity(4)
            ob.matrix_basis = mx
    # stainless jamb trim wrapping the wall opening (head + jambs, 50 mm face each side)
    if frame:
        f = Acc()
        t = 0.0015
        for (x0, x1) in ((-0.05, 0.0), (width, width + 0.05)):
            f.add(box(x0, x1, -t, 0.0, 0.0, height + 0.05), "m6_stainless")
            f.add(box(x0, x1, -wall_t, -wall_t + t, 0.0, height + 0.05), "m6_stainless")
        f.add(box(-0.05, width + 0.05, -t, 0.0, height, height + 0.05), "m6_stainless")
        f.add(box(-0.05, width + 0.05, -wall_t, -wall_t + t, height, height + 0.05), "m6_stainless")
        f.add(box(-t, 0.0, -wall_t, 0.0, 0.0, height), "m6_stainless")
        f.add(box(width, width + t, -wall_t, 0.0, 0.0, height), "m6_stainless")
        f.add(box(0.0, width, -wall_t, 0.0, height, height + t), "m6_stainless")
        f.finish(name + ".jamb", coll, root, smooth=True)
    if corridor:
        c = Acc()
        yb = -wall_t - 2.4
        c.add(box(-1.5, width + 1.5, yb - 0.1, yb, 0.0, 2.7), "m6_paint_white")
        c.add(box(-1.5, -1.4, yb, -wall_t, 0.0, 2.7), "m6_paint_white")
        c.add(box(width + 1.4, width + 1.5, yb, -wall_t, 0.0, 2.7), "m6_paint_white")
        c.add(box(-1.5, width + 1.5, yb, -wall_t, -0.02, 0.0), "quartz_white")
        c.add(box(-1.5, width + 1.5, yb, -wall_t, 2.7, 2.72), "acoustic_ceiling")
        c.finish(name + ".corridor", coll, root)
        img = _sign_image("m6_service_sign", ["RESTRICTED AREA", "AUTHORIZED PERSONNEL ONLY", "thank you"])
        sm = bpy.data.materials.get("m6_sign") or bpy.data.materials.new("m6_sign")
        sm.use_nodes = True
        t = _T(sm)
        tex = t.n("ShaderNodeTexImage")
        tex.image = img
        t.link(t.n("ShaderNodeUVMap").outputs[0], tex.inputs[0])
        t.link(tex.outputs[0], t.N["Principled BSDF"].inputs["Base Color"])
        t.N["Principled BSDF"].inputs["Roughness"].default_value = 0.4
        s = Acc()
        sx0, sx1, sz0, sz1 = width * 0.1, width * 0.1 + 0.36, 1.35, 1.53
        s.add(box(sx0, sx1, yb, yb + 0.003, sz0, sz1), sm,
              uv_fn=lambda p, n: ((sx1 - p[0]) / (sx1 - sx0), (p[2] - sz0) / (sz1 - sz0)))
        s.finish(name + ".sign", coll, root)
        rgb, _ = _cct(4000)
        ld = bpy.data.lights.new(name + ".corridor_light", "AREA")
        ld.shape = "RECTANGLE"
        ld.size, ld.size_y = 1.2, 0.3
        ld.energy = corridor_lm / EFFICACY
        ld.color = rgb
        lo = bpy.data.objects.new(name + ".corridor_light", ld)
        lo.location = (width / 2, (yb - wall_t) / 2, 2.68)
        coll.objects.link(lo)
        lo.parent = root
    root["m6_width"] = width
    return root


# ==================================================================================================================
# 5. painted walls and wall furniture
# ==================================================================================================================
def painted_wall(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, width=3.0, height=3.0,
                 thickness=0.13, base_h=0.10, base_reveal=0.008, paint="m6_paint_white", base="m6_base_dark",
                 openings=None, corner_guards=(), name="painted_wall"):
    """Drywall partition, face at y = 0, back at -thickness. Dark base: an MDF base set into a 8 mm shadow
    reveal (the paint stops 8 mm above it). openings: [(x0, x1, z0, z1)] cut through (the base is skipped there);
    corner_guards: x positions (0 or width) that get a 32 mm clear-coated stainless corner guard to 1.2 m."""
    root, coll = _root(name, location, rotation_z, collection)
    a = Acc()
    # one closed solid (an L-shaped section swept along x): the EXACT boolean needs a manifold
    zb = base_h + base_reveal
    prof = [(-thickness, 0.0), (-0.012, 0.0), (-0.012, zb), (0.0, zb), (0.0, height), (-thickness, height)]
    bm = bmesh.new()
    v0 = [bm.verts.new((0.0, y, z)) for (y, z) in prof]
    v1 = [bm.verts.new((width, y, z)) for (y, z) in prof]
    bm.faces.new(v0)
    bm.faces.new(v1[::-1])
    for i in range(len(prof)):
        j = (i + 1) % len(prof)
        bm.faces.new((v0[i], v1[i], v1[j], v0[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    a.add(bm, paint)
    ob = a.finish(name + ".board", coll, root)
    if openings:
        cuts = [_bm_object("cut", box(x0, x1, -thickness - 0.01, 0.01, z0, z1), paint, coll)
                for (x0, x1, z0, z1) in openings]
        _boolean_cut(ob, cuts)
    b = Acc()
    segs = [(0.0, width)]
    for (x0, x1, z0, z1) in (openings or []):
        if z0 < base_h:
            new = []
            for s0, s1 in segs:
                if x1 <= s0 or x0 >= s1:
                    new.append((s0, s1))
                else:
                    if x0 > s0:
                        new.append((s0, x0))
                    if x1 < s1:
                        new.append((x1, s1))
            segs = new
    for s0, s1 in segs:
        bm = box(s0, s1, -0.012, 0.0005, 0.0, base_h)
        ease(bm, 0.001, 1)
        b.add(bm, base)
    for cx in corner_guards:
        sx = 1 if cx <= 0 else -1
        b.add(box(cx, cx + sx * 0.032, 0.0, 0.0015, base_h, 1.3), "m6_stainless")
    if b.v:
        b.finish(name + ".base", coll, root)
    root["m6_width"] = width
    return root


def _digits_object(text, size, coll, mat, root, loc, name):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = text
    cu.size = size
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.extrude = 0.0
    ob = bpy.data.objects.new(name, cu)
    ob.data.materials.append(mat)
    coll.objects.link(ob)
    ob.parent = root
    ob.location = loc
    ob.rotation_euler = (math.pi / 2, 0, math.pi)   # reads correctly from the room (+y)
    return ob


def thermostat(location=(0, 0, 1.5), rotation_z=0.0, collection=None, seed=0, setpoint="71", name="thermostat"):
    """Generic digital thermostat: 86 x 124 x 24 mm rounded white body, recessed dark display with lit
    digits, a 4-button membrane strip; screws hidden. location = centre of the body on the wall."""
    root, coll = _root(name, location, rotation_z, collection)
    a = Acc()
    body = prism_xz(rrect(0.086, 0.124, 0.012, 6), 0.0, 0.024)
    ease(body, 0.004, 3, 25)
    a.add(body, "m6_plastic_white")
    a.add(prism_xz(rrect(0.062, 0.042, 0.003, 3, 0.0, 0.022), 0.0235, 0.0245), "m6_gloss_black")
    for i in range(4):
        bx = -0.027 + i * 0.018
        a.add(prism_xz(rrect(0.012, 0.007, 0.003, 3, bx, -0.03), 0.0238, 0.0252), "m6_plastic_white")
    a.finish(name + ".body", coll, root, smooth=True)
    lcd = bpy.data.materials.get("m6_lcd") or m_emit("m6_lcd", 6500, 1.2)
    lcd.name = "m6_lcd"
    _digits_object(setpoint, 0.024, coll, lcd, root, (0.0, 0.0249, 0.022), name + ".digits")
    return root


def outlet(location=(0, 0, 0.3), rotation_z=0.0, collection=None, seed=0, kind="duplex", color="white",
           name="outlet"):
    """Decorator wall plate (70 x 115 mm, 5 mm proud). kind: duplex | usb | switch | blank | data.
    location = plate centre on the wall face."""
    root, coll = _root(name, location, rotation_z, collection)
    pm = "m6_plastic_white" if color == "white" else "m6_plastic_black"
    a = Acc()
    plate = prism_xz(rrect(0.070, 0.115, 0.003, 3), 0.0, 0.0052)
    ease(plate, 0.0015, 2, 25)
    a.add(plate, pm)
    dark = "m6_cavity"
    if kind in ("duplex", "usb", "switch"):
        a.add(prism_xz(rrect(0.034, 0.068, 0.0015, 2), 0.0045, 0.0068), pm)          # decorator insert
    if kind == "duplex":
        for cz in (0.019, -0.019):
            a.add(prism_xz(rrect(0.030, 0.028, 0.004, 4, 0, cz), 0.0066, 0.0072), pm)
            for sx in (-0.0062, 0.0062):
                a.add(box(sx - 0.0009, sx + 0.0009, 0.0071, 0.0073, cz - 0.0035 + 0.002, cz + 0.0035 + 0.002), dark)
            a.add(cyl_y(0.0, cz - 0.0075, 0.0071, 0.0073, 0.0022, 12), dark)
    elif kind == "usb":
        a.add(prism_xz(rrect(0.030, 0.028, 0.004, 4, 0, 0.019), 0.0066, 0.0072), pm)
        for sx in (-0.0062, 0.0062):
            a.add(box(sx - 0.0009, sx + 0.0009, 0.0071, 0.0073, 0.0175, 0.0245), dark)
        for sx in (-0.008, 0.008):
            a.add(box(sx - 0.0045, sx + 0.0045, 0.0071, 0.0073, -0.021, -0.017), dark)
    elif kind == "switch":
        a.add(prism_xz(rrect(0.030, 0.064, 0.002, 2), 0.0066, 0.0085), pm)
    elif kind == "data":
        for cz in (0.015, -0.015):
            a.add(box(-0.006, 0.006, 0.0050, 0.0056, cz - 0.0055, cz + 0.0055), dark)
    a.finish(name + ".plate", coll, root, smooth=True)
    return root


# ---------------------------------------------------------------------------------------------- screen content
def _blob(a, cx, cy, r, col, soft=0.35):
    H, W = a.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / r
    m = np.clip((1.0 - d) / soft, 0, 1)[..., None]
    a[:] = a * (1 - m) + np.array(col, np.float32) * m


def _bars(a, x, y, w, h, col):
    H, W = a.shape[:2]
    y0, y1 = max(0, int(y)), min(H, int(y + h))
    x0, x1 = max(0, int(x)), min(W, int(x + w))
    a[y0:y1, x0:x1] = col


def screen_content(kind="lounge", w=960, h=540, seed=4):
    """Invented display art (row 0 = bottom). 'lounge': a soft lifestyle-photo look (warm window light, a cup,
    plates) with a white caption band of text bars and an original mark; 'menu': a portrait menu board of
    item rows with prices as bars and two food-photo blobs; 'welcome': a calm brand-free gradient slide."""
    rng = np.random.default_rng(seed)
    a = np.zeros((h, w, 3), np.float32)
    yy = np.linspace(0, 1, h)[:, None, None]
    if kind == "lounge":
        a[:] = (1 - yy) * np.array([0.78, 0.72, 0.66]) + yy * np.array([0.93, 0.94, 0.95])
        _blob(a, w * 0.25, h * 0.55, h * 0.35, (0.86, 0.80, 0.74), 0.9)
        _blob(a, w * 0.55, h * 0.62, h * 0.28, (0.62, 0.50, 0.42), 0.6)     # figure-ish shape, abstract
        _blob(a, w * 0.55, h * 0.88, h * 0.10, (0.70, 0.55, 0.45), 0.5)
        for i in range(7):                                                   # striped sweater shapes
            _bars(a, w * 0.47, h * (0.42 + i * 0.04), w * 0.16, h * 0.015, (0.25, 0.22, 0.20))
        _blob(a, w * 0.70, h * 0.45, h * 0.09, (0.95, 0.95, 0.93), 0.3)      # cup
        _blob(a, w * 0.78, h * 0.33, h * 0.12, (0.93, 0.62, 0.40), 0.5)      # plate of food
        _bars(a, 0, 0, w, h * 0.2, (0.97, 0.97, 0.96))
        for i, ln in enumerate((0.55, 0.4)):
            _bars(a, w * 0.05, h * (0.12 - i * 0.055), w * ln, h * 0.025, (0.25, 0.25, 0.27))
        _blob(a, w * 0.86, h * 0.09, h * 0.022, (0.2, 0.2, 0.22), 0.2)
        _bars(a, w * 0.885, h * 0.08, w * 0.07, h * 0.02, (0.2, 0.2, 0.22))
    elif kind == "menu":
        a[:] = np.array([0.94, 0.93, 0.90])
        _bars(a, 0, h * 0.90, w, h * 0.10, (0.13, 0.27, 0.22))
        _bars(a, w * 0.1, h * 0.93, w * 0.5, h * 0.03, (0.95, 0.93, 0.88))
        y = h * 0.84
        for sec in range(3):
            _bars(a, w * 0.08, y, w * 0.35, h * 0.022, (0.13, 0.27, 0.22))
            y -= h * 0.04
            for it in range(int(rng.integers(3, 6))):
                _bars(a, w * 0.08, y, w * rng.uniform(0.35, 0.6), h * 0.013, (0.2, 0.2, 0.2))
                _bars(a, w * 0.82, y, w * 0.09, h * 0.013, (0.2, 0.2, 0.2))
                _bars(a, w * 0.08, y - h * 0.018, w * rng.uniform(0.25, 0.5), h * 0.008, (0.55, 0.55, 0.55))
                y -= h * 0.045
            y -= h * 0.02
        _blob(a, w * 0.3, h * 0.12, w * 0.18, (0.82, 0.55, 0.32), 0.5)
        _blob(a, w * 0.7, h * 0.12, w * 0.18, (0.45, 0.62, 0.32), 0.5)
    else:
        a[:] = (1 - yy) * np.array([0.10, 0.22, 0.20]) + yy * np.array([0.55, 0.70, 0.78])
        _bars(a, w * 0.2, h * 0.48, w * 0.6, h * 0.04, (0.95, 0.95, 0.95))
    return np.clip(a, 0, 1)


def _screen_image(name, kind, w, h, seed):
    arr = screen_content(kind, w, h, seed)
    img = _image_from_array(name, arr)
    img.colorspace_settings.name = "sRGB"
    return img


def wall_tv(location=(0, 0, 1.7), rotation_z=0.0, collection=None, seed=4, size_in=55.0, frame="white",
            frame_w=0.06, content="lounge", nits=250.0, name="wall_tv"):
    """Flat TV on a low-profile wall mount. location = screen centre on the wall face. frame: 'white'
    (lacquered MDF picture-frame surround as in the brief), 'black' (thin black bezel only, IMG_4985) or 'none'."""
    root, coll = _root(name, location, rotation_z, collection)
    diag = size_in * 0.0254
    sw, sh = diag * 16 / math.hypot(16, 9), diag * 9 / math.hypot(16, 9)
    bez = 0.009
    a = Acc()
    y0 = 0.035                          # mount stand-off
    body = box(-sw / 2 - bez, sw / 2 + bez, y0, y0 + 0.028, -sh / 2 - bez, sh / 2 + bez * 1.6)
    ease(body, 0.003, 2)
    a.add(body, "m6_gloss_black")
    a.add(box(-0.2, 0.2, 0.0, y0, -0.15, 0.15), "m6_plastic_black")
    if frame == "white":
        o = [(-sw / 2 - bez - frame_w, -sh / 2 - bez - frame_w), (sw / 2 + bez + frame_w, -sh / 2 - bez - frame_w),
             (sw / 2 + bez + frame_w, sh / 2 + bez * 1.6 + frame_w), (-sw / 2 - bez - frame_w, sh / 2 + bez * 1.6 + frame_w)]
        i_ = [(-sw / 2 - bez, -sh / 2 - bez), (sw / 2 + bez, -sh / 2 - bez), (sw / 2 + bez, sh / 2 + bez * 1.6),
              (-sw / 2 - bez, sh / 2 + bez * 1.6)]
        fr = ring_xz(o, i_, 0.0, y0 + 0.034)
        ease(fr, 0.002, 2)
        a.add(fr, "m6_lacquer_white")
    a.finish(name + ".body", coll, root, smooth=True, sharp_deg=40)
    img = _screen_image(f"m6_tv_{content}_{seed}", content, 1280, 720, seed)
    sm = m_screen(f"m6_tv_screen_{seed}", img, nits)
    s = Acc()
    s.add(box(-sw / 2, sw / 2, y0 + 0.028, y0 + 0.0285, -sh / 2, sh / 2), sm,
          uv_fn=lambda p, n: ((sw / 2 - p[0]) / sw, (p[2] + sh / 2) / sh))
    s.finish(name + ".screen", coll, root)
    return root


def menu_totem(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=6, height=1.95, screen_in=55.0,
               depth=0.07, content="menu", nits=350.0, base=True, name="menu_totem"):
    """Free-standing digital menu totem (IMG_4979 right): portrait 55" display in a black aluminium housing
    with a deeper chin and a rounded-corner steel base plate. location = centre of the base on the floor;
    the screen faces local +y."""
    root, coll = _root(name, location, rotation_z, collection)
    diag = screen_in * 0.0254
    sw, sh = diag * 9 / math.hypot(16, 9), diag * 16 / math.hypot(16, 9)
    W = sw + 0.05
    z_top = height
    z_bot_screen = z_top - 0.025 - sh
    a = Acc()
    hs = box(-W / 2, W / 2, -depth / 2, depth / 2, 0.08, z_top)
    ease(hs, 0.006, 3)
    a.add(hs, "m6_anodized_black")
    if base:
        b = prism_xz(rrect(W + 0.06, 0.40, 0.03, 6), -0.012, 0.012)
        # lay the base plate flat: rotate the prism (x,z outline) to (x,y) at z 0..0.024
        for v in b.verts:
            v.co = Vector((v.co.x, v.co.z, v.co.y + 0.012))
        bmesh.ops.recalc_face_normals(b, faces=b.faces)
        ease(b, 0.003, 2)
        a.add(b, "m6_anodized_black")
        a.add(box(-W / 2 + 0.03, W / 2 - 0.03, -depth / 2 + 0.01, depth / 2 - 0.01, 0.024, 0.08), "m6_anodized_black")
    a.finish(name + ".housing", coll, root, smooth=True, sharp_deg=40)
    img = _screen_image(f"m6_totem_{content}_{seed}", content, 540, 960, seed)
    sm = m_screen(f"m6_totem_screen_{seed}", img, nits)
    s = Acc()
    zc = z_bot_screen + sh / 2
    s.add(box(-sw / 2, sw / 2, depth / 2, depth / 2 + 0.0008, zc - sh / 2, zc + sh / 2), sm,
          uv_fn=lambda p, n: ((sw / 2 - p[0]) / sw, (p[2] - (zc - sh / 2)) / sh))
    s.finish(name + ".screen", coll, root)
    return root


# ==================================================================================================================
# 6. assemblies
# ==================================================================================================================
def buffet_back_wall(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=31, length=9.4, height=3.0,
                     shimmer_h=2.70, name="buffet_back_wall"):
    """The buffet back wall as photographed in IMG_4979 / 4985. Local x runs from x = 0 (seen from the room this
    end is on the viewer's RIGHT; in the main room it is the SOUTH end) to x = length (LEFT, north):
    shimmer wall B + menu totem | white pier | painted wall with the back-of-house door, thermostat, outlet |
    white pier | shimmer wall A | louvered cherry panel. Pieces are children of the returned root (face y = 0)."""
    root, coll = _root(name, location, rotation_z, collection)

    def add(r):
        r.parent = root
        r.matrix_parent_inverse = Matrix.Identity(4)
        return r

    louver_w, pier, w2 = 1.40, 0.45, 2.4
    rest = max(1.6, length - louver_w - 2 * pier - w2)
    w3 = round(rest * 0.45, 3)          # shimmer B (south)
    w1 = rest - w3                      # shimmer A (north)
    x = 0.0
    add(shimmer_wall((x, 0, 0), 0.0, coll, seed + 4, width=w3, height=shimmer_h, name=name + ".shimmer_b"))
    add(menu_totem((x + w3 - 0.45, 0.45, 0), 0.0, coll, seed + 5, name=name + ".totem"))
    x += w3
    add(painted_wall((x, 0.12, 0), 0.0, coll, 0, width=pier, height=height, thickness=0.25,
                     name=name + ".pier_b"))
    x += pier
    door_x = w2 - 0.5 - 0.92
    add(painted_wall((x, 0, 0), 0.0, coll, 0, width=w2, height=height,
                     openings=[(door_x, door_x + 0.92, 0.0, 2.13)], name=name + ".wall"))
    add(kitchen_doors((x + door_x, 0, 0), 0.0, coll, seed + 3, width=0.92, height=2.13, leaves=1,
                      finish="stainless", window=(0.16, 0.24), window_r=0.02, window_z=1.45,
                      wall_t=0.13, name=name + ".boh_door"))
    add(outlet((x + 0.55, 0.0, 0.30), 0.0, coll, 0, "duplex", name=name + ".outlet_a"))
    add(thermostat((x + 0.45, 0.0, 1.45), 0.0, coll, 0, name=name + ".thermostat"))
    x += w2
    add(painted_wall((x, 0.12, 0), 0.0, coll, 0, width=pier, height=height, thickness=0.25,
                     name=name + ".pier_a"))
    x += pier
    add(shimmer_wall((x, 0, 0), 0.0, coll, seed + 2, width=w1, height=shimmer_h, name=name + ".shimmer_a"))
    x += w1
    add(louvered_panel((x, 0, 0), 0.0, coll, seed + 1, width=louver_w, height=shimmer_h, name=name + ".louver"))
    root["m6_length"] = x + louver_w
    return root


def place_in_main_room(collection=None, seed=1, phone_rooms=True, buffet=True, kitchen=True, mural_tv=True):
    """Drop the M6 pieces into the M0 measured frame (README layout; positions low-confidence where M0 says so).
    * buffet back wall at x = 7.5 facing -x, running north from y = 8.6
    * phone-room fronts on the back wall y = 23.5 facing -y, x -7.0 .. -0.2; louvered panel east of them
    * kitchen swing doors in the back-bar wall y = 22.0 at x -10.3 .. -9.3 facing -y
    * TV on the mural wall's white east end block (x = -5.6, facing +x, centre (-5.6, 4.6, 1.7))"""
    coll = collection or bpy.context.scene.collection
    out = {}
    if buffet:
        # local +y must face -x: rotation +90 deg; local x then runs along +y (north)
        out["buffet"] = buffet_back_wall((7.5, 8.6, 0), math.pi / 2, coll, seed + 30, length=9.4)
    if phone_rooms:
        # local +y faces -y (rotation pi): local x runs toward -x, so start at the east end
        out["phone"] = phone_room_front((-0.2, 23.5, 0), math.pi, coll, seed + 20)
        out["phone_louver"] = louvered_panel((1.4, 23.5, 0), math.pi, coll, seed + 21, width=1.4, height=2.75,
                                             name="back_wall_louver")
    if kitchen:
        out["kitchen"] = kitchen_doors((-9.3, 22.0, 0), math.pi, coll, seed + 10, width=1.0, height=2.15)
        # the wall around them (green glazed tile in the photo: M9's tile_wall / M28 replace this stand-in)
        out["kitchen_wall"] = painted_wall((-8.3, 22.0, 0), math.pi, coll, 0, width=3.2, height=2.6,
                                           thickness=0.15, paint="m6_tile_green",
                                           openings=[(1.0, 2.0, 0.0, 2.15)], name="kitchen_wall")
    if mural_tv:
        out["mural_tv"] = wall_tv((-5.6, 4.6, 1.7), -math.pi / 2, coll, seed + 40, size_in=50, frame="black")
    return out
