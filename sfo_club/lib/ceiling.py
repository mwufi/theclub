"""ceiling.py - the SFO Club work-room ceiling "as built" (quality piece Q8).

What it builds (all real geometry, metres, z up):
  * 2x4 ft lay-in acoustic tiles (1219.2 x 609.6 mm, long side along x) as closed solids with a beveled
    TEGULAR edge (the tile face hangs `drop` below the grid face, 45 deg arris), 19 mm thick fibre body,
    cut to the field outline with an exact boolean (the cut faces show the grey mineral-fibre core), round holes
    cut for every recessed device. Face finish: factory-painted fine-texture mineral fibre (pin-holes + grain) or
    'fissured', as TRUE micro-displacement (adaptive subdivision) plus a measured-scale humidity sag (~0.6 mm).
  * Exposed 9/16" (14.3 mm) white T-bar: main runners (38 mm web + bulb) along y every 4 ft, 4 ft cross tees,
    2 ft cross tees where a 2x2 lay-in device splits a 2x4 module, hairline butt gaps at every intersection.
  * Devices at the measured spots (contrib/p7-room-measure/plan.json, snapped so they physically fit the grid):
    2x2 plaque supply diffuser, 2x2 perforated return grille, ceiling speaker-strobe ("FIRE", prismatic lens),
    low-profile smoke detectors, round ceiling speakers, concealed sprinkler cover plate, ring-lens downlight trims.
  * Drywall soffit finish: eggshell paint with roller orange-peel, taped butt joints that 'photograph' as a faint
    crown + sheen change, screw-pop dimples, and a rounded corner bead on the soffit edge.

Entry points
  install()                          registers the device builders with assets.build (v2 of smoke_detector,
                                     ceiling_speaker_round, ceiling_diffuser_square, recessed_downlight + new ones)
  build_ceiling(field_poly, z, ...)  generic: any outline, any 2x4/2x2 grid, list of lay-ins and devices
  install_measured(room=None, ...)   this room: replaces arch.ceiling (+ return grille) and SFO_Ceiling_Fixtures
                                     built by build_scene.py, upgrades the soffit, seats the downlight lights.
"""
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix
from mathutils.geometry import tessellate_polygon

import assets as A

FT = 0.3048
TAU = 2 * math.pi

# ---------------------------------------------------------------------------------------------------- measured
# plan.json grid lines: x 1.70 2.92 4.13 5.35 (4 ft), y 3.74 4.35 4.97 5.59 (2 ft) -> one node at (1.70, 3.74)
GRID_ORIGIN_MEASURED = (1.70, 3.74)
MODULE_2x4 = (4 * FT, 2 * FT)

# lay-in 2x2 devices: (kind, x, y) measured centres; snapped to the nearest 2x2 half of a 2x4 module
LAYIN_MEASURED = [
    ("supply", 2.19, 5.90),             # plaque diffuser next to the desk-wall soffit (IMG_4964)
    ("return", 1.335, 4.73),            # perforated return, IMG_4964 top-left
]
# surface / recessed devices: (kind, x, y, rot_z). Positions from plan.json; nudged off grid members if needed.
DEVICES_MEASURED = [
    ("smoke", 2.02, 5.39, 0.0),
    ("smoke", 5.22, 5.39, 0.0),
    ("sprinkler", 2.84, 5.39, 0.0),     # plan.json 'small_sensor': a concealed sprinkler plate in the photos
    ("speaker", 4.76, 6.00, 0.0),
    ("speaker", 1.78, 4.71, 0.0),
    ("fire_strobe", 1.59, 4.02, math.pi),   # lens toward the desk wall as in IMG_4964
    ("downlight", 3.65, 5.36, 0.0),
    ("downlight", 5.67, 5.36, 0.0),
    ("downlight", 1.05, 3.20, 0.0),
    ("downlight", 1.20, 1.30, 0.0),
    ("downlight", 3.10, 4.35, 0.0),
]

# footprint radius (m) of each device on the tile and the hole it needs in the tile
DEVICE_SPEC = {
    "smoke": dict(r=0.058, hole=0.0, builder="smoke_detector"),
    "sprinkler": dict(r=0.041, hole=0.031, builder="sprinkler_concealed"),
    "speaker": dict(r=0.124, hole=0.098, builder="ceiling_speaker_round"),
    "fire_strobe": dict(r=0.090, hole=0.0, builder="fire_speaker_strobe"),
    "downlight": dict(r=0.062, hole=0.049, builder="recessed_downlight"),
    # hole only: the fixture itself comes from elsewhere (lighting_physical.downlight_fixture, Q2)
    "downlight_hole": dict(r=0.062, hole=0.049, builder=None),
}

# ---------------------------------------------------------------------------------------------------- materials
_MATS = {}


def _srgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c)


class _T:
    """Tiny node-tree helper (kept local so the module has no dependency on materials.py internals)."""

    def __init__(self, m):
        self.m = m
        self.nt = m.node_tree
        self.n = self.nt.nodes
        self.l = self.nt.links
        self.x = -600

    def node(self, typ, **inp):
        nd = self.n.new(typ)
        nd.location = (self.x, len(self.n) * -40)
        for k, v in inp.items():
            self.set(nd, k, v)
        return nd

    def set(self, nd, k, v):
        sock = nd.inputs[k]
        if isinstance(v, bpy.types.NodeSocket):
            self.l.new(v, sock)
        elif isinstance(v, bpy.types.Node):
            self.l.new(v.outputs[0], sock)
        else:
            if isinstance(v, (tuple, list)) and len(v) == 3 and len(sock.default_value) == 4:
                v = (*v, 1.0)
            sock.default_value = v

    def math(self, op, a, b=0.0, c=None, clamp=False):
        nd = self.n.new("ShaderNodeMath")
        nd.operation = op
        nd.use_clamp = clamp
        for i, v in enumerate((a, b) if c is None else (a, b, c)):
            if isinstance(v, bpy.types.NodeSocket):
                self.l.new(v, nd.inputs[i])
            elif isinstance(v, bpy.types.Node):
                self.l.new(v.outputs[0], nd.inputs[i])
            else:
                nd.inputs[i].default_value = v
        return nd.outputs[0]

    def vmath(self, op, a, b=None, scale=None):
        nd = self.n.new("ShaderNodeVectorMath")
        nd.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, bpy.types.NodeSocket):
                self.l.new(v, nd.inputs[i])
            else:
                nd.inputs[i].default_value = v
        if scale is not None:
            nd.inputs["Scale"].default_value = scale
        return nd.outputs["Value"] if op in ("LENGTH", "DOT_PRODUCT", "DISTANCE") else nd.outputs["Vector"]

    def smooth(self, x, e0, e1):
        nd = self.n.new("ShaderNodeMapRange")
        nd.interpolation_type = "SMOOTHSTEP"
        self.l.new(x, nd.inputs["Value"])
        for k, v in (("From Min", e0), ("From Max", e1)):
            if isinstance(v, bpy.types.NodeSocket):
                self.l.new(v, nd.inputs[k])
            else:
                nd.inputs[k].default_value = v
        return nd.outputs["Result"]

    def obj(self):
        return self.node("ShaderNodeTexCoord").outputs["Object"]

    def uv(self, name):
        nd = self.n.new("ShaderNodeUVMap")
        nd.uv_map = name
        return nd.outputs["UV"]

    def sep(self, v):
        nd = self.n.new("ShaderNodeSeparateXYZ")
        self.l.new(v, nd.inputs[0])
        return nd.outputs[0], nd.outputs[1], nd.outputs[2]

    def noise(self, v, scale, detail=2.0, rough=0.5, dim="3D"):
        nd = self.n.new("ShaderNodeTexNoise")
        nd.noise_dimensions = dim
        self.l.new(v, nd.inputs["Vector"])
        nd.inputs["Scale"].default_value = scale
        nd.inputs["Detail"].default_value = detail
        nd.inputs["Roughness"].default_value = rough
        return nd.outputs["Fac"]

    def voronoi(self, v, scale, rand=1.0):
        nd = self.n.new("ShaderNodeTexVoronoi")
        self.l.new(v, nd.inputs["Vector"])
        nd.inputs["Scale"].default_value = scale
        nd.inputs["Randomness"].default_value = rand
        return nd.outputs["Distance"], nd.outputs["Color"]

    def mixc(self, f, a, b):
        nd = self.n.new("ShaderNodeMix")
        nd.data_type = "RGBA"
        for k, v in (("Factor", f), ("A", a), ("B", b)):
            sock = nd.inputs[k] if k == "Factor" else [s for s in nd.inputs if s.name == k and s.type == "RGBA"][0]
            if isinstance(v, bpy.types.NodeSocket):
                self.l.new(v, sock)
            else:
                sock.default_value = (*v, 1.0) if len(v) == 3 else v
        return [o for o in nd.outputs if o.type == "RGBA"][0]

    def scalec(self, c, s):
        nd = self.n.new("ShaderNodeVectorMath")
        nd.operation = "SCALE"
        if isinstance(c, bpy.types.NodeSocket):
            self.l.new(c, nd.inputs[0])
        else:
            nd.inputs[0].default_value = c
        self.l.new(s, nd.inputs["Scale"]) if isinstance(s, bpy.types.NodeSocket) else None
        return nd.outputs["Vector"]

    def bsdf(self):
        return self.n.get("Principled BSDF")

    def out(self):
        return self.n.get("Material Output")


