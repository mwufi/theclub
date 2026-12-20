"""SFO Club work room — procedural furniture & props library.

    import assets as A
    root = A.build("office_chair_sling", location=(1, 2, 0), rotation_z=math.pi)

Conventions (see README_assets.md):
  * meters, Z up; front of every asset faces -Y.
  * MOUNT[name] tells where the origin is:
      floor / tabletop : origin at bottom-centre of the footprint (z=0 = floor/table surface)
      wall             : origin at bottom-centre of the BACK face (y=0 = wall surface, object extends to -Y)
      ceiling          : origin at the centre of the ceiling plane (z=0 = ceiling surface, object hangs to -Z,
                         recessed parts go to +Z)
  * build() returns a root Empty; parts are children. Repeated calls with identical params share mesh data.
"""
import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

import os
import materials_stub as _STUB
if os.environ.get("SFO_ASSETS_STUB_MATERIALS"):
    M = _STUB
else:
    try:
        import materials as M
    except Exception:  # pragma: no cover  (missing or broken while being written)
        M = _STUB

TAU = math.tau
_TARGET = None          # collection new objects are linked into during a build
_CACHE = {}

# ----------------------------------------------------------------------------------------------------------
# materials
# ----------------------------------------------------------------------------------------------------------
# small prop-only materials that are not part of the shared SPEC list (created locally, prefixed "prop_")
_LOCAL = {
    "prop_book_cover_cream": dict(color=(0.80, 0.74, 0.60), rough=0.55),
    "prop_book_cover_sand": dict(color=(0.70, 0.62, 0.48), rough=0.55),
    "prop_book_cover_white": dict(color=(0.86, 0.84, 0.78), rough=0.5),
    "prop_book_pages": dict(color=(0.90, 0.87, 0.78), rough=0.8),
    "prop_soil": dict(color=(0.05, 0.035, 0.025), rough=1.0),
    "prop_card_tan": dict(color=(0.80, 0.52, 0.27), rough=0.45),
    "prop_ink_dark": dict(color=(0.04, 0.03, 0.025), rough=0.5),
    "prop_plastic_blue": dict(color=(0.03, 0.22, 0.75), rough=0.35),
    "prop_laptop_alu": dict(color=(0.035, 0.04, 0.06), rough=0.32, metal=1.0),
    "prop_suitcase_shell": dict(color=(0.012, 0.012, 0.014), rough=0.18, coat=0.4),
    "prop_glass_smoke": dict(color=(0.35, 0.22, 0.14), rough=0.02, trans=1.0, ior=1.5),
    "prop_glass_amber": dict(color=(0.65, 0.28, 0.12), rough=0.02, trans=1.0, ior=1.5),
    "prop_water": dict(color=(0.95, 0.98, 1.0), rough=0.0, trans=1.0, ior=1.333),
    "prop_red_led": dict(color=(0.6, 0.02, 0.02), rough=0.3, emit=(1, 0.05, 0.03), emit_str=3.0),
    "prop_rubber_dark": dict(color=(0.02, 0.02, 0.02), rough=0.8),
    "prop_red_label": dict(color=(0.55, 0.03, 0.03), rough=0.4),
}


def _principled(name, color, rough=0.5, metal=0.0, trans=0.0, ior=1.45, coat=0.0, emit=None, emit_str=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Transmission Weight"].default_value = trans
    b.inputs["IOR"].default_value = ior
    b.inputs["Coat Weight"].default_value = coat
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = emit_str
    m.diffuse_color = (*color, 1)
    return m


def mat(name):
    """Shared material (materials.py) or one of the local prop materials."""
    if name in getattr(M, "NAMES", []) or name not in _LOCAL and not name.startswith("prop_"):
        try:
            return M.get(name)
        except Exception as e:  # shared library still in progress -> flat fallback
            print(f"[assets] materials.get({name!r}) failed ({e}); using stub")
            bad = bpy.data.materials.get(name)
            if bad is not None:
                bpy.data.materials.remove(bad)
            return _STUB.get(name)
    m = bpy.data.materials.get(name)
    if m:
        return m
    if name in _LOCAL:
        return _principled(name, **_LOCAL[name])
    return _SPECIAL[name]()


def _nodes(m):
    nt = m.node_tree
    return nt, nt.nodes, nt.links


def _mat_laptop_screen():
    """Emissive screen: white document with grey 'text' lines, blue sidebar strip."""
    m = bpy.data.materials.new("prop_laptop_screen")
    m.use_nodes = True
    nt, n, l = _nodes(m)
    n.clear()
    out = n.new("ShaderNodeOutputMaterial")
    em = n.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 1.6
    tc = n.new("ShaderNodeTexCoord")
    brick = n.new("ShaderNodeTexBrick")
    brick.offset = 0.37
    brick.squash = 0.6
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Mortar Size"].default_value = 0.012
    brick.inputs["Brick Width"].default_value = 0.09
    brick.inputs["Row Height"].default_value = 0.032
    brick.inputs["Color1"].default_value = (0.35, 0.36, 0.40, 1)
    brick.inputs["Color2"].default_value = (0.55, 0.30, 0.30, 1)
    brick.inputs["Mortar"].default_value = (0.92, 0.93, 0.95, 1)
    l.new(tc.outputs["UV"], brick.inputs["Vector"])
    # margins: keep text within 0.08..0.92 in U and 0.08..0.86 in V; blue toolbar at top
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(tc.outputs["UV"], sep.inputs[0])
    mr = n.new("ShaderNodeMapRange")  # helper unused-safe
    def cmp(a, b, op):
        c = n.new("ShaderNodeMath"); c.operation = op; c.inputs[1].default_value = b
        l.new(a, c.inputs[0]); return c.outputs[0]
    def mul(a, b):
        c = n.new("ShaderNodeMath"); c.operation = "MULTIPLY"; l.new(a, c.inputs[0]); l.new(b, c.inputs[1]); return c.outputs[0]
    inside = mul(mul(cmp(sep.outputs[0], 0.08, "GREATER_THAN"), cmp(sep.outputs[0], 0.92, "LESS_THAN")),
                 mul(cmp(sep.outputs[1], 0.08, "GREATER_THAN"), cmp(sep.outputs[1], 0.86, "LESS_THAN")))
    white = n.new("ShaderNodeRGB"); white.outputs[0].default_value = (0.92, 0.93, 0.95, 1)
    mix = n.new("ShaderNodeMix"); mix.data_type = "RGBA"
    l.new(inside, mix.inputs["Factor"]); l.new(white.outputs[0], mix.inputs["A"]); l.new(brick.outputs["Color"], mix.inputs["B"])
    bar = cmp(sep.outputs[1], 0.92, "GREATER_THAN")
    blue = n.new("ShaderNodeRGB"); blue.outputs[0].default_value = (0.25, 0.45, 0.85, 1)
    mix2 = n.new("ShaderNodeMix"); mix2.data_type = "RGBA"
    l.new(bar, mix2.inputs["Factor"]); l.new(mix.outputs["Result"], mix2.inputs["A"]); l.new(blue.outputs[0], mix2.inputs["B"])
    l.new(mix2.outputs["Result"], em.inputs["Color"])
    l.new(em.outputs[0], out.inputs[0])
    n.remove(mr)
    return m


def _mat_art_map():
    """Small framed art: carved-wood bay map look (tan land / dark teal water)."""
    m = bpy.data.materials.new("prop_art_map")
    m.use_nodes = True
    nt, n, l = _nodes(m)
    b = n.get("Principled BSDF")
    b.inputs["Roughness"].default_value = 0.7
    tc = n.new("ShaderNodeTexCoord")
    noise = n.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.0
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.6
    l.new(tc.outputs["UV"], noise.inputs["Vector"])
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.48
    ramp.color_ramp.elements[0].color = (0.04, 0.10, 0.10, 1)
    ramp.color_ramp.elements[1].position = 0.52
    ramp.color_ramp.elements[1].color = (0.62, 0.48, 0.32, 1)
    l.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"], b.inputs["Base Color"])
    bump = n.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.4
    l.new(ramp.outputs["Color"], bump.inputs["Height"]); l.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def _mat_lens(strength=25.0, kelvin=3000):
    m = bpy.data.materials.new("prop_downlight_lens")
    m.use_nodes = True
    nt, n, l = _nodes(m)
    n.clear()
    out = n.new("ShaderNodeOutputMaterial")
    em = n.new("ShaderNodeEmission")
    bb = n.new("ShaderNodeBlackbody"); bb.inputs[0].default_value = kelvin
    l.new(bb.outputs[0], em.inputs["Color"])
    em.inputs["Strength"].default_value = strength
    l.new(em.outputs[0], out.inputs[0])
    return m


_SPECIAL = {"prop_laptop_screen": _mat_laptop_screen, "prop_art_map": _mat_art_map,
            "prop_downlight_lens": _mat_lens}

# ----------------------------------------------------------------------------------------------------------
# geometry helpers
# ----------------------------------------------------------------------------------------------------------


def _link(ob, parent=None):
    coll = _TARGET or bpy.context.collection
    coll.objects.link(ob)
    if parent is not None:
        ob.parent = parent
    return ob


def _root(name):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "PLAIN_AXES"
    e.empty_display_size = 0.15
    return _link(e)


def _rrect(w, h, r, seg=3):
    """Rounded rectangle section, CCW, centred. u = width axis, v = height axis."""
    r = min(r, w / 2 - 1e-5, h / 2 - 1e-5)
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180),
                       (w / 2 - r, -h / 2 + r, 270)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def _circle(r, n=12):
    return [(r * math.cos(TAU * k / n), r * math.sin(TAU * k / n)) for k in range(n)]


def catmull(pts, seg=8):
    pts = [Vector(p) for p in pts]
    P = [pts[0] + (pts[0] - pts[1])] + pts + [pts[-1] + (pts[-1] - pts[-2])]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(seg):
            t = k / seg
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(pts[-1].copy())
    return out


