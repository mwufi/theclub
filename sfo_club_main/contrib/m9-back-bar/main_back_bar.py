"""main_back_bar.py - M9: the back bar of the SFO Club main room (IMG_4989, 4991, 4992, 4988).

What it builds (all real geometry, real-world metres)
-----------------------------------------------------
A bay-by-bay back bar standing against a wall:
* base cabinets: banded oak doors with 3 mm reveals and black bar pulls, glass-door under-counter fridges
  (stainless frame, lit interior, rows of long-neck bottles), recessed black toe kick
* honed black granite back counter (eased nose) with a ribbed rubber bar mat
* a black steel frame (50 mm square uprights at every bay line, header fascia) carrying 40 mm oak shelves
  with a recessed LED channel in the front underside of every shelf and of the header (2700 K glow)
* antiqued green mirror backsplash panels (silvered mirror with foxing, smoky green-bronze tint, dark verde
  stone veining where the silver has gone) behind the shelves, black panels behind the TVs
* glazed dark-green vertical stack-bond tile walls at both ends (bevelled pillow-edge tiles, per-tile glaze
  tone, lippage, grout), a matte black pilaster at the kitchen end
* bottles: lathed thick-walled glass (punts, lips, shoulders, square-shouldered whisky via superellipse
  sections), a separate liquid volume with real absorption (whisky, gin, wine, amaro, liqueur, beer),
  ORIGINAL invented labels from a baked atlas (tools/make_textures.py), foil capsules / screw caps / corks /
  chrome pourers
* books: boards + page block + rounded spine with invented titles (baked spine atlas), upright runs, leaning
  ends and flat stacks
* glassware: wine glasses hanging upside down in a black steel stemware rack, rocks glasses on the shelves
* wall-mounted beer tap manifold with six faucets and original handles over a grated drip tray
* wine-dispenser cabinets (stainless + glass door, four bottles on pour heads, a lit control strip)
* two wall TVs with generic, invented sports graphics; a POS tablet with an order screen and a receipt printer;
  glass jars of olives and of cocktail cherries in brine / syrup

Frame: y = 0 is the wall face and the shelving faces +y (toward the bartender / guests); z up from the finished
floor. x runs along the run from the KITCHEN end (x = 0: optional right tile, black pilaster) to the WINDOW end
(green tile wall at x = length). Seen from the bar, as in IMG_4989, the window end is on the left. To place it,
put `location` at the kitchen-end corner on the wall line and set rotation_z so local +y points into the room.

Main entry point
----------------
    import main_back_bar as BB
    root = BB.back_bar(location=(x, y, 0), rotation_z=0.0, collection=None, seed=9,
                       tex_dir="/mnt/project-files/sfo_club_main/contrib/m9-back-bar/tex")
Parameters (all optional): bays (list of bay dicts, see DEFAULT_BAYS), counter_h, counter_d, shelf_d,
header_z, left_tile_w, right_tile_w, pilaster_w, tile_color, led_kelvin, led_strength, tv_strength.

Other public builders (each (location, rotation_z, collection, seed, **params) -> root object):
    tile_wall, bottle, wine_glass, rocks_glass, book_run, tap_manifold, wine_dispenser, tv, pos_terminal,
    garnish_jar
"""
import json
import math
import os
import random

import bpy
import bmesh
from mathutils import Matrix, Vector

import materials as M

try:
    import woodcraft as WC
except Exception:  # pragma: no cover - woodcraft optional
    WC = None

TAU = 2.0 * math.pi
HERE = os.path.dirname(os.path.abspath(__file__))
TEX_DIR = os.environ.get("M9_TEX_DIR", os.path.join(HERE, "tex"))


# ==========================================================================================================
# mesh accumulator
# ==========================================================================================================
class Acc:
    """Accumulates bmesh parts into one mesh: materials by name, per-loop UVs, per-face attributes."""

    def __init__(self):
        self.v, self.f, self.fm, self.uv = [], [], [], []
        self.fa = {}
        self.mats = []

    def mi(self, name):
        mt = mat(name)
        if mt not in self.mats:
            self.mats.append(mt)
        return self.mats.index(mt)

    def add(self, bm, material, matrix=None, fattr=None, mat_fn=None):
        """material: name; mat_fn(face) -> name or None overrides per face. fattr: {name: value}"""
        uvl = bm.loops.layers.uv.active
        bm.verts.index_update()
        base = len(self.v)
        for vv in bm.verts:
            self.v.append(tuple(matrix @ vv.co) if matrix is not None else tuple(vv.co))
        flip = matrix is not None and matrix.determinant() < 0
        m0 = self.mi(material)
        nf0 = len(self.f)
        for fc in bm.faces:
            loops = list(fc.loops)
            if flip:
                loops = loops[::-1]
            self.f.append([base + l.vert.index for l in loops])
            mm = m0
            if mat_fn is not None:
                nm = mat_fn(fc)
                if nm:
                    mm = self.mi(nm)
            self.fm.append(mm)
            for l in loops:
                self.uv.append(tuple(l[uvl].uv) if uvl is not None else (0.0, 0.0))
        nf = len(self.f) - nf0
        fattr = fattr or {}
        for k in set(self.fa) | set(fattr):
            if k not in self.fa:
                dflt = (0.0, 0.0, 0.0, 1.0) if isinstance(fattr[k], (tuple, list)) else 0.0
                self.fa[k] = [dflt] * nf0
            val = fattr.get(k)
            if val is None:
                val = (0.0, 0.0, 0.0, 1.0) if isinstance(self.fa[k][0] if self.fa[k] else 0.0, tuple) else 0.0
            self.fa[k].extend([tuple(val) if isinstance(val, (tuple, list)) else val] * nf)

    def finish(self, name, collection, parent=None, smooth=30.0, data_only=False):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        for mt in self.mats:
            me.materials.append(mt)
        if self.f:
            me.polygons.foreach_set("material_index", self.fm)
            uvl = me.uv_layers.new(name="UVMap")
            flat = [c for p in self.uv for c in p]
            uvl.data.foreach_set("uv", flat)
            for k, vals in self.fa.items():
                if vals and isinstance(vals[0], tuple):
                    a = me.attributes.new(k, "FLOAT_COLOR", "FACE")
                    a.data.foreach_set("color", [c for p in vals for c in p])
                else:
                    a = me.attributes.new(k, "FLOAT", "FACE")
                    a.data.foreach_set("value", vals)
        me.validate(clean_customdata=False)
        me.update()
        if smooth:
            me.shade_smooth()
            try:
                me.set_sharp_from_angle(angle=math.radians(smooth))
            except Exception:
                pass
        if data_only:
            return me
        ob = bpy.data.objects.new(name, me)
        collection.objects.link(ob)
        if parent is not None:
            ob.parent = parent
        return ob


# ==========================================================================================================
# bmesh primitives
# ==========================================================================================================
def box(x0, x1, y0, y1, z0, z1, bevel=0.0, seg=2):
    bm = bmesh.new()
    mx = Matrix.LocRotScale(Vector(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)), None,
                            Vector((x1 - x0, y1 - y0, z1 - z0)))
    bmesh.ops.create_cube(bm, size=1.0, matrix=mx)
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, offset_type="OFFSET", segments=seg, profile=0.5,
                        affect="EDGES", clamp_overlap=True)
    bm.loops.layers.uv.new()
    return bm


def cyl(r, z0, z1, seg=24, r2=None, axis="z", center=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r,
                          radius2=r if r2 is None else r2, depth=z1 - z0,
                          matrix=Matrix.Translation((0, 0, (z0 + z1) / 2)))
    if axis != "z":
        R = Matrix.Rotation(math.pi / 2, 4, "Y" if axis == "x" else "X")
        bmesh.ops.transform(bm, matrix=R, verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector(center), verts=bm.verts)
    bm.loops.layers.uv.new()
    return bm


def sphere(r, seg=12, rings=8, scale=(1, 1, 1), center=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r,
                              matrix=Matrix.LocRotScale(Vector(center), None, Vector(scale)))
    bm.loops.layers.uv.new()
    return bm


def tube(pts, r, seg=10, cap=True):
    """Swept circle along a polyline (parallel-transport frames)."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new()
    P = [Vector(p) for p in pts]
    n = len(P)
    T = []
    for i in range(n):
        a = P[max(i - 1, 0)]
        b = P[min(i + 1, n - 1)]
        T.append((b - a).normalized())
    up = Vector((0, 0, 1)) if abs(T[0].z) < 0.9 else Vector((1, 0, 0))
    Nn = T[0].cross(up).normalized()
    rings = []
    for i in range(n):
        if i > 0:
            Nn = (Nn - T[i] * Nn.dot(T[i])).normalized()
        B = T[i].cross(Nn)
        rings.append([bm.verts.new(P[i] + r * (math.cos(k * TAU / seg) * Nn + math.sin(k * TAU / seg) * B))
                      for k in range(seg)])
    for i in range(n - 1):
        for k in range(seg):
            k2 = (k + 1) % seg
            bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
    if cap:
        bm.faces.new(rings[0][::-1])
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def _sq(t, p):
    if p == 2.0:
        return 1.0
    c, s = abs(math.cos(t)), abs(math.sin(t))
    return 1.0 / ((c ** p + s ** p) ** (1.0 / p))


def lathe(prof, seg=32, sq=2.0, a0=0.0, a1=TAU, rot=0.0):
    """Revolve profile [(r, z), ...] about z. r == 0 ends collapse to poles. sq > 2 gives a superellipse
    (rounded-square) section. UV: u = angle fraction, v = profile arc-length fraction."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new()
    full = abs((a1 - a0) - TAU) < 1e-6
    nA = seg if full else seg + 1
    th = [a0 + (a1 - a0) * j / seg for j in range(nA)]
    L = [0.0]
    for i in range(1, len(prof)):
        L.append(L[-1] + math.hypot(prof[i][0] - prof[i - 1][0], prof[i][1] - prof[i - 1][1]))
    Lt = L[-1] or 1.0
    rings = []
    for (r, z) in prof:
        if r < 1e-7:
            rings.append([bm.verts.new((0.0, 0.0, z))])
        else:
            rings.append([bm.verts.new((r * _sq(t, sq) * math.cos(t + rot), r * _sq(t, sq) * math.sin(t + rot), z))
                          for t in th])
    for i in range(len(prof) - 1):
        A, B = rings[i], rings[i + 1]
        if len(A) == 1 and len(B) == 1:
            continue
        for j in range(seg):
            j2 = (j + 1) % nA if full else j + 1
            u0, u1 = j / seg, (j + 1) / seg
            v0, v1 = L[i] / Lt, L[i + 1] / Lt
            if len(A) == 1:
                vs, uvs = (A[0], B[j2], B[j]), ((u0, v0), (u1, v1), (u0, v1))
            elif len(B) == 1:
                vs, uvs = (A[j], A[j2], B[0]), ((u0, v0), (u1, v0), (u0, v1))
            else:
                vs, uvs = (A[j], A[j2], B[j2], B[j]), ((u0, v0), (u1, v0), (u1, v1), (u0, v1))
            try:
                fc = bm.faces.new(vs)
            except ValueError:
                continue
            for l, uv in zip(fc.loops, uvs):
                l[uvl].uv = uv
    return bm


def smooth_profile(ctrl, n=6):
    """Catmull-Rom through control points (r, z); keeps the endpoints."""
    if len(ctrl) < 3:
        return list(ctrl)
    P = [ctrl[0]] + list(ctrl) + [ctrl[-1]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[c]) + (-p0[c] + p2[c]) * t + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * t2
                                    + (-p0[c] + 3 * p1[c] - 3 * p2[c] + p3[c]) * t3) for c in (0, 1)))
    out.append(ctrl[-1])
    return out