def _new(name, color=None):
    m = bpy.data.materials.get(name)
    if m is not None and name in _MATS:
        return None, m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    _MATS[name] = m
    if color:
        m.diffuse_color = (*color, 1.0)
    return _T(m), m


def _P(t, **kw):
    b = t.bsdf()
    for k, v in kw.items():
        t.set(b, k.replace("_", " "), v)


def _hex_holes(t, co, pitch, hole_d):
    """1 inside a hole of a 60-deg staggered perforation (object xy), 0 on metal. Two rectangular lattices."""
    x, y, _ = t.sep(co)
    out = None
    for ox, oy in ((0.0, 0.0), (0.5, 0.5)):
        gx = t.math("SUBTRACT", t.math("FRACT", t.math("ADD", t.math("DIVIDE", x, pitch), ox)), 0.5)
        gy = t.math("SUBTRACT", t.math("FRACT", t.math("ADD", t.math("DIVIDE", y, pitch * math.sqrt(3)), oy)), 0.5)
        d = t.math("SQRT", t.math("ADD", t.math("POWER", t.math("MULTIPLY", gx, pitch), 2.0),
                                  t.math("POWER", t.math("MULTIPLY", gy, pitch * math.sqrt(3)), 2.0)))
        out = d if out is None else t.math("MINIMUM", out, d)
    r = hole_d / 2
    return t.math("SUBTRACT", 1.0, t.smooth(out, r - 0.00012, r + 0.00012))


def mat_tile_face(texture="fine", sag_mm=0.6, true_disp=True):
    """Factory-painted mineral-fibre face. Height (m) drives true displacement: pin-hole perforations of a
    fine-texture tile + sand grain (+ fissures for texture='fissured') + humidity sag over the tile (UV
    'tile_uv'), per-tile tone from UV 'tile_id'."""
    name = f"ceiling_tile_face_{texture}" + ("_disp" if true_disp else "")
    t, m = _new(name, _srgb("ecebe6"))
    if t is None:
        return m
    co = t.obj()
    tid = t.uv("tile_id")
    tr, tr2, _ = t.sep(tid)
    tuv = t.uv("tile_uv")
    tu, tv, _ = t.sep(tuv)
    # decorrelate the pattern per tile (tiles are cut from different boards)
    co2 = t.vmath("ADD", co, t.vmath("SCALE", tid, None, scale=37.0))
    # pin-holes: voronoi cells ~3.2 mm, about 55 % of cells carry a hole of 0.5-1.0 mm
    dist, col = t.voronoi(co2, 310.0, 0.9)
    cr, cg, cb = t.sep(col)
    has = t.smooth(cr, 0.42, 0.47)
    rad = t.math("MULTIPLY_ADD", cg, 0.10, 0.10)          # in cell units (cell = 3.2 mm)
    pit = t.math("MULTIPLY", has, t.math("SUBTRACT", 1.0, t.smooth(dist, t.math("SUBTRACT", rad, 0.03), rad)))
    grain = t.noise(co2, 2200.0, 2.0, 0.6)
    lump = t.noise(co2, 160.0, 3.0, 0.55)
    h = t.math("MULTIPLY", pit, -0.00055)
    h = t.math("MULTIPLY_ADD", t.math("SUBTRACT", grain, 0.5), 0.00012, h)
    h = t.math("MULTIPLY_ADD", t.math("SUBTRACT", lump, 0.5), 0.00018, h)
    fiss = None
    if texture == "fissured":
        wv = t.noise(co2, 9.0, 2.0, 0.5)
        n1 = t.noise(co2, 38.0, 6.0, 0.62)
        n1 = t.math("ADD", n1, t.math("MULTIPLY", t.math("SUBTRACT", wv, 0.5), 0.25))
        ridge = t.math("ABSOLUTE", t.math("SUBTRACT", n1, 0.5))
        fiss = t.math("SUBTRACT", 1.0, t.smooth(ridge, 0.004, 0.022))
        h = t.math("MULTIPLY_ADD", fiss, -0.0014, h)
    # humidity sag: parabolic dish, + per-tile variation of +-30 %
    sag = t.math("MULTIPLY", t.math("MULTIPLY", tu, t.math("SUBTRACT", 1.0, tu)),
                 t.math("MULTIPLY", tv, t.math("SUBTRACT", 1.0, tv)))
    sag = t.math("MULTIPLY", sag, t.math("MULTIPLY_ADD", tr2, 0.6, 0.7))
    h = t.math("MULTIPLY_ADD", sag, 16.0 * sag_mm / 1000.0, h)
    # colour: warm white (LRV ~0.88), per-tile +-1.5 %, pits and fissures a little darker (self-shadowing
    # paint film is thinner in holes), very fine speckle of mineral wool showing through
    base = _srgb("eeede8")
    tone = t.math("MULTIPLY_ADD", t.math("SUBTRACT", tr, 0.5), 0.03, 1.0)
    spk = t.noise(co2, 900.0, 1.0, 0.5)
    tone = t.math("MULTIPLY", tone, t.math("MULTIPLY_ADD", t.math("SUBTRACT", spk, 0.5), 0.05, 1.0))
    tone = t.math("MULTIPLY", tone, t.math("SUBTRACT", 1.0, t.math("MULTIPLY", pit, 0.32)))
    if fiss is not None:
        tone = t.math("MULTIPLY", tone, t.math("SUBTRACT", 1.0, t.math("MULTIPLY", fiss, 0.22)))
    col = t.scalec(base, tone)
    warm = t.mixc(t.math("MULTIPLY", tr2, 0.25), col, _srgb("efe9de"))
    _P(t, Base_Color=warm, Roughness=0.93, Specular_IOR_Level=0.22, Sheen_Weight=0.2, Sheen_Roughness=0.6,
       Sheen_Tint=(1, 1, 1))
    dsp = t.n.new("ShaderNodeDisplacement")
    dsp.inputs["Midlevel"].default_value = 0.0
    dsp.inputs["Scale"].default_value = 1.0
    t.l.new(h, dsp.inputs["Height"])
    t.l.new(dsp.outputs[0], t.out().inputs["Displacement"])
    m.displacement_method = "BOTH" if true_disp else "BUMP"
    return m


def mat_tile_core():
    t, m = _new("ceiling_tile_core", _srgb("a59d90"))
    if t is None:
        return m
    co = t.obj()
    n = t.noise(co, 700.0, 3.0, 0.7)
    n2 = t.noise(co, 60.0, 2.0, 0.5)
    tone = t.math("MULTIPLY_ADD", t.math("SUBTRACT", n, 0.5), 0.35, t.math("MULTIPLY_ADD", n2, 0.1, 0.95))
    _P(t, Base_Color=t.scalec(_srgb("a59d90"), tone), Roughness=1.0, Specular_IOR_Level=0.1)
    bump = t.n.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.0006
    t.l.new(n, bump.inputs["Height"])
    t.l.new(bump.outputs[0], t.bsdf().inputs["Normal"])
    return m


