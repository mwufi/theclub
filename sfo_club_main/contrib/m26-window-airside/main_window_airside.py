"""M26 window-airside: the lounge's floor-to-ceiling window wall, its glass guard, and the airside view beyond.

Reference photos: IMG_4987 and IMG_4992 (the window wall behind the bar-zone club chairs), IMG_4978 (the glass rail at
the fireplace overlook, with the window beyond the stair void), the public photo corgan/TheClubSFO_013 (glass stair rail).

What the photos show, and what this module builds from them
-----------------------------------------------------------
* The lounge glazing is FRAMELESS and BUTT-GLAZED: tall low-iron panes about 1.5 m wide, joined by thin dark
  silicone joints (the fine vertical lines in 4987/4992), held in a black head channel tucked into the ceiling and a
  shoe at the floor. There are no visible mullions on the lounge side, so `fins_every` defaults to 0 (glass fins can
  be switched on).
* A warm, glowing horizontal line crosses every pane at about rail height (~1.07 m) in 4987 and 4992. Read: a
  frameless laminated glass guard in a floor shoe just inside the window, edge-lit from the shoe, so its polished top
  edge glows. That is the "sill line" here. The same guard (without the glow) is the rail over the stair void in 4978.
* Through the glass: the terminal concourse BELOW (the lounge is a mezzanine). Its white ceiling slopes up away from
  the lounge, with long linear light slots (the diagonal streaks in 4992); square white columns stand along the far
  side; the far curtain wall has a strong horizontal transom grid. Beyond: a grey standing-seam pier roof with jet
  bridges, parked airliners, apron masts and a pale, bright overcast sky (the photos clip it to near white).

Local frame (every builder): the glass plane is local y = 0, the wall runs along local +x from 0 to `length`,
the ROOM is on local +y and the airside on local -y, floor at z = 0. Builders take
(location, rotation_z, collection, seed, **params) and return the root Empty; all parts are children with identity
local transforms (object-space materials stay at real scale).

    import sys; sys.path[:0] = ["/mnt/project-files/sfo_club/lib", "<this folder>"]
    import main_window_airside as W
    W.place_in_room()                 # window wall + guard + view at M0's window line, sky world, daylight fill
    # or piece by piece:
    wall = W.window_wall(location=(-21, 22, 0), rotation_z=-math.pi/2, length=16.0)
    view = W.airside_view(location=(-21, 22, 0), rotation_z=-math.pi/2, length=16.0)
    rail = W.glass_guard(path=[(0, 0), (5.8, 0)], location=(12.0, -0.8, 0), rotation_z=math.pi/2, edge_glow=0.0)
    plane = W.airliner(location=(0, -60, -9.3), rotation_z=0.0)
    W.overcast_sky(strength=4.0); W.daylight_fill(wall)

No logos, no text, no real liveries: the aircraft are a generic original twin-jet in plain white with a grey belly
and a dark tail.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

try:
    import materials as M          # SFO library (lib/); only drywall_white is borrowed
except Exception:                  # pragma: no cover - module still works stand-alone
    M = None

LOWIRON_TINT = (0.975, 0.995, 0.990)   # low-iron float: nearly colourless face, faint aqua edge

# --------------------------------------------------------------------------------------------- defaults
WALL_DEFAULTS = dict(
    length=16.0,           # m along local x
    head_z=2.75,           # underside of the head channel (M0: window head 2.75)
    panel_w=1.52,          # nominal pane width; the run is divided into equal panes near this
    glass_t=0.0215,        # 10 + 1.52 PVB + 10 mm laminated low-iron
    joint_w=0.010,         # structural silicone butt joint
    head_pocket=0.20,      # drywall bulkhead depth above head_z hiding the channel
    head_depth=0.30,       # bulkhead width (room side) ...
    head_depth_out=0.12,   # ... and airside
    channel_h=0.022,       # visible black channel legs below the head / above the floor
    shoe_h=0.060,          # visible floor shoe height (black anodised)
    shoe_w=0.060,
    fins_every=0,          # >0: a glass fin every N joints on the room side (off: the photos show none)
    fin_depth=0.30,
    end_jambs=True,        # white drywall returns at both ends
    jamb_depth=0.35,
    guard=True,            # the edge-lit glass guard just inside the window
    guard_offset=0.30,     # m into the room from the glass line
    guard_height=1.07,
    guard_glow=6.0,        # emission strength of the lit top edge (0 = dark edge)
    guard_kelvin=2700.0,
    room_ceiling=True,     # a strip of white ceiling at head height so the bulkhead has something to meet
)

GUARD_DEFAULTS = dict(
    height=1.07, panel_w=1.25, thickness=0.0175, gap=0.008, z0=0.0,
    shoe=True, shoe_h=0.10, shoe_w=0.075, shoe_finish="satin",   # satin stainless cladding / "black"
    edge_glow=0.0, kelvin=2700.0, top_cap=False,
)

VIEW_DEFAULTS = dict(
    length=16.0,
    margin=40.0,              # concourse built this far beyond both ends of the window
    drop=4.6,                 # lounge floor above the concourse floor
    concourse_w=21.0,         # glass line to far curtain wall
    ceiling_near=3.55,        # concourse ceiling at the lounge face (above the lounge head, so it shows through)
    ceiling_far=6.8,          # ... at the far wall
    column_pitch=9.15, column_size=(1.25, 0.75), column_inset=2.2,
    far_mullion=1.55,         # far curtain wall mullion pitch
    far_transoms=(0.05, 2.45, 4.6, 6.8),   # heights above the CONCOURSE floor
    apron_drop=5.0,           # concourse floor above the apron
    gates=3, gate_pitch=48.0, gate_offset=-14.0,   # our side: aircraft nose-in at the far wall
    pier_distance=175.0,      # opposite pier, from the glass line
    pier_planes=4,
    people=10,
    hills=True,
)


# ============================================================================================= helpers
def _coll(collection):
    return collection or bpy.context.scene.collection


def _root(name, location, rotation_z, collection, kind):
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_type = "PLAIN_AXES"
    ob.empty_display_size = 0.5
    ob.location = location
    ob.rotation_euler = (0.0, 0.0, rotation_z)
    ob["sfo_kind"] = kind
    _coll(collection).objects.link(ob)
    return ob


def _finish(bm, name, mats, parent, collection, smooth=False, bevel=None):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    _coll(collection).objects.link(ob)
    if parent is not None:
        ob.parent = parent
        ob.matrix_parent_inverse = Matrix.Identity(4)
    if bevel:
        md = ob.modifiers.new("bevel", "BEVEL")
        md.width = bevel
        md.segments = 1
        md.limit_method = "ANGLE"
        md.harden_normals = False
    return ob


def _box(bm, x0, x1, y0, y1, z0, z1, mi=0, mat=None):
    """Axis-aligned box (optionally transformed by 4x4 `mat`) into bm with material index mi."""
    vs = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
          (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    if mat is not None:
        vs = [tuple(mat @ Vector(v)) for v in vs]
    v = [bm.verts.new(p) for p in vs]
    fs = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    out = []
    for f in fs:
        face = bm.faces.new([v[i] for i in f])
        face.material_index = mi
        out.append(face)
    return out


def _quad(bm, pts, mi=0):
    f = bm.faces.new([bm.verts.new(p) for p in pts])
    f.material_index = mi
    return f


def _cyl(bm, p0, p1, r0, r1=None, seg=16, mi=0, caps=True):
    r1 = r0 if r1 is None else r1
    p0, p1 = Vector(p0), Vector(p1)
    ax = (p1 - p0)
    L = ax.length
    ax.normalize()
    ref = Vector((0, 0, 1)) if abs(ax.z) < 0.9 else Vector((1, 0, 0))
    u = ax.cross(ref).normalized()
    w = ax.cross(u)
    ra, rb = [], []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        d = u * math.cos(a) + w * math.sin(a)
        ra.append(bm.verts.new(p0 + d * r0))
        rb.append(bm.verts.new(p1 + d * r1))
    for i in range(seg):
        j = (i + 1) % seg
        f = bm.faces.new((ra[i], ra[j], rb[j], rb[i]))
        f.material_index = mi
    if caps:
        f = bm.faces.new(list(reversed(ra)))
        f.material_index = mi
        f = bm.faces.new(rb)
        f.material_index = mi


def _loft(bm, rings, mi=0, close_start=True, close_end=True):
    """rings: list of equal-length vertex-position lists -> quad strip mesh (closed loops)."""
    vr = [[bm.verts.new(p) for p in r] for r in rings]
    n = len(rings[0])
    for a, b in zip(vr[:-1], vr[1:]):
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = mi
    if close_start:
        f = bm.faces.new(list(reversed(vr[0])))
        f.material_index = mi
    if close_end:
        f = bm.faces.new(vr[-1])
        f.material_index = mi
    return vr


def _kelvin(k):
    try:
        import lighting as L
        return tuple(L.kelvin_to_rgb(k))[:3]
    except Exception:
        t = k / 100.0
        r = 1.0 if t <= 66 else min(1.0, 1.292936186 * (t - 60) ** -0.1332047592)
        g = (0.390081579 * math.log(t) - 0.631841444) if t <= 66 else 1.129890861 * (t - 60) ** -0.0755148492
        b = 1.0 if t >= 66 else (0.0 if t <= 19 else 0.543206789 * math.log(t - 10) - 1.196254089)
        return (r, max(0, min(1, g)), max(0, min(1, b)))


# ============================================================================================= materials
def _new_mat(name):
    m = bpy.data.materials.get(name)
    if m:
        return m, None
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    return m, nt


def _principled(nt):
    return next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")


def _set(b, **kw):
    for k, v in kw.items():
        b.inputs[k.replace("_", " ")].default_value = v


def _simple(name, rgb, rough=0.5, metal=0.0, coat=0.0, spec=0.5, aniso=0.0):
    m, nt = _new_mat(name)
    if nt is None:
        return m
    b = _principled(nt)
    _set(b, Base_Color=(*rgb, 1.0), Roughness=rough, Metallic=metal)
    b.inputs["Specular IOR Level"].default_value = spec
    if coat:
        b.inputs["Coat Weight"].default_value = coat
    if aniso:
        b.inputs["Anisotropic"].default_value = aniso
    m.diffuse_color = (*rgb, 1.0)
    return m


def _pane_switch(m, nt, out_socket, tint=(0.90, 0.93, 0.92)):
    """Camera + glossy rays see the real dielectric; shadow, diffuse and transmission-bounce rays see a thin
    tinted transparent sheet. A flat pane barely displaces a ray, so this is physically fair, and it lets the
    sky light the concourse and the room without caustics (Cycles blocks light behind refractive glass
    otherwise: SFO Q10 / voxel V1 gotcha)."""
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    lp = nt.nodes.new("ShaderNodeLightPath")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (*tint, 1.0)
    mx_ = nt.nodes.new("ShaderNodeMath")
    mx_.operation = "MAXIMUM"
    nt.links.new(lp.outputs["Is Shadow Ray"], mx_.inputs[0])
    nt.links.new(lp.outputs["Is Diffuse Ray"], mx_.inputs[1])
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(mx_.outputs[0], mix.inputs["Fac"])
    nt.links.new(out_socket, mix.inputs[1])
    nt.links.new(tr.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    m["m26_pane"] = 1


def mat_glass_lowiron(name="m26_glass_lowiron", absorb=0.9):
    """Laminated low-iron glass: clear dielectric (IOR 1.52, roughness 0), a faint aqua volume absorption that
    only shows edge-on at the butt joints, plus the pane switch (see _pane_switch)."""
    m, nt = _new_mat(name)
    if nt is None:
        return m
    b = _principled(nt)
    _set(b, Base_Color=(1.0, 1.0, 1.0, 1.0), Roughness=0.0, IOR=1.52)
    b.inputs["Transmission Weight"].default_value = 1.0
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    va = nt.nodes.new("ShaderNodeVolumeAbsorption")
    va.inputs["Color"].default_value = (*LOWIRON_TINT, 1.0)
    va.inputs["Density"].default_value = absorb
    nt.links.new(va.outputs[0], out.inputs["Volume"])
    _pane_switch(m, nt, b.outputs[0])
    m.diffuse_color = (0.85, 0.92, 0.92, 0.25)
    return m


def mat_glass_float(name="m26_glass_float"):
    """Ordinary green-edged float glass for the far concourse wall (thin, no volume)."""
    m, nt = _new_mat(name)
    if nt is None:
        return m
    b = _principled(nt)
    _set(b, Base_Color=(0.93, 0.98, 0.96, 1.0), Roughness=0.0, IOR=1.52)
    b.inputs["Transmission Weight"].default_value = 1.0
    _pane_switch(m, nt, b.outputs[0], tint=(0.80, 0.86, 0.85))
    return m


def mat_edge_glow(strength=6.0, kelvin=2700.0, name=None):
    name = name or f"m26_edge_glow_{int(kelvin)}_{strength:.1f}"
    m, nt = _new_mat(name)
    if nt is None:
        return m
    for n in list(nt.nodes):
        if n.type == "BSDF_PRINCIPLED":
            nt.nodes.remove(n)
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*_kelvin(kelvin), 1.0)
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return m


def mat_white_wall():
    if M is not None:
        try:
            return M.get("drywall_white")
        except Exception:
            pass
    return _simple("m26_drywall_white", (0.80, 0.79, 0.76), rough=0.85, spec=0.3)


def _texco(nt, kind="Object"):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    return tc.outputs[kind]


def _noise(nt, vec, scale, detail=3.0):
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    nt.links.new(vec, n.inputs["Vector"])
    return n.outputs["Fac"]


def _ramp(nt, fac, c0, c1, p0=0.3, p1=0.7):
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.elements[0].position, r.color_ramp.elements[0].color = p0, (*c0, 1)
    r.color_ramp.elements[1].position, r.color_ramp.elements[1].color = p1, (*c1, 1)
    nt.links.new(fac, r.inputs["Fac"])
    return r.outputs["Color"]


def _math(nt, op, a, b=None, clamp=False):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    n.use_clamp = clamp
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def _sep(nt, vec):
    s = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(vec, s.inputs[0])
    return s.outputs


def _mix_col(nt, fac, a, b):
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    nt.links.new(fac, n.inputs["Factor"]) if not isinstance(fac, float) else None
    if isinstance(fac, float):
        n.inputs["Factor"].default_value = fac
    for sock, v in ((n.inputs[6], a), (n.inputs[7], b)):
        if isinstance(v, tuple):
            sock.default_value = (*v, 1.0)
        else:
            nt.links.new(v, sock)
    return n.outputs[2]


def _grid_lines(nt, coord, pitch, width):
    """1 on lines of `width` every `pitch` along a scalar coord, else 0."""
    f = _math(nt, "FLOORED_MODULO", coord, pitch)
    d = _math(nt, "MINIMUM", f, _math(nt, "SUBTRACT", pitch, f))
    return _math(nt, "LESS_THAN", d, width / 2)


def mat_terrazzo():
    """Concourse floor: pale warm terrazzo, fine aggregate, divider strips on a 3 m grid, polished."""
    m, nt = _new_mat("m26_terrazzo")
    if nt is None:
        return m
    b = _principled(nt)
    co = _texco(nt)
    x, y, _ = _sep(nt, co)
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 60.0
    nt.links.new(co, vor.inputs["Vector"])
    chips = _math(nt, "LESS_THAN", vor.outputs["Distance"], 0.22)
    cloud = _noise(nt, co, 0.35)
    base = _ramp(nt, cloud, (0.50, 0.49, 0.46), (0.58, 0.56, 0.53))
    col = _mix_col(nt, _math(nt, "MULTIPLY", chips, 0.55), base, (0.42, 0.42, 0.42))
    strip = _math(nt, "MAXIMUM", _grid_lines(nt, x, 3.0, 0.006), _grid_lines(nt, y, 3.0, 0.006))
    col = _mix_col(nt, strip, col, (0.55, 0.47, 0.32))
    nt.links.new(col, b.inputs["Base Color"])
    _set(b, Roughness=0.12)
    return m


def mat_ceiling_panels():
    """Concourse ceiling: white metal panels with fine joints along the concourse every 0.6 m."""
    m, nt = _new_mat("m26_concourse_ceiling")
    if nt is None:
        return m
    b = _principled(nt)
    x, y, _ = _sep(nt, _texco(nt))
    j = _math(nt, "MAXIMUM", _grid_lines(nt, y, 0.6, 0.006), _grid_lines(nt, x, 2.4, 0.004))
    col = _mix_col(nt, j, (0.86, 0.86, 0.85), (0.35, 0.35, 0.36))
    nt.links.new(col, b.inputs["Base Color"])
    _set(b, Roughness=0.45)
    return m


def mat_apron():
    """Apron concrete: pale grey slabs on a 7.5 m grid with dark sealed joints, tonal patches, tyre streaks."""
    m, nt = _new_mat("m26_apron")
    if nt is None:
        return m
    b = _principled(nt)
    co = _texco(nt)
    x, y, _ = _sep(nt, co)
    patches = _noise(nt, co, 0.04, 2.0)
    fine = _noise(nt, co, 3.0, 4.0)
    base = _ramp(nt, patches, (0.50, 0.50, 0.48), (0.66, 0.65, 0.62))
    base = _mix_col(nt, _math(nt, "MULTIPLY", fine, 0.25), base, (0.40, 0.40, 0.39))
    j = _math(nt, "MAXIMUM", _grid_lines(nt, x, 7.5, 0.03), _grid_lines(nt, y, 7.5, 0.03))
    col = _mix_col(nt, j, base, (0.22, 0.22, 0.22))
    nt.links.new(col, b.inputs["Base Color"])
    _set(b, Roughness=0.85)
    return m


def mat_standing_seam(name="m26_roof_seam", rgb=(0.52, 0.53, 0.54), pitch=0.5):
    """Standing-seam metal roof: seams along object y every `pitch`, as colour + bump."""
    m, nt = _new_mat(name)
    if nt is None:
        return m
    b = _principled(nt)
    x, y, _ = _sep(nt, _texco(nt))
    s = _grid_lines(nt, x, pitch, 0.04)
    col = _mix_col(nt, s, rgb, tuple(c * 0.75 for c in rgb))
    nt.links.new(col, b.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.6
    bump.inputs["Distance"].default_value = 0.02
    nt.links.new(s, bump.inputs["Height"])
    nt.links.new(bump.outputs[0], b.inputs["Normal"])
    _set(b, Roughness=0.42, Metallic=0.6)
    return m


def mat_corrugated(name="m26_jetbridge_skin", rgb=(0.74, 0.75, 0.75)):
    m, nt = _new_mat(name)
    if nt is None:
        return m
    b = _principled(nt)
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.inputs["Scale"].default_value = 18.0
    nt.links.new(_texco(nt), wave.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs[0], b.inputs["Normal"])
    dirt = _noise(nt, _texco(nt), 0.6)
    col = _ramp(nt, dirt, tuple(c * 0.8 for c in rgb), rgb)
    nt.links.new(col, b.inputs["Base Color"])
    _set(b, Roughness=0.5, Metallic=0.4)
    return m


def mat_airliner_paint(name="m26_airliner_paint", fuse_r=1.98):
    """Generic white livery: gloss white upper, light grey belly below the fuselage centre line, dark cabin
    windows (rounded rectangles on a 0.53 m pitch) and a dark windscreen band. Object space: x along the
    fuselage (nose at +x), z up, fuselage centre at object z = `zc` (stored on the object as the attribute-free
    convention: centre z = 3.2)."""
    m, nt = _new_mat(name)
    if nt is None:
        return m
    b = _principled(nt)
    x, y, z = _sep(nt, _texco(nt))
    zc = 3.2
    belly = _math(nt, "LESS_THAN", z, zc - 0.55)
    col = _mix_col(nt, belly, (0.86, 0.87, 0.88), (0.58, 0.60, 0.62))
    # cabin windows: z band zc+0.20..zc+0.55, x period 0.53, width 0.24, only on the sides (|y| > 1.2)
    fx = _math(nt, "FLOORED_MODULO", x, 0.53)
    inx = _math(nt, "LESS_THAN", _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", fx, 0.265)), 0.12)
    inz = _math(nt, "LESS_THAN", _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", z, zc + 0.37)), 0.17)
    side = _math(nt, "GREATER_THAN", _math(nt, "ABSOLUTE", y), 1.2)
    span = _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", x, 6.0), _math(nt, "LESS_THAN", x, 33.5))
    win = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", inx, inz), _math(nt, "MULTIPLY", side, span))
    # windscreen: a dark band on the nose above the centre line
    ws = _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", x, 35.2),
               _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", z, zc + 0.30), _math(nt, "LESS_THAN", z, zc + 0.85)))
    dark = _math(nt, "MAXIMUM", win, ws)
    col = _mix_col(nt, dark, col, (0.03, 0.035, 0.04))
    nt.links.new(col, b.inputs["Base Color"])
    rough = _mix_col(nt, dark, (0.18, 0.18, 0.18), (0.05, 0.05, 0.05))
    nt.links.new(rough, b.inputs["Roughness"])
    b.inputs["Coat Weight"].default_value = 0.4
    return m


def mat_haze(name="m26_hills_haze", rgb=(0.62, 0.66, 0.70), strength=1.0):
    """Far hills seen through haze: a camera-only emitter of the horizon colour, a touch darker than the sky."""
    m, nt = _new_mat(name)
    if nt is None:
        return m
    for n in list(nt.nodes):
        if n.type == "BSDF_PRINCIPLED":
            nt.nodes.remove(n)
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*rgb, 1.0)
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return m


def _mats_common():
    return dict(
        glass=mat_glass_lowiron(),
        silicone=_simple("m26_silicone_black", (0.02, 0.02, 0.022), rough=0.25, spec=0.5),
        anod=_simple("m26_alu_black_anod", (0.03, 0.03, 0.032), rough=0.35, metal=0.9),
        satin=_simple("m26_stainless_satin", (0.62, 0.62, 0.61), rough=0.28, metal=1.0, aniso=0.6),
        wall=mat_white_wall(),
        reveal=_simple("m26_reveal_black", (0.01, 0.01, 0.01), rough=0.9, spec=0.1),
    )


# ============================================================================================= glass guard
def glass_guard(path=((0.0, 0.0), (6.0, 0.0)), location=(0.0, 0.0, 0.0), rotation_z=0.0, collection=None, seed=0,
                **params):
    """Frameless laminated glass guard (balustrade) in a floor shoe along a polyline `path` (local xy, metres).

    Each segment is split into equal panels near `panel_w`, with `gap` between panels; a curve is given as a
    polyline and becomes straight chord panels, as built. `edge_glow` > 0 makes the polished top edge glow (an
    LED in the shoe edge-lights the glass: the warm line in IMG_4987/4992). `z0` raises the whole guard (a rail
    on a ledge). Returns the root Empty."""
    p = dict(GUARD_DEFAULTS, **params)
    mats = _mats_common()
    root = _root("glass_guard", location, rotation_z, collection, "m26_glass_guard")
    H, T, G, z0 = p["height"], p["thickness"], p["gap"], p["z0"]
    shoe_h = p["shoe_h"] if p["shoe"] else 0.0
    glow = p["edge_glow"] > 0
    m_list = [mats["glass"], mats["satin"] if p["shoe_finish"] == "satin" else mats["anod"], mats["reveal"],
              mat_edge_glow(p["edge_glow"], p["kelvin"]) if glow else mats["glass"]]
    bm = bmesh.new()
    pts = [Vector((q[0], q[1], 0.0)) for q in path]
    for a, b in zip(pts[:-1], pts[1:]):
        seg = b - a
        L = seg.length
        if L < 1e-4:
            continue
        d = seg / L
        n = Vector((-d.y, d.x, 0.0))
        rot = Matrix(((d.x, n.x, 0, 0), (d.y, n.y, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))
        T4 = Matrix.Translation(a) @ rot
        k = max(1, round(L / p["panel_w"]))
        pw = L / k
        for i in range(k):
            x0, x1 = i * pw + G / 2, (i + 1) * pw - G / 2
            ztop = z0 + H - (0.004 if glow else 0.0)
            _box(bm, x0, x1, -T / 2, T / 2, z0 + shoe_h - 0.06, ztop, mi=0, mat=T4)
            if glow:
                _box(bm, x0, x1, -T / 2 + 0.002, T / 2 - 0.002, ztop, z0 + H, mi=3, mat=T4)
            if p["top_cap"]:
                _box(bm, x0, x1, -T / 2 - 0.004, T / 2 + 0.004, z0 + H, z0 + H + 0.03, mi=1, mat=T4)
        if p["shoe"]:
            w = p["shoe_w"]
            _box(bm, 0.0, L, -w / 2, w / 2, z0, z0 + shoe_h - 0.004, mi=1, mat=T4)
            # the dark slot the glass sits in (gasket line)
            _box(bm, 0.0, L, -T / 2 - 0.003, T / 2 + 0.003, z0 + shoe_h - 0.004, z0 + shoe_h, mi=2, mat=T4)
    ob = _finish(bm, "glass_guard.mesh", m_list, root, collection, bevel=0.0008)
    if glow:
        ob.visible_shadow = True
    root["path"] = [tuple(q) for q in path]
    return root


# ============================================================================================= window wall
def window_wall(location=(0.0, 0.0, 0.0), rotation_z=0.0, collection=None, seed=0, **params):
    """The lounge's frameless butt-glazed window wall (local frame: glass at y=0, room +y, runs 0..length).

    Builds: low-iron laminated panes into a black head channel (hidden in a white drywall bulkhead with a black
    shadow gap) and a black floor shoe; dark silicone butt joints; optional glass fins; white jamb returns; the
    edge-lit glass guard `guard_offset` inside (its own root, parented here). Returns the root Empty."""
    p = dict(WALL_DEFAULTS, **params)
    mats = _mats_common()
    root = _root("window_wall", location, rotation_z, collection, "m26_window_wall")
    L, Hd, T, J = p["length"], p["head_z"], p["glass_t"], p["joint_w"]
    k = max(1, round(L / p["panel_w"]))
    pw = L / k
    root["panes"] = k
    root["pane_w"] = pw
    mlist = [mats["glass"], mats["silicone"], mats["anod"], mats["wall"], mats["reveal"]]
    bm = bmesh.new()
    zb, zt = -0.03, Hd + 0.03            # glass runs into the shoe and up into the head channel
    for i in range(k):
        x0 = i * pw + (J / 2 if i else 0.0)
        x1 = (i + 1) * pw - (J / 2 if i < k - 1 else 0.0)
        _box(bm, x0, x1, -T / 2, T / 2, zb, zt, mi=0)
        if i:
            _box(bm, i * pw - J / 2, i * pw + J / 2, -T / 2 + 0.001, T / 2 - 0.001, zb, zt, mi=1)
            if p["fins_every"] and i % p["fins_every"] == 0:
                _box(bm, i * pw - 0.0095, i * pw + 0.0095, T / 2 + 0.006, T / 2 + p["fin_depth"], 0.0, Hd, mi=0)
                _box(bm, i * pw - 0.0035, i * pw + 0.0035, T / 2, T / 2 + 0.006, 0.0, Hd, mi=1)
    # head channel: two black legs either side of the glass, visible channel_h below the bulkhead
    ch, cw = p["channel_h"], 0.006
    for s in (-1, 1):
        y0 = s * (T / 2 + 0.004)
        _box(bm, 0.0, L, min(y0, y0 + s * cw), max(y0, y0 + s * cw), Hd, Hd + 0.12, mi=2)
    _box(bm, 0.0, L, -T / 2 - 0.004 - cw, T / 2 + 0.004 + cw, Hd + ch, Hd + 0.12, mi=2)
    # bulkhead (drywall) with a 15 mm black shadow gap on the room side between it and the channel
    sg = 0.015
    _box(bm, 0.0, L, T / 2 + 0.004 + cw + sg, p["head_depth"], Hd + ch, Hd + p["head_pocket"], mi=3)
    _box(bm, 0.0, L, T / 2 + 0.004 + cw, T / 2 + 0.004 + cw + sg, Hd + ch + 0.025, Hd + p["head_pocket"], mi=4)
    _box(bm, 0.0, L, -p["head_depth_out"], -T / 2 - 0.004 - cw, Hd + ch, Hd + p["head_pocket"], mi=3)
    if p["room_ceiling"]:
        _box(bm, 0.0, L, p["head_depth"], p["head_depth"] + 1.2, Hd + p["head_pocket"] - 0.02, Hd + p["head_pocket"], mi=3)
    # floor shoe: black anodised legs both sides of the glass, a tiny chamfered lip
    sh, sw = p["shoe_h"], p["shoe_w"]
    _box(bm, 0.0, L, -sw / 2, -T / 2 - 0.003, 0.0, sh, mi=2)
    _box(bm, 0.0, L, T / 2 + 0.003, sw / 2, 0.0, sh, mi=2)
    _box(bm, 0.0, L, -T / 2 - 0.003, T / 2 + 0.003, 0.0, sh - 0.012, mi=1)   # gasket/setting block line
    # jambs
    if p["end_jambs"]:
        jd = p["jamb_depth"]
        for x0, x1 in ((-0.20, -0.004), (L + 0.004, L + 0.20)):
            _box(bm, x0, x1, -0.15, jd, 0.0, Hd + p["head_pocket"], mi=3)
    _finish(bm, "window_wall.mesh", mlist, root, collection, bevel=0.0006)
    if p["guard"]:
        g = glass_guard(path=[(0.15, p["guard_offset"]), (L - 0.15, p["guard_offset"])], location=(0, 0, 0),
                        rotation_z=0.0, collection=collection, seed=seed, height=p["guard_height"],
                        edge_glow=p["guard_glow"], kelvin=p["guard_kelvin"], shoe_finish="black")
        g.parent = root
        g.matrix_parent_inverse = Matrix.Identity(4)
    root["length"] = L
    root["head_z"] = Hd
    return root


# ============================================================================================= aircraft
def airliner(location=(0.0, 0.0, 0.0), rotation_z=0.0, collection=None, seed=0, length=37.6, span=34.0,
             fuse_d=3.95, tail_rgb=(0.10, 0.14, 0.22), gear=True, name="airliner"):
    """A generic, ORIGINAL twin-jet narrow-body (no logos, no airline): circular fuselage with an ogive nose and an
    upswept tail cone, low swept wings with dihedral and blended winglets, two underwing turbofans on pylons, a
    swept fin and tailplane, nose and main gear. Local: nose toward +x, centreline y = 0, ground z = 0, fuselage
    centre at z = 3.2 (the livery material assumes it). ~11k faces. Returns the root Empty."""
    rng = random.Random(seed)
    root = _root(name, location, rotation_z, collection, "m26_airliner")
    paint = mat_airliner_paint()
    tail = _simple(f"m26_tail_{tail_rgb[0]:.2f}{tail_rgb[1]:.2f}{tail_rgb[2]:.2f}", tail_rgb, rough=0.2, coat=0.4)
    grey = _simple("m26_wing_grey", (0.62, 0.64, 0.66), rough=0.35, metal=0.3)
    nacelle = _simple("m26_nacelle", (0.84, 0.85, 0.86), rough=0.2, coat=0.3)
    dark = _simple("m26_engine_dark", (0.04, 0.04, 0.045), rough=0.4, metal=0.6)
    tyre = _simple("m26_tyre", (0.02, 0.02, 0.02), rough=0.8)
    strut = _simple("m26_strut", (0.75, 0.75, 0.75), rough=0.3, metal=1.0)
    mats = [paint, tail, grey, nacelle, dark, tyre, strut]
    R0, zc, L = fuse_d / 2, 3.2, length
    bm = bmesh.new()
    seg = 28
    rings = []
    N = 64
    for s in range(N + 1):
        x = L * s / N
        # radius: tail cone 0..9.5 m, ogive nose over the last 5.2 m
        if x < 9.5:
            t = x / 9.5
            r = R0 * (0.10 + 0.90 * math.sin(t * math.pi / 2) ** 0.9)
            dz = (1 - t) ** 1.6 * 1.05          # tail cone rises
        elif x > L - 5.2:
            t = (L - x) / 5.2
            r = R0 * max(0.02, math.sqrt(max(0.0, 1 - (1 - t) ** 2)))
            dz = -(1 - t) ** 2 * 0.55           # nose droops
        else:
            r, dz = R0, 0.0
        ring = []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            ring.append((x, r * math.cos(a), zc + dz + r * math.sin(a) * 1.02))
        rings.append(ring)
    _loft(bm, rings, mi=0)

    def surface(root_le, root_chord, tip_le, tip_chord, root_y, tip_y, z_root, z_tip, t_root, t_tip, mi, mirror=True,
                vertical=False):
        """Swept lifting surface: 6-point thick profile lofted root -> tip (mirror for the far side)."""
        sides = (1, -1) if mirror else (1,)
        for sgn in sides:
            prof = []
            for (le, c, y, z, th) in ((root_le, root_chord, root_y, z_root, t_root), (tip_le, tip_chord, tip_y, z_tip, t_tip)):
                pts = [(0.0, 0.0), (0.12, 0.55), (0.45, 0.5), (1.0, 0.0), (0.45, -0.32), (0.12, -0.35)]
                ring = []
                for u, v in pts:
                    xx = le - u * c
                    if vertical:
                        ring.append((xx, v * th, z + 0 * y))
                    else:
                        ring.append((xx, sgn * y, z + v * th))
                prof.append(ring)
            if vertical:
                prof[0] = [(q[0], q[1], z_root) for q in prof[0]]
                prof[1] = [(q[0], q[1], z_tip) for q in prof[1]]
            vr = _loft(bm, prof, mi=mi)
            if sgn < 0 and not vertical:
                for r_ in vr:
                    pass

    # wing (low, swept ~25 deg, 5 deg dihedral)
    half = span / 2
    w_le = 0.56 * L
    sweep = math.tan(math.radians(26))
    zw = zc - 1.15
    surface(w_le, 6.6, w_le - (half - 1.8) * sweep, 1.55, 1.8, half - 0.3, zw, zw + (half - 1.8) * math.tan(math.radians(5.5)),
            0.62, 0.16, mi=2)
    # winglets
    for sgn in (1, -1):
        tx = w_le - (half - 1.8) * sweep
        tz = zw + (half - 1.8) * math.tan(math.radians(5.5))
        prof = []
        for (dz, c, xs) in ((0.0, 1.5, 0.0), (2.3, 0.8, -1.2)):
            prof.append([(tx + xs - u * c, sgn * (half - 0.3 + dz * 0.12) + v * 0.06, tz + dz) for u, v in
                         ((0, 0), (0.4, 1), (1, 0), (0.4, -1))])
        _loft(bm, prof, mi=1)
    # tailplane
    surface(0.20 * L, 3.6, 0.20 * L - 5.6 * math.tan(math.radians(32)), 1.3, 0.8, 6.6, zc + 0.35, zc + 0.75, 0.32, 0.1, mi=2)
    # fin
    surface(0.255 * L, 6.2, 0.255 * L - 6.8 * math.tan(math.radians(38)), 2.1, 0.0, 0.0, zc + 1.2, zc + 1.2 + 6.8, 0.55, 0.22,
            mi=1, mirror=False, vertical=True)
    # engines
    for sgn in (1, -1):
        ey = sgn * 5.75
        ex = w_le - (5.75 - 1.8) * sweep + 2.4
        ez = zw + (5.75 - 1.8) * math.tan(math.radians(5.5)) - 1.25
        _cyl(bm, (ex - 3.9, ey, ez), (ex, ey, ez), 0.82, 1.03, seg=24, mi=3)
        _cyl(bm, (ex - 4.6, ey, ez), (ex - 3.9, ey, ez), 0.45, 0.70, seg=16, mi=4)   # exhaust cone
        _cyl(bm, (ex - 0.02, ey, ez), (ex + 0.01, ey, ez), 0.93, 0.93, seg=24, mi=4)  # fan face
        _box(bm, ex - 4.2, ex - 0.8, ey - 0.14, ey + 0.14, ez + 0.6, ez + 1.35, mi=2)  # pylon
    if gear:
        # nose gear
        nx = L - 4.6
        _cyl(bm, (nx, 0, 0.45), (nx, 0, zc - 1.6), 0.09, seg=10, mi=6)
        for sgn in (1, -1):
            _cyl(bm, (nx, sgn * 0.12, 0.38), (nx, sgn * 0.36, 0.38), 0.38, seg=16, mi=5)
        for sgn in (1, -1):
            gx = w_le - 3.6
            gy = sgn * 2.9
            _cyl(bm, (gx, gy, 0.6), (gx, gy, zw + 0.1), 0.13, seg=10, mi=6)
            for d in (-0.22, 0.22):
                _cyl(bm, (gx, gy + d - 0.15, 0.55), (gx, gy + d + 0.15, 0.55), 0.56, seg=18, mi=5)
    ob = _finish(bm, name + ".mesh", mats, root, collection, smooth=True)
    md = ob.modifiers.new("ws", "WEIGHTED_NORMAL") if hasattr(bpy.types, "WeightedNormalModifier") else None
    root["length"] = L
    return root


def jet_bridge(wall_pt, cab_pt, z_wall, z_cab, collection=None, parent=None, width=2.5, height=2.7,
               rotunda_out=4.5, name="jet_bridge"):
    """Apron-drive passenger bridge in WORLD-LIKE local coords of `parent` (or world): a fixed stub from the
    concourse wall at `wall_pt` (floor z_wall) to a rotunda on a column, then a two-section telescoping tunnel down
    to a cab at `cab_pt` (floor z_cab) on a wheeled lift leg. Returns the mesh object."""
    skin = mat_corrugated()
    dark = _simple("m26_bridge_dark", (0.06, 0.06, 0.065), rough=0.6)
    win = _simple("m26_bridge_glass", (0.05, 0.06, 0.07), rough=0.05, spec=0.7)
    steel = _simple("m26_bridge_steel", (0.35, 0.36, 0.37), rough=0.5, metal=0.7)
    tyre = _simple("m26_tyre", (0.02, 0.02, 0.02), rough=0.8)
    bm = bmesh.new()
    a = Vector((*wall_pt, 0))
    c = Vector((*cab_pt, 0))
    d0 = (c - a).normalized()
    rot_c = a + d0 * rotunda_out
    rot_c.z = 0

    def tunnel(p0, p1, z0, z1, w, h, mi=0):
        dv = Vector((p1.x - p0.x, p1.y - p0.y, 0))
        Lh = dv.length
        dv.normalize()
        n = Vector((-dv.y, dv.x, 0))
        q = [(-w / 2, 0), (w / 2, 0), (w / 2, h), (-w / 2, h)]
        rings = []
        for t, zz in ((0.0, z0), (1.0, z1)):
            base = p0 + dv * (Lh * t)
            rings.append([tuple(base + n * u + Vector((0, 0, zz + v))) for u, v in q])
        _loft(bm, rings, mi=mi)
        # window strip on both sides
        for s in (-1, 1):
            rings = []
            for t, zz in ((0.06, z0 + (z1 - z0) * 0.06), (0.94, z0 + (z1 - z0) * 0.94)):
                base = p0 + dv * (Lh * t) + n * (s * (w / 2 + 0.01))
                rings.append([tuple(base + Vector((0, 0, zz + 1.2))), tuple(base + Vector((0, 0, zz + 2.0)))])
            f = bm.faces.new([bm.verts.new(rings[0][0]), bm.verts.new(rings[1][0]), bm.verts.new(rings[1][1]),
                              bm.verts.new(rings[0][1])])
            f.material_index = 2

    tunnel(a, rot_c, z_wall, z_wall, width, height)
    _cyl(bm, (rot_c.x, rot_c.y, z_wall - 0.25), (rot_c.x, rot_c.y, z_wall + height + 0.2), 1.9, seg=24, mi=0)
    _cyl(bm, (rot_c.x, rot_c.y, z_wall - 8.0), (rot_c.x, rot_c.y, z_wall - 0.25), 0.45, seg=12, mi=3)
    Ltot = (c - rot_c).length
    mid = rot_c + (c - rot_c) * 0.52
    zmid = z_wall + (z_cab - z_wall) * 0.52
    tunnel(rot_c + (c - rot_c).normalized() * 1.7, mid + (c - rot_c).normalized() * 0.6, z_wall, zmid + 0.05,
           width, height, 0)
    tunnel(mid, c - (c - rot_c).normalized() * 1.2, zmid, z_cab, width + 0.25, height + 0.2, 0)
    # cab + canopy
    dv = (c - rot_c).normalized()
    n = Vector((-dv.y, dv.x, 0))
    cab0 = c - dv * 1.3
    mat4 = Matrix(((dv.x, n.x, 0, cab0.x), (dv.y, n.y, 0, cab0.y), (0, 0, 1, z_cab), (0, 0, 0, 1)))
    _box(bm, 0.0, 2.2, -1.7, 1.7, -0.1, height + 0.3, mi=0, mat=mat4)
    _box(bm, 2.2, 2.9, -1.5, 1.5, 0.0, height, mi=1, mat=mat4)
    # lift leg + bogie under the outer tunnel
    lp = c - dv * (0.30 * Ltot)
    zl = z_wall + (z_cab - z_wall) * 0.82
    gz = z_wall - 8.0
    for s in (-1, 1):
        q = lp + n * (s * 1.1)
        _box(bm, q.x - 0.15, q.x + 0.15, q.y - 0.15, q.y + 0.15, gz + 0.5, zl, mi=3)
    _box(bm, lp.x - 0.6, lp.x + 0.6, lp.y - 1.5, lp.y + 1.5, gz + 0.35, gz + 0.85, mi=3)
    for s in (-1, 1):
        q = lp + n * (s * 1.25)
        _cyl(bm, (q.x - 0.0, q.y, gz + 0.42), (q.x, q.y + 0.001, gz + 0.42), 0.42, seg=14, mi=4) if False else \
            _cyl(bm, tuple(q - n * 0.18 + Vector((0, 0, gz + 0.42))), tuple(q + n * 0.18 + Vector((0, 0, gz + 0.42))),
                 0.42, seg=14, mi=4)
    return _finish(bm, name, [skin, dark, win, steel, tyre], parent, collection)


# ============================================================================================= airside view
def _person_safe(loc, rz, rng, coll, parent):
    """Library mannequin (backdrop.person, low-poly, no likeness) placed in the parent's local frame."""
    try:
        import backdrop as B
        obs = B.person(location=loc, rot_z=rz, pose=rng.choice(("stand", "stand", "phone")),
                       height=rng.uniform(1.58, 1.88), rng=rng, collection=_coll(coll),
                       bag=rng.choice((None, None, "suitcase", "backpack")))
    except Exception as e:  # library not on sys.path: skip people
        print("M26: people skipped:", e)
        return []
    obs = obs if isinstance(obs, (list, tuple)) else [obs]
    for ob in obs:
        if parent is not None and ob.parent is None:
            mb = ob.matrix_basis.copy()
            ob.parent = parent
            ob.matrix_parent_inverse = Matrix.Identity(4)
            ob.matrix_basis = mb
    return obs