def _frames(path, side):
    """Per-point (T, B, N): B ~ side, N = T x B."""
    side = Vector(side)
    out = []
    n = len(path)
    for i in range(n):
        t = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()
        b = (side - side.dot(t) * t).normalized()
        out.append((t, b, t.cross(b)))
    return out


class MB:
    """Tiny bmesh mesh builder with per-primitive materials."""

    def __init__(self):
        self.bm = bmesh.new()
        self.mats = []

    def _tag(self, verts, m, faces=None):
        m = mat(m) if isinstance(m, str) else m
        if m not in self.mats:
            self.mats.append(m)
        idx = self.mats.index(m)
        fs = set(faces or [])
        for v in verts:
            fs.update(v.link_faces)
        for f in fs:
            f.material_index = idx
        return verts

    def box(self, size, center, m, rot=(0, 0, 0)):
        mx = Matrix.LocRotScale(Vector(center), Euler(rot), Vector(size))
        r = bmesh.ops.create_cube(self.bm, size=1.0, matrix=mx)
        return self._tag(r["verts"], m)

    def box2(self, x0, x1, y0, y1, z0, z1, m):
        return self.box((x1 - x0, y1 - y0, z1 - z0), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), m)

    def cyl(self, r, h, center, m, axis="Z", segs=32, r2=None, rot=None):
        rq = {"Z": Euler((0, 0, 0)), "X": Euler((0, math.pi / 2, 0)), "Y": Euler((math.pi / 2, 0, 0))}[axis]
        if rot is not None:
            rq = Euler(rot)
        mx = Matrix.LocRotScale(Vector(center), rq, Vector((1, 1, 1)))
        res = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r,
                                    radius2=r if r2 is None else r2, depth=h, matrix=mx)
        return self._tag(res["verts"], m)

    def sphere(self, r, center, m, scale=(1, 1, 1), u=24, v=12):
        mx = Matrix.LocRotScale(Vector(center), None, Vector(scale))
        res = bmesh.ops.create_uvsphere(self.bm, u_segments=u, v_segments=v, radius=r, matrix=mx)
        return self._tag(res["verts"], m)

    def lathe(self, prof, m, segs=48, mx=None):
        bm = self.bm
        rings = []
        for r, z in prof:
            if r < 1e-6:
                rings.append([bm.verts.new((0, 0, z))])
            else:
                rings.append([bm.verts.new((r * math.cos(TAU * k / segs), r * math.sin(TAU * k / segs), z))
                              for k in range(segs)])
        faces = []
        for a, b in zip(rings, rings[1:]):
            if len(a) == 1 and len(b) == 1:
                continue
            for k in range(segs):
                k1 = (k + 1) % segs
                if len(a) == 1:
                    faces.append(bm.faces.new((a[0], b[k1], b[k])))
                elif len(b) == 1:
                    faces.append(bm.faces.new((a[k], a[k1], b[0])))
                else:
                    faces.append(bm.faces.new((a[k], a[k1], b[k1], b[k])))
        verts = [v for r in rings for v in r]
        if mx is not None:
            bmesh.ops.transform(bm, matrix=mx, verts=verts)
        return self._tag(verts, m, faces)

    def sweep(self, path, section, m, side=(1, 0, 0), scales=None, cap=True, closed=True):
        bm = self.bm
        rings = []
        for i, (p, (t, b, nr)) in enumerate(zip(path, _frames(path, side))):
            su, sv = scales[i] if scales else (1, 1)
            rings.append([bm.verts.new(p + b * (u * su) + nr * (v * sv)) for u, v in section])
        ns = len(section)
        faces = []
        for a, c in zip(rings, rings[1:]):
            for j in range(ns if closed else ns - 1):
                j1 = (j + 1) % ns
                faces.append(bm.faces.new((a[j], a[j1], c[j1], c[j])))
        if cap and closed:
            faces.append(bm.faces.new(rings[0]))
            faces.append(bm.faces.new(list(reversed(rings[-1]))))
        verts = [v for r in rings for v in r]
        return self._tag(verts, m, faces)

    def prism(self, poly, z0, z1, m, mx=None):
        """Extrude a 2D polygon (XY, CCW) from z0 to z1."""
        bm = self.bm
        lo = [bm.verts.new((x, y, z0)) for x, y in poly]
        hi = [bm.verts.new((x, y, z1)) for x, y in poly]
        n = len(poly)
        faces = [bm.faces.new(list(reversed(lo))), bm.faces.new(hi)]
        for i in range(n):
            j = (i + 1) % n
            faces.append(bm.faces.new((lo[i], lo[j], hi[j], hi[i])))
        if mx is not None:
            bmesh.ops.transform(bm, matrix=mx, verts=lo + hi)
        return self._tag(lo + hi, m, faces)

    def quad(self, pts, m):
        vs = [self.bm.verts.new(p) for p in pts]
        f = self.bm.faces.new(vs)
        return self._tag(vs, m, [f])

    def finish(self, name, parent, smooth=True, bevel=0.0, bseg=2, angle=40, subsurf=0, solidify=0.0,
               uv="box", recalc=True, loc=None, rot=None, vgrain=False):
        """vgrain=True: store the mesh in a frame rotated 90deg about Y (object rotation compensates), so
        object-space materials whose grain runs along horizontal u show vertical grain on vertical faces."""
        bm = self.bm
        if vgrain:
            rot = (0, math.pi / 2, 0)
            bmesh.ops.transform(bm, matrix=Matrix.Rotation(math.pi / 2, 4, "Y").inverted(), verts=bm.verts)
        if recalc and bm.faces:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        uvl = bm.loops.layers.uv.new("UVMap")
        if uv == "box":
            for f in bm.faces:
                nx, ny, nz = (abs(c) for c in f.normal)
                for lp in f.loops:
                    co = lp.vert.co
                    if nz >= nx and nz >= ny:
                        lp[uvl].uv = (co.x, co.y)
                    elif nx >= ny:
                        lp[uvl].uv = (co.y, co.z)
                    else:
                        lp[uvl].uv = (co.x, co.z)
        elif uv == "fit_xy":
            xs = [v.co.x for v in bm.verts]; ys = [v.co.y for v in bm.verts]
            x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
            for f in bm.faces:
                for lp in f.loops:
                    lp[uvl].uv = ((lp.vert.co.x - x0) / (x1 - x0), (lp.vert.co.y - y0) / (y1 - y0))
        elif uv == "fit_xz":
            xs = [v.co.x for v in bm.verts]; zs = [v.co.z for v in bm.verts]
            x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)
            for f in bm.faces:
                for lp in f.loops:
                    lp[uvl].uv = ((lp.vert.co.x - x0) / (x1 - x0), (lp.vert.co.z - z0) / (z1 - z0))
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        for mm in self.mats:
            me.materials.append(mm)
        if smooth:
            me.shade_smooth()
        else:
            me.shade_flat()
        ob = _link(bpy.data.objects.new(name, me), parent)
        if loc is not None:
            ob.location = loc
        if rot is not None:
            ob.rotation_euler = rot
        if solidify:
            s = ob.modifiers.new("Solidify", "SOLIDIFY")
            s.thickness = solidify
            s.offset = 0.0
        if bevel:
            b = ob.modifiers.new("Bevel", "BEVEL")
            b.width = bevel
            b.segments = bseg
            b.limit_method = "ANGLE"
            b.angle_limit = math.radians(angle)
            b.harden_normals = smooth
            b.use_clamp_overlap = True
        if subsurf:
            s = ob.modifiers.new("Subsurf", "SUBSURF")
            s.levels = subsurf
            s.render_levels = subsurf
        return ob


def _font(name, text, size, parent, loc, m, align="CENTER", rot=(math.pi / 2, 0, 0), extrude=0.0):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = text
    cu.size = size
    cu.align_x = align
    cu.align_y = "CENTER"
    cu.extrude = extrude
    cu.materials.append(mat(m))
    ob = _link(bpy.data.objects.new(name, cu), parent)
    ob.location = loc
    ob.rotation_euler = rot
    return ob


# ----------------------------------------------------------------------------------------------------------
# FURNITURE
# ----------------------------------------------------------------------------------------------------------


def desk_workstation(w=1.5, d=0.62, h=0.74, top_t=0.05, leg_t=0.045, leg_inset=0.012, modesty_h=0.26,
                     grommet=True, grommet_pos=(0.0, 0.05), grommet_size=(0.17, 0.085)):
    root = _root("desk_workstation")
    wood = MB()
    zt = h - top_t
    wood.box2(-w / 2, w / 2, -d / 2, d / 2, zt, h, "wood_desk_walnut")
    wood.finish("desk.top", root, bevel=0.0025, bseg=2)
    wood = MB()
    for sx in (-1, 1):
        x1 = sx * (w / 2 - leg_inset)
        x0 = x1 - sx * leg_t
        wood.box2(min(x0, x1), max(x0, x1), -d / 2 + leg_inset, d / 2 - leg_inset, 0.0, zt + 0.001, "wood_desk_walnut")
    if modesty_h > 0:
        wood.box2(-w / 2 + leg_inset + leg_t - 0.001, w / 2 - leg_inset - leg_t + 0.001,
                  d / 2 - 0.06, d / 2 - 0.042, zt - modesty_h, zt + 0.001, "wood_desk_walnut")
    wood.finish("desk.legs", root, bevel=0.0025, bseg=2, vgrain=True)
    # levelling glides
    g = MB()
    for sx in (-1, 1):
        for sy in (-1, 1):
            g.cyl(0.012, 0.006, (sx * (w / 2 - leg_inset - leg_t / 2), sy * (d / 2 - 0.05), 0.003), "plastic_black", segs=16)
    g.finish("desk.glides", root, bevel=0.001)
    if grommet:
        gx, gy = grommet_pos
        gw, gd = grommet_size
        p = MB()
        f = 0.008
        # frame (4 bars) proud by 1 mm, lid recessed 1 mm with seam
        p.box2(gx - gw / 2, gx + gw / 2, gy - gd / 2, gy - gd / 2 + f, h - 0.004, h + 0.0012, "plastic_black")
        p.box2(gx - gw / 2, gx + gw / 2, gy + gd / 2 - f, gy + gd / 2, h - 0.004, h + 0.0012, "plastic_black")
        p.box2(gx - gw / 2, gx - gw / 2 + f, gy - gd / 2, gy + gd / 2, h - 0.004, h + 0.0012, "plastic_black")
        p.box2(gx + gw / 2 - f, gx + gw / 2, gy - gd / 2, gy + gd / 2, h - 0.004, h + 0.0012, "plastic_black")
        p.box2(gx - gw / 2 + f + 0.0015, gx + gw / 2 - f - 0.0015, gy - gd / 2 + f + 0.0015, gy + gd / 2 - f - 0.0015,
               h - 0.006, h + 0.0004, "plastic_black")
        p.finish("desk.grommet", root, bevel=0.0006, bseg=2)
    return root


