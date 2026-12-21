"""
main_columns.py  --  SFO Club main room, brief M4: the columns.

What it builds (all real geometry, metres, z up):

  * build_tile_column(): the dark square columns of the bar zone (IMG_4985, 4990, 4991), clad in a vertical
    ribbed glazed tile.  Read from the photos (full-res crops of 4990/4991): each tile is an elongated strip,
    ~7.5 x 30 cm, carrying TWO convex ribs (so the wall reads as ~3.7 cm flutes with a brighter joint every
    second flute), laid in a STACKED bond (every joint lines up), with a deep blue-black gloss glaze.
    - every tile is its own piece of geometry: two barrel ribs with rolled (rounded-over) ends, a low
      side wall, cut tiles at the corners with a sawn edge;
    - per-tile depth / tilt / bow jitter, so each tile throws its own reflection (that is what makes the
      photo's column shimmer course by course);
    - per-tile glaze tone, glaze breaking lighter on the rib crowns and pooling darker in the valleys;
    - dark grout bed 1 mm below the tile edges;
    - a square-edge dark-bronze metal trim on each vertical corner, a bottom edge trim and sealant joints.
  * build_plaster_column(): the white plastered columns / pilasters around the buffet and the phone rooms,
    and the pier at the bar's kitchen end (IMG_4979, 4985, 4991): a fine-stipple warm-white plaster box with
    eased corners, a black base, optional clear or stainless corner guards, and believable wear (scuffs at
    hip and toe height near the corners, grime at the base).
  * build_base_trim(): a black wall base swept along any polyline (for M6's walls and anything else).
  * build_corner_guard(): a stand-alone corner guard.
  * place_in_room(): every column at its M0 plan position (see ROOM_COLUMNS; positions are M0's, low confidence).

Public API (every builder: (location, rotation_z, collection, seed, **params) -> root Empty)
    import main_columns as MC
    MC.build_tile_column(location=(x, y, 0), rotation_z=0.0, collection=None, seed=1, **params)
    MC.build_plaster_column(location=(x, y, 0), rotation_z=0.0, collection=None, seed=1, **params)
    MC.build_base_trim(points=[(x, y), ...], location=(0, 0, 0), rotation_z=0.0, collection=None, seed=1, **params)
    MC.build_corner_guard(location=(x, y, 0), rotation_z=0.0, collection=None, seed=1, **params)
    MC.place_in_room(collection=None, seed=1) -> list of roots
    MC.TILE_DEFAULTS, MC.PLASTER_DEFAULTS, MC.TRIM_DEFAULTS, MC.GUARD_DEFAULTS

Every root is an Empty on the floor at `location`; parts are children with identity local transforms, so the
object-space materials stay at real scale.  The column is centred on its root.
"""
import math
import bpy
import numpy as np

# ============================================================================================ params
TILE_DEFAULTS = dict(
    size_x=0.80,            # finished outer size across the tile crowns (m), M0: 0.8 m square
    size_y=0.80,
    height=2.90,            # floor to the coffer beam bottom (M0: beams at ~2.9)
    tile_w=0.075,           # one tile, 2 ribs
    tile_h=0.300,
    ribs=2,                 # ribs per tile (photos: 2)
    gap=0.0025,             # joint width
    rib_bulge=0.0055,       # rib crown height above the tile's flat edge
    edge_h=0.0020,          # tile side wall height
    body=0.0060,            # tile body + adhesive behind the tile edge (from the core)
    end_roll=0.010,         # length over which a rib rolls down at the tile ends
    grout_recess=0.0010,
    jitter=1.0,             # scales per-tile depth/tilt/bow/tone randomness
    min_cut=0.35,           # a corner cut smaller than this fraction of a tile is avoided by re-centring
    corner_trim=True,       # square-edge metal trim on each vertical corner (else tiles just butt)
    base_gap=0.006,         # sealant joint at the floor
    top_gap=0.006,          # sealant joint at the ceiling
    glaze_color="0a0d13",   # deep blue-black
    glaze_alt="121823",     # the bluer end of the kiln variation
    crown_color="262d38",   # where the glaze breaks thin on the crowns
    grout_color="2b2c2f",
    trim_color="3a3128",    # dark bronze anodised
    rib_res=12,             # samples across one rib
)

PLASTER_DEFAULTS = dict(
    size_x=0.60,
    size_y=0.60,
    height=3.00,
    kind="column",          # "column" (free-standing) | "pilaster" (back face against a wall at +Y)
    corner_r=0.004,         # eased corner (corner bead + plaster)
    plaster_color="d9d3c8", # warm white (4991 under 2700 K reads cream)
    sheen=0.35,             # 0 = flat paint, 1 = polished venetian; 0.35 = lightly burnished plaster
    base_h=0.10,
    base_t=0.006,
    base_color="0d0d0e",
    guards="clear",         # None | "clear" (polycarbonate) | "stainless"
    guard_h=1.22,
    guard_leg=0.032,
    wear=1.0,               # scuffs and grime amount
    chamfer=0.0,            # optional 45-degree chamfer on the free vertical corners (m)
)