def mat_paint(name="ceiling_grid_enamel", hexc="f1f0ec", rough=0.32, spec=0.5, peel=0.00003):
    """Baked polyester enamel (grid, diffuser) / satin paint. Faint orange-peel."""
    t, m = _new(name, _srgb(hexc))
    if t is None:
        return m
    n = t.noise(t.obj(), 420.0, 2.0, 0.5)
    _P(t, Base_Color=_srgb(hexc), Roughness=t.math("MULTIPLY_ADD", n, 0.06, rough - 0.03), Specular_IOR_Level=spec)
    bump = t.n.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = peel
    t.l.new(n, bump.inputs["Height"])
    t.l.new(bump.outputs[0], t.bsdf().inputs["Normal"])
    return m


def mat_plastic(name="ceiling_abs_white", hexc="eeece4", rough=0.28):
    """Injection-moulded ABS / PC housing: slightly ivory, satin, a hint of subsurface."""
    t, m = _new(name, _srgb(hexc))
    if t is None:
        return m
    n = t.noise(t.obj(), 1500.0, 1.0, 0.5)
    _P(t, Base_Color=_srgb(hexc), Roughness=t.math("MULTIPLY_ADD", n, 0.08, rough - 0.04),
       Specular_IOR_Level=0.5, Subsurface_Weight=0.15, Subsurface_Radius=(0.004, 0.003, 0.0025),
       Subsurface_Scale=0.5)
    return m


def mat_perforated(name, pitch, hole_d, hexc="efeeea", rough=0.35):
    """Painted perforated sheet with REAL holes (transparent where the pattern says hole)."""
    t, m = _new(name, _srgb(hexc))
    if t is None:
        return m
    hole = _hex_holes(t, t.obj(), pitch, hole_d)
    _P(t, Base_Color=_srgb(hexc), Roughness=rough, Specular_IOR_Level=0.45)
    tr = t.n.new("ShaderNodeBsdfTransparent")
    mix = t.n.new("ShaderNodeMixShader")
    t.l.new(hole, mix.inputs[0])
    t.l.new(t.bsdf().outputs[0], mix.inputs[1])
    t.l.new(tr.outputs[0], mix.inputs[2])
    t.l.new(mix.outputs[0], t.out().inputs["Surface"])
    return m


def mat_flat(name, hexc, rough=0.9, spec=0.3, metal=0.0):
    t, m = _new(name, _srgb(hexc))
    if t is None:
        return m
    _P(t, Base_Color=_srgb(hexc), Roughness=rough, Specular_IOR_Level=spec, Metallic=metal)
    return m


def mat_lens_clear():
    """Prismatic polycarbonate strobe lens."""
    t, m = _new("ceiling_pc_clear", (0.95, 0.95, 0.95))
    if t is None:
        return m
    _P(t, Base_Color=(0.98, 0.98, 0.98), Roughness=0.03, IOR=1.585, Transmission_Weight=1.0,
       Specular_IOR_Level=0.5)
    return m


def mat_downlight_lens(strength, kelvin=3500.0, center=0.03):
    """Opal ring lens of the downlight. strength = W/m2 in the lighting module's photometric convention
    (it is the source you SEE; the scene illumination comes from the IES light, so the lens is hidden from
    diffuse rays to avoid double counting). centre disc: darker regressed lens at `center` x strength."""
    name = f"ceiling_downlight_lens_{int(strength)}"
    t, m = _new(name, (1, 1, 1))
    if t is None:
        return m
    try:
        import lighting as L
        rgb = L.kelvin_to_rgb(kelvin)
    except Exception:
        rgb = (1.0, 0.85, 0.7)
    # radial ring profile in object space: ring between r=0.031 and 0.044 bright, centre dim
    x, y, _ = t.sep(t.obj())
    r = t.math("SQRT", t.math("ADD", t.math("POWER", x, 2.0), t.math("POWER", y, 2.0)))
    ring = t.math("MULTIPLY", t.smooth(r, 0.028, 0.033), t.math("SUBTRACT", 1.0, t.smooth(r, 0.041, 0.045)))
    k = t.math("MULTIPLY_ADD", ring, 1.0 - center, center)
    _P(t, Base_Color=(0.9, 0.9, 0.9), Roughness=0.4, Emission_Color=rgb,
       Emission_Strength=t.math("MULTIPLY", k, strength))
    return m


def mat_soffit_paint(name="drywall_soffit_eggshell", joint_spacing=8 * FT, joint_offset=(0.37, 0.52),
                     crown_mm=0.45, crown_w=0.17, framing=16 * 0.0254):
    """Level-4 finished drywall with eggshell latex: roller orange-peel, taped butt joints (crown + a slightly
    different sheen, 'photographing'), faint screw-pop dimples along the framing. Object/world space."""
    t, m = _new(name, _srgb("ecebe6"))
    if t is None:
        return m
    co = t.obj()
    x, y, z = t.sep(co)

    def line_dist(c, sp, off):
        f = t.math("FRACT", t.math("DIVIDE", t.math("SUBTRACT", c, off), sp))
        return t.math("MULTIPLY", t.math("MINIMUM", f, t.math("SUBTRACT", 1.0, f)), sp)

    dx = line_dist(x, joint_spacing, joint_offset[0])
    dy = line_dist(y, joint_spacing, joint_offset[1])
    d = t.math("MINIMUM", dx, dy)
    crown = t.math("SUBTRACT", 1.0, t.smooth(d, 0.0, crown_w))
    crown = t.math("MULTIPLY", crown, crown)
    # screw pops: along framing lines (every 16" o.c.) at 12" spacing
    sx = line_dist(x, framing, 0.11)
    sy = line_dist(y, 12 * 0.0254, 0.05)
    sd = t.math("SQRT", t.math("ADD", t.math("POWER", sx, 2.0), t.math("POWER", sy, 2.0)))
    pop = t.math("SUBTRACT", 1.0, t.smooth(sd, 0.002, 0.007))
    sel = t.smooth(t.noise(co, 3.0, 0.0, 0.5), 0.55, 0.62)        # only some screws show
    pop = t.math("MULTIPLY", pop, sel)
    peel = t.noise(co, 380.0, 2.0, 0.55)
    peel2 = t.noise(co, 55.0, 2.0, 0.5)
    h = t.math("MULTIPLY", crown, crown_mm / 1000.0)
    h = t.math("MULTIPLY_ADD", pop, -0.00012, h)
    h = t.math("MULTIPLY_ADD", peel, 0.00004, h)
    h = t.math("MULTIPLY_ADD", peel2, 0.00003, h)
    rough = t.math("MULTIPLY_ADD", crown, -0.06, t.math("MULTIPLY_ADD", peel, 0.05, 0.56))
    tone = t.math("MULTIPLY_ADD", crown, 0.008, t.math("MULTIPLY_ADD", t.math("SUBTRACT", peel2, 0.5), 0.012, 1.0))
    _P(t, Base_Color=t.scalec(_srgb("ecebe6"), tone), Roughness=rough, Specular_IOR_Level=0.38)
    bump = t.n.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 1.0
    t.l.new(h, bump.inputs["Height"])
    t.l.new(bump.outputs[0], t.bsdf().inputs["Normal"])
    return m


def _M(key):
    """Named material shortcuts used by the device builders."""
    f = {
        "enamel": lambda: mat_paint("ceiling_grid_enamel", "f1f0ec", 0.30),
        "satin": lambda: mat_paint("ceiling_steel_satin_white", "efeee9", 0.38),
        "abs": lambda: mat_plastic(),
        "abs_matte": lambda: mat_plastic("ceiling_abs_matte", "eeebe2", 0.55),
        "black": lambda: mat_flat("ceiling_plenum_black", "0c0c0c", 0.85, 0.2),
        "duct": lambda: mat_flat("ceiling_duct_galv", "5c5f61", 0.35, 0.5, 1.0),
        "red": lambda: mat_flat("ceiling_red_ink", "c41f1b", 0.45, 0.4),
        "lens": mat_lens_clear,
        "chrome": lambda: mat_flat("ceiling_reflector_al", "d8dadc", 0.12, 0.5, 1.0),
        "cone": lambda: mat_flat("ceiling_speaker_cone", "1c1c1c", 0.7, 0.3),
        "perf_return": lambda: mat_perforated("ceiling_perf_return", 0.25 * 0.0254, 0.1875 * 0.0254),
        "perf_speaker": lambda: mat_perforated("ceiling_perf_speaker", 0.0032, 0.0018, "f0efea", 0.4),
        "perf_strobe": lambda: mat_perforated("ceiling_perf_strobe", 0.0042, 0.0026, "eeece4", 0.3),
        "led_red": lambda: _led("ceiling_led_red", (1.0, 0.05, 0.02), 3.0),
        "led_green": lambda: _led("ceiling_led_green", (0.1, 1.0, 0.15), 1.5),
        "core": mat_tile_core,
    }[key]
    return f()


