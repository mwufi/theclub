"""woodcraft.py - Q3 "wood craft": slats, lattice and millwork as real joinery (drop-in builders).

What changes versus the v1 library
----------------------------------
* Every wood piece is real geometry with eased (rounded) arrises, and carries its OWN grain frame:
  mesh attributes `wc_grain` (face-corner vector: along-grain, across-grain, depth into the board, metres),
  `wc_piece` (face float: per-piece random -> its own log/figure/tone), `wc_end` (face float: 1 on end grain)
  and `wc_dir` (face vector: grain direction, object space -> anisotropic sheen along the grain).
  The wood shaders (wc_*) read those, so grain follows each member, wraps continuously round waterfall mitres,
  edge banding runs along its edge, and cut ends show real end grain (rings + open pores, darker, rougher).
* slat_wall(): veneered-MDF slats with 1.5 mm rounded front arrises, veneer wrap (0.6 mm rim) and MDF core
  visible on cut ends, per-panel joint stagger, micro twist/offset per slat (breaks up reflections), black
  needle-punched PET acoustic felt (sheen + fibre bump) behind.
* lattice_wall(): same irregular pattern as architecture.lattice_pattern, but collinear pieces are merged into
  continuous members that are JOINTED: half-laps where members cross (front layer = rails/stiles, then longer
  diagonals), mitres where two members end at one point, scribed butt (T) joints where a member ends on another.
  No overlapping/z-fighting volumes. Satin lacquer = clear coat layer over the wood.
* desk_workstation(): waterfall desk, top and legs 45-degree mitred with continuous wrapped grain, edge-banded
  long edges, modesty panel with shadow-gap reveal, legs on hidden glides with 3 mm shadow line, grommet.
* credenza_counter(): carcass from banded panels, 3 mm door gaps, shelf-pin holes (32 mm system), shelves on
  pins with clearance, toe kick, angled end door, waste flap, pull + lock; vertical sequence-matched door veneer.

Public API (signatures of the v1 builders kept; extra keyword params added):
    import woodcraft as WC
    WC.install()     # routes architecture.slat_wall / lattice_wall and assets desk_workstation /
                     # credenza_counter to these builders (build_room_measured() then uses them)
    WC.slat_wall(path, height, ...) -> (backing_obj, slats_obj)
    WC.lattice_wall(p0, p1, ...)    -> root Empty (children: '<name>.members', '<name>.moss')
    WC.desk_workstation(...), WC.credenza_counter(...)  (via assets.build after install())
    WC.material(name)  # wc_slat_oak, wc_lattice_teak, wc_desk_walnut, wc_cabinet_oak, wc_felt_black, wc_mdf
"""
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix

import materials as M
import architecture as ARCH

TAU = 2 * math.pi

# ==========================================================================================================
# materials
# ==========================================================================================================
WOOD_PRESETS = {
    # IMG_4974 / 4973: honey oak veneer slats, strong slat-to-slat tone variation (light sap .. dark brown)
    "wc_slat_oak": dict(light="ccae68", dark="836437", ring=65, ring_c=0.45, fig_c=0.4, pore=0.38, cathedral=0.55,
                        pith=0.035, tone=0.10, hue=0.015, streak=0.22, knot=0.10, rough=0.46, coat=0.6,
                        coat_rough=0.34, slat_var=1.0, aniso=0.25),
    # IMG_4965: saturated orange honey satin members
    "wc_lattice_teak": dict(light="81572b", dark="5a3717", ring=75, ring_c=0.38, fig_c=0.32, pore=0.26,
                            cathedral=0.35, pith=0.07, tone=0.10, hue=0.012, streak=0.0, knot=0.0, rough=0.42,
                            coat=1.0, coat_rough=0.22, slat_var=0.25, aniso=0.3),
    # IMG_4969/4970: taupe-brown walnut-look veneer, fine straight grain
    "wc_desk_walnut": dict(light="63412b", dark="3e2616", ring=110, ring_c=0.45, fig_c=0.3, pore=0.4,
                           cathedral=0.6, pith=0.07, tone=0.05, hue=0.01, streak=0.0, knot=0.0, rough=0.40,
                           coat=1.0, coat_rough=0.24, slat_var=0.15, aniso=0.3),
    # IMG_4973: warm orange rift oak veneer (credenza)
    "wc_cabinet_oak": dict(light="bd8a56", dark="7e5736", ring=130, ring_c=0.38, fig_c=0.3, pore=0.3,
                           cathedral=0.15, pith=0.09, tone=0.07, hue=0.012, streak=0.0, knot=0.0, rough=0.42,
                           coat=1.0, coat_rough=0.26, slat_var=0.2, aniso=0.3),
}