def airside_view(location=(0.0, 0.0, 0.0), rotation_z=0.0, collection=None, seed=0, **params):
    """Everything outside the lounge glass, in the window wall's local frame (glass y=0, airside at -y):

    * the lounge slab edge and the white face of the mezzanine dropping to the concourse floor (`drop` below);
    * the concourse: terrazzo floor, white panel ceiling sloping up from `ceiling_near` to `ceiling_far` with
      linear light slots running diagonally and round downlights, square white columns along the far side,
      gate seating rows and a few walking figures (library mannequins);
    * the far curtain wall: mullions every `far_mullion`, heavy transoms at `far_transoms`, float glass;
    * airside: apron concrete `apron_drop` below the concourse floor with lead-in lines, `gates` aircraft
      nose-in at jet bridges on our side, an opposite pier `pier_distance` away (standing-seam roof, its own
      bridges and `pier_planes` aircraft), apron light masts, and far hazy hills.
    Returns the root Empty. Builds in ~2 s; ~120k faces."""
    p = dict(VIEW_DEFAULTS, **params)
    rng = random.Random(seed)
    coll = collection
    root = _root("airside_view", location, rotation_z, coll, "m26_airside_view")
    L, mg, D, W = p["length"], p["margin"], p["drop"], p["concourse_w"]
    x0, x1 = -mg, L + mg
    wall = mat_white_wall()
    white = _simple("m26_concourse_white", (0.82, 0.82, 0.80), rough=0.55)
    alu = _simple("m26_alu_silver", (0.55, 0.56, 0.57), rough=0.35, metal=1.0)
    darkgrey = _simple("m26_mullion_dark", (0.20, 0.21, 0.22), rough=0.4, metal=0.8)
    seat = _simple("m26_gate_seat", (0.10, 0.11, 0.12), rough=0.5)
    fglass = mat_glass_float()
    terr = mat_terrazzo()
    ceil = mat_ceiling_panels()
    lightslot = mat_edge_glow(9.0, 4000.0, name="m26_concourse_slot")
    downl = mat_edge_glow(14.0, 3500.0, name="m26_concourse_downlight")

    # --- lounge slab edge + mezzanine face -------------------------------------------------------------
    bm = bmesh.new()
    _box(bm, x0, x1, -0.40, -0.012, -0.75, 0.0, mi=0)           # slab nose / ledge outside the glass
    _box(bm, x0, x1, -0.42, -0.40, -D, -0.75, mi=0)             # mezzanine face down to the concourse
    _box(bm, x0, x1, -0.46, -0.40, -0.80, -0.70, mi=1)          # metal reveal band at the slab edge
    # concourse floor
    _quad(bm, [(x0, -W, -D), (x1, -W, -D), (x1, -0.40, -D), (x0, -0.40, -D)], mi=2)
    # ceiling: sloping from the lounge face up to the far wall (faces down)
    c0, c1 = p["ceiling_near"], p["ceiling_far"]
    _quad(bm, [(x0, -0.40, c0), (x1, -0.40, c0), (x1, -W, c1), (x0, -W, c1)], mi=3)
    # bulkhead above the lounge head down to the ceiling (on the airside face of the lounge)
    _box(bm, x0, x1, -0.42, -0.40, 2.95, c0, mi=0)
    ob_shell = _finish(bm, "airside.shell", [wall, alu, terr, ceil], root, coll)

    # --- ceiling light slots (diagonal) and downlights -------------------------------------------------------
    bm = bmesh.new()

    def ceil_z(y):
        return c0 + (c1 - c0) * (-y - 0.40) / (W - 0.40) - 0.01

    xs = x0
    while xs < x1:
        # one slot runs from near the lounge face diagonally across toward the far wall
        ya, yb = -1.5, -W + 1.5
        xa, xb = xs, xs + (ya - yb) * 0.9
        wdt = 0.07
        pts = [(xa, ya, ceil_z(ya)), (xb, yb, ceil_z(yb)), (xb + wdt, yb, ceil_z(yb)), (xa + wdt, ya, ceil_z(ya))]
        _quad(bm, list(reversed(pts)), mi=0)
        xs += 6.0
    for ix in range(int((x1 - x0) / 4.5)):
        for yy in (-5.0, -11.0):
            cx = x0 + 2.25 + ix * 4.5
            _cyl(bm, (cx, yy, ceil_z(yy) + 0.005), (cx, yy, ceil_z(yy) - 0.005), 0.11, seg=12, mi=1)
    _finish(bm, "airside.ceiling_lights", [lightslot, downl], root, coll)

    # --- far curtain wall -----------------------------------------------------------------------------------
    bm = bmesh.new()
    zf0 = -D
    top = c1
    nm = int((x1 - x0) / p["far_mullion"])
    for i in range(nm + 1):
        xm = x0 + i * p["far_mullion"]
        _box(bm, xm - 0.03, xm + 0.03, -W - 0.22, -W, zf0, top, mi=0)
    for h in p["far_transoms"]:
        z = zf0 + h
        if z > top:
            continue
        hh = 0.18 if h > 0.1 else 0.30
        _box(bm, x0, x1, -W - 0.25, -W + 0.02, z - hh / 2, z + hh / 2, mi=0)
    _quad(bm, [(x0, -W - 0.10, zf0), (x0, -W - 0.10, top), (x1, -W - 0.10, top), (x1, -W - 0.10, zf0)], mi=1)
    # white concourse columns along the far side, flared at the ceiling
    cw, cd = p["column_size"]
    cy = -W + p["column_inset"]
    xc = x0 + 3.0
    while xc < x1:
        ztop = ceil_z(cy) + 0.02
        _box(bm, xc - cw / 2, xc + cw / 2, cy - cd / 2, cy + cd / 2, zf0, ztop - 0.6, mi=2)
        # flare
        rings = []
        for z, s in ((ztop - 0.6, 1.0), (ztop, 1.6)):
            rings.append([(xc - cw / 2 * s, cy - cd / 2 * s, z), (xc + cw / 2 * s, cy - cd / 2 * s, z),
                          (xc + cw / 2 * s, cy + cd / 2 * s, z), (xc - cw / 2 * s, cy + cd / 2 * s, z)])
        _loft(bm, rings, mi=2)
        _box(bm, xc - cw / 2 - 0.004, xc + cw / 2 + 0.004, cy - cd / 2 - 0.004, cy + cd / 2 + 0.004, zf0, zf0 + 0.12, mi=3)
        xc += p["column_pitch"]
    # gate seating rows (beam seating) between the columns
    for gx in range(int((x1 - x0) / 9.0)):
        bx = x0 + 6.0 + gx * 9.0
        for row in range(2):
            yy = -W + 5.0 + row * 1.6
            _box(bm, bx, bx + 4.2, yy - 0.28, yy + 0.28, zf0 + 0.40, zf0 + 0.46, mi=4)
            _box(bm, bx, bx + 4.2, yy + 0.22, yy + 0.28, zf0 + 0.46, zf0 + 0.82, mi=4)
            for lx in (bx + 0.3, bx + 3.9):
                _box(bm, lx - 0.03, lx + 0.03, yy - 0.2, yy + 0.2, zf0, zf0 + 0.40, mi=0)
    _finish(bm, "airside.far_wall", [alu, fglass, white, darkgrey, seat], root, coll)

    # --- people on the concourse -------------------------------------------------------------------------
    for i in range(p["people"]):
        _person_safe((rng.uniform(x0 + 10, x1 - 10), rng.uniform(-W + 3.0, -2.0), -D),
                     rng.choice((0.0, math.pi)) + rng.uniform(-0.3, 0.3), rng, coll, root)

    # --- apron ----------------------------------------------------------------------------------------------
    za = -D - p["apron_drop"]
    apron = mat_apron()
    yellow = _simple("m26_paint_yellow", (0.75, 0.55, 0.08), rough=0.6)
    white_line = _simple("m26_paint_white", (0.85, 0.85, 0.83), rough=0.6)
    bm = bmesh.new()
    R = 1400.0
    _quad(bm, [(-R, -W, za), (-R, -R, za), (R, -R, za), (R, -W, za)], mi=0)
    # concourse building face below the curtain wall (spandrel down to the apron)
    _box(bm, x0 - 200, x1 + 200, -W - 0.6, -W - 0.25, za, zf0, mi=3)
    gate_xs = [p["gate_offset"] + i * p["gate_pitch"] for i in range(p["gates"])]
    for gx in gate_xs:
        _box(bm, gx - 0.08, gx + 0.08, -W - 70, -W - 6, za + 0.001, za + 0.003, mi=1)   # lead-in line
        _box(bm, gx - 22, gx + 22, -W - 52.08, -W - 51.92, za + 0.001, za + 0.003, mi=2)  # stop bar
    _finish(bm, "airside.apron", [apron, yellow, white_line, white], root, coll)

    # aircraft at our gates: nose-in toward the concourse (nose at local -y side facing +y)
    planes = []
    for i, gx in enumerate(gate_xs):
        nose_y = -W - 9.5
        L_ac = 37.6
        pl = airliner(location=(gx, nose_y - L_ac, za), rotation_z=math.pi / 2, collection=coll, seed=seed + i,
                      name=f"airliner.gate{i}")
        pl.parent = root
        pl.matrix_parent_inverse = Matrix.Identity(4)
        planes.append(pl)
        # bridge to the forward left door (~ 5 m behind the nose, 1.9 m left of the centreline)
        door = (gx - 2.4, nose_y - 5.2)
        jet_bridge((gx - 9.0, -W - 0.6), door, zf0, za + 3.05, collection=coll, parent=root, name=f"jet_bridge.{i}")

    # opposite pier: a long low building with a standing-seam roof, glazing band, its own bridges and aircraft
    py = -p["pier_distance"]
    roof = mat_standing_seam()
    bm = bmesh.new()
    pw = 26.0
    _box(bm, -260, 260, py - pw, py, za, za + 9.5, mi=0)
    _box(bm, -260, 260, py + 0.02, py + 0.1, za + 4.0, za + 8.6, mi=1)   # glazing band (dark)
    # gently pitched roof
    rings = [[(-262, py - pw - 1, za + 9.5), (-262, py - pw / 2, za + 13.0), (-262, py + 1, za + 9.5)],
             [(262, py - pw - 1, za + 9.5), (262, py - pw / 2, za + 13.0), (262, py + 1, za + 9.5)]]
    vr = [[bm.verts.new(q) for q in r] for r in rings]
    for k in range(2):
        f = bm.faces.new((vr[0][k], vr[1][k], vr[1][k + 1], vr[0][k + 1]))
        f.material_index = 2
    _finish(bm, "airside.pier", [white, _simple("m26_pier_glass", (0.08, 0.09, 0.10), rough=0.08, spec=0.8), roof],
            root, coll)
    for i in range(p["pier_planes"]):
        gx = -70 + i * 52 + rng.uniform(-4, 4)
        nose_y = py + 9.5
        pl = airliner(location=(gx, nose_y + 37.6, za), rotation_z=-math.pi / 2, collection=coll, seed=seed + 10 + i,
                      name=f"airliner.pier{i}", gear=True,
                      tail_rgb=rng.choice(((0.10, 0.14, 0.22), (0.55, 0.12, 0.10), (0.86, 0.87, 0.88), (0.12, 0.30, 0.25))))
        pl.parent = root
        pl.matrix_parent_inverse = Matrix.Identity(4)
        jet_bridge((gx + 9.0, py + 0.5), (gx + 2.4, nose_y + 5.2), za + 4.6, za + 3.05, collection=coll, parent=root,
                   name=f"jet_bridge.pier{i}")
    # apron light masts
    bm = bmesh.new()
    mast = _simple("m26_mast", (0.45, 0.46, 0.47), rough=0.5, metal=0.6)
    for mx in (-110, -20, 70, 160):
        my = py + 60 + rng.uniform(-8, 8)
        _cyl(bm, (mx, my, za), (mx, my, za + 30), 0.35, 0.22, seg=10, mi=0)
        _box(bm, mx - 1.6, mx + 1.6, my - 0.4, my + 0.4, za + 29.6, za + 31.0, mi=0)
    # ground equipment: tugs, belt loaders, baggage carts (generic boxes)
    gse = [_simple("m26_gse_white", (0.80, 0.80, 0.78), rough=0.5), _simple("m26_gse_yellow", (0.70, 0.52, 0.10), rough=0.5),
           _simple("m26_gse_grey", (0.30, 0.31, 0.32), rough=0.6)]
    for k in range(18):
        gx = rng.uniform(-90, 140)
        gy = rng.uniform(py + 45, -W - 25)
        a = rng.uniform(0, math.pi)
        T4 = Matrix.Translation((gx, gy, za)) @ Matrix.Rotation(a, 4, "Z")
        kind = rng.random()
        if kind < 0.4:
            _box(bm, -1.6, 1.6, -0.9, 0.9, 0.3, 1.3, mi=1 + rng.randint(0, 2), mat=T4)
        elif kind < 0.7:
            for c_ in range(rng.randint(2, 4)):
                _box(bm, c_ * 3.2, c_ * 3.2 + 2.8, -0.8, 0.8, 0.35, 1.6, mi=3, mat=T4)
        else:
            _box(bm, -4.0, 4.0, -0.9, 0.9, 0.4, 1.1, mi=2, mat=T4)
    _finish(bm, "airside.masts_gse", [mast] + gse, root, coll)

    # far hills (camera-only haze emitter), a low band beyond the bay
    if p["hills"]:
        bm = bmesh.new()
        haze = mat_haze()
        Rh = 3800.0
        n = 96
        top_ring, bot_ring = [], []
        for i in range(n + 1):
            a = math.pi * 1.05 + (math.pi * 0.9) * i / n        # a half ring on the airside
            hgt = 60 + 140 * (0.5 + 0.5 * math.sin(i * 0.37 + seed)) * (0.6 + 0.4 * math.sin(i * 0.11))
            x, y = Rh * math.cos(a) + L / 2, Rh * math.sin(a)
            bot_ring.append(bm.verts.new((x, y, za - 5)))
            top_ring.append(bm.verts.new((x, y, za + hgt)))
        for i in range(n):
            bm.faces.new((bot_ring[i], bot_ring[i + 1], top_ring[i + 1], top_ring[i]))
        hob = _finish(bm, "airside.hills", [haze], root, coll)
        hob.visible_diffuse = False
        hob.visible_glossy = False
        hob.visible_shadow = False
        hob.visible_transmission = True
    root["drop"] = D
    root["apron_z"] = za
    return root