def _led(name, rgb, s):
    t, m = _new(name, rgb)
    if t is None:
        return m
    _P(t, Base_Color=rgb, Roughness=0.2, Emission_Color=rgb, Emission_Strength=s)
    return m


# ---------------------------------------------------------------------------------------------------- polygon utils
def _area(poly):
    return 0.5 * sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
                     for i in range(len(poly)))


def _inside(poly, x, y):
    c = False
    n = len(poly)
    for i in range(n):
        (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % n]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            c = not c
    return c


def _line_intervals(poly, axis, c, lo, hi):
    """Inside intervals of the axis-parallel line (axis='x': x=c varying y; 'y': y=c varying x) in [lo,hi]."""
    ts = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        a, b = (0, 1) if axis == "x" else (1, 0)
        if (p[a] - c) * (q[a] - c) < 0 or (p[a] == c) != (q[a] == c):
            if q[a] == p[a]:
                continue
            s = (c - p[a]) / (q[a] - p[a])
            ts.append(p[b] + s * (q[b] - p[b]))
    ts = sorted(set(ts))
    out = []
    for t0, t1 in zip(ts, ts[1:]):
        mid = (t0 + t1) / 2
        x, y = (c, mid) if axis == "x" else (mid, c)
        if _inside(poly, x, y):
            a0, a1 = max(lo, t0), min(hi, t1)
            if a1 > a0:
                out.append((a0, a1))
    return out


def _rect_overlaps(poly, x0, x1, y0, y1):
    """True if the rectangle touches the polygon interior (sampled; fine for metre-scale cells)."""
    for i in range(7):
        for j in range(7):
            if _inside(poly, x0 + (x1 - x0) * (i + 0.5) / 7, y0 + (y1 - y0) * (j + 0.5) / 7):
                return True
    return any(x0 <= p[0] <= x1 and y0 <= p[1] <= y1 for p in poly)


def _rect_inside(poly, x0, x1, y0, y1, m=0.0):
    return all(_inside(poly, x, y) for x in (x0 - m, x1 + m) for y in (y0 - m, y1 + m))


# ---------------------------------------------------------------------------------------------------- grid layout
class Layout:
    """Grid book-keeping: module, origin, the cells (2x4 or 2x2 halves) and which are taken by lay-in devices."""

    def __init__(self, field_poly, origin, module=MODULE_2x4):
        self.poly = list(field_poly) if _area(field_poly) > 0 else list(field_poly)[::-1]
        self.ox, self.oy = origin
        self.mx, self.my = module
        xs = [p[0] for p in self.poly]
        ys = [p[1] for p in self.poly]
        self.bb = (min(xs), max(xs), min(ys), max(ys))
        self.i0 = math.floor((self.bb[0] - self.ox) / self.mx)
        self.i1 = math.ceil((self.bb[1] - self.ox) / self.mx)
        self.j0 = math.floor((self.bb[2] - self.oy) / self.my)
        self.j1 = math.ceil((self.bb[3] - self.oy) / self.my)
        self.split = {}     # (i, j) -> {half_index: kind or None}

    def xline(self, i):
        return self.ox + i * self.mx

    def yline(self, j):
        return self.oy + j * self.my

    def cell_of(self, x, y):
        return math.floor((x - self.ox) / self.mx), math.floor((y - self.oy) / self.my)

    def snap_layin(self, kind, x, y):
        """Snap a 2x2 device to the nearest 2x2 half of a 2x4 module; returns centre."""
        i, j = self.cell_of(x, y)
        x0 = self.xline(i)
        half = 0 if x < x0 + self.mx / 2 else 1
        self.split.setdefault((i, j), {0: None, 1: None})[half] = kind
        cx = x0 + self.mx / 4 + half * self.mx / 2
        cy = self.yline(j) + self.my / 2
        return cx, cy

    def nudge(self, x, y, r, clear=0.015):
        """Move a round device of radius r (+clear) inside its tile so it does not straddle a grid member."""
        i, j = self.cell_of(x, y)
        x0, x1 = self.xline(i), self.xline(i + 1)
        y0, y1 = self.yline(j), self.yline(j + 1)
        if (i, j) in self.split:
            xm = x0 + self.mx / 2
            x0, x1 = (x0, xm) if x < xm else (xm, x1)
        e = r + clear + 0.0072
        nx = min(max(x, x0 + e), x1 - e)
        ny = min(max(y, y0 + e), y1 - e)
        return nx, ny

    def cells(self):
        """Yield (x0, x1, y0, y1, kind) for every tile-or-device opening touching the field. kind None = tile."""
        for i in range(self.i0, self.i1):
            for j in range(self.j0, self.j1):
                x0, x1, y0, y1 = self.xline(i), self.xline(i + 1), self.yline(j), self.yline(j + 1)
                if not _rect_overlaps(self.poly, x0, x1, y0, y1):
                    continue
                if (i, j) in self.split:
                    xm = (x0 + x1) / 2
                    s = self.split[(i, j)]
                    yield (x0, xm, y0, y1, s[0])
                    yield (xm, x1, y0, y1, s[1])
                else:
                    yield (x0, x1, y0, y1, None)


# ---------------------------------------------------------------------------------------------------- tiles
def _tile_rings(x0, x1, y0, y1, z, fw, drop, bevel, thick, flange_t):
    e0 = 0.0016                       # tile edge clearance to the web
    e1 = fw / 2 + 0.0010              # tegular step just inside the flange edge
    zf = z + flange_t                 # flange top (the tile shoulder rests here)
    return [  # (inset, z, material slot of the band BELOW this ring)  0 = face paint, 1 = core
        (e0, zf + thick, 1),
        (e0, zf, 1),
        (e1, zf, 0),
        (e1, z - drop + bevel, 0),
        (e1 + bevel, z - drop, 0),
    ]