def office_chair_sling(seat_height=0.46, back_top=0.93, arms=True, sling_width=0.456, rib_spacing=0.048,
                       base_radius=0.33, swivel=0.0):
    """Aluminium-group style management chair: black sling on chrome side rails, chrome arms with black pads,
    5-star polished base on twin-wheel casters.  swivel rotates the upper part (radians)."""
    root = _root("office_chair_sling")
    dz = seat_height - 0.46
    hw = sling_width / 2
    rail_x = hw + 0.011
    upper = bpy.data.objects.new("chair.upper", None)
    upper.empty_display_size = 0.05
    _link(upper, root)
    upper.rotation_euler = (0, 0, swivel)

    ctrl = [(-0.238, 0.462), (-0.205, 0.471), (-0.08, 0.465), (0.06, 0.455), (0.15, 0.448), (0.198, 0.478),
            (0.218, 0.56), (0.238, 0.68), (0.258, 0.80), (0.276, back_top - 0.035), (0.284, back_top - 0.012)]
    path2 = catmull([Vector((0, y, z + dz)) for y, z in ctrl], seg=18)
    # arc length
    s_acc = [0.0]
    for a, b in zip(path2, path2[1:]):
        s_acc.append(s_acc[-1] + (b - a).length)
    L = s_acc[-1]
    frames = _frames(path2, (1, 0, 0))

    # --- sling (leather) with welded horizontal ribs
    sl = MB()
    bm = sl.bm
    cols = 17
    ribs = [s for s in [0.035 + k * rib_spacing for k in range(60)] if s < L - 0.03]
    grid = []
    for p, (t, b, nr), s in zip(path2, frames, s_acc):
        rib = sum(math.exp(-((s - r) / 0.0045) ** 2) for r in ribs)
        row = []
        for c in range(cols):
            u = -hw + 2 * hw * c / (cols - 1)
            edge = 1 - (u / hw) ** 2
            sag = 0.011 * edge * min(1.0, s / 0.05, (L - s) / 0.05)
            puff = -0.0032 * (1 - rib) * edge ** 0.3   # padded between ribs (towards sitter)
            row.append(bm.verts.new(p + b * u + nr * (sag + puff)))
        grid.append(row)
    for a, c in zip(grid, grid[1:]):
        for j in range(cols - 1):
            bm.faces.new((a[j], a[j + 1], c[j + 1], c[j]))
    sl._tag([v for r in grid for v in r], "leather_black")
    sl.finish("chair.sling", upper, solidify=0.006, recalc=True)

    # --- rolls (sling wrapped over front / top)
    rolls = MB()
    p0, pt = path2[0], path2[-1]
    rolls.cyl(0.016, 2 * hw + 0.004, (0, p0.y + 0.004, p0.z - 0.002), "leather_black", axis="X", segs=24)
    rolls.cyl(0.021, 2 * hw + 0.006, (0, pt.y - 0.004, pt.z + 0.004), "leather_black", axis="X", segs=24)
    rolls.finish("chair.rolls", upper, bevel=0.008, bseg=4)

    # --- side rails (chrome) + arms + spider
    ch = MB()
    sec = _rrect(0.022, 0.032, 0.007)
    rail_path = path2[2:-2]
    n = len(rail_path)
    for sx in (-1, 1):
        rp = [p + Vector((sx * rail_x, 0, 0)) for p in rail_path]
        ch.sweep(rp, sec, "metal_chrome")
    # back stretcher: curved chrome bow behind the sling, a little below the top roll
    i_st = max(i for i, sa in enumerate(s_acc) if sa < L - 0.085)
    pst, (tst, bst, nst) = path2[i_st], frames[i_st]
    bow = [pst + Vector((u, 0, 0)) + nst * (0.014 + 0.012 * (1 - (u / rail_x) ** 2)) - tst * (0.02 * (u / rail_x) ** 2)
           for u in [rail_x * (-1 + 2 * k / 24) for k in range(25)]]
    ch.sweep(bow, _rrect(0.016, 0.009, 0.004), "metal_chrome", side=tst)
    # spider (two cross bars + spine) under the seat
    zr = 0.43 + dz
    for yb in (-0.07, 0.12):
        ch.box2(-rail_x - 0.004, rail_x + 0.004, yb - 0.016, yb + 0.016, zr - 0.012, zr + 0.012, "metal_chrome")
    ch.box2(-0.03, 0.03, -0.09, 0.14, zr - 0.02, zr + 0.006, "metal_chrome")
    if arms:
        arm_x = rail_x + 0.034
        ap = catmull([Vector(p) for p in [(0, 0.168, 0.455), (0, 0.172, 0.53), (0, 0.155, 0.595),
                                          (0, 0.11, 0.628), (0, 0.03, 0.636), (0, -0.09, 0.636),
                                          (0, -0.165, 0.630)]], seg=8)
        for sx in (-1, 1):
            pts = [p + Vector((sx * arm_x, 0, dz)) for p in ap]
            ch.sweep(pts, _rrect(0.017, 0.026, 0.007), "metal_chrome", side=(1, 0, 0))
            ch.box2(min(sx * rail_x, sx * arm_x) - 0.006, max(sx * rail_x, sx * arm_x) + 0.006,
                    0.15, 0.188, 0.44 + dz, 0.47 + dz, "metal_chrome")
    ch.finish("chair.chrome", upper, bevel=0.0025, bseg=2, angle=50)

    if arms:
        pad = MB()
        for sx in (-1, 1):
            pad.box((0.05, 0.25, 0.024), (sx * arm_x, -0.045, 0.636 + 0.013 + 0.012 + dz), "leather_black")
        pad.finish("chair.armpads", upper, bevel=0.010, bseg=4, angle=30)

    # mechanism
    mech = MB()
    mech.box2(-0.065, 0.065, -0.06, 0.11, 0.385 + dz, 0.41 + dz, "plastic_black")
    mech.cyl(0.012, 0.05, (0.09, 0.0, 0.395 + dz), "plastic_black", axis="X", segs=16)
    mech.finish("chair.mechanism", upper, bevel=0.004, bseg=2)

    # --- base (fixed, not swivelled): column, hub, 5 legs, casters
    bs = MB()
    bs.cyl(0.0145, 0.26 + dz, (0, 0, 0.13 + (0.26 + dz) / 2), "metal_chrome", segs=24)        # piston
    bs.lathe([(0.0, 0.085), (0.042, 0.085), (0.046, 0.10), (0.04, 0.135), (0.026, 0.145), (0.025, 0.29),
              (0.019, 0.30), (0.0, 0.30)], "metal_chrome", segs=40)                          # hub + sleeve
    R = base_radius
    leg_ctrl = [(0.03, 0.118), (0.12, 0.112), (0.24, 0.100), (R - 0.01, 0.091), (R + 0.006, 0.090)]
    for k in range(5):
        a = -math.pi / 2 + k * TAU / 5
        d = Vector((math.cos(a), math.sin(a), 0))
        side = Vector((-d.y, d.x, 0))
        pts = catmull([d * r + Vector((0, 0, z)) for r, z in leg_ctrl], seg=5)
        nn = len(pts)
        scales = [(1.0 - 0.32 * i / (nn - 1), 1.0 - 0.25 * i / (nn - 1)) for i in range(nn)]
        bs.sweep(pts, _rrect(0.044, 0.03, 0.011), "metal_chrome", side=side, scales=scales)
        tip = d * R
        bs.cyl(0.0125, 0.03, (tip.x, tip.y, 0.077), "metal_chrome", segs=16)                 # caster socket
    bs.finish("chair.base", root, bevel=0.002, bseg=2, angle=50)

    cs = MB()
    hood = MB()
    for k in range(5):
        a = -math.pi / 2 + k * TAU / 5
        d = Vector((math.cos(a), math.sin(a), 0))
        side = Vector((-d.y, d.x, 0))
        c = d * (R + 0.018)
        ang = math.atan2(d.y, d.x)
        for s in (-1, 1):
            wc = c + side * (s * 0.0125)
            cs.cyl(0.025, 0.012, (wc.x, wc.y, 0.025), "plastic_black", rot=(0, math.pi / 2, ang + math.pi / 2), segs=28)
        hood.box((0.058, 0.013, 0.032), (c.x - d.x * 0.008, c.y - d.y * 0.008, 0.048), "metal_chrome",
                 rot=(0, 0, ang))
        hood.cyl(0.009, 0.02, (c.x - d.x * 0.02, c.y - d.y * 0.02, 0.066), "metal_chrome", segs=12)
    cs.finish("chair.wheels", root, bevel=0.004, bseg=3)
    hood.finish("chair.caster_hoods", root, bevel=0.005, bseg=3)
    return root


