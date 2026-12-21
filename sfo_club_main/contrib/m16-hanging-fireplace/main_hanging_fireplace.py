"""M16 hanging-fireplace: a suspended black cone fireplace (SFO Club main room, fireplace nook, IMG_4976).

An original, generic design in the spirit of the photographed piece (a spun-steel trumpet hood on a ceiling-hung
flue, a cylindrical glass screen and a bowl hearth). No maker's name, logo or exact product geometry is copied.

Everything is built in real-world metres with applied scale, z up. The root is an Empty at the floor point under
the fireplace axis. Call:

    import sys; sys.path.insert(0, "<this folder>")
    import main_hanging_fireplace as HF
    root = HF.build_hanging_fireplace(location=(x, y, 0), rotation_z=0.0, collection=None, seed=0,
                                      ceiling_z=3.40, rim_z=1.36)

Builders (each takes location, rotation_z, collection, seed, **params and returns its root object):
    build_hanging_fireplace  the whole unit (calls the parts below, parented to one Empty)
    ceiling_collar           black escutcheon plate + shadow gap at the ceiling
    flue_and_hood            one spun thin-wall shell: straight flue, trumpet flare, rolled bead rim; slip-joint sleeve
    glass_screen             cylindrical ceramic-glass screen: fixed arc + hinged door arc, bands, posts, spring handle,
                             rope gaskets, hood-side bracket ring
    hearth_bowl              spun steel bowl with rolled lip, finial, cast-iron grate, ash bed
    firewood                 split/round logs with bark, alligator char cracks that glow, end grain rings, ember chunks
    flames                   emissive volume flame tongues (animated by frame, varied by seed)
    fire_lights              flickering point lights + ember up-light (the actual illumination)

Materials (created once, names prefixed M16_): hood paint with heat discolouration, soot and dust, burnt-off temper
colours on the bead; fire glass (thin wall, shadow-transparent, soot haze); bowl steel; cast iron; char/ember logs;
ash; embers; rope gasket; flame volume.
"""
import math
import random

import bmesh
import bpy
from mathutils import Vector, Matrix

TAU = 2.0 * math.pi

# ---------------------------------------------------------------------------------------------------------------
# defaults (metres). rim_z etc. are measured from IMG_4976 (hood rim ~ seated-head height, flue ~1/4 of rim dia).
DEFAULTS = dict(
    ceiling_z=3.40,      # underside of the oval cove the flue enters
    rim_z=1.22,          # bottom of the hood's rolled rim (photo: rim-to-ceiling ~2.2 x rim diameter)
    hood_d=1.00,         # rim outer diameter
    flue_d=0.24,         # flue outer diameter (photo: 0.235 x rim)
    flare_h=0.80,        # height of the trumpet flare above the rim (photo silhouette fit: 0.78 x rim)
    flare_p=1.6,         # flare exponent, r = rf + (R-rf)(1-t)^p (photo fit p = 1.5-1.75)
    sleeve_drop=0.16,    # slip-joint sleeve, distance below the ceiling
    sheet=0.003,         # spun-steel wall thickness
    bead_r=0.0065,       # rolled rim bead radius
    glass_d=0.60,        # glass cylinder outer diameter
    glass_h=0.40,        # glass height
    glass_t=0.005,       # glass thickness
    door_deg=110.0,      # opening door arc
    door_center_deg=-90.0,  # where the door faces (local -y = front)
    bowl_depth=0.13,
    n_logs=4,
    flame_strength=1.0,  # multiplier on flame emission
    light_watts=55.0,    # per flicker light (3 of them)
    segments=160,        # around the axis
)


# ---------------------------------------------------------------------------------------------------------------
# small helpers
def _coll(collection):
    return collection or bpy.context.scene.collection


def _obj(name, mesh, collection, parent=None):
    ob = bpy.data.objects.new(name, mesh)
    _coll(collection).objects.link(ob)
    if parent is not None:
        ob.parent = parent
    return ob


def _empty(name, location, rotation_z, collection, parent=None, size=0.3):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "PLAIN_AXES"
    e.empty_display_size = size
    e.location = location
    e.rotation_euler = (0.0, 0.0, rotation_z)
    _coll(collection).objects.link(e)
    if parent is not None:
        e.parent = parent
    return e


def _finish(bm, name, collection, parent, mats, smooth=True, location=(0, 0, 0)):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    ob = _obj(name, me, collection, parent)
    ob.location = location
    return ob


def lathe(bm, prof, seg, a0=0.0, a1=TAU, closed=True, mi=0, cap_ends=False):
    """Revolve a (r, z) polyline around z. closed=True: full turn. Returns the ring list."""
    rings = []
    n = seg if closed else seg + 1
    for i in range(n):
        a = a0 + (a1 - a0) * i / seg
        ca, sa = math.cos(a), math.sin(a)
        rings.append([bm.verts.new((r * ca, r * sa, z)) for r, z in prof])
    m = len(prof)
    for i in range(seg if closed else seg):
        A, B = rings[i], rings[(i + 1) % n] if closed else rings[i + 1]
        for j in range(m - 1):
            v = (A[j], B[j], B[j + 1], A[j + 1])
            if len({id(x) for x in v}) < 3:
                continue
            try:
                f = bm.faces.new(v)
                f.material_index = mi
            except ValueError:
                pass
    if cap_ends and not closed:
        for R in (rings[0], rings[-1]):
            try:
                f = bm.faces.new(R)
                f.material_index = mi
            except ValueError:
                pass
    return rings


def _tube(bm, pts, r, seg=10, mi=0, cap=True):
    """Sweep a circle along a polyline (parallel-transport frames)."""
    pts = [Vector(p) for p in pts]
    rings = []
    prev_n = None
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        if prev_n is None:
            a = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
            n = t.cross(a).normalized()
        else:
            n = (prev_n - t * prev_n.dot(t)).normalized()
        prev_n = n
        b = t.cross(n)
        rings.append([bm.verts.new(p + (n * math.cos(TAU * k / seg) + b * math.sin(TAU * k / seg)) * r)
                      for k in range(seg)])
    for i in range(len(rings) - 1):
        for k in range(seg):
            f = bm.faces.new((rings[i][k], rings[i][(k + 1) % seg], rings[i + 1][(k + 1) % seg], rings[i + 1][k]))
            f.material_index = mi
    if cap:
        for R in (rings[0][::-1], rings[-1]):
            f = bm.faces.new(R)
            f.material_index = mi
    return rings