def _interp_r(prof, z):
    """radius of a z-monotonic profile at height z"""
    if z <= prof[0][1]:
        return prof[0][0]
    for i in range(1, len(prof)):
        if prof[i][1] >= z:
            (r0, z0), (r1, z1) = prof[i - 1], prof[i]
            t = 0.0 if z1 == z0 else (z - z0) / (z1 - z0)
            return r0 + (r1 - r0) * t
    return prof[-1][0]


def _xf(loc=(0, 0, 0), rz=0.0, rx=0.0, s=1.0):
    return Matrix.LocRotScale(Vector(loc), Matrix.Rotation(rz, 3, "Z") @ Matrix.Rotation(rx, 3, "X"),
                              Vector((s, s, s)))


def _empty(name, collection, parent=None, loc=(0, 0, 0), rz=0.0):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.2
    e.location = loc
    e.rotation_euler = (0, 0, rz)
    collection.objects.link(e)
    if parent is not None:
        e.parent = parent
    return e


def _coll(collection):
    return collection if collection is not None else bpy.context.scene.collection


# ==========================================================================================================
# materials (bb_*)
# ==========================================================================================================
def _lin(h):
    return M.srgb(h)


def _img(name):
    path = os.path.join(TEX_DIR, name)
    im = bpy.data.images.get(name)
    if im is None:
        im = bpy.data.images.load(path, check_existing=True)
    return im


def _imgtex(t, name, vec=None, interp="Cubic", colorspace="sRGB"):
    nd = t.node("ShaderNodeTexImage")
    nd.image = _img(name)
    nd.interpolation = interp
    try:
        nd.image.colorspace_settings.name = colorspace
    except Exception:
        pass
    if vec is not None:
        t.link(vec, nd.inputs["Vector"])
    return nd


def _attr(t, name, kind="GEOMETRY"):
    nd = t.node("ShaderNodeAttribute", attribute_name=name, attribute_type=kind)
    return nd


GLASS_TINTS = {"flint": "f4f7f4", "green": "4f7a3e", "dkgreen": "2a4a22", "amber": "8a4b16", "blue": "4f7fb8",
               "frost": "eef2f2", "smoke": "8a8f8c"}
LIQUIDS = {  # colour (linear-ish absorption colour), density per metre
    "clear": ("fbfdfc", 0.5), "whisky": ("d98a2c", 26.0), "bourbon": ("c86a1c", 30.0), "rum": ("a85410", 40.0),
    "gin": ("f2f6f0", 0.6), "amaro": ("5a2a10", 60.0), "green": ("7aa02a", 30.0), "cherry": ("8a0f18", 90.0),
    "red_wine": ("5a0a14", 260.0), "white_wine": ("efe2a0", 8.0), "rose": ("f0a0a0", 10.0),
    "beer": ("c88a20", 40.0), "brine": ("e6e8c0", 3.0), "syrup": ("7a0a12", 160.0), "vermouth": ("e8c878", 6.0),
    "aperitivo": ("e8401a", 45.0),
}


def _m_glass(name, tint, rough=0.0, frost=False):
    m, t, b, out = M._new_material(name)
    M.P(b, Base_Color=_lin(tint), Metallic=0.0, Roughness=rough, IOR=1.52, Transmission_Weight=1.0,
        Specular_IOR_Level=0.5)
    if frost:
        tc = t.texco()
        n, _ = t.noise(tc.outputs["Object"], scale=900.0, detail=2.0)
        M.P(b, Roughness=t.add(0.32, t.mul(n, 0.08)))
    # very faint surface smear on the glass so highlights break up
    tc = t.texco()
    sm, _ = t.noise(tc.outputs["Object"], scale=60.0, detail=4.0, rough=0.6)
    M.P(b, Coat_Weight=0.0, Normal=t.bump(t.mul(sm, 0.00002)))
    m.diffuse_color = (*_lin(tint)[:3], 0.3)
    return m


def _m_liquid(name, col, dens):
    m, t, b, out = M._new_material(name)
    M.P(b, Base_Color=(1, 1, 1, 1), Roughness=0.0, IOR=1.36, Transmission_Weight=1.0)
    va = t.node("ShaderNodeVolumeAbsorption")
    va.inputs["Color"].default_value = _lin(col)
    va.inputs["Density"].default_value = dens
    t.link(va.outputs[0], out.inputs["Volume"])
    m.diffuse_color = _lin(col)
    return m


def _m_label(name):
    """Paper label from the atlas (UV), with paper tooth, slight gloss variation and a varnish on some."""
    m, t, b, out = M._new_material(name)
    tc = t.texco()
    tx = _imgtex(t, "labels_atlas.png", tc.outputs["UV"])
    n, _ = t.noise(tc.outputs["Object"], scale=1800.0, detail=2.0)
    M.P(b, Base_Color=tx.outputs["Color"], Roughness=t.add(0.42, t.mul(n, 0.1)), Coat_Weight=0.15,
        Coat_Roughness=0.25, Normal=t.bump(t.mul(n, 0.00002)))
    return m


def _m_plain(name, col, rough=0.5, metal=0.0, coat=0.0, aniso=0.0):
    m, t, b, out = M._new_material(name)
    M.P(b, Base_Color=_lin(col), Roughness=rough, Metallic=metal, Coat_Weight=coat, Coat_Roughness=0.2)
    if aniso:
        M.P(b, Anisotropic=aniso)
    m.diffuse_color = _lin(col)
    return m


def _m_stainless(name):
    m, t, b, out = M._new_material(name)
    tc = t.texco()
    p = tc.outputs["Object"]
    sx, sy, sz = t.sep(p)
    br, _ = t.noise(t.comb(t.mul(sx, 3.0), t.mul(sy, 900.0), t.mul(sz, 900.0)), scale=4.0, detail=6.0, rough=0.7)
    M.P(b, Base_Color=_lin("c9ccce"), Metallic=1.0, Roughness=t.add(0.22, t.mul(br, 0.12)), Anisotropic=0.55,
        Normal=t.bump(t.mul(br, 0.00001)))
    m.diffuse_color = _lin("c0c3c6")
    return m


def _m_granite(name):
    """Honed absolute-black granite: fine feldspar glints, faint wipe marks."""
    m, t, b, out = M._new_material(name)
    p = t.texco().outputs["Object"]
    vor = t.voronoi(p, scale=900.0)
    g = t.smooth(vor.outputs["Distance"], 0.0, 0.18)
    sp = t.sub(1.0, g)
    base = t.mixc(t.mul(sp, 0.35), _lin("0d0d0e"), _lin("3a3a3c"))
    wipe, _ = t.noise(p, scale=3.0, detail=3.0, rough=0.5, dist=2.0)
    M.P(b, Base_Color=base, Roughness=t.add(0.20, t.mul(wipe, 0.14)), Specular_IOR_Level=0.5,
        Coat_Weight=0.25, Coat_Roughness=t.add(0.08, t.mul(wipe, 0.12)))
    m.diffuse_color = _lin("111112")
    return m


def _m_tile(name, col="2f4c43"):
    """Glazed ceramic: per-tile tone (face attr bb_rand), glaze pooling/thinning at the pillowed edges
    (pointiness), orange-peel micro bump, high gloss with a crackle-free clear glaze."""
    m, t, b, out = M._new_material(name)
    r = _attr(t, "bb_rand").outputs["Fac"]
    base = _lin(col)
    dark = tuple(c * 0.62 for c in base[:3]) + (1,)
    lite = tuple(min(1, c * 1.45) for c in base[:3]) + (1,)
    tone = t.ramp(r, [(0.0, dark), (0.5, base), (1.0, lite)])
    geo = t.node("ShaderNodeNewGeometry")
    edge = t.smooth(geo.outputs["Pointiness"], 0.5, 0.62)
    col_e = t.mixc(t.mul(edge, 0.45), tone, _lin("a8b4a8"))
    p = t.texco().outputs["Object"]
    cloud, _ = t.noise(p, scale=18.0, detail=4.0, rough=0.6)
    col2 = t.mixc(t.mul(t.sub(cloud, 0.5), 0.5), col_e, _lin("0c1a14"))
    peel, _ = t.noise(p, scale=420.0, detail=2.0)
    M.P(b, Base_Color=col2, Roughness=t.add(0.06, t.mul(r, 0.06)), Specular_IOR_Level=0.55,
        Coat_Weight=0.6, Coat_Roughness=0.04, Coat_Normal=t.bump(t.mul(peel, 0.00003)))
    m.diffuse_color = base
    return m


def _m_grout(name):
    m, t, b, out = M._new_material(name)
    p = t.texco().outputs["Object"]
    n, _ = t.noise(p, scale=2500.0, detail=2.0)
    M.P(b, Base_Color=t.mixc(n, _lin("4a4f4b"), _lin("6a6e69")), Roughness=0.92,
        Normal=t.bump(t.mul(n, 0.0002)))
    m.diffuse_color = _lin("595d59")
    return m


def _m_antique_mirror(name):
    """Antiqued mirror over verde: silvered glass with smoky green-bronze tint and foxing; where the silver has
    lifted the dark green stone/paint behind shows with pale veins and gold flecks."""
    m, t, b, out = M._new_material(name)
    p = t.texco().outputs["Object"]
    fox, _ = t.noise(p, scale=3.2, detail=9.0, rough=0.62, dist=0.6)
    spots = t.voronoi(p, scale=22.0)
    sp = t.sub(1.0, t.smooth(spots.outputs["Distance"], 0.05, 0.28))
    lift = t.clamp01(t.add(t.smooth(fox, 0.52, 0.66), t.mul(sp, t.smooth(fox, 0.40, 0.55))))
    # verde veins
    wv = t.node("ShaderNodeTexWave", wave_type="BANDS", wave_profile="SIN")
    t.link(p, wv.inputs["Vector"])
    wv.inputs["Scale"].default_value = 2.2
    wv.inputs["Distortion"].default_value = 9.0
    wv.inputs["Detail"].default_value = 6.0
    vein = t.smooth(wv.outputs["Fac"], 0.92, 0.99)
    stone = t.mixc(vein, _lin("0f2219"), _lin("8f9a78"))
    stone = t.mixc(t.mul(sp, 0.35), stone, _lin("6e5a2a"))
    mirror = t.mixc(t.mul(fox, 0.8), _lin("4a5840"), _lin("1f2b1e"))
    col = t.mixc(lift, mirror, stone)
    M.P(b, Base_Color=col, Metallic=t.sub(1.0, lift), Roughness=t.add(0.035, t.mul(lift, 0.22)),
        Coat_Weight=1.0, Coat_Roughness=0.02, Coat_Tint=_lin("d6e4cc"))
    m.diffuse_color = _lin("2a3a2c")
    return m