TRIM_DEFAULTS = dict(
    height=0.10,
    thickness=0.006,
    side="left",            # which side of the polyline the trim stands on (the room side)
    closed=False,
    color="0d0d0e",
    top_round=0.002,
)

GUARD_DEFAULTS = dict(
    height=1.22,
    leg=0.032,
    thickness=0.0025,
    kind="clear",           # "clear" | "stainless"
    z0=0.10,
)

# M0 plan positions (plan.json -> bar_zone.columns; low confidence, +-1.5 m), plus the plaster piers seen in
# the photos (positions from the README layout, low confidence).  M28 owns the final placement.
ROOM_COLUMNS = [
    ("tile", (-8.2, 13.7), 0.0, {}),
    ("tile", (-9.0, 19.5), 0.0, {}),
    ("tile", (-18.5, 13.7), 0.0, {}),
    ("tile", (-18.5, 19.5), 0.0, {}),
    # white pier at the bar's kitchen end, right of the swing doors (IMG_4991)
    ("plaster", (-8.75, 21.55), 0.0, dict(size_x=0.70, size_y=0.90, height=3.0)),
    # pilasters between the buffet bays on the shimmer wall (IMG_4979), faces -X into the room
    ("plaster", (7.25, 10.8), math.pi / 2, dict(kind="pilaster", size_x=0.55, size_y=0.45, chamfer=0.10)),
    ("plaster", (7.25, 14.4), math.pi / 2, dict(kind="pilaster", size_x=0.55, size_y=0.45, chamfer=0.10)),
    ("plaster", (7.25, 17.6), math.pi / 2, dict(kind="pilaster", size_x=0.55, size_y=0.45, chamfer=0.10)),
]