# ---------------------------------------------------------------------------------------------------------------
# shader-node helper
class NT:
    def __init__(self, mat):
        self.t = mat.node_tree
        self.n = self.t.nodes
        self.l = self.t.links
        for nd in list(self.n):
            self.n.remove(nd)
        self.out = self.n.new("ShaderNodeOutputMaterial")
        self.out.target = "CYCLES"

    def node(self, typ, **props):
        nd = self.n.new(typ)
        for k, v in props.items():
            setattr(nd, k, v)
        return nd

    def link(self, a, b):
        self.l.new(a, b)

    def _in(self, sock, v):
        if hasattr(v, "is_output") or isinstance(v, bpy.types.NodeSocket):
            self.link(v, sock)
        else:
            sock.default_value = v

    def math(self, op, a, b=0.0, c=None, clamp=False):
        nd = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        self._in(nd.inputs[0], a)
        self._in(nd.inputs[1], b)
        if c is not None:
            self._in(nd.inputs[2], c)
        return nd.outputs[0]

    def add(self, a, b): return self.math("ADD", a, b)
    def sub(self, a, b): return self.math("SUBTRACT", a, b)
    def mul(self, a, b): return self.math("MULTIPLY", a, b)
    def div(self, a, b): return self.math("DIVIDE", a, b)
    def pow(self, a, b): return self.math("POWER", a, b)
    def clamp01(self, a): return self.math("ADD", a, 0.0, clamp=True)

    def smooth(self, x, lo, hi, to_lo=0.0, to_hi=1.0, kind="SMOOTHSTEP"):
        nd = self.node("ShaderNodeMapRange", interpolation_type=kind, clamp=True)
        self._in(nd.inputs[0], x)
        self._in(nd.inputs[1], lo)
        self._in(nd.inputs[2], hi)
        self._in(nd.inputs[3], to_lo)
        self._in(nd.inputs[4], to_hi)
        return nd.outputs[0]

    def vmath(self, op, a, b=None, scale=None):
        nd = self.node("ShaderNodeVectorMath", operation=op)
        self._in(nd.inputs[0], a)
        if b is not None:
            self._in(nd.inputs[1], b)
        if scale is not None:
            self._in(nd.inputs["Scale"], scale)
        return nd.outputs["Value"] if op in ("LENGTH", "DOT_PRODUCT", "DISTANCE") else nd.outputs["Vector"]

    def sep(self, v):
        nd = self.node("ShaderNodeSeparateXYZ")
        self._in(nd.inputs[0], v)
        return nd.outputs

    def comb(self, x, y, z):
        nd = self.node("ShaderNodeCombineXYZ")
        for i, v in enumerate((x, y, z)):
            self._in(nd.inputs[i], v)
        return nd.outputs[0]

    def mix(self, fac, a, b):
        nd = self.node("ShaderNodeMix", data_type="RGBA", clamp_factor=True)
        self._in(nd.inputs[0], fac)
        self._in(nd.inputs[6], a)
        self._in(nd.inputs[7], b)
        return nd.outputs[2]

    def mixf(self, fac, a, b):
        nd = self.node("ShaderNodeMix", data_type="FLOAT", clamp_factor=True)
        self._in(nd.inputs[0], fac)
        self._in(nd.inputs[2], a)
        self._in(nd.inputs[3], b)
        return nd.outputs[0]

    def noise(self, vec, scale=5.0, detail=2.0, rough=0.5, w=None, dim="3D", dist=0.0):
        nd = self.node("ShaderNodeTexNoise", noise_dimensions=dim if w is None else "4D")
        self._in(nd.inputs["Vector"], vec)
        if w is not None:
            self._in(nd.inputs["W"], w)
        self._in(nd.inputs["Scale"], scale)
        self._in(nd.inputs["Detail"], detail)
        self._in(nd.inputs["Roughness"], rough)
        self._in(nd.inputs["Distortion"], dist)
        return nd.outputs["Factor"], nd.outputs["Color"]

    def voronoi(self, vec, scale=5.0, feature="F1", rand=1.0, w=None):
        nd = self.node("ShaderNodeTexVoronoi", feature=feature, voronoi_dimensions="3D" if w is None else "4D")
        self._in(nd.inputs["Vector"], vec)
        if w is not None:
            self._in(nd.inputs["W"], w)
        self._in(nd.inputs["Scale"], scale)
        self._in(nd.inputs["Randomness"], rand)
        return nd.outputs

    def texco(self, which="Object"):
        if not hasattr(self, "_tc"):
            self._tc = self.node("ShaderNodeTexCoord")
        return self._tc.outputs[which]

    def geo(self, which="Normal"):
        if not hasattr(self, "_geo"):
            self._geo = self.node("ShaderNodeNewGeometry")
        return self._geo.outputs[which]

    def obj_info(self, which="Random"):
        if not hasattr(self, "_oi"):
            self._oi = self.node("ShaderNodeObjectInfo")
        return self._oi.outputs[which]

    def object_normal(self):
        nd = self.node("ShaderNodeVectorTransform", vector_type="NORMAL", convert_from="WORLD", convert_to="OBJECT")
        self._in(nd.inputs[0], self.geo("Normal"))
        return nd.outputs[0]

    def bump(self, h, strength=1.0, dist=1.0, normal=None):
        nd = self.node("ShaderNodeBump")
        self._in(nd.inputs["Height"], h)
        nd.inputs["Strength"].default_value = strength
        nd.inputs["Distance"].default_value = dist
        if normal is not None:
            self._in(nd.inputs["Normal"], normal)
        return nd.outputs[0]

    def bsdf(self, **kw):
        b = self.node("ShaderNodeBsdfPrincipled")
        for k, v in kw.items():
            self._in(b.inputs[k.replace("_", " ")], v)
        return b

    def value(self, name, v):
        nd = self.node("ShaderNodeValue", name=name, label=name)
        nd.outputs[0].default_value = v
        return nd.outputs[0]

    def rgb(self, c):
        nd = self.node("ShaderNodeRGB")
        nd.outputs[0].default_value = (*c, 1.0)
        return nd.outputs[0]

    def blackbody(self, k):
        nd = self.node("ShaderNodeBlackbody")
        self._in(nd.inputs[0], k)
        return nd.outputs[0]


def _mat(name):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m, None
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    return m, NT(m)


def _glow_color(nt, g):
    """Ember colour for glow level g (0..1): deep red -> orange -> yellow-orange. Hand-tuned so AgX keeps it
    orange (a 900-1300 K blackbody lands on pink after AgX's highlight desaturation)."""
    c = nt.mix(nt.smooth(g, 0.0, 0.55), nt.rgb((0.55, 0.035, 0.004)), nt.rgb((1.0, 0.20, 0.02)))
    return nt.mix(nt.smooth(g, 0.55, 1.0), c, nt.rgb((1.0, 0.42, 0.08)))


def _frame_value(nt, name, scale=1.0, offset=0.0):
    """A Value node driven by the scene frame: v = frame*scale + offset (simple expression, no Python)."""
    v = nt.node("ShaderNodeValue", name=name, label=name)
    fc = v.outputs[0].driver_add("default_value")
    fc.driver.type = "SCRIPTED"
    fc.driver.expression = f"frame*{scale:.6f}+{offset:.4f}"
    return v.outputs[0]


# ---------------------------------------------------------------------------------------------------------------
# materials
def mat_hood_paint(p=None):
    """Matte-satin high-temperature black silicone paint on spun steel.
    Object space of the hood: origin on the axis at the rim (z=0), so heat effects key off z and the normal.
      - spinning (lathe) rings under the paint: faint concentric bump + circumferential anisotropy
      - orange-peel paint texture
      - heat: inner flare and the rim go chalky grey-brown and flatter; patches on the rolled bead burnt down to
        steel with straw/bronze/blue temper film (thin-film interference)
      - smoke stain: a sooty, velvety lip on the outside just above the rim (heavier at the front, mottled)
      - dust: a faint grey bloom on the up-facing outer flare
      - soot: the inside of the hood/throat goes velvet black
    """
    m, nt = _mat("M16_hood_paint")
    if nt is None:
        return m
    oc = nt.texco("Object")
    x, y, z = nt.sep(oc)
    rad = nt.vmath("LENGTH", nt.comb(x, y, 0.0))
    nrm = nt.object_normal()
    nx, ny, nz = nt.sep(nrm)
    # inner vs outer skin, from position (robust to normal orientation): compare the radius with the outer
    # profile r(z) = rf + (R - rf)(1 - z/H)^p; the inner skin sits `sheet` closer to the axis
    p = dict(DEFAULTS, **(p or {}))
    R, rf, H = p["hood_d"] / 2.0, p["flue_d"] / 2.0, p["flare_h"]
    tz = nt.clamp01(nt.div(z, H))
    r_out = nt.add(rf, nt.mul(R - rf, nt.pow(nt.math("MAXIMUM", nt.sub(1.0, tz), 0.0), p["flare_p"])))
    inner = nt.smooth(nt.sub(r_out, rad), p["sheet"] * 0.25, p["sheet"] * 0.6)
    inner = nt.mul(inner, nt.smooth(z, -0.004, 0.004))      # the bead counts as outside
    outer = nt.math("SUBTRACT", 1.0, inner)
    # profile-length proxy for lathe rings: z mostly, radius near the rim
    s = nt.add(z, nt.mul(rad, 0.6))
    ln, _ = nt.noise(nt.comb(nt.mul(s, 80.0), 0.0, 0.0), scale=1.0, detail=1.0)
    rings = nt.math("SINE", nt.add(nt.mul(s, 2600.0), nt.mul(ln, 6.0)))          # ~2.4 mm pitch spinning marks
    peel, _ = nt.noise(oc, scale=420.0, detail=2.0, rough=0.5)
    peel2, _ = nt.noise(oc, scale=95.0, detail=1.0)
    height = nt.add(nt.mul(rings, 0.25), nt.add(nt.mul(peel, 0.9), nt.mul(peel2, 0.4)))

    mott, _ = nt.noise(oc, scale=7.0, detail=5.0, rough=0.62)
    mott2, _ = nt.noise(oc, scale=28.0, detail=3.0, rough=0.55)
    # heat: strongest at the rim, falls off over ~30 cm up the flare; inner side much more
    heat_z = nt.smooth(z, 0.34, -0.01)
    heat = nt.mul(heat_z, nt.add(nt.mul(inner, 0.9), 0.10))
    heat = nt.mul(heat, nt.smooth(nt.add(mott, nt.mul(mott2, 0.35)), 0.25, 0.75, 0.7, 1.05))
    heat = nt.clamp01(heat)
    # smoke lip on the outside (front = -y local, where smoke rolls out of the door)
    front = nt.smooth(y, 0.1, -0.45)
    lip = nt.mul(nt.mul(outer, nt.smooth(z, 0.10, 0.0)), nt.add(0.35, nt.mul(front, 0.65)))
    lip = nt.mul(lip, nt.smooth(mott2, 0.3, 0.7, 0.2, 0.7))
    # soot inside the throat
    soot = nt.mul(inner, nt.smooth(z, 0.0, 0.05))
    # dust on up-facing outer flare
    up = nt.smooth(nz, 0.35, 0.85)
    dn, _ = nt.noise(oc, scale=60.0, detail=4.0, rough=0.7)
    dust = nt.mul(nt.mul(up, outer), nt.smooth(dn, 0.45, 0.85, 0.0, 0.14))
    # burnt-off temper patches on the bead / lowest 1.5 cm of rim
    bead = nt.smooth(z, 0.006, 0.0)
    tp, _ = nt.noise(oc, scale=55.0, detail=4.0, rough=0.6)
    temper = nt.mul(nt.mul(bead, nt.smooth(tp, 0.66, 0.74)), 0.8)

    black = nt.rgb((0.011, 0.011, 0.012))
    hot = nt.rgb((0.060, 0.050, 0.043))        # cooked, chalky grey-brown
    sootc = nt.rgb((0.007, 0.0065, 0.006))
    dustc = nt.rgb((0.20, 0.19, 0.175))
    col = nt.mix(nt.mul(heat, 0.85), black, hot)
    col = nt.mix(nt.math("MAXIMUM", soot, lip), col, sootc)
    col = nt.mix(dust, col, dustc)
    col = nt.mix(temper, col, nt.rgb((0.22, 0.20, 0.18)))
    rough = nt.add(0.33, nt.add(nt.mul(heat, 0.32), nt.mul(nt.math("MAXIMUM", soot, lip), 0.45)))
    rough = nt.mixf(dust, rough, 0.9)
    rough = nt.mixf(temper, rough, 0.45)
    rough = nt.mixf(soot, rough, 1.0)
    metal = temper
    spec = nt.mixf(soot, nt.mixf(lip, 0.38, 0.12), 0.0)
    tang = nt.node("ShaderNodeTangent", direction_type="RADIAL", axis="Z")
    b = nt.bsdf(Base_Color=col, Roughness=rough, Metallic=metal, Specular_IOR_Level=spec,
                Anisotropic=nt.mixf(heat, 0.35, 0.1), Tangent=tang.outputs[0],
                Thin_Film_Thickness=nt.mul(temper, nt.smooth(tp, 0.66, 0.85, 150.0, 330.0)), Thin_Film_IOR=2.3,
                Sheen_Weight=nt.mul(lip, 0.4), Sheen_Roughness=0.6,
                Sheen_Tint=nt.rgb((0.25, 0.22, 0.2)))
    b.inputs["Normal"].default_value = (0, 0, 0)
    nt.link(nt.bump(height, strength=1.0, dist=0.00012), b.inputs["Normal"])
    nt.link(b.outputs[0], nt.out.inputs["Surface"])
    m.diffuse_color = (0.02, 0.02, 0.02, 1)
    return m