def _attr(t, name):
    nd = t.node("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=name)
    return nd


def _wood(name, light, dark, ring, ring_c, fig_c, pore, cathedral, pith, tone, hue, streak, knot, rough, coat,
          coat_rough, slat_var, aniso):
    m, t, b, out = M._new_material(name)
    g = _attr(t, "wc_grain").outputs["Vector"]
    pid = _attr(t, "wc_piece").outputs["Fac"]
    end = _attr(t, "wc_end").outputs["Fac"]
    gdir = _attr(t, "wc_dir").outputs["Vector"]
    seed = t.value("seed", 0.0)
    r1, r2, r3 = t.rand3(t.comb(t.mul(pid, 1000.0), 3.0, 0.0), w=seed)
    lc = t.rgb("light_color", M.srgb(light))
    dc = t.rgb("dark_color", M.srgb(dark))
    wood = t.group("SFO_WoodGrain", Vector=g, Light_Color=lc, Dark_Color=dc, Ring_Density=ring,
                   Ring_Contrast=ring_c, Figure_Contrast=fig_c, Pore_Strength=pore,
                   Seed=t.add(seed, t.mul(pid, 97.0)), Cathedral=t.value("cathedral", cathedral), Pith_Depth=pith,
                   Board_Tone_Variation=t.value("tone_variation", tone), Board_Hue_Variation=hue,
                   Streak_Amount=t.value("streak_amount", streak), Knot_Amount=t.value("knot_amount", knot),
                   Streak_Color=M.srgb("3e2412"))
    wood.name = wood.label = "Wood Grain (params)"
    col = wood.outputs["Color"]
    # per-piece variation: brightness, a warm/orange drift and occasional pale sapwood pieces
    sv = t.value("piece_variation", slat_var)
    var = t.add(t.mul(t.sub(r1, 0.5), 0.5), t.mul(t.sub(r2, 0.5), 0.2))
    col = t.scalec(col, t.add(1.0, t.mul(var, sv)))
    warm = t.mixc(0.5, col, M.srgb("a8622a"), blend="MULTIPLY")
    col = t.mixc(t.mul(t.mul(r2, 0.45), sv), col, warm)
    pale = t.mixc(0.35, col, M.srgb("d8b88c"))
    col = t.mixc(t.mul(t.math("GREATER_THAN", r3, 0.88), sv), col, pale)
    # end grain: open vessels soak up finish -> darker, rougher, almost no coat build
    endc = t.scalec(t.mixc(0.25, col, M.srgb("4a2c16"), blend="MULTIPLY"), 0.85)
    col = t.mixc(end, col, endc)
    h = wood.outputs["Height"]
    eh, _ = t.noise(t.mul(g, 1.0), scale=2500.0, detail=1.0, rough=0.5, w=seed)
    P = M.P
    P(b, Base_Color=col)
    P(b, Roughness=t.lerp(t.add(t.value("roughness", rough), t.mul(h, -0.08)), 0.78, end))
    P(b, Normal=t.bump(t.add(t.mul(h, 0.00016), t.mul(t.mul(eh, end), 0.00025))))
    # satin lacquer: clear coat with a slight orange-peel, sinking into the pores
    peel, _ = t.noise(t.mul(g, 1.0), scale=180.0, detail=2.0, rough=0.5, w=t.add(seed, 5.0))
    P(b, Coat_Weight=t.mul(t.value("coat", coat), t.sub(1.0, t.mul(end, 0.7))),
      Coat_Roughness=t.value("coat_roughness", coat_rough), Coat_IOR=1.5)
    P(b, Coat_Normal=t.bump(t.add(t.mul(h, 0.00006), t.mul(peel, 0.00002))))
    # anisotropic sheen along the grain (chatoyance)
    vt = t.node("ShaderNodeVectorTransform", vector_type="VECTOR", convert_from="OBJECT", convert_to="WORLD")
    t.set(vt.inputs[0], gdir)
    P(b, Anisotropic=t.value("anisotropy", aniso), Tangent=vt.outputs[0])
    m.diffuse_color = M.srgb(light)
    return m


def _felt(name):
    """Needle-punched black PET acoustic felt: fibre sheen, fibre-scale bump, pressed mottling."""
    m, t, b, out = M._new_material(name)
    tc = t.node("ShaderNodeTexCoord")
    p = tc.outputs["Object"]
    f1, _ = t.noise(p, scale=900.0, detail=6.0, rough=0.7, dist=1.5)
    f2, _ = t.noise(p, scale=2600.0, detail=3.0, rough=0.6, dist=2.0)
    mot, _ = t.noise(p, scale=14.0, detail=3.0, rough=0.6)
    fib = t.add(t.mul(f1, 0.6), t.mul(f2, 0.4))
    v = t.add(0.012, t.mul(t.sub(mot, 0.5), 0.006))
    col = t.comb(v, v, t.mul(v, 1.05))
    M.P(b, Base_Color=col, Roughness=0.95, Specular_IOR_Level=0.25, Sheen_Weight=0.35, Sheen_Roughness=0.45,
        Sheen_Tint=(0.3, 0.3, 0.32, 1.0))
    M.P(b, Normal=t.bump(t.mul(fib, 0.0004), strength=0.8))
    m.diffuse_color = (0.012, 0.012, 0.013, 1)
    return m


def _mdf(name):
    """Raw MDF core (seen on slat cut ends): brown, matte, fine fibre speckle."""
    m, t, b, out = M._new_material(name)
    tc = t.node("ShaderNodeTexCoord")
    n1, _ = t.noise(tc.outputs["Object"], scale=3000.0, detail=2.0, rough=0.6)
    n2, _ = t.noise(tc.outputs["Object"], scale=200.0, detail=2.0, rough=0.5)
    col = t.mixc(t.add(t.mul(n1, 0.5), t.mul(n2, 0.3)), M.srgb("5c3f26"), M.srgb("8a6646"))
    M.P(b, Base_Color=col, Roughness=0.85, Normal=t.bump(t.mul(n1, 0.00008)))
    m.diffuse_color = M.srgb("7a5a3c")
    return m


def _hole(name):
    m, t, b, out = M._new_material(name)
    M.P(b, Base_Color=(0.02, 0.014, 0.01, 1), Roughness=0.9)
    return m


_MAT_FNS = {"wc_felt_black": _felt, "wc_mdf": _mdf, "wc_hole": _hole}


def material(name):
    """wc_* materials (built once). Other names fall through to materials.get()."""
    mt = bpy.data.materials.get(name)
    if mt is not None:
        return mt
    if name in WOOD_PRESETS:
        mt = _wood(name, **WOOD_PRESETS[name])
    elif name in _MAT_FNS:
        mt = _MAT_FNS[name](name)
    else:
        return M.get(name)
    mt.name = name
    return mt


# ==========================================================================================================
# joinery mesh builder: pieces in their own frames, attributes written per corner / face
# ==========================================================================================================
class Grain:
    """Maps a piece-local point/normal to wood attributes. along/across/depth are local axis indices (0..2);
    `depth_ref`: local coordinate of the board's show face along the depth axis (depth = |p - ref|).
    `along_fn` optional callable(p) -> along coordinate (for wrapped grain). `bands`: dict axis->(along_axis,
    piece_offset) : faces whose normal is mainly along `axis` are edge banding with grain along `along_axis`."""

    def __init__(self, along=0, across=1, depth=2, depth_ref=0.0, along_fn=None, bands=None, end_thresh=0.6,
                 offset=(0.0, 0.0, 0.0)):
        self.a, self.c, self.d = along, across, depth
        self.ref = depth_ref
        self.along_fn = along_fn
        self.bands = bands or {}
        self.end_thresh = end_thresh
        self.off = offset

    def __call__(self, p, n):
        na = [abs(n[0]), abs(n[1]), abs(n[2])]
        for ax, (al, poff) in self.bands.items():
            if na[ax] > 0.7:
                o = [0, 1, 2]
                o.remove(ax)
                o.remove(al)
                vec = (p[al] + self.off[0], p[o[0]] + self.off[1], 0.0006)
                dirv = [0.0, 0.0, 0.0]
                dirv[al] = 1.0
                return vec, 0.0, poff, dirv
        along = self.along_fn(p) if self.along_fn else p[self.a]
        vec = (along + self.off[0], p[self.c] + self.off[1], abs(p[self.d] - self.ref) + self.off[2])
        dirv = [0.0, 0.0, 0.0]
        dirv[self.a] = 1.0
        end = 1.0 if na[self.a] > self.end_thresh and not self.along_fn else 0.0
        return vec, end, 0.0, dirv


class Joinery:
    def __init__(self):
        self.v, self.f, self.fm, self.cg, self.fp, self.fe, self.fd = [], [], [], [], [], [], []
        self.mats = []

    def _mi(self, name):
        mt = material(name)
        if mt not in self.mats:
            self.mats.append(mt)
        return self.mats.index(mt)

    def add_bm(self, bm, matrix, grain, mat, piece, mat_fn=None):
        """Append bmesh `bm` (piece-local coords) placed by `matrix`; grain: Grain; piece: float seed.
        mat_fn(face_center_local, normal_local) -> material name or None (default `mat`)."""
        bm.normal_update()
        base = len(self.v)
        idx = {}
        for i, vv in enumerate(bm.verts):
            idx[vv] = base + i
            self.v.append(tuple(matrix @ vv.co))
        rot = matrix.to_3x3()
        mirror = matrix.determinant() < 0
        for f in bm.faces:
            n = f.normal
            mname = mat
            if mat_fn is not None:
                mname = mat_fn(f.calc_center_median(), n) or mat
            loops = list(f.loops)[::-1] if mirror else list(f.loops)
            self.f.append(tuple(idx[l.vert] for l in loops))
            self.fm.append(self._mi(mname))
            e_tot, p_off, dirv = 0.0, 0.0, (1, 0, 0)
            for l in loops:
                vec, e, po, dirv = grain(l.vert.co, n)
                self.cg.extend(vec)
                e_tot, p_off = e, po
            self.fp.append((piece + p_off) % 1.0)
            self.fe.append(e_tot)
            dw = rot @ Vector(dirv)
            if dw.length > 0:
                dw.normalize()
            self.fd.extend(tuple(dw))

    def add_mesh(self, me, matrix, grain, mat, piece, mat_fn=None):
        bm = bmesh.new()
        bm.from_mesh(me)
        self.add_bm(bm, matrix, grain, mat, piece, mat_fn)
        bm.free()

    def finish(self, name, collection=None, smooth_angle=35.0, parent=None):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        for mt in self.mats:
            me.materials.append(mt)
        me.polygons.foreach_set("material_index", self.fm)
        a = me.attributes.new("wc_grain", "FLOAT_VECTOR", "CORNER")
        a.data.foreach_set("vector", self.cg)
        a = me.attributes.new("wc_piece", "FLOAT", "FACE")
        a.data.foreach_set("value", self.fp)
        a = me.attributes.new("wc_end", "FLOAT", "FACE")
        a.data.foreach_set("value", self.fe)
        a = me.attributes.new("wc_dir", "FLOAT_VECTOR", "FACE")
        a.data.foreach_set("vector", self.fd)
        me.update()
        me.shade_smooth()
        try:
            me.set_sharp_from_angle(angle=math.radians(smooth_angle))
        except Exception:
            pass
        ob = bpy.data.objects.new(name, me)
        if collection is None:
            collection = bpy.context.scene.collection
        collection.objects.link(ob)
        if parent is not None:
            ob.parent = parent
        return ob


# ---------------------------------------------------------------------------------------------- primitives
def bm_box(x0, x1, y0, y1, z0, z1):
    bm = bmesh.new()
    mx = Matrix.LocRotScale(Vector(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)), None,
                            Vector((x1 - x0, y1 - y0, z1 - z0)))
    bmesh.ops.create_cube(bm, size=1.0, matrix=mx)
    return bm