# ============================================================================================ helpers
def _hex(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def _merge(defaults, params):
    p = dict(defaults)
    for k, v in params.items():
        if k not in p:
            raise KeyError("unknown parameter %r" % k)
        p[k] = v
    return p


def _root(name, location, rotation_z, collection):
    coll = collection or bpy.context.scene.collection
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "PLAIN_AXES"
    e.empty_display_size = 0.3
    e.location = location
    e.rotation_euler = (0.0, 0.0, rotation_z)
    coll.objects.link(e)
    return e, coll


def _mesh_obj(name, verts, faces, parent, coll, mat=None, smooth=True, sharp_deg=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.validate(clean_customdata=False)
    me.update()
    if smooth:
        me.shade_smooth()
        if sharp_deg is not None:
            me.set_sharp_from_angle(angle=math.radians(sharp_deg))
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    o.parent = parent
    if mat is not None:
        me.materials.append(mat)
    return o


def _box(xmin, xmax, ymin, ymax, zmin, zmax, voff=0):
    v = [(xmin, ymin, zmin), (xmax, ymin, zmin), (xmax, ymax, zmin), (xmin, ymax, zmin),
         (xmin, ymin, zmax), (xmax, ymin, zmax), (xmax, ymax, zmax), (xmin, ymax, zmax)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return v, [tuple(i + voff for i in q) for q in f]


def _bevel(o, width, segments=2):
    m = o.modifiers.new("bevel", "BEVEL")
    m.width = width
    m.segments = segments
    m.limit_method = "ANGLE"
    m.angle_limit = math.radians(40)
    m.harden_normals = False
    return m


def _set_attr(me, name, values, domain="POINT"):
    a = me.attributes.new(name, "FLOAT", domain)
    a.data.foreach_set("value", np.asarray(values, dtype=np.float32))


def _nodes(mat):
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    return nt, out


def _math(nt, op, a, b=None, c=None, clamp=False):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    n.use_clamp = clamp
    for i, x in enumerate((a, b, c)):
        if x is None:
            continue
        if isinstance(x, (int, float)):
            n.inputs[i].default_value = x
        else:
            nt.links.new(x, n.inputs[i])
    return n.outputs[0]


def _mix_rgb(nt, fac, a, b, blend="MIX"):
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    n.blend_type = blend
    for sock, val in ((n.inputs[0], fac), (n.inputs[6], a), (n.inputs[7], b)):
        if isinstance(val, (int, float)):
            sock.default_value = val
        elif isinstance(val, tuple):
            sock.default_value = (*val, 1.0) if len(val) == 3 else val
        else:
            nt.links.new(val, sock)
    return n.outputs[2]


def _noise(nt, vec, scale, detail=4.0, rough=0.55, dim="3D"):
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.noise_dimensions = dim
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    if vec is not None:
        nt.links.new(vec, n.inputs["Vector"])
    return n


def _attr(nt, name):
    a = nt.nodes.new("ShaderNodeAttribute")
    a.attribute_name = name
    a.attribute_type = "GEOMETRY"
    return a.outputs["Fac"]


def _param(nt, name, value):
    v = nt.nodes.new("ShaderNodeValue")
    v.name = "param:" + name
    v.label = name
    v.outputs[0].default_value = value
    return v.outputs[0]


# ============================================================================================ materials
def _glaze_material(p, seed):
    name = "M4_glaze_%s_%s" % (p["glaze_color"], seed)
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    nt, out = _nodes(m)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    tco = nt.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    tone = _attr(nt, "m4_tone")        # 0..1 per tile
    crown = _attr(nt, "m4_crown")      # 0 valley / edge .. 1 rib crown
    rnd = _attr(nt, "m4_rand")         # second per-tile random
    # kiln variation: tone mixes base <-> alt, then glaze breaks lighter on the crowns
    base = _mix_rgb(nt, tone, _hex(p["glaze_color"]), _hex(p["glaze_alt"]))
    cr2 = _math(nt, "POWER", crown, 3.0)
    cr2 = _math(nt, "MULTIPLY", cr2, _math(nt, "MULTIPLY_ADD", rnd, 0.55, 0.25))
    col = _mix_rgb(nt, cr2, base, _hex(p["crown_color"]))
    # a little cloudiness inside the glaze
    cl = _noise(nt, tco, 9.0, 3.0, 0.5)
    cl_f = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", cl.outputs["Fac"], 0.5), 0.6)
    col = _mix_rgb(nt, _math(nt, "ABSOLUTE", cl_f), col, _hex("05080d"))
    nt.links.new(col, bsdf.inputs["Base Color"])
    # roughness: gloss glaze, per-tile and a soft cloud
    r = _math(nt, "MULTIPLY_ADD", rnd, 0.05, 0.045)
    r = _math(nt, "ADD", r, _math(nt, "MULTIPLY", cl.outputs["Fac"], 0.04))
    nt.links.new(r, bsdf.inputs["Roughness"])
    bsdf.inputs["IOR"].default_value = 1.52
    bsdf.inputs["Coat Weight"].default_value = 0.35
    bsdf.inputs["Coat Roughness"].default_value = 0.03
    bsdf.inputs["Coat IOR"].default_value = 1.5
    # bump: glaze orange-peel ripple (wavy reflections) + rare pinholes
    rip = _noise(nt, tco, 140.0, 2.0, 0.5)
    pin = nt.nodes.new("ShaderNodeTexVoronoi")
    pin.feature = "F1"
    pin.inputs["Scale"].default_value = 900.0
    nt.links.new(tco, pin.inputs["Vector"])
    pin_mask = _math(nt, "LESS_THAN", pin.outputs["Distance"], 0.045)
    pin_sel = _noise(nt, tco, 25.0, 1.0, 0.5)
    pin_mask = _math(nt, "MULTIPLY", pin_mask, _math(nt, "GREATER_THAN", pin_sel.outputs["Fac"], 0.66))
    h = _math(nt, "SUBTRACT", rip.outputs["Fac"], _math(nt, "MULTIPLY", pin_mask, 0.8))
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = 0.00012
    nt.links.new(h, bump.inputs["Height"])
    nt.links.new(bump.outputs[0], bsdf.inputs["Normal"])
    nt.links.new(bump.outputs[0], bsdf.inputs["Coat Normal"])
    return m


def _grout_material(p):
    name = "M4_grout_%s" % p["grout_color"]
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    nt, out = _nodes(m)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    tco = nt.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    n = _noise(nt, tco, 220.0, 6.0, 0.7)
    d = _noise(nt, tco, 4.0, 3.0, 0.6)
    c = _mix_rgb(nt, _math(nt, "MULTIPLY", n.outputs["Fac"], 0.5), _hex(p["grout_color"]), _hex("1a1a1c"))
    c = _mix_rgb(nt, _math(nt, "MULTIPLY", d.outputs["Fac"], 0.35), c, _hex("3a3835"))
    nt.links.new(c, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.92
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.0003
    nt.links.new(n.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs[0], bsdf.inputs["Normal"])
    return m


def _metal_material(color, name, rough=0.32, aniso=True):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    nt, out = _nodes(m)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    tco = nt.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    # brushed along z: stretch noise
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 1.0, 0.01)
    nt.links.new(tco, mp.inputs["Vector"])
    n = _noise(nt, mp.outputs[0], 900.0, 2.0, 0.5)
    bsdf.inputs["Base Color"].default_value = (*_hex(color), 1)
    bsdf.inputs["Metallic"].default_value = 1.0
    r = _math(nt, "MULTIPLY_ADD", n.outputs["Fac"], 0.12, rough - 0.06)
    nt.links.new(r, bsdf.inputs["Roughness"])
    if aniso:
        bsdf.inputs["Anisotropic"].default_value = 0.5
    return m


def _plaster_material(p, hx, hy, seed, yoff=0.0):
    name = "M4_plaster_%s_%.3f_%.3f_%.3f_%d" % (p["plaster_color"], hx, hy, yoff, seed)
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    nt, out = _nodes(m)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    tco = nt.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tco, sep.inputs[0])
    x, y, z = sep.outputs[0], sep.outputs[1], sep.outputs[2]
    wear = _param(nt, "wear", p["wear"])
    seedv = _param(nt, "seed", float(seed))
    mp = nt.nodes.new("ShaderNodeVectorMath")
    mp.operation = "ADD"
    cmb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(seedv, cmb.inputs[0])
    nt.links.new(seedv, cmb.inputs[1])
    nt.links.new(tco, mp.inputs[0])
    nt.links.new(cmb.outputs[0], mp.inputs[1])
    v = mp.outputs[0]
    # distance to the nearest vertical corner (in the plan)
    dx = _math(nt, "SUBTRACT", hx, _math(nt, "ABSOLUTE", x))
    dy = _math(nt, "SUBTRACT", hy, _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", y, yoff)))
    dcorner = _math(nt, "SQRT", _math(nt, "ADD", _math(nt, "MULTIPLY", dx, dx), _math(nt, "MULTIPLY", dy, dy)))
    near = _math(nt, "SUBTRACT", 1.0, _math(nt, "DIVIDE", dcorner, 0.16), clamp=True)
    # scuff band: hip (0.55..1.15) and toe (0.10..0.40) heights
    hip = _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", z, 0.55), _math(nt, "LESS_THAN", z, 1.15))
    toe = _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", z, 0.10), _math(nt, "LESS_THAN", z, 0.42))
    band = _math(nt, "ADD", _math(nt, "MULTIPLY", hip, near), _math(nt, "MULTIPLY", toe, 0.6))
    # streaky scuff marks: noise stretched horizontally
    ms = nt.nodes.new("ShaderNodeMapping")
    ms.inputs["Scale"].default_value = (6.0, 6.0, 60.0)
    nt.links.new(v, ms.inputs["Vector"])
    sn = _noise(nt, ms.outputs[0], 3.0, 3.0, 0.6)
    scuff = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", sn.outputs["Fac"], 0.62), 6.0, clamp=True)
    scuff = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", scuff, band), wear, clamp=True)
    # grime gradient at the base
    grime = _math(nt, "SUBTRACT", 1.0, _math(nt, "DIVIDE", _math(nt, "SUBTRACT", z, 0.10), 0.25), clamp=True)
    gn = _noise(nt, v, 8.0, 4.0, 0.6)
    grime = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", grime, gn.outputs["Fac"]), _math(nt, "MULTIPLY", wear, 0.35))
    # plaster: fine stipple + soft trowel clouding
    st = _noise(nt, v, 500.0, 2.0, 0.5)
    tr = _noise(nt, v, 2.5, 5.0, 0.62)
    base = _hex(p["plaster_color"])
    c = _mix_rgb(nt, _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", tr.outputs["Fac"], 0.5), 0.25),
                 base, tuple(min(1.0, b * 1.08) for b in base), "LINEAR_LIGHT")
    c = _mix_rgb(nt, _math(nt, "MULTIPLY", st.outputs["Fac"], 0.16), c, tuple(b * 0.80 for b in base))
    c = _mix_rgb(nt, scuff, c, _hex("5a5550"))
    c = _mix_rgb(nt, grime, c, _hex("8a8072"))
    nt.links.new(c, bsdf.inputs["Base Color"])
    rough = 0.85 - 0.45 * p["sheen"]
    r = _math(nt, "MULTIPLY_ADD", tr.outputs["Fac"], 0.18, rough - 0.09)
    r = _math(nt, "ADD", r, _math(nt, "MULTIPLY", scuff, -0.15))
    nt.links.new(r, bsdf.inputs["Roughness"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.0008
    nt.links.new(_math(nt, "ADD", st.outputs["Fac"], _math(nt, "MULTIPLY", tr.outputs["Fac"], 0.6)), bump.inputs["Height"])
    nt.links.new(bump.outputs[0], bsdf.inputs["Normal"])
    return m


def _flat_material(name, color, rough, coat=0.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    nt, out = _nodes(m)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    bsdf.inputs["Base Color"].default_value = (*_hex(color), 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Coat Weight"].default_value = coat
    tco = nt.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    n = _noise(nt, tco, 300.0, 3.0, 0.5)
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.0001
    nt.links.new(n.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs[0], bsdf.inputs["Normal"])
    return m


def _clear_guard_material():
    """Thin clear polycarbonate: a glossy dielectric skin over mostly-straight transmission (no refraction
    darkening through the 2.5 mm legs), with a faint handling haze and edge tint."""
    name = "M4_polycarbonate"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    nt, out = _nodes(m)
    tco = nt.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    n = _noise(nt, tco, 40.0, 4.0, 0.6)
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (0.96, 0.975, 0.975, 1)
    gl = nt.nodes.new("ShaderNodeBsdfPrincipled")
    gl.inputs["Base Color"].default_value = (0.9, 0.92, 0.92, 1)
    gl.inputs["Roughness"].default_value = 0.06
    nt.links.new(_math(nt, "MULTIPLY_ADD", n.outputs["Fac"], 0.10, 0.02), gl.inputs["Roughness"])
    fr = nt.nodes.new("ShaderNodeLayerWeight")
    fr.inputs["Blend"].default_value = 0.25
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(_math(nt, "MULTIPLY_ADD", fr.outputs["Fresnel"], 0.35, 0.03, clamp=True), mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(gl.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    return m


# ============================================================================================ tile column
def _tile_profile_u(W, ribs, bulge, edge_h, res, u0, u1, shoulder=0.0022, sh_frac=0.38):
    """samples across the (possibly cut) tile: returns u, w (above the tile edge level), crown 0..1, edge flags.
    Each side of the tile has a narrow rolled shoulder (the bright line at every joint in the photos), then
    `ribs` barrel ribs meet in sharp valleys."""
    m = shoulder
    rw = (W - 2 * m) / ribs
    us = [0.0003, 0.0007, 0.0012, 0.0017, m, m + 0.0008, m + 0.0016]
    us += [W - x for x in us]
    for k in range(ribs):
        t = (1 - np.cos(np.linspace(0, np.pi, res + 1))) / 2  # denser at the valleys
        us.extend((m + k * rw + t * rw).tolist())
    us = np.unique(np.round(np.asarray(us), 7))
    inset = 0.0005
    us = us[(us > u0 + inset) & (us < u1 - inset)]
    us = np.concatenate([[u0, u0 + inset], us, [u1 - inset, u1]])
    t = np.clip((us - m) / rw, 0, ribs)
    tf = t - np.floor(t)
    tf[np.isclose(t, ribs)] = 1.0
    s = np.clip(1 - (2 * tf - 1) ** 2, 0, 1)
    inside = (us > m) & (us < W - m)
    rib = np.where(inside, bulge * np.sqrt(s) ** 1.15, 0.0)
    # rolled shoulder: rises over 1.2 mm from the edge, flat to m, then fades under the rib over 1.6 mm
    d = np.minimum(us, W - us)
    rise = np.sqrt(np.clip(1 - (1 - np.clip(d / 0.0012, 0, 1)) ** 2, 0, 1))
    fade = np.clip(1 - (d - m) / 0.0016, 0, 1)
    sh = bulge * sh_frac * rise * fade
    w = np.maximum(rib, sh)
    crown = np.where(inside, np.sqrt(s), 0.0) + 0.6 * (sh > rib) * rise * fade
    edge = np.zeros(len(us), bool)
    edge[0] = edge[-1] = True
    return us, w, np.clip(crown, 0, 1), edge


def _tile_profile_v(H, roll, v1, cut_top):
    inset = 0.0005
    k = np.array([0.0, 0.12, 0.3, 0.55, 0.8, 1.0])
    lo = inset + k * roll
    hi = (H - inset) - k[::-1] * roll
    vs = np.concatenate([[0.0], lo, hi, [H]])
    f_lo = np.sqrt(np.clip(1 - (1 - k) ** 2, 0, 1))
    f = np.concatenate([[0.0], f_lo, f_lo[::-1], [0.0]])
    edge = np.zeros(len(vs), bool)
    edge[0] = edge[-1] = True
    if cut_top:  # a cut tile at the top: keep v <= v1, sawn top (full rib height to the cut)
        keep = vs < v1 - inset
        vs = np.concatenate([vs[keep], [v1 - inset, v1]])
        last_f = np.interp(v1 - inset, np.concatenate([[0.0], lo, hi, [H]]), f)
        f = np.concatenate([f[keep], [max(last_f, 0.98) if v1 > 2 * roll else last_f, 0.0]])
        edge = np.zeros(len(vs), bool)
        edge[0] = edge[-1] = True
    return vs, f, edge


def build_tile_column(location=(0.0, 0.0, 0.0), rotation_z=0.0, collection=None, seed=1, **params):
    p = _merge(TILE_DEFAULTS, params)
    rng = np.random.default_rng(seed)
    root, coll = _root("tile_column", location, rotation_z, collection)
    W, H, gap = p["tile_w"], p["tile_h"], p["gap"]
    pitch_u, pitch_v = W + gap, H + gap
    t_total = p["body"] + p["edge_h"] + p["rib_bulge"]
    trim_s = t_total if p["corner_trim"] else 0.0
    hx = p["size_x"] / 2 - t_total
    hy = p["size_y"] / 2 - t_total
    z_lo, z_hi = p["base_gap"], p["height"] - p["top_gap"]
    J = p["jitter"]

    corners = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
    verts, faces, crown_a, tone_a, rand_a = [], [], [], [], []
    nt_tiles = 0
    for fi in range(4):
        P0 = np.array(corners[fi]); P1 = np.array(corners[(fi + 1) % 4])
        L = float(np.linalg.norm(P1 - P0))
        ud = (P1 - P0) / L
        nd = np.array([ud[1], -ud[0]])  # outward
        # usable span on this face: [0, L] in u from P0 (trim bars sit outside the core corners)
        span = L - gap  # half a joint at each end against the trim / neighbour
        n_full = int((span + gap) // pitch_u)
        cut = (span - n_full * pitch_u + gap) / 2
        if cut > 1e-4 and cut < p["min_cut"] * W:
            n_full -= 1
            cut += pitch_u / 2
        # tile slots along u: (start_u, tile_u0, tile_u1)
        slots = []
        u = gap / 2
        if cut > 1e-4:
            cw = cut - gap
            slots.append((u - (W - cw), W - cw, W))  # left cut: keep the right part of a tile
            u += cut
        for _ in range(n_full):
            slots.append((u, 0.0, W))
            u += pitch_u
        if cut > 1e-4:
            cw = cut - gap
            slots.append((u, 0.0, cw))
        # courses
        z = z_lo
        while z < z_hi - 0.01:
            v1 = min(H, z_hi - z)
            cut_top = v1 < H - 1e-4
            vs, fv, ev = _tile_profile_v(H, p["end_roll"], v1, cut_top)
            for (us0, a, b) in slots:
                us, rib, crown, eu = _tile_profile_u(W, p["ribs"], p["rib_bulge"], p["edge_h"], p["rib_res"], a, b)
                nu, nv = len(us), len(vs)
                # per-tile jitter
                dw = rng.normal(0, 0.00035) * J
                tilt_u = rng.normal(0, math.radians(0.22)) * J   # rotation about the tile's u axis (nods)
                tilt_v = rng.normal(0, math.radians(0.15)) * J   # rotation about v (turns)
                bow = rng.normal(0, 0.00030) * J
                tone = float(np.clip(rng.beta(2.0, 2.6), 0, 1))
                rr = float(rng.random())
                UU, VV = np.meshgrid(us, vs, indexing="xy")      # (nv, nu)
                RIB = np.broadcast_to(rib, UU.shape) * fv[:, None]
                Wl = p["edge_h"] + RIB
                edge_mask = eu[None, :] | ev[:, None]
                Wl = np.where(edge_mask, 0.0, Wl)
                vc = (VV - H / 2) / (H / 2)
                Wl = Wl + np.where(edge_mask, 0.0, bow * (1 - vc ** 2))
                Wl = Wl + dw + tilt_u * (VV - H / 2) + tilt_v * (UU - W / 2)
                CR = np.where(edge_mask, 0.0, np.broadcast_to(crown, UU.shape) * fv[:, None])
                # place: world = P0 + ud*(us0+u) + nd*(body + w), z = z + v
                along = us0 + UU
                X = P0[0] + ud[0] * along + nd[0] * (p["body"] + Wl)
                Y = P0[1] + ud[1] * along + nd[1] * (p["body"] + Wl)
                Z = z + VV
                base = len(verts)
                verts.extend(np.stack([X, Y, Z], -1).reshape(-1, 3).tolist())
                crown_a.extend(CR.reshape(-1).tolist())
                tone_a.extend([tone] * (nu * nv))
                rand_a.extend([rr] * (nu * nv))
                idx = np.arange(nu * nv).reshape(nv, nu) + base
                q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
                faces.extend(q.tolist())
                nt_tiles += 1
            z += pitch_v
    glaze = _glaze_material(p, seed)
    tiles = _mesh_obj("tile_column_tiles", verts, faces, root, coll, glaze, smooth=True, sharp_deg=50)
    me = tiles.data
    _set_attr(me, "m4_crown", crown_a)
    _set_attr(me, "m4_tone", tone_a)
    _set_attr(me, "m4_rand", rand_a)

    # grout bed (core box, recessed below the tile edges)
    g = p["body"] - p["grout_recess"]
    gv, gf = _box(-hx - g, hx + g, -hy - g, hy + g, 0.0, p["height"])
    _mesh_obj("tile_column_grout", gv, gf, root, coll, _grout_material(p), smooth=False)

    trim_m = _metal_material(p["trim_color"], "M4_trim_bronze")
    tv, tf = [], []
    if p["corner_trim"]:
        s = trim_s
        for (cx, cy) in corners:
            sx, sy = np.sign(cx), np.sign(cy)
            x0, x1 = sorted((cx, cx + sx * s))
            y0, y1 = sorted((cy, cy + sy * s))
            v, f = _box(x0, x1, y0, y1, 0.0, p["height"], len(tv))
            tv += v; tf += f
    # bottom edge trim: a thin angle along the base (2 mm proud), and a top sealant line
    ex, ey = hx + t_total, hy + t_total
    for (z0, z1) in ((0.0, p["base_gap"]),):
        v, f = _box(-ex - 0.002, ex + 0.002, -ey - 0.002, ey + 0.002, z0, z1, len(tv))
        tv += v; tf += f
    trim = _mesh_obj("tile_column_trims", tv, tf, root, coll, trim_m, smooth=False)
    _bevel(trim, 0.0007, 2)
    seal = _flat_material("M4_sealant_dark", "1c1c1e", 0.6)
    sv, sf = _box(-ex + 0.001, ex - 0.001, -ey + 0.001, ey - 0.001, p["height"] - p["top_gap"], p["height"])
    _mesh_obj("tile_column_sealant", sv, sf, root, coll, seal, smooth=False)
    root["m4_tiles"] = nt_tiles
    root["m4_faces"] = len(faces)
    return root


# ============================================================================================ plaster column
def _rounded_rect(hx, hy, r, chamfer, n=4, pilaster=False):
    """CCW outline of the plan.  r = eased corner radius; chamfer applies to free corners."""
    pts = []
    cs = [(hx, -hy, -math.pi / 2), (hx, hy, 0.0), (-hx, hy, math.pi / 2), (-hx, -hy, math.pi)]
    for i, (cx, cy, a0) in enumerate(cs):
        free = not (pilaster and cy > 0)
        sx, sy = np.sign(cx), np.sign(cy)
        if not free:
            pts.append((cx, cy))
            continue
        if chamfer > 0:
            # two points of the chamfer, ordered CCW
            if i == 0:
                pts += [(cx - chamfer, cy), (cx, cy + chamfer)]
            elif i == 1:
                pts += [(cx, cy - chamfer), (cx - chamfer, cy)]
            elif i == 2:
                pts += [(cx + chamfer, cy), (cx, cy - chamfer)]
            else:
                pts += [(cx, cy + chamfer), (cx + chamfer, cy)]
            continue
        ccx, ccy = cx - sx * r, cy - sy * r
        for k in range(n + 1):
            a = a0 + (math.pi / 2) * k / n
            pts.append((ccx + r * math.cos(a), ccy + r * math.sin(a)))
    return pts


def _prism(pts, z0, z1, voff=0, cap=True):
    n = len(pts)
    v = [(x, y, z0) for x, y in pts] + [(x, y, z1) for x, y in pts]
    f = [(voff + i, voff + (i + 1) % n, voff + n + (i + 1) % n, voff + n + i) for i in range(n)]
    if cap:
        f.append(tuple(voff + i for i in reversed(range(n))))
        f.append(tuple(voff + n + i for i in range(n)))
    return v, f


def _offset_outline(pts, d):
    """offset a CCW closed polyline outward by d (miter)."""
    P = np.asarray(pts, float)
    n = len(P)
    out = []
    for i in range(n):
        a, b, c = P[i - 1], P[i], P[(i + 1) % n]
        e1 = (b - a); e1 /= (np.linalg.norm(e1) + 1e-12)
        e2 = (c - b); e2 /= (np.linalg.norm(e2) + 1e-12)
        n1 = np.array([e1[1], -e1[0]]); n2 = np.array([e2[1], -e2[0]])
        m = n1 + n2; m /= (np.linalg.norm(m) + 1e-12)
        out.append(tuple(b + m * d / max(0.2, float(np.dot(m, n1)))))
    return out


def build_plaster_column(location=(0.0, 0.0, 0.0), rotation_z=0.0, collection=None, seed=1, **params):
    p = _merge(PLASTER_DEFAULTS, params)
    root, coll = _root("plaster_column", location, rotation_z, collection)
    hx, hy = p["size_x"] / 2, p["size_y"] / 2
    pil = p["kind"] == "pilaster"
    # a pilaster: the root is at the wall face centre; the body projects toward -Y by size_y
    yshift = -hy if pil else 0.0
    pts = [(x, y + yshift) for x, y in _rounded_rect(hx, hy, p["corner_r"], p["chamfer"], 4, pil)]
    v, f = _prism(pts, 0.0, p["height"])
    mat = _plaster_material(p, hx, hy, seed, yshift)
    body = _mesh_obj("plaster_column_body", v, f, root, coll, mat, smooth=True, sharp_deg=30)
    # base
    bpts = _offset_outline(pts, p["base_t"])
    if pil:  # open at the wall: drop the outline points on the wall line and keep a U
        pass
    bv, bf = _prism(bpts, 0.0, p["base_h"])
    base_m = _flat_material("M4_base_black_%s" % p["base_color"], p["base_color"], 0.45, 0.15)
    base = _mesh_obj("plaster_column_base", bv, bf, root, coll, base_m, smooth=False)
    _bevel(base, 0.0015, 2)
    # corner guards on the free vertical corners
    if p["guards"]:
        corners = [(hx, -hy), (hx, hy), (-hx, hy), (-hx, -hy)]
        for (cx, cy) in corners:
            if pil and cy > 0:
                continue
            sx, sy = np.sign(cx), np.sign(cy)
            ang = math.atan2(sy, sx) - math.pi / 4 * 1.0
            g = build_corner_guard(location=(cx, cy + yshift, 0.0), rotation_z=math.atan2(sy, sx) - math.pi / 4,
                                   collection=coll, seed=seed, height=p["guard_h"], leg=p["guard_leg"],
                                   kind=p["guards"], z0=p["base_h"] + 0.005)
            g.parent = root
    root["m4_kind"] = p["kind"]
    return root


def build_corner_guard(location=(0.0, 0.0, 0.0), rotation_z=0.0, collection=None, seed=1, **params):
    """An L corner guard wrapping an outside corner at the root.  Local frame: the corner is the origin,
    the two wall faces run along -X and -Y from it (i.e. the guard sits on a +X/+Y corner when rotation_z=pi/4
    puts the bisector on (1,1))... in practice: rotation_z = atan2(sy, sx) - pi/4 for a corner at sign (sx, sy)."""
    p = _merge(GUARD_DEFAULTS, params)
    root, coll = _root("corner_guard", location, rotation_z, collection)
    L, t, z0, z1 = p["leg"], p["thickness"], p["z0"], p["z0"] + p["height"]
    # local: corner at origin, faces x=0 (normal +X... ) -> build legs along -X on face y=0 and along -Y on face x=0
    # leg on the face whose outward normal is +X (x = 0 plane, spanning y in [-L, 0])
    pts = [(0.0, -L), (t, -L), (t, t), (-L, t), (-L, 0.0), (0.0, 0.0)]
    # rounded nose: replace the outer corner (t, t) by an arc
    nose = []
    r = 0.006
    for k in range(6):
        a = (math.pi / 2) * k / 5
        nose.append((t - r + r * math.cos(a), t - r + r * math.sin(a)))
    pts = [(0.0, -L), (t, -L)] + nose + [(-L, t), (-L, 0.0), (0.0, 0.0)]
    v, f = _prism(pts, z0, z1)
    if p["kind"] == "stainless":
        m = _metal_material("c8c6c2", "M4_stainless", 0.22)
    else:
        m = _clear_guard_material()
    o = _mesh_obj("corner_guard_body", v, f, root, coll, m, smooth=True, sharp_deg=35)
    # 3 screw heads per leg (stainless) / adhesive tape line for clear
    if p["kind"] == "stainless":
        sm = _metal_material("9a9894", "M4_screw", 0.3, aniso=False)
        sv, sf = [], []
        for zz in np.linspace(z0 + 0.08, z1 - 0.08, 3):
            for (cx, cy, nx, ny) in ((t, -L * 0.55, 1, 0), (-L * 0.55, t, 0, 1)):
                vv, ff = _box(cx - 0.003 if nx == 0 else cx, cx + 0.003 if nx == 0 else cx + 0.0012,
                              cy - 0.003 if ny == 0 else cy, cy + 0.003 if ny == 0 else cy + 0.0012,
                              zz - 0.003, zz + 0.003, len(sv))
                sv += vv; sf += ff
        _mesh_obj("corner_guard_screws", sv, sf, root, coll, sm, smooth=False)
    return root


# ============================================================================================ base trim
def build_base_trim(points=((0.0, 0.0), (1.0, 0.0)), location=(0.0, 0.0, 0.0), rotation_z=0.0, collection=None,
                    seed=1, **params):
    """A wall base swept along a 2D polyline (wall-face line).  side='left' puts it on the left of the walking
    direction (CCW outline -> use 'right' for an outside face)."""
    p = _merge(TRIM_DEFAULTS, params)
    root, coll = _root("base_trim", location, rotation_z, collection)
    P = np.asarray(points, float)
    n = len(P)
    sgn = 1.0 if p["side"] == "left" else -1.0
    closed = p["closed"]
    # per-vertex miter normals
    norms = []
    for i in range(n):
        if closed or 0 < i < n - 1:
            a, b, c = P[i - 1], P[i], P[(i + 1) % n]
            e1 = b - a; e1 /= np.linalg.norm(e1)
            e2 = c - b; e2 /= np.linalg.norm(e2)
            n1 = sgn * np.array([-e1[1], e1[0]]); n2 = sgn * np.array([-e2[1], e2[0]])
            m = n1 + n2; m /= np.linalg.norm(m)
            norms.append(m / max(0.2, float(np.dot(m, n1))))
        else:
            e = (P[1] - P[0]) if i == 0 else (P[-1] - P[-2])
            e /= np.linalg.norm(e)
            norms.append(sgn * np.array([-e[1], e[0]]))
    t, h, r = p["thickness"], p["height"], p["top_round"]
    prof = [(0.0, 0.0), (t, 0.0), (t, h - r), (t - r * 0.3, h - r * 0.3), (t - r, h), (0.0, h)]
    verts, faces = [], []
    m = len(prof)
    for i in range(n):
        for (d, z) in prof:
            q = P[i] + norms[i] * d
            verts.append((q[0], q[1], z))
    segs = n if closed else n - 1
    for i in range(segs):
        j = (i + 1) % n
        for k in range(m - 1):
            a, b = i * m + k, i * m + k + 1
            c, d = j * m + k + 1, j * m + k
            faces.append((a, d, c, b) if sgn > 0 else (a, b, c, d))
    if not closed:
        faces.append(tuple(range(m))[::-1] if sgn > 0 else tuple(range(m)))
        last = (n - 1) * m
        faces.append(tuple(last + k for k in range(m)) if sgn > 0 else tuple(last + k for k in range(m))[::-1])
    mat = _flat_material("M4_base_black_%s" % p["color"], p["color"], 0.45, 0.15)
    _mesh_obj("base_trim_body", verts, faces, root, coll, mat, smooth=True, sharp_deg=40)
    return root


# ============================================================================================ room
def place_in_room(collection=None, seed=1):
    roots = []
    for i, (kind, (x, y), rz, kw) in enumerate(ROOM_COLUMNS):
        if kind == "tile":
            roots.append(build_tile_column(location=(x, y, 0.0), rotation_z=rz, collection=collection,
                                           seed=seed + i, **kw))
        else:
            roots.append(build_plaster_column(location=(x, y, 0.0), rotation_z=rz, collection=collection,
                                              seed=seed + i, **kw))
    return roots