def mat_black_steel(name="M16_black_steel", heat=0.0):
    """Same paint without the hood's z-keyed effects: collar, sleeve, bands, posts, bowl.
    heat>0 adds a generic mottled cook (for the bowl and the lower bands)."""
    m, nt = _mat(name)
    if nt is None:
        return m
    oc = nt.texco("Object")
    peel, _ = nt.noise(oc, scale=420.0, detail=2.0)
    mott, _ = nt.noise(oc, scale=9.0, detail=5.0, rough=0.6)
    h = nt.mul(nt.smooth(mott, 0.4, 0.75), heat)
    col = nt.mix(h, nt.rgb((0.016, 0.016, 0.017)), nt.rgb((0.055, 0.047, 0.041)))
    b = nt.bsdf(Base_Color=col, Roughness=nt.add(0.42, nt.mul(h, 0.3)), Specular_IOR_Level=0.5)
    b.inputs["Normal"].default_value = (0, 0, 0)
    nt.link(nt.bump(peel, strength=1.0, dist=0.0001), b.inputs["Normal"])
    nt.link(b.outputs[0], nt.out.inputs["Surface"])
    m.diffuse_color = (0.02, 0.02, 0.02, 1)
    return m


def mat_fire_glass(glass_bottom_z=0.0, glass_h=0.40):
    """Ceramic fire glass, faint amber tint, thin-wall so it reads as 5 mm glass without a double refraction cost.
    Shadow rays pass (the library's glass_clear blocks the fire's light when caustics are off).
    A soot haze builds on the upper 30 % (smoky, streaky), and a faint white wood-ash bloom along the bottom."""
    m, nt = _mat("M16_fire_glass")
    if nt is None:
        return m
    oc = nt.texco("Object")
    x, y, z = nt.sep(oc)
    hz = nt.div(nt.sub(z, glass_bottom_z), glass_h)
    st, _ = nt.noise(nt.comb(nt.mul(x, 25.0), nt.mul(y, 25.0), nt.mul(z, 3.0)), scale=1.0, detail=4.0, rough=0.6)
    soot = nt.mul(nt.smooth(hz, 0.62, 1.0), nt.smooth(st, 0.3, 0.8, 0.25, 1.0))
    ash = nt.mul(nt.smooth(hz, 0.10, 0.0), nt.smooth(st, 0.45, 0.75, 0.0, 0.6))
    glass = nt.bsdf(Base_Color=nt.rgb((1.0, 0.985, 0.955)), Roughness=0.0, IOR=1.54, Transmission_Weight=1.0)
    glass.inputs["Thin Wall"].default_value = True
    sootb = nt.node("ShaderNodeBsdfTranslucent")
    sootb.inputs[0].default_value = (0.06, 0.05, 0.045, 1)
    trans = nt.node("ShaderNodeBsdfTransparent")
    mix_soot = nt.node("ShaderNodeMixShader")
    nt.link(nt.mul(soot, 0.55), mix_soot.inputs[0])
    nt.link(glass.outputs[0], mix_soot.inputs[1])
    nt.link(sootb.outputs[0], mix_soot.inputs[2])
    ashb = nt.node("ShaderNodeBsdfDiffuse")
    ashb.inputs[0].default_value = (0.7, 0.68, 0.64, 1)
    mix_ash = nt.node("ShaderNodeMixShader")
    nt.link(nt.mul(ash, 0.35), mix_ash.inputs[0])
    nt.link(mix_soot.outputs[0], mix_ash.inputs[1])
    nt.link(ashb.outputs[0], mix_ash.inputs[2])
    lp = nt.node("ShaderNodeLightPath")
    shadow = nt.node("ShaderNodeMixShader")
    # shadow rays see a soot-dimmed transparent surface
    trans.inputs[0].default_value = (0.92, 0.9, 0.86, 1)
    nt.link(lp.outputs["Is Shadow Ray"], shadow.inputs[0])
    nt.link(mix_ash.outputs[0], shadow.inputs[1])
    nt.link(trans.outputs[0], shadow.inputs[2])
    nt.link(shadow.outputs[0], nt.out.inputs["Surface"])
    m.diffuse_color = (0.9, 0.9, 0.9, 0.2)
    return m


def mat_cast_iron():
    """Grate: cast iron, burnt to a rusty red-brown grey with a sand-cast pebbled skin."""
    m, nt = _mat("M16_cast_iron")
    if nt is None:
        return m
    oc = nt.texco("Object")
    pb, _ = nt.noise(oc, scale=900.0, detail=2.0)
    rs, _ = nt.noise(oc, scale=40.0, detail=6.0, rough=0.65)
    col = nt.mix(nt.smooth(rs, 0.45, 0.75), nt.rgb((0.035, 0.032, 0.03)), nt.rgb((0.13, 0.065, 0.04)))
    b = nt.bsdf(Base_Color=col, Roughness=0.85, Metallic=0.15)
    b.inputs["Normal"].default_value = (0, 0, 0)
    nt.link(nt.bump(pb, strength=1.0, dist=0.0003), b.inputs["Normal"])
    nt.link(b.outputs[0], nt.out.inputs["Surface"])
    return m


def mat_rope():
    """Grey woven fibreglass rope gasket: twisted strands (diagonal ridges) + fuzz."""
    m, nt = _mat("M16_rope_gasket")
    if nt is None:
        return m
    oc = nt.texco("Object")
    x, y, z = nt.sep(oc)
    ang = nt.math("ARCTAN2", y, x)
    tw = nt.math("SINE", nt.add(nt.mul(ang, 520.0), nt.mul(z, 900.0)))
    fz, _ = nt.noise(oc, scale=1500.0, detail=2.0)
    b = nt.bsdf(Base_Color=nt.rgb((0.36, 0.35, 0.33)), Roughness=0.95, Sheen_Weight=0.6, Sheen_Roughness=0.5)
    b.inputs["Normal"].default_value = (0, 0, 0)
    nt.link(nt.bump(nt.add(nt.mul(tw, 0.6), nt.mul(fz, 0.4)), strength=1.0, dist=0.0008), b.inputs["Normal"])
    nt.link(b.outputs[0], nt.out.inputs["Surface"])
    return m