def credenza_counter(w=1.4, d=0.62, h=0.92, top_t=0.03, overhang=0.02, knee=0.43, bay=0.36, door=0.33,
                     kick_h=0.09, kick_recess=0.05, angled_end=0.0, waste_flap=True):
    """Kitchenette counter: quartz top, oak carcass with open knee space (left), open shelf bay, door with
    waste flap, second door (right); black recessed toe kick. angled_end = chamfer (m) of the front-right corner."""
    root = _root("credenza_counter")
    x0, x1 = -w / 2, w / 2
    yf, yb = -d / 2, d / 2
    cf = yf + overhang            # carcass front plane
    ch = h - top_t
    c = angled_end
    top_poly = [(x0, yf), (x1 - c, yf), (x1, yf + c), (x1, yb), (x0, yb)] if c > 0 else \
        [(x0, yf), (x1, yf), (x1, yb), (x0, yb)]
    t = MB()
    t.prism(top_poly, ch, h, "quartz_white")
    t.finish("credenza.top", root, bevel=0.003, bseg=3)

    oak = MB()
    pt = 0.022
    # left end panel (to the floor)
    oak.box2(x0 + 0.004, x0 + 0.004 + pt, cf, yb, 0, ch, "wood_cabinet_oak")
    # knee space back panel
    xk = x0 + 0.004 + pt + knee
    oak.box2(x0 + 0.004 + pt, xk, yb - 0.02, yb, 0.0, ch, "wood_cabinet_oak")
    # shelf bay
    xb0, xb1 = xk, xk + bay
    oak.box2(xb0, xb0 + pt, cf, yb, kick_h, ch, "wood_cabinet_oak")
    oak.box2(xb1 - pt, xb1, cf, yb, kick_h, ch, "wood_cabinet_oak")
    oak.box2(xb0 + pt, xb1 - pt, yb - 0.02, yb, kick_h, ch, "wood_cabinet_oak")
    oak.box2(xb0 + pt, xb1 - pt, cf, yb - 0.02, kick_h, kick_h + pt, "wood_cabinet_oak")
    oak.box2(xb0 + pt, xb1 - pt, cf, yb - 0.02, ch - pt, ch, "wood_cabinet_oak")
    inner = ch - pt - (kick_h + pt)
    for k in (1, 2):
        z = kick_h + pt + inner * k / 3
        oak.box2(xb0 + pt, xb1 - pt, cf + 0.01, yb - 0.02, z - 0.009, z + 0.009, "wood_cabinet_oak")
    # door carcass
    xd0 = xb1
    xr = x1 - 0.004
    door_t = 0.019
    body_poly = [(xd0, cf + door_t), (xr - c, cf + door_t), (xr, cf + door_t + c), (xr, yb), (xd0, yb)] if c > 0 \
        else [(xd0, cf + door_t), (xr, cf + door_t), (xr, yb), (xd0, yb)]
    oak.prism(body_poly, kick_h, ch, "wood_cabinet_oak")
    gap = 0.003
    za, zb = kick_h + gap, ch - gap
    xa1 = min(xd0 + door, xr - c - 0.05)
    oak.box2(xd0 + gap, xa1 - gap / 2, cf, cf + door_t, za, zb, "wood_cabinet_oak")
    oak.box2(xa1 + gap / 2, xr - c - (gap if c > 0 else 0), cf, cf + door_t, za, zb, "wood_cabinet_oak")
    if c > 0:
        L = math.hypot(c, c)
        mid = Vector((xr - c / 2, cf + c / 2 + door_t / 2, (za + zb) / 2))
        oak.box((L - 2 * gap, door_t, zb - za), mid, "wood_cabinet_oak", rot=(0, 0, math.atan2(c, c)))
    oak.finish("credenza.oak", root, bevel=0.0015, bseg=2, vgrain=True)

    blk = MB()
    blk.box2(xb0 + 0.002, xr - 0.002, cf + kick_recess, yb - 0.01, 0.0, kick_h + 0.002, "plastic_black")
    # handle + lock on door A
    hx = xd0 + 0.04
    blk.box2(hx - 0.006, hx + 0.006, cf - 0.022, cf - 0.002, (za + zb) / 2 - 0.02, (za + zb) / 2 + 0.11, "metal_black")
    blk.box2(hx - 0.004, hx + 0.004, cf - 0.006, cf, (za + zb) / 2 + 0.002, (za + zb) / 2 + 0.01, "metal_black")
    blk.box2(hx - 0.004, hx + 0.004, cf - 0.006, cf, (za + zb) / 2 + 0.08, (za + zb) / 2 + 0.088, "metal_black")
    blk.finish("credenza.black", root, bevel=0.002, bseg=2)
    lock = MB()
    lock.cyl(0.008, 0.006, (hx, cf - 0.002, (za + zb) / 2 - 0.06), "metal_chrome", axis="Y", segs=20)
    lock.cyl(0.0012, 0.0062, (hx, cf - 0.0022, (za + zb) / 2 - 0.06), "plastic_black", axis="Y", segs=8)
    lock.finish("credenza.lock", root, bevel=0.0008)
    if waste_flap:
        fx = (xd0 + xa1) / 2 + 0.015
        fx = xd0 + (xa1 - xd0) * 0.56
        fw, fh = (xa1 - xd0) * 0.62, 0.115
        fz1 = zb - 0.04
        fz0 = fz1 - fh
        fr = 0.014
        wf = MB()
        y0, y1 = cf - 0.004, cf + 0.001
        wf.box2(fx - fw / 2, fx + fw / 2, y0, y1, fz1 - fr, fz1, "metal_black")
        wf.box2(fx - fw / 2, fx + fw / 2, y0, y1, fz0, fz0 + fr, "metal_black")
        wf.box2(fx - fw / 2, fx - fw / 2 + fr, y0, y1, fz0, fz1, "metal_black")
        wf.box2(fx + fw / 2 - fr, fx + fw / 2, y0, y1, fz0, fz1, "metal_black")
        # dark opening + recessed flap behind it
        wf.box2(fx - fw / 2 + fr, fx + fw / 2 - fr, cf + 0.004, cf + 0.03, fz0 + fr, fz1 - fr, "plastic_black")
        wf.finish("credenza.waste_flap", root, bevel=0.002, bseg=2)
    return root


# ----------------------------------------------------------------------------------------------------------
# WALL
# ----------------------------------------------------------------------------------------------------------


def floating_shelf(w=1.35, d=0.25, t=0.04):
    root = _root("floating_shelf")
    m = MB()
    m.box2(-w / 2, w / 2, -d, 0, 0, t, "metal_black")
    m.finish("shelf", root, bevel=0.002, bseg=2)
    return root


def _mitre_frame(mb, W, H, fw, y0, y1, z0, m):
    """Four mitred frame members in the XZ plane (outer W x H, bottom at z0), depth y0..y1."""
    ox0, ox1, oz0, oz1 = -W / 2, W / 2, z0, z0 + H
    ix0, ix1, iz0, iz1 = ox0 + fw, ox1 - fw, oz0 + fw, oz1 - fw
    rot = Matrix.Rotation(math.pi / 2, 4, "X")  # local XY -> XZ (y -> z)
    for poly in ([(ox0, oz0), (ox1, oz0), (ix1, iz0), (ix0, iz0)],
                 [(ox1, oz0), (ox1, oz1), (ix1, iz1), (ix1, iz0)],
                 [(ox1, oz1), (ox0, oz1), (ix0, iz1), (ix1, iz1)],
                 [(ox0, oz1), (ox0, oz0), (ix0, iz0), (ix0, iz1)]):
        # prism in XY then rotate (x, y, z) -> (x, -z, y); extrude along -y means local z from -y1..-y0
        mb.prism(poly, -y1, -y0, m, mx=rot)


def framed_print(size=0.75, frame_w=0.025, depth=0.035, mat_border=0.085, glass=True, art="print_tree_ring",
                 height=None):
    """Black-frame square print: white mat with bevelled opening, artwork plane with 0-1 UVs."""
    W = size
    H = height or size
    root = _root("framed_print")
    fr = MB()
    _mitre_frame(fr, W, H, frame_w, -depth, 0.0, 0.0, "metal_black")
    fr.finish("print.frame", root, bevel=0.0018, bseg=2, smooth=True)
    mt = MB()
    iw, ih = W - 2 * frame_w, H - 2 * frame_w
    _mitre_frame(mt, iw + 0.002, ih + 0.002, mat_border, -depth + 0.010, -depth + 0.0135, frame_w - 0.001,
                 "plastic_white")
    mt.box2(-iw / 2, iw / 2, -depth + 0.016, -depth + 0.019, frame_w, H - frame_w, "metal_black")  # backing
    mt.finish("print.mat", root, bevel=0.0008, bseg=1)
    a = MB()
    ow = iw - 2 * mat_border + 0.01
    oh = ih - 2 * mat_border + 0.01
    za = frame_w + mat_border - 0.005
    yy = -depth + 0.0145
    # built in local XY and rotated +90deg about X (local +Z normal -> world -Y): Generated coords stay 0..1
    a.quad([(-ow / 2, 0, 0), (ow / 2, 0, 0), (ow / 2, oh, 0), (-ow / 2, oh, 0)], art)
    a.finish("print.artwork", root, smooth=False, uv="fit_xy", recalc=False, loc=(0, yy, za),
             rot=(math.pi / 2, 0, 0))
    if glass:
        g = MB()
        g.box2(-iw / 2, iw / 2, -depth + 0.006, -depth + 0.008, frame_w, H - frame_w, "glass_clear")
        ob = g.finish("print.glass", root, smooth=False)
        ob.visible_shadow = False
    return root


def _plate(mb, w, h, t, m="plastic_white"):
    mb.box2(-w / 2, w / 2, -t, 0, 0, h, m)