def build_tiles(layout, z, fw=0.0143, drop=0.0065, bevel=0.003, thick=0.019, flange_t=0.0012, holes=(),
                texture="fine", true_disp=True, pixel_size=1.5, sag_mm=0.6, seed=7, name="ceiling.tiles",
                collection=None):
    """Tegular lay-in tiles for every free cell of `layout`, cut to the field outline, with round `holes`
    [(x, y, r)] for recessed devices. Returns the object."""
    rng = random.Random(seed)
    faces_to_grid = []
    bm = bmesh.new()
    uv_t = bm.loops.layers.uv.new("tile_uv")
    uv_i = bm.loops.layers.uv.new("tile_id")
    for (x0, x1, y0, y1, kind) in layout.cells():
        if kind is not None:
            continue
        rings = _tile_rings(x0, x1, y0, y1, z, fw, drop, bevel, thick, flange_t)
        tilt = (rng.uniform(-1, 1) * 0.0004, rng.uniform(-1, 1) * 0.0004)   # tiles never sit dead level
        rid = (rng.random(), rng.random())
        vr = []
        for (e, zz, _) in rings:
            pts = [(x0 + e, y0 + e), (x1 - e, y0 + e), (x1 - e, y1 - e), (x0 + e, y1 - e)]
            vr.append([bm.verts.new((px, py, zz + tilt[0] * (px - x0) / (x1 - x0) + tilt[1] * (py - y0) / (y1 - y0)))
                       for px, py in pts])
        faces = []
        top = bm.faces.new(vr[0])
        top.material_index = 1
        faces.append(top)
        for k in range(len(vr) - 1):
            a, b = vr[k], vr[k + 1]
            for q in range(4):
                q1 = (q + 1) % 4
                f = bm.faces.new((a[q1], a[q], b[q], b[q1]))
                f.material_index = rings[k + 1][2] if k >= 1 else 1
                faces.append(f)
        face = bm.faces.new(list(reversed(vr[-1])))
        face.material_index = 0
        faces.append(face)
        faces_to_grid.append(face)
        for f in faces:
            for lp in f.loops:
                co = lp.vert.co
                lp[uv_t].uv = ((co.x - x0) / (x1 - x0), (co.y - y0) / (y1 - y0))
                lp[uv_i].uv = rid
    # pre-dice the exposed faces (~10 cm quads) so holes/outline cuts make well-shaped triangles and the
    # sag/micro-displacement has a sane base mesh
    for f in faces_to_grid:
        es = list(f.edges)
        bmesh.ops.subdivide_edges(bm, edges=es, cuts=7, use_grid_fill=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat_tile_face(texture, sag_mm=sag_mm, true_disp=true_disp))
    me.materials.append(mat_tile_core())
    coll = collection or bpy.context.collection
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    # --- cut: intersect with the field prism, subtract device holes (exact boolean; cut faces get the core)
    cutters = []
    pm = bmesh.new()
    lo = [pm.verts.new((p[0], p[1], z - 0.05)) for p in layout.poly]
    hi = [pm.verts.new((p[0], p[1], z + 0.08)) for p in layout.poly]
    pm.faces.new(list(reversed(lo)))
    pm.faces.new(hi)
    n = len(lo)
    for i in range(n):
        j = (i + 1) % n
        pm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bmesh.ops.recalc_face_normals(pm, faces=pm.faces)
    pme = bpy.data.meshes.new(name + ".cut_field")
    pm.to_mesh(pme)
    pm.free()
    pme.materials.append(mat_tile_core())
    prism = bpy.data.objects.new(name + ".cut_field", pme)
    coll.objects.link(prism)
    cutters.append(prism)
    hcoll = None
    if holes:
        hcoll = bpy.data.collections.new(name + ".cut_holes")
        hm = bmesh.new()
        for (hx, hy, hr) in holes:
            bmesh.ops.create_cone(hm, cap_ends=True, cap_tris=False, segments=64, radius1=hr, radius2=hr,
                                  depth=0.1, matrix=Matrix.Translation((hx, hy, z)))
        hme = bpy.data.meshes.new(name + ".cut_holes")
        hm.to_mesh(hme)
        hm.free()
        hme.materials.append(mat_tile_core())
        ho = bpy.data.objects.new(name + ".cut_holes", hme)
        hcoll.objects.link(ho)
        cutters.append(ho)
    b1 = ob.modifiers.new("field", "BOOLEAN")
    b1.operation = "INTERSECT"
    b1.object = prism
    b1.solver = "EXACT"
    if hasattr(b1, "material_mode"):
        b1.material_mode = "TRANSFER"
    if holes:
        b2 = ob.modifiers.new("holes", "BOOLEAN")
        b2.operation = "DIFFERENCE"
        b2.object = cutters[1]
        b2.solver = "EXACT"
        if hasattr(b2, "material_mode"):
            b2.material_mode = "TRANSFER"
    prism.hide_render = True
    prism.hide_viewport = True
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear()
    old = ob.data
    ob.data = me2
    me2.name = name
    bpy.data.meshes.remove(old)
    for c in cutters:
        d = c.data
        bpy.data.objects.remove(c)
        bpy.data.meshes.remove(d)
    if hcoll is not None:
        bpy.data.collections.remove(hcoll)
    # exact boolean leaves 'keyhole' n-gons around the holes; ear-clip them so render triangulation is right
    bm2 = bmesh.new()
    bm2.from_mesh(me2)
    ng = [f for f in bm2.faces if len(f.verts) > 4]
    if ng:
        res = bmesh.ops.triangulate(bm2, faces=ng, quad_method="BEAUTY", ngon_method="EAR_CLIP")
        tri = res["faces"]
        inner = list({e for f in tri for e in f.edges if not e.is_boundary and all(len(v.link_faces) > 0 for v in e.verts)
                      and len({g.material_index for g in e.link_faces}) == 1
                      and all(abs(g.normal.z) > 0.99 for g in e.link_faces)})
        bmesh.ops.beautify_fill(bm2, faces=tri, edges=inner)
    bm2.to_mesh(me2)
    bm2.free()
    # make sure face/core slots survived the boolean
    if len(me2.materials) == 0:
        me2.materials.append(mat_tile_face(texture, sag_mm=sag_mm, true_disp=true_disp))
        me2.materials.append(mat_tile_core())
    for p in me2.polygons:
        p.use_smooth = False
    if true_disp:
        sd = ob.modifiers.new("TileDisp", "SUBSURF")
        sd.subdivision_type = "SIMPLE"
        sd.use_adaptive_subdivision = True
        sd.adaptive_space = "PIXEL"
        sd.adaptive_pixel_size = pixel_size
    ob["sfo_kind"] = "acoustic_ceiling"
    return ob


# ---------------------------------------------------------------------------------------------------- grid
def build_grid(layout, z, fw=0.0143, flange_t=0.0012, main_h=0.038, cross_h=0.027, web_t=0.0009,
               gap=0.0004, name="ceiling.grid", collection=None):
    """Exposed 9/16" T-bar: mains along y on every x line, 4' cross tees along x between mains on every y line,
    2' cross tees at the middle of split modules. Clipped to the field polygon. Returns the object."""
    mb = A.MB()
    paint = _M("enamel")
    dark = mat_flat("ceiling_grid_web_galv", "b9bbbc", 0.4, 0.5, 0.0)
    poly = layout.poly
    bx0, bx1, by0, by1 = layout.bb

    def tee(axis, c, a0, a1, h, bulb):
        # flange (painted underside), web + bulb (galvanised steel, hidden mostly)
        if axis == "y":      # member runs along y at x=c
            mb.box2(c - fw / 2, c + fw / 2, a0, a1, z, z + flange_t, paint)
            mb.box2(c - web_t / 2, c + web_t / 2, a0, a1, z + flange_t, z + h - (0.006 if bulb else 0), dark)
            if bulb:
                mb.box2(c - 0.0028, c + 0.0028, a0, a1, z + h - 0.006, z + h, dark)
        else:
            mb.box2(a0, a1, c - fw / 2, c + fw / 2, z, z + flange_t, paint)
            mb.box2(a0, a1, c - web_t / 2, c + web_t / 2, z + flange_t, z + h - (0.005 if bulb else 0), dark)
            if bulb:
                mb.box2(a0, a1, c - 0.0022, c + 0.0022, z + h - 0.005, z + h, dark)

    for i in range(layout.i0, layout.i1 + 1):
        x = layout.xline(i)
        for (a0, a1) in _line_intervals(poly, "x", x, by0, by1):
            tee("y", x, a0, a1, main_h, True)
    for j in range(layout.j0, layout.j1 + 1):
        y = layout.yline(j)
        for i in range(layout.i0, layout.i1):
            xa, xb = layout.xline(i) + fw / 2 + gap, layout.xline(i + 1) - fw / 2 - gap
            for (a0, a1) in _line_intervals(poly, "y", y, xa, xb):
                tee("x", y, a0, a1, cross_h, True)
    for (i, j) in layout.split:
        xm = layout.xline(i) + layout.mx / 2
        ya, yb = layout.yline(j) + fw / 2 + gap, layout.yline(j + 1) - fw / 2 - gap
        for (a0, a1) in _line_intervals(poly, "x", xm, ya, yb):
            tee("y", xm, a0, a1, cross_h, True)
    coll = collection or bpy.context.collection
    old, A._TARGET = A._TARGET, coll
    try:
        ob = mb.finish(name, None, smooth=False, bevel=0.0004, bseg=1, angle=60)
    finally:
        A._TARGET = old
    ob["sfo_kind"] = "ceiling_grid"
    return ob


# ---------------------------------------------------------------------------------------------------- devices
def _fin(mb, name, root, **kw):
    kw.setdefault("recalc", False)
    return mb.finish(name, root, **kw)