def mat_log(seed=0):
    """Firewood. Object space: the log axis is local X, cross-section in YZ, origin on the axis.
    Attributes (from the mesh): 'm16_end' (1 on end grain), 'm16_split' (1 on a split face),
    'm16_hot' (0..1, how close the vertex is to the ember bed / flames).
      - bark: furrowed oak-like ridges along X, lichen-grey/brown, mostly charred near hot spots
      - char: alligator-checked charcoal (Voronoi cell edges = cracks), silvery charcoal sheen on the blocks
      - embers: the crack network glows (blackbody 1000-1350 K) where hot; pulsing with the frame
      - end grain: growth rings, radial checks, sapwood/heartwood, charred rim
      - white ash skin on the hottest upper blocks
    """
    m, nt = _mat("M16_firewood")
    if nt is None:
        return m
    oc = nt.texco("Object")
    x, y, z = nt.sep(oc)
    rnd = nt.obj_info("Random")
    off = nt.comb(nt.mul(rnd, 37.0), nt.mul(rnd, 11.0), nt.mul(rnd, 5.0))
    p = nt.vmath("ADD", oc, off)
    attr = lambda n: nt.node("ShaderNodeAttribute", attribute_name=n, attribute_type="GEOMETRY").outputs["Factor"]
    endm, split, hot = attr("m16_end"), attr("m16_split"), attr("m16_hot")
    # cross-section radius & angle (for bark ridges and end rings)
    r = nt.vmath("LENGTH", nt.comb(0.0, y, z))
    ang = nt.math("ARCTAN2", z, y)
    # bark furrows: stretched noise along X
    bk, _ = nt.noise(nt.comb(nt.mul(x, 6.0), nt.mul(ang, 4.0), nt.mul(rnd, 9.0)), scale=3.0, detail=6.0, rough=0.6,
                     dist=0.6)
    bark_h = nt.smooth(bk, 0.35, 0.7)
    bark_col = nt.mix(bark_h, nt.rgb((0.035, 0.028, 0.022)), nt.rgb((0.15, 0.125, 0.10)))
    lich, _ = nt.noise(p, scale=30.0, detail=3.0)
    bark_col = nt.mix(nt.mul(nt.smooth(lich, 0.62, 0.72), 0.5), bark_col, nt.rgb((0.38, 0.40, 0.33)))
    # wood (split face / end): ring pattern from radius + wobble, rays
    wob, _ = nt.noise(p, scale=8.0, detail=3.0)
    rings = nt.math("FRACT", nt.add(nt.mul(r, 260.0), nt.mul(wob, 3.0)))
    ringl = nt.smooth(rings, 0.0, 0.25)
    wood_col = nt.mix(ringl, nt.rgb((0.30, 0.18, 0.09)), nt.rgb((0.55, 0.38, 0.22)))
    # split face grain runs along X
    gr, _ = nt.noise(nt.comb(nt.mul(x, 2.0), nt.mul(y, 90.0), nt.mul(z, 90.0)), scale=1.0, detail=4.0, dist=0.8)
    split_col = nt.mix(nt.smooth(gr, 0.3, 0.75), nt.rgb((0.36, 0.23, 0.12)), nt.rgb((0.58, 0.42, 0.26)))
    # char: alligator checks. scale cells ~ 12-18 mm, elongated across the grain
    _, wv = nt.noise(p, scale=14.0, detail=3.0)
    cp = nt.comb(nt.mul(x, 70.0), nt.mul(y, 105.0), nt.mul(z, 105.0))
    cp = nt.vmath("ADD", cp, nt.vmath("MULTIPLY", wv, (1.6, 1.6, 1.6)))
    cp = nt.vmath("ADD", cp, nt.comb(nt.mul(rnd, 50.0), 0.0, 0.0))
    vo = nt.voronoi(cp, scale=1.0, feature="DISTANCE_TO_EDGE", rand=1.0)
    crack = nt.smooth(vo["Distance"], 0.045, 0.0)
    charn, _ = nt.noise(p, scale=12.0, detail=4.0)
    char_amt = nt.clamp01(nt.add(nt.mul(hot, 1.5), nt.add(nt.mul(charn, 0.8), 0.40)))
    char_amt = nt.math("MAXIMUM", char_amt, nt.mul(endm, nt.smooth(r, 0.02, 0.045)))   # charred end rims
    char_col = nt.mix(nt.smooth(charn, 0.3, 0.8), nt.rgb((0.008, 0.0075, 0.007)), nt.rgb((0.032, 0.031, 0.030)))
    # base by region
    base = nt.mix(split, bark_col, split_col)
    base = nt.mix(endm, base, wood_col)
    col = nt.mix(char_amt, base, char_col)
    # ash skin on hot upper blocks (white-grey), not in the cracks
    _, _, onz = nt.sep(nt.object_normal())
    ashm = nt.mul(nt.mul(hot, nt.smooth(onz, 0.1, 0.8)), nt.smooth(charn, 0.45, 0.7))
    ashm = nt.mul(ashm, nt.math("SUBTRACT", 1.0, crack))
    col = nt.mix(nt.mul(ashm, 0.85), col, nt.rgb((0.42, 0.40, 0.38)))
    # ember glow in the cracks
    t = _frame_value(nt, "m16_log_time", 0.06, seed * 3.1)
    pulse, _ = nt.noise(p, scale=7.0, detail=2.0, w=t)
    patch, _ = nt.noise(p, scale=4.0, detail=2.0)
    glow = nt.mul(nt.mul(crack, nt.smooth(hot, 0.45, 1.0)), nt.smooth(pulse, 0.45, 0.8, 0.0, 1.0))
    glow = nt.mul(nt.mul(glow, char_amt), nt.smooth(patch, 0.42, 0.62))
    em = nt.mul(glow, 3.0)
    rough = nt.mixf(char_amt, nt.mixf(nt.math("MAXIMUM", endm, split), 0.85, 0.7), 0.55)
    b = nt.bsdf(Base_Color=col, Roughness=rough, Specular_IOR_Level=nt.mixf(char_amt, 0.4, 0.6),
                Emission_Color=_glow_color(nt, glow), Emission_Strength=em)
    # height: bark furrows, char blocks (domed cells, deep cracks), end-grain checks
    hb = nt.mul(bark_h, nt.math("SUBTRACT", 1.0, nt.math("MAXIMUM", endm, split)))
    hc = nt.mul(nt.mul(nt.math("SUBTRACT", 1.0, crack), nt.smooth(vo["Distance"], 0.0, 0.25)), char_amt)
    h = nt.add(nt.mul(hb, 1.0), nt.mul(hc, 0.8))
    b.inputs["Normal"].default_value = (0, 0, 0)
    nt.link(nt.bump(h, strength=1.0, dist=0.0025), b.inputs["Normal"])
    nt.link(b.outputs[0], nt.out.inputs["Surface"])
    return m


def mat_embers(seed=0):
    """Ember chunks / coal bed: glowing cores with grey ash crusts, flickering with the frame."""
    m, nt = _mat("M16_embers")
    if nt is None:
        return m
    oc = nt.texco("Object")
    rnd = nt.obj_info("Random")
    hotattr = nt.node("ShaderNodeAttribute", attribute_name="m16_hot", attribute_type="GEOMETRY").outputs["Factor"]
    t = _frame_value(nt, "m16_ember_time", 0.08, seed * 1.7)
    n1, _ = nt.noise(oc, scale=70.0, detail=3.0, w=t)
    n2, _ = nt.noise(oc, scale=220.0, detail=2.0)
    ashm = nt.smooth(n2, 0.40, 0.58)
    glow = nt.mul(nt.mul(nt.smooth(n1, 0.40, 0.75), hotattr), nt.math("SUBTRACT", 1.0, ashm))
    col = nt.mix(ashm, nt.rgb((0.012, 0.011, 0.010)), nt.rgb((0.30, 0.29, 0.28)))
    b = nt.bsdf(Base_Color=col, Roughness=0.95, Specular_IOR_Level=0.2, Emission_Color=_glow_color(nt, glow),
                Emission_Strength=nt.mul(glow, 2.2))
    b.inputs["Normal"].default_value = (0, 0, 0)
    nt.link(nt.bump(n2, strength=0.8, dist=0.002), b.inputs["Normal"])
    nt.link(b.outputs[0], nt.out.inputs["Surface"])
    return m


def mat_ash():
    """Ash bed: soft grey-white fluff, darker where cinders mix in, faint glow under the logs (attribute m16_hot)."""
    m, nt = _mat("M16_ash")
    if nt is None:
        return m
    oc = nt.texco("Object")
    n1, _ = nt.noise(oc, scale=35.0, detail=6.0, rough=0.65)
    n2, _ = nt.noise(oc, scale=400.0, detail=2.0)
    hotattr = nt.node("ShaderNodeAttribute", attribute_name="m16_hot", attribute_type="GEOMETRY").outputs["Factor"]
    t = _frame_value(nt, "m16_ash_time", 0.05, 0.0)
    fl, _ = nt.noise(oc, scale=25.0, detail=2.0, w=t)
    col = nt.mix(nt.smooth(n1, 0.35, 0.7), nt.rgb((0.10, 0.095, 0.09)), nt.rgb((0.46, 0.44, 0.42)))
    glow = nt.mul(nt.smooth(hotattr, 0.5, 1.0), nt.smooth(fl, 0.45, 0.7))
    b = nt.bsdf(Base_Color=col, Roughness=1.0, Sheen_Weight=0.5, Emission_Color=_glow_color(nt, glow),
                Emission_Strength=nt.mul(glow, 2.0))
    b.inputs["Normal"].default_value = (0, 0, 0)
    nt.link(nt.bump(nt.add(n1, nt.mul(n2, 0.3)), strength=0.6, dist=0.003), b.inputs["Normal"])
    nt.link(b.outputs[0], nt.out.inputs["Surface"])
    return m


