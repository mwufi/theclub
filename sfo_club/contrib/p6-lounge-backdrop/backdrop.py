"""SFO Club: the lounge seen through the storefront, plus the gradient frosted glass.

Lightweight backdrop (simple geometry + procedural materials, no photos, no image files) of the big
Club lounge beyond the work room's storefront (IMG_4963, video_6.5): perforated "starry" ceiling in an
oval field, stepped soffit rings with warm cove lines, crystal chandeliers, a bar with a wood canopy and
black slatted columns, planter rows, sage tub armchairs on a round dark-green carpet, grey large-format
stone floor with a white marble hex ("tumbling block") threshold at the door, and low-poly mannequin
people (standing and seated). Everything sits at y < front_y (front_y = just behind the storefront
line y = 0 of the SPEC frame) and is built for viewing from inside the room, through the glass, at
3-15 m. Reusable: every builder takes plain parameters and works in any scene.

    import sys; sys.path.insert(0, "/home/claude/sfo_club/lib")
    import bpy, architecture as A, lighting as L, backdrop as B
    room = A.build_room()
    B.apply_storefront_frost(bpy.data.objects["arch.storefront"])   # gradient frost on every pane
    L.apply_room_lighting(room, exterior=False)                     # the backdrop replaces exterior_glow
    B.build_lounge_backdrop(None, width=24.0, depth=15.0)

Public API
----------
build_lounge_backdrop(collection=None, width=24.0, depth=15.0, center_x=1.5, front_y=-0.08, seed=7, ...)
    -> root Empty (all parts parented). See the docstring for every parameter.
frost_gradient_material(name="glass_frost_gradient", z_full=0.85, z_clear=1.40, ...) -> Material
apply_storefront_frost(root, material=None, **kw) -> number of slots replaced
Smaller reusable builders: lounge_chair, person, chandelier, perforated_ceiling_rings, planter_row.
Materials (made on first use, reused by name): see LOUNGE_MATERIALS.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

import materials as M
from architecture import MB, _empty, _parent

LOUNGE_MATERIALS = [
    "lounge_perforated_ceiling", "lounge_floor_stone", "lounge_hex_marble", "lounge_carpet_green",
    "lounge_fabric_sage", "lounge_slat_dark", "lounge_cove", "lounge_crystal", "lounge_screen",
    "lounge_exit_sign", "lounge_backlit_panel", "lounge_skin", "lounge_hair", "lounge_cloth",
    "glass_frost_gradient",
]


# ======================================================================================================
# materials
# ======================================================================================================
def _emission(name, kelvin=3500.0, strength=10.0, color=None):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m, t, b, out = M._new_material(name)
    m.node_tree.nodes.remove(b)
    em = t.node("ShaderNodeEmission")
    if color is None:
        bb = t.node("ShaderNodeBlackbody")
        t.set(bb.inputs[0], t.value("temperature_K", kelvin))
        t.link(bb.outputs[0], em.inputs["Color"])
    else:
        t.link(t.rgb("color", color), em.inputs["Color"])
    t.set(em.inputs["Strength"], t.value("strength", strength))
    t.link(em.outputs[0], out.inputs["Surface"])
    m.diffuse_color = (1.0, 0.9, 0.7, 1.0)
    return m


def _m_perforated_ceiling(name):
    """Light-grey metal panels (1.2 m grid) with random backlit round perforations in drifting clusters.
    params: hole_scale (cells per m), density, hole_size, glow (emission strength), seam"""
    m, t, b, out = M._new_material(name)
    pos = t.texco().outputs["Object"]
    x, y, _ = t.sep(pos)
    # panel seams
    pw = t.value("panel_m", 1.2)
    fu = t.fract(t.div(x, pw)); fv = t.fract(t.div(y, pw))
    du = t.mn(fu, t.sub(1.0, fu)); dv = t.mn(fv, t.sub(1.0, fv))
    seam = t.sub(1.0, t.smooth(t.mul(t.mn(du, dv), pw), 0.002, 0.006))
    # per-panel tone
    pr, _, _ = t.rand3(t.comb(t.floor(t.div(x, pw)), t.floor(t.div(y, pw)), 3.0))
    # holes: two voronoi layers (fine + coarse)
    dens_n, _ = t.noise(pos, scale=0.45, detail=3.0, rough=0.6)
    density = t.value("density", 0.35)
    holes = None
    for sc, rad in ((t.value("hole_scale", 18.0), 0.17), (t.mul(t.value("hole_scale", 18.0), 0.5), 0.13)):
        vo = t.voronoi(t.vmath("MULTIPLY", pos, t.comb(1.0, 1.0, 1.0)), scale=sc, rand=1.0)
        cr, cg, cb = t.sep(vo.outputs["Color"])
        keep = t.math("LESS_THAN", cr, t.mad(t.sub(dens_n, 0.5), 1.6, density))
        r = t.mul(t.mul(t.value("hole_size", 1.0), rad), t.add(0.35, t.mul(cg, 0.9)))
        h = t.mul(t.sub(1.0, t.smooth(vo.outputs["Distance"], t.mul(r, 0.8), r)), keep)
        holes = h if holes is None else t.mx(holes, h)
    base = t.lerp(0.42, 0.55, pr)
    col = t.mixc(seam, t.comb(base, base, t.mul(base, 0.98)), (0.05, 0.05, 0.05, 1.0))
    M.P(b, Base_Color=col, Metallic=0.35, Roughness=0.45)
    bb = t.node("ShaderNodeBlackbody")
    bb.inputs[0].default_value = 4200.0
    M.P(b, Emission_Color=bb.outputs[0], Emission_Strength=t.mul(holes, t.value("glow", 14.0)))
    m.diffuse_color = (0.5, 0.5, 0.5, 1.0)
    return m


def _m_floor_stone(name):
    """Grey large-format porcelain (0.6 x 1.2 m), soft veins, per-tile tone, low roughness (reflects the
    starry ceiling)."""
    m, t, b, out = M._new_material(name)
    pos = t.texco().outputs["Object"]
    x, y, _ = t.sep(pos)
    tw, tl = t.value("tile_w", 0.6), t.value("tile_l", 1.2)
    u, v = t.div(x, tw), t.div(y, tl)
    fu, fv = t.fract(u), t.fract(v)
    g = t.mn(t.mul(t.mn(fu, t.sub(1.0, fu)), tw), t.mul(t.mn(fv, t.sub(1.0, fv)), tl))
    grout = t.sub(1.0, t.smooth(g, 0.0008, 0.0022))
    r1, r2, _ = t.rand3(t.comb(t.floor(u), t.floor(v), 7.0))
    vn, _ = t.noise(t.vmath("ADD", pos, t.comb(t.mul(r1, 40.0), t.mul(r2, 40.0), 0.0)), scale=1.6, detail=6.0,
                    rough=0.6, dist=2.5)
    vein = t.powr(t.sub(1.0, t.absv(t.sub(t.mul(vn, 2.0), 1.0))), 14.0)
    cloud, _ = t.noise(pos, scale=3.0, detail=4.0)
    tone = t.mul(t.lerp(0.88, 1.08, r1), t.lerp(0.92, 1.05, cloud))
    c = t.scalec(M.srgb("7c7e80"), tone)
    c = t.mixc(t.mul(vein, 0.5), c, M.srgb("c4c5c6"))
    c = t.mixc(grout, c, M.srgb("4a4b4c"))
    M.P(b, Base_Color=c, Roughness=t.lerp(0.14, 0.5, grout))
    M.P(b, Normal=t.bump(t.mul(grout, -0.001)))
    m.diffuse_color = M.srgb("7c7e80")
    return m


def _m_hex_marble(name):
    """White marble hexagon mosaic, each hex split into three shaded rhombi ('tumbling blocks') by thin
    grey inlay lines. param hex_size = flat-to-flat (m)."""
    m, t, b, out = M._new_material(name)
    pos = t.texco().outputs["Object"]
    x, y, _ = t.sep(pos)
    s = t.value("hex_size", 0.30)
    px, py = t.div(x, s), t.div(y, s)
    R = math.sqrt(3.0)

    def fm(a, bb):
        return t.math("FLOORED_MODULO", a, bb)
    ax, ay = t.sub(fm(px, 1.0), 0.5), t.sub(fm(py, R), R / 2)
    bx, by = t.sub(fm(t.sub(px, 0.5), 1.0), 0.5), t.sub(fm(t.sub(py, R / 2), R), R / 2)
    la = t.add(t.mul(ax, ax), t.mul(ay, ay))
    lb = t.add(t.mul(bx, bx), t.mul(by, by))
    useb = t.math("GREATER_THAN", la, lb)
    gx, gy = t.lerp(ax, bx, useb), t.lerp(ay, by, useb)
    cid = t.comb(t.floor(t.mul(t.sub(px, gx), 2.0)), t.floor(t.mul(t.sub(py, gy), 2.0)), 1.0)
    agx, agy = t.absv(gx), t.absv(gy)
    d = t.mx(agx, t.add(t.mul(agx, 0.5), t.mul(agy, R / 2)))
    edge = t.sub(0.5, d)
    ang = t.math("ARCTAN2", gy, gx)
    idx = t.floor(t.div(fm(t.add(ang, math.radians(30.0)), 2 * math.pi), 2 * math.pi / 3))
    ln = t.math("SQRT", t.add(t.mul(gx, gx), t.mul(gy, gy)))
    inner = None
    for (dx, dy) in ((0.0, 1.0), (-R / 2, -0.5), (R / 2, -0.5)):
        along = t.add(t.mul(gx, dx), t.mul(gy, dy))
        perp = t.absv(t.sub(t.mul(gx, dy), t.mul(gy, dx)))
        dd = t.lerp(ln, perp, t.math("GREATER_THAN", along, 0.0))
        inner = dd if inner is None else t.mn(inner, dd)
    lw = t.div(0.0035, s)
    grout = t.sub(1.0, t.smooth(edge, lw, t.mul(lw, 1.8)))
    inlay = t.sub(1.0, t.smooth(inner, t.mul(lw, 0.6), t.mul(lw, 1.3)))
    r1, _, _ = t.rand3(cid)
    shade = t.ramp(t.div(idx, 2.0), [(0.0, M.srgb("f3f2ef")), (0.5, M.srgb("dddddb")), (1.0, M.srgb("c6c7c6"))])
    for n in m.node_tree.nodes:
        if n.bl_idname == "ShaderNodeValToRGB":
            n.color_ramp.interpolation = "CONSTANT"
            n.color_ramp.elements[1].position = 0.25
            n.color_ramp.elements[2].position = 0.75
    vn, _ = t.noise(pos, scale=2.5, detail=6.0, dist=3.0)
    vein = t.powr(t.sub(1.0, t.absv(t.sub(t.mul(vn, 2.0), 1.0))), 10.0)
    c = t.scalec(shade, t.lerp(0.95, 1.03, r1))
    c = t.mixc(t.mul(vein, 0.35), c, M.srgb("9a9b9d"))
    c = t.mixc(inlay, c, M.srgb("8d8e90"))
    c = t.mixc(grout, c, M.srgb("707172"))
    M.P(b, Base_Color=c, Roughness=t.lerp(0.12, 0.45, grout))
    M.P(b, Normal=t.bump(t.mul(grout, -0.0008)))
    m.diffuse_color = M.srgb("e0e0de")
    return m


def _m_carpet_green(name):
    m, t, b, out = M._new_material(name)
    pos = t.texco().outputs["Object"]
    n1, _ = t.noise(pos, scale=3.0, detail=4.0)
    n2, _ = t.noise(pos, scale=180.0, detail=2.0)
    c = t.scalec(M.srgb("33493a"), t.mul(t.lerp(0.8, 1.15, n1), t.lerp(0.85, 1.12, n2)))
    M.P(b, Base_Color=c, Roughness=0.95, Sheen_Weight=0.3)
    M.P(b, Normal=t.bump(t.mul(n2, 0.002)))
    m.diffuse_color = M.srgb("33493a")
    return m


def _m_fabric_sage(name):
    m, t, b, out = M._new_material(name)
    pos = t.texco().outputs["Object"]
    n, _ = t.noise(pos, scale=400.0, detail=2.0)
    n1, _ = t.noise(pos, scale=4.0, detail=2.0)
    c = t.scalec(t.rgb("color", M.srgb("8e9270")), t.mul(t.lerp(0.93, 1.05, n), t.lerp(0.95, 1.04, n1)))
    M.P(b, Base_Color=c, Roughness=0.85, Sheen_Weight=0.6, Sheen_Roughness=0.4)
    M.P(b, Normal=t.bump(t.mul(n, 0.0006)))
    m.diffuse_color = M.srgb("8e9270")
    return m


def _m_slat_dark(name):
    """Charcoal vertical slat cladding (bar columns): 4 cm pitch grooves, along whichever horizontal axis."""
    m, t, b, out = M._new_material(name)
    uvw = t.box()
    u, v, w = t.sep(uvw)
    f = t.fract(t.div(u, 0.04))
    groove = t.smooth(t.absv(t.sub(f, 0.5)), 0.32, 0.38)
    c = t.mixc(groove, M.srgb("2a2b2d"), M.srgb("0c0c0d"))
    M.P(b, Base_Color=c, Roughness=0.55)
    M.P(b, Normal=t.bump(t.mul(groove, -0.004)))
    m.diffuse_color = M.srgb("2a2b2d")
    return m


def _m_crystal(name):
    """Chandelier crystal: glossy glass-like surface + warm internal glow."""
    m, t, b, out = M._new_material(name)
    bb = t.node("ShaderNodeBlackbody")
    bb.inputs[0].default_value = 3200.0
    M.P(b, Base_Color=(0.95, 0.95, 0.95, 1.0), Roughness=0.05, Coat_Weight=1.0,
        Emission_Color=bb.outputs[0], Emission_Strength=t.value("glow", 6.0))
    m.diffuse_color = (1, 0.9, 0.7, 1)
    return m


def _m_screen(name):
    """TV screen: blue-cyan gradient emission with soft blocks (no image)."""
    m, t, b, out = M._new_material(name)
    m.node_tree.nodes.remove(b)
    gen = t.texco().outputs["Generated"]
    gx, gy, gz = t.sep(gen)
    n, _ = t.noise(gen, scale=4.0, detail=2.0)
    c = t.ramp(t.lerp(gz, n, 0.4), [(0.0, M.srgb("1d3f73")), (0.5, M.srgb("3a8bd0")), (1.0, M.srgb("d9e7f2"))])
    em = t.node("ShaderNodeEmission")
    t.link(c, em.inputs["Color"])
    t.set(em.inputs["Strength"], t.value("strength", 3.0))
    t.link(em.outputs[0], out.inputs["Surface"])
    return m


def _m_simple(name, hexcol, rough=0.6, sheen=0.0):
    m, t, b, out = M._new_material(name)
    M.P(b, Base_Color=M.srgb(hexcol), Roughness=rough, Sheen_Weight=sheen)
    m.diffuse_color = M.srgb(hexcol)
    return m


CLOTH_COLORS = ["1b1d22", "23262e", "2e3440", "15161a", "4a4d55", "6a6e75", "3b4a63", "5c4a3a", "8a7a66",
                "a33a2e", "c9c2b4", "2f3d33", "7b2d3a", "d9d4cb", "0f1012", "34393f"]
SKIN_COLORS = ["e0b896", "c99a74", "a8764f", "7a5236", "f0c8a8", "8c6046"]


def mat(name):
    """Get-or-create a lounge material (or any materials.py name)."""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    if name in M.NAMES:
        return M.get(name)
    if name == "lounge_perforated_ceiling":
        m = _m_perforated_ceiling(name)
    elif name == "lounge_floor_stone":
        m = _m_floor_stone(name)
    elif name == "lounge_hex_marble":
        m = _m_hex_marble(name)
    elif name == "lounge_carpet_green":
        m = _m_carpet_green(name)
    elif name == "lounge_fabric_sage":
        m = _m_fabric_sage(name)
    elif name == "lounge_slat_dark":
        m = _m_slat_dark(name)
    elif name == "lounge_cove":
        m = _emission(name, 3300.0, 22.0)
    elif name == "lounge_crystal":
        m = _m_crystal(name)
    elif name == "lounge_screen":
        m = _m_screen(name)
    elif name == "lounge_exit_sign":
        m = _emission(name, color=(0.1, 1.0, 0.3, 1.0), strength=6.0)
    elif name == "lounge_backlit_panel":
        m = _emission(name, 4000.0, 2.5)
    elif name == "lounge_hair":
        m = _m_simple(name, "1a1512", 0.5, 0.4)
    elif name.startswith("lounge_skin_"):
        m = _m_simple(name, SKIN_COLORS[int(name.rsplit("_", 1)[1]) % len(SKIN_COLORS)], 0.5)
    elif name.startswith("lounge_cloth_"):
        m = _m_simple(name, CLOTH_COLORS[int(name.rsplit("_", 1)[1]) % len(CLOTH_COLORS)], 0.8, 0.4)
    elif name == "glass_frost_gradient":
        m = frost_gradient_material(name)
    else:
        raise KeyError(name)
    m.name = name
    return m


# ------------------------------------------------------------------------------------------------------
def frost_gradient_material(name="glass_frost_gradient", z_full=0.85, z_clear=1.40, floor_z=0.0,
                            frost_roughness=0.42, milk=0.18, curve=1.6):
    """Architectural glass with an etched-film band that fades out with height (no hard edge).
    Frost amount f = 1 below z_full, 0 above z_clear, smoothstep between (^curve), measured in WORLD z
    minus floor_z, so one material can go on every pane and on a swinging door leaf.
    Roughness = f * frost_roughness; a white translucent layer (weight f * milk) gives the milky look.
    All values are exposed as 'param:' nodes (z_full, z_clear, floor_z, frost_roughness, milk, curve)."""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m, t, b, out = M._new_material(name)
    geo = t.node("ShaderNodeNewGeometry")
    _, _, z = t.sep(geo.outputs["Position"])
    zr = t.sub(z, t.value("floor_z", floor_z))
    f = t.sub(1.0, t.smooth(zr, t.value("z_full", z_full), t.value("z_clear", z_clear)))
    f = t.powr(f, t.value("curve", curve))
    n, _ = t.noise(t.texco().outputs["Object"], scale=700.0, detail=2.0)
    M.P(b, Base_Color=(0.96, 1.0, 0.98, 1.0), Roughness=t.mul(f, t.value("frost_roughness", frost_roughness)),
        Transmission_Weight=1.0, IOR=1.52)
    M.P(b, Normal=t.bump(t.mul(t.mul(n, f), 0.00003)))
    tr = t.node("ShaderNodeBsdfTranslucent")
    tr.inputs["Color"].default_value = (0.92, 0.94, 0.95, 1.0)
    mix = t.node("ShaderNodeMixShader")
    t.link(t.mul(f, t.value("milk", milk)), mix.inputs[0])
    t.link(b.outputs[0], mix.inputs[1])
    t.link(tr.outputs[0], mix.inputs[2])
    t.link(mix.outputs[0], out.inputs["Surface"])
    m.diffuse_color = (0.85, 0.9, 0.9, 0.5)
    return m


def apply_storefront_frost(root, material=None, replace=("glass_clear", "glass_frosted"), **kw):
    """Swap the clear + frosted pane materials of a storefront (architecture.storefront root Empty, or any
    object) for one gradient-frost material. kw go to frost_gradient_material. Returns slots replaced."""
    material = material or frost_gradient_material(**kw)
    obs = [root] + list(root.children_recursive)
    count = 0
    for ob in obs:
        if ob.type != "MESH":
            continue
        for slot in ob.material_slots:
            if slot.material and slot.material.name in replace:
                slot.material = material
                count += 1
        # also the mesh data list (from_pydata storefront uses data-linked slots)
    return count


# ======================================================================================================
# geometry helpers
# ======================================================================================================
def _link(ob, coll):
    coll.objects.link(ob)
    return ob


def _bm_obj(bm, name, mats, coll, smooth=True, bevel=0.0):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    me.shade_smooth() if smooth else me.shade_flat()
    ob = bpy.data.objects.new(name, me)
    if bevel:
        md = ob.modifiers.new("bevel", "BEVEL")
        md.width = bevel
        md.segments = 2
        md.limit_method = "ANGLE"
        md.angle_limit = math.radians(35)
    return _link(ob, coll)


def _tag(bm, verts, mi):
    fs = set()
    for v in verts:
        fs.update(v.link_faces)
    for f in fs:
        f.material_index = mi


def _cyl(bm, p0, p1, r0, r1=None, mi=0, seg=10, squash=1.0):
    """Tapered cylinder between two points; squash scales the local Y (flat torsos)."""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    L = d.length
    if L < 1e-6:
        return
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    mtx = Matrix.Translation((p0 + p1) / 2) @ q.to_matrix().to_4x4() @ Matrix.Diagonal((1, squash, 1, 1))
    res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r0,
                                radius2=r0 if r1 is None else r1, depth=L, matrix=mtx)
    _tag(bm, res["verts"], mi)


def _sphere(bm, c, r, mi=0, scale=(1, 1, 1), seg=10):
    mtx = Matrix.Translation(c) @ Matrix.Diagonal((*scale, 1))
    res = bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(4, seg * 2 // 3), radius=r, matrix=mtx)
    _tag(bm, res["verts"], mi)


def _box(bm, c, size, mi=0, rot_z=0.0):
    mtx = Matrix.Translation(c) @ Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Diagonal((*size, 1))
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=mtx)
    _tag(bm, res["verts"], mi)


def ellipse(cx, cy, a, b, n=96):
    return [(cx + a * math.cos(2 * math.pi * i / n), cy + b * math.sin(2 * math.pi * i / n)) for i in range(n)]


def _rect_hit(cx, cy, dx, dy, rect):
    x0, y0, x1, y1 = rect
    ts = []
    if dx > 1e-9: ts.append((x1 - cx) / dx)
    if dx < -1e-9: ts.append((x0 - cx) / dx)
    if dy > 1e-9: ts.append((y1 - cy) / dy)
    if dy < -1e-9: ts.append((y0 - cy) / dy)
    t = min(ts)
    return (cx + dx * t, cy + dy * t)


# ======================================================================================================
# reusable builders
# ======================================================================================================
def perforated_ceiling_rings(center, rings, field_z, rect, collection, n=128, cove=True, name="lounge.ceiling"):
    """Oval starry ceiling with stepped soffit rings.
    center (x, y); rings = [(a, b, z), ...] semi-axes growing outward, z stepping DOWN outward; the
    perforated field fills ring 0 at field_z. Outside the last ring the soffit runs out to rect
    (x0, y0, x1, y1). Each step has a drywall fascia and (cove=True) a warm LED line along its lip."""
    cx, cy = center
    mb = MB()
    perf, dry, cv = mat("lounge_perforated_ceiling"), mat("drywall_white"), mat("lounge_cove")
    a0, b0, _ = rings[0]
    fx0, fx1 = max(rect[0], cx - a0 - 0.3), min(rect[2], cx + a0 + 0.3)
    fy0, fy1 = max(rect[1], cy - b0 - 0.3), min(rect[3], cy + b0 + 0.3)
    mb.face([(fx0, fy0, field_z), (fx0, fy1, field_z), (fx1, fy1, field_z), (fx1, fy0, field_z)], perf)  # faces down
    prev_z = field_z
    for i, (a, b, z) in enumerate(rings):
        inner = [(cx + a * math.cos(2 * math.pi * k / n), cy + b * math.sin(2 * math.pi * k / n)) for k in range(n)]
        if i + 1 < len(rings):
            a2, b2, _ = rings[i + 1]
            outer = [(cx + a2 * math.cos(2 * math.pi * k / n), cy + b2 * math.sin(2 * math.pi * k / n))
                     for k in range(n)]
        else:
            outer = [_rect_hit(cx, cy, a * math.cos(2 * math.pi * k / n), b * math.sin(2 * math.pi * k / n), rect)
                     for k in range(n)]
        clamp = lambda p: (min(max(p[0], rect[0]), rect[2]), min(max(p[1], rect[1]), rect[3]))
        inner = [clamp(p) for p in inner]
        outer = [clamp(p) for p in outer]
        for k in range(n):
            k2 = (k + 1) % n
            pi0, pi1, po0, po1 = inner[k], inner[k2], outer[k], outer[k2]
            mb.face([(pi0[0], pi0[1], z), (po0[0], po0[1], z), (po1[0], po1[1], z), (pi1[0], pi1[1], z)], dry)
            # fascia (faces inward) + cove line just under the upper level
            mb.face([(pi0[0], pi0[1], z), (pi1[0], pi1[1], z), (pi1[0], pi1[1], prev_z), (pi0[0], pi0[1], prev_z)], dry)
            if cove:
                ins = 0.012
                q0 = (cx + (pi0[0] - cx) * (1 - ins / max(a, 1e-3)), cy + (pi0[1] - cy) * (1 - ins / max(b, 1e-3)))
                q1 = (cx + (pi1[0] - cx) * (1 - ins / max(a, 1e-3)), cy + (pi1[1] - cy) * (1 - ins / max(b, 1e-3)))
                mb.face([(q0[0], q0[1], z + 0.005), (q1[0], q1[1], z + 0.005), (q1[0], q1[1], z + 0.045),
                         (q0[0], q0[1], z + 0.045)], cv)
        prev_z = z
    ob = mb.finish(name, collection, merge=False)
    ob.visible_shadow = True
    return ob


def lounge_chair(location=(0, 0, 0), rot_z=0.0, collection=None, name="lounge_chair", fabric="lounge_fabric_sage",
                 seat_h=0.45, width=0.80):
    """Upholstered tub armchair (sage), wrap-around back shell lower at the arms, 4-star black base.
    Front faces -Y locally; rot_z turns it."""
    coll = collection or bpy.context.collection
    bm = bmesh.new()
    s = width / 0.80
    ro, ri = 0.40 * s, 0.31 * s
    span = math.radians(125.0)
    n = 28
    ring = []
    for k in range(n + 1):
        a = math.radians(90.0) - span + 2 * span * k / n
        ztop = seat_h + 0.20 + 0.16 * max(0.0, math.cos(a - math.radians(90)))
        ring.append((a, ztop))
    zb = seat_h - 0.16
    vs = []
    for a, zt in ring:
        c, sn = math.cos(a), math.sin(a)
        vs.append([bm.verts.new((ro * c, ro * sn, zb)), bm.verts.new((ri * c, ri * sn, zb)),
                   bm.verts.new((ri * c, ri * sn, zt)), bm.verts.new((ro * c, ro * sn, zt))])
    for k in range(n):
        A, B = vs[k], vs[k + 1]
        for j in range(4):
            j2 = (j + 1) % 4
            bm.faces.new((A[j], B[j], B[j2], A[j2]))
    bm.faces.new(vs[0][::-1]); bm.faces.new(vs[-1])
    # seat cushion
    mtx = Matrix.Translation((0, 0.0, seat_h - 0.07)) @ Matrix.Diagonal((1, 1, 1, 1))
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=28, radius1=ri + 0.02, radius2=ri + 0.02, depth=0.14,
                                matrix=mtx)
    _tag(bm, res["verts"], 0)
    # base: column + 4 splayed legs
    _cyl(bm, (0, 0, 0.08), (0, 0, zb), 0.028, mi=1, seg=10)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        _cyl(bm, (0, 0, 0.10), (0.36 * s * math.cos(a), 0.36 * s * math.sin(a), 0.012), 0.014, 0.010, mi=1, seg=6)
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _bm_obj(bm, name, [mat(fabric), mat("metal_black")], coll, smooth=True, bevel=0.012)
    ob.location = location
    ob.rotation_euler = (0, 0, rot_z)
    return ob


def person(location=(0, 0, 0), rot_z=0.0, pose="stand", height=1.72, rng=None, collection=None, name="person",
           seat_h=0.45, bag=None):
    """Low-poly mannequin (reads as a person at 3-15 m and behind frosted glass; no likeness).
    pose: 'stand' | 'sit' (seated on a seat of height seat_h, facing -Y locally) | 'phone' (standing, head
    down, one forearm raised). bag: None | 'backpack' | 'suitcase'."""
    rng = rng or random.Random()
    coll = collection or bpy.context.collection
    h = height
    top = mat(f"lounge_cloth_{rng.randrange(len(CLOTH_COLORS))}")
    bottom = mat(f"lounge_cloth_{rng.choice([0, 1, 2, 3, 6, 14, 15, 4, 7])}")
    skin = mat(f"lounge_skin_{rng.randrange(len(SKIN_COLORS))}")
    mats = [top, bottom, skin, mat("lounge_hair"), mat(f"lounge_cloth_{rng.randrange(len(CLOTH_COLORS))}")]
    bm = bmesh.new()
    sq = 0.62
    if pose == "sit":
        hip_z = seat_h + 0.06
        knee_y = -0.46 * h / 1.72
        for sx in (-0.095, 0.095):
            _cyl(bm, (sx, 0.02, hip_z), (sx * 1.15, knee_y, hip_z + 0.03), 0.075, 0.06, mi=1)
            _cyl(bm, (sx * 1.15, knee_y, hip_z + 0.03), (sx * 1.15, knee_y + 0.05, 0.08), 0.055, 0.045, mi=1)
            _box(bm, (sx * 1.15, knee_y - 0.04, 0.04), (0.10, 0.25, 0.08), mi=4)
        sh_z = hip_z + 0.30 * h
        lean = 0.07
        _cyl(bm, (0, 0.03, hip_z - 0.02), (0, 0.03 + lean, sh_z), 0.17, 0.205, mi=0, seg=12, squash=sq)
        neck = Vector((0, 0.03 + lean - 0.01, sh_z + 0.03))
        for sx in (-1, 1):
            sh = Vector((sx * 0.20, 0.03 + lean, sh_z - 0.03))
            el = Vector((sx * 0.23, -0.02, hip_z + 0.12))
            hd = Vector((sx * 0.14, -0.26, hip_z + 0.16))
            _cyl(bm, sh, el, 0.05, 0.045, mi=0)
            _cyl(bm, el, hd, 0.043, 0.038, mi=0)
            _sphere(bm, hd, 0.04, mi=2, seg=6)
    else:
        hip_z = 0.50 * h
        stance = rng.uniform(-0.04, 0.04)
        for sx in (-0.095, 0.095):
            _cyl(bm, (sx, stance * (1 if sx > 0 else -1), 0.07), (sx * 0.9, 0, hip_z), 0.055, 0.075, mi=1)
            _box(bm, (sx, -0.04 + stance * (1 if sx > 0 else -1), 0.04), (0.10, 0.26, 0.08), mi=4)
        sh_z = 0.81 * h
        _cyl(bm, (0, 0, hip_z - 0.04), (0, 0.01, sh_z), 0.17, 0.205, mi=0, seg=12, squash=sq)
        neck = Vector((0, 0.0, sh_z + 0.03))
        for sx in (-1, 1):
            sh = Vector((sx * 0.20, 0.0, sh_z - 0.03))
            if pose == "phone" and sx == 1:
                el = Vector((sx * 0.22, 0.02, sh_z - 0.30))
                hd = Vector((sx * 0.10, -0.22, sh_z - 0.18))
            else:
                el = Vector((sx * 0.235, 0.02, sh_z - 0.30))
                hd = Vector((sx * 0.24, 0.0, sh_z - 0.56))
            _cyl(bm, sh, el, 0.05, 0.045, mi=0)
            _cyl(bm, el, hd, 0.043, 0.038, mi=0)
            _sphere(bm, hd, 0.04, mi=2, seg=6)
    _cyl(bm, neck, neck + Vector((0, 0, 0.07)), 0.05, 0.048, mi=2, seg=8)
    head_r = 0.064 * h
    tilt = -0.05 if pose == "phone" else 0.0
    hc = neck + Vector((0, tilt, 0.06 + head_r))
    _sphere(bm, hc, head_r, mi=2, scale=(0.85, 0.95, 1.05), seg=12)
    hair_kind = rng.random()
    if hair_kind < 0.85:
        _sphere(bm, hc + Vector((0, 0.018, 0.022)), head_r * 1.04, mi=3, scale=(0.88, 0.95, 0.95), seg=12)
    if hair_kind > 0.7:   # long hair / hood
        _cyl(bm, hc + Vector((0, 0.04, 0.0)), hc + Vector((0, 0.06, -0.20)), head_r * 0.85, head_r * 0.7, mi=3,
             squash=0.6)
    if bag == "backpack":
        bz = (hip_z + 0.30 * h) if pose == "sit" else sh_z - 0.22
        _box(bm, (0, 0.20 if pose != "sit" else 0.24, bz), (0.30, 0.16, 0.42), mi=4)
    bm.normal_update()
    ob = _bm_obj(bm, name, mats, coll, smooth=True)
    ob.location = location
    ob.rotation_euler = (0, 0, rot_z)
    kids = [ob]
    if bag == "suitcase":
        sb = bmesh.new()
        _box(sb, (0.0, 0.0, 0.33), (0.40, 0.24, 0.62), mi=0)
        _cyl(sb, (-0.12, 0.0, 0.64), (-0.12, 0.0, 0.98), 0.008, mi=1, seg=6)
        _cyl(sb, (0.12, 0.0, 0.64), (0.12, 0.0, 0.98), 0.008, mi=1, seg=6)
        _box(sb, (0.0, 0.0, 0.98), (0.26, 0.025, 0.025), mi=1)
        so = _bm_obj(sb, name + ".suitcase", [mat(f"lounge_cloth_{rng.choice([9, 10, 5, 0, 6])}"),
                                              mat("metal_chrome")], coll, smooth=False, bevel=0.02)
        side = 0.42 if rng.random() < 0.5 else -0.42
        so.location = Vector(location) + Matrix.Rotation(rot_z, 3, "Z") @ Vector((side, 0.05, 0))
        so.rotation_euler = (0, 0, rot_z + rng.uniform(-0.3, 0.3))
        kids.append(so)
    return kids


def chandelier(location, radius=0.45, n=90, rng=None, collection=None, name="chandelier", drop=0.9):
    """Cluster of glowing crystal drops in a squashed sphere shell, hung on a thin rod."""
    rng = rng or random.Random(3)
    coll = collection or bpy.context.collection
    bm = bmesh.new()
    for _ in range(n):
        th = rng.uniform(0, 2 * math.pi)
        ph = math.acos(rng.uniform(-1, 1))
        rr = radius * rng.uniform(0.7, 1.0)
        p = Vector((rr * math.sin(ph) * math.cos(th), rr * math.sin(ph) * math.sin(th), 0.6 * rr * math.cos(ph)))
        r = rng.uniform(0.018, 0.04)
        mtx = Matrix.Translation(p) @ Matrix.Diagonal((1, 1, 2.2, 1))
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r, matrix=mtx)
        _tag(bm, res["verts"], 0)
    _cyl(bm, (0, 0, 0.0), (0, 0, drop), 0.006, mi=1, seg=6)
    ob = _bm_obj(bm, name, [mat("lounge_crystal"), mat("metal_chrome")], coll, smooth=False)
    ob.location = location
    return ob


def planter_row(p0, p1, collection=None, height=0.55, depth=0.45, rng=None, name="planter"):
    """Long dark planter box topped with bushy greenery (moss_preserved clumps)."""
    rng = rng or random.Random(5)
    coll = collection or bpy.context.collection
    a, b = Vector((*p0, 0)), Vector((*p1, 0))
    L = (b - a).length
    ang = math.atan2(b.y - a.y, b.x - a.x)
    bm = bmesh.new()
    _box(bm, (L / 2, 0, height / 2), (L, depth, height), mi=0)
    k = int(L / 0.22) + 1
    for i in range(k):
        x = L * (i + 0.5) / k + rng.uniform(-0.05, 0.05)
        r = rng.uniform(0.18, 0.30)
        mtx = Matrix.Translation((x, rng.uniform(-0.08, 0.08), height + r * 0.5)) @ Matrix.Diagonal((1, 1, 0.9, 1))
        res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r, matrix=mtx)
        for v in res["verts"]:
            v.co += v.normal * rng.uniform(-0.04, 0.05)
        _tag(bm, res["verts"], 1)
    ob = _bm_obj(bm, name, [mat("plastic_black"), mat("moss_preserved")], coll, smooth=True)
    ob.location = a
    ob.rotation_euler = (0, 0, ang)
    return ob


def _disc(cx, cy, r, z, matname, coll, name, n=96, thick=0.008):
    mb = MB()
    pts = [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
    mb.prism(pts, z, z + thick, mat(matname))
    return mb.finish(name, coll)


# ======================================================================================================
# the lounge
# ======================================================================================================
def build_lounge_backdrop(collection=None, width=24.0, depth=15.0, center_x=1.5, front_y=-0.08, seed=7,
                          door=(0.10, 1.05), field_z=3.75, rings=None, ring_center=None,
                          carpet=(0.9, -4.7, 3.4), hex_zone=None, people=40, seated_frac=0.6,
                          chair_groups=None, bar=True, lights=True, light_watts=150.0, light_kelvin=3800.0,
                          ceiling_glow=14.0, name="lounge"):
    """Build the Club lounge beyond the storefront (everything at y < front_y).

    collection   target collection (None: new 'SFO_Lounge_Backdrop' under the scene collection)
    width, depth lounge footprint: x in center_x +- width/2, y from front_y back to front_y - depth
    door         storefront door u-range (x) — the hex marble threshold sits in front of it
    field_z      height of the perforated starry ceiling field
    rings        [(a, b, z), ...] oval soffit steps around ring_center (default: 2 steps 3.30 / 3.00 m)
    carpet       (x, y, radius) of the round dark-green carpet; chairs cluster on it
    hex_zone     plan polygon of the hex marble floor (default: wedge in front of the door)
    people       number of mannequins; seated_frac of the chairs get a seated person
    chair_groups [(x, y, n_chairs), ...] lounge-chair clusters around side tables (default layout)
    bar          wood-canopy bar with black slatted columns and hoop pendants at the left
    lights       grid of 12 wide soft spots under the soffit (light_watts each) to lift chairs + floor
    ceiling_glow emission strength of the ceiling perforations
    Returns the root Empty (custom props: sfo_kind='lounge_backdrop', bounds)."""
    rng = random.Random(seed)
    if collection is None:
        collection = bpy.data.collections.new("SFO_Lounge_Backdrop")
        bpy.context.scene.collection.children.link(collection)
    coll = collection
    x0, x1 = center_x - width / 2, center_x + width / 2
    yb = front_y - depth
    rect = (x0, yb, x1, front_y)
    parts = []
    # ---------------- floor
    mb = MB()
    mb.face([(x0, yb, 0.0), (x1, yb, 0.0), (x1, front_y, 0.0), (x0, front_y, 0.0)], mat("lounge_floor_stone"))
    parts.append(mb.finish(f"{name}.floor", coll))
    dx0, dx1 = door
    hz = hex_zone or [(dx1 + 0.35, front_y), (dx0 - 2.2, front_y), (dx0 - 2.2, front_y - 1.9),
                      (dx0 - 0.9, front_y - 1.75)]
    mb = MB()
    mb.prism(hz, 0.0, 0.003, mat("lounge_hex_marble"), sides=False)
    parts.append(mb.finish(f"{name}.hex_threshold", coll))
    if carpet:
        parts.append(_disc(carpet[0], carpet[1], carpet[2], 0.0, "lounge_carpet_green", coll, f"{name}.carpet",
                           thick=0.010))
    # ---------------- ceiling
    rc = ring_center or (center_x + 0.5, front_y - 5.2)
    rings = rings or [(7.5, 5.6, 3.30), (10.0, 7.6, 3.00)]
    parts.append(perforated_ceiling_rings(rc, rings, field_z, rect, coll, name=f"{name}.ceiling"))
    zc = rings[-1][2]
    # ---------------- walls (white) + back-wall doors/panels
    mb = MB()
    dry = mat("drywall_white")
    mb.face([(x0, yb, 0), (x1, yb, 0), (x1, yb, zc), (x0, yb, zc)], dry)             # back, faces +y
    mb.face([(x0, front_y, 0), (x0, yb, 0), (x0, yb, zc), (x0, front_y, zc)], dry)    # left, faces +x
    mb.face([(x1, yb, 0), (x1, front_y, 0), (x1, front_y, zc), (x1, yb, zc)], dry)    # right, faces -x
    blk, glow = mat("metal_black"), mat("lounge_backlit_panel")
    for i, xc in enumerate([center_x - 1.2, center_x + 0.2, center_x + 1.6, center_x + 3.0]):
        mb.box(xc - 0.6, xc + 0.6, yb + 0.002, yb + 0.06, 0.0, 2.45, blk)
        mb.box(xc - 0.53, xc + 0.53, yb + 0.06, yb + 0.07, 0.06, 2.38, glow if i % 2 == 0 else mat("glass_clear"))
    mb.box(center_x + 4.2, center_x + 6.4, yb + 0.002, yb + 0.05, 0.0, zc, mat("wood_cabinet_oak"))   # wood panel
    mb.box(center_x - 3.0, center_x - 2.7, yb + 0.002, yb + 0.06, 2.55, 2.70, mat("lounge_exit_sign"))
    # partition stub with a TV near the storefront (left of the door as seen from the room)
    px = center_x + 3.4
    mb.box(px, px + 0.15, front_y - 4.2, front_y - 0.9, 0.0, zc, dry)
    mb.box(px - 0.06, px, front_y - 2.9, front_y - 1.9, 1.35, 1.95, blk)
    mb.box(px - 0.065, px - 0.06, front_y - 2.87, front_y - 1.93, 1.38, 1.92, mat("lounge_screen"))
    parts.append(mb.finish(f"{name}.walls", coll))
    # ---------------- bar (left of the lounge as seen from the room = +x side)
    if bar:
        bx, by = center_x + 6.0, front_y - 6.8
        mb = MB()
        oak, slat = mat("wood_cabinet_oak"), mat("lounge_slat_dark")
        mb.box(bx - 2.6, bx + 2.6, by - 1.3, by + 1.3, 2.55, 2.95, oak)                      # canopy
        for cxp in (bx - 2.0, bx + 1.6):
            mb.box(cxp - 0.40, cxp + 0.40, by - 0.40, by + 0.40, 0.0, 2.55, slat)               # columns
        mb.box(bx - 1.6, bx + 1.2, by + 0.35, by + 0.95, 0.0, 1.02, oak)                        # counter
        mb.box(bx - 1.65, bx + 1.25, by + 0.32, by + 0.98, 1.02, 1.06, mat("quartz_white"))
        mb.box(bx - 1.5, bx + 1.1, by - 1.25, by - 0.95, 0.9, 2.2, mat("metal_black"))          # back shelving
        mb.box(bx - 1.45, bx + 1.05, by - 0.95, by - 0.93, 1.0, 2.1, glow)
        parts.append(mb.finish(f"{name}.bar", coll, bevel=0.004))
        mb = MB()
        cv = mat("lounge_cove")
        for k, hx in enumerate((bx - 1.0, bx, bx + 1.0)):
            pts = ellipse(hx, by + 0.1, 0.28, 0.28, 24)
            mb.ribbon(pts + [pts[0]], 2.05, 2.08, cv)
            mb.ribbon(pts + [pts[0]], 2.05, 2.08, cv, flip=True)
        parts.append(mb.finish(f"{name}.bar_hoops", coll, merge=False))
    # ---------------- planters + chandeliers
    parts.append(planter_row((center_x - 3.0, front_y - 9.6), (center_x + 3.5, front_y - 9.6), coll, rng=rng,
                             name=f"{name}.planter_back"))
    parts.append(planter_row((center_x + 2.0, front_y - 6.2), (center_x + 3.6, front_y - 6.2), coll, rng=rng,
                             name=f"{name}.planter_mid", height=0.45))
    for (cxp, cyp, cz) in ((center_x - 0.8, front_y - 11.0, 2.55), (center_x + 5.0, front_y - 10.6, 2.5),
                           (center_x - 6.0, front_y - 9.5, 2.5)):
        parts.append(chandelier((cxp, cyp, cz), rng=rng, collection=coll, name=f"{name}.chandelier",
                                drop=max(0.1, zc - cz)))
    # ---------------- chairs + side tables
    groups = chair_groups or [
        (carpet[0] - 0.4, carpet[1] + 1.9, 3), (carpet[0] + 1.6, carpet[1] + 0.6, 3),
        (carpet[0] - 1.9, carpet[1] + 0.2, 4), (carpet[0] + 0.3, carpet[1] - 1.5, 3),
        (carpet[0] - 4.8, carpet[1] + 2.0, 3), (carpet[0] - 5.2, carpet[1] - 1.0, 3),
        (carpet[0] + 4.2, carpet[1] - 0.8, 2), (carpet[0] - 2.4, carpet[1] - 3.6, 3),
    ]
    seats = []
    for gi, (gx, gy, nc) in enumerate(groups):
        mb = MB()
        tp = [(gx + 0.25 * math.cos(2 * math.pi * k / 20), gy + 0.25 * math.sin(2 * math.pi * k / 20))
              for k in range(20)]
        mb.prism(tp, 0.0, 0.50, mat("wood_desk_walnut"))
        parts.append(mb.finish(f"{name}.table", coll))
        a0 = rng.uniform(0, 2 * math.pi)
        for k in range(nc):
            a = a0 + 2 * math.pi * k / nc + rng.uniform(-0.25, 0.25)
            r = 0.95 + rng.uniform(-0.05, 0.1)
            px_, py_ = gx + r * math.cos(a), gy + r * math.sin(a)
            # chair front (-Y local) must face the table: local -Y -> direction to centre
            face = math.atan2(gy - py_, gx - px_)
            rz = face + math.pi / 2
            rz += rng.uniform(-0.3, 0.3)
            if py_ > front_y - 0.6:
                continue
            parts.append(lounge_chair((px_, py_, 0.0), rz, coll, name=f"{name}.chair"))
            seats.append((px_, py_, rz))
    # ---------------- people
    rng.shuffle(seats)
    n_seated = min(len(seats), int(round(people * seated_frac)))
    for i in range(n_seated):
        sx, sy, rz = seats[i]
        parts += person((sx, sy + 0.0, 0.0), rz, "sit", rng.uniform(1.55, 1.85), rng, coll, f"{name}.person",
                        bag="backpack" if rng.random() < 0.2 else None)
    occupied = [(s[0], s[1]) for s in seats] + [(g[0], g[1]) for g in groups]
    n_stand = max(0, people - n_seated)
    tries = 0
    placed = 0
    while placed < n_stand and tries < 2000:
        tries += 1
        if rng.random() < 0.3 and bar:
            px_, py_ = center_x + 6.0 + rng.uniform(-1.6, 1.4), front_y - 6.8 + rng.uniform(1.3, 2.6)
        else:
            px_ = rng.uniform(center_x - 7.0, center_x + 7.5)
            py_ = rng.uniform(front_y - 12.0, front_y - 2.2)
        if any((px_ - ox) ** 2 + (py_ - oy) ** 2 < 0.75 ** 2 for ox, oy in occupied):
            continue
        rz = rng.uniform(0, 2 * math.pi)
        pose = "phone" if rng.random() < 0.35 else "stand"
        bag = rng.choice([None, None, "backpack", "suitcase"])
        parts += person((px_, py_, 0.0), rz, pose, rng.uniform(1.55, 1.90), rng, coll, f"{name}.person", bag=bag)
        occupied.append((px_, py_))
        placed += 1
    # ---------------- lights (soft, invisible to camera)
    if lights:
        # wide spots with a tiny radius: they never show up in camera or glossy rays (area lights would)
        from lighting import kelvin_to_rgb
        cols, rows = 4, 3
        for i in range(cols):
            for j in range(rows):
                ld = bpy.data.lights.new(f"{name}.fill", "SPOT")
                ld.energy = light_watts
                ld.spot_size = math.radians(150.0)
                ld.spot_blend = 1.0
                ld.shadow_soft_size = 0.05
                ld.color = kelvin_to_rgb(light_kelvin)
                lo = bpy.data.objects.new(f"{name}.fill", ld)
                lo.location = (x0 + width * (i + 0.5) / cols, front_y - 1.0 - (depth - 1.0) * (j + 0.5) / rows,
                               zc - 0.05)
                coll.objects.link(lo)
                parts.append(lo)
    pc = mat("lounge_perforated_ceiling")
    for nd in pc.node_tree.nodes:
        if nd.name == "param:glow":
            nd.outputs[0].default_value = ceiling_glow
    root = _empty(f"{name}.root", coll)
    _parent([p for p in parts if p.parent is None], root)
    root["sfo_kind"] = "lounge_backdrop"
    root["bounds"] = [x0, yb, x1, front_y]
    return root