def outlet_plate(w=0.07, h=0.115, t=0.006):
    """US duplex receptacle on a decorator wall plate."""
    root = _root("outlet_plate")
    p = MB()
    _plate(p, w, h, t)
    p.box2(-0.0170, 0.0170, -t - 0.0025, -t + 0.001, h / 2 - 0.033, h / 2 + 0.033, "plastic_white")
    p.finish("outlet.plate", root, bevel=0.0018, bseg=3)
    s = MB()
    yf = -t - 0.0025
    for zc in (h / 2 + 0.0165, h / 2 - 0.0165):
        s.box2(-0.0075, -0.0053, yf - 0.0003, yf + 0.003, zc - 0.0005, zc + 0.0075, "plastic_black")
        s.box2(0.0055, 0.0073, yf - 0.0003, yf + 0.003, zc - 0.0005, zc + 0.0065, "plastic_black")
        s.cyl(0.0024, 0.0036, (0, yf + 0.0015, zc - 0.0075), "plastic_black", axis="Y", segs=12)
    s.box2(-0.0012, 0.0012, -t - 0.0003, -t + 0.002, h / 2 - 0.0013, h / 2 + 0.0013, "metal_chrome")  # screw
    s.finish("outlet.slots", root, smooth=False)
    return root


def data_plate(w=0.07, h=0.115, t=0.006, ports=2):
    """Data/communications plate with blue keystone jacks and a label strip."""
    root = _root("data_plate")
    p = MB()
    _plate(p, w, h, t)
    p.box2(-0.0170, 0.0170, -t - 0.002, -t + 0.001, h / 2 - 0.033, h / 2 + 0.033, "plastic_white")
    p.finish("data.plate", root, bevel=0.0018, bseg=3)
    j = MB()
    yf = -t - 0.002
    for k in range(ports):
        xc = (k - (ports - 1) / 2) * 0.0155
        j.box2(xc - 0.0068, xc + 0.0068, yf - 0.0012, yf + 0.002, h / 2 - 0.006, h / 2 + 0.0105, "prop_plastic_blue")
        j.box2(xc - 0.0045, xc + 0.0045, yf - 0.0014, yf + 0.0, h / 2 - 0.003, h / 2 + 0.006, "plastic_black")
    j.box2(-0.014, 0.014, yf - 0.0006, yf + 0.001, h / 2 + 0.019, h / 2 + 0.027, "plastic_white")  # label
    j.finish("data.jacks", root, bevel=0.0006, bseg=1)
    return root


def thermostat(w=0.085, h=0.12, t=0.026):
    root = _root("thermostat")
    p = MB()
    p.box2(-w / 2, w / 2, -t, 0, 0, h, "plastic_white")
    p.finish("thermostat.body", root, bevel=0.008, bseg=4)
    s = MB()
    s.box2(-0.019, 0.019, -t - 0.0008, -t + 0.002, h * 0.58, h * 0.58 + 0.024, "plastic_black")
    for k in range(3):
        s.cyl(0.0035, 0.002, (-0.016 + k * 0.016, -t - 0.0006, h * 0.3), "plastic_white", axis="Y", segs=12)
    s.finish("thermostat.display", root, bevel=0.0008)
    return root


# ----------------------------------------------------------------------------------------------------------
# CEILING
# ----------------------------------------------------------------------------------------------------------


def _lumens_to_watts(lm, spot_deg=360.0, efficacy=683.0 / 4.0):
    """Blender spot power is specified as if the light radiated in all directions. `efficacy` ~170 lm/W
    is a pragmatic 'white light in Cycles' constant (683 lm/W is only valid for 555 nm)."""
    half = math.radians(min(spot_deg, 359.0)) / 2
    omega = TAU * (1 - math.cos(half))
    return lm / efficacy * (2 * TAU / omega)


def recessed_downlight(diameter=0.15, lumens=900, kelvin=3000, beam_deg=100, lens_strength=25.0, watts=None,
                       light=True):
    """Round recessed LED downlight: white trim flange, reflector, emissive lens + warm spot light child."""
    root = _root("recessed_downlight")
    R = diameter / 2
    ap = R * 0.80
    t = MB()
    t.lathe([(ap, 0.004), (ap, -0.002), (ap + 0.002, -0.0045), (R - 0.003, -0.0045), (R, -0.002), (R, 0.0),
             (R - 0.002, 0.0005)], "plastic_white", segs=64)
    t.lathe([(ap - 0.001, 0.0), (ap * 0.80, 0.045), (ap * 0.78, 0.05)], "metal_chrome", segs=48)
    t.lathe([(ap * 0.9, 0.05), (ap * 0.9, 0.08), (0.0, 0.08)], "plastic_black", segs=24)
    t.finish("downlight.trim", root, bevel=0.0008, bseg=2, recalc=False)
    lens_m = bpy.data.materials.get("prop_downlight_lens") or _mat_lens(lens_strength, kelvin)
    e = MB()
    e.lathe([(0.0, 0.040), (ap * 0.80, 0.040)], lens_m, segs=48)
    lob = e.finish("downlight.lens", root, smooth=False, recalc=False)
    lob.visible_shadow = False
    if light:
        ld = bpy.data.lights.new("downlight.light", "SPOT")
        ld.spot_size = math.radians(beam_deg)
        ld.spot_blend = 0.6
        ld.shadow_soft_size = ap * 0.6
        ld.energy = watts if watts is not None else _lumens_to_watts(lumens, beam_deg)
        bb = _kelvin_rgb(kelvin)
        ld.color = bb
        lo = _link(bpy.data.objects.new("downlight.light", ld), root)
        lo.location = (0, 0, 0.035)
    return root


def _kelvin_rgb(k):
    """Approximate blackbody colour (Tanner Helland fit), linear-ish."""
    t = k / 100.0
    r = 1.0 if t <= 66 else min(1, 1.292936 * (t - 60) ** -0.1332)
    g = (0.39008 * math.log(t) - 0.63184) if t <= 66 else 1.129891 * (t - 60) ** -0.0755
    b = 1.0 if t >= 66 else (0 if t <= 19 else 0.543206 * math.log(t - 10) - 1.19625)
    srgb = [max(0, min(1, v)) for v in (r, g, b)]
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in srgb)


def smoke_detector(r=0.068):
    """Ceiling smoke detector: flat-domed white disc with vent ring and red status LED."""
    root = _root("smoke_detector")
    m = MB()
    m.lathe([(0.0, 0.0), (r, 0.0), (r, -0.010), (r - 0.004, -0.016), (r - 0.012, -0.018), (r - 0.013, -0.023),
             (r - 0.016, -0.024), (r - 0.017, -0.029), (r * 0.55, -0.033), (r * 0.5, -0.038),
             (r * 0.48, -0.042), (r * 0.25, -0.045), (0.0, -0.0455)], "plastic_white", segs=64)
    m.finish("smoke.body", root, bevel=0.0012, bseg=2, angle=30, recalc=False)
    led = MB()
    led.sphere(0.003, (r * 0.38, 0, -0.041), "prop_red_led", u=12, v=6)
    led.box2(-0.009, 0.009, -r + 0.011, -r + 0.016, -0.0225, -0.0185, "prop_red_label")
    led.finish("smoke.led", root)
    return root


def ceiling_diffuser_square(size=0.6, rings=3):
    """2x2 ft square louvered supply diffuser (concentric stepped louvers + centre plaque)."""
    root = _root("ceiling_diffuser_square")
    m = MB()
    bm = m.bm
    a0 = size / 2
    verts = []

    def sq(a, z):
        return [bm.verts.new(p) for p in ((-a, -a, z), (a, -a, z), (a, a, z), (-a, a, z))]

    def band(ao, ai, zo, zi, th=0.0015):
        to, ti = sq(ao, zo), sq(ai, zi)
        bo, bi = sq(ao, zo + th), sq(ai, zi + th)
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((to[i], to[j], ti[j], ti[i]))
            bm.faces.new((bo[j], bo[i], bi[i], bi[j]))
            bm.faces.new((to[j], to[i], bo[i], bo[j]))
            bm.faces.new((ti[i], ti[j], bi[j], bi[i]))
        verts.extend(to + ti + bo + bi)

    band(a0, a0 - 0.035, -0.006, -0.006)                       # flat outer flange
    band(a0 - 0.035, a0 - 0.042, -0.006, 0.004)                # inner return
    step = (a0 - 0.042 - size * 0.22) / rings
    for k in range(rings):
        ao = a0 - 0.048 - k * step
        band(ao, ao - step * 0.85, -0.004 - 0.009 * k, -0.012 - 0.009 * k)
    m._tag(verts, "plastic_white")
    ac = size * 0.22
    m.box2(-ac, ac, -ac, ac, -0.012 - 0.009 * rings, -0.008 - 0.009 * rings, "plastic_white")
    m.finish("diffuser.face", root, bevel=0.0008, bseg=1, recalc=True)
    d = MB()
    d.box2(-a0 + 0.04, a0 - 0.04, -a0 + 0.04, a0 - 0.04, 0.06, 0.07, "plastic_black")  # dark plenum
    d.finish("diffuser.plenum", root, smooth=False)
    return root


def ceiling_speaker_round(r=0.105):
    root = _root("ceiling_speaker_round")
    m = MB()
    m.lathe([(r * 0.82, 0.006), (r * 0.82, -0.001), (r * 0.86, -0.004), (r - 0.002, -0.004), (r, -0.002),
             (r, 0.0)], "plastic_white", segs=64)
    m.lathe([(0.0, -0.0015), (r * 0.82, -0.0025)], "plastic_white", segs=64)
    m.finish("speaker.trim", root, bevel=0.0008, bseg=2, recalc=False)
    g = MB()
    # grille hint: shallow concentric beads (subtle shading only)
    for k in range(2, 7):
        rr = r * 0.82 * k / 7
        g.lathe([(rr - 0.0015, -0.0025), (rr, -0.0034), (rr + 0.0015, -0.0025)], "plastic_white", segs=48)
    g.finish("speaker.grille", root, smooth=True, recalc=False)
    return root


# ----------------------------------------------------------------------------------------------------------
# DECOR / PROPS
# ----------------------------------------------------------------------------------------------------------