def mat_flame(seed=0, strength=1.0):
    """Emissive flame volume for a box domain; Generated coords (0..1 over the box), z up the flame.
    A tapered envelope, warped by 4D noise that scrolls upward with the frame (licks, split tips, breakaways).
    Colour = blackbody from ~1250 K (deep orange tips) to ~2050 K (yellow-white core). Each object's Random
    offsets the noise, so every tongue differs; `seed` shifts them all."""
    m, nt = _mat("M16_flame")
    if nt is None:
        return m
    g = nt.texco("Generated")
    rnd = nt.obj_info("Random")
    t = _frame_value(nt, "m16_flame_time", 0.11, seed * 7.3)
    gx, gy, gz = nt.sep(g)
    scroll = nt.mul(t, 1.0)
    w = nt.add(nt.mul(t, 0.45), nt.mul(rnd, 40.0))
    # big warp
    q = nt.comb(nt.mul(gx, 1.6), nt.mul(gy, 1.6), nt.sub(nt.mul(gz, 1.0), scroll))
    _, wc = nt.noise(q, scale=2.2, detail=2.0, rough=0.5, w=w)
    wx, wy, wz = nt.sep(nt.vmath("SUBTRACT", wc, (0.5, 0.5, 0.5)))
    amp = nt.add(0.05, nt.mul(gz, 0.45))
    px = nt.add(gx, nt.mul(wx, amp))
    py = nt.add(gy, nt.mul(wy, amp))
    pz = nt.add(gz, nt.mul(wz, nt.mul(amp, 0.6)))
    rr = nt.mul(nt.vmath("LENGTH", nt.comb(nt.sub(px, 0.5), nt.sub(py, 0.5), 0.0)), 2.0)
    # width profile: round base, taper to a point
    width = nt.mul(nt.pow(nt.math("MAXIMUM", nt.sub(1.0, pz), 0.0), 1.05), nt.smooth(pz, 0.0, 0.10, 0.6, 1.0))
    width = nt.mul(width, 1.0)
    env = nt.sub(1.0, nt.div(rr, nt.math("MAXIMUM", width, 0.002)))
    # fine licks
    q2 = nt.comb(nt.mul(px, 6.5), nt.mul(py, 6.5), nt.sub(nt.mul(pz, 2.4), nt.mul(scroll, 1.8)))
    fn, _ = nt.noise(q2, scale=1.6, detail=4.0, rough=0.6, w=nt.add(w, 3.0))
    env = nt.add(env, nt.mul(nt.sub(fn, 0.5), nt.add(0.2, nt.mul(pz, 1.4))))
    # breakaway: punch holes high up
    holes = nt.smooth(fn, 0.42, 0.62)
    env = nt.sub(env, nt.mul(nt.smooth(pz, 0.55, 0.95), nt.sub(1.0, holes)))
    mask = nt.smooth(env, 0.0, 0.10)
    core = nt.smooth(env, 0.12, 0.6)
    # keep the box faces dark
    edge = nt.mul(nt.smooth(pz, 0.0, 0.04), nt.smooth(pz, 1.0, 0.85))
    mask = nt.mul(mask, edge)
    temp = nt.add(1650.0, nt.mul(nt.mul(core, nt.sub(1.0, nt.mul(pz, 0.7))), 1000.0))
    strength_v = nt.value("param:flame_strength", 13.0 * strength)
    em = nt.mul(nt.mul(mask, nt.add(0.6, nt.mul(core, 2.6))), strength_v)
    emi = nt.node("ShaderNodeEmission")
    fcol = nt.mix(nt.mul(nt.sub(1.0, core), 0.45), nt.blackbody(temp), nt.rgb((1.0, 0.30, 0.04)))
    nt.link(fcol, emi.inputs["Color"])
    nt.link(em, emi.inputs["Strength"])
    nt.link(emi.outputs[0], nt.out.inputs["Volume"])
    m.diffuse_color = (1.0, 0.5, 0.1, 1)
    return m


# ---------------------------------------------------------------------------------------------------------------
# geometry
def hood_profile(p):
    """(r, z) outer profile, from the ceiling down to the rim (z relative to the rim = 0)."""
    R, rf = p["hood_d"] / 2.0, p["flue_d"] / 2.0
    H, top = p["flare_h"], p["ceiling_z"] - p["rim_z"]
    pts = []
    # straight flue: from ceiling (a few cm into it) down to the flare start
    nf = 24
    for i in range(nf + 1):
        z = top + 0.03 - (top + 0.03 - H) * i / nf
        pts.append((rf, z))
    nfl = 110
    for i in range(1, nfl + 1):
        t = 1.0 - i / nfl                      # 1 at flare top, 0 at rim
        tt = t
        z = H * tt
        r = rf + (R - rf) * (1.0 - tt) ** p["flare_p"]
        pts.append((r, z))
    return pts


def _offset_profile(pts, d):
    """Offset a (r,z) polyline inward (toward the axis/under side) by d along its normal."""
    out = []
    n = len(pts)
    for i in range(n):
        a = Vector(pts[max(i - 1, 0)])
        b = Vector(pts[min(i + 1, n - 1)])
        t = (b - a).normalized()          # going down the profile
        nrm = Vector((t.y, -t.x))         # rotate -90: for downward/outward travel this points inward/down
        out.append(tuple(Vector(pts[i]) + nrm * d))
    return out


def flue_and_hood(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, parent=None, **params):
    """Spun thin-wall shell: flue + trumpet flare + rolled bead, closed at the ceiling. Origin at the rim centre.
    Also adds the telescopic slip-joint sleeve with three set screws and a seam bead along the flue."""
    p = dict(DEFAULTS, **params)
    seg = p["segments"]
    outer = hood_profile(p)
    inner = _offset_profile(outer, p["sheet"])
    # sanity: inner must be closer to axis on the flue
    if inner[0][0] > outer[0][0]:
        inner = _offset_profile(outer, -p["sheet"])
    # bead: semicircle from outer rim around (outward/down) to inner rim
    ro, ri = Vector(outer[-1]), Vector(inner[-1])
    tdir = (Vector(outer[-1]) - Vector(outer[-2])).normalized()
    c = (ro + ri) * 0.5 + tdir * (p["bead_r"] * 0.55)
    nvec = (ro - ri).normalized()
    bead = []
    for k in range(1, 18):
        a = math.pi * k / 18.0
        v = c + (nvec * math.cos(a) + tdir * math.sin(a)) * p["bead_r"]
        bead.append(tuple(v))
    prof = outer + bead + inner[::-1]
    bm = bmesh.new()
    rings = lathe(bm, prof, seg)
    # close the top (annulus inside the ceiling)
    for i in range(seg):
        a, b = rings[i], rings[(i + 1) % seg]
        try:
            bm.faces.new((a[-1], b[-1], b[0], a[0]))
        except ValueError:
            pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    hood = _finish(bm, "M16_flue_hood", collection, parent, [mat_hood_paint(p)], location=location)
    hood.rotation_euler.z = rotation_z

    # slip-joint sleeve (adjustable flue): ~0.45 m below the ceiling
    rf = p["flue_d"] / 2.0
    top = p["ceiling_z"] - p["rim_z"]
    zs = top - p["sleeve_drop"] - 0.118
    sl = [(rf + 0.0005, zs - 0.0), (rf + 0.0042, zs + 0.004), (rf + 0.0045, zs + 0.010), (rf + 0.0045, zs + 0.11),
          (rf + 0.0040, zs + 0.116), (rf + 0.0005, zs + 0.118)]
    bm = bmesh.new()
    rings = lathe(bm, sl, seg)
    # three hex-socket set screws
    for k in range(3):
        a = TAU * k / 3.0 + 0.4
        d = Vector((math.cos(a), math.sin(a), 0.0))
        cpos = d * (rf + 0.0045) + Vector((0, 0, zs + 0.06))
        _tube(bm, [cpos - d * 0.001, cpos + d * 0.0025], 0.0042, seg=16, mi=0)
    sleeve = _finish(bm, "M16_flue_sleeve", collection, hood, [mat_black_steel()])
    # longitudinal seam bead (rolled-sheet weld) on the flue, at the back
    bm = bmesh.new()
    a = math.pi / 2.0 + 0.2
    d = Vector((math.cos(a), math.sin(a), 0))
    zt = top - 0.02
    zb = p["flare_h"] + 0.02
    _tube(bm, [d * (rf - 0.0003) + Vector((0, 0, zb)), d * (rf - 0.0003) + Vector((0, 0, zt))], 0.0011, seg=8)
    seam = _finish(bm, "M16_flue_seam", collection, hood, [mat_hood_paint(p)])
    return hood


def ceiling_collar(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, parent=None, **params):
    """Escutcheon plate where the flue enters the ceiling: 10 mm thick disc with an eased edge, standing 4 mm off
    the ceiling on a hidden ring (shadow gap)."""
    p = dict(DEFAULTS, **params)
    rf = p["flue_d"] / 2.0
    R = rf + 0.12
    zc = 0.0
    prof = [(rf + 0.002, zc - 0.004), (R - 0.004, zc - 0.004), (R - 0.0005, zc - 0.0055), (R, zc - 0.008),
            (R, zc - 0.011), (R - 0.0012, zc - 0.0133), (R - 0.004, zc - 0.014), (rf + 0.004, zc - 0.014),
            (rf + 0.0015, zc - 0.0125), (rf + 0.0012, zc - 0.006)]
    bm = bmesh.new()
    rings = lathe(bm, prof + [prof[0]], p["segments"])
    ob = _finish(bm, "M16_ceiling_collar", collection, parent, [mat_black_steel()], location=location)
    return ob