# ============================================================================================= sky + daylight
def overcast_sky(strength=4.0, zenith=(0.80, 0.85, 0.92), horizon=(0.97, 0.97, 0.96), ground=(0.36, 0.36, 0.35),
                 name="M26_Overcast"):
    """Bright overcast world: ground -> bright, slightly warm horizon haze -> cooler zenith. strength 4 gives about
    12 klux on the apron (Blender W/m2 * 683), a typical bright overcast midday; the photos clip it to white."""
    w = bpy.data.worlds.get(name) or bpy.data.worlds.new(name)
    w.use_nodes = True
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Normal"], sep.inputs[0])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position, cr.elements[0].color = 0.0, (*ground, 1)
    cr.elements[1].position, cr.elements[1].color = 1.0, (*zenith, 1)
    e = cr.elements.new(0.5)
    e.color = (*horizon, 1)
    e2 = cr.elements.new(0.49)
    e2.color = (*[0.75 * c for c in horizon], 1)
    mp = nt.nodes.new("ShaderNodeMapRange")
    mp.inputs["From Min"].default_value = -1.0
    mp.inputs["From Max"].default_value = 1.0
    nt.links.new(sep.outputs["Z"], mp.inputs["Value"])
    nt.links.new(mp.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    nt.links.new(bg.outputs[0], out.inputs["Surface"])
    bpy.context.scene.world = w
    return w


def daylight_fill(wall_root, watts_per_m2=None, sky_strength=4.0, kelvin=6200.0, collection=None):
    """Indirect daylight through the window as hidden AREA lights just inside each pane (camera, glossy and
    transmission invisible). Since the pane material is transparent to diffuse rays the sky already lights the
    room; this adds the bright concourse bounce in a noise-free way. Default power from the sky strength:
    ~25 % of the sky's luminance x pane area (the concourse face we look at is shaded by its own roof)."""
    import lighting as Lt
    wm = wall_root.matrix_world
    L, Hd = wall_root["length"], wall_root["head_z"]
    w = watts_per_m2 if watts_per_m2 is not None else 3.0 * sky_strength
    k = wall_root["panes"]
    pw = L / k
    wins = []
    for i in range(k):
        c = wm @ Vector((pw * (i + 0.5), 0.05, Hd / 2))
        nrm = (wm.to_3x3() @ Vector((0, 1, 0)))
        wins.append(((c.x, c.y, c.z), (pw * 0.98, Hd * 0.98), (nrm.x, nrm.y)))
    return Lt.window_fill(wins, watts_per_m2=w, kelvin=kelvin, name="m26_window_fill", collection=collection,
                          spread_deg=170.0)


# ============================================================================================= placement
# M0 plan: window line x = -21, y 6..22, head 2.75 (low conf). Root at (-21, 22), rotation -90 deg:
# local +x runs south (y 22 -> 6), local +y points into the room (+x world).
WINDOW_LINE = dict(location=(-21.0, 22.0, 0.0), rotation_z=-math.pi / 2, length=16.0)
# Fireplace-overlook rail (IMG_4978): along the stair-void edge x ~ 12, y -0.8..5 (M0 low conf), behind the fern trough.
FIREPLACE_RAIL = dict(location=(12.0, -0.8, 0.0), rotation_z=math.pi / 2, path=[(0.0, 0.0), (5.8, 0.0)])


def place_in_room(collection=None, seed=26, sky_strength=4.0, view=True, fireplace_rail=True, fill=False):
    """Window wall + guard + airside view at M0's window line, the fireplace-overlook rail, the overcast sky and
    the window fill. Returns dict of roots."""
    out = {}
    out["window"] = window_wall(location=WINDOW_LINE["location"], rotation_z=WINDOW_LINE["rotation_z"],
                                collection=collection, seed=seed, length=WINDOW_LINE["length"])
    if view:
        out["view"] = airside_view(location=WINDOW_LINE["location"], rotation_z=WINDOW_LINE["rotation_z"],
                                   collection=collection, seed=seed, length=WINDOW_LINE["length"])
    if fireplace_rail:
        out["fireplace_rail"] = glass_guard(path=FIREPLACE_RAIL["path"], location=FIREPLACE_RAIL["location"],
                                            rotation_z=FIREPLACE_RAIL["rotation_z"], collection=collection,
                                            seed=seed, height=1.10, edge_glow=0.0, shoe_finish="satin")
    overcast_sky(strength=sky_strength)
    if fill:
        bpy.context.view_layer.update()
        out["fill"] = daylight_fill(out["window"], sky_strength=sky_strength, collection=collection)
    return out