_VASES = {
    # (r, z) outer profiles, height-normalised later
    "pedestal": [(0.0, 0.0), (0.040, 0.0), (0.042, 0.006), (0.036, 0.02), (0.030, 0.045), (0.042, 0.075),
                 (0.064, 0.115), (0.068, 0.14), (0.060, 0.165), (0.045, 0.182), (0.043, 0.19), (0.045, 0.196)],
    "bulb": [(0.0, 0.0), (0.035, 0.0), (0.038, 0.004), (0.06, 0.04), (0.072, 0.08), (0.066, 0.115),
             (0.045, 0.14), (0.04, 0.152), (0.043, 0.158)],
    "bud": [(0.0, 0.0), (0.028, 0.0), (0.03, 0.004), (0.045, 0.04), (0.047, 0.07), (0.035, 0.11),
            (0.017, 0.135), (0.016, 0.16), (0.019, 0.165)],
    "bowl": [(0.0, 0.0), (0.05, 0.0), (0.054, 0.003), (0.08, 0.03), (0.095, 0.065), (0.098, 0.075)],
    "cylinder": [(0.0, 0.0), (0.05, 0.0), (0.052, 0.004), (0.052, 0.18), (0.05, 0.184)],
}


def _vessel(mb, style, height, wall, m, inner_floor=None):
    raw = _VASES[style]
    prof = [raw[0]] + [(p.x, p.y) for p in catmull([Vector(q) for q in raw[1:]], seg=4)]
    zmax = prof[-1][1]
    s = height / zmax
    outer = [(r * s, z * s) for r, z in prof]
    rim_r, rim_z = outer[-1]
    floor = inner_floor if inner_floor is not None else wall * 2
    inner = [(max(r - wall, 0.002), z) for r, z in reversed(outer[1:-1]) if z > floor + wall]
    inner.append((max(inner[-1][0] - wall, 0.002), floor))
    inner.append((0.0, floor))
    prof2 = outer + [(rim_r - wall * 0.5, rim_z + wall * 0.3), (rim_r - wall, rim_z)] + inner
    mb.lathe(prof2, m, segs=48)
    return rim_r - wall, rim_z


def vase_ceramic(style="bud", height=0.16, material="ceramic_white"):
    root = _root("vase_ceramic")
    m = MB()
    _vessel(m, style, height, 0.006, material)
    m.finish("vase", root, bevel=0.0015, bseg=2, angle=35, recalc=False)
    return root


def glass_votive_smoke(height=0.075, r=0.033):
    """Smoked-glass votive / tumbler (seen in pairs on the top shelf)."""
    root = _root("glass_votive_smoke")
    m = MB()
    m.lathe([(0, 0), (r * 0.92, 0), (r, 0.004), (r, height), (r - 0.003, height), (r - 0.003, 0.012),
             (0, 0.012)], "prop_glass_smoke", segs=40)
    m.finish("votive", root, bevel=0.001, bseg=2, recalc=False)
    return root


def decor_bowl_amber(diameter=0.19, height=0.045):
    root = _root("decor_bowl_amber")
    m = MB()
    R = diameter / 2
    m.lathe([(0, 0), (R * 0.45, 0), (R * 0.85, height * 0.45), (R, height), (R - 0.004, height),
             (R * 0.82, height * 0.5), (R * 0.42, 0.006), (0, 0.006)], "prop_glass_amber", segs=56)
    m.finish("bowl", root, bevel=0.0012, bseg=2, recalc=False)
    return root


def water_glass(height=0.12, r=0.034, fill=0.55):
    root = _root("water_glass")
    m = MB()
    rb = r * 0.9
    m.lathe([(0, 0), (rb - 0.002, 0), (rb, 0.002), (r, height), (r - 0.0022, height),
             (rb - 0.0022, 0.008), (0, 0.008)], "glass_clear", segs=48)
    m.finish("glass", root, bevel=0.0006, bseg=2, recalc=False)
    if fill > 0:
        w = MB()
        zt = 0.008 + (height - 0.008) * fill
        rt = rb + (r - rb) * (zt / height) - 0.0023
        w.lathe([(0, 0.0081), (rb - 0.0023, 0.0081), (rt, zt), (0, zt)], "prop_water", segs=48)
        w.finish("water", root, smooth=True, recalc=False)
    return root


def stacked_stones_decor(count=4, base=0.055, seed=3):
    """Small white stacked-pebble sculpture."""
    root = _root("stacked_stones_decor")
    rng = random.Random(seed)
    m = MB()
    z = 0.0
    for k in range(count):
        r = base * (1 - 0.13 * k) * rng.uniform(0.95, 1.05)
        hz = r * rng.uniform(0.36, 0.44)
        m.sphere(1.0, (rng.uniform(-0.003, 0.003), rng.uniform(-0.003, 0.003), z + hz), "ceramic_white",
                 scale=(r, r * rng.uniform(0.85, 0.95), hz), u=32, v=16)
        z += hz * 1.85
    m.finish("stones", root, recalc=True)
    return root


def book_stack(count=3, seed=7, covers=("prop_book_cover_cream", "prop_book_cover_white", "prop_book_cover_sand")):
    """Stack of hardback books lying flat; spines face front (-Y)."""
    root = _root("book_stack")
    rng = random.Random(seed)
    m = MB()
    z = 0.0
    for k in range(count):
        w = rng.uniform(0.20, 0.24) * (1 - 0.04 * k)
        d = rng.uniform(0.14, 0.16)
        th = rng.uniform(0.018, 0.03)
        ox, oy = rng.uniform(-0.008, 0.008), rng.uniform(-0.005, 0.005)
        cv = covers[k % len(covers)]
        bt = 0.0022
        # boards
        m.box2(ox - w / 2, ox + w / 2, oy - d / 2, oy + d / 2, z, z + bt, cv)
        m.box2(ox - w / 2, ox + w / 2, oy - d / 2, oy + d / 2, z + th - bt, z + th, cv)
        # spine (front)
        m.box2(ox - w / 2, ox + w / 2, oy - d / 2, oy - d / 2 + 0.003, z, z + th, cv)
        # page block (inset 3 mm on three sides)
        m.box2(ox - w / 2 + 0.003, ox + w / 2 - 0.003, oy - d / 2 + 0.003, oy + d / 2 - 0.003, z + bt, z + th - bt,
               "prop_book_pages")
        # spine title band
        m.box2(ox - w * 0.38, ox + w * 0.05, oy - d / 2 - 0.0003, oy - d / 2 + 0.001, z + th * 0.44, z + th * 0.56,
               "prop_ink_dark")
        m.box2(ox + w * 0.25, ox + w * 0.36, oy - d / 2 - 0.0003, oy - d / 2 + 0.001, z + th * 0.44, z + th * 0.56,
               "prop_ink_dark")
        z += th
    m.finish("books", root, bevel=0.0007, bseg=1)
    return root


def small_framed_art(w=0.26, h=0.34, frame_w=0.018, depth=0.02, lean_deg=8.0):
    """Small black-framed picture leaning back against the wall (shelf top). Origin bottom-centre."""
    root = _root("small_framed_art")
    piv = bpy.data.objects.new("small_art.pivot", None)
    piv.empty_display_size = 0.03
    _link(piv, root)
    piv.rotation_euler = (-math.radians(lean_deg), 0, 0)
    piv.location = (0, depth, 0)
    fr = MB()
    _mitre_frame(fr, w, h, frame_w, -depth, 0, 0, "metal_black")
    fr.box2(-w / 2 + frame_w, w / 2 - frame_w, -depth * 0.35, -depth * 0.2, frame_w, h - frame_w, "metal_black")
    fr.finish("small_art.frame", piv, bevel=0.0012, bseg=2)
    a = MB()
    a.quad([(-w / 2 + frame_w, -depth * 0.36, frame_w), (w / 2 - frame_w, -depth * 0.36, frame_w),
            (w / 2 - frame_w, -depth * 0.36, h - frame_w), (-w / 2 + frame_w, -depth * 0.36, h - frame_w)],
           "prop_art_map")
    a.finish("small_art.art", piv, smooth=False, uv="fit_xz", recalc=False)
    return root


def potted_fern(pot="pedestal", pot_height=0.19, fronds=48, frond_len=(0.15, 0.28), droop=1.0, seed=11,
                pot_material="ceramic_white"):
    """White ceramic vase with a Boston-fern made of arching fronds with folded leaflets (pinnae)."""
    root = _root("potted_fern")
    rng = random.Random(seed)
    pm = MB()
    in_r, rim_z = _vessel(pm, pot, pot_height, 0.006, pot_material)
    pm.finish("fern.pot", root, bevel=0.0015, bseg=2, angle=35, recalc=False)
    soil = MB()
    soil.cyl(in_r * 0.98, 0.004, (0, 0, rim_z - 0.012), "prop_soil", segs=32)
    soil.finish("fern.soil", root, smooth=False)

    lf = MB()
    bm = lf.bm
    verts_all = []
    base_z = rim_z - 0.01
    for i in range(fronds):
        a = TAU * i / fronds + rng.uniform(-0.3, 0.3)
        inner = rng.random()
        e0 = math.radians(rng.uniform(50, 85) if inner < 0.55 else rng.uniform(20, 50))
        L = rng.uniform(*frond_len) * (0.7 if inner < 0.25 else 1.0)
        bend = math.radians(rng.uniform(70, 120) if inner < 0.55 else rng.uniform(110, 190)) * droop
        twist = rng.uniform(-0.25, 0.25)
        N = 20
        sr = in_r * rng.uniform(0.1, 0.7)
        pts = [Vector((math.cos(a) * sr, math.sin(a) * sr, base_z))]
        for k in range(1, N + 1):
            t = k / N
            e = e0 - bend * t ** 1.4
            aa = a + twist * t
            dv = Vector((math.cos(aa) * math.cos(e), math.sin(aa) * math.cos(e), math.sin(e)))
            pts.append(pts[-1] + dv * (L / N))
        # rachis
        sec = [(0.0012, 0), (-0.0006, 0.001), (-0.0006, -0.001)]
        frames = _frames(pts, (-math.sin(a), math.cos(a), 0))
        rings = []
        for k, (p, (t_, b_, n_)) in enumerate(zip(pts, frames)):
            sc = 1 - 0.75 * k / N
            rings.append([bm.verts.new(p + b_ * (u * sc) + n_ * (v * sc)) for u, v in sec])
        for r0, r1 in zip(rings, rings[1:]):
            for j in range(3):
                bm.faces.new((r0[j], r0[(j + 1) % 3], r1[(j + 1) % 3], r1[j]))
        verts_all += [v for r in rings for v in r]
        # pinnae
        npair = max(12, int(38 * L / 0.3))
        pmax = min(0.034, L * rng.uniform(0.13, 0.16))
        for q in range(npair):
            t = 0.10 + 0.88 * q / max(1, npair - 1)
            fidx = t * N
            k0 = int(fidx); k1 = min(k0 + 1, N); fr_ = fidx - k0
            p = pts[k0].lerp(pts[k1], fr_)
            T, B, Nn = frames[k0]
            if Nn.z < 0:
                Nn = -Nn
            shape = min(1.0, (t - 0.05) / 0.18) ** 0.6 * (1 - t ** 3.0)
            Lp = pmax * max(shape, 0.12) * rng.uniform(0.85, 1.1)
            for sgn in (-1, 1):
                phi = math.radians(rng.uniform(28, 42))
                dv = (B * (sgn * math.cos(phi)) + T * math.sin(phi) - Nn * 0.18).normalized()
                perp = dv.cross(Nn).normalized()
                w = Lp * 0.2
                tip = p + dv * Lp - Nn * (Lp * 0.18)
                mid = p + dv * (Lp * 0.38)
                vs = [bm.verts.new(p), bm.verts.new(mid + perp * w), bm.verts.new(tip),
                      bm.verts.new(mid - perp * w), bm.verts.new(mid + Nn * (w * 0.4))]
                b0, l0, t0, r0, m0 = vs
                bm.faces.new((b0, l0, m0)); bm.faces.new((l0, t0, m0))
                bm.faces.new((b0, m0, r0)); bm.faces.new((m0, t0, r0))
                verts_all += vs
    lf._tag(verts_all, "plant_leaf")
    lf.finish("fern.fronds", root, recalc=False)
    return root