def _hood_inner_r(p, z):
    """Inner radius of the hood at height z above the rim."""
    R, rf = p["hood_d"] / 2.0, p["flue_d"] / 2.0
    # invert z = H*tt, r = rf + (R-rf)*(1-tt)^p
    tt = min(max(z / p["flare_h"], 0.0), 1.0)
    r = rf + (R - rf) * (1.0 - tt) ** p["flare_p"]
    return r - p["sheet"] * 1.6


def glass_screen(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, parent=None, **params):
    """Glass cylinder with frame. Origin = rim centre (same as the hood), z up.
    Fixed glass arc + door arc (3 mm gaps), top and bottom flat bands, 4 round posts from the bowl lip up into a
    bracket ring inside the hood, door stiles + a coil-spring cool-touch handle, rope gaskets top & bottom."""
    p = dict(DEFAULTS, **params)
    seg = p["segments"]
    rg = p["glass_d"] / 2.0
    t = p["glass_t"]
    gt = -0.012                      # glass top, just inside the hood rim
    gb = gt - p["glass_h"]
    glass_m = mat_fire_glass(gb, p["glass_h"])
    steel = mat_black_steel("M16_black_steel_hot", heat=0.6)
    rope = mat_rope()
    dc = math.radians(p["door_center_deg"])
    dh = math.radians(p["door_deg"]) / 2.0
    gap = 0.003 / rg
    root = _empty("M16_glass_screen", location, rotation_z, collection, parent, size=0.1)

    def arc(bm, r0, r1, z0, z1, a0, a1, mi=0, nseg=None):
        nseg = nseg or max(8, int(seg * (a1 - a0) / TAU))
        prof = [(r0, z0), (r1, z0), (r1, z1), (r0, z1), (r0, z0)]
        lathe(bm, prof, nseg, a0, a1, closed=False, mi=mi, cap_ends=True)

    # glass: fixed + door
    bm = bmesh.new()
    arc(bm, rg - t, rg, gb + 0.004, gt - 0.004, dc + dh + gap, dc + TAU - dh - gap)
    _finish(bm, "M16_glass_fixed", collection, root, [glass_m])
    bm = bmesh.new()
    arc(bm, rg - t, rg, gb + 0.004, gt - 0.004, dc - dh + gap, dc + dh - gap)
    door = _finish(bm, "M16_glass_door", collection, root, [glass_m])

    # bands (outside the glass), split at the door
    bm = bmesh.new()
    for z0, z1 in ((gb - 0.002, gb + 0.026), (gt - 0.026, gt + 0.002)):
        arc(bm, rg + 0.0005, rg + 0.0045, z0, z1, dc + dh + gap, dc + TAU - dh - gap)
        arc(bm, rg + 0.0005, rg + 0.0045, z0, z1, dc - dh + gap, dc + dh - gap)
    # inner retaining lips
    for z0, z1 in ((gb - 0.002, gb + 0.012), (gt - 0.012, gt + 0.002)):
        arc(bm, rg - t - 0.004, rg - t - 0.0005, z0, z1, 0.0, TAU - 1e-4, nseg=seg)
    # door stiles (flat bars at the door edges)
    for a in (dc - dh + gap, dc + dh - gap):
        d = Vector((math.cos(a), math.sin(a), 0))
        tg = Vector((-math.sin(a), math.cos(a), 0))
        c0 = d * (rg + 0.003)
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(c0 + Vector((0, 0, (gb + gt) / 2)))
                              @ Matrix.Rotation(a, 4, "Z") @ Matrix.Diagonal((0.006, 0.016, p["glass_h"] - 0.004, 1)))
    # posts: 4 round bars from the bowl lip up into the hood
    zpost_top = 0.09
    for k in range(4):
        a = dc + math.radians(45 + 90 * k)
        d = Vector((math.cos(a), math.sin(a), 0))
        c = d * (rg + 0.012)
        _tube(bm, [c + Vector((0, 0, gb - 0.012)), c + Vector((0, 0, zpost_top))], 0.0055, seg=16)
        # small welded tabs to the bands
        for z in (gb + 0.012, gt - 0.012):
            bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(d * (rg + 0.008) + Vector((0, 0, z)))
                                  @ Matrix.Rotation(a, 4, "Z") @ Matrix.Diagonal((0.010, 0.006, 0.018, 1)))
    # bracket ring inside the hood (flat annulus the posts hang from)
    r0, r1 = rg + 0.002, rg + 0.026        # narrow flat ring the posts hang from
    prof = [(r0, zpost_top), (r1, zpost_top), (r1, zpost_top + 0.005), (r0, zpost_top + 0.005), (r0, zpost_top)]
    lathe(bm, prof, seg)
    ri = _hood_inner_r(p, zpost_top + 0.0025)
    for k in range(6):                # flat-bar spokes from the ring out to the hood wall, welded on
        a = TAU * k / 6.0 + 0.3
        d = Vector((math.cos(a), math.sin(a), 0))
        Ls = ri - r1 + 0.004
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(d * (r1 + Ls / 2 - 0.002) + Vector((0, 0, zpost_top + 0.0025)))
                              @ Matrix.Rotation(a, 4, "Z") @ Matrix.Diagonal((Ls, 0.005, 0.025, 1)))
    _finish(bm, "M16_screen_frame", collection, root, [steel], smooth=False)

    # rope gaskets (glass seats)
    bm = bmesh.new()
    for z in (gb + 0.0015, gt - 0.0015):
        pts = [Vector((math.cos(TAU * i / seg) * (rg - t / 2), math.sin(TAU * i / seg) * (rg - t / 2), z))
               for i in range(seg + 1)]
        _tube(bm, pts, 0.0038, seg=10, cap=False)
    gasket = _finish(bm, "M16_rope_gaskets", collection, root, [rope])

    # coil-spring handle on the door: rod + helical wire + two standoffs
    bm = bmesh.new()
    a = dc + dh * 0.55
    d = Vector((math.cos(a), math.sin(a), 0))
    tg = Vector((-math.sin(a), math.cos(a), 0))
    zc = (gb + gt) / 2
    base = d * (rg + 0.004)
    off = d * 0.032
    L = 0.085
    p0, p1 = base + off + Vector((0, 0, zc - L / 2)), base + off + Vector((0, 0, zc + L / 2))
    _tube(bm, [base + Vector((0, 0, zc - L / 2 + 0.006)), p0 + Vector((0, 0, 0.006))], 0.003, seg=10)
    _tube(bm, [base + Vector((0, 0, zc + L / 2 - 0.006)), p1 - Vector((0, 0, 0.006))], 0.003, seg=10)
    _tube(bm, [p0 - Vector((0, 0, 0.006)), p1 + Vector((0, 0, 0.006))], 0.0035, seg=12)
    turns, coil_r, wire = 26, 0.0068, 0.0012
    hel = []
    for i in range(turns * 14 + 1):
        u = i / (turns * 14)
        ang = TAU * turns * u
        hel.append(p0 + (d * math.cos(ang) + tg * math.sin(ang)) * coil_r + Vector((0, 0, L * u)))
    _tube(bm, hel, wire, seg=6)
    _finish(bm, "M16_door_handle", collection, root, [mat_black_steel("M16_handle_steel")])
    # hinge knuckles at the other door edge
    bm = bmesh.new()
    a = dc - dh + gap
    d = Vector((math.cos(a), math.sin(a), 0))
    for z in (gb + 0.06, gt - 0.06):
        c = d * (rg + 0.010)
        _tube(bm, [c + Vector((0, 0, z - 0.02)), c + Vector((0, 0, z + 0.02))], 0.0055, seg=14)
    _finish(bm, "M16_hinges", collection, root, [steel])
    return root


