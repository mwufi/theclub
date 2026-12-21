"""SFO Club main room, brief M13: the dining set (IMG_4986, IMG_4996; public photos TheClubSFO_001 and _006).

Three builders, plus a helper that lays out a whole set:

    import sys; sys.path[:0] = [".../sfo_club/lib", ".../contrib/m13-dining-set"]
    import main_dining_set as DS
    DS.marble_table(location=(x, y, 0), rotation_z=0.0, collection=coll, seed=3, kind="bistro")   # or "dining"
    DS.dining_chair(location=(x, y, 0), rotation_z=rz, collection=coll, seed=7)                    # front = local -Y
    DS.tent_card(location=(x, y, 0.75), rotation_z=rz, collection=coll, seed=1)
    DS.table_set(center=(x, y), kind="dining", n_chairs=4, collection=coll, seed=5)                # all of the above

Every builder takes (location, rotation_z, collection, seed, **params) and returns its root: an Empty at floor level
(the card's root sits where its feet touch the table). Real metres, z up. Every part sits at identity under its
root, so object-space materials stay at real scale.

What is modelled (all real geometry, no normal-map tricks):
- marble_table: a round slab, lathed, with an eased edge (separate radii on the top and bottom arris) and a honed
  underside; a steel mounting plate with a cast hub and four countersunk screws under it; a round steel column with
  a turned top collar and a flared foot collar; a cast disc base with a low cone top and eased rims, lifted on four
  felt-faced levellers. Bases come in "black" (satin powder coat) or "bronze" (oil-rubbed, rubbed bright on the rims).
- dining_chair: an ORIGINAL upholstered shell side chair in the spirit of the green chairs in 4986 / 006. One
  upholstered shell, lofted through ~150 closed sections around the seat: the tall back rolls over a rounded top
  edge and sweeps down through low wings into the seat front; a sewn seam runs just under the top edge. A loose seat
  pad with a self-welt sits in the shell. Under it: a black cambric dust cover, a steel mounting plate with four
  slim tapered steel legs, splayed, welded in sockets, on nylon glides.
- tent_card: an A-frame folded card of 0.4 mm kraft stock with a rounded fold and a slight bow, printed (as ink
  geometry, 0.1 mm proud) with original copy, an invented code panel (random modules, not a readable code) and a
  table number on the back.

Materials (prefix m13_, built once and shared):
- m13_marble_<finish>: a white marble with soft grey clouding, feathered primary veins with darker hairline cores,
  diagonal secondary veins, faint calcite sparkle and subsurface scattering. Each object gets its own slab through
  Object Info > Random, so no two tops match. Use-wear on the top face only: etched glass rings (duller, faintly
  lighter), fine scratches. finish = "polished" (crisp reflections, 006) or "honed" (soft, 4996).
- m13_powder_black, m13_bronze, m13_felt, m13_nylon, m13_zinc.
- m13_wool_<hex>: a tight melange wool upholstery mapped by UV in metres (a 2/2 basket weave height field, three-tone
  melange with odd dark fibres, fuzz, sheen, and a `soil` attribute).
- m13_cambric, m13_kraft, m13_ink.

Colour: the chair cloth balanced against the white wall in IMG_4986 reads about sRGB (117, 128, 78); in the
neutral public photo 006 it is a brighter yellow-green. The default 7c8640 sits between them.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

import materials as M

CHAIR_COLOR = "737c2c"
CARD_COLOR = "b9a27c"

# table presets: diameter, thickness, height, base radius, plate radius, column radius
TABLE_KINDS = {
    "bistro": dict(diameter=0.76, thickness=0.030, height=0.75, base_r=0.235, plate_r=0.150, col_r=0.038),
    "dining": dict(diameter=1.07, thickness=0.032, height=0.75, base_r=0.300, plate_r=0.200, col_r=0.045),
    "small": dict(diameter=0.61, thickness=0.030, height=0.75, base_r=0.215, plate_r=0.130, col_r=0.035),
}


# ======================================================================================================
# materials
# ======================================================================================================
def _new_mat(name):
    return M._new_material(name)


def _objrand(t):
    if not hasattr(t, "_oi"):
        t._oi = t.node("ShaderNodeObjectInfo")
    return t._oi.outputs["Random"]


def marble_material(finish="polished", vein_color="989ca1", base_color="f1efea", wear=1.0):
    """White marble with soft grey veins. finish: 'polished' | 'honed' | 'underside'."""
    name = f"m13_marble_{finish}"
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m, t, b, out = _new_mat(name)
    tc = t.texco()
    vec = tc.outputs["Object"]
    seed = t.mul(_objrand(t), 100.0)
    # slab orientation varies per object too
    rot = t.node("ShaderNodeVectorRotate", rotation_type="Z_AXIS")
    t.set(rot.inputs["Vector"], vec)
    t.set(rot.inputs["Angle"], t.mul(_objrand(t), 6.283))
    p = t.vmath("ADD", rot.outputs[0], t.comb(t.mul(seed, 0.37), t.mul(seed, 0.53), 0.0))
    # domain warp: slow meander + jaggedness (marble veins wander more than quartz)
    _, w1 = t.noise(p, scale=0.8, detail=3.0, rough=0.55, w=seed)
    _, w2 = t.noise(p, scale=9.0, detail=4.0, rough=0.6, w=t.add(seed, 3.0))
    q = t.vmath("ADD", p, t.vmath("SCALE", t.vmath("SUBTRACT", w1, (0.5, 0.5, 0.5)), scale=0.45))
    q = t.vmath("ADD", q, t.vmath("SCALE", t.vmath("SUBTRACT", w2, (0.5, 0.5, 0.5)), scale=0.035))
    def vein_set(angle, stretch, scale, sd, wmin, wmax, soft, gate_lo):
        """Iso-line veins of a stretched noise: thin core + feathered halo, fading in and out along their run."""
        rq = t.node("ShaderNodeVectorRotate", rotation_type="Z_AXIS")
        t.set(rq.inputs["Vector"], q)
        rq.inputs["Angle"].default_value = math.radians(angle)
        n1, _ = t.noise(t.vmath("MULTIPLY", rq.outputs[0], (stretch, 1.0, 1.0)), scale=scale, detail=2.0, rough=0.45,
                        w=t.add(seed, sd))
        d1 = t.absv(t.sub(n1, 0.5))
        wn, _ = t.noise(p, scale=2.0, detail=2.0, w=t.add(seed, sd + 5.0))
        wid = t.add(wmin, t.mul(t.smooth(wn, 0.35, 0.8), wmax - wmin))
        core = t.sub(1.0, t.smooth(d1, 0.0, wid))
        feather = t.sub(1.0, t.smooth(d1, 0.0, t.mul(wid, 8.0)))
        gn, _ = t.noise(p, scale=1.2, detail=2.0, w=t.add(seed, sd + 7.0))
        gate = t.smooth(gn, gate_lo, gate_lo + 0.25)
        return t.mul(t.mx(t.mul(core, 0.85), t.mul(t.powr(feather, 1.4), soft)), gate)

    v_main = t.mx(vein_set(35, 0.30, 2.2, 0.0, 0.0035, 0.009, 0.5, 0.12),
                  vein_set(-20, 0.22, 1.8, 41.0, 0.002, 0.006, 0.4, 0.28))
    v2 = t.mul(vein_set(-48, 0.16, 3.2, 11.0, 0.0012, 0.0025, 0.2, 0.36), 0.75)
    # soft grey clouding (the body of a Carrara-type marble is never flat white)
    c1, _ = t.noise(q, scale=2.2, detail=5.0, rough=0.6, w=t.add(seed, 17.0))
    cloud = t.mul(t.smooth(c1, 0.42, 0.75), 0.3)
    vk = t.clamp01(t.add(t.add(v_main, v2), cloud))
    base = t.rgb("base_color", M.srgb(base_color))
    c2, _ = t.noise(p, scale=6.0, detail=3.0, w=t.add(seed, 2.0))
    col = t.scalec(base, t.add(0.975, t.mul(c2, 0.04)))
    # calcite grains: a faint sparkle and brightness jitter at ~1 mm
    gr = t.voronoi(vec, scale=900.0, feature="F1")
    gval = gr.outputs["Color"]
    gsep = t.sep(gval)
    col = t.scalec(col, t.add(0.985, t.mul(gsep[0], 0.03)))
    vc = t.rgb("vein_color", M.srgb(vein_color))
    col = t.mixc(vk, col, vc)
    # use-wear on the top face only (object normal z > 0.9): etched glass rings, fine scratches
    nz = t.sep(tc.outputs["Normal"])[2]
    topm = t.smooth(nz, 0.85, 0.95)
    ring = t.voronoi(vec, scale=3.2, feature="F1", w=t.add(seed, 23.0))
    rd = t.div(ring.outputs["Distance"], 3.2)                      # metres to the cell's point
    rsep = t.sep(ring.outputs["Color"])
    r0 = t.add(0.026, t.mul(rsep[1], 0.014))                         # glass foot radius 26..40 mm
    ringv = t.sub(1.0, t.smooth(t.absv(t.sub(rd, r0)), 0.0005, 0.0022))
    ringv = t.mul(ringv, t.mul(t.sub(1.0, t.smooth(rsep[0], 0.25, 0.3)), 0.8))   # only ~1 in 4 cells holds a ring
    ringv = t.mul(t.add(ringv, t.mul(t.sub(1.0, t.smooth(rd, 0.0, r0)), t.mul(t.sub(1.0, t.smooth(rsep[0], 0.12, 0.14)), 0.25))), topm)
    sc_v = t.node("ShaderNodeVectorRotate", rotation_type="Z_AXIS")
    t.set(sc_v.inputs["Vector"], vec)
    t.set(sc_v.inputs["Angle"], t.mul(seed, 0.9))
    sn, _ = t.noise(t.vmath("MULTIPLY", sc_v.outputs[0], (1.0, 60.0, 1.0)), scale=14.0, detail=1.0, w=t.add(seed, 29.0))
    scr = t.mul(t.sub(1.0, t.smooth(t.absv(t.sub(sn, 0.5)), 0.0, 0.004)), topm)
    sgate, _ = t.noise(vec, scale=6.0, detail=1.0, w=t.add(seed, 31.0))
    scr = t.mul(scr, t.smooth(sgate, 0.55, 0.7))
    wear_v = t.mul(t.clamp01(t.add(ringv, t.mul(scr, 0.5))), wear)
    col = t.scalec(col, t.add(1.0, t.mul(wear_v, 0.03)))
    base_r = {"polished": 0.045, "honed": 0.30, "underside": 0.55}[finish]
    rough = t.add(t.add(base_r, t.mul(vk, 0.03)), t.mul(wear_v, 0.30 if finish == "polished" else 0.12))
    rough = t.add(rough, t.mul(gsep[1], 0.03))
    P = M.P
    P(b, Base_Color=col, Roughness=rough, Specular_IOR_Level=0.5, IOR=1.55,
      Subsurface_Weight=0.35, Subsurface_Radius=(1.0, 0.85, 0.7), Subsurface_Scale=0.004)
    if finish == "underside":
        # sawn, unpolished: faint saw arcs
        sa, _ = t.noise(t.vmath("MULTIPLY", vec, (1.0, 40.0, 1.0)), scale=8.0, detail=2.0)
        P(b, Normal=t.bump(t.mul(sa, 0.0002)))
    m.diffuse_color = M.srgb(base_color)
    return m


def powder_black_material():
    name = "m13_powder_black"
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m, t, b, out = _new_mat(name)
    vec = t.texco().outputs["Object"]
    pe = t.voronoi(vec, scale=900.0, feature="SMOOTH_F1")
    fn, _ = t.noise(vec, scale=25.0, detail=2.0)
    M.P(b, Base_Color=M.srgb("111112"), Roughness=t.add(0.30, t.mul(fn, 0.10)), Coat_Weight=0.2, Coat_Roughness=0.3,
        Normal=t.bump(t.mul(pe.outputs["Distance"], 0.00005)))
    m.diffuse_color = M.srgb("111112")
    return m


def bronze_material():
    """Oil-rubbed bronze: dark brown patina, rubbed back to warm metal on convex edges (Pointiness)."""
    name = "m13_bronze"
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m, t, b, out = _new_mat(name)
    vec = t.texco().outputs["Object"]
    geo = t.node("ShaderNodeNewGeometry")
    pt = t.smooth(geo.outputs["Pointiness"], 0.52, 0.62)
    n1, _ = t.noise(vec, scale=18.0, detail=5.0, rough=0.65)
    rub = t.clamp01(t.add(t.mul(pt, 0.9), t.mul(t.smooth(n1, 0.6, 0.75), 0.3)))
    patina = M.srgb("2b1f17")
    metal = M.srgb("9a6a3e")
    col = t.mixc(rub, patina, metal)
    M.P(b, Base_Color=col, Metallic=t.add(0.65, t.mul(rub, 0.35)), Roughness=t.sub(0.42, t.mul(rub, 0.17)),
        Normal=t.bump(t.mul(n1, 0.00004)))
    m.diffuse_color = patina
    return m


def _simple(name, hexcol, rough, metallic=0.0, sheen=0.0):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m, t, b, out = _new_mat(name)
    M.P(b, Base_Color=M.srgb(hexcol), Roughness=rough, Metallic=metallic, Sheen_Weight=sheen)
    m.diffuse_color = M.srgb(hexcol)
    return m


def wool_material(color=CHAIR_COLOR, pitch=0.0012):
    """Tight melange wool upholstery (2/2 basket weave). Needs a 'UVMap' in metres; reads the point attribute 'soil'."""
    name = f"m13_wool_{color}"
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m, t, b, out = _new_mat(name)
    uvn = t.node("ShaderNodeUVMap")
    uvn.uv_map = "UVMap"
    uv = uvn.outputs["UV"]
    u, v, _ = t.sep(uv)
    k = math.pi / pitch
    su = t.math("SINE", t.mul(u, k))
    sv = t.math("SINE", t.mul(v, k))
    # 2/2 basket: pairs of yarns float together, checker of size 2*pitch decides which set is on top
    cu = t.math("SINE", t.mul(u, k * 0.5))
    cv = t.math("SINE", t.mul(v, k * 0.5))
    par = t.math("GREATER_THAN", t.mul(cu, cv), 0.0)
    weave = t.node("ShaderNodeMix", data_type="FLOAT")
    t.set(weave.inputs[0], par)
    t.set(weave.inputs[2], t.mul(t.absv(sv), 0.85))
    t.set(weave.inputs[3], t.absv(su))
    weave = weave.outputs[0]
    fz, _ = t.noise(uv, scale=3200.0, detail=2.0)
    hgt = t.add(t.mul(weave, 0.7), t.mul(fz, 0.3))
    # melange: three fibre colours by a fibre-scale noise along the yarn + rare dark fibres
    fib, _ = t.noise(t.vmath("MULTIPLY", uv, (1.0, 0.25, 1.0)), scale=2400.0, detail=2.0, w=1.0)
    fib2, _ = t.noise(t.vmath("MULTIPLY", uv, (0.25, 1.0, 1.0)), scale=2400.0, detail=2.0, w=2.0)
    f = t.node("ShaderNodeMix", data_type="FLOAT")
    t.set(f.inputs[0], par)
    t.set(f.inputs[2], fib2)
    t.set(f.inputs[3], fib)
    f = f.outputs[0]
    base = Vector(M.srgb(color)[:3])
    c_dark = (*(base * 0.62 * Vector((0.95, 1.0, 0.85))), 1.0)
    c_main = (*base, 1.0)
    c_lite = (*(base * 1.35 * Vector((1.08, 1.05, 0.8))), 1.0)
    col = t.ramp(f, [(0.30, c_dark), (0.50, c_main), (0.72, c_lite)])
    dk, _ = t.white(t.vmath("MULTIPLY", uv, (1500.0, 380.0, 1.0)))
    col = t.mixc(t.mul(t.math("GREATER_THAN", dk, 0.985), 0.6), col, M.srgb("1b1d14"))
    mot, _ = t.noise(uv, scale=5.0, detail=4.0)
    attr = t.node("ShaderNodeAttribute", attribute_name="soil", attribute_type="GEOMETRY")
    soil = attr.outputs["Fac"]
    shade = t.add(t.add(0.80, t.mul(hgt, 0.25)), t.mul(t.sub(mot, 0.5), 0.08))
    shade = t.sub(shade, t.mul(soil, 0.15))
    col = t.scalec(col, shade)
    M.P(b, Base_Color=col, Roughness=t.sub(0.92, t.mul(soil, 0.12)), Sheen_Weight=t.sub(0.35, t.mul(soil, 0.2)),
        Sheen_Roughness=0.4, Specular_IOR_Level=0.3, Normal=t.bump(hgt, strength=0.9, distance=0.0004))
    m.diffuse_color = c_main
    return m


def cambric_material():
    name = "m13_cambric"
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m, t, b, out = _new_mat(name)
    n, _ = t.noise(t.texco().outputs["Object"], scale=1500.0, detail=1.0)
    M.P(b, Base_Color=M.srgb("151515"), Roughness=0.8, Normal=t.bump(t.mul(n, 0.0002)))
    m.diffuse_color = M.srgb("151515")
    return m


def kraft_material(color=CARD_COLOR):
    """Kraft card stock: fibre flecks, slight mottling, matte with a faint calendered sheen."""
    name = f"m13_kraft_{color}"
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m, t, b, out = _new_mat(name)
    vec = t.texco().outputs["Object"]
    fl = t.voronoi(t.vmath("MULTIPLY", vec, (1.0, 1.0, 1.0)), scale=700.0, feature="DISTANCE_TO_EDGE")
    fib, _ = t.noise(vec, scale=1600.0, detail=3.0, rough=0.7)
    mot, _ = t.noise(vec, scale=40.0, detail=3.0)
    base = M.srgb(color)
    col = t.scalec(t.rgb("card", base), t.add(t.add(0.9, t.mul(mot, 0.12)), t.mul(t.sub(fib, 0.5), 0.12)))
    dark = t.sub(1.0, t.smooth(fl.outputs["Distance"], 0.0, 0.015))
    col = t.mixc(t.mul(dark, 0.25), col, M.srgb("6b5236"))
    M.P(b, Base_Color=col, Roughness=0.78, Specular_IOR_Level=0.4,
        Subsurface_Weight=0.1, Subsurface_Radius=(1.0, 0.7, 0.4), Subsurface_Scale=0.0005,
        Normal=t.bump(t.mul(fib, 0.00003)))
    m.diffuse_color = base
    return m


def ink_material():
    return _simple("m13_ink", "2a2622", 0.55)


# ======================================================================================================
# geometry helpers
# ======================================================================================================
def _coll(collection):
    return collection if collection is not None else bpy.context.scene.collection


def _root(name, location, rotation_z, coll):
    r = bpy.data.objects.new(name, None)
    r.empty_display_type = "PLAIN_AXES"
    r.empty_display_size = 0.2
    r.location = location
    r.rotation_euler = (0, 0, rotation_z)
    coll.objects.link(r)
    return r


def _child(ob, root):
    ob.parent = root
    ob.matrix_parent_inverse = Matrix.Identity(4)
    return ob


def _new_obj(name, bm, mats, coll, subdiv=0, smooth=True, sharp_angle=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for mt in mats:
        me.materials.append(mt)
    if smooth:
        me.shade_smooth()
        if sharp_angle is not None:
            me.set_sharp_from_angle(angle=math.radians(sharp_angle))
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if subdiv:
        sd = ob.modifiers.new("subsurf", "SUBSURF")
        sd.levels = 1
        sd.render_levels = subdiv
        sd.uv_smooth = "PRESERVE_BOUNDARIES"
    return ob


def _lathe(bm, prof, seg=64, c=(0, 0, 0), mi=0, cap_bottom=True, cap_top=True, mis=None):
    """Revolve an (r, z) profile, bottom to top, about z through c. mis: per-band material indices."""
    c = Vector(c)
    rings = []
    for r, z in prof:
        if r < 1e-7:
            rings.append([bm.verts.new(c + Vector((0, 0, z)))])
            continue
        rings.append([bm.verts.new(c + Vector((r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg), z)))
                      for k in range(seg)])
    for bi, (a, b) in enumerate(zip(rings, rings[1:])):
        mm = mis[bi] if mis else mi
        if len(a) == 1:
            for k in range(seg):
                bm.faces.new((a[0], b[k], b[(k + 1) % seg])).material_index = mm
        elif len(b) == 1:
            for k in range(seg):
                bm.faces.new((a[k], b[0], a[(k + 1) % seg])).material_index = mm
        else:
            for k in range(seg):
                k2 = (k + 1) % seg
                bm.faces.new((a[k], a[k2], b[k2], b[k])).material_index = mm
    if cap_bottom and len(rings[0]) > 1:
        bm.faces.new(rings[0][::-1]).material_index = mis[0] if mis else mi
    if cap_top and len(rings[-1]) > 1:
        bm.faces.new(rings[-1]).material_index = mis[-1] if mis else mi
    return rings


def _arc(cx, cz, r, a0, a1, n):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cz + r * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
            for i in range(n + 1)]


def _tube(bm, pts, radii, seg=12, mi=0, cap=True):
    """Sweep a circle along a polyline with per-point radii (parallel-transport frames)."""
    pts = [Vector(p) for p in pts]
    n = len(pts)
    tans = []
    for i in range(n):
        a = pts[max(0, i - 1)]
        b = pts[min(n - 1, i + 1)]
        tans.append((b - a).normalized())
    ref = Vector((0, 0, 1)) if abs(tans[0].z) < 0.9 else Vector((1, 0, 0))
    nrm = tans[0].cross(ref).normalized()
    rings = []
    for i in range(n):
        if i > 0:
            nrm = (nrm - tans[i] * nrm.dot(tans[i])).normalized()
        bnm = tans[i].cross(nrm)
        rings.append([bm.verts.new(pts[i] + (nrm * math.cos(2 * math.pi * k / seg) + bnm * math.sin(2 * math.pi * k / seg)) * radii[i])
                      for k in range(seg)])
    for a, b in zip(rings, rings[1:]):
        for k in range(seg):
            bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k])).material_index = mi
    if cap:
        bm.faces.new(rings[0][::-1]).material_index = mi
        bm.faces.new(rings[-1]).material_index = mi
    return rings


def _smoothstep(e0, e1, x):
    t = min(1.0, max(0.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


# ======================================================================================================
# marble table
# ======================================================================================================
def marble_table(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=None, kind="bistro", name=None, **params):
    """Round white marble pedestal table. kind: 'bistro' (0.76 m), 'dining' (1.07 m), 'small' (0.61 m).

    params: diameter, thickness, height, base_r, plate_r, col_r, ease_top (0.005), ease_bot (0.003),
            finish ('polished' | 'honed'), base_finish ('black' | 'bronze'), wear (0..1), seg (160).
    """
    coll = _coll(collection)
    p = dict(TABLE_KINDS[kind])
    p.update(ease_top=0.005, ease_bot=0.003, finish="polished", base_finish="black", wear=1.0, seg=160)
    p.update(params)
    rng = random.Random(seed)
    name = name or f"marble_table_{kind}"
    root = _root(name, location, rotation_z, coll)
    R, T, H = p["diameter"] / 2, p["thickness"], p["height"]
    z1, z0 = H, H - T
    e1, e2 = p["ease_top"], p["ease_bot"]
    top_m = marble_material(p["finish"], wear=p["wear"])
    und_m = marble_material("underside")
    # --- slab: bottom cap ring, bottom arris arc, edge band, top arris arc, top cap ring
    prof = [(0.0, z0), (R * 0.5, z0), (R - e2 - 0.003, z0)]
    prof += _arc(R - e2, z0 + e2, e2, -90, 0, 5)
    prof += [(R, z0 + T * 0.5)]
    prof += _arc(R - e1, z1 - e1, e1, 0, 90, 7)
    prof += [(R - e1 - 0.003, z1), (R * 0.5, z1), (0.0, z1)]
    nb = len(prof) - 1
    mis = [1, 1] + [0] * (nb - 2)
    bm = bmesh.new()
    _lathe(bm, prof, seg=p["seg"], mis=mis, cap_bottom=False, cap_top=False)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    top = _child(_new_obj(name + ".top", bm, [top_m, und_m], coll, sharp_angle=40), root)
    # --- mounting plate + hub + screws
    met = bronze_material() if p["base_finish"] == "bronze" else powder_black_material()
    pr = p["plate_r"]
    bm = bmesh.new()
    zp = z0 - 0.006
    _lathe(bm, [(0, zp), (pr - 0.002, zp), (pr, zp + 0.002), (pr, z0 - 0.0005), (0, z0 - 0.0005)], seg=64)
    cr = p["col_r"]
    _lathe(bm, [(0, zp - 0.034), (cr + 0.004, zp - 0.034), (cr + 0.006, zp - 0.031), (cr + 0.006, zp - 0.012),
                (cr + 0.016, zp - 0.003), (cr + 0.016, zp), (0, zp)], seg=48)
    zinc = _simple("m13_zinc", "a7a8a6", 0.35, metallic=1.0)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        c = Vector(((pr - 0.025) * math.cos(a), (pr - 0.025) * math.sin(a), 0))
        _lathe(bm, [(0, zp - 0.0012), (0.0045, zp - 0.0010), (0.0055, zp - 0.0002), (0.0055, zp + 0.0001)], seg=16,
               c=c, mi=1, cap_top=False, cap_bottom=False)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    plate = _child(_new_obj(name + ".plate", bm, [met, zinc], coll, sharp_angle=35), root)
    # --- column with turned top collar and flared foot
    base_r = p["base_r"]
    zb_top = 0.030          # top of the base at the column
    bm = bmesh.new()
    zc1 = zp - 0.034
    _lathe(bm, [(0, zb_top - 0.002), (cr + 0.028, zb_top - 0.002), (cr + 0.026, zb_top + 0.002),
                (cr + 0.012, zb_top + 0.012), (cr + 0.004, zb_top + 0.030), (cr, zb_top + 0.050), (cr, zc1 - 0.04),
                (cr + 0.0015, zc1 - 0.038), (cr + 0.0015, zc1 - 0.002), (cr, zc1), (0, zc1)], seg=48)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    col = _child(_new_obj(name + ".column", bm, [met], coll, sharp_angle=35), root)
    # --- cast disc base: eased rim, low cone top, recessed underside
    bm = bmesh.new()
    zu = 0.005                # lifted on levellers
    rim_h = 0.016
    prof = [(0, zu + 0.006), (base_r - 0.05, zu + 0.006), (base_r - 0.045, zu)]
    prof += [(base_r - 0.006, zu)] + _arc(base_r - 0.004, zu + 0.004, 0.004, -90, 0, 3)[1:]
    prof += _arc(base_r - 0.005, zu + rim_h - 0.005, 0.005, 0, 90, 4)
    prof += [(base_r - 0.02, zu + rim_h + 0.0005), (cr + 0.05, zb_top - 0.001), (cr + 0.03, zb_top), (0, zb_top)]
    _lathe(bm, prof, seg=96, cap_bottom=False, cap_top=False)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    base = _child(_new_obj(name + ".base", bm, [met], coll, sharp_angle=35), root)
    # --- levellers: threaded stem + felt pad
    felt = _simple("m13_felt", "2a2724", 0.95, sheen=0.5)
    bm = bmesh.new()
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2 + rng.uniform(-0.03, 0.03)
        c = Vector(((base_r - 0.07) * math.cos(a), (base_r - 0.07) * math.sin(a), 0))
        _lathe(bm, [(0, 0), (0.014, 0), (0.014, 0.0015), (0.012, 0.0022), (0, 0.0022)], seg=24, c=c, mi=1)
        _lathe(bm, [(0, 0.0022), (0.011, 0.0022), (0.011, 0.0035), (0.004, 0.004), (0.004, zu + 0.006)], seg=12, c=c,
               mi=0, cap_top=False)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    lev = _child(_new_obj(name + ".levellers", bm, [zinc, felt], coll), root)
    root["m13_kind"] = kind
    root["m13_top_z"] = H
    root["m13_radius"] = R
    return root


# ======================================================================================================
# tent card
# ======================================================================================================
DEFAULT_FRONT = ("order from your seat", "scan with your phone camera")


def _text_mesh(txt, size, coll, align="CENTER", bold=False):
    cu = bpy.data.curves.new("m13_txt", "FONT")
    cu.body = txt
    cu.size = size
    cu.align_x = align
    cu.align_y = "BOTTOM_BASELINE"
    cu.resolution_u = 3
    ob = bpy.data.objects.new("m13_txt_tmp", cu)
    coll.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    return me


def tent_card(location=(0, 0, 0.75), rotation_z=0.0, collection=None, seed=None, name="tent_card", **params):
    """A-frame folded card. location = where its feet stand (the table top). The front panel faces local -Y.

    params: width (0.095), height (0.115, slant length of a panel), splay (16 deg, each panel off vertical),
            thickness (0.0004), color (kraft hex), front_lines (two short lines of original copy),
            number (table number printed on the back; default from seed), code (True: an invented code panel).
    """
    coll = _coll(collection)
    rng = random.Random(seed)
    p = dict(width=0.095, height=0.115, splay=16.0, thickness=0.0004, color=CARD_COLOR, front_lines=DEFAULT_FRONT,
             number=None, code=True, bow=0.0012)
    p.update(params)
    if p["number"] is None:
        p["number"] = rng.randint(1, 48)
    root = _root(name, location, rotation_z, coll)
    W, L, a = p["width"], p["height"], math.radians(p["splay"] + rng.uniform(-1.5, 1.5))
    rf = 0.0016               # fold radius
    # mid-surface section in (y, z): front foot -> up the front panel -> round the fold -> down the back panel
    nleg, arc_n = 10, 8
    zt = L * math.cos(a)
    yt = rf * math.cos(a)        # the panels meet the fold arc this far either side of centre
    sec = [Vector((-L * math.sin(a) + (L * math.sin(a) - yt) * i / nleg, zt * i / nleg)) for i in range(nleg + 1)]
    for i in range(1, arc_n):
        s = i / arc_n
        sec.append(Vector((-yt * math.cos(math.pi * s), zt + rf * 0.9 * math.sin(math.pi * s))))
    sec += [Vector((yt + (L * math.sin(a) - yt) * i / nleg, zt * (1 - i / nleg))) for i in range(nleg + 1)]
    nx = 14
    bow = p["bow"] * rng.uniform(0.6, 1.3)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    grid = []
    acc = [0.0]
    for i in range(1, len(sec)):
        acc.append(acc[-1] + (sec[i] - sec[i - 1]).length)
    for ix in range(nx + 1):
        x = -W / 2 + W * ix / nx
        row = []
        for j, s in enumerate(sec):
            # panels bow outward a little in the middle of their width and height
            leg = 1 if j < nleg + 1 else (2 if j >= len(sec) - nleg - 1 else 0)
            out = 0.0
            if leg:
                hz = s.y / max(1e-6, L * math.cos(a))
                out = bow * math.sin(math.pi * (ix / nx)) * math.sin(math.pi * min(1.0, hz))
            sy = s.x + (-out if leg == 1 else out)
            row.append(bm.verts.new((x, sy, s.y)))
        grid.append(row)
    for ix in range(nx):
        for j in range(len(sec) - 1):
            f = bm.faces.new((grid[ix][j], grid[ix + 1][j], grid[ix + 1][j + 1], grid[ix][j + 1]))
            for lp, (uu, vv) in zip(f.loops, ((ix, j), (ix + 1, j), (ix + 1, j + 1), (ix, j + 1))):
                lp[uvl].uv = (-W / 2 + W * uu / nx, acc[vv])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    card = _new_obj(name + ".card", bm, [kraft_material(p["color"])], coll)
    so = card.modifiers.new("thick", "SOLIDIFY")
    so.thickness = p["thickness"]
    so.offset = 0.0
    so.use_even_offset = True
    _child(card, root)
    # --- print: ink geometry on both panels
    ink = ink_material()
    lift = p["thickness"] / 2 + 0.00012

    def panel_frame(front):
        # origin at the panel's foot centre, X along width, Y up the slant, Z outward
        sgn = -1 if front else 1
        foot = Vector((0, sgn * L * math.sin(a), 0))
        up = (Vector((0, sgn * yt, zt)) - foot).normalized()
        outn = Vector((0, sgn * abs(up.z), abs(up.y)))
        xax = Vector((1, 0, 0)) if front else Vector((-1, 0, 0))
        mtx = Matrix((xax, up, outn)).transposed().to_4x4()
        mtx.translation = foot + outn * lift
        return mtx

    meshes = []
    fm = panel_frame(True)
    lines = list(p["front_lines"])
    if lines:
        me = _text_mesh(lines[0], 0.0085, coll)
        meshes.append((me, fm @ Matrix.Translation((0, L * 0.73, 0))))
    if len(lines) > 1:
        me = _text_mesh(lines[1], 0.0052, coll)
        meshes.append((me, fm @ Matrix.Translation((0, L * 0.16, 0))))
    bm = bmesh.new()
    if p["code"]:
        nmod, mod = 21, 0.0015
        side = nmod * mod
        oy = L * 0.30
        crng = random.Random((seed or 0) * 7919 + 13)

        def finder(i, j):
            for (fi, fj) in ((0, 0), (nmod - 7, 0), (0, nmod - 7)):
                if fi <= i < fi + 7 and fj <= j < fj + 7:
                    di, dj = i - fi, j - fj
                    ring = max(abs(di - 3), abs(dj - 3))
                    return ring != 2 and ring <= 3, True
            return False, False

        for i in range(nmod):
            for j in range(nmod):
                on, isf = finder(i, j)
                if not isf:
                    on = crng.random() < 0.48
                if not on:
                    continue
                x0 = -side / 2 + i * mod
                y0 = oy + side - (j + 1) * mod
                vs = [bm.verts.new(fm @ Vector((x0 + dx, y0 + dy, 0))) for dx, dy in
                      ((0, 0), (mod, 0), (mod, mod), (0, mod))]
                bm.faces.new(vs)
        # a thin printed frame line around the panel
        inset, lw = 0.006, 0.0006
        x0, x1, y0, y1 = -W / 2 + inset, W / 2 - inset, inset + 0.002, L - inset - 0.012
        for (ax, ay, bx, by) in ((x0, y0, x1, y0 + lw), (x0, y1 - lw, x1, y1), (x0, y0, x0 + lw, y1), (x1 - lw, y0, x1, y1)):
            vs = [bm.verts.new(fm @ Vector(v)) for v in ((ax, ay, 0), (bx, ay, 0), (bx, by, 0), (ax, by, 0))]
            bm.faces.new(vs)
    bmf = panel_frame(False)
    me = _text_mesh(str(p["number"]), 0.040, coll)
    meshes.append((me, bmf @ Matrix.Translation((0, L * 0.36, 0))))
    me = _text_mesh("table", 0.0075, coll)
    meshes.append((me, bmf @ Matrix.Translation((0, L * 0.80, 0))))
    for me, mtx in meshes:
        me.transform(mtx)
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    for v in bm.verts:
        # follow the panels' bow so the ink stays on the paper
        hz = v.co.z / max(1e-6, zt)
        out = bow * math.sin(math.pi * min(1.0, max(0.0, (v.co.x + W / 2) / W))) * math.sin(math.pi * min(1.0, max(0.0, hz)))
        v.co.y += -out if v.co.y < 0 else out
    for f in bm.faces:
        f.material_index = 0
    printed = _child(_new_obj(name + ".print", bm, [ink], coll, smooth=False), root)
    return root


# ======================================================================================================
# dining chair
# ======================================================================================================
CHAIR_DEFAULTS = dict(
    color=CHAIR_COLOR,
    zb=0.392,            # shell underside
    deck=0.425,          # upholstered deck under the seat pad
    seat_h=0.465,        # top of the seat pad crown
    back_h=0.815,        # top of the back
    arm_mid=0.575,       # height of the wing top at the side (90 deg round)
    arm_end=132.0,       # where the wing reaches the seat front (deg round from the back)
    back_flat=24.0,      # flat top of the back (deg each side)
    a0=0.218, a1=0.252,  # half width at the underside / at the top of the back
    b_back=0.205, b_front=0.250,
    recline=0.17,        # back lean, m per m of height
    n_back=2.5, n_front=4.2,
    t_top=0.030, t_deck=0.042, t_front=0.024,
    lumbar=0.010,
    pad=0.040,           # seat pad thickness at the edge
    crown=0.010,
    welt_r=0.0028,
    leg_r0=0.0105, leg_r1=0.0070,
    leg_top=(0.150, 0.118),  # where the legs leave the mounting plate (half x, half y)
    foot_x=0.226, foot_yf=-0.235, foot_yb=0.240,
    wrinkle=0.0012,
    soil=0.4,
    subdiv=2,
)


class _Shell:
    """Plan + section of the upholstered shell. psi = angle round the seat, 0 = straight back (+Y), +-pi = front."""

    def __init__(self, p):
        self.p = p
        bf, ae = p["back_flat"], p["arm_end"]
        self.apron = p["seat_h"] - p["crown"] - 0.003
        f90 = (p["arm_mid"] - self.apron) / (p["back_h"] - self.apron)
        t90 = (90.0 - bf) / (ae - bf)
        self.g = math.log(math.acos(2 * f90 - 1) / math.pi) / math.log(t90)

    def unit(self, psi):
        p = self.p
        f = (1 - math.cos(psi)) / 2
        n = p["n_back"] + (p["n_front"] - p["n_back"]) * f ** 1.3
        s, c = math.sin(psi), math.cos(psi)
        return (math.copysign(abs(s) ** (2 / n), s), math.copysign(abs(c) ** (2 / n), c))

    def half_width(self, z):
        p = self.p
        t = min(1.0, max(0.0, (z - p["zb"]) / (p["back_h"] - p["zb"])))
        return p["a0"] + (p["a1"] - p["a0"]) * t ** 1.2

    def outer(self, psi, z):
        p = self.p
        ux, uy = self.unit(psi)
        x = self.half_width(z) * ux
        if uy > 0:
            y = uy * (p["b_back"] + p["recline"] * max(0.0, z - p["zb"]) ** 1.15)
        else:
            y = uy * p["b_front"]
        return Vector((x, y))

    def normal(self, psi, z):
        e = 1e-3
        t = self.outer(psi + e, z) - self.outer(psi - e, z)
        return Vector((-t.y, t.x)).normalized()

    def top(self, psi):
        p = self.p
        a = abs(math.degrees(psi))
        bf, ae = p["back_flat"], p["arm_end"]
        if a <= bf:
            return p["back_h"]
        if a >= ae:
            return self.apron
        t = (a - bf) / (ae - bf)
        return self.apron + (p["back_h"] - self.apron) * (0.5 + 0.5 * math.cos(math.pi * t ** self.g))

    def thick(self, z, h, psi=0.0):
        p = self.p
        t = min(1.0, max(0.0, (z - p["deck"]) / max(1e-6, h - p["deck"])))
        f = ((1 - math.cos(psi)) / 2) ** 3          # thinner lip at the seat front
        td = p["t_deck"] + (p["t_front"] - p["t_deck"]) * f
        return td + (p["t_top"] - td) * t


def _chair_stations(p):
    ae, bf = p["arm_end"], p["back_flat"]
    out, a = [], -180.0
    while a < 180.0 - 1e-6:
        out.append(a)
        aa = abs(a)
        dense = (ae - 14 <= aa <= ae + 6) or (bf - 6 <= aa <= bf + 12)
        a += 1.25 if dense else 2.5
    return [math.radians(x) for x in out]


def _chair_shell(p, coll, fab, cam, rng, name):
    S = _Shell(p)
    st = _chair_stations(p)
    zb, deck = p["zb"], p["deck"]
    nseed = rng.random() * 100
    bm = bmesh.new()
    soil_l = bm.verts.layers.float.new("soil")
    cols = []
    for psi in st:
        h = S.top(psi)
        a = abs(math.degrees(psi))
        span = h - zb
        r = min(span, 0.06)
        e1, e2 = zb + 0.10 * r, zb + 0.37 * r
        s1, s2 = h - 0.30 * r, h - 0.10 * r          # seam groove, shoulder of the top roll
        sec = [("frac", zb, 0.30, 1), ("frac", zb, 0.62, 1), ("frac", zb, 0.88, 0),
               ("wall", e1, 0.016, 0), ("wall", e2, 0.004, 0)]
        for f in (0.2, 0.4, 0.6, 0.8):
            sec.append(("wall", e2 + (s1 - 0.004 - e2) * f, 0.0, 0))
        sec += [("wall", s1 - 0.0025, 0.0, 0), ("wall", s1, 0.0022, 0), ("wall", s1 + 0.0025, 0.0, 0),
                ("wall", s2, 0.007, 0), ("mid", h + 0.0015, 0.5, 0), ("inn", s2, -0.008, 0)]
        ispan = s2 - (deck + 0.003)
        for f in (0.18, 0.42, 0.66, 0.88):
            sec.append(("inn", s2 - ispan * f, 0.0, 0))
        sec += [("fil", deck + 0.003, 0.016, 0), ("dfrac", deck, 0.72, 0), ("dfrac", deck, 0.40, 0)]
        col = []
        for kind, z, d, mi in sec:
            n2 = S.normal(psi, z)
            if kind == "frac":
                q = S.outer(psi, zb) * d
            elif kind == "wall":
                q = S.outer(psi, z) - n2 * d
            elif kind == "mid":
                q = S.outer(psi, z) - n2 * S.thick(z, h, psi) * d
            elif kind in ("inn", "fil"):
                t = S.thick(z, h, psi)
                t += p["lumbar"] * math.exp(-((z - (deck + 0.20)) / 0.10) ** 2) * max(0.0, math.cos(psi)) ** 2
                q = S.outer(psi, z) - n2 * (t + d)
            else:
                zi = deck + 0.003
                qi = S.outer(psi, zi) - n2 * (S.thick(zi, h, psi) + 0.016)
                q = qi * d
            if kind in ("inn", "fil") and z < deck + 0.12:
                q = q - n2 * noise.noise(Vector((psi * 9.0, z * 30.0, nseed))) * p["wrinkle"]
            v = bm.verts.new((q.x, q.y, z))
            s = 0.0
            if kind in ("wall", "mid", "inn") and z > h - 0.05 and a < 40:
                s = 0.5 * (1 - a / 40)          # hands pull the chair by the top of the back
            if kind in ("wall", "mid") and a > 150 and z > zb + 0.01:
                s = max(s, 0.5)                 # backs of knees on the seat front
            v[soil_l] = s * p["soil"]
            col.append((v, mi))
        cols.append(col)
    pb = bm.verts.new((0, 0, zb))
    pt = bm.verts.new((0, 0, deck))
    pb[soil_l] = pt[soil_l] = 0.0
    N = len(cols)
    faces = []
    for i in range(N):
        A, B = cols[i], cols[(i + 1) % N]
        for j in range(len(A) - 1):
            f = bm.faces.new((A[j][0], A[j + 1][0], B[j + 1][0], B[j][0]))
            f.material_index = 1 if j < 2 else 0
            faces.append((f, i, j))
        bm.faces.new((pb, A[0][0], B[0][0])).material_index = 1
        bm.faces.new((pt, B[-1][0], A[-1][0])).material_index = 0
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # UVs in metres: u = arc length round the seat (per row), v = arc length down the section
    uvl = bm.loops.layers.uv.new("UVMap")
    nrow = len(cols[0])
    U = [[0.0] * nrow for _ in range(N + 1)]
    for j in range(nrow):
        for i in range(1, N + 1):
            U[i][j] = U[i - 1][j] + (cols[i % N][j][0].co - cols[i - 1][j][0].co).length
    V = []
    for i in range(N):
        acc, row = 0.0, [0.0]
        for j in range(1, nrow):
            acc += (cols[i][j][0].co - cols[i][j - 1][0].co).length
            row.append(acc)
        V.append(row)
    for f, i, j in faces:
        i2 = i + 1
        lut = {cols[i][j][0]: (U[i][j], V[i][j]), cols[i][j + 1][0]: (U[i][j + 1], V[i][j + 1]),
               cols[i2 % N][j + 1][0]: (U[i2][j + 1], V[i2 % N][j + 1]), cols[i2 % N][j][0]: (U[i2][j], V[i2 % N][j])}
        for lp in f.loops:
            lp[uvl].uv = lut[lp.vert]
    for f in bm.faces:
        if len(f.verts) == 3:
            for lp in f.loops:
                lp[uvl].uv = (lp.vert.co.x, lp.vert.co.y)
    return _new_obj(name + ".shell", bm, [fab, cam], coll, subdiv=p["subdiv"]), S, st


def _resample_closed(pts, n):
    pts = [Vector(q) for q in pts]
    seglen = [(pts[(i + 1) % len(pts)] - pts[i]).length for i in range(len(pts))]
    L = sum(seglen)
    out, i, acc = [], 0, 0.0
    for k in range(n):
        s = L * k / n
        while acc + seglen[i] < s:
            acc += seglen[i]
            i += 1
        t = (s - acc) / max(1e-9, seglen[i])
        out.append(pts[i].lerp(pts[(i + 1) % len(pts)], t))
    return out


def _chair_pad(p, S, st, coll, fab, rng, name):
    """Loose seat pad: follows the inner wall at the back and sides, runs out over the apron at the front."""
    deck = p["deck"]
    outline = []
    front_w = []
    for psi in st:
        h = S.top(psi)
        zi = deck + 0.003
        n2 = S.normal(psi, zi)
        inner = S.outer(psi, zi) - n2 * (S.thick(zi, h, psi) + 0.016 + 0.001)
        outline.append(inner)
        front_w.append(_smoothstep(100.0, 128.0, abs(math.degrees(psi))))   # the exposed front of the pad
    M_ = 128
    ol = _resample_closed(outline, M_)
    # weights for the resampled outline (nearest station)
    def fw(q):
        best = min(range(len(outline)), key=lambda i: (outline[i] - q).length_squared)
        return front_w[best]
    W = [fw(q) for q in ol]
    c = sum(ol, Vector((0, 0))) / M_
    ztop = p["seat_h"] - p["crown"]
    zbot = deck + 0.001
    bm = bmesh.new()
    soil_l = bm.verts.layers.float.new("soil")
    uvl = bm.loops.layers.uv.new("UVMap")
    nseed = rng.random() * 50
    # ring list from the bottom centre round the side to the top centre: (scale toward c, z, kind)
    rings = [(0.0, zbot, "b"), (0.45, zbot, "b"), (0.80, zbot, "b"), (0.965, zbot + 0.001, "s"),
             (0.993, zbot + 0.006, "s"), (1.0, zbot + 0.4 * (ztop - zbot), "s"), (1.0, ztop - 0.010, "s"),
             (0.998, ztop - 0.004, "w"), (0.990, ztop, "t"), (0.97, ztop + 0.003, "t"), (0.90, 0, "t"),
             (0.72, 0, "t"), (0.48, 0, "t"), (0.24, 0, "t"), (0.0, 0, "t")]
    vrows = []
    for k, (s, z, kind) in enumerate(rings):
        row = []
        if s == 0.0:
            zz = z if kind == "b" else ztop + p["crown"] - 0.003
            v = bm.verts.new((c.x, c.y, zz))
            v[soil_l] = 0.0
            vrows.append([v])
            continue
        for i, q in enumerate(ol):
            pt = c + (q - c) * s
            zz = z
            if kind == "t" and z == 0:
                # crowned top with a shallow seated dish toward the back
                rr = s
                zz = ztop + p["crown"] * (1 - rr * rr) * 0.9 + 0.003
                dish = math.exp(-(((pt.x) / 0.14) ** 2 + ((pt.y - 0.02) / 0.12) ** 2))
                zz -= 0.006 * dish
                zz += noise.noise(Vector((pt.x * 20, pt.y * 20, nseed))) * p["wrinkle"] * 0.6
            v = bm.verts.new((pt.x, pt.y, zz))
            v[soil_l] = p["soil"] * 0.6 * W[i] * (1.0 if kind in ("w", "t", "s") else 0.0) * min(1.0, s)
            row.append(v)
        vrows.append(row)
    for A, B in zip(vrows, vrows[1:]):
        if len(A) == 1:
            for i in range(M_):
                bm.faces.new((A[0], B[i], B[(i + 1) % M_]))
        elif len(B) == 1:
            for i in range(M_):
                bm.faces.new((A[i], A[(i + 1) % M_], B[0]))
        else:
            for i in range(M_):
                bm.faces.new((A[i], A[(i + 1) % M_], B[(i + 1) % M_], B[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        for lp in f.loops:
            co = lp.vert.co
            if abs(f.normal.z) > 0.6:
                lp[uvl].uv = (co.x, co.y)
            else:
                ang = math.atan2(co.y - c.y, co.x - c.x)
                lp[uvl].uv = (ang * 0.22, co.z)
    pad = _new_obj(name + ".pad", bm, [fab], coll, subdiv=p["subdiv"])
    # self-welt along the exposed (front) part of the top edge
    bm = bmesh.new()
    idx = [i for i in range(M_) if W[i] > 0.05]
    if idx:
        # find the contiguous run (the front) in circular order
        start = next(i for i in idx if W[(i - 1) % M_] <= 0.05)
        run = []
        i = start
        while W[i % M_] > 0.05 and len(run) < M_:
            run.append(i % M_)
            i += 1
        run = [(run[0] - 2) % M_, (run[0] - 1) % M_] + run + [(run[-1] + 1) % M_, (run[-1] + 2) % M_]
        pts, radii = [], []
        for k, i in enumerate(run):
            q = ol[i]
            o = (q - c).normalized()
            pt = Vector((q.x + o.x * 0.0018, q.y + o.y * 0.0018, ztop - 0.0035))
            pts.append(pt)
            ramp = min(1.0, k / 4, (len(run) - 1 - k) / 4)
            radii.append(p["welt_r"] * (0.35 + 0.65 * ramp))
        _tube(bm, pts, radii, seg=10)
        uvw = bm.loops.layers.uv.new("UVMap")
        for f in bm.faces:
            for lp in f.loops:
                lp[uvw].uv = (lp.vert.co.x * 0.7 + lp.vert.co.y * 0.7, lp.vert.co.z * 3)
    welt = _new_obj(name + ".welt", bm, [fab], coll, subdiv=1)
    return pad, welt


def _chair_frame(p, coll, rng, name):
    met = powder_black_material()
    nyl = _simple("m13_nylon", "1a1a1a", 0.45)
    zinc = _simple("m13_zinc", "a7a8a6", 0.35, metallic=1.0)
    zb = p["zb"]
    bm = bmesh.new()
    # mounting plate: rounded rectangle, 4 mm, just under the dust cover
    hw, hd, rr = p["leg_top"][0] + 0.022, p["leg_top"][1] + 0.022, 0.03
    pts = []
    for cx, cy, a0 in ((hw - rr, hd - rr, 0), (-hw + rr, hd - rr, 90), (-hw + rr, -hd + rr, 180), (hw - rr, -hd + rr, 270)):
        for k in range(7):
            a = math.radians(a0 + 90 * k / 6)
            pts.append(Vector((cx + rr * math.cos(a), cy + rr * math.sin(a))))
    zt, zbt = zb - 0.0015, zb - 0.0055
    top = [bm.verts.new((q.x, q.y, zt)) for q in pts]
    bot = [bm.verts.new((q.x, q.y, zbt)) for q in pts]
    n = len(pts)
    for i in range(n):
        bm.faces.new((bot[i], bot[(i + 1) % n], top[(i + 1) % n], top[i]))
    bm.faces.new(top)
    bm.faces.new(bot[::-1])
    # screws into the shell's T-nuts
    for sx, sy in ((0.11, 0.09), (-0.11, 0.09), (0.11, -0.09), (-0.11, -0.09)):
        _lathe(bm, [(0, zbt - 0.0018), (0.0035, zbt - 0.0016), (0.0045, zbt - 0.0004), (0.0045, zbt + 0.0002)], seg=16,
               c=(sx, sy, 0), mi=2, cap_top=False, cap_bottom=True)
    # legs: tapered rods welded into short sockets at the plate corners, splayed out to the feet
    feet = [(p["foot_x"], p["foot_yf"]), (-p["foot_x"], p["foot_yf"]), (p["foot_x"], p["foot_yb"]), (-p["foot_x"], p["foot_yb"])]
    lx, ly = p["leg_top"]
    tops = [(lx, -ly), (-lx, -ly), (lx, ly), (-lx, ly)]
    glide_h = 0.008
    for (fx, fy), (tx, ty) in zip(feet, tops):
        T = Vector((tx, ty, zbt - 0.0005))
        F = Vector((fx, fy, glide_h))
        d = (F - T)
        npt = 14
        pts3, radii = [], []
        for k in range(npt + 1):
            t = k / npt
            pts3.append(T + d * t)
            radii.append(p["leg_r0"] + (p["leg_r1"] - p["leg_r0"]) * t ** 0.9)
        _tube(bm, pts3, radii, seg=16)
        # socket: a short flared sleeve at the plate
        sl = [T + d.normalized() * s for s in (0.0, 0.004, 0.018, 0.026)]
        _tube(bm, sl, [p["leg_r0"] + 0.0042, p["leg_r0"] + 0.0040, p["leg_r0"] + 0.0018, p["leg_r0"] + 0.0002], seg=16)
        # glide: a domed nylon foot that stays level on the floor
        c = Vector((fx, fy, 0)) + d.normalized() * 0.0
        g = _lathe(bm, [(0, 0.0), (0.0075, 0.0), (0.0092, 0.0012), (0.0095, 0.004), (p["leg_r1"] + 0.0006, glide_h + 0.003),
                        (0, glide_h + 0.003)], seg=20, c=(fx, fy, 0), mi=1)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _new_obj(name + ".frame", bm, [met, nyl, zinc], coll, sharp_angle=40)


def dining_chair(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=None, name="dining_chair", **params):
    """Original upholstered shell side chair with slim black legs. Front faces local -Y. See CHAIR_DEFAULTS."""
    coll = _coll(collection)
    p = dict(CHAIR_DEFAULTS)
    p.update(params)
    rng = random.Random(seed)
    if seed is not None:
        p["soil"] *= rng.uniform(0.5, 1.3)
        p["wrinkle"] *= rng.uniform(0.7, 1.4)
        p["crown"] *= rng.uniform(0.85, 1.15)
    root = _root(name, location, rotation_z, coll)
    fab = wool_material(p["color"])
    cam = cambric_material()
    shell, S, st = _chair_shell(p, coll, fab, cam, rng, name)
    _child(shell, root)
    pad, welt = _chair_pad(p, S, st, coll, fab, rng, name)
    _child(pad, root)
    _child(welt, root)
    _child(_chair_frame(p, coll, rng, name), root)
    return root


# ======================================================================================================
# a whole set
# ======================================================================================================
def table_set(center=(0, 0), rotation_z=0.0, collection=None, seed=1, kind="dining", n_chairs=None, card=True,
              chair_gap=0.13, jitter=1.0, chair_params=None, table_params=None, name="dining_set"):
    """A marble table with chairs round it (facing in, pulled out a little at random) and a tent card on top.

    Returns the table root; chairs and card are separate roots (so M28 can move chairs), listed in root['m13_parts'].
    """
    coll = _coll(collection)
    rng = random.Random(seed)
    tp = dict(table_params or {})
    cp = dict(chair_params or {})
    tbl = marble_table((center[0], center[1], 0), rotation_z, coll, seed=rng.randint(0, 9999), kind=kind,
                       name=f"{name}.table", **tp)
    R = tbl["m13_radius"]
    H = tbl["m13_top_z"]
    if n_chairs is None:
        n_chairs = {"bistro": 2, "small": 2, "dining": 4}[kind]
    parts = []
    for k in range(n_chairs):
        th = rotation_z + 2 * math.pi * k / n_chairs + math.pi / 2 + rng.uniform(-0.12, 0.12) * jitter
        dist = R + chair_gap + rng.uniform(-0.02, 0.10) * jitter
        x, y = center[0] + dist * math.cos(th), center[1] + dist * math.sin(th)
        rz = math.atan2(-math.cos(th), math.sin(th)) + rng.uniform(-0.15, 0.15) * jitter
        ch = dining_chair((x, y, 0), rz, coll, seed=rng.randint(0, 9999), name=f"{name}.chair{k}", **cp)
        parts.append(ch.name)
    if card:
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(0.0, 0.35) * R
        cd = tent_card((center[0] + r * math.cos(a), center[1] + r * math.sin(a), H), rng.uniform(0, 2 * math.pi), coll,
                       seed=rng.randint(0, 9999), name=f"{name}.card")
        parts.append(cd.name)
    tbl["m13_parts"] = parts
    return tbl