def laptop_open(w=0.312, d=0.221, base_t=0.0155, lid_t=0.006, angle_deg=112):
    """Dark 14-inch laptop, lid open; screen shows a document (emissive)."""
    root = _root("laptop_open")
    b = MB()
    b.box2(-w / 2, w / 2, -d / 2, d / 2, 0.0015, base_t, "prop_laptop_alu")
    b.box2(-w / 2 + 0.006, w / 2 - 0.006, -d / 2 + 0.006, d / 2 - 0.006, 0.0, 0.002, "prop_laptop_alu")
    b.finish("laptop.base", root, bevel=0.004, bseg=3, angle=30)
    k = MB()
    kw = w - 0.06
    k.box2(-kw / 2, kw / 2, -0.005, d / 2 - 0.018, base_t - 0.0006, base_t + 0.0002, "plastic_black")
    cols, rows = 14, 6
    pitch = kw / cols
    for r in range(rows):
        for c in range(cols):
            x = -kw / 2 + pitch * (c + 0.5)
            y = d / 2 - 0.024 - r * (pitch * 0.92)
            k.box((pitch * 0.82, pitch * 0.78, 0.0012), (x, y, base_t + 0.0004), "plastic_black")
    k.box2(-0.065, 0.065, -d / 2 + 0.012, -0.012, base_t - 0.0002, base_t + 0.0001, "prop_laptop_alu")
    k.finish("laptop.keys", root, bevel=0.0004, bseg=1)
    lid = bpy.data.objects.new("laptop.hinge", None)
    lid.empty_display_size = 0.03
    _link(lid, root)
    lid.location = (0, d / 2 - 0.004, base_t)
    lid.rotation_euler = (-math.radians(angle_deg - 90), 0, 0)
    L = MB()
    L.box2(-w / 2, w / 2, 0.0, lid_t, 0.0, d - 0.004, "prop_laptop_alu")
    L.box2(-w / 2 + 0.003, w / 2 - 0.003, -0.0006, 0.0005, 0.003, d - 0.007, "plastic_black")
    L.finish("laptop.lid", lid, bevel=0.003, bseg=3, angle=30)
    s = MB()
    s.quad([(-w / 2 + 0.008, -0.0008, 0.010), (w / 2 - 0.008, -0.0008, 0.010), (w / 2 - 0.008, -0.0008, d - 0.012),
            (-w / 2 + 0.008, -0.0008, d - 0.012)], "prop_laptop_screen")
    s.finish("laptop.screen", lid, smooth=False, uv="fit_xz", recalc=False)
    return root


def table_tent_sign(text="Stay\nConnected", card_w=0.085, card_h=0.125):
    """Black acrylic block holder with a tan printed card."""
    root = _root("table_tent_sign")
    b = MB()
    b.box2(-card_w / 2 - 0.006, card_w / 2 + 0.006, -0.018, 0.018, 0.0, 0.018, "plastic_black")
    b.finish("sign.base", root, bevel=0.002, bseg=2)
    c = MB()
    c.box2(-card_w / 2, card_w / 2, -0.001, 0.001, 0.008, 0.008 + card_h, "prop_card_tan")
    c.finish("sign.card", root, bevel=0.0004, bseg=1)
    _font("sign.title", text, 0.012, root, (0, -0.0013, 0.008 + card_h * 0.80), "prop_ink_dark")
    _font("sign.small", "Wi-Fi Network\nThe Club SFO\n\nPassword\nclubsfo", 0.0045, root,
          (0, -0.0013, 0.008 + card_h * 0.42), "prop_ink_dark")
    return root


def rolling_suitcase(w=0.36, d=0.23, h=0.55, handle_ext=0.36):
    """Black hard-shell carry-on spinner with extended telescopic handle."""
    root = _root("rolling_suitcase")
    wz = 0.075
    s = MB()
    s.box2(-w / 2, w / 2, -d / 2, d / 2, wz, wz + h, "prop_suitcase_shell")
    s.finish("case.shell", root, bevel=0.045, bseg=6, angle=60)
    r = MB()
    # shell ribs (vertical) on front & back
    for y in (-d / 2 - 0.002, d / 2 + 0.002):
        for x in (-0.1, -0.035, 0.035, 0.1):
            r.box((0.014, 0.008, h - 0.12), (x, y * 0.985, wz + h / 2), "prop_suitcase_shell")
    r.finish("case.ribs", root, bevel=0.0035, bseg=3)
    z = MB()
    z.box2(-w / 2 - 0.002, w / 2 + 0.002, -0.012, 0.012, wz + 0.01, wz + h - 0.01, "prop_rubber_dark")
    # top carry handle
    z.box2(-0.07, 0.07, -0.016, 0.016, wz + h + 0.012, wz + h + 0.028, "plastic_black")
    for sx in (-1, 1):
        z.box2(sx * 0.07 - 0.012, sx * 0.07 + 0.012, -0.016, 0.016, wz + h - 0.004, wz + h + 0.028, "plastic_black")
    # handle housing + telescopic tubes + grip
    hy = d / 2 - 0.035
    z.box2(-0.13, 0.13, hy - 0.022, hy + 0.022, wz + h - 0.003, wz + h + 0.008, "plastic_black")
    z.box2(-0.11, 0.11, hy - 0.016, hy + 0.016, wz + h + 0.003 + handle_ext, wz + h + 0.03 + handle_ext,
           "plastic_black")
    z.finish("case.trim", root, bevel=0.004, bseg=2)
    t = MB()
    for sx in (-1, 1):
        t.box2(sx * 0.1 - 0.009, sx * 0.1 + 0.009, hy - 0.011, hy + 0.011, wz + h, wz + h + handle_ext + 0.005,
               "metal_black")
        t.box2(sx * 0.1 - 0.007, sx * 0.1 + 0.007, hy - 0.009, hy + 0.009, wz + h, wz + h + handle_ext * 0.55,
               "metal_chrome")
    t.finish("case.handle", root, bevel=0.002, bseg=2)
    wh = MB()
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * (w / 2 - 0.04), sy * (d / 2 - 0.04)
            wh.box2(cx - 0.025, cx + 0.025, cy - 0.022, cy + 0.022, wz - 0.012, wz + 0.006, "plastic_black")
            wh.box2(cx - 0.006, cx + 0.006, cy - 0.016, cy + 0.016, 0.03, wz - 0.01, "plastic_black")
            for k in (-1, 1):
                wh.cyl(0.026, 0.014, (cx + k * 0.0115, cy, 0.026), "prop_rubber_dark", axis="X", segs=24)
    wh.finish("case.wheels", root, bevel=0.003, bseg=2)
    return root


def _soft_body(mb, w, d, h, center, m, rng, front_bulge=0.0, dome=0.22, n=4.0, segs=32, rows=16, jitter=0.003,
               taper=0.0):
    """Soft bag-like body: stacked superellipse rings, domed top, flat bottom."""
    bm = mb.bm
    cx, cy, cz = center
    rings = []
    for i in range(rows + 1):
        tz = i / rows
        top = 1.0
        if tz > 1 - dome:
            q = (tz - (1 - dome)) / dome
            top = math.sqrt(max(0.0, 1 - q * q)) * 0.9 + 0.1 * (1 - q)
        if tz < 0.05:
            top *= 0.93 + 1.4 * tz
        a = w / 2 * (0.94 + 0.06 * math.sin(math.pi * tz)) * (1 - taper * tz) * top
        bb = d / 2 * (0.86 + 0.14 * math.sin(math.pi * tz)) * top
        ring = []
        for k in range(segs):
            t = TAU * k / segs
            c, sn = math.cos(t), math.sin(t)
            x = a * math.copysign(abs(c) ** (2 / n), c)
            y = bb * math.copysign(abs(sn) ** (2 / n), sn)
            if y < 0:
                y -= front_bulge * math.sin(math.pi * min(1, tz / 0.95)) * (1 - (x / max(a, 1e-4)) ** 2)
            j = rng.uniform(-jitter, jitter) if 0 < i < rows else 0
            ring.append(bm.verts.new((cx + x * (1 + j), cy + y * (1 + j), cz + h * tz)))
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(segs):
            k1 = (k + 1) % segs
            bm.faces.new((r0[k], r0[k1], r1[k1], r1[k]))
    c0 = bm.verts.new((cx, cy, cz))
    c1 = bm.verts.new((cx, cy, cz + h + 0.004))
    for k in range(segs):
        k1 = (k + 1) % segs
        bm.faces.new((rings[0][k1], rings[0][k], c0))
        bm.faces.new((rings[-1][k], rings[-1][k1], c1))
    return mb._tag([v for r in rings for v in r] + [c0, c1], m)