def bm_prism(poly, z0, z1, axis="z"):
    """Extrude 2D polygon `poly` (CCW) from z0..z1 along local axis. axis 'z': poly in (x,y); 'y': poly in
    (x,z) extruded along y; 'x': poly in (y,z) extruded along x."""
    def P3(a, b, h):
        if axis == "z":
            return (a, b, h)
        if axis == "y":
            return (a, h, b)
        return (h, a, b)
    bm = bmesh.new()
    lo = [bm.verts.new(P3(p[0], p[1], z0)) for p in poly]
    hi = [bm.verts.new(P3(p[0], p[1], z1)) for p in poly]
    n = len(poly)
    bm.faces.new(lo[::-1])
    bm.faces.new(hi)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bm.normal_update()
    # consistent outward normals whatever the axis handedness
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def ease(bm, width=0.0012, segments=2, angle=30.0):
    """Round over every sharp edge (eased arris)."""
    bm.normal_update()
    edges = [e for e in bm.edges if len(e.link_faces) == 2 and
             e.link_faces[0].normal.angle(e.link_faces[1].normal, 0.0) > math.radians(angle)]
    if edges and width > 0:
        bmesh.ops.bevel(bm, geom=edges, offset=width, offset_type="OFFSET", segments=segments, profile=0.5,
                        affect="EDGES", clamp_overlap=True)
    return bm


def _frame(o, X, Y, Z):
    return Matrix(((X[0], Y[0], Z[0], o[0]), (X[1], Y[1], Z[1], o[1]), (X[2], Y[2], Z[2], o[2]), (0, 0, 0, 1)))


# ==========================================================================================================
# SLAT WALL
# ==========================================================================================================
def _slat_profile(w, d, r, seg=3, inset=0.0):
    """Slat cross-section (x across, y depth; y=0 back on the felt, y=-d front), rounded FRONT arrises,
    square back corners. `inset` shrinks front + sides (veneer inner line); back stays at y=0. CCW in (x,y)."""
    hw = w / 2 - inset
    dd = d - inset
    rr = max(1e-5, r - inset)
    pts = [(-hw, 0.0)]
    # left side down to front-left round
    c = (-hw + rr, -dd + rr)
    for k in range(seg + 1):
        a = math.pi + (math.pi / 2) * k / seg          # 180 -> 270 deg
        pts.append((c[0] + rr * math.cos(a), c[1] + rr * math.sin(a)))
    c = (hw - rr, -dd + rr)
    for k in range(seg + 1):
        a = 1.5 * math.pi + (math.pi / 2) * k / seg     # 270 -> 360
        pts.append((c[0] + rr * math.cos(a), c[1] + rr * math.sin(a)))
    pts.append((hw, 0.0))
    # orientation: make CCW
    if ARCH.signed_area(pts) < 0:
        pts = pts[::-1]
    return pts