def _m_led(name, kelvin=2700.0, strength=40.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    e = nt.nodes.new("ShaderNodeEmission")
    bb = nt.nodes.new("ShaderNodeBlackbody")
    bb.inputs[0].default_value = kelvin
    nt.links.new(bb.outputs[0], e.inputs["Color"])
    e.inputs["Strength"].default_value = strength
    nt.links.new(e.outputs[0], o.inputs["Surface"])
    m.diffuse_color = (1, 0.8, 0.55, 1)
    return m


def _m_screen(name, image, strength=3.0):
    """TV / tablet: emissive image under a glossy anti-glare cover glass."""
    m, t, b, out = M._new_material(name)
    tc = t.texco()
    tx = _imgtex(t, image, tc.outputs["UV"], interp="Linear")
    M.P(b, Base_Color=_lin("050506"), Roughness=0.12, Specular_IOR_Level=0.5, Coat_Weight=1.0, Coat_Roughness=0.06,
        Emission_Color=tx.outputs["Color"], Emission_Strength=strength)
    m.diffuse_color = (0.1, 0.2, 0.5, 1)
    return m


def _m_spine(name):
    m, t, b, out = M._new_material(name)
    tc = t.texco()
    tx = _imgtex(t, "spines_atlas.png", tc.outputs["UV"])
    n, _ = t.noise(tc.outputs["Object"], scale=2200.0, detail=2.0)
    col = tx.outputs["Color"]
    # foil: bright, saturated-gold pixels get metallic sheen
    sepc = t.node("ShaderNodeSeparateColor", mode="HSV")
    t.link(col, sepc.inputs[0])
    foil = t.mul(t.smooth(sepc.outputs[1], 0.35, 0.6), t.smooth(sepc.outputs[2], 0.35, 0.6))
    M.P(b, Base_Color=col, Roughness=t.sub(t.add(0.6, t.mul(n, 0.1)), t.mul(foil, 0.3)),
        Metallic=t.mul(foil, 0.6), Normal=t.bump(t.mul(n, 0.00003)))
    return m


def _m_cover(name):
    m, t, b, out = M._new_material(name)
    c = _attr(t, "bb_col").outputs["Color"]
    p = t.texco().outputs["Object"]
    n, _ = t.noise(p, scale=2200.0, detail=2.0)
    blot, _ = t.noise(p, scale=30.0, detail=2.0)
    col = t.mixc(t.mul(blot, 0.15), c, _lin("1a1612"))
    M.P(b, Base_Color=col, Roughness=0.62, Normal=t.bump(t.mul(n, 0.00003)))
    return m


def _m_pages(name):
    m, t, b, out = M._new_material(name)
    p = t.texco().outputs["Object"]
    sx, sy, sz = t.sep(p)
    # page lines run along the book height; across the thickness -> use object x (books are built with x = thickness)
    wv = t.node("ShaderNodeTexWave", wave_type="BANDS", bands_direction="X")
    t.link(p, wv.inputs["Vector"])
    wv.inputs["Scale"].default_value = 1500.0
    wv.inputs["Distortion"].default_value = 2.0
    col = t.ramp(wv.outputs["Fac"], [(0.1, _lin("b3aa98")), (0.6, _lin("e7e0cf"))])
    M.P(b, Base_Color=col, Roughness=0.85)
    m.diffuse_color = _lin("ddd6c4")
    return m


def _m_rubber(name):
    m, t, b, out = M._new_material(name)
    p = t.texco().outputs["Object"]
    n, _ = t.noise(p, scale=700.0, detail=3.0)
    M.P(b, Base_Color=_lin("141414"), Roughness=t.add(0.55, t.mul(n, 0.15)), Normal=t.bump(t.mul(n, 0.00005)))
    return m


def _m_olive(name):
    m, t, b, out = M._new_material(name)
    p = t.texco().outputs["Object"]
    n, _ = t.noise(p, scale=300.0, detail=3.0)
    M.P(b, Base_Color=t.mixc(n, _lin("5b6a1c"), _lin("7d8a2a")), Roughness=0.25, Subsurface_Weight=0.3,
        Subsurface_Radius=(0.004, 0.006, 0.002), Coat_Weight=0.5, Coat_Roughness=0.1)
    return m


def _m_cherry(name):
    m, t, b, out = M._new_material(name)
    M.P(b, Base_Color=_lin("4a040b"), Roughness=0.12, Subsurface_Weight=0.4, Subsurface_Radius=(0.006, 0.001, 0.001),
        Coat_Weight=1.0, Coat_Roughness=0.03)
    return m


def _m_fridge_glow(name):
    return _m_led(name, 4800.0, 6.0)


_MAT = {
    "bb_glass_flint": lambda n: _m_glass(n, GLASS_TINTS["flint"]),
    "bb_glass_green": lambda n: _m_glass(n, GLASS_TINTS["green"]),
    "bb_glass_dkgreen": lambda n: _m_glass(n, GLASS_TINTS["dkgreen"]),
    "bb_glass_amber": lambda n: _m_glass(n, GLASS_TINTS["amber"]),
    "bb_glass_blue": lambda n: _m_glass(n, GLASS_TINTS["blue"]),
    "bb_glass_smoke": lambda n: _m_glass(n, GLASS_TINTS["smoke"]),
    "bb_glass_frost": lambda n: _m_glass(n, GLASS_TINTS["frost"], frost=True),
    "bb_glass_ware": lambda n: _m_glass(n, "fbfdfc"),
    "bb_label": _m_label,
    "bb_cap_gold": lambda n: _m_plain(n, "b08a3c", 0.3, 1.0),
    "bb_cap_black": lambda n: _m_plain(n, "101010", 0.35, 0.0, 0.3),
    "bb_cap_silver": lambda n: _m_plain(n, "c8c8c8", 0.25, 1.0),
    "bb_cap_red": lambda n: _m_plain(n, "6e0f14", 0.3, 0.0, 0.6),
    "bb_cap_copper": lambda n: _m_plain(n, "b06a3a", 0.25, 1.0),
    "bb_cap_wood": lambda n: _m_plain(n, "6a4424", 0.55),
    "bb_chrome": lambda n: _m_plain(n, "e4e6ea", 0.05, 1.0),
    "bb_stainless": _m_stainless,
    "bb_black_matte": lambda n: _m_plain(n, "141415", 0.6, 0.0),
    "bb_black_steel": lambda n: M.get("metal_black"),
    "bb_granite": _m_granite,
    "bb_tile": _m_tile,
    "bb_grout": _m_grout,
    "bb_mirror": _m_antique_mirror,
    "bb_led": lambda n: _m_led(n, 2700.0, 40.0),
    "bb_led_cool": _m_fridge_glow,
    "bb_tv_scores": lambda n: _m_screen(n, "tv_scores.png", 2.5),
    "bb_tv_board": lambda n: _m_screen(n, "tv_board.png", 2.5),
    "bb_pos": lambda n: _m_screen(n, "pos_ui.png", 1.6),
    "bb_disp_ui": lambda n: _m_screen(n, "dispenser_ui.png", 2.0),
    "bb_spine": _m_spine,
    "bb_cover": _m_cover,
    "bb_pages": _m_pages,
    "bb_rubber": _m_rubber,
    "bb_plastic_black": lambda n: _m_plain(n, "151515", 0.4),
    "bb_plastic_white": lambda n: _m_plain(n, "e8e8e4", 0.4),
    "bb_olive": _m_olive,
    "bb_cherry": _m_cherry,
    "bb_pimento": lambda n: _m_plain(n, "b4201a", 0.3),
    "bb_stem": lambda n: _m_plain(n, "4a5a20", 0.6),
    "bb_fridge_back": lambda n: _m_plain(n, "dcdcdc", 0.5),
    "bb_handle_cream": lambda n: _m_plain(n, "e6dcc8", 0.25, 0.0, 0.8),
    "bb_handle_teal": lambda n: _m_plain(n, "2c6a6a", 0.3, 0.0, 0.6),
    "bb_handle_walnut": lambda n: _m_plain(n, "4a2c18", 0.45, 0.0, 0.4),
    "bb_handle_brass": lambda n: _m_plain(n, "b8913f", 0.22, 1.0),
    "bb_receipt": lambda n: _m_plain(n, "f2f0ea", 0.8),
}
for _k, (_c, _d) in LIQUIDS.items():
    _MAT["bb_liq_" + _k] = (lambda c, d: (lambda n: _m_liquid(n, c, d)))(_c, _d)


def mat(name):
    """bb_* material (built once), wc_* (woodcraft) or a library material."""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    if name in _MAT:
        m = _MAT[name](name)
        if m.name != name:
            if name == "bb_black_steel":
                return m
            m.name = name
        return m
    if name.startswith("wc_") and WC is not None:
        return WC.material(name)
    return M.get(name)


def set_led(kelvin=None, strength=None):
    m = mat("bb_led")
    for nd in m.node_tree.nodes:
        if nd.type == "BLACKBODY" and kelvin:
            nd.inputs[0].default_value = kelvin
        if nd.type == "EMISSION" and strength is not None:
            nd.inputs["Strength"].default_value = strength


# ==========================================================================================================
# bottles
# ==========================================================================================================
# outer profiles (r, z) in metres, control points (smoothed). z from 0 (base) to lip top.
SHAPES = {
    "bordeaux": dict(ctrl=[(0.0365, 0.0), (0.0375, 0.006), (0.0375, 0.205), (0.033, 0.228), (0.019, 0.252),
                           (0.0148, 0.268), (0.0145, 0.292), (0.0158, 0.296), (0.0158, 0.303)], punt=0.022,
                     t=0.0032, base=0.006, sq=2.0),
    "burgundy": dict(ctrl=[(0.040, 0.0), (0.0412, 0.006), (0.0412, 0.150), (0.036, 0.195), (0.024, 0.232),
                           (0.0152, 0.262), (0.0148, 0.290), (0.016, 0.294), (0.016, 0.300)], punt=0.024,
                     t=0.0032, base=0.006, sq=2.0),
    "spirit_tall": dict(ctrl=[(0.0385, 0.0), (0.0395, 0.005), (0.0395, 0.200), (0.034, 0.222), (0.019, 0.240),
                              (0.0145, 0.252), (0.0140, 0.282), (0.0150, 0.286)], punt=0.004, t=0.004, base=0.012,
                        sq=2.0),
    "spirit_round": dict(ctrl=[(0.040, 0.0), (0.0425, 0.008), (0.0428, 0.150), (0.039, 0.180), (0.024, 0.205),
                               (0.0155, 0.222), (0.0150, 0.262), (0.0165, 0.266)], punt=0.006, t=0.0045,
                         base=0.014, sq=2.0),
    "spirit_square": dict(ctrl=[(0.040, 0.0), (0.0415, 0.006), (0.0415, 0.180), (0.036, 0.200), (0.018, 0.214),
                                (0.0150, 0.224), (0.0146, 0.262), (0.0160, 0.266)], punt=0.003, t=0.0045,
                          base=0.014, sq=4.5),
    "squat": dict(ctrl=[(0.046, 0.0), (0.0485, 0.008), (0.0485, 0.120), (0.042, 0.152), (0.020, 0.178),
                        (0.0145, 0.190), (0.0140, 0.222), (0.0155, 0.226)], punt=0.006, t=0.0045, base=0.014,
                  sq=2.0),
    "decanter": dict(ctrl=[(0.044, 0.0), (0.049, 0.010), (0.050, 0.060), (0.046, 0.150), (0.030, 0.185),
                           (0.017, 0.200), (0.0155, 0.235), (0.018, 0.240)], punt=0.004, t=0.005, base=0.016,
                     sq=3.2),
    "apothecary": dict(ctrl=[(0.027, 0.0), (0.0285, 0.004), (0.0285, 0.100), (0.023, 0.118), (0.011, 0.130),
                             (0.0095, 0.150), (0.0105, 0.153)], punt=0.002, t=0.0028, base=0.006, sq=2.0),
    "longneck": dict(ctrl=[(0.0295, 0.0), (0.0305, 0.005), (0.0305, 0.120), (0.026, 0.150), (0.0135, 0.190),
                           (0.0128, 0.228), (0.0140, 0.232)], punt=0.003, t=0.0028, base=0.005, sq=2.0),
}

CAP = {  # (material, kind, height)
    "foil_gold": ("bb_cap_gold", "capsule", 0.040), "foil_black": ("bb_cap_black", "capsule", 0.045),
    "foil_red": ("bb_cap_red", "capsule", 0.045), "screw_silver": ("bb_cap_silver", "screw", 0.030),
    "screw_black": ("bb_cap_black", "screw", 0.030), "cork_wood": ("bb_cap_wood", "cork", 0.022),
    "cork_copper": ("bb_cap_copper", "cork", 0.022), "pourer": ("bb_chrome", "pourer", 0.0),
    "crown": ("bb_cap_gold", "crown", 0.006),
}


def _labels_meta():
    p = os.path.join(TEX_DIR, "labels.json")
    if os.path.exists(p):
        return json.load(open(p))
    return dict(cols=6, rows=4, cells=[dict(i=i, cat="spirit") for i in range(24)])


def bottle_mesh(shape="spirit_tall", glass="flint", liquid="whisky", fill=0.8, label=0, cap="screw_black",
                label_wrap=1.6, neck_label=True, seg=36, name=None):
    """One bottle as a single mesh (glass, liquid, label, cap materials). Origin at base centre, label faces +y."""
    S = SHAPES[shape]
    prof = smooth_profile(S["ctrl"], 5)
    t, base, punt, sq = S["t"], S["base"], S["punt"], S["sq"]
    ztop = prof[-1][1]
    acc = Acc()
    # --- glass solid: outer up, lip, inner down, closed by the punt
    r0 = prof[0][0]
    outer = [(0.0, punt), (r0 * 0.55, punt * 0.55), (r0 - 0.004, 0.0)] + [p for p in prof if p[1] > 0.0005]
    inner = []
    for (r, z) in reversed(prof):
        if z < base + punt * 0.3:
            break
        ri = max(r - t * (0.75 if z > ztop - 0.06 else 1.0), 0.004)
        inner.append((ri, min(z, ztop - 0.0008)))
    inner.append((max(r0 - t - 0.003, 0.004), base))
    inner.append((r0 * 0.5, base + punt * 0.55))
    inner.append((0.0, base + punt))
    gl = lathe(outer + inner, seg, sq)
    acc.add(gl, "bb_glass_" + glass)
    gl.free()
    # --- liquid: follows the inner wall (0.4 mm gap) up to the fill height
    zbot = base + punt + 0.0006
    zneck = [p for p in prof if p[0] < prof[0][0] * 0.55]
    zmax = (zneck[0][1] if zneck else ztop * 0.8) + 0.012
    zf = zbot + (zmax - zbot) * fill
    if fill > 0.01:
        liq = [(0.0, zbot), (max(r0 - t - 0.004, 0.004) * 0.98, base + 0.001)]
        zz = base + 0.004
        while zz < zf:
            liq.append((max(_interp_r(prof, zz) - t - 0.0005, 0.003), zz))
            zz += 0.006
        liq.append((max(_interp_r(prof, zf) - t - 0.0005, 0.003), zf))
        liq.append((0.0, zf))
        lq = lathe(liq, seg, sq)
        acc.add(lq, "bb_liq_" + liquid)
        lq.free()
    # --- label band: sits 0.35 mm proud of the glass, centred on +y, atlas cell UV
    meta = _labels_meta()
    cols, rows = meta["cols"], meta["rows"]
    cu0, cv0 = (label % cols) / cols, 1.0 - (label // cols + 1) / rows

    def band(z0, z1, wrap, u_lo=0.0, u_hi=1.0, v_lo=0.0, v_hi=1.0):
        pts = []
        zz = z0
        while zz < z1:
            pts.append((_interp_r(prof, zz) + 0.00035, zz))
            zz += 0.006
        pts.append((_interp_r(prof, z1) + 0.00035, z1))
        bmL = lathe(pts, 24, sq, math.pi / 2 - wrap / 2, math.pi / 2 + wrap / 2)
        uvl = bmL.loops.layers.uv.active
        for fc in bmL.faces:
            for l in fc.loops:
                u, v = l[uvl].uv
                # lathe runs CCW: around +y that is left -> right for a viewer facing the label
                l[uvl].uv = (cu0 + (u_lo + u * (u_hi - u_lo)) / cols, cv0 + (v_lo + v * (v_hi - v_lo)) / rows)
        acc.add(bmL, "bb_label")
        bmL.free()

    body_top = max(p[1] for p in prof if p[0] >= prof[0][0] * 0.97)
    lab_h = min(0.115, (body_top - 0.02) * 0.72)
    zc = 0.02 + (body_top - 0.02) * 0.48
    r_body = prof[len(prof) // 3][0]
    wrap = min(label_wrap, (lab_h * 1.6) / max(r_body, 0.01))
    band(zc - lab_h / 2, zc + lab_h / 2, wrap)
    if neck_label and shape not in ("apothecary", "squat"):
        nz = zmax - 0.004
        band(nz - 0.016, nz + 0.012, 1.1, 0.0, 1.0, 0.82, 1.0)
    # --- closure
    cm, kind, ch = CAP[cap]
    if kind in ("capsule", "screw"):
        pts = [(_interp_r(prof, ztop - ch) + 0.0005, ztop - ch)]
        zz = ztop - ch + 0.004
        while zz < ztop:
            pts.append((_interp_r(prof, zz) + 0.0006 + (0.0006 if kind == "screw" else 0.0), zz))
            zz += 0.004
        rt = _interp_r(prof, ztop) + 0.0006
        pts += [(rt, ztop + 0.0012), (rt - 0.0015, ztop + 0.0022), (0.0, ztop + 0.0022)]
        cb = lathe(pts, seg)
        acc.add(cb, cm)
        cb.free()
    elif kind == "cork":
        rt = _interp_r(prof, ztop) + 0.0035
        pts = [(0.0, ztop), (rt, ztop), (rt + 0.0008, ztop + 0.003), (rt + 0.0008, ztop + ch - 0.004),
               (rt - 0.002, ztop + ch), (0.0, ztop + ch + 0.001)]
        cb = lathe(pts, seg)
        acc.add(cb, cm)
        cb.free()
    elif kind == "pourer":
        # black rubber collar + chrome spout angled forward
        rn = _interp_r(prof, ztop)
        cb = lathe([(0.0, ztop - 0.012), (rn + 0.0015, ztop - 0.012), (rn + 0.0015, ztop + 0.006),
                    (0.006, ztop + 0.008), (0.0, ztop + 0.008)], 20)
        acc.add(cb, "bb_cap_black")
        cb.free()
        sp = tube([(0, 0, ztop + 0.006), (0, 0.004, ztop + 0.025), (0, 0.030, ztop + 0.048), (0, 0.060, ztop + 0.060)],
                  0.0035, 10)
        acc.add(sp, "bb_chrome")
        sp.free()
    elif kind == "crown":
        rt = _interp_r(prof, ztop) + 0.0008
        cb = lathe([(rt, ztop - 0.006), (rt, ztop + 0.0005), (0.0, ztop + 0.001)], 21)
        acc.add(cb, cm)
        cb.free()
    return acc.finish(name or "bb_bottle_%s" % shape, None, data_only=True)


# Prototype recipes by category: (shape, glass, liquid, fill range, cap)
RECIPES = {
    "spirit": [("spirit_tall", "flint", "gin", (0.6, 0.95), "screw_black"),
               ("spirit_tall", "blue", "gin", (0.5, 0.9), "screw_silver"),
               ("spirit_round", "flint", "whisky", (0.4, 0.9), "cork_wood"),
               ("spirit_square", "flint", "bourbon", (0.5, 0.95), "foil_black"),
               ("spirit_square", "flint", "whisky", (0.3, 0.8), "cork_copper"),
               ("squat", "flint", "amaro", (0.5, 0.9), "screw_black"),
               ("squat", "smoke", "cherry", (0.6, 0.9), "foil_red"),
               ("decanter", "flint", "rum", (0.4, 0.9), "cork_wood"),
               ("spirit_tall", "frost", "clear", (0.5, 0.95), "screw_silver"),
               ("spirit_round", "green", "green", (0.4, 0.8), "foil_gold"),
               ("spirit_tall", "flint", "aperitivo", (0.5, 0.9), "screw_black"),
               ("squat", "flint", "vermouth", (0.4, 0.9), "screw_silver"),
               ("apothecary", "amber", "amaro", (0.4, 0.9), "screw_black")],
    "wine": [("bordeaux", "dkgreen", "red_wine", (0.92, 0.95), "foil_black"),
             ("burgundy", "green", "white_wine", (0.92, 0.95), "screw_silver"),
             ("bordeaux", "flint", "rose", (0.92, 0.95), "foil_gold"),
             ("burgundy", "dkgreen", "red_wine", (0.92, 0.95), "foil_red"),
             ("bordeaux", "flint", "white_wine", (0.92, 0.95), "screw_silver")],
    "beer": [("longneck", "amber", "beer", (0.9, 0.93), "crown"), ("longneck", "green", "beer", (0.9, 0.93), "crown")],
}

_PROTO_CACHE = {}


def bottle_proto(cat, k, rng, pourer=False):
    """Cached mesh: category cat ('spirit'/'wine'/'beer'), recipe index k."""
    meta = _labels_meta()
    cells = [c["i"] for c in meta["cells"] if c.get("cat", "spirit") == cat] or [0]
    rec = RECIPES[cat][k % len(RECIPES[cat])]
    lab = cells[k % len(cells)]
    key = (cat, k, pourer)
    if key in _PROTO_CACHE and _PROTO_CACHE[key].name in bpy.data.meshes:
        return _PROTO_CACHE[key]
    shape, glass, liquid, (f0, f1), cap = rec
    fill = f0 + (f1 - f0) * random.Random(hash(key) & 0xffff).random()
    me = bottle_mesh(shape, glass, liquid, fill, lab, "pourer" if pourer else cap,
                     name="bb_proto_%s_%d%s" % (cat, k, "_p" if pourer else ""))
    _PROTO_CACHE[key] = me
    return me


def _inst(me, name, collection, parent, loc, rz=0.0, rx=0.0):
    ob = bpy.data.objects.new(name, me)
    collection.objects.link(ob)
    ob.parent = parent
    ob.location = loc
    ob.rotation_euler = (rx, 0.0, rz)
    return ob


def bottle(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, cat="spirit", recipe=0, pourer=False,
           parent=None):
    """Single bottle object (linked duplicate of a cached prototype)."""
    coll = _coll(collection)
    me = bottle_proto(cat, recipe, random.Random(seed), pourer)
    return _inst(me, "bb_bottle", coll, parent, location, rotation_z)


def _bottle_radius(cat, k):
    shape = RECIPES[cat][k % len(RECIPES[cat])][0]
    return max(p[0] for p in SHAPES[shape]["ctrl"]) * (1.12 if SHAPES[shape]["sq"] > 2 else 1.0)


def bottle_row(x0, x1, z, y, collection, parent, rng, cats=("spirit",), gap=0.012, pourer_p=0.0, jitter=0.004,
               face_jitter=0.25):
    """Fill x0..x1 with bottles standing at height z, centred at depth y. Returns the end x."""
    x = x0
    out = []
    while True:
        cat = rng.choice(cats)
        k = rng.randrange(len(RECIPES[cat]))
        r = _bottle_radius(cat, k)
        if x + 2 * r > x1:
            break
        cx = x + r
        pr = rng.random() < pourer_p
        ob = bottle((cx, y + rng.uniform(-jitter, jitter), z), rng.uniform(-face_jitter, face_jitter), collection,
                    cat=cat, recipe=k, pourer=pr, parent=parent)
        out.append(ob)
        x = cx + r + gap * rng.uniform(0.5, 1.6)
    return out


# ==========================================================================================================
# glassware
# ==========================================================================================================
def _glass_mesh(kind):
    key = "bb_glassware_" + kind
    me = bpy.data.meshes.get(key)
    if me is not None:
        return me
    acc = Acc()
    if kind == "wine":
        w = 0.0011
        outer = [(0.0, 0.0), (0.038, 0.0), (0.0385, 0.0012), (0.036, 0.0028), (0.008, 0.0045), (0.0036, 0.010),
                 (0.0033, 0.060), (0.0036, 0.085), (0.010, 0.094), (0.030, 0.110), (0.0435, 0.140),
                 (0.0445, 0.165), (0.040, 0.195), (0.0335, 0.218)]
        prof = smooth_profile(outer[6:], 5)
        inner = [(r - w, z) for (r, z) in reversed(prof) if z > 0.092] + [(0.0, 0.0925)]
        gl = lathe(outer[:6] + prof + inner, 40)
    elif kind == "rocks":
        outer = [(0.0, 0.0), (0.040, 0.0), (0.0412, 0.002), (0.0415, 0.010), (0.0435, 0.088), (0.0435, 0.090)]
        inner = [(0.0405, 0.090), (0.0385, 0.016), (0.034, 0.0125), (0.0, 0.0120)]
        gl = lathe(outer + inner, 40)
    elif kind == "coupe":
        outer = [(0.0, 0.0), (0.036, 0.0), (0.035, 0.003), (0.006, 0.006), (0.0035, 0.012), (0.0032, 0.090),
                 (0.012, 0.098), (0.040, 0.110), (0.052, 0.128), (0.054, 0.134)]
        inner = [(0.0528, 0.134), (0.0505, 0.128), (0.039, 0.1115), (0.012, 0.0995), (0.0, 0.0985)]
        gl = lathe(outer + inner, 40)
    else:  # highball
        outer = [(0.0, 0.0), (0.032, 0.0), (0.033, 0.003), (0.034, 0.150), (0.034, 0.152)]
        inner = [(0.032, 0.152), (0.031, 0.012), (0.0, 0.010)]
        gl = lathe(outer + inner, 36)
    acc.add(gl, "bb_glass_ware")
    gl.free()
    return acc.finish(key, None, data_only=True)


def wine_glass(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, upside_down=False, parent=None):
    me = _glass_mesh("wine")
    ob = _inst(me, "bb_wine_glass", _coll(collection), parent, location, rotation_z, math.pi if upside_down else 0.0)
    return ob


def rocks_glass(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, upside_down=False, parent=None,
                kind="rocks"):
    me = _glass_mesh(kind)
    return _inst(me, "bb_" + kind + "_glass", _coll(collection), parent, location, rotation_z,
                 math.pi if upside_down else 0.0)


def stemware_rack(acc, x0, x1, z_top, y0, y1, n_rails=None, rail_pitch=0.105):
    """Inverted-T black steel rails running front-to-back under a shelf. Returns rail x centres."""
    n = n_rails or max(2, int((x1 - x0) / rail_pitch))
    pitch = (x1 - x0) / n
    xs = []
    for i in range(n):
        xc = x0 + pitch * (i + 0.5)
        web = box(xc - 0.0015, xc + 0.0015, y0, y1, z_top - 0.020, z_top, 0.0003, 1)
        acc.add(web, "bb_black_steel")
        web.free()
        fl = box(xc - 0.014, xc + 0.014, y0, y1, z_top - 0.023, z_top - 0.020, 0.0005, 1)
        acc.add(fl, "bb_black_steel")
        fl.free()
        xs.append(xc)
    # cross straps
    for yy in (y0 + 0.01, y1 - 0.01):
        st = box(x0, x1, yy - 0.006, yy + 0.006, z_top - 0.004, z_top, 0.0005, 1)
        acc.add(st, "bb_black_steel")
        st.free()
    return xs, pitch


# ==========================================================================================================
# books
# ==========================================================================================================
def _spines_meta():
    p = os.path.join(TEX_DIR, "spines.json")
    if os.path.exists(p):
        return json.load(open(p))
    return dict(cols=24, rows=2, cells=[dict(i=i, cloth=(120, 90, 60)) for i in range(48)])


def _book_bm(acc, t, d, h, cell, cloth, matrix, bulge=0.12):
    """One hardback: local x = thickness (-t/2..t/2), y = depth (spine at y = 0 facing +y, fore-edge at -d), z up."""
    meta = _spines_meta()
    cols, rows = meta["cols"], meta["rows"]
    lin = tuple((c / 255.0) ** 2.2 for c in cloth) + (1.0,)
    bt = min(0.0025, t * 0.12)
    sq = 0.0025  # board square (overhang) over the page block
    fa = {"bb_col": lin}
    for sx in (-1, 1):
        xa, xb = (-t / 2, -t / 2 + bt) if sx < 0 else (t / 2 - bt, t / 2)
        b = box(xa, xb, -d, -0.0005, 0.0, h, 0.0005, 1)
        acc.add(b, "bb_cover", matrix, fattr=fa)
        b.free()
    pb = box(-t / 2 + bt + 0.0002, t / 2 - bt - 0.0002, -d + sq, -0.0015, sq, h - sq, 0.0006, 1)
    acc.add(pb, "bb_pages", matrix, fattr=fa)
    pb.free()
    # rounded spine: arc strip with the atlas cell mapped on it, end fans in cover cloth
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new()
    n = 8
    bg = bulge * t
    ring0, ring1 = [], []
    for i in range(n + 1):
        a = math.pi * i / n
        x = -t / 2 * math.cos(a)
        y = bg * math.sin(a) - 0.0005
        ring0.append(bm.verts.new((x, y, 0.0)))
        ring1.append(bm.verts.new((x, y, h)))
    cu0, cv0 = (cell % cols) / cols, 1.0 - (cell // cols + 1) / rows
    for i in range(n):
        fc = bm.faces.new((ring0[i + 1], ring0[i], ring1[i], ring1[i + 1]))
        for l in fc.loops:
            vi = ring0.index(l.vert) if l.vert in ring0 else ring1.index(l.vert)
            zt = 0.0 if l.vert in ring0 else 1.0
            u = 1.0 - vi / n      # i = 0 sits at -x = the viewer's right
            l[uvl].uv = (cu0 + (0.04 + 0.92 * u) / cols, cv0 + (0.01 + 0.98 * zt) / rows)
    c0 = bm.verts.new((0.0, -0.0005, 0.0))
    c1 = bm.verts.new((0.0, -0.0005, h))
    for i in range(n):
        bm.faces.new((ring0[i], ring0[i + 1], c0))
        bm.faces.new((ring1[i + 1], ring1[i], c1))
    nsp = len(bm.faces)
    spine_faces = set(list(bm.faces)[:n])
    acc.add(bm, "bb_cover", matrix, fattr=fa, mat_fn=lambda f: "bb_spine" if f in spine_faces else None)
    bm.free()


def book_run(x0, x1, z, y_front, depth_max, collection, parent=None, rng=None, name="bb_books", h_range=(0.19, 0.28),
             flat_p=0.12, gap_p=0.10, lean_end=True, colorful=0.5):
    """Books standing on a shelf between x0..x1 (spines toward +y, set back from y_front). One mesh."""
    rng = rng or random.Random(1)
    meta = _spines_meta()
    cells = meta["cells"]
    acc = Acc()
    x = x0 + rng.uniform(0.0, 0.03)
    run_h = rng.uniform(*h_range)
    while x < x1 - 0.02:
        r = rng.random()
        if r < flat_p and x1 - x > 0.26:
            # a flat stack of 2-5 books, spines out, maybe a small object implied by the stack alone
            k = rng.randint(2, 5)
            zz = z
            w = rng.uniform(0.17, 0.24)
            for i in range(k):
                t = rng.uniform(0.014, 0.035)
                d = rng.uniform(0.13, min(0.22, depth_max))
                hh = w * rng.uniform(0.92, 1.0)
                cell = rng.randrange(len(cells))
                # lying: local z (height) -> world x, local x (thickness) -> world z
                Mx = Matrix.Translation((x + w / 2 + rng.uniform(-0.006, 0.006), y_front - rng.uniform(0.015, 0.03),
                                         zz + t / 2)) @ Matrix.Rotation(rng.uniform(-0.05, 0.05), 4, "Z") @ \
                    Matrix.Rotation(-math.pi / 2, 4, "Y") @ Matrix.Translation((0, 0, -hh / 2))
                _book_bm(acc, t, d, hh, cell, cells[cell]["cloth"], Mx)
                zz += t
            x += w + rng.uniform(0.02, 0.05)
            continue
        if r < flat_p + gap_p:
            x += rng.uniform(0.02, 0.07)
        # upright group of similar books (a set) or mixed
        n = rng.randint(3, 14)
        set_h = rng.uniform(*h_range)
        for i in range(n):
            t = rng.uniform(0.014, 0.05) if rng.random() < 0.8 else rng.uniform(0.05, 0.075)
            if x + t > x1:
                break
            hh = min(h_range[1], max(h_range[0], set_h * rng.uniform(0.9, 1.06)))
            d = min(depth_max, hh * rng.uniform(0.62, 0.78))
            cell = rng.randrange(len(cells))
            yy = y_front - rng.uniform(0.008, 0.035)
            Mx = Matrix.Translation((x + t / 2, yy, z)) @ Matrix.Rotation(rng.uniform(-0.03, 0.03), 4, "Z")
            _book_bm(acc, t, d, hh, cell, cells[cell]["cloth"], Mx)
            x += t + rng.uniform(0.0, 0.0025)
        if x > x1 - 0.06:
            break
    # leaning end book
    if lean_end and x1 - x > 0.06:
        t = rng.uniform(0.02, 0.035)
        hh = rng.uniform(*h_range)
        d = min(depth_max, hh * 0.7)
        ang = math.atan2(min(x1 - x - t, hh * 0.5), hh)
        ang = min(ang, 0.45)
        Mx = Matrix.Translation((x + t / 2 + 0.002, y_front - 0.02, z)) @ Matrix.Rotation(-ang, 4, "Y") @ \
            Matrix.Translation((t / 2, 0, 0)) @ Matrix.Translation((-t / 2, 0, 0))
        cell = rng.randrange(len(cells))
        _book_bm(acc, t, d, hh, cell, cells[cell]["cloth"], Mx)
    if not acc.f:
        return None
    return acc.finish(name, _coll(collection), parent, smooth=0)


# ==========================================================================================================
# tile wall
# ==========================================================================================================
def tile_wall(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=3, width=1.2, height=3.0,
              tile=(0.075, 0.300), joint=0.0022, thick=0.009, bevel=0.0016, lippage=0.0004, color="2f4c43",
              parent=None, name="bb_tile_wall", z0=0.0):
    """Glazed vertical stack-bond tile wall in the x-z plane, tile faces toward +y. Returns the tile object
    (grout plane is a child)."""
    coll = _coll(collection)
    rng = random.Random(seed)
    root = _empty(name, coll, parent, location, rotation_z)
    tw, th = tile
    nx = max(1, int(round(width / (tw + joint))))
    nz = max(1, int(math.ceil((height - z0) / (th + joint))))
    pw = width / nx
    acc = Acc()
    if "bb_tile" not in bpy.data.materials:
        _MAT["bb_tile"] = lambda n: _m_tile(n, color)
    for i in range(nx):
        for k in range(nz):
            za = z0 + k * (th + joint) + joint / 2
            zb = min(za + th, height - 0.0005)
            if zb - za < 0.01:
                continue
            xa = i * pw + joint / 2
            xb = xa + pw - joint
            bt = box(xa, xb, 0.0, thick, za, zb, bevel, 3)
            # pillow the face a touch: push face-centre verts out
            for vv in bt.verts:
                if vv.co.y > thick - 1e-5:
                    cx = (vv.co.x - (xa + xb) / 2) / ((xb - xa) / 2)
                    cz = (vv.co.z - (za + zb) / 2) / ((zb - za) / 2)
                    vv.co.y += 0.0004 * (1 - min(1, cx * cx)) * (1 - min(1, cz * cz))
            Mx = Matrix.Translation(((xa + xb) / 2, rng.uniform(-lippage, lippage), (za + zb) / 2)) @ \
                Matrix.Rotation(rng.uniform(-0.002, 0.002), 4, "X") @ Matrix.Rotation(rng.uniform(-0.002, 0.002), 4,
                                                                                      "Z") @ \
                Matrix.Translation((-(xa + xb) / 2, 0, -(za + zb) / 2))
            acc.add(bt, "bb_tile", Mx, fattr={"bb_rand": rng.random()})
            bt.free()
    ob = acc.finish(name + ".tiles", coll, root, smooth=40)
    g = Acc()
    gb = box(0.0, width, -0.004, thick * 0.55, z0, height, 0.0, 1)
    g.add(gb, "bb_grout")
    gb.free()
    g.finish(name + ".grout", coll, root, smooth=0)
    return root


# ==========================================================================================================
# taps, dispensers, TV, POS, jars
# ==========================================================================================================
def tap_manifold(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=4, n=6, length=0.62, standoff=0.11,
                 parent=None, drip_z=None):
    """Wall-mounted stainless beer manifold (40 mm tube on two flanged standoffs) with n chrome faucets and
    original tap handles; origin at the wall, at manifold height. drip_z: counter height under it (drip tray)."""
    coll = _coll(collection)
    rng = random.Random(seed)
    root = _empty("bb_taps", coll, parent, location, rotation_z)
    acc = Acc()
    y = standoff
    tb = cyl(0.020, -length / 2, length / 2, 32, axis="x", center=(0, y, 0))
    acc.add(tb, "bb_stainless")
    tb.free()
    for sx in (-1, 1):
        x = sx * (length / 2 - 0.06)
        so = cyl(0.012, 0.0, y, 20, axis="y", center=(x, 0, 0))
        acc.add(so, "bb_stainless")
        so.free()
        fl = cyl(0.035, 0.0, 0.006, 32, axis="y", center=(x, 0, 0))
        acc.add(fl, "bb_stainless")
        fl.free()
        ec = cyl(0.021, 0.0, 0.006, 32, axis="x", center=(sx * length / 2, y, 0))
        acc.add(ec, "bb_stainless")
        ec.free()
    hmats = ["bb_handle_walnut", "bb_handle_cream", "bb_black_matte", "bb_handle_teal", "bb_handle_brass",
             "bb_handle_walnut"]
    for i in range(n):
        x = -length / 2 + 0.07 + i * (length - 0.14) / max(1, n - 1)
        # shank forward, faucet body, spout down
        sh = cyl(0.011, y, y + 0.07, 20, axis="y", center=(x, 0, 0))
        acc.add(sh, "bb_chrome")
        sh.free()
        body = lathe(smooth_profile([(0.0, -0.03), (0.016, -0.028), (0.019, -0.01), (0.019, 0.012), (0.014, 0.024),
                                     (0.0, 0.026)], 4), 24)
        acc.add(body, "bb_chrome", Matrix.Translation((x, y + 0.085, 0)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
        body.free()
        sp = lathe([(0.0, 0.0), (0.0075, 0.0), (0.0075, 0.045), (0.0055, 0.050), (0.0, 0.050)], 16)
        acc.add(sp, "bb_chrome", Matrix.Translation((x, y + 0.105, -0.058)))
        sp.free()
        # lever + handle (original shapes: tapered, faceted, ball-topped)
        lv = cyl(0.005, 0.0, 0.03, 12, center=(x, y + 0.09, 0.012))
        acc.add(lv, "bb_chrome")
        lv.free()
        style = i % 3
        hz = 0.045
        if style == 0:
            hp = smooth_profile([(0.0, 0.0), (0.012, 0.0), (0.010, 0.06), (0.016, 0.14), (0.017, 0.19),
                                 (0.010, 0.205), (0.0, 0.207)], 4)
            sqv = 2.0
        elif style == 1:
            hp = [(0.0, 0.0), (0.011, 0.0), (0.011, 0.02), (0.018, 0.03), (0.018, 0.16), (0.012, 0.17), (0.0, 0.17)]
            sqv = 6.0
        else:
            hp = smooth_profile([(0.0, 0.0), (0.010, 0.0), (0.008, 0.08), (0.014, 0.12), (0.022, 0.15), (0.014, 0.18),
                                 (0.0, 0.183)], 4)
            sqv = 2.0
        hb = lathe(hp, 24, sqv)
        acc.add(hb, hmats[i % len(hmats)], Matrix.Translation((x, y + 0.09, hz)) @
                Matrix.Rotation(rng.uniform(-0.05, 0.12), 4, "X"))
        hb.free()
    ob = acc.finish("bb_taps.mesh", coll, root)
    if drip_z is not None:
        d = Acc()
        dz = drip_z - location[2]
        tr = box(-length / 2 - 0.02, length / 2 + 0.02, 0.03, 0.20, dz, dz + 0.022, 0.003, 2)
        d.add(tr, "bb_stainless")
        tr.free()
        for k in range(int((length + 0.04) / 0.012)):
            xx = -length / 2 - 0.01 + k * 0.012
            sl = box(xx, xx + 0.006, 0.04, 0.19, dz + 0.0221, dz + 0.0232, 0.0, 1)
            d.add(sl, "bb_black_matte")
            sl.free()
        d.finish("bb_taps.drip", coll, root, smooth=0)
    return root


def wine_dispenser(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=5, w=0.42, d=0.40, h=0.58,
                   n=4, parent=None):
    """Counter-top wine preservation / dispensing cabinet: brushed steel shell, black-framed glass door, lit
    interior with n bottles on pour heads, chrome spouts over a drip grate and a lit control strip.
    Origin: back-left-bottom corner at the wall (cabinet occupies x 0..w, y 0..d)."""
    coll = _coll(collection)
    rng = random.Random(seed)
    root = _empty("bb_dispenser", coll, parent, location, rotation_z)
    acc = Acc()
    t = 0.012
    for part in [(0, t, 0, d, 0, h), (w - t, w, 0, d, 0, h), (0, w, 0, d, h - t, h), (0, w, 0, d, 0, 0.06),
                 (0, w, 0, t, 0, h)]:
        b = box(*part, 0.002, 2)
        acc.add(b, "bb_stainless")
        b.free()
    # interior back glow + floor
    ib = box(t, w - t, t, t + 0.004, 0.06, h - t - 0.09, 0.0, 1)
    acc.add(ib, "bb_led_cool")
    ib.free()
    # control strip above the door (screen)
    cs = box(t, w - t, d - 0.01, d + 0.002, h - t - 0.085, h - t, 0.002, 1)
    uvl = cs.loops.layers.uv.active
    for fc in cs.faces:
        if fc.normal.y > 0.9:
            for l in fc.loops:
                l[uvl].uv = ((w - t - l.vert.co.x) / (w - 2 * t), (l.vert.co.z - (h - t - 0.085)) / 0.085)
    acc.add(cs, "bb_black_matte", mat_fn=lambda f: "bb_disp_ui" if f.normal.y > 0.9 else None)
    cs.free()
    # door frame + glass
    fr = 0.022
    for part in [(t, t + fr, d, d + 0.02, 0.06, h - t - 0.085), (w - t - fr, w - t, d, d + 0.02, 0.06, h - t - 0.085),
                 (t, w - t, d, d + 0.02, 0.06, 0.06 + fr), (t, w - t, d, d + 0.02, h - t - 0.085 - fr,
                                                            h - t - 0.085)]:
        b = box(*part, 0.002, 2)
        acc.add(b, "bb_black_matte")
        b.free()
    gl = box(t + fr - 0.002, w - t - fr + 0.002, d + 0.006, d + 0.010, 0.06 + fr - 0.002, h - t - 0.085 - fr + 0.002)
    acc.add(gl, "bb_glass_ware")
    gl.free()
    # handle
    hb = box(w - t - 0.012, w - t - 0.004, d + 0.02, d + 0.045, 0.12, h - 0.2, 0.003, 2)
    acc.add(hb, "bb_stainless")
    hb.free()
    # spouts + drip grate under the door? (front-mounted spouts below the strip, as on most units: one per bottle)
    for i in range(n):
        x = t + (w - 2 * t) * (i + 0.5) / n
        sp = tube([(x, d + 0.02, h - t - 0.05), (x, d + 0.05, h - t - 0.05), (x, d + 0.06, h - t - 0.07)], 0.004, 10)
        acc.add(sp, "bb_chrome")
        sp.free()
    gr = box(t, w - t, d - 0.02, d + 0.08, 0.0, 0.012, 0.002, 1)
    acc.add(gr, "bb_stainless")
    gr.free()
    acc.finish("bb_dispenser.body", coll, root)
    # bottles inside on pour heads (heads: black caps with tubes up to the top)
    for i in range(n):
        x = t + (w - 2 * t) * (i + 0.5) / n
        k = rng.randrange(len(RECIPES["wine"]))
        me = bottle_proto("wine", k, rng)
        sc = min(1.0, (h - 0.06 - 0.12 - 0.04) / 0.30)
        ob = _inst(me, "bb_disp_bottle", coll, root, (x, d * 0.45, 0.062), rng.uniform(-0.2, 0.2))
        ob.scale = (sc, sc, sc)
        hd = Acc()
        top = 0.062 + 0.30 * sc
        c = cyl(0.016, top - 0.01, top + 0.03, 20, center=(x, d * 0.45, 0))
        hd.add(c, "bb_plastic_black")
        c.free()
        tb = tube([(x, d * 0.45, top + 0.03), (x, d * 0.45, h - t - 0.03), (x, d - 0.02, h - t - 0.03)], 0.0035, 8)
        hd.add(tb, "bb_plastic_black")
        tb.free()
        hd.finish("bb_disp_head", coll, root)
    return root


def tv(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, diag_in=55, image="scores", parent=None,
       depth=0.03):
    """Wall TV: thin black bezel, back box, screen with an original sports-graphic image. Origin: centre of
    the back at the wall; the screen faces +y."""
    coll = _coll(collection)
    root = _empty("bb_tv", coll, parent, location, rotation_z)
    dm = diag_in * 0.0254
    sw, sh = dm * 16 / math.hypot(16, 9), dm * 9 / math.hypot(16, 9)
    bz = 0.009
    acc = Acc()
    bb = box(-sw / 2 - bz, sw / 2 + bz, 0.035, 0.035 + depth, -sh / 2 - bz, sh / 2 + bz, 0.003, 2)
    acc.add(bb, "bb_plastic_black")
    bb.free()
    bk = box(-sw * 0.35, sw * 0.35, 0.0, 0.036, -sh * 0.35, sh * 0.35, 0.004, 2)
    acc.add(bk, "bb_plastic_black")
    bk.free()
    # screen
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new()
    yy = 0.035 + depth + 0.0004
    vs = [bm.verts.new(p) for p in ((-sw / 2, yy, -sh / 2), (sw / 2, yy, -sh / 2), (sw / 2, yy, sh / 2),
                                    (-sw / 2, yy, sh / 2))]
    fc = bm.faces.new((vs[0], vs[3], vs[2], vs[1]))
    fc.normal_update()
    if fc.normal.y < 0:
        fc.normal_flip()
    for l in fc.loops:
        l[uvl].uv = ((sw / 2 - l.vert.co.x) / sw, (l.vert.co.z + sh / 2) / sh)
    acc.add(bm, "bb_tv_" + image)
    bm.free()
    acc.finish("bb_tv.mesh", coll, root, smooth=0)
    return root


def pos_terminal(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, parent=None):
    """POS tablet on a swivel stand + a small receipt printer beside it. Origin on the counter; screen faces +y
    tilted up 20 degrees."""
    coll = _coll(collection)
    root = _empty("bb_pos", coll, parent, location, rotation_z)
    acc = Acc()
    base = cyl(0.06, 0.0, 0.012, 32)
    acc.add(base, "bb_plastic_white")
    base.free()
    post = cyl(0.014, 0.012, 0.14, 20)
    acc.add(post, "bb_plastic_white")
    post.free()
    W, H = 0.25, 0.18
    tilt = Matrix.Translation((0, 0.0, 0.20)) @ Matrix.Rotation(math.radians(-20), 4, "X")
    sh = box(-W / 2 - 0.012, W / 2 + 0.012, -0.022, 0.0, -H / 2 - 0.012, H / 2 + 0.012, 0.006, 3)
    acc.add(sh, "bb_plastic_white", tilt)
    sh.free()
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new()
    vs = [bm.verts.new(p) for p in ((-W / 2, 0.0004, -H / 2), (W / 2, 0.0004, -H / 2), (W / 2, 0.0004, H / 2),
                                    (-W / 2, 0.0004, H / 2))]
    fc = bm.faces.new((vs[0], vs[3], vs[2], vs[1]))
    fc.normal_update()
    if fc.normal.y < 0:
        fc.normal_flip()
    for l in fc.loops:
        l[uvl].uv = ((W / 2 - l.vert.co.x) / W, (l.vert.co.z + H / 2) / H)
    acc.add(bm, "bb_pos", tilt)
    bm.free()
    # printer
    pr = box(0.18, 0.32, -0.10, 0.04, 0.0, 0.11, 0.012, 3)
    acc.add(pr, "bb_plastic_black")
    pr.free()
    rc = box(0.21, 0.29, 0.02, 0.021, 0.08, 0.16, 0.0, 1)
    acc.add(rc, "bb_receipt", Matrix.Translation((0, 0, 0)))
    rc.free()
    acc.finish("bb_pos.mesh", coll, root)
    return root


def garnish_jar(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, fruit="olive", r=0.055, h=0.15,
                parent=None):
    """Glass jar with a steel lid holding olives (pimento-stuffed) in brine or cocktail cherries in syrup.
    Fruit are packed by a simple random sphere stacking inside the jar."""
    coll = _coll(collection)
    rng = random.Random(seed)
    root = _empty("bb_jar_" + fruit, coll, parent, location, rotation_z)
    acc = Acc()
    t = 0.003
    outer = [(0.0, 0.0), (r - 0.004, 0.0), (r, 0.004), (r, h - 0.025), (r - 0.012, h - 0.012), (r - 0.012, h)]
    inner = [(r - 0.012 - t, h), (r - 0.012 - t, h - 0.013), (r - t, h - 0.026), (r - t, 0.007), (0.0, 0.006)]
    gl = lathe(outer + inner, 40)
    acc.add(gl, "bb_glass_ware")
    gl.free()
    lid = lathe([(0.0, h - 0.004), (r - 0.010, h - 0.004), (r - 0.009, h + 0.012), (r - 0.012, h + 0.016),
                 (0.0, h + 0.016)], 40)
    acc.add(lid, "bb_stainless")
    lid.free()
    fill = h * rng.uniform(0.62, 0.8)
    liq = lathe([(0.0, 0.0065), (r - t - 0.0005, 0.0075), (r - t - 0.0005, fill), (0.0, fill)], 40)
    acc.add(liq, "bb_liq_brine" if fruit == "olive" else "bb_liq_syrup")
    liq.free()
    # fruit packing
    fr = 0.0105 if fruit == "olive" else 0.0095
    placed = []
    tries = 0
    while tries < 4000:
        tries += 1
        a = rng.uniform(0, TAU)
        rr = math.sqrt(rng.random()) * (r - t - fr - 0.001)
        p = Vector((rr * math.cos(a), rr * math.sin(a), 0.0))
        # drop: lowest z not intersecting placed
        z = 0.0075 + fr
        for q in placed:
            dxy = (p.xy - q.xy).length
            if dxy < 2 * fr:
                z = max(z, q.z + math.sqrt(max(0.0, (2 * fr) ** 2 - dxy * dxy)))
        if z > fill + fr * 0.6:
            continue
        p.z = z
        placed.append(p)
        if len(placed) > 80:
            break
    for p in placed:
        if fruit == "olive":
            s = sphere(fr, 12, 8, (1.0, 1.0, 1.35))
            R = Matrix.Rotation(rng.uniform(0, TAU), 4, "Z") @ Matrix.Rotation(rng.uniform(0, math.pi), 4, "X")
            acc.add(s, "bb_olive", Matrix.Translation(p) @ R)
            s.free()
            pm = sphere(fr * 0.42, 8, 6)
            acc.add(pm, "bb_pimento", Matrix.Translation(p) @ R @ Matrix.Translation((0, 0, fr * 1.12)))
            pm.free()
        else:
            s = sphere(fr, 14, 10, (1.0, 1.0, 0.9))
            acc.add(s, "bb_cherry", Matrix.Translation(p))
            s.free()
            if rng.random() < 0.5:
                st = tube([p + Vector((0, 0, fr * 0.8)), p + Vector((0.004, 0.002, fr * 0.8 + 0.018)),
                           p + Vector((0.010, 0.004, fr * 0.8 + 0.032))], 0.0009, 6)
                acc.add(st, "bb_stem")
                st.free()
    acc.finish("bb_jar_" + fruit + ".mesh", coll, root)
    return root


# ==========================================================================================================
# the back bar
# ==========================================================================================================
# Bays listed as seen from the bar, LEFT (window end) to RIGHT (kitchen end). shelves: list of (z_top, content); content in
#   books, books_color, liquor, liquor2 (two rows), wine, rocks, stem_rack (glasses hang under THIS shelf), empty
# counter: list of items: riser, rocks, taps, dispenser, pos, jars, bar_mat
# base: doors | fridge ; back: mirror | black ; tv: None or dict(image, zc, diag)
DEFAULT_BAYS = [
    dict(w=0.95, shelves=[(1.36, "liquor2"), (1.76, "liquor2"), (2.16, "books"), (2.52, "books")],
         counter=["rocks", "bar_mat"], base="doors"),
    dict(w=1.55, shelves=[(2.20, "books"), (2.52, "books")], tv=dict(image="scores", zc=1.78, diag=55),
         counter=["riser"], base="doors", back="black"),
    dict(w=1.25, shelves=[(2.16, "stem_rack"), (2.52, "books")], counter=["taps", "dispenser"], base="fridge"),
    dict(w=0.95, shelves=[(1.76, "books"), (2.16, "books"), (2.52, "books")], counter=["dispenser"],
         base="fridge"),
    dict(w=1.55, shelves=[(2.20, "books"), (2.52, "books")], tv=dict(image="board", zc=1.78, diag=55),
         counter=["dispenser", "riser"], base="doors", back="black"),
    dict(w=0.95, shelves=[(1.36, "rocks"), (1.76, "wine"), (2.16, "books_color"), (2.52, "books")],
         counter=["pos", "jars"], base="doors"),
]


def _shelf(J_or_acc, x0, x1, z_top, d, th, rng, use_wc):
    """Oak shelf board with eased arrises and a recessed LED channel in its front underside."""
    if use_wc:
        bm = WC.ease(WC.bm_box(x0, x1, 0.004, d, z_top - th, z_top), 0.0015, 2)
        # rout the LED groove: we model the channel as separate parts (aluminium channel + diffuser) below
        J_or_acc.add_bm(bm, Matrix.Identity(4), WC.Grain(0, 1, 2, depth_ref=z_top, bands={1: (0, 0.29)}),
                        "wc_cabinet_oak", rng.random())
        bm.free()


def back_bar(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=9, bays=None, counter_h=0.915,
             counter_d=0.60, shelf_d=0.28, shelf_t=0.040, header_z=(2.84, 2.98), left_tile_w=1.10,
             right_tile_w=0.0, pilaster_w=0.45, tile_color="2f4c43", led_kelvin=2700.0, led_strength=40.0,
             tv_strength=2.5, tex_dir=None, books=True, bottles=True, glassware=True, name="back_bar"):
    """Build the whole back bar. Returns the root Empty. Overall length = left_tile_w + sum(bay w) + pilaster_w
    + right_tile_w (default 1.10 + 7.20 + 0.45 = 8.75 m)."""
    global TEX_DIR
    if tex_dir:
        TEX_DIR = tex_dir
    coll = _coll(collection)
    rng = random.Random(seed)
    bays = bays or DEFAULT_BAYS
    root = _empty(name, coll, None, location, rotation_z)
    set_led(led_kelvin, None)
    mat("bb_led").node_tree.nodes["Emission"].inputs["Strength"].default_value = led_strength
    for k in ("bb_tv_scores", "bb_tv_board"):
        for nd in mat(k).node_tree.nodes:
            if nd.type == "BSDF_PRINCIPLED":
                nd.inputs["Emission Strength"].default_value = tv_strength
    if tile_color != "2f4c43":
        _MAT["bb_tile"] = lambda n: _m_tile(n, tile_color)
    H = header_z[1]
    use_wc = WC is not None

    # A viewer facing the shelving (looking -y) has +x on their LEFT, and the window end is on the left in
    # IMG_4989, so the run is built from the kitchen end (x = 0) toward the window:
    # [right tile] [pilaster] [bays, last..first] [left tile]
    x = 0.0
    if right_tile_w > 0:
        tile_wall((0, 0, 0), 0.0, coll, seed + 2, right_tile_w, H + 0.05, tile=(0.15, 0.60), parent=root,
                  name="bb_tile_right")
        x = right_tile_w
    if pilaster_w > 0:
        pa = Acc()
        pb = box(x, x + pilaster_w, 0.0, counter_d + 0.05, 0.0, H + 0.02, 0.003, 2)
        pa.add(pb, "bb_black_matte")
        pb.free()
        pa.finish(name + ".pilaster", coll, root, smooth=30)
        x += pilaster_w
    bays = list(reversed(bays))
    xb0 = x
    xs = [x]
    for b in bays:
        x += b["w"]
        xs.append(x)
    xb1 = x

    # ---- base cabinets + counter
    J = WC.Joinery() if use_wc else None
    acc = Acc()           # steel, stone, misc
    led = Acc()           # LED channels (diffusers)
    kick_h, kick_rec = 0.10, 0.06
    top_t = 0.03
    cz = counter_h - top_t
    ctr = box(xb0, xb1, 0.0, counter_d, cz, counter_h, 0.004, 3)
    acc.add(ctr, "bb_granite")
    ctr.free()
    kick = box(xb0, xb1, 0.0, counter_d - 0.03 - kick_rec, 0.0, kick_h, 0.0, 1)
    acc.add(kick, "bb_black_matte")
    kick.free()
    # carcass top rail (black) under the counter
    rail = box(xb0, xb1, counter_d - 0.05, counter_d - 0.03, cz - 0.04, cz, 0.001, 1)
    acc.add(rail, "bb_black_matte")
    rail.free()
    front = counter_d - 0.03
    gap = 0.003
    for bi, b in enumerate(bays):
        x0, x1 = xs[bi], xs[bi + 1]
        nd = max(1, int(round((x1 - x0) / 0.5)))
        dw = (x1 - x0) / nd
        for k in range(nd):
            a, c = x0 + k * dw + gap / 2, x0 + (k + 1) * dw - gap / 2
            z0, z1 = kick_h + gap, cz - 0.04 - gap
            if b.get("base", "doors") == "fridge":
                # stainless frame, glass, lit interior with bottles
                fw = 0.035
                for part in [(a, a + fw, z0, z1), (c - fw, c, z0, z1), (a, c, z0, z0 + 0.09), (a, c, z1 - fw, z1)]:
                    fb = box(part[0], part[1], front, front + 0.022, part[2], part[3], 0.0025, 2)
                    acc.add(fb, "bb_stainless")
                    fb.free()
                gl = box(a + fw - 0.002, c - fw + 0.002, front + 0.008, front + 0.012, z0 + 0.088, z1 - fw + 0.002)
                acc.add(gl, "bb_glass_smoke")
                gl.free()
                bk = box(a, c, 0.05, 0.055, z0, z1, 0.0, 1)
                acc.add(bk, "bb_fridge_back")
                bk.free()
                lt = box(a + 0.04, c - 0.04, front - 0.03, front - 0.01, z1 - 0.012, z1 - 0.004)
                led.add(lt, "bb_led_cool")
                lt.free()
                # wire shelves + beer bottles
                for zz in (z0 + 0.10, z0 + 0.10 + (z1 - z0 - 0.1) / 2):
                    for xx in [a + 0.02 + i * 0.03 for i in range(int((c - a - 0.04) / 0.03) + 1)]:
                        wbm = box(xx - 0.0015, xx + 0.0015, 0.06, front - 0.02, zz - 0.003, zz, 0.0, 1)
                        acc.add(wbm, "bb_chrome")
                        wbm.free()
                    xx = a + 0.05
                    while xx < c - 0.05:
                        for yy in (front - 0.07, front - 0.15, front - 0.23):
                            ob = bottle((xx, yy, zz), rng.uniform(-0.6, 0.6), coll, cat="beer",
                                        recipe=rng.randrange(2), parent=root)
                        xx += 0.066
            else:
                db = box(a, c, front, front + 0.019, z0, z1, 0.0, 1)
                if use_wc:
                    bm2 = WC.ease(WC.bm_box(a, c, front, front + 0.019, z0, z1), 0.001, 2)
                    J.add_bm(bm2, Matrix.Identity(4), WC.Grain(2, 0, 1, depth_ref=front + 0.019,
                                                               bands={0: (2, 0.29), 2: (0, 0.29)}),
                             "wc_cabinet_oak", rng.random())
                    bm2.free()
                else:
                    acc.add(db, "bb_handle_walnut")
                db.free()
                # black bar pull
                px = c - 0.05 if k % 2 == 0 else a + 0.05
                pl = box(px - 0.006, px + 0.006, front + 0.019 + 0.028, front + 0.019 + 0.036, z1 - 0.22, z1 - 0.04,
                         0.002, 2)
                acc.add(pl, "bb_black_steel")
                pl.free()
                for zz in (z1 - 0.21, z1 - 0.05):
                    sd = cyl(0.004, 0.0, 0.03, 10, axis="y", center=(px, front + 0.019, zz))
                    acc.add(sd, "bb_black_steel")
                    sd.free()
        # carcass divider reveal (black) between bays
        dv = box(x1 - 0.0015, x1 + 0.0015, front - 0.01, front + 0.016, kick_h, cz - 0.04, 0.0, 1)
        acc.add(dv, "bb_black_matte")
        dv.free()
    # ---- backsplash panels (mirror / black) per bay, with 2 mm black joints
    bs = Acc()
    for bi, b in enumerate(bays):
        x0, x1 = xs[bi], xs[bi + 1]
        mname = "bb_black_matte" if b.get("back") == "black" else "bb_mirror"
        if mname == "bb_black_matte":
            p1 = box(x0 + 0.001, x1 - 0.001, 0.0, 0.008, counter_h, header_z[0], 0.0, 1)
            bs.add(p1, mname)
            p1.free()
        else:
            # mirror panels in 2-3 lites per bay height (joint every ~0.6 m)
            zs = [counter_h, 1.55, 2.20, header_z[0]]
            for k in range(3):
                pm = box(x0 + 0.001, x1 - 0.001, 0.002, 0.008, zs[k] + 0.001, zs[k + 1] - 0.001, 0.0008, 1)
                bs.add(pm, mname)
                pm.free()
            bp = box(x0, x1, 0.0, 0.0021, counter_h, header_z[0], 0.0, 1)
            bs.add(bp, "bb_black_matte")
            bp.free()
    bs.finish(name + ".backsplash", coll, root, smooth=0)

    # ---- steel frame: uprights at every bay line, header fascia, top cap
    up_w = 0.05
    for xi in xs:
        a, c = xi - up_w / 2, xi + up_w / 2
        if xi == xs[0]:
            a, c = xi, xi + up_w
        if xi == xs[-1]:
            a, c = xi - up_w, xi
        u = box(a, c, shelf_d - up_w, shelf_d, counter_h, header_z[0], 0.002, 2)
        acc.add(u, "bb_black_steel")
        u.free()
        u2 = box(a + 0.01, c - 0.01, 0.008, shelf_d - up_w, counter_h, header_z[0], 0.0, 1)
        acc.add(u2, "bb_black_steel")
        u2.free()
    hd = box(xb0, xb1, 0.0, shelf_d + 0.01, header_z[0], H, 0.003, 2)
    acc.add(hd, "bb_black_steel")
    hd.free()
    # header LED channel (lights the top shelf)
    hl = box(xb0 + 0.03, xb1 - 0.03, shelf_d - 0.04, shelf_d - 0.03, header_z[0] - 0.002, header_z[0] + 0.001)
    led.add(hl, "bb_led")
    hl.free()

    # ---- shelves + their contents
    items = _empty(name + ".items", coll, root)
    for bi, b in enumerate(bays):
        x0, x1 = xs[bi] + up_w / 2 + 0.002, xs[bi + 1] - up_w / 2 - 0.002
        if bi == 0:
            x0 = xs[0] + up_w + 0.002
        if bi == len(bays) - 1:
            x1 = xs[-1] - up_w - 0.002
        brng = random.Random(seed * 100 + bi)
        for (zt, content) in b.get("shelves", []):
            if use_wc:
                _shelf(J, x0, x1, zt, shelf_d, shelf_t, brng, True)
            else:
                sb = box(x0, x1, 0.004, shelf_d, zt - shelf_t, zt, 0.0015, 2)
                acc.add(sb, "bb_handle_walnut")
                sb.free()
            # LED channel: black aluminium channel with an opal diffuser, 30 mm back from the nose
            ch = box(x0 + 0.01, x1 - 0.01, shelf_d - 0.045, shelf_d - 0.028, zt - shelf_t - 0.009, zt - shelf_t,
                     0.0006, 1)
            acc.add(ch, "bb_black_steel")
            ch.free()
            df = box(x0 + 0.012, x1 - 0.012, shelf_d - 0.0425, shelf_d - 0.0305, zt - shelf_t - 0.0098,
                     zt - shelf_t - 0.0088)
            led.add(df, "bb_led")
            df.free()
            if content.startswith("books") and books:
                book_run(x0 + 0.01, x1 - 0.01, zt, shelf_d - 0.02, shelf_d - 0.04, coll, items, brng,
                         name="bb_books_%d_%d" % (bi, int(zt * 100)),
                         h_range=(0.17, min(0.29, (header_z[0] - zt - 0.06) if zt > 2.4 else 0.29)))
            elif content in ("liquor", "liquor2") and bottles:
                if content == "liquor2":
                    bottle_row(x0 + 0.02, x1 - 0.02, zt, shelf_d * 0.34, coll, items, brng, ("spirit",), 0.004)
                    bottle_row(x0 + 0.06, x1 - 0.03, zt, shelf_d * 0.70, coll, items, brng, ("spirit",), 0.02)
                else:
                    bottle_row(x0 + 0.02, x1 - 0.02, zt, shelf_d * 0.55, coll, items, brng, ("spirit",), 0.01)
            elif content == "wine" and bottles:
                nwb = max(2, int((x1 - x0) / 0.15))
                for i in range(nwb):
                    xx = x0 + (x1 - x0) * (i + 0.5) / nwb
                    bottle((xx, shelf_d * 0.55, zt), brng.uniform(-0.15, 0.15), coll, cat="wine",
                           recipe=brng.randrange(len(RECIPES["wine"])), parent=items)
            elif content == "rocks" and glassware:
                ng = max(2, int((x1 - x0) / 0.20))
                for i in range(ng):
                    xx = x0 + (x1 - x0) * (i + 0.5) / ng
                    rocks_glass((xx, shelf_d * 0.55, zt + 0.0905), 0.0, coll, upside_down=True, parent=items)
            elif content == "stem_rack" and glassware:
                zr = zt - shelf_t - 0.01
                ra = Acc()
                rxs, pitch = stemware_rack(ra, x0 + 0.02, x1 - 0.02, zr, 0.03, shelf_d - 0.05)
                ra.finish("bb_stem_rack_%d" % bi, coll, items, smooth=0)
                for xc in rxs:
                    for yy in [0.075 + 0.087 * i for i in range(int((shelf_d - 0.10) / 0.087) + 1)]:
                        if brng.random() < 0.9:
                            wine_glass((xc + brng.uniform(-0.002, 0.002), yy, zr - 0.023), brng.uniform(0, TAU),
                                       coll, upside_down=True, parent=items)
        # ---- counter items
        cx0, cx1 = xs[bi] + 0.04, xs[bi + 1] - 0.04
        cur = cx0
        for it in b.get("counter", []):
            if it == "riser":
                rw = min(cx1 - cur, 0.95)
                rs = Acc()
                for k, (dz, y0r, y1r) in enumerate([(0.06, 0.02, 0.26), (0.12, 0.02, 0.15)]):
                    st = box(cur, cur + rw, y0r, y1r, counter_h, counter_h + dz, 0.0025, 2)
                    rs.add(st, "bb_black_steel")
                    st.free()
                    ln = box(cur + 0.01, cur + rw - 0.01, y1r + 0.0002, y1r + 0.0012, counter_h + dz - 0.012,
                             counter_h + dz - 0.004)
                    led.add(ln, "bb_led")
                    ln.free()
                rs.finish("bb_riser_%d" % bi, coll, items, smooth=0)
                if bottles:
                    bottle_row(cur + 0.01, cur + rw - 0.01, counter_h + 0.12, 0.085, coll, items, brng, ("spirit",),
                               0.006)
                    bottle_row(cur + 0.03, cur + rw - 0.02, counter_h + 0.06, 0.205, coll, items, brng, ("spirit",),
                               0.012, pourer_p=0.35)
                    bottle_row(cur + 0.02, cur + rw - 0.02, counter_h, 0.33, coll, items, brng, ("spirit",), 0.03,
                               pourer_p=0.6)
                cur += rw + 0.04
            elif it == "rocks" and glassware:
                for i in range(3):
                    for j in range(2):
                        rocks_glass((cur + 0.06 + i * 0.095, 0.16 + j * 0.095, counter_h + 0.0905), 0.0, coll,
                                    upside_down=True, parent=items)
                cur += 0.32
            elif it == "bar_mat":
                bmz = Acc()
                bm_ = box(cur, min(cx1, cur + 0.45), 0.08, 0.38, counter_h, counter_h + 0.006, 0.002, 2)
                bmz.add(bm_, "bb_rubber")
                bm_.free()
                xx = cur + 0.01
                while xx < min(cx1, cur + 0.45) - 0.01:
                    rib = box(xx, xx + 0.004, 0.09, 0.37, counter_h + 0.006, counter_h + 0.009, 0.0008, 1)
                    bmz.add(rib, "bb_rubber")
                    rib.free()
                    xx += 0.009
                bmz.finish("bb_bar_mat_%d" % bi, coll, items, smooth=0)
                cur = min(cx1, cur + 0.47)
            elif it == "taps":
                tap_manifold(((xs[bi] + xs[bi + 1]) / 2 - 0.0, 0.0, 1.30), 0.0, coll, seed + bi,
                             length=min(0.62, xs[bi + 1] - xs[bi] - 0.2), parent=items, drip_z=counter_h)
            elif it == "dispenser":
                wdw = 0.42
                xx = cur if b.get("counter", [None])[0] == "dispenser" else max(cur, cx1 - wdw - 0.02)
                if "taps" in b.get("counter", []):
                    xx = cx1 - wdw - 0.02
                wine_dispenser((xx, 0.02, counter_h), 0.0, coll, seed + 30 + bi, parent=items)
                cur = xx + wdw + 0.04
            elif it == "pos":
                pos_terminal((cur + 0.18, 0.32, counter_h), 0.25, coll, parent=items)
                cur += 0.45
            elif it == "jars":
                garnish_jar((cur + 0.07, 0.40, counter_h), 0.0, coll, seed + 7, "olive", parent=items)
                garnish_jar((cur + 0.20, 0.42, counter_h), 0.0, coll, seed + 8, "cherry", parent=items)
                cur += 0.3
        if b.get("tv"):
            tvd = b["tv"]
            tv(((xs[bi] + xs[bi + 1]) / 2, 0.008, tvd["zc"]), 0.0, coll, diag_in=tvd.get("diag", 55),
               image=tvd["image"], parent=items)

    if use_wc:
        J.finish(name + ".oak", coll, smooth_angle=35.0, parent=root)
    acc.finish(name + ".structure", coll, root, smooth=35)
    led.finish(name + ".led", coll, root, smooth=0)
    # ---- left tile wall (window end)
    if left_tile_w > 0:
        tile_wall((xb1, 0, 0), 0.0, coll, seed + 1, left_tile_w, H + 0.05, parent=root, name="bb_tile_left")
    root["bb_length"] = xb1 + left_tile_w
    root["bb_bays_x"] = xs
    return root