def hearth_bowl(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, parent=None, **params):
    """Spun-steel bowl under the glass: flat seat ring + rolled outer lip, a shallow curved belly with a small
    finial at the bottom; inside, an ash bed and a cast-iron log grate. Origin = rim centre."""
    p = dict(DEFAULTS, **params)
    seg = p["segments"]
    rg = p["glass_d"] / 2.0
    gt = -0.012
    gb = gt - p["glass_h"]
    D = p["bowl_depth"]
    Ro = rg + 0.055
    root = _empty("M16_hearth", location, rotation_z, collection, parent, size=0.1)
    # profile: outer surface from the lip down to the bottom centre, then inner back up
    outer = [(Ro - 0.006, gb - 0.002), (Ro, gb - 0.006), (Ro + 0.002, gb - 0.012), (Ro, gb - 0.018),
             (Ro - 0.006, gb - 0.021)]
    for i in range(1, 26):
        u = i / 25.0
        r = (Ro - 0.008) * math.cos(u * math.pi / 2) ** 0.85
        z = gb - 0.022 - (D - 0.022) * math.sin(u * math.pi / 2) ** 1.3
        outer.append((max(r, 0.0), z))
    inner = [(0.0, gb - D + 0.004)]
    for i in range(24, 0, -1):
        u = i / 25.0
        r = (Ro - 0.014) * math.cos(u * math.pi / 2) ** 0.85
        z = gb - 0.022 - (D - 0.026) * math.sin(u * math.pi / 2) ** 1.3 + 0.002
        inner.append((max(r, 0.0), z))
    inner += [(rg - 0.012, gb - 0.016), (rg - 0.010, gb - 0.004), (Ro - 0.008, gb - 0.002)]
    prof = outer + inner
    bm = bmesh.new()
    lathe(bm, prof, seg)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bowl = _finish(bm, "M16_bowl", collection, root, [mat_black_steel("M16_black_steel_hot", heat=0.6)])
    # finial
    zf = gb - D
    fp = [(0.0, zf + 0.002), (0.022, zf + 0.0), (0.019, zf - 0.006), (0.010, zf - 0.016), (0.014, zf - 0.030),
          (0.010, zf - 0.040), (0.0, zf - 0.042)]
    bm = bmesh.new()
    lathe(bm, fp, 48)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    _finish(bm, "M16_finial", collection, root, [mat_black_steel()])

    # ash bed: displaced disc that fills the belly
    za = gb - 0.055
    ra = _bowl_inner_r(Ro, gb, D, za) - 0.002
    rng = random.Random(seed * 31 + 5)
    bm = bmesh.new()
    nr, na = 22, 96
    centre = bm.verts.new((0, 0, za + 0.012))
    rings = []
    for i in range(1, nr + 1):
        rr = ra * i / nr
        ring = []
        for j in range(na):
            a = TAU * j / na
            zz = za + 0.012 * (1 - (i / nr) ** 2) + 0.004 * math.sin(3 * a + seed) * (i / nr)
            ring.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), zz)))
        rings.append(ring)
    for j in range(na):
        bm.faces.new((centre, rings[0][j], rings[0][(j + 1) % na]))
    for i in range(nr - 1):
        for j in range(na):
            bm.faces.new((rings[i][j], rings[i + 1][j], rings[i + 1][(j + 1) % na], rings[i][(j + 1) % na]))
    # lumpy ash + 'hot' attribute (centre)
    lay = bm.verts.layers.float.new("m16_hot")
    for v in bm.verts:
        rr = v.co.xy.length
        v.co.z += 0.006 * (math.sin(v.co.x * 61 + seed) * math.cos(v.co.y * 47) + 0.5 * math.sin(v.co.x * 160 + v.co.y * 131))
        v[lay] = max(0.0, 1.0 - rr / (ra * 0.75))
    _finish(bm, "M16_ash_bed", collection, root, [mat_ash()])
    _copy_vert_float_to_attr(bpy.data.objects["M16_ash_bed"] if "M16_ash_bed" in bpy.data.objects else None)

    # grate: two side rails + cross bars + four short legs down into the ash
    bm = bmesh.new()
    zg = gb - 0.018
    W, Lg = 0.16, 0.36
    for sy in (-W / 2, W / 2):
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, sy, zg)) @ Matrix.Diagonal((Lg, 0.014, 0.018, 1)))
        for sx in (-Lg / 2 + 0.03, Lg / 2 - 0.03):
            _tube(bm, [Vector((sx, sy, zg)), Vector((sx, sy, za - 0.01))], 0.006, seg=8)
    for i in range(7):
        x = -Lg / 2 + 0.03 + (Lg - 0.06) * i / 6
        # cross bars with a cast up-curve at the ends (log stops)
        pts = [Vector((x, -W / 2 - 0.016, zg + 0.016)), Vector((x, -W / 2 + 0.005, zg + 0.005)),
               Vector((x, 0, zg + 0.004)), Vector((x, W / 2 - 0.005, zg + 0.005)), Vector((x, W / 2 + 0.016, zg + 0.016))]
        _tube(bm, pts, 0.0065, seg=8)
    grate = _finish(bm, "M16_grate", collection, root, [mat_cast_iron()])
    grate.rotation_euler.z = math.radians(12)
    return root


def _bowl_inner_r(Ro, gb, D, z):
    """Approximate inner radius of the bowl belly at height z."""
    best = 0.0
    for i in range(0, 200):
        u = i / 199.0
        r = (Ro - 0.014) * math.cos(u * math.pi / 2) ** 0.85
        zz = gb - 0.022 - (D - 0.026) * math.sin(u * math.pi / 2) ** 1.3 + 0.002
        if zz <= z:
            return r
        best = r
    return best


def _copy_vert_float_to_attr(ob):
    """bmesh float layers already become mesh attributes; nothing to do (kept for clarity)."""
    return ob


def _log_mesh(bm, length, radius, rng, split=False, lay_end=None, lay_split=None, nseg=40, nlen=36):
    """A log along X centred at 0: irregular cross-section (bark ridges, ovality), slight bow, knots,
    flat-ish ends with a sawn bevel; optional split face (a flattened sector)."""
    ov = 1.0 + rng.uniform(-0.12, 0.12)
    bow = rng.uniform(-0.012, 0.012)
    phase = [rng.uniform(0, TAU) for _ in range(6)]
    split_a = rng.uniform(0, TAU)
    knots = [(rng.uniform(-0.4, 0.4) * length, rng.uniform(0, TAU)) for _ in range(rng.randint(1, 3))]
    rings = []
    xs = [-length / 2 + length * i / nlen for i in range(nlen + 1)]
    for x in xs:
        u = x / length
        ring = []
        for j in range(nseg):
            a = TAU * j / nseg
            r = radius * (1.0 + 0.03 * math.sin(2 * a + phase[0]) + 0.025 * math.sin(3 * a + phase[1])
                          + 0.015 * math.sin(5 * a + phase[2] + 6 * u) + 0.012 * math.sin(11 * a + phase[3]))
            r *= 1.0 - 0.04 * u + 0.03 * math.sin(u * 4 + phase[4])
            for kx, ka in knots:
                d = math.hypot((x - kx) / (radius * 0.9), (((a - ka + math.pi) % TAU) - math.pi) / 0.45)
                if d < 1.0:
                    r += radius * 0.12 * (1 - d) ** 2
            y, z = r * math.cos(a) * ov, r * math.sin(a)
            if split:
                # flatten a sector: project onto the split plane
                n = Vector((math.cos(split_a), math.sin(split_a)))
                q = Vector((y, z))
                lim = radius * 0.35
                dd = q.dot(n)
                if dd > lim:
                    q -= n * (dd - lim)
                y, z = q.x, q.y
            z += bow * (1 - (2 * u) ** 2)
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)
    faces = []
    for i in range(nlen):
        for j in range(nseg):
            f = bm.faces.new((rings[i][j], rings[i][(j + 1) % nseg], rings[i + 1][(j + 1) % nseg], rings[i + 1][j]))
            faces.append(f)
    caps = []
    for R, flip in ((rings[0], True), (rings[-1], False)):
        # inset cap: a chamfer ring then a center fan (sawn end with eased arris)
        c = Vector((0, 0, 0))
        for v in R:
            c += v.co
        c /= len(R)
        ins = []
        for v in R:
            q = c + (v.co - c) * 0.94
            q.x += (0.004 if flip else -0.004)
            ins.append(bm.verts.new(q))
        cv = bm.verts.new(c + Vector((0.006 if flip else -0.006, 0, 0)) * 0.3)
        for j in range(nseg):
            k = (j + 1) % nseg
            quad = (R[j], R[k], ins[k], ins[j]) if not flip else (R[k], R[j], ins[j], ins[k])
            caps.append(bm.faces.new(quad))
            tri = (ins[j], ins[k], cv) if not flip else (ins[k], ins[j], cv)
            caps.append(bm.faces.new(tri))
    return faces, caps, split_a