def ceiling_diffuser_plaque(size=0.6096 - 0.003, plaque=0.40, drop=0.016, neck_d=0.25):
    """2x2 lay-in plaque supply diffuser (IMG_4964): stepped frame resting on the grid, recessed back pan, a
    square plaque hung below the frame with a dark perimeter slot, round neck + galvanised duct above.
    Origin: grid face (z=0); everything hangs from there."""
    root = A._root("ceiling_diffuser_plaque")
    a = size / 2
    p = plaque / 2
    m = A.MB()
    satin = _M("satin")
    # frame: a lathe-like square loft: rests on the flange top (+1.2 mm), steps down, slopes up into the pan
    prof = [(a, 0.0013), (a, 0.0003), (a - 0.022, 0.0003), (a - 0.024, -0.0025), (a - 0.030, -0.004),
            (a - 0.036, -0.002), (a - 0.060, 0.022), (a - 0.064, 0.026)]
    _square_loft(m, prof, satin)
    # back pan with neck opening (just a flat square ring at the pan level, dark inside the neck)
    _square_ring(m, a - 0.064, neck_d / 2 + 0.002, 0.026, satin, round_inner=True)
    m.lathe([(neck_d / 2, 0.026), (neck_d / 2, 0.20), (neck_d / 2 + 0.002, 0.20)], _M("duct"), segs=48)
    m.lathe([(0.0, 0.19), (neck_d / 2, 0.19)], _M("black"), segs=48)
    # plaque: folded-edge steel plate with rounded edges
    pp = [(p, -drop + 0.012), (p, -drop + 0.002), (p - 0.002, -drop), (0.0, -drop)]
    _square_loft(m, pp, satin, cap_center=True)
    # hanger straps (seen in the slot as faint shadows)
    for s in (-1, 1):
        m.box2(s * p * 0.6 - 0.008, s * p * 0.6 + 0.008, -0.004, 0.004, -drop + 0.012, 0.026, satin)
    _fin(m, "diffuser.body", root, smooth=False, bevel=0.0007, bseg=2, angle=35)
    return root


def _square_loft(mb, prof, mat, cap_center=False):
    """Loft square rings (half-size a, z) -> faces; optional centre cap at the last ring."""
    bm = mb.bm
    rings = []
    for (a, z) in prof:
        if a <= 1e-6:
            rings.append(None)
            continue
        rings.append([bm.verts.new(p) for p in ((-a, -a, z), (a, -a, z), (a, a, z), (-a, a, z))])
    faces = []
    for r0, r1 in zip(rings, rings[1:]):
        if r0 is None or r1 is None:
            continue
        for i in range(4):
            j = (i + 1) % 4
            faces.append(bm.faces.new((r0[i], r0[j], r1[j], r1[i])))
    if cap_center:
        last = [r for r in rings if r is not None][-1]
        faces.append(bm.faces.new(last))
    verts = [v for r in rings if r is not None for v in r]
    mb._tag(verts, mat, faces)
    return faces


def _square_ring(mb, a, r_in, z, mat, round_inner=True, segs=48):
    """Flat face between a square (half-size a) and a circle r_in, at height z (normal down)."""
    bm = mb.bm
    outer = [(-a, -a), (a, -a), (a, a), (-a, a)]
    inner = [(r_in * math.cos(TAU * k / segs), r_in * math.sin(TAU * k / segs)) for k in range(segs)]
    o3 = [Vector((x, y, 0)) for x, y in outer]
    i3 = [Vector((x, y, 0)) for x, y in inner]
    allp = outer + inner
    vs = [bm.verts.new((x, y, z)) for x, y in allp]
    faces = []
    for tri in tessellate_polygon([o3, i3]):
        try:
            faces.append(bm.faces.new([vs[k] for k in tri]))
        except ValueError:
            pass
    mb._tag(vs, mat, faces)


def return_grille_perforated(size=0.6096 - 0.003, border=0.028, depth=0.05):
    """2x2 lay-in perforated return (3/16" holes, 1/4" stagger, ~51 % open) with a rolled border; black
    plenum box and a duct collar behind, so the holes read as the dark grey of IMG_4964."""
    root = A._root("return_grille_perforated")
    a = size / 2
    m = A.MB()
    satin = _M("satin")
    prof = [(a, 0.0013), (a, 0.0003), (a - border + 0.004, 0.0003), (a - border + 0.002, -0.0015),
            (a - border, -0.0005), (a - border, 0.004)]
    _square_loft(m, prof, satin)
    _fin(m, "return.frame", root, smooth=False, bevel=0.0006, bseg=2, angle=35)
    f = A.MB()
    f.box2(-(a - border), a - border, -(a - border), a - border, -0.0011, -0.0003, _M("perf_return"))
    _fin(f, "return.face", root, smooth=False)
    b = A.MB()
    q = a - border
    for (x0, x1, y0, y1) in ((-q, q, -q, -q + 0.001), (-q, q, q - 0.001, q), (-q, -q + 0.001, -q, q),
                             (q - 0.001, q, -q, q)):
        b.box2(x0, x1, y0, y1, 0.0, depth, _M("black"))
    b.box2(-q, q, -q, q, depth, depth + 0.001, _M("black"))
    b.cyl(0.13, 0.15, (0, 0, depth + 0.075), _M("duct"), segs=40)
    _fin(b, "return.plenum", root, smooth=False)
    return root


def fire_speaker_strobe(r=0.086, h=0.046, text="FIRE"):
    """Ceiling-mount fire-alarm speaker-strobe (IMG_4964): round white body, perforated speaker grille, red
    'FIRE' on the rim and a protruding prismatic strobe lens with xenon tube + reflector. Origin on the tile face,
    lens toward local -y."""
    root = A._root("fire_speaker_strobe")
    m = A.MB()
    abs_ = _M("abs")
    # body: flat ceiling plate, rounded skirt, slightly domed face with a recessed grille seat
    m.lathe([(0.0, 0.0), (r, 0.0), (r, -0.004), (r - 0.002, -0.010), (r - 0.006, -0.030), (r - 0.012, -h + 0.006),
             (r - 0.016, -h + 0.002), (r * 0.66, -h + 0.001), (r * 0.66, -h + 0.004), (r * 0.62, -h + 0.004),
             (r * 0.62, -h + 0.0045)], abs_, segs=96)
    _fin(m, "strobe.body", root, smooth=True, bevel=0.0012, bseg=2, angle=25)
    g = A.MB()
    g.cyl(r * 0.62, 0.0008, (0, 0, -h + 0.0045), _M("perf_strobe"), segs=96)
    g.cyl(r * 0.58, 0.002, (0, 0, -h + 0.012), _M("black"), segs=48)
    _fin(g, "strobe.grille", root, smooth=True)
    # strobe lens housing on the -y side of the face
    L = A.MB()
    lw, ld, lh = 0.070, 0.034, 0.030
    y0 = -r - 0.006
    L.box2(-lw / 2 - 0.004, lw / 2 + 0.004, y0 - 0.004, y0 + ld + 0.002, -h + 0.002, -h + 0.008, abs_)   # bezel
    _fin(L, "strobe.bezel", root, smooth=False, bevel=0.0015, bseg=2, angle=30)
    P = A.MB()
    lens = _M("lens")
    # clear block with prism ribs along x on the bottom and the outer side (real geometry)
    P.box2(-lw / 2, lw / 2, y0, y0 + ld, -h - lh + 0.004, -h + 0.002, lens)
    nr = 10
    for k in range(nr):
        x = -lw / 2 + (k + 0.5) * lw / nr
        P.box((lw / nr * 0.7, ld * 0.96, 0.003), (x, y0 + ld / 2, -h - lh + 0.003), lens, rot=(0, math.radians(45), 0))
        P.box((lw / nr * 0.7, 0.003, (lh - 0.006) * 0.96), (x, y0 - 0.0006, -h - lh / 2 + 0.002), lens,
              rot=(0, 0, math.radians(45)))
    _fin(P, "strobe.lens", root, smooth=False)
    X = A.MB()
    X.cyl(0.0025, lw * 0.7, (0, y0 + ld * 0.45, -h - lh * 0.45), lens, axis="X", segs=16)
    _fin(X, "strobe.tube", root, smooth=True)
    R = A.MB()
    for s in (-1, 1):
        R.box((lw * 0.8, 0.001, lh * 0.7), (0, y0 + ld * 0.45 + s * 0.008, -h - lh * 0.3), _M("chrome"),
              rot=(s * math.radians(35), 0, 0))
    _fin(R, "strobe.reflector", root, smooth=False)
    # red 'FIRE' on the rim, on the lens side, readable from below
    try:
        tob = A._font("strobe.text", text, 0.015, root, (0, r - 0.021, -h + 0.0014), "prop_red_label",
                      rot=(math.pi, 0, 0))
        tob.data.materials.clear()
        tob.data.materials.append(_M("red"))
        tob.data.extrude = 0.0001
    except Exception as e:  # pragma: no cover
        print("[ceiling] font skipped:", e)
    return root