def backpack(w=0.30, d=0.17, h=0.44, seed=5, lean_deg=8.0):
    """Black nylon laptop backpack, standing, slightly slumped back. Straps on the +Y (back) side."""
    root = _root("backpack")
    rng = random.Random(seed)
    piv = bpy.data.objects.new("backpack.pivot", None)
    piv.empty_display_size = 0.05
    _link(piv, root)
    piv.rotation_euler = (math.radians(lean_deg), 0, 0)
    piv.location = (0, d * 0.35, 0)
    yo = -d * 0.35
    b = MB()
    _soft_body(b, w, d, h, (0, yo, 0), "fabric_black", rng, front_bulge=0.02, taper=0.08)
    b.finish("backpack.body", piv, subsurf=1, recalc=True)
    p = MB()
    _soft_body(p, w * 0.78, 0.07, h * 0.45, (0, yo - d / 2 + 0.012, 0.025), "fabric_black", rng, front_bulge=0.012,
               dome=0.3, jitter=0.002)
    p.finish("backpack.pocket", piv, subsurf=1, recalc=True)
    s = MB()
    for sx in (-1, 1):
        pts = catmull([Vector((sx * 0.06, yo + d / 2 - 0.01, h * 0.9)), Vector((sx * 0.075, yo + d / 2 + 0.035, h * 0.7)),
                       Vector((sx * 0.095, yo + d / 2 + 0.045, h * 0.4)), Vector((sx * 0.115, yo + d / 2 + 0.02, h * 0.12)),
                       Vector((sx * 0.12, yo + d / 2 - 0.01, h * 0.05))], seg=8)
        s.sweep(pts, _rrect(0.062, 0.014, 0.0065), "fabric_black", side=(1, 0, 0))
    hp = catmull([Vector((-0.035, yo + 0.01, h - 0.012)), Vector((-0.02, yo + 0.012, h + 0.03)),
                  Vector((0.02, yo + 0.012, h + 0.03)), Vector((0.035, yo + 0.01, h - 0.012))], seg=6)
    s.sweep(hp, _rrect(0.022, 0.006, 0.0025), "fabric_black", side=(0, 1, 0))
    s.finish("backpack.straps", piv, bevel=0.002, bseg=2)
    z = MB()
    # zipper pulls
    for sx in (-1, 1):
        z.box((0.008, 0.004, 0.03), (sx * 0.05, yo - d / 2 - 0.083, h * 0.41), "metal_chrome")
    z.finish("backpack.zips", piv, bevel=0.0015, bseg=2)
    return root


# ----------------------------------------------------------------------------------------------------------
# registry
# ----------------------------------------------------------------------------------------------------------

BUILDERS = {
    "desk_workstation": desk_workstation,
    "office_chair_sling": office_chair_sling,
    "credenza_counter": credenza_counter,
    "floating_shelf": floating_shelf,
    "potted_fern": potted_fern,
    "vase_ceramic": vase_ceramic,
    "stacked_stones_decor": stacked_stones_decor,
    "book_stack": book_stack,
    "small_framed_art": small_framed_art,
    "framed_print": framed_print,
    "laptop_open": laptop_open,
    "water_glass": water_glass,
    "glass_votive_smoke": glass_votive_smoke,
    "decor_bowl_amber": decor_bowl_amber,
    "outlet_plate": outlet_plate,
    "data_plate": data_plate,
    "table_tent_sign": table_tent_sign,
    "rolling_suitcase": rolling_suitcase,
    "backpack": backpack,
    "recessed_downlight": recessed_downlight,
    "smoke_detector": smoke_detector,
    "ceiling_diffuser_square": ceiling_diffuser_square,
    "ceiling_speaker_round": ceiling_speaker_round,
    "thermostat": thermostat,
}
NAMES = list(BUILDERS)

MOUNT = {n: "floor" for n in NAMES}
MOUNT.update({n: "tabletop" for n in ("potted_fern", "vase_ceramic", "stacked_stones_decor", "book_stack",
                                      "small_framed_art", "laptop_open", "water_glass", "glass_votive_smoke",
                                      "decor_bowl_amber", "table_tent_sign")})
MOUNT.update({n: "wall" for n in ("floating_shelf", "framed_print", "outlet_plate", "data_plate", "thermostat")})
MOUNT.update({n: "ceiling" for n in ("recessed_downlight", "smoke_detector", "ceiling_diffuser_square",
                                     "ceiling_speaker_round")})

INFO = {
    "desk_workstation": ("Walnut work desk, thick top, panel legs, modesty panel, flush black power grommet",
                         ["furniture", "desk", "walnut", "office"]),
    "office_chair_sling": ("Aluminium-group style management chair: black leather sling, chrome rails/arms, 5-star base",
                           ["furniture", "chair", "office", "chrome", "leather"]),
    "credenza_counter": ("Oak credenza/kitchenette counter with quartz top, open shelf bay, door, waste flap, black toe kick",
                         ["furniture", "cabinet", "counter", "oak", "quartz"]),
    "floating_shelf": ("Black powder-coated floating wall shelf 1.35 x 0.25 x 0.04", ["shelf", "wall", "metal"]),
    "potted_fern": ("Boston fern with arching fronds in a white ceramic pedestal vase", ["plant", "fern", "decor"]),
    "vase_ceramic": ("Matte white ceramic vase (styles: pedestal, bulb, bud, bowl, cylinder)", ["decor", "vase", "ceramic"]),
    "stacked_stones_decor": ("Small white stacked-pebble sculpture", ["decor", "sculpture", "ceramic"]),
    "book_stack": ("Stack of cream hardback books", ["decor", "books"]),
    "small_framed_art": ("Small black-framed bay-map art leaning on a shelf", ["decor", "art", "frame"]),
    "framed_print": ("0.75 m square black-framed print with white mat and tree-ring artwork", ["art", "frame", "wall"]),
    "laptop_open": ("Dark 14-inch laptop, open, document on screen", ["prop", "laptop", "electronics"]),
    "water_glass": ("Clear tumbler with water", ["prop", "glass", "tableware"]),
    "glass_votive_smoke": ("Smoked glass votive/tumbler", ["decor", "glass"]),
    "decor_bowl_amber": ("Shallow amber glass decorative bowl", ["decor", "glass", "bowl"]),
    "outlet_plate": ("US duplex receptacle on white decorator plate", ["electrical", "wall", "outlet"]),
    "data_plate": ("White data plate with two blue keystone jacks", ["electrical", "wall", "data"]),
    "table_tent_sign": ("Black acrylic holder with tan 'Stay Connected' card", ["prop", "sign", "signage"]),
    "rolling_suitcase": ("Black hard-shell carry-on spinner, handle extended", ["prop", "luggage", "travel"]),
    "backpack": ("Black nylon backpack", ["prop", "bag", "travel"]),
    "recessed_downlight": ("Round recessed LED downlight with warm spot light", ["lighting", "ceiling", "fixture"]),
    "smoke_detector": ("Ceiling smoke detector", ["ceiling", "fixture", "safety"]),
    "ceiling_diffuser_square": ("2x2 ft square louvered HVAC supply diffuser", ["ceiling", "hvac", "fixture"]),
    "ceiling_speaker_round": ("Round flush ceiling speaker grille", ["ceiling", "audio", "fixture"]),
    "thermostat": ("Small white wall thermostat with display", ["wall", "fixture", "hvac"]),
}

# ----------------------------------------------------------------------------------------------------------
# public API
# ----------------------------------------------------------------------------------------------------------


def _alive(ob):
    try:
        return ob is not None and ob.name in bpy.data.objects and bpy.data.objects[ob.name] == ob
    except ReferenceError:
        return False


def _copy_tree(ob, parent, coll):
    n = ob.copy()
    coll.objects.link(n)
    if parent is not None:
        n.parent = parent
        n.matrix_parent_inverse = ob.matrix_parent_inverse.copy()
    for c in ob.children:
        _copy_tree(c, n, coll)
    return n


def _key(name, params):
    return name, tuple(sorted((k, repr(v)) for k, v in params.items()))


def build(name, collection=None, location=None, rotation_z=0.0, cache=True, **params):
    """Create asset `name` (see NAMES) and return its root object.  Extra kwargs are asset parameters.
    collection: bpy collection to link into (default: context collection)."""
    global _TARGET
    if name not in BUILDERS:
        raise KeyError(f"unknown asset {name!r}; available: {NAMES}")
    coll = collection or bpy.context.collection
    key = _key(name, params)
    proto = _CACHE.get(key) if cache else None
    if proto is not None and _alive(proto):
        root = _copy_tree(proto, None, coll)
        root.location = (0, 0, 0)
        root.rotation_euler = (0, 0, 0)
        root.scale = (1, 1, 1)
    else:
        _TARGET = coll
        try:
            root = BUILDERS[name](**params)
        finally:
            _TARGET = None
        root["asset_name"] = name
        root["mount"] = MOUNT[name]
        if cache:
            _CACHE[key] = root
    if location is not None:
        root.location = location
    root.rotation_euler = (0, 0, rotation_z)
    return root


def build_all(spacing=1.6, collection=None):
    out = []
    for i, n in enumerate(NAMES):
        out.append(build(n, collection=collection, location=((i % 6) * spacing, (i // 6) * spacing, 0)))
    return out