def _slat_bm(w, d, z0, z1, r, veneer_t, seg=3, cap0=True, cap1=True, end_bevel=0.0008):
    """One slat piece from z0..z1 in slat-local coords. Returns (bm, set_of_core_face_centres)."""
    outer = _slat_profile(w, d, r, seg)
    bm = bmesh.new()
    n = len(outer)
    # end chamfer: the ring at the very end is pulled in slightly (sanded edge)
    eb = end_bevel

    endp = _slat_profile(w, d, r, seg, inset=eb * 0.5)      # sanded end: arris eased by half a mm
    inner = _slat_profile(w, d, r, seg, inset=eb * 0.5 + veneer_t)

    def ring(prof, z):
        return [bm.verts.new((x, y, z)) for (x, y) in prof]
    rings = []
    if cap0:
        rings.append(ring(endp, z0))
        rings.append(ring(outer, z0 + eb))
    else:
        rings.append(ring(outer, z0))
    if cap1:
        rings.append(ring(outer, z1 - eb))
        rings.append(ring(endp, z1))
    else:
        rings.append(ring(outer, z1))
    for ra, rb in zip(rings[:-1], rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((ra[i], ra[j], rb[j], rb[i]))
    core = []

    def cap(r_out, z, top):
        r_in = [bm.verts.new((x, y, z)) for (x, y) in inner]
        for i in range(n):
            j = (i + 1) % n
            # skip the back edge (both points on y == 0): no veneer on the back
            if abs(outer[i][1]) < 1e-9 and abs(outer[j][1]) < 1e-9:
                continue
            q = (r_out[i], r_out[j], r_in[j], r_in[i])
            bm.faces.new(q if top else q[::-1])
        f = bm.faces.new(r_in if top else r_in[::-1])
        core.append(f)
    if cap0:
        cap(rings[0], z0, False)
    if cap1:
        cap(rings[-1], z1, True)
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm, core


def slat_wall(path, height, slat_w=0.040, gap=0.020, depth=0.021, z0=0.0, backing_t=0.018,
              slat_material="wc_slat_oak", backing_material="metal_black", felt_material="wc_felt_black",
              joint_z=None, joint_gap=0.003, start_offset=None, bevel=0.0015, name="slatwall", collection=None,
              veneer_t=0.0006, panel_slats=10, joint_stagger=0.006, twist_deg=0.35, wobble=0.0004, seed=7,
              core_material="wc_mdf"):
    """Acoustic slat wall along any plan path (interior LEFT), real joinery version.
    Same call/return as architecture.slat_wall: (backing_obj, slats_obj). `bevel` = arris radius of the slat
    front edges. Slats are veneered MDF: veneer wraps front+sides (`veneer_t`), cut ends show the veneer rim
    and the MDF core. Slats are grouped in factory panels of `panel_slats` whose horizontal joint height is
    staggered by up to +-joint_stagger; each slat gets a tiny twist / proud offset (`twist_deg`, `wobble`)."""
    if slat_material == "wood_slat_oak":
        slat_material = "wc_slat_oak"
    rng = random.Random(seed + int(1000 * (path[0][0] + 3 * path[0][1])))
    L = ARCH.polyline_length(path)
    pitch = slat_w + gap
    n = int((L - slat_w) // pitch) + 1
    if start_offset is None:
        start_offset = (L - (n - 1) * pitch) / 2
    # ---- backing: felt face + black substrate (same footprint as v1)
    material(felt_material)
    _orig = ARCH._mat
    ARCH._mat = lambda nm: material(nm)
    mb = ARCH.MB()
    front = ARCH.offset_polyline(path, backing_t)
    mb.ribbon(front, z0, z0 + height, felt_material)
    mb.ribbon(path, z0, z0 + height, backing_material, flip=True)
    for p, q in ((path[0], front[0]), (path[-1], front[-1])):
        mb.face([(p[0], p[1], z0), (q[0], q[1], z0), (q[0], q[1], z0 + height), (p[0], p[1], z0 + height)],
                felt_material)
    for i in range(len(path) - 1):
        a, b, c, d_ = path[i], path[i + 1], front[i + 1], front[i]
        mb.face([(a[0], a[1], z0 + height), (b[0], b[1], z0 + height), (c[0], c[1], z0 + height),
                 (d_[0], d_[1], z0 + height)], backing_material)
    try:
        back = mb.finish(f"{name}.backing", collection)
    finally:
        ARCH._mat = _orig
    back["sfo_kind"] = "slat_wall_backing"
    # ---- slats
    J = Joinery()
    zt = z0 + height
    core_cache = {}
    panel_j = {}
    for i in range(n):
        s = start_offset + i * pitch
        p, t = ARCH.point_at(path, s)
        nn = ARCH.left_normal(t)
        o = p + nn * backing_t
        X = Vector((t.x, t.y, 0))
        Y = Vector((-nn.x, -nn.y, 0))
        tw = math.radians(rng.uniform(-twist_deg, twist_deg))
        Xr = X * math.cos(tw) + Y * math.sin(tw)
        Yr = -X * math.sin(tw) + Y * math.cos(tw)
        off = Y * (-rng.uniform(0, wobble))
        fr = _frame(Vector((o.x, o.y, 0)) + off, Xr, Yr, Vector((0, 0, 1)))
        pid = i // max(1, panel_slats)
        if pid not in panel_j:
            panel_j[pid] = rng.uniform(-joint_stagger, joint_stagger)
        segs = [(z0, zt)]
        if joint_z is not None and z0 < joint_z < zt:
            jz = joint_z + panel_j[pid] + rng.uniform(-0.0008, 0.0008)
            segs = [(z0, jz - joint_gap / 2), (jz + joint_gap / 2, zt)]
        for k, (za, zb) in enumerate(segs):
            bm, core = _slat_bm(slat_w, depth, za, zb, bevel, veneer_t)
            core_set = set(core)
            piece = rng.random()
            # grain: along = z (vertical), across = x, depth from the front face (y = -depth)
            g = Grain(along=2, across=0, depth=1, depth_ref=-depth, end_thresh=0.6,
                      offset=(rng.uniform(0, 5), 0.0, 0.0))
            # material per face: MDF core on cut ends, veneer elsewhere
            bm.faces.index_update()
            cores = {f.index for f in core_set}
            cnt = [0]                                # add_bm walks faces in index order

            def mf(c, nrm, _cores=cores, _cnt=cnt):
                k_ = _cnt[0]
                _cnt[0] += 1
                return core_material if k_ in _cores else None
            J.add_bm(bm, fr, g, slat_material, piece, mat_fn=mf)
            bm.free()
    slats = J.finish(f"{name}.slats", collection, smooth_angle=50.0)
    slats["sfo_kind"] = "slat_wall_slats"
    slats["sfo_slat_count"] = n
    return back, slats


# ==========================================================================================================
# LATTICE
# ==========================================================================================================
def _merge_segments(segs, tol=1e-5):
    """Merge collinear segments of the same kind that share an endpoint into continuous members."""
    segs = [[tuple(a), tuple(b), k] for (a, b, k) in segs]
    changed = True
    while changed:
        changed = False
        for i in range(len(segs)):
            for j in range(i + 1, len(segs)):
                a0, a1, ka = segs[i]
                b0, b1, kb = segs[j]
                if ka != kb:
                    continue
                da = Vector((a1[0] - a0[0], a1[1] - a0[1]))
                db = Vector((b1[0] - b0[0], b1[1] - b0[1]))
                if da.length < 1e-9 or db.length < 1e-9:
                    continue
                if abs(da.normalized().cross(db.normalized())) > 1e-4:
                    continue
                pts = None
                for (p, q, r, s_) in ((a0, a1, b0, b1), (a0, a1, b1, b0), (a1, a0, b0, b1), (a1, a0, b1, b0)):
                    if math.hypot(q[0] - r[0], q[1] - r[1]) < tol:
                        pts = (p, s_)
                        break
                if pts is None:
                    continue
                # collinear check of the far point
                dv = Vector((pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]))
                if abs(dv.normalized().cross(da.normalized())) > 1e-4:
                    continue
                segs[i] = [pts[0], pts[1], ka]
                del segs[j]
                changed = True
                break
            if changed:
                break
    return [(tuple(a), tuple(b), k) for a, b, k in segs]


def _member_frames(segs, w):
    out = []
    for (a, b, kind) in segs:
        A_ = Vector(a)
        B_ = Vector(b)
        e = (B_ - A_)
        L = e.length
        e.normalize()
        c = Vector((-e.y, e.x))
        out.append(dict(a=A_, b=B_, e=e, c=c, L=L, kind=kind))
    return out


def _prio(m):
    base = {"stile": 4.0, "rail": 3.0, "diag": 1.0}[m["kind"]]
    return base + min(m["L"], 5.0) * 0.1


def _plan_joints(mem, w):
    """For every member, a list of cuts in WALL coords: ('half', poly, side) side 'front'|'back' layer removed,
    or ('plane', point, normal) remove the half-space (p-point).normal > 0."""
    cuts = [[] for _ in mem]
    tol_end = 0.55 * w
    for i in range(len(mem)):
        for j in range(i + 1, len(mem)):
            A_, B_ = mem[i], mem[j]
            den = A_["e"].cross(B_["e"])
            if abs(den) < 1e-6:
                continue
            d = B_["a"] - A_["a"]
            ta = d.cross(B_["e"]) / den
            tb = d.cross(A_["e"]) / den
            if not (-tol_end <= ta <= A_["L"] + tol_end and -tol_end <= tb <= B_["L"] + tol_end):
                continue
            P = A_["a"] + A_["e"] * ta
            a_end = ta < tol_end or ta > A_["L"] - tol_end
            b_end = tb < tol_end or tb > B_["L"] - tol_end
            # outgoing directions from the joint
            dA = A_["e"] if ta < A_["L"] / 2 else -A_["e"]
            dB = B_["e"] if tb < B_["L"] / 2 else -B_["e"]
            if a_end and b_end:
                bis = dA + dB
                if bis.length < 1e-4:
                    bis = Vector((-dA.y, dA.x))
                bis.normalize()
                mB = dB - bis * dB.dot(bis)
                mA = dA - bis * dA.dot(bis)
                if mB.length < 1e-6:
                    mB, mA = -dA, -dB
                cuts[i].append(("plane", P, mB.normalized()))
                cuts[j].append(("plane", P, mA.normalized()))
            elif a_end:          # A ends on B: scribe A to B's near edge
                cB = B_["c"] if (A_["a"] + A_["e"] * (A_["L"] / 2) - P).dot(B_["c"]) > 0 else -B_["c"]
                Q = B_["a"] + B_["e"] * tb + cB * (w / 2)
                cuts[i].append(("plane", Q, -cB))
            elif b_end:
                cA = A_["c"] if (B_["a"] + B_["e"] * (B_["L"] / 2) - P).dot(A_["c"]) > 0 else -A_["c"]
                Q = A_["a"] + A_["e"] * ta + cA * (w / 2)
                cuts[j].append(("plane", Q, -cA))
            else:                # crossing: half-lap
                front, back_ = (i, j) if _prio(A_) >= _prio(B_) else (j, i)
                cuts[back_].append(("half", front, "front"))
                cuts[front].append(("half", back_, "back"))
    return cuts


def _cutter_bm(kind, data, mem, me_, w, depth, S=0.30):
    """Cutter solid in MEMBER-local coords (x along, y depth (-depth..0 = room..wall), z across)."""
    def to_local(pt):
        d = pt - me_["a"]
        return d.dot(me_["e"]), d.dot(me_["c"])
    if kind == "plane":
        Pp, nrm = data
        x0, c0 = to_local(Pp)
        nl = Vector((nrm.dot(me_["e"]), nrm.dot(me_["c"])))
        tl = Vector((-nl.y, nl.x))
        q = Vector((x0, c0))
        poly = [q - tl * S, q + tl * S, q + tl * S + nl * S, q - tl * S + nl * S]
        y0, y1 = -depth - 0.01, 0.01
    else:
        other_i, layer = data
        o = mem[other_i]
        ext = w * 0.0
        pa = o["a"] - o["e"] * ext
        pb = o["b"] + o["e"] * ext
        cc = o["c"] * (w / 2)
        quad = [pa - cc, pb - cc, pb + cc, pa + cc]
        poly = [Vector(to_local(p)) for p in quad]
        if layer == "front":
            y0, y1 = -depth - 0.01, -depth / 2
        else:
            y0, y1 = -depth / 2, 0.01
    poly2 = [(p.x, p.y) for p in poly]
    if ARCH.signed_area(poly2) < 0:
        poly2 = poly2[::-1]
    # (x, c) -> local (x, y, z=c): extrude along y
    bm = bmesh.new()
    lo = [bm.verts.new((p[0], y0, p[1])) for p in poly2]
    hi = [bm.verts.new((p[0], y1, p[1])) for p in poly2]
    bm.faces.new(lo)
    bm.faces.new(hi[::-1])
    for k in range(4):
        l2 = (k + 1) % 4
        bm.faces.new((lo[k], hi[k], hi[l2], lo[l2]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def _solver():
    try:
        md = bpy.types.BooleanModifier.bl_rna.properties["solver"]
        ids = [e.identifier for e in md.enum_items]
        return "MANIFOLD" if "MANIFOLD" in ids else "EXACT"
    except Exception:
        return "EXACT"


def lattice_wall(p0, p1, z0=0.10, z1=2.65, member_w=0.075, member_d=0.12, n_bands=3, pitch=1.0, seed=11,
                 moss_fill_ratio=0.45, drop_prob=0.0, material="wc_lattice_teak", moss_material="moss_preserved",
                 moss_depth=0.085, name="lattice", collection=None, pattern=None, ease_w=0.0018, ease_seg=3,
                 joint_gap=0.0003):
    """Irregular timber triangle lattice standing proud of a wall face (p0->p1, interior LEFT), jointed.
    Same signature/returns as architecture.lattice_wall (root Empty; children '<name>.members', '<name>.moss').
    Extra: ease_w/ease_seg (eased arrises), joint_gap (hairline at joints)."""
    if material == "wood_lattice_teak":
        material = "wc_lattice_teak"
    a, b = ARCH._v2(p0), ARCH._v2(p1)
    Lw = (b - a).length
    d = (b - a).normalized()
    n = ARCH.left_normal(d)
    hw = member_w / 2
    pat = pattern or ARCH.lattice_pattern(Lw, z0 + hw, z1 - hw, n_bands=n_bands, pitch=pitch, seed=seed,
                                          rail_drop=drop_prob, margin=hw)
    segs = _merge_segments(pat["segments"])
    mem = _member_frames(segs, member_w)
    cuts = _plan_joints(mem, member_w)
    root = ARCH._empty(name, collection, loc=(a.x, a.y, 0))
    D3, N3, U3 = Vector((d.x, d.y, 0)), Vector((n.x, n.y, 0)), Vector((0, 0, 1))
    A3 = Vector((a.x, a.y, 0))
    rng = random.Random(seed + 101)
    tmp = bpy.data.collections.new("_wc_tmp")
    bpy.context.scene.collection.children.link(tmp)
    J = Joinery()
    solver = _solver()
    ext = member_w * 1.6
    objs_to_delete = []
    work = []
    for i, m_ in enumerate(mem):
        bm = bm_box(-ext, m_["L"] + ext, -member_d, -0.0005, -hw, hw)
        me = bpy.data.meshes.new(f"_wc_m{i}")
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(f"_wc_m{i}", me)
        tmp.objects.link(ob)
        objs_to_delete.append(ob)
        for k, (kind, *data) in enumerate(cuts[i]):
            if kind == "plane":
                # small hairline: pull the cut plane back by joint_gap/2
                Pp, nrm = data
                cbm = _cutter_bm("plane", (Pp - nrm * (joint_gap / 2), nrm), mem, m_, member_w, member_d)
            else:
                cbm = _cutter_bm("half", tuple(data), mem, m_, member_w + joint_gap, member_d)
            cme = bpy.data.meshes.new(f"_wc_c{i}_{k}")
            cbm.to_mesh(cme)
            cbm.free()
            co = bpy.data.objects.new(f"_wc_c{i}_{k}", cme)
            tmp.objects.link(co)
            co.hide_render = True
            objs_to_delete.append(co)
            md = ob.modifiers.new(f"cut{k}", "BOOLEAN")
            md.operation = "DIFFERENCE"
            md.solver = solver
            md.object = co
        bv = ob.modifiers.new("ease", "BEVEL")
        bv.width = ease_w
        bv.segments = ease_seg
        bv.limit_method = "ANGLE"
        bv.angle_limit = math.radians(30)
        bv.use_clamp_overlap = True
        bv.profile = 0.5
        work.append((i, ob))
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    for i, ob in work:
        m_ = mem[i]
        ev = ob.evaluated_get(dg)
        me2 = bpy.data.meshes.new_from_object(ev)
        # member-local (x along, y depth, z across) -> world
        e3 = D3 * m_["e"].x + U3 * m_["e"].y
        c3 = D3 * m_["c"].x + U3 * m_["c"].y
        y3 = -N3
        o3 = A3 + D3 * m_["a"].x + U3 * m_["a"].y
        mat4 = _frame(o3, e3, y3, c3)
        g = Grain(along=0, across=2, depth=1, depth_ref=-member_d, end_thresh=0.55,
                  offset=(rng.uniform(0, 7), 0.0, 0.0))
        bm = bmesh.new()
        bm.from_mesh(me2)
        J.add_bm(bm, mat4, g, material, rng.random())
        bm.free()
        bpy.data.meshes.remove(me2)
    for ob in objs_to_delete:
        me = ob.data
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(me)
    bpy.data.collections.remove(tmp)
    kids = []
    J_ob = J.finish(f"{name}.members", collection, smooth_angle=40.0)
    kids.append(J_ob)
    # moss infills (unchanged from v1 so moss.py / Q4 can replace them by polygon)
    tris = list(pat["triangles"])
    rng.shuffle(tris)
    nm = int(round(moss_fill_ratio * len(tris)))
    mb = ARCH.MB()
    inset = member_w / 2 + 0.002
    for t in tris[:nm]:
        tri = ARCH.offset_polygon(t, -inset)
        poly3 = []
        for (u, z) in tri:
            p = A3 + D3 * u
            poly3.append((p.x, p.y, z))
        P0 = [Vector(p) + N3 * 0.004 for p in poly3]
        P1 = [Vector(p) + N3 * (0.004 + moss_depth) for p in poly3]
        nrm = (P1[1] - P1[0]).cross(P1[2] - P1[0])
        if nrm.dot(N3) < 0:
            P0, P1 = P0[::-1], P1[::-1]
        mb.face(P1, moss_material)
        for k in range(3):
            j = (k + 1) % 3
            mb.face([P0[k], P0[j], P1[j], P1[k]], moss_material)
    if mb.f:
        kids.append(mb.finish(f"{name}.moss", collection))
    ARCH._parent(kids, root)
    root["sfo_kind"] = "lattice_wall"
    root["sfo_moss_cells"] = nm
    root["sfo_members"] = len(mem)
    root["sfo_moss_triangles"] = [v for t in tris[:nm] for p in t for v in p]
    return root


# ==========================================================================================================
# MILLWORK: desk + credenza (assets.py-compatible builders)
# ==========================================================================================================
def _A():
    import assets as A
    return A


def _root(name):
    return _A()._root(name)


def _attach(J, name, root, smooth=35.0):
    A = _A()
    coll = A._TARGET or bpy.context.collection
    ob = J.finish(name, coll, smooth_angle=smooth)
    ob.parent = root
    return ob


def desk_workstation(w=1.5, d=0.62, h=0.74, top_t=0.05, leg_t=0.045, leg_inset=0.012, modesty_h=0.26,
                     grommet=True, grommet_pos=(0.0, 0.05), grommet_size=(0.17, 0.085), waterfall=True,
                     ease_w=0.0012, mitre_gap=0.0003, reveal=0.004, seed=3, material="wc_desk_walnut"):
    """Waterfall (parsons) desk: top + full-depth leg panels, 45-degree mitred, grain wrapping continuously
    over the mitre (one veneer leaf), edge-banded long edges, recessed modesty panel with shadow-gap reveal,
    legs on hidden glides (3 mm shadow line). waterfall=False -> legs inset `leg_inset` and `leg_t` thick."""
    A = _A()
    root = A._root("desk_workstation")
    rng = random.Random(seed)
    J = Joinery()
    t = top_t
    lift = 0.003                                   # shadow line under the legs (glides)
    hw = w / 2
    piece = rng.random()
    off = (rng.uniform(0, 3), rng.uniform(-0.05, 0.05), 0.0)
    band = {1: (0, 0.37)}                          # faces facing +-y are edge banding, grain along x

    class WGrain(Grain):
        def __call__(self, p, nrm):
            na = [abs(nrm[0]), abs(nrm[1]), abs(nrm[2])]
            if na[1] > 0.7:                    # banded edges: along x on the top, vertical on the legs
                if p[2] < h - t - 1e-4 or abs(p[0]) > hw - (h - p[2]) + 1e-4:
                    return (p[2] + off[0], p[0], 0.0006), 0.0, 0.37, [0.0, 0.0, 1.0]
                return (p[0] + off[0], p[2], 0.0006), 0.0, 0.37, [1.0, 0.0, 0.0]
            x, y, z = p
            if z >= h - t - 1e-5 and abs(x) <= hw - (h - z) + 1e-4:        # top piece (inside the mitres)
                s = h + (x + hw)
                dep = h - z
                dv = [1.0, 0.0, 0.0]
            elif x < 0:
                s = z
                dep = x + hw
                dv = [0.0, 0.0, 1.0]
            else:
                s = h + w + (h - z)
                dep = hw - x
                dv = [0.0, 0.0, 1.0]
            return (s + off[0], y + off[1], max(0.0, dep)), 0.0, 0.0, dv

    zt = h - t
    if waterfall:
        top = bm_prism([(-hw, h), (-hw + t, zt), (hw - t, zt), (hw, h)][::-1], -d / 2, d / 2, axis="y")
        legL = bm_prism([(-hw, lift), (-hw + t, lift), (-hw + t, zt - mitre_gap), (-hw, h - mitre_gap * 1.4)][::-1],
                        -d / 2, d / 2, axis="y")
        legR = bm_prism([(hw - t, lift), (hw, lift), (hw, h - mitre_gap * 1.4), (hw - t, zt - mitre_gap)][::-1],
                        -d / 2, d / 2, axis="y")
        for bmx in (top, legL, legR):
            ease(bmx, ease_w, 2)
            J.add_bm(bmx, Matrix.Identity(4), WGrain(), material, piece)
            bmx.free()
        inner = hw - t
    else:
        top = ease(bm_box(-hw, hw, -d / 2, d / 2, zt, h), ease_w, 2)
        J.add_bm(top, Matrix.Identity(4), Grain(0, 1, 2, depth_ref=h, bands=band), material, piece)
        top.free()
        for sx in (-1, 1):
            x1 = sx * (hw - leg_inset)
            x0 = x1 - sx * leg_t
            lg = ease(bm_box(min(x0, x1), max(x0, x1), -d / 2 + leg_inset, d / 2 - leg_inset, lift, zt - 0.0005),
                      ease_w, 2)
            J.add_bm(lg, Matrix.Identity(4), Grain(2, 1, 0, depth_ref=x1, bands={1: (2, 0.21)}), material,
                     rng.random())
            lg.free()
        inner = hw - leg_inset - leg_t
    # modesty panel: 18 mm, set 40 mm in from the back edge, hangs `reveal` below a black shadow-gap rail
    if modesty_h > 0:
        mt = 0.018
        yb = d / 2 - 0.04
        mp = ease(bm_box(-inner + 0.0005, inner - 0.0005, yb - mt, yb, zt - modesty_h, zt - reveal), ease_w, 2)
        J.add_bm(mp, Matrix.Identity(4), Grain(0, 2, 1, depth_ref=yb - mt), material, rng.random())
        mp.free()
        sg = bm_box(-inner + 0.001, inner - 0.001, yb - mt + 0.006, yb, zt - reveal - 0.001, zt - 0.0002)
        J.add_bm(sg, Matrix.Identity(4), Grain(), "plastic_black", 0.0)
        sg.free()
    _attach(J, "desk.wood", root)
    # hidden glides (dark) under the legs
    G = Joinery()
    for sx in (-1, 1):
        for sy in (-1, 1):
            gx = sx * (inner + (t if waterfall else leg_t) / 2)
            gb = bm_box(gx - 0.012, gx + 0.012, sy * (d / 2 - 0.05) - 0.012, sy * (d / 2 - 0.05) + 0.012, 0.0,
                        lift + 0.0005)
            G.add_bm(gb, Matrix.Identity(4), Grain(), "plastic_black", 0.0)
            gb.free()
    _attach(G, "desk.glides", root)
    if grommet:
        gx, gy = grommet_pos
        gw, gd = grommet_size
        f = 0.008
        Gm = Joinery()
        for (x0, x1, y0, y1, z0, z1) in (
                (gx - gw / 2, gx + gw / 2, gy - gd / 2, gy - gd / 2 + f, h - 0.004, h + 0.0012),
                (gx - gw / 2, gx + gw / 2, gy + gd / 2 - f, gy + gd / 2, h - 0.004, h + 0.0012),
                (gx - gw / 2, gx - gw / 2 + f, gy - gd / 2, gy + gd / 2, h - 0.004, h + 0.0012),
                (gx + gw / 2 - f, gx + gw / 2, gy - gd / 2, gy + gd / 2, h - 0.004, h + 0.0012),
                (gx - gw / 2 + f + 0.0015, gx + gw / 2 - f - 0.0015, gy - gd / 2 + f + 0.0015,
                 gy + gd / 2 - f - 0.0015, h - 0.006, h + 0.0004)):
            bb = ease(bm_box(x0, x1, y0, y1, z0, z1), 0.0006, 2)
            Gm.add_bm(bb, Matrix.Identity(4), Grain(), "plastic_black", 0.0)
            bb.free()
        _attach(Gm, "desk.grommet", root)
    return root


def credenza_counter(w=1.4, d=0.62, h=0.92, top_t=0.03, overhang=0.02, knee=0.43, bay=0.36, door=0.33,
                     kick_h=0.09, kick_recess=0.05, angled_end=0.0, waste_flap=True, gap=0.003, ease_w=0.001,
                     band_t=0.001, pin_holes=True, seed=5, material="wc_cabinet_oak"):
    """Kitchenette counter (IMG_4973) as cabinet joinery: quartz top; banded 19/22 mm oak panels; open knee
    space; shelf bay with 32 mm-system pin holes and shelves on pins; doors with `gap` reveals and banded
    edges, the angled end door, waste flap, pull + lock; recessed black toe kick. Same params as v1."""
    A = _A()
    root = A._root("credenza_counter")
    rng = random.Random(seed)
    x0, x1 = -w / 2, w / 2
    yf, yb = -d / 2, d / 2
    cf = yf + overhang
    ch = h - top_t
    c = angled_end
    pt = 0.022
    door_t = 0.019
    J = Joinery()
    I4 = Matrix.Identity(4)
    flip_seed = rng.random()

    def panel(bx, grain, piece=None, holes=None):
        bm = ease(bm_box(*bx), ease_w, 2)
        J.add_bm(bm, I4, grain, material, rng.random() if piece is None else piece)
        bm.free()

    # Grain(along, across, depth): v = vertical grain, bands on the front edge (-y faces) along z or x
    def gv(face_x, band_axis=1, band_along=2):
        return Grain(2, 1, 0, depth_ref=face_x, bands={band_axis: (band_along, 0.29)})

    # top (quartz) - prism, eased
    top_poly = [(x0, yf), (x1 - c, yf), (x1, yf + c), (x1, yb), (x0, yb)] if c > 0 else \
        [(x0, yf), (x1, yf), (x1, yb), (x0, yb)]
    tb = ease(bm_prism(top_poly, ch, h), 0.003, 3)
    J.add_bm(tb, I4, Grain(), "quartz_white", 0.0)
    tb.free()
    # left end panel (to the floor), banded front edge
    panel((x0 + 0.004, x0 + 0.004 + pt, cf, yb, 0.0, ch - 0.0005), gv(x0 + 0.004))
    xk = x0 + 0.004 + pt + knee
    # knee space back panel (grain vertical)
    panel((x0 + 0.004 + pt + 0.0005, xk, yb - 0.02, yb, 0.0, ch - 0.0005),
          Grain(2, 0, 1, depth_ref=yb - 0.02))
    # shelf bay sides, back, bottom, top
    xb0, xb1 = xk, xk + bay
    panel((xb0, xb0 + pt, cf, yb, kick_h, ch - 0.0005), gv(xb0))
    panel((xb1 - pt, xb1, cf, yb, kick_h, ch - 0.0005), gv(xb1))
    panel((xb0 + pt + 0.0005, xb1 - pt - 0.0005, yb - 0.02, yb, kick_h, ch - 0.0005), Grain(2, 0, 1, yb - 0.02))
    hz = Grain(0, 1, 2, depth_ref=kick_h + pt, bands={1: (0, 0.29)})
    panel((xb0 + pt + 0.0005, xb1 - pt - 0.0005, cf, yb - 0.0205, kick_h, kick_h + pt), hz)
    panel((xb0 + pt + 0.0005, xb1 - pt - 0.0005, cf, yb - 0.0205, ch - pt, ch - 0.0005),
          Grain(0, 1, 2, depth_ref=ch - pt, bands={1: (0, 0.29)}))
    inner = ch - pt - (kick_h + pt)
    st = 0.019
    for k in (1, 2):
        z = kick_h + pt + inner * k / 3
        # adjustable shelf: 2 mm side clearance, set back 10 mm, sits on pins
        panel((xb0 + pt + 0.002, xb1 - pt - 0.002, cf + 0.01, yb - 0.022, z - st / 2, z + st / 2),
              Grain(0, 1, 2, depth_ref=z + st / 2, bands={1: (0, 0.29)}))
    # shelf pins (brass-black) + 32 mm-system holes
    H = Joinery()
    if pin_holes:
        z_lo = kick_h + pt + 0.064
        nz = int((ch - pt - 0.05 - z_lo) / 0.032)
        for xs, sgn in ((xb0 + pt, 1), (xb1 - pt, -1)):
            for yy in (cf + 0.037, yb - 0.057):
                for kz in range(nz + 1):
                    zz = z_lo + kz * 0.032
                    disc = bmesh.new()
                    mx = Matrix.LocRotScale(Vector((xs + sgn * 0.00005, yy, zz)),
                                            Matrix.Rotation(math.pi / 2, 3, "Y").to_quaternion(), None)
                    bmesh.ops.create_circle(disc, cap_ends=True, segments=12, radius=0.0025, matrix=mx)
                    disc.normal_update()
                    for f in disc.faces:
                        if Vector(f.normal).x * sgn < 0:
                            f.normal_flip()
                    H.add_bm(disc, I4, Grain(), "wc_hole", 0.0)
                    disc.free()
        for k in (1, 2):
            z = kick_h + pt + inner * k / 3
            zz = z_lo + round((z - st / 2 - 0.0025 - z_lo) / 0.032) * 0.032
            for xs, sgn in ((xb0 + pt, 1), (xb1 - pt, -1)):
                for yy in (cf + 0.037, yb - 0.057):
                    pin = bm_box(min(xs, xs + sgn * 0.008), max(xs, xs + sgn * 0.008), yy - 0.0025,
                                 yy + 0.0025, zz - 0.0025, zz + 0.0025)
                    H.add_bm(pin, I4, Grain(), "metal_chrome", 0.0)
                    pin.free()
    # door carcass (hidden body), banded doors with gap reveals
    xd0 = xb1
    xr = x1 - 0.004
    body_poly = [(xd0, cf + door_t), (xr - c, cf + door_t), (xr, cf + door_t + c), (xr, yb), (xd0, yb)] if c > 0 \
        else [(xd0, cf + door_t), (xr, cf + door_t), (xr, yb), (xd0, yb)]
    bb = ease(bm_prism(body_poly, kick_h, ch - 0.0005), ease_w, 2)
    J.add_bm(bb, I4, Grain(2, 0, 1, depth_ref=cf + door_t), material, rng.random())
    bb.free()
    za, zb = kick_h + gap, ch - gap
    xa1 = min(xd0 + door, xr - c - 0.05)
    # doors: one veneer flitch, sequence-matched (consecutive along-x offsets), grain vertical, banded edges
    seq = rng.uniform(0, 3)
    for (dx0, dx1, k) in ((xd0 + gap, xa1 - gap / 2, 0), (xa1 + gap / 2, xr - c - (gap if c > 0 else 0), 1)):
        g = Grain(2, 0, 1, depth_ref=cf, bands={0: (2, 0.53), 2: (0, 0.61)},
                  offset=(0.0, seq, 0.0))
        panel((dx0, dx1, cf, cf + door_t, za, zb), g, piece=flip_seed)
    if c > 0:
        Lc = math.hypot(c, c)
        ang = math.atan2(c, c)
        mid = Vector((xr - c / 2, cf + c / 2 + door_t / 2, (za + zb) / 2))
        mx = Matrix.LocRotScale(mid, Matrix.Rotation(ang, 3, "Z").to_quaternion(), None)
        bm = ease(bm_box(-(Lc - 2 * gap) / 2, (Lc - 2 * gap) / 2, -door_t / 2, door_t / 2, -(zb - za) / 2,
                         (zb - za) / 2), ease_w, 2)
        J.add_bm(bm, mx, Grain(2, 0, 1, depth_ref=-door_t / 2, bands={0: (2, 0.53), 2: (0, 0.61)},
                               offset=(0.0, seq + 0.5, 0.0)), material, flip_seed)
        bm.free()
    _attach(J, "credenza.wood", root)
    if H.f:
        _attach(H, "credenza.hardware", root)
    # black: toe kick + pull (re-use v1 geometry via assets' MB for exact parity)
    MB = A.MB
    blk = MB()
    blk.box2(xb0 + 0.002, xr - 0.002, cf + kick_recess, yb - 0.01, 0.0, kick_h + 0.002, "plastic_black")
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
        wf.box2(fx - fw / 2 + fr, fx + fw / 2 - fr, cf + 0.004, cf + 0.03, fz0 + fr, fz1 - fr, "plastic_black")
        wf.finish("credenza.waste_flap", root, bevel=0.002, bseg=2)
    return root


# ==========================================================================================================
# BENCH PLINTH: same geometry as architecture.curved_bench, veneer laid as vertical leaves round the curve
# ==========================================================================================================
_ORIG_BENCH = ARCH.curved_bench


def _project_s(path, p):
    best, bs = 1e9, 0.0
    acc = 0.0
    for i in range(len(path) - 1):
        a, b = Vector(path[i]), Vector(path[i + 1])
        ab = b - a
        L = ab.length
        if L < 1e-9:
            continue
        t = max(0.0, min(1.0, (Vector(p) - a).dot(ab) / (L * L)))
        d = (a + ab * t - Vector(p)).length
        if d < best:
            best, bs = d, acc + t * L
        acc += L
    return bs


def curved_bench(path, height=0.45, depth=0.38, top_t=0.03, overhang=0.015, toe_h=0.05, toe_inset=0.04,
                 round_start=False, round_end=True, top_material="metal_black", body_material="wc_cabinet_oak",
                 toe_material="plastic_black", name="bench", collection=None, leaf_w=0.16, seed=9):
    """architecture.curved_bench geometry; the oak body gets real veneer layout: vertical grain, leaves of
    `leaf_w` laid continuously round the curve (arc length), each leaf its own flitch tone (IMG_4974)."""
    bm_name = "wood_cabinet_oak"
    ob = _ORIG_BENCH(path, height=height, depth=depth, top_t=top_t, overhang=overhang, toe_h=toe_h,
                     toe_inset=toe_inset, round_start=round_start, round_end=round_end, top_material=top_material,
                     body_material=bm_name, toe_material=toe_material, name=name, collection=collection)
    me = ob.data
    wood = material(body_material if body_material.startswith("wc_") else "wc_cabinet_oak")
    slot = None
    for i, mt in enumerate(me.materials):
        if mt and mt.name == bm_name:
            me.materials[i] = wood
            slot = i
    rng = random.Random(seed)
    leaf_tone = {}
    fp, fe, fd, cg = [], [], [], []
    pth = [tuple(p) for p in path]
    vs_ = {}
    for v in me.vertices:
        vs_[v.index] = _project_s(pth, (v.co.x, v.co.y))
    for poly in me.polygons:
        c = poly.center
        s_c = _project_s(pth, (c.x, c.y))
        leaf = int(s_c // leaf_w)
        if leaf not in leaf_tone:
            leaf_tone[leaf] = rng.random()
        fp.append(leaf_tone[leaf])
        fe.append(1.0 if abs(poly.normal.z) > 0.7 and poly.material_index == slot else 0.0)
        fd.extend((0.0, 0.0, 1.0))
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            v = me.vertices[vi].co
            cg.extend((v.z + leaf * 0.37, vs_[vi] - leaf * leaf_w * 0.5, 0.0005))
    a = me.attributes.new("wc_grain", "FLOAT_VECTOR", "CORNER")
    a.data.foreach_set("vector", cg)
    a = me.attributes.new("wc_piece", "FLOAT", "FACE")
    a.data.foreach_set("value", fp)
    a = me.attributes.new("wc_end", "FLOAT", "FACE")
    a.data.foreach_set("value", fe)
    a = me.attributes.new("wc_dir", "FLOAT_VECTOR", "FACE")
    a.data.foreach_set("vector", fd)
    ob["sfo_kind"] = "curved_bench"
    return ob


# ==========================================================================================================
# install
# ==========================================================================================================
def install(slats=True, lattice=True, millwork=True, bench=True):
    """Route the library to the woodcraft builders. Call before architecture.build_room_measured()/build_room()
    and before assets.build('desk_workstation'|'credenza_counter')."""
    if slats:
        ARCH.slat_wall = slat_wall
    if lattice:
        ARCH.lattice_wall = lattice_wall
    if bench:
        ARCH.curved_bench = curved_bench
    if millwork:
        A = _A()
        A.BUILDERS["desk_workstation"] = desk_workstation
        A.BUILDERS["credenza_counter"] = credenza_counter
        for k in [k for k in A._CACHE if k[0] in ("desk_workstation", "credenza_counter")]:
            del A._CACHE[k]
        A.INFO["desk_workstation"] = ("Waterfall desk, mitred top/legs with wrapped grain, banded edges, "
                                      "modesty panel with shadow-gap reveal, grommet (woodcraft)",
                                      ["furniture", "desk", "wood", "walnut"])
        A.INFO["credenza_counter"] = ("Kitchenette credenza as cabinet joinery: banded panels, 3 mm door "
                                      "reveals, pin-hole shelves, quartz top (woodcraft)",
                                      ["furniture", "cabinet", "wood", "oak", "quartz"])