def smoke_detector(r=0.056):
    """Low-profile photoelectric smoke detector (IMG_4964 near the diffuser): base ring, chamber cap on posts
    with a dark vent gap between, red status LED + LED light pipe, small test lug."""
    root = A._root("smoke_detector")
    m = A.MB()
    abs_ = _M("abs")
    m.lathe([(0.0, 0.0), (r, 0.0), (r, -0.004), (r - 0.003, -0.010), (r - 0.010, -0.013), (r * 0.70, -0.014),
             (r * 0.70, -0.012), (0.0, -0.012)], abs_, segs=72)
    rc = r * 0.66
    m.lathe([(0.0, -0.020), (rc, -0.020), (rc, -0.024), (rc - 0.004, -0.031), (rc * 0.5, -0.034),
             (0.0, -0.0345)], abs_, segs=72)
    for k in range(12):                      # vent posts
        a = TAU * k / 12
        m.box((0.004, 0.0025, 0.009), (rc * 0.93 * math.cos(a), rc * 0.93 * math.sin(a), -0.016), abs_,
              rot=(0, 0, a))
    _fin(m, "smoke.body", root, smooth=True, bevel=0.0008, bseg=2, angle=25)
    d = A.MB()
    d.cyl(rc * 0.9, 0.007, (0, 0, -0.016), _M("black"), segs=48)        # labyrinth seen through the vents
    d.sphere(0.0022, (rc * 0.55, 0, -0.0345), _M("led_red"), u=12, v=6)
    _fin(d, "smoke.inner", root, smooth=True)
    return root


def ceiling_speaker_round(r=0.124, grille_r=0.098):
    """8" in-ceiling speaker: thin rolled flange, slightly domed micro-perforated grille (real holes), black
    cone + dust cap visible through it."""
    root = A._root("ceiling_speaker_round")
    m = A.MB()
    m.lathe([(grille_r + 0.002, 0.010), (grille_r + 0.002, 0.0), (grille_r + 0.004, -0.0028), (r - 0.004, -0.0032),
             (r - 0.0005, -0.0018), (r, 0.0)], _M("abs"), segs=96)
    _fin(m, "speaker.flange", root, smooth=True, bevel=0.0005, bseg=2, angle=25)
    g = A.MB()
    prof = [(grille_r, -0.0026)] + [(grille_r * (1 - k / 8), -0.0026 - 0.003 * (1 - (1 - k / 8) ** 2))
                                     for k in range(1, 9)]
    g.lathe(prof, _M("perf_speaker"), segs=96)
    _fin(g, "speaker.grille", root, smooth=True)
    c = A.MB()
    c.lathe([(grille_r - 0.004, 0.012), (0.03, 0.045), (0.0, 0.045)], _M("cone"), segs=48)
    c.sphere(0.028, (0, 0, 0.040), _M("cone"), scale=(1, 1, 0.45), u=24, v=10)
    c.lathe([(grille_r + 0.002, 0.010), (grille_r + 0.002, 0.06), (0, 0.06)], _M("black"), segs=48)
    _fin(c, "speaker.driver", root, smooth=True)
    return root


def sprinkler_concealed(plate_r=0.0365, cup_r=0.031):
    """Concealed pendant sprinkler: white cover plate floating ~3 mm under the ceiling on a cup; the shadow gap
    is what you see from the floor."""
    root = A._root("sprinkler_concealed")
    m = A.MB()
    m.lathe([(cup_r, 0.03), (cup_r, 0.0), (cup_r + 0.006, -0.0006), (cup_r + 0.0075, 0.0)], _M("satin"), segs=64)
    m.lathe([(0.0, 0.03), (cup_r, 0.03)], _M("black"), segs=32)
    _fin(m, "sprinkler.cup", root, smooth=True)
    p = A.MB()
    p.lathe([(0.0, -0.0042), (plate_r - 0.002, -0.0042), (plate_r, -0.0034), (plate_r, -0.0026),
             (plate_r - 0.001, -0.0022), (0.0, -0.0022)], _M("satin"), segs=72)
    for k in range(3):     # solder tabs
        a = TAU * k / 3 + 0.3
        p.box((0.004, 0.003, 0.004), ((plate_r - 0.006) * math.cos(a), (plate_r - 0.006) * math.sin(a), 0.0), _M("satin"))
    _fin(p, "sprinkler.plate", root, smooth=True, bevel=0.0004, bseg=1, angle=30)
    return root


def recessed_downlight(diameter=0.124, lumens=1100, kelvin=3500, beam_deg=70, lens_strength=None, watts=None,
                       light=False, aperture=0.092, regress=0.004):
    """4" ring-lens downlight trim (IMG_4968): thin white flange, white regressed baffle, opal ring lens with a
    darker centre (that bright annulus in the photos). The lens is a visible source only: the illumination
    comes from the scene's IES light (lighting.ies_light); light=True adds a matching spot like v1."""
    root = A._root("recessed_downlight")
    R = diameter / 2
    ap = aperture / 2
    m = A.MB()
    m.lathe([(ap + 0.001, 0.004), (ap, -0.0005), (ap + 0.002, -0.0030), (R - 0.003, -0.0032), (R, -0.0015),
             (R, 0.0)], _M("abs"), segs=96)
    m.lathe([(ap - 0.0005, regress), (ap, 0.0)], _M("satin"), segs=96)                 # white baffle cone
    _fin(m, "downlight.trim", root, smooth=True, bevel=0.0004, bseg=2, angle=25)
    try:
        import lighting as Lm
        eff = Lm.EFFICACY
    except Exception:
        eff = 683.0 / 4.0
    lens_area = math.pi * (ap - 0.002) ** 2
    # exitance of the lens if it emitted the fixture's flux (Lambertian); ring gets the flux, centre 18 %
    ring_frac = (0.044 ** 2 - 0.031 ** 2) / (ap - 0.002) ** 2
    strength = lens_strength if lens_strength is not None else lumens / eff / (lens_area * (ring_frac + 0.03 * (1 - ring_frac)))
    e = A.MB()
    e.lathe([(0.029, regress), (ap - 0.001, regress)], mat_downlight_lens(strength, kelvin), segs=96)
    lob = _fin(e, "downlight.lens", root, smooth=False)
    lob.visible_shadow = False
    lob.visible_diffuse = False
    c = A.MB()    # centre: translucent cover over the driver, faintly lit from the ring (photo: dim grey disc)
    c.lathe([(0.0, regress + 0.0015), (0.029, regress + 0.0015), (0.029, regress)], _led("ceiling_downlight_centre", (0.85, 0.84, 0.82), 0.6), segs=64)
    cob = _fin(c, "downlight.centre", root, smooth=False)
    cob.visible_shadow = False
    cob.visible_diffuse = False        # seen directly + in glossy reflections; the IES light does the lighting
    if light:
        ld = bpy.data.lights.new("downlight.light", "SPOT")
        ld.spot_size = math.radians(beam_deg)
        ld.spot_blend = 0.6
        ld.shadow_soft_size = ap * 0.8
        ld.energy = watts if watts is not None else A._lumens_to_watts(lumens, beam_deg)
        ld.color = A._kelvin_rgb(kelvin)
        lo = A._link(bpy.data.objects.new("downlight.light", ld), root)
        lo.location = (0, 0, regress - 0.003)
    root["lens_z"] = regress
    return root


BUILDERS = {
    "ceiling_diffuser_plaque": ceiling_diffuser_plaque,
    "return_grille_perforated": return_grille_perforated,
    "fire_speaker_strobe": fire_speaker_strobe,
    "smoke_detector": smoke_detector,
    "ceiling_speaker_round": ceiling_speaker_round,
    "sprinkler_concealed": sprinkler_concealed,
    "recessed_downlight": recessed_downlight,
}
INFO = {
    "ceiling_diffuser_plaque": ("2x2 lay-in plaque supply diffuser (stepped frame, dropped plaque, neck)",
                                ["ceiling", "hvac", "fixture"]),
    "return_grille_perforated": ("2x2 lay-in perforated return grille with plenum", ["ceiling", "hvac", "fixture"]),
    "fire_speaker_strobe": ("Ceiling speaker-strobe with red FIRE text and prismatic lens", ["ceiling", "fire", "fixture"]),
    "smoke_detector": ("Low-profile smoke detector v2 (vent gap, LED)", ["ceiling", "fire", "fixture"]),
    "ceiling_speaker_round": ("8in ceiling speaker v2 (micro-perf grille, cone)", ["ceiling", "audio", "fixture"]),
    "sprinkler_concealed": ("Concealed sprinkler cover plate", ["ceiling", "fire", "fixture"]),
    "recessed_downlight": ("4in ring-lens downlight trim v2 (visible opal ring)", ["ceiling", "light", "fixture"]),
}