def firewood(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, parent=None, n_logs=4, **params):
    """Logs on the grate (two parallel bottom logs + crossing top logs), plus ~160 ember chunks in the bed.
    Each log carries 'm16_end', 'm16_split' and 'm16_hot' attributes for the char/ember shader."""
    p = dict(DEFAULTS, **params)
    rng = random.Random(seed * 101 + 7)
    rg = p["glass_d"] / 2.0
    gb = -0.012 - p["glass_h"]
    zg = gb - 0.018 + 0.0095 + 0.004
    root = _empty("M16_firewood", location, rotation_z, collection, parent, size=0.1)
    logm = mat_log(seed)
    lay = [
        # (x, y, z offset above grate, rot_z, length, radius, split)
        (0.0, -0.052, 0.0, math.radians(12 + rng.uniform(-4, 4)), 0.36, 0.043, False),
        (0.0, 0.058, 0.0, math.radians(12 + rng.uniform(-4, 4)), 0.35, 0.038, True),
        (0.03, 0.0, 0.070, math.radians(70 + rng.uniform(-8, 8)), 0.30, 0.036, True),
        (-0.06, -0.01, 0.060, math.radians(-38 + rng.uniform(-8, 8)), 0.28, 0.030, False),
        (0.08, 0.02, 0.035, math.radians(-60), 0.20, 0.022, True),
    ][:max(1, n_logs)]
    logs = []
    for i, (x, y, dz, rz, L, r, sp) in enumerate(lay):
        bm = bmesh.new()
        L = min(L, 2 * (rg - 0.025))
        le = bm.faces.layers.float.new("m16_end")
        ls = bm.faces.layers.float.new("m16_split")
        lh = bm.verts.layers.float.new("m16_hot")
        faces, caps, _ = _log_mesh(bm, L, r, rng, split=sp)
        for f in caps:
            f[le] = 1.0
        for f in faces:
            # split face = flattened sector: its normal sits close to the split direction & is planar
            f[ls] = 0.0
        # tilt for the crossing logs resting on the bottom pair
        tilt = Matrix.Rotation(rng.uniform(-0.05, 0.05) + (0.0 if dz == 0 else rng.uniform(-0.12, 0.12)), 4, "Y")
        roll = Matrix.Rotation(rng.uniform(0, TAU), 4, "X")
        M = Matrix.Translation((x, y, zg + r + dz)) @ Matrix.Rotation(rz, 4, "Z") @ tilt @ roll
        bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
        # hot: low on the log and near the bed centre; top logs hot underneath
        for v in bm.verts:
            w = v.co
            low = max(0.0, 1.0 - (w.z - (zg)) / 0.11)
            cen = max(0.0, 1.0 - w.xy.length / 0.24)
            v[lh] = min(1.0, 0.75 * low + 0.45 * cen)
        # mark split faces: flat region detection by normal clustering
        bm.normal_update()
        for f in faces:
            pass
        # back to local (object at the log centre for good object-space texturing)
        Minv = M.inverted()
        bmesh.ops.transform(bm, matrix=Minv, verts=bm.verts)
        # flat-sector faces: nearly constant normal across neighbours -> split
        for f in faces:
            nb = [g for e in f.edges for g in e.link_faces if g is not f]
            if nb and all(f.normal.dot(g.normal) > 0.9995 for g in nb) and abs(f.normal.x) < 0.3:
                f[ls] = 1.0
        ob = _finish(bm, f"M16_log_{i}", collection, root, [logm])
        ob.matrix_parent_inverse = Matrix.Identity(4)
        ob.matrix_basis = M
        _face_attr_to_point(ob)
        logs.append(ob)

    # ember chunks in the bed, around/under the logs
    bm = bmesh.new()
    lh = bm.verts.layers.float.new("m16_hot")
    za = gb - 0.055 + 0.012
    for k in range(170):
        rr = 0.21 * math.sqrt(rng.random())
        a = rng.uniform(0, TAU)
        cx, cy = rr * math.cos(a), rr * math.sin(a)
        s = rng.uniform(0.007, 0.02)
        res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=s)
        vs = res["verts"]
        sx, sy, sz = rng.uniform(0.7, 1.4), rng.uniform(0.7, 1.4), rng.uniform(0.45, 0.8)
        rot = Matrix.Rotation(rng.uniform(0, TAU), 4, "Z") @ Matrix.Rotation(rng.uniform(-0.4, 0.4), 4, "X")
        zz = za + 0.010 * (1 - (rr / 0.24) ** 2) + s * sz * 0.4 + rng.uniform(0, 0.012) * (rr < 0.12)
        for v in vs:
            v.co = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
            v.co += Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * s * 0.18
            v.co = rot @ v.co + Vector((cx, cy, zz))
            v[lh] = max(0.15, 1.0 - rr / 0.23) * rng.uniform(0.6, 1.0)
    _finish(bm, "M16_embers", collection, root, [mat_embers(seed)], smooth=True)
    return root


def _face_attr_to_point(ob):
    """Face float attributes -> keep on faces (Attribute node reads face domain fine). Hot is a point attribute."""
    return ob


def flames(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, parent=None, strength=1.0, **params):
    """Emissive volume tongues over the firebed. Each is a box domain (Generated coords drive the shape), sized
    and placed over the hot logs with seed variation. Visible to camera / glossy / transmission, not to diffuse
    (the fire_lights do the illumination: much less noise)."""
    p = dict(DEFAULTS, **params)
    rng = random.Random(seed * 977 + 13)
    gb = -0.012 - p["glass_h"]
    zb = gb - 0.018 + 0.03
    root = _empty("M16_flames", location, rotation_z, collection, parent, size=0.1)
    fm = mat_flame(seed, strength * p.get("flame_strength", 1.0))
    spots = [(0.0, 0.0, 1.0), (-0.09, 0.02, 0.8), (0.10, -0.02, 0.85), (0.03, 0.06, 0.6), (-0.04, -0.06, 0.65),
             (0.15, 0.04, 0.45), (-0.14, -0.04, 0.5)]
    for i, (x, y, s) in enumerate(spots):
        s *= rng.uniform(0.8, 1.15)
        w, h = 0.11 * (0.7 + 0.5 * s), 0.28 * s + 0.06
        x += rng.uniform(-0.02, 0.02)
        y += rng.uniform(-0.02, 0.02)
        h = min(h, p["glass_h"] - 0.04)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, 0, h / 2)) @ Matrix.Diagonal((w, w, h, 1)))
        ob = _finish(bm, f"M16_flame_{i}", collection, root, [fm], smooth=False, location=(x, y, zb + 0.02 * (1 - s)))
        ob.rotation_euler.z = rng.uniform(0, TAU)
        ob.visible_diffuse = False
        ob.visible_shadow = False
        ob.visible_volume_scatter = False
    return root


def fire_lights(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, parent=None, watts=55.0, **params):
    """Three small warm point lights in the flame zone, each flickering (frame-driven sum of sines, no Python
    drivers needed), + a dim ember up-light under the logs. Colour from blackbody 1750-1900 K."""
    p = dict(DEFAULTS, **params)
    rng = random.Random(seed * 53 + 1)
    gb = -0.012 - p["glass_h"]
    root = _empty("M16_fire_lights", location, rotation_z, collection, parent, size=0.1)
    from_k = lambda k: _kelvin(k)
    for i, (x, y, z, kk) in enumerate([(0.0, 0.0, gb + 0.12, 1850), (-0.08, 0.03, gb + 0.09, 1750),
                                       (0.09, -0.03, gb + 0.10, 1800)]):
        ld = bpy.data.lights.new(f"M16_firelight_{i}", "POINT")
        ld.shadow_soft_size = 0.05
        ld.color = from_k(kk)
        ld.energy = watts
        fc = ld.driver_add("energy")
        s = rng.uniform(0, 100)
        fc.driver.type = "SCRIPTED"
        fc.driver.expression = (f"{watts:.2f}*(1+0.14*sin(frame*0.83+{s:.2f})+0.09*sin(frame*2.11+{s*1.7:.2f})"
                                f"+0.05*sin(frame*4.7+{s*0.3:.2f}))")
        ob = bpy.data.objects.new(f"M16_firelight_{i}", ld)
        _coll(collection).objects.link(ob)
        ob.parent = root
        ob.location = (x, y, z)
        ob.visible_camera = False
        ob.visible_glossy = False
        ob.visible_transmission = False
    ld = bpy.data.lights.new("M16_ember_uplight", "AREA")
    ld.shape = "DISK"
    ld.size = 0.32
    ld.energy = watts * 0.35
    ld.color = from_k(1300)
    ob = bpy.data.objects.new("M16_ember_uplight", ld)
    _coll(collection).objects.link(ob)
    ob.parent = root
    ob.location = (0, 0, gb - 0.03)
    ob.rotation_euler = (0, 0, 0)          # area lights emit along -Z: flip to face up
    ob.rotation_euler.x = math.pi
    ob.visible_camera = False
    ob.visible_glossy = False
    ob.visible_transmission = False
    return root


def _kelvin(k):
    """Approximate blackbody RGB (linear), normalised to max 1."""
    t = k / 100.0
    if t <= 66:
        r = 255
        g = 99.4708025861 * math.log(t) - 161.1195681661
        b = 0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307
    else:
        r = 329.698727446 * (t - 60) ** -0.1332047592
        g = 288.1221695283 * (t - 60) ** -0.0755148492
        b = 255
    c = [max(0.0, min(255.0, x)) / 255.0 for x in (r, g, b)]
    c = [x ** 2.2 for x in c]
    m = max(c)
    return tuple(x / m for x in c)


# ---------------------------------------------------------------------------------------------------------------
def build_hanging_fireplace(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0, lit=True, **params):
    """The whole suspended fireplace. location = floor point under the axis (z of the floor); heights are absolute
    above that floor. Returns the root Empty ('M16_hanging_fireplace'). Children are parented with identity
    inverses, so moving/rotating the root moves everything.
    params: any key of DEFAULTS (ceiling_z, rim_z, hood_d, flue_d, flare_h, flare_p, glass_d, glass_h, door_deg,
    door_center_deg, bowl_depth, n_logs, flame_strength, light_watts, segments)."""
    p = dict(DEFAULTS, **params)
    coll = collection
    root = _empty("M16_hanging_fireplace", location, rotation_z, coll, size=0.5)
    rimz = p["rim_z"]
    hood = flue_and_hood((0, 0, rimz), 0.0, coll, seed, parent=root, **p)
    ceiling_collar((0, 0, p["ceiling_z"]), 0.0, coll, seed, parent=root, **p)
    glass_screen((0, 0, rimz), 0.0, coll, seed, parent=root, **p)
    hearth_bowl((0, 0, rimz), 0.0, coll, seed, parent=root, **p)
    firewood((0, 0, rimz), 0.0, coll, seed, parent=root, n_logs=p["n_logs"],
             **{k: v for k, v in p.items() if k != "n_logs"})
    if lit:
        flames((0, 0, rimz), 0.0, coll, seed, parent=root, strength=1.0, **p)
        fire_lights((0, 0, rimz), 0.0, coll, seed, parent=root, watts=p["light_watts"], **p)
    root["m16_params"] = str(p)
    return root