def install():
    """Register the v2/new ceiling devices with assets.build() (drops cached v1 prototypes)."""
    for n, f in BUILDERS.items():
        A.BUILDERS[n] = f
        A.MOUNT[n] = "ceiling"
        if n not in A.NAMES:
            A.NAMES.append(n)
        if hasattr(A, "INFO") and n in INFO:
            A.INFO[n] = INFO[n]
        for k in [k for k in A._CACHE if k[0] == n]:
            del A._CACHE[k]
    # the plain-name aliases scenes already use
    A.BUILDERS["ceiling_diffuser_square"] = ceiling_diffuser_plaque
    for k in [k for k in A._CACHE if k[0] == "ceiling_diffuser_square"]:
        del A._CACHE[k]


# ---------------------------------------------------------------------------------------------------- assembly
def build_ceiling(field_poly, z, grid_origin, module=MODULE_2x4, layins=(), devices=(), fw=0.0143, drop=0.0065,
                  texture="fine", true_disp=True, pixel_size=1.5, sag_mm=0.6, collection=None, seed=7,
                  downlight_kw=None):
    """Generic ceiling. field_poly: outline (xy) of the tile field; z: grid face height (underside of the T-bar).
    layins: [(kind 'supply'|'return', x, y)] snapped to a 2x2 half of the module. devices: [(kind, x, y, rot)]
    with kind in DEVICE_SPEC, nudged off grid members. Returns dict(collection, tiles, grid, devices, layout)."""
    install()
    coll = collection or bpy.data.collections.new("SFO_Ceiling")
    if collection is None:
        bpy.context.scene.collection.children.link(coll)
    lay = Layout(field_poly, grid_origin, module)
    placed = []
    for (kind, x, y) in layins:
        cx, cy = lay.snap_layin(kind, x, y)
        placed.append((kind, cx, cy, 0.0, z))
    zf = z - drop
    holes = []
    for (kind, x, y, rz) in devices:
        sp = DEVICE_SPEC[kind]
        nx, ny = lay.nudge(x, y, sp["r"])
        if sp["hole"]:
            holes.append((nx, ny, sp["hole"]))
        placed.append((kind, nx, ny, rz, zf))
    tiles = build_tiles(lay, z, fw=fw, drop=drop, holes=holes, texture=texture, true_disp=true_disp,
                        pixel_size=pixel_size, sag_mm=sag_mm, seed=seed, name="ceiling.tiles", collection=coll)
    grid = build_grid(lay, z, fw=fw, name="ceiling.grid", collection=coll)
    roots = []
    for (kind, x, y, rz, zz) in placed:
        if kind in DEVICE_SPEC and DEVICE_SPEC[kind]["builder"] is None:
            continue
        nm = {"supply": "ceiling_diffuser_plaque", "return": "return_grille_perforated"}.get(kind) \
            or DEVICE_SPEC[kind]["builder"]
        kw = dict(downlight_kw or {}) if kind == "downlight" else {}
        r = A.build(nm, collection=coll, location=(x, y, zz), rotation_z=rz, **kw)
        r["ceiling_kind"] = kind
        roots.append(r)
    return dict(collection=coll, tiles=tiles, grid=grid, devices=roots, layout=lay, placed=placed)


def upgrade_soffit(soffit, cove_back=None, corner_r=0.003):
    """Eggshell drywall finish with taped joints + a rounded corner bead on the soffit's free edge."""
    m = mat_soffit_paint()
    for ob in (soffit, cove_back):
        if ob is None:
            continue
        ob.data.materials.clear()
        ob.data.materials.append(m)
        for p in ob.data.polygons:
            p.material_index = 0
    if soffit is not None and corner_r:
        b = soffit.modifiers.get("CornerBead") or soffit.modifiers.new("CornerBead", "BEVEL")
        b.width = corner_r
        b.segments = 3
        b.limit_method = "ANGLE"
        b.angle_limit = math.radians(50)
        b.harden_normals = False
        b.use_clamp_overlap = True
        ws = soffit.modifiers.new("Weld", "WELD")
        ws.merge_threshold = 0.0005
        soffit.modifiers.move(len(soffit.modifiers) - 1, 0)


def seat_downlight_lights(placed, lens_z, tol=0.12):
    """Move the scene's downlight lights (any LIGHT within `tol` in xy of a placed downlight) up into the
    lens plane so the trim's aperture really is the emitter (cut-off by the baffle, as built)."""
    n = 0
    dls = [(x, y, zz) for (k, x, y, rz, zz) in placed if k == "downlight"]
    for ob in bpy.data.objects:
        if ob.type != "LIGHT" or ob.data.type not in ("SPOT", "POINT"):
            continue
        for (x, y, zz) in dls:
            if abs(ob.location.x - x) < tol and abs(ob.location.y - y) < tol and abs(ob.location.z - zz) < 0.1:
                ob.location = (x, y, zz + lens_z - 0.0035)
                ob.data.shadow_soft_size = min(ob.data.shadow_soft_size, 0.03)
                n += 1
    return n


def install_measured(room=None, texture="fine", true_disp=True, pixel_size=1.5, seat_lights=True, soffit=True,
                     remove_old=True, field_z=None, downlight_lm=1100.0, downlight_k=3500.0,
                     downlight_trims=True):
    """Replace the measured room's flat ceiling (architecture.acoustic_ceiling + RETURN_GRILLE) and the
    SFO_Ceiling_Fixtures built by scene/build_scene.py with the as-built ceiling. Call after the room and the
    lighting preset exist. Returns build_ceiling()'s dict.
    downlight_trims=False: drill the downlight openings only, for a rig that brings its own fixtures
    (lighting_physical.install, Q2); also skips seat_lights."""
    import architecture as ARCH
    s = ARCH.ROOM_MEASURED
    z = field_z if field_z is not None else (float(room["field_z"]) if room is not None and "field_z" in room
                                             else s["field_z"])
    outline = ARCH.room_outline_measured(s)
    field_poly = ARCH.offset_polygon(outline, -(s["soffit_w"] - s["field_overlap"]))
    if remove_old:
        for nm in ("arch.ceiling", "arch.ceiling.return_grille"):
            ob = bpy.data.objects.get(nm)
            if ob is not None:
                bpy.data.objects.remove(ob, do_unlink=True)
        fx = bpy.data.collections.get("SFO_Ceiling_Fixtures")
        if fx is not None:
            for ob in list(fx.all_objects):
                bpy.data.objects.remove(ob, do_unlink=True)
            bpy.data.collections.remove(fx)
        # v1 downlight trims built by lighting.downlight(with_fixture=True), if any
        for ob in list(bpy.data.objects):
            if ob.get("asset_name") == "recessed_downlight":
                for c in list(ob.children_recursive):
                    bpy.data.objects.remove(c, do_unlink=True)
                bpy.data.objects.remove(ob, do_unlink=True)
    parent = None
    if room is not None and isinstance(room, bpy.types.Collection):
        parent = room
    coll = bpy.data.collections.new("SFO_Ceiling")
    (parent or bpy.context.scene.collection).children.link(coll)
    devices = DEVICES_MEASURED if downlight_trims else \
        [(("downlight_hole" if k == "downlight" else k), x, y, r) for (k, x, y, r) in DEVICES_MEASURED]
    out = build_ceiling(field_poly, z, GRID_ORIGIN_MEASURED, MODULE_2x4, LAYIN_MEASURED, devices,
                        texture=texture, true_disp=true_disp, pixel_size=pixel_size, collection=coll,
                        downlight_kw=dict(lumens=downlight_lm, kelvin=downlight_k))
    if soffit:
        upgrade_soffit(bpy.data.objects.get("arch.soffit"), bpy.data.objects.get("arch.soffit.cove_back"))
    if seat_lights and downlight_trims:
        lz = [r.get("lens_z", 0.004) for r in out["devices"] if r.get("ceiling_kind") == "downlight"]
        out["seated_lights"] = seat_downlight_lights(out["placed"], lz[0] if lz else 0.014)
    return out
