"""SFO Club — reusable LIGHTING library (Cycles).

    import lighting as L
    L.setup_render(bpy.context.scene, preset="preview")      # Cycles CPU, AgX, exposure
    L.world_fill(strength=0.03)
    L.led_cove(path_xyz, lumens_per_m=450, kelvin=2700)      # concealed cove: area-light segments (+ strip)
    L.downlight((2, 3, 2.95), lumens=900, kelvin=3000, beam=60)
    L.apply_room_lighting(room_collection)                   # this room (uses architecture.build_room() hooks)

Photometric conventions (kept identical to assets.recessed_downlight so library parts agree):
  * EFFICACY = 683/4 ≈ 171 lm per Blender-watt ("white light in Cycles" pragmatic constant).
  * Point/spot: Blender power is the power the source would emit over the full sphere; a spot only masks it,
    so W = lm / EFFICACY * (4π / Ω_cone).
  * Area light: W = lm / EFFICACY (Lambertian emitter, all flux into its hemisphere).
  * Colour temperature -> linear RGB via kelvin_to_rgb (blackbody fit), so W stays the photometric part.
The photos are iPhone night-mode-ish interior shots: bright, warm, soft. That look = warm sources (2700-3000 K)
+ AgX + positive exposure (default +1.0 EV for this room) and a soft world fill.
"""
import math
import bpy
from mathutils import Vector, Matrix

EFFICACY = 683.0 / 4.0


def kelvin_to_rgb(k):
    """Approximate blackbody colour (Tanner Helland fit) as LINEAR rgb, normalised so max channel = 1."""
    t = k / 100.0
    r = 255.0 if t <= 66 else 329.698727446 * (t - 60) ** -0.1332047592
    g = (99.4708025861 * math.log(t) - 161.1195681661) if t <= 66 else 288.1221695283 * (t - 60) ** -0.0755148492
    b = 255.0 if t >= 66 else (0.0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    srgb = [max(0.0, min(255.0, v)) / 255.0 for v in (r, g, b)]
    lin = [((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in srgb]
    m = max(lin)
    return tuple(v / m for v in lin)


def lumens_to_watts(lumens, kind="area", cone_deg=None):
    """Convert luminous flux to Blender light power (see module doc)."""
    w = lumens / EFFICACY
    if kind in ("spot", "point"):
        if kind == "spot" and cone_deg:
            half = math.radians(min(cone_deg, 359.0)) / 2
            omega = 2 * math.pi * (1 - math.cos(half))
            w *= 4 * math.pi / omega
    return w


def _link(ob, collection=None):
    (collection or bpy.context.collection).objects.link(ob)
    return ob


def _coll(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


def _emission_material(name, kelvin, strength):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*kelvin_to_rgb(kelvin), 1)
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return m


# ----------------------------------------------------------------------------------------------------------
def led_cove(path, lumens_per_m=450.0, kelvin=2700.0, tilt_deg=35.0, inward=None, seg_len=0.45, width=0.03,
             closed=True, name="cove", collection=None, spread_deg=150.0):
    """Concealed LED cove along `path` [(x,y,z), ...] (closed loop by default).
    Built as rectangular AREA lights (one per <= seg_len piece) lying on the strip, facing up and tilted
    `tilt_deg` toward `inward` (default: the left of the path direction = room interior for CCW paths) — this
    samples far cleaner in Cycles than an emissive mesh. Power from lumens_per_m (4.4 W/m tape ≈ 400-500 lm/m).
    Returns list of light objects (parented to an Empty)."""
    pts = [Vector(p) for p in path]
    if closed:
        pts = pts + [pts[0]]
    root = bpy.data.objects.new(name, None)
    _link(root, collection)
    col = kelvin_to_rgb(kelvin)
    lights = []
    k = 0
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        L = (b - a).length
        if L < 1e-4:
            continue
        nseg = max(1, int(math.ceil(L / seg_len)))
        t = (b - a).normalized()
        nl = Vector((-t.y, t.x, 0.0)) if inward is None else Vector(inward)
        up = Vector((0, 0, 1))
        tilt = math.radians(tilt_deg)
        emit = (up * math.cos(tilt) + nl * math.sin(tilt)).normalized()
        Z = -emit                               # area lights emit along local -Z
        X = t
        Y = Z.cross(X).normalized()
        X = Y.cross(Z).normalized()
        for s in range(nseg):
            c = a.lerp(b, (s + 0.5) / nseg)
            ld = bpy.data.lights.new(f"{name}.{k:03d}", "AREA")
            ld.shape = "RECTANGLE"
            ld.size = L / nseg
            ld.size_y = width
            ld.energy = lumens_to_watts(lumens_per_m * L / nseg, "area")
            ld.color = col
            if hasattr(ld, "spread"):
                ld.spread = math.radians(spread_deg)
            ob = bpy.data.objects.new(f"{name}.{k:03d}", ld)
            ob.matrix_world = Matrix(((X.x, Y.x, Z.x, c.x), (X.y, Y.y, Z.y, c.y), (X.z, Y.z, Z.z, c.z + 0.01),
                                      (0, 0, 0, 1)))
            ob.visible_camera = False
            _link(ob, collection)
            ob.parent = root
            lights.append(ob)
            k += 1
    root["sfo_kind"] = "led_cove"
    return lights


def downlight(location, lumens=900.0, kelvin=3000.0, beam=60.0, blend=0.55, radius=0.035, name="downlight",
              collection=None, with_fixture=False):
    """Recessed downlight: SPOT light pointing straight down from `location` (on the ceiling plane).
    beam = full cone angle (deg); soft edge via spot_blend + source radius (IES-ish 'wide flood' falloff).
    with_fixture=True also builds assets.recessed_downlight(light=False) trim at the same spot (if available).
    Returns the light object."""
    ld = bpy.data.lights.new(name, "SPOT")
    ld.spot_size = math.radians(beam)
    ld.spot_blend = blend
    ld.shadow_soft_size = radius
    ld.energy = lumens_to_watts(lumens, "spot", beam)
    ld.color = kelvin_to_rgb(kelvin)
    ob = bpy.data.objects.new(name, ld)
    ob.location = (location[0], location[1], location[2] - 0.02)
    _link(ob, collection)
    if with_fixture:
        try:
            import assets
            # not parented on purpose: assets.build() caches the first root and copies its children
            assets.build("recessed_downlight", collection=collection, location=tuple(location), light=False)
        except Exception as e:  # pragma: no cover
            print("downlight fixture skipped:", e)
    return ob


def room_fill(center, size=(3.0, 2.0), watts=60.0, kelvin=3200.0, z=0.9, up=True, name="room_fill",
              collection=None):
    """Invisible soft 'bounce/HDR' fill: a large AREA light at height z facing up (up=True) or down.
    Stands in for the inter-reflection a phone night-mode shot lifts out of the shadows (soffit underside,
    slat-wall shadows). Invisible to camera and glossy rays so it never shows up as a highlight."""
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = "RECTANGLE"
    ld.size, ld.size_y = size
    ld.energy = watts
    ld.color = kelvin_to_rgb(kelvin)
    ob = bpy.data.objects.new(name, ld)
    ob.location = (center[0], center[1], z)
    if up:
        ob.rotation_euler = (math.pi, 0.0, 0.0)
    ob.visible_camera = False
    ob.visible_glossy = False
    ob.visible_transmission = False
    _link(ob, collection)
    return ob


def world_fill(color=(0.9, 0.88, 0.85), strength=0.03, name="SFO_World"):
    """Very low neutral world (keeps blacks from going pure black, acts as faint bounce fill)."""
    w = bpy.data.worlds.get(name) or bpy.data.worlds.new(name)
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (*color, 1)
    bg.inputs["Strength"].default_value = strength
    bpy.context.scene.world = w
    return w


def exterior_glow(p0=(-8.0, -3.0), p1=(14.0, -3.0), z0=0.0, z1=4.5, floor_strength=0.25, ceiling_strength=2.5,
                  kelvin=3000, name="exterior_glow", collection=None):
    """Emissive backdrop standing in for the bright lounge seen through the storefront: a vertical plane
    facing +Y (toward the room) whose emission ramps from a dim 'busy lounge' lower half to a bright
    'luminous ceiling' top band. Invisible to diffuse rays and casts no shadow, so it only shows through
    the glazing (and in glossy reflections) instead of relighting the room."""
    me = bpy.data.meshes.new(name)
    v = [(p0[0], p0[1], z0), (p1[0], p1[1], z0), (p1[0], p1[1], z1), (p0[0], p0[1], z1)]
    me.from_pydata(v, [], [(0, 1, 2, 3)])
    mname = "fx_exterior_glow"
    m = bpy.data.materials.get(mname)
    if m is None:
        m = bpy.data.materials.new(mname)
        m.use_nodes = True
        nt = m.node_tree
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        em = nt.nodes.new("ShaderNodeEmission")
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.45
        ramp.color_ramp.elements[0].color = (floor_strength,) * 3 + (1,)
        ramp.color_ramp.elements[1].position = 0.62
        ramp.color_ramp.elements[1].color = (ceiling_strength,) * 3 + (1,)
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 6.0
        mix = nt.nodes.new("ShaderNodeMath")
        mix.operation = "MULTIPLY"
        nt.links.new(tc.outputs["Generated"], sep.inputs[0])
        nt.links.new(sep.outputs["Z"], ramp.inputs[0])
        nt.links.new(tc.outputs["Generated"], noise.inputs["Vector"])
        bw = nt.nodes.new("ShaderNodeRGBToBW")
        nt.links.new(ramp.outputs[0], bw.inputs[0])
        nt.links.new(bw.outputs[0], mix.inputs[0])
        nt.links.new(noise.outputs["Fac"], mix.inputs[1])
        em.inputs["Color"].default_value = (*kelvin_to_rgb(kelvin), 1)
        nt.links.new(mix.outputs[0], em.inputs["Strength"])
        nt.links.new(em.outputs[0], out.inputs["Surface"])
    me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    _link(ob, collection)
    ob.visible_shadow = False
    ob.visible_diffuse = False
    return ob


def setup_render(scene=None, preset="preview", resolution=(640, 853), samples=None, exposure=1.0,
                 look="AgX - Base Contrast", threads=4, white_balance_k=3800.0):
    """Cycles CPU + OIDN, AgX view transform. preset: 'preview' (<=64 spp) or 'final' (256 spp)."""
    scene = scene or bpy.context.scene
    scene.render.engine = "CYCLES"
    cy = scene.cycles
    cy.device = "CPU"
    cy.samples = samples or (64 if preset == "preview" else 256)
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.02 if preset == "preview" else 0.01
    cy.use_denoising = True
    try:
        cy.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    cy.max_bounces = 8
    cy.diffuse_bounces = 4
    cy.glossy_bounces = 3
    cy.transmission_bounces = 6
    cy.transparent_max_bounces = 8
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.sample_clamp_indirect = 8.0
    cy.light_sampling_threshold = 0.01
    if hasattr(scene.render, "compositor_device"):
        scene.render.compositor_device = "CPU"       # headless bpy: the GPU compositor aborts without EGL
    scene.render.threads_mode = "FIXED"
    scene.render.threads = threads
    scene.render.resolution_x, scene.render.resolution_y = resolution
    scene.render.resolution_percentage = 100
    vs = scene.view_settings
    vs.view_transform = "AgX"
    try:
        vs.look = look
    except Exception:
        pass
    vs.exposure = exposure
    vs.gamma = 1.0
    # phone-camera style auto white balance: partially neutralises the 2700-3000 K sources (photos read
    # warm-cream, not orange). None disables.
    if white_balance_k and hasattr(vs, "use_white_balance"):
        vs.use_white_balance = True
        vs.white_balance_temperature = white_balance_k
        vs.white_balance_tint = 0.0
    elif hasattr(vs, "use_white_balance"):
        vs.use_white_balance = False
    scene.display_settings.display_device = "sRGB"
    return scene


# ----------------------------------------------------------------------------------------------------------
DOWNLIGHTS = [(1.20, 1.55), (1.20, 3.70), (2.95, 3.85), (4.55, 3.95), (3.05, 1.45)]


def apply_room_lighting(room=None, led_path=None, field_z=None, cove_lm_per_m=500.0, cove_kelvin=2400.0,
                        downlight_lm=1100.0, downlight_kelvin=3500.0, downlight_beam=70.0, downlights=None,
                        world_strength=0.03, exterior=True, exposure=1.3, collection_name="SFO_Room_Lighting",
                        with_fixtures=False, fill_watts=15.0):
    """Light THIS room: warm LED cove all round the soffit, recessed downlights at DOWNLIGHTS, faint world,
    optional exterior glow behind the storefront, and AgX colour management with `exposure`.
    `room` is the collection from architecture.build_room() (supplies led_path & field_z)."""
    coll = _coll(collection_name)
    if room is not None:
        if led_path is None:
            f = list(room["led_path"])
            led_path = [tuple(f[i:i + 3]) for i in range(0, len(f), 3)]
        field_z = field_z or room["field_z"]
    field_z = field_z or 2.95
    cove = led_cove(led_path, lumens_per_m=cove_lm_per_m, kelvin=cove_kelvin, name="cove", collection=coll)
    dls = [downlight((x, y, field_z), lumens=downlight_lm, kelvin=downlight_kelvin, beam=downlight_beam,
                     name=f"downlight.{i}", collection=coll, with_fixture=with_fixtures)
           for i, (x, y) in enumerate(downlights or DOWNLIGHTS)]
    fill = room_fill((3.0, 2.4), size=(3.5, 2.5), watts=fill_watts, collection=coll) if fill_watts else None
    world_fill(strength=world_strength)
    ext = exterior_glow(collection=coll) if exterior else None
    vs = bpy.context.scene.view_settings
    vs.view_transform = "AgX"
    vs.exposure = exposure
    return dict(collection=coll, cove=cove, downlights=dls, exterior=ext, fill=fill)


# ==========================================================================================================
# P8 — IES-like photometric profiles, reusable lighting PRESETS and a phone-photo look
# ==========================================================================================================
import warnings

# Cycles' IES Texture returns (file candela) * IES_K for a light of power P whose intensity would otherwise be
# P/4π W/sr. Measured in Blender 5.3.1 (point & spot light, nadir, see NOTES.md): IES_K = 0.07063.
# With that, a light whose energy = 4π / (IES_K * EFFICACY) emits exactly `file candela / EFFICACY` W/sr,
# i.e. the same lm <-> W convention as every other light in this module.
IES_K = 0.07063

# Profiles: symmetric candela curves I(θ) (θ = angle from the aim axis), built from
#   beam    full angle at 50 % of peak (FWHM, deg)       p      shoulder hardness (2 = gaussian, higher = flatter top)
#   cutoff  full angle where the trim cuts light (deg)   soft   width of the cut-off ramp (deg)
#   spill   fraction of peak kept as wide glare outside the cut-off (reflector scatter)
#   batwing peak shifted off-axis (0..1, 0 = none): flatter floor illuminance, typical of wide downlights
#   asym    (wall-washers) intensity multiplier 1 + asym*cos(φ) toward local +X
IES_PROFILES = {
    "downlight_wide":   dict(beam=70.0, p=2.5, cutoff=110.0, soft=14.0, spill=0.015, batwing=0.15),
    "downlight_medium": dict(beam=42.0, p=2.2, cutoff=80.0, soft=10.0, spill=0.010, batwing=0.0),
    "downlight_scallop": dict(beam=55.0, p=3.0, cutoff=96.0, soft=5.0, spill=0.004, batwing=0.10),
    "spot_narrow":      dict(beam=22.0, p=2.0, cutoff=50.0, soft=8.0, spill=0.020, batwing=0.0),
    "wallwash":         dict(beam=80.0, p=2.0, cutoff=120.0, soft=12.0, spill=0.010, batwing=0.0, asym=0.85),
}


def ies_candela(profile="downlight_wide", theta_deg=None):
    """Relative candela curve (peak ~1) of a profile at vertical angles theta_deg (default 0..180 step 2.5)."""
    pr = IES_PROFILES[profile] if isinstance(profile, str) else profile
    th = theta_deg if theta_deg is not None else [i * 2.5 for i in range(73)]
    half, cut, soft = pr["beam"] / 2.0, pr["cutoff"] / 2.0, max(0.5, pr.get("soft", 8.0))
    bw = pr.get("batwing", 0.0)
    out = []
    for t in th:
        main = math.exp(-math.log(2.0) * (t / half) ** pr.get("p", 2.0))
        if bw:
            main *= 1.0 + bw * math.sin(math.radians(min(90.0, t * 90.0 / max(half, 1e-3)))) ** 2
        x = min(1.0, max(0.0, (cut - t) / soft + 0.5))
        trim = x * x * (3 - 2 * x)
        out.append(max(main * trim, pr.get("spill", 0.0) * trim if t < 90 else 0.0))
    return th, out


def ies_text(profile="downlight_wide", lumens=1000.0):
    """IESNA LM-63-2002 text for a profile, scaled so the integrated flux = `lumens` (absolute photometry).
    Can be saved as a .ies file for other tools too."""
    pr = IES_PROFILES[profile] if isinstance(profile, str) else profile
    th, rel = ies_candela(pr)
    asym = pr.get("asym", 0.0)
    phis = [0.0, 45.0, 90.0, 135.0, 180.0, 225.0, 270.0, 315.0, 360.0] if asym else [0.0]
    # flux of the relative curve: ∫∫ I(θ)(1+asym cosφ) sinθ dθ dφ  (asym term integrates to 0)
    flux = 0.0
    for i in range(len(th) - 1):
        a, b = math.radians(th[i]), math.radians(th[i + 1])
        flux += 0.5 * (rel[i] + rel[i + 1]) * (math.cos(a) - math.cos(b)) * 2 * math.pi
    scale = lumens / max(flux, 1e-9)
    lines = ["IESNA:LM-63-2002", f"[TEST] SFO lighting.py profile {profile if isinstance(profile, str) else 'custom'}",
             "[MANUFAC] procedural", "TILT=NONE",
             f"1 -1 1 {len(th)} {len(phis)} 1 2 0 0 0", "1 1 0",
             " ".join(f"{t:g}" for t in th), " ".join(f"{p:g}" for p in phis)]
    for p in phis:
        m = 1.0 + asym * math.cos(math.radians(p))
        lines.append(" ".join(f"{v * scale * m:.3f}" for v in rel))
    return "\n".join(lines) + "\n"


def _set_light_nodes(ld, ies_txt=None, strength_input=None):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ld.use_nodes = True
    nt = ld.node_tree
    em = next(n for n in nt.nodes if n.type == "EMISSION")
    if ies_txt is not None:
        tex = nt.nodes.new("ShaderNodeTexIES")
        tex.mode = "INTERNAL"
        txt = bpy.data.texts.new(ld.name + ".ies")
        txt.write(ies_txt)
        tex.ies = txt
        nt.links.new(tex.outputs["Fac"], em.inputs["Strength"])
    return nt


def ies_light(location, profile="downlight_wide", lumens=900.0, kelvin=3000.0, aim=(0.0, 0.0, -1.0),
              rotation_z=0.0, radius=0.03, name="ies_light", collection=None, use_spot=True):
    """Photometric fixture: SPOT (or point) light carrying a procedural IES distribution (light-node IES texture).
    `profile` = key of IES_PROFILES or a dict with the same keys. Power follows the module lm convention, so it
    can replace downlight() 1:1. The spot cone only clips at the profile cut-off (+ margin) to help sampling;
    the actual beam shape/fall-off comes from the IES curve. rotation_z turns asymmetric profiles (wallwash:
    kick toward local +X)."""
    pr = IES_PROFILES[profile] if isinstance(profile, str) else profile
    kind = "SPOT" if use_spot and pr["cutoff"] < 170 else "POINT"
    ld = bpy.data.lights.new(name, kind)
    ld.shadow_soft_size = radius
    ld.color = kelvin_to_rgb(kelvin)
    ld.energy = 4 * math.pi / (IES_K * EFFICACY)
    if kind == "SPOT":
        ld.spot_size = math.radians(min(180.0, pr["cutoff"] + pr.get("soft", 8.0) + 10.0))
        ld.spot_blend = 0.0
    _set_light_nodes(ld, ies_text(profile, lumens))
    ld["sfo_ies_profile"] = profile if isinstance(profile, str) else "custom"
    ld["sfo_lumens"] = float(lumens)
    ob = bpy.data.objects.new(name, ld)
    ob.location = location
    d = Vector(aim).normalized()
    q = Vector((0, 0, -1)).rotation_difference(d)
    ob.rotation_euler = (q.to_matrix() @ Matrix.Rotation(rotation_z, 3, "Z")).to_euler()
    _link(ob, collection)
    return ob


# ---------------------------------------------------------------------------------------------- helpers
def _scene_bounds(objects=None):
    """(xmin, xmax, ymin, ymax, zmin, zmax) of mesh objects (world space)."""
    objs = [o for o in (objects or bpy.context.scene.objects) if o.type == "MESH"]
    if not objs:
        return (0, 6, 0, 5, 0, 2.8)
    lo = [1e9] * 3
    hi = [-1e9] * 3
    for o in objs:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            for k in range(3):
                lo[k] = min(lo[k], w[k])
                hi[k] = max(hi[k], w[k])
    return (lo[0], hi[0], lo[1], hi[1], lo[2], hi[2])


def _rig_context(room=None, bounds=None):
    """Lighting hooks: led_path, field_z, width, depth, windows (storefront) from build_room() or from bounds."""
    if room is not None and "led_path" in room:
        f = list(room["led_path"])
        led = [tuple(f[i:i + 3]) for i in range(0, len(f), 3)]
        W, D = float(room.get("room_w", 6.4)), float(room.get("room_d", 4.8))
        fz = float(room["field_z"])
        sz = float(room.get("soffit_z", 2.65))
        try:
            import architecture as A
            sx0, sx1 = A.ROOM["storefront_x"]
        except Exception:
            sx0, sx1 = 0.0, W
        win = [((0.5 * (sx0 + sx1), 0.12, sz * 0.5), (sx1 - sx0, sz - 0.1), (0.0, 1.0))]
        return dict(led_path=led, field_z=fz, width=W, depth=D, x0=0.0, y0=0.0, windows=win,
                    downlights=list(DOWNLIGHTS), is_sfo=True)
    x0, x1, y0, y1, z0, z1 = bounds or _scene_bounds()
    inset = 0.35
    cz = z1 - 0.06
    led = [(x0 + inset, y0 + inset, cz), (x1 - inset, y0 + inset, cz), (x1 - inset, y1 - inset, cz),
           (x0 + inset, y1 - inset, cz)]
    nx, ny = max(1, round((x1 - x0) / 1.8)), max(1, round((y1 - y0) / 1.8))
    dls = [(x0 + (x1 - x0) * (i + 0.5) / nx, y0 + (y1 - y0) * (j + 0.5) / ny) for i in range(nx) for j in range(ny)]
    win = [((0.5 * (x0 + x1), y0 + 0.12, 0.5 * (z1 - z0)), (x1 - x0, z1 - z0 - 0.1), (0.0, 1.0))]
    return dict(led_path=led, field_z=z1 - 0.01, width=x1 - x0, depth=y1 - y0, x0=x0, y0=y0, windows=win,
                downlights=dls, is_sfo=False)


def clear_lighting(scene=None, keep_world=False):
    """Remove everything a preset built (collections tagged sfo_preset, legacy SFO_Room_Lighting) + compositor."""
    scene = scene or bpy.context.scene
    for c in list(bpy.data.collections):
        if c.get("sfo_preset") or c.name.startswith("SFO_Room_Lighting"):
            for o in list(c.all_objects):
                data = o.data
                bpy.data.objects.remove(o, do_unlink=True)
                if data is not None and data.users == 0:
                    if isinstance(data, bpy.types.Light):
                        bpy.data.lights.remove(data)
                    elif isinstance(data, bpy.types.Mesh):
                        bpy.data.meshes.remove(data)
            bpy.data.collections.remove(c)
    if not keep_world and scene.world and scene.world.name.startswith("SFO_"):
        scene.world = None
    for t in list(bpy.data.texts):
        if t.name.endswith(".ies") and t.users == 0:
            bpy.data.texts.remove(t)


def _preset_coll(name, scene=None):
    c = _coll(name)
    c["sfo_preset"] = name
    return c


def sky_world(zenith=(0.55, 0.68, 0.95), horizon=(0.85, 0.90, 0.98), ground=(0.25, 0.24, 0.22), strength=1.0,
              name="SFO_World_Overcast"):
    """Soft overcast sky world: vertical gradient ground -> horizon -> zenith (no sun disc)."""
    w = bpy.data.worlds.get(name) or bpy.data.worlds.new(name)
    w.use_nodes = True
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position, cr.elements[0].color = 0.40, (*ground, 1)
    cr.elements[1].position, cr.elements[1].color = 1.0, (*zenith, 1)
    e = cr.elements.new(0.52)
    e.color = (*horizon, 1)
    mp = nt.nodes.new("ShaderNodeMapRange")       # z in [-1,1] -> [0,1]
    mp.inputs["From Min"].default_value = -1.0
    nt.links.new(tc.outputs["Generated"] if False else tc.outputs["Normal"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], mp.inputs["Value"])
    nt.links.new(mp.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    nt.links.new(bg.outputs[0], out.inputs["Surface"])
    bpy.context.scene.world = w
    return w


def window_fill(windows, watts_per_m2=60.0, kelvin=6500.0, name="window_fill", collection=None, spread_deg=160.0):
    """Daylight entering through openings: one invisible AREA light per window, just inside the glass,
    facing into the room. windows = [((cx,cy,cz), (width,height), (nx,ny)), ...] with (nx,ny) the inward plan
    normal. (Used instead of portals because Cycles diffuse rays do not pass architectural glass without
    caustics.)"""
    out = []
    for i, (c, (w, h), n) in enumerate(windows):
        ld = bpy.data.lights.new(f"{name}.{i}", "AREA")
        ld.shape = "RECTANGLE"
        ld.size, ld.size_y = w, h
        ld.energy = watts_per_m2 * w * h
        ld.color = kelvin_to_rgb(kelvin)
        if hasattr(ld, "spread"):
            ld.spread = math.radians(spread_deg)
        ob = bpy.data.objects.new(f"{name}.{i}", ld)
        nn = Vector((n[0], n[1], 0.0)).normalized()
        Z = -nn                                   # area emits along local -Z
        X = Vector((0, 0, 1)).cross(Z).normalized()
        Y = Z.cross(X)
        ob.matrix_world = Matrix(((X.x, Y.x, Z.x, c[0]), (X.y, Y.y, Z.y, c[1]), (X.z, Y.z, Z.z, c[2]),
                                  (0, 0, 0, 1)))
        ob.visible_camera = False
        ob.visible_glossy = False
        ob.visible_transmission = False
        _link(ob, collection)
        out.append(ob)
    return out


# ---------------------------------------------------------------------------------------------- presets
def preset_lounge_night_warm(room=None, scene=None, bounds=None, cove_lm_per_m=500.0, cove_kelvin=2400.0,
                             downlight_lm=1100.0, downlight_kelvin=3500.0, downlight_beam=70.0, ies_profile=None,
                             downlights=None, fill_watts=15.0, world_strength=0.03, exterior=None, exposure=1.3,
                             white_balance_k=3800.0, look="AgX - Base Contrast", with_fixtures=False, replace=True):
    """The current SFO look: warm 2400 K LED cove + 3500 K downlights + faint bounce fill + faint world,
    AgX +1.3 EV, WB 3800 K. Works on any scene: pass `room` (architecture.build_room collection) for the SFO
    hooks, or nothing / `bounds`=(x0,x1,y0,y1,z0,z1) and the cove/downlight grid are derived from the scene.
    ies_profile='downlight_wide' etc. swaps the plain spots for IES fixtures."""
    scene = scene or bpy.context.scene
    if replace:
        clear_lighting(scene)
    cx = _rig_context(room, bounds)
    coll = _preset_coll("SFO_Lighting_lounge_night_warm")
    cove = led_cove(cx["led_path"], lumens_per_m=cove_lm_per_m, kelvin=cove_kelvin, name="cove", collection=coll)
    pts = downlights or cx["downlights"]
    if ies_profile:
        dls = [ies_light((x, y, cx["field_z"] - 0.02), profile=ies_profile, lumens=downlight_lm,
                         kelvin=downlight_kelvin, name=f"downlight.{i}", collection=coll)
               for i, (x, y) in enumerate(pts)]
    else:
        dls = [downlight((x, y, cx["field_z"]), lumens=downlight_lm, kelvin=downlight_kelvin, beam=downlight_beam,
                         name=f"downlight.{i}", collection=coll, with_fixture=with_fixtures)
               for i, (x, y) in enumerate(pts)]
    fill = None
    if fill_watts:
        fill = room_fill((cx["x0"] + cx["width"] * 0.47, cx["y0"] + cx["depth"] * 0.5),
                         size=(cx["width"] * 0.55, cx["depth"] * 0.52), watts=fill_watts, collection=coll)
    world_fill(strength=world_strength)
    ext = None
    if exterior if exterior is not None else cx["is_sfo"]:
        ext = exterior_glow(collection=coll)
    setup_tone(scene, exposure=exposure, white_balance_k=white_balance_k, look=look)
    return dict(collection=coll, cove=cove, downlights=dls, fill=fill, exterior=ext, preset="lounge_night_warm")


def preset_daylight_overcast(room=None, scene=None, bounds=None, windows=None, sky_strength=1.0,
                             window_w_per_m2=25.0, window_kelvin=6800.0, interior=0.25, cove_kelvin=2700.0,
                             downlight_kelvin=4000.0, ies_profile="downlight_medium", fill_watts=10.0, exposure=0.6,
                             white_balance_k=5600.0, look="AgX - Base Contrast", backdrop=True, replace=True):
    """Cool daytime look: overcast sky world (reflections, view through glass) + soft cool window fill through
    the openings + the interior fixtures dimmed to `interior` (0 = off) at a neutral-cool temperature.
    `windows` defaults to the SFO storefront (or the scene's -Y face for other scenes)."""
    scene = scene or bpy.context.scene
    if replace:
        clear_lighting(scene)
    cx = _rig_context(room, bounds)
    coll = _preset_coll("SFO_Lighting_daylight_overcast")
    sky_world(strength=sky_strength)
    win = window_fill(windows or cx["windows"], watts_per_m2=window_w_per_m2, kelvin=window_kelvin,
                      collection=coll)
    cove, dls = [], []
    if interior > 0:
        cove = led_cove(cx["led_path"], lumens_per_m=450.0 * interior, kelvin=cove_kelvin, name="cove",
                        collection=coll)
        for i, (x, y) in enumerate(cx["downlights"]):
            if ies_profile:
                dls.append(ies_light((x, y, cx["field_z"] - 0.02), profile=ies_profile, lumens=1000.0 * interior,
                                     kelvin=downlight_kelvin, name=f"downlight.{i}", collection=coll))
            else:
                dls.append(downlight((x, y, cx["field_z"]), lumens=1000.0 * interior, kelvin=downlight_kelvin,
                                     name=f"downlight.{i}", collection=coll))
    fill = room_fill((cx["x0"] + cx["width"] * 0.47, cx["y0"] + cx["depth"] * 0.5),
                     size=(cx["width"] * 0.55, cx["depth"] * 0.52), watts=fill_watts, kelvin=6000.0,
                     collection=coll) if fill_watts else None
    ext = None
    if backdrop and cx["is_sfo"]:
        ext = exterior_glow(floor_strength=0.6, ceiling_strength=1.6, kelvin=6000, name="exterior_day",
                            collection=coll)
        mat = ext.data.materials[0]
        # exterior_glow() reuses one shared material; give daylight its own cooler copy
        if mat.name == "fx_exterior_glow":
            m2 = mat.copy()
            m2.name = "fx_exterior_day"
            em = next(n for n in m2.node_tree.nodes if n.type == "EMISSION")
            em.inputs["Color"].default_value = (*kelvin_to_rgb(6000), 1)
            ramp = next(n for n in m2.node_tree.nodes if n.type == "VALTORGB")
            ramp.color_ramp.elements[0].color = (0.6,) * 3 + (1,)
            ramp.color_ramp.elements[1].color = (1.6,) * 3 + (1,)
            ext.data.materials[0] = m2
    setup_tone(scene, exposure=exposure, white_balance_k=white_balance_k, look=look)
    return dict(collection=coll, windows=win, cove=cove, downlights=dls, fill=fill, exterior=ext,
                preset="daylight_overcast")


def setup_tone(scene=None, exposure=1.0, white_balance_k=None, look="AgX - Base Contrast", gamma=1.0):
    """Colour management only (AgX view, look, exposure, white balance). No render-engine changes."""
    scene = scene or bpy.context.scene
    vs = scene.view_settings
    vs.view_transform = "AgX"
    try:
        vs.look = look
    except Exception:
        pass
    vs.exposure = exposure
    vs.gamma = gamma
    if hasattr(vs, "use_white_balance"):
        vs.use_white_balance = bool(white_balance_k)
        if white_balance_k:
            vs.white_balance_temperature = white_balance_k
            vs.white_balance_tint = 0.0
    return vs


def _comp_tree(scene, name="SFO_PhotoLook"):
    old = bpy.data.node_groups.get(name)
    if old:
        bpy.data.node_groups.remove(old)
    ng = bpy.data.node_groups.new(name, "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    scene.compositing_node_group = ng
    scene.render.use_compositing = True
    if hasattr(scene.render, "compositor_device"):
        scene.render.compositor_device = "CPU"       # GPU compositor aborts headless (no EGL/Vulkan)
    return ng


def preset_photo_match_iphone(scene=None, camera=None, exposure=None, white_balance_k=None, wb_shift_k=300.0,
                              look="AgX - Medium High Contrast", shadow_lift=0.010, saturation=1.0,
                              vignette=0.22, bloom=0.18, bloom_threshold=0.9, bloom_size=0.55,
                              distortion=-0.008, dispersion=0.003, lens_mm=26.0, set_camera=True,
                              auto_ev=True, ev_bias=0.0):
    """Make renders read like the reference iPhone photos (main 1x camera, night-mode-ish processing).
    Applies on top of any lighting preset — it only touches camera optics, colour management and the
    compositor:
      * camera: 26 mm-equivalent (4:3 sensor 34.6 x 25.95 mm 35-mm-equivalent), f/1.8-like deep DOF (no DOF)
      * AgX + exposure / white balance. white_balance_k=None keeps the lighting preset's WB and adds wb_shift_k
        (phones neutralise warm interiors more than our presets do: walls read cream, not amber);
        auto_ev=True meters the frame like the phone does (auto_exposure(), + ev_bias) — use it for presets
        whose absolute exposure is unknown (daylight, other scenes)
      * compositor: slight lifted blacks + saturation (HDR-merge look), bloom on highlights (lamps, glass),
        mild radial vignette, tiny barrel distortion + lateral chroma.
    Pass vignette=0 / bloom=0 / distortion=0 to disable a stage. Returns the compositor node group."""
    scene = scene or bpy.context.scene
    cam = camera or scene.camera
    if cam is not None and set_camera:
        cam.data.lens = lens_mm
        cam.data.sensor_width = 34.6
        cam.data.sensor_height = 25.95
        cam.data.sensor_fit = "AUTO"
        cam.data.dof.use_dof = False
    vs = scene.view_settings
    if white_balance_k is None and getattr(vs, "use_white_balance", False):
        white_balance_k = vs.white_balance_temperature + wb_shift_k
    setup_tone(scene, exposure=vs.exposure if exposure is None else exposure, white_balance_k=white_balance_k,
               look=look)
    if auto_ev and exposure is None:
        auto_exposure(scene, bias_ev=ev_bias)

    ng = _comp_tree(scene)
    N, Lk = ng.nodes, ng.links
    rl = N.new("CompositorNodeRLayers")
    rl.location = (-900, 0)
    cur = rl.outputs["Image"]
    x = -650
    if bloom > 0:
        g = N.new("CompositorNodeGlare")
        g.location = (x, 0); x += 220
        g.inputs["Type"].default_value = "Bloom"
        g.inputs["Quality"].default_value = "High"
        g.inputs["Threshold"].default_value = bloom_threshold
        g.inputs["Strength"].default_value = bloom
        g.inputs["Size"].default_value = bloom_size
        Lk.new(cur, g.inputs["Image"])
        cur = g.outputs["Image"]
    if distortion or dispersion:
        ld = N.new("CompositorNodeLensdist")
        ld.location = (x, 0); x += 220
        ld.inputs["Distortion"].default_value = distortion
        ld.inputs["Dispersion"].default_value = dispersion
        try:
            ld.inputs["Fit"].default_value = distortion < 0
        except Exception:
            pass
        Lk.new(cur, ld.inputs["Image"])
        cur = ld.outputs["Image"]
    if shadow_lift or saturation != 1.0:
        cc = N.new("CompositorNodeColorCorrection")
        cc.location = (x, 0); x += 220
        cc.inputs[2].default_value = saturation               # master saturation
        cc.inputs[6].default_value = shadow_lift               # master offset (lift blacks)
        Lk.new(cur, cc.inputs["Image"])
        cur = cc.outputs["Image"]
    if vignette > 0:
        em = N.new("CompositorNodeEllipseMask")
        em.location = (x, -260)
        em.inputs["Size"].default_value = (0.92, 0.92)
        em.inputs["Value"].default_value = 1.0
        bl = N.new("CompositorNodeBlur")
        bl.location = (x + 200, -260)
        r = max(scene.render.resolution_x, scene.render.resolution_y) * scene.render.resolution_percentage / 100
        bl.inputs["Size"].default_value = (r * 0.28, r * 0.28)
        Lk.new(em.outputs["Mask"], bl.inputs["Image"])
        mr = N.new("ShaderNodeMapRange")                     # mask 0..1 -> (1-vignette)..1
        mr.location = (x + 400, -260)
        mr.inputs["To Min"].default_value = 1.0 - vignette
        Lk.new(bl.outputs["Image"], mr.inputs["Value"])
        mx = N.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.blend_type = "MULTIPLY"
        mx.location = (x + 600, 0)
        mx.inputs["Factor"].default_value = 1.0
        Lk.new(cur, mx.inputs[6])
        Lk.new(mr.outputs["Result"], mx.inputs[7])
        cur = mx.outputs[2]
        x += 800
    go = N.new("NodeGroupOutput")
    go.location = (x, 0)
    Lk.new(cur, go.inputs[0])
    return ng


def measure_log_luminance(scene=None, size=96, samples=8):
    """Quick low-res Cycles render (no compositor, exposure 0) -> log-average scene-linear luminance."""
    import os
    import tempfile
    import numpy as np
    scene = scene or bpy.context.scene
    r = scene.render
    keep = (r.resolution_x, r.resolution_y, r.resolution_percentage, scene.cycles.samples, r.filepath,
            r.image_settings.file_format, r.use_compositing, scene.view_settings.exposure,
            scene.cycles.use_denoising)
    try:
        k = size / max(r.resolution_x, r.resolution_y)
        r.resolution_x, r.resolution_y = max(8, int(r.resolution_x * k)), max(8, int(r.resolution_y * k))
        r.resolution_percentage = 100
        scene.cycles.samples = samples
        scene.cycles.use_denoising = False
        r.use_compositing = False
        r.image_settings.file_format = "OPEN_EXR"
        fd, path = tempfile.mkstemp(suffix=".exr")
        os.close(fd)
        r.filepath = path
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(path)
        px = np.array(img.pixels[:], dtype=np.float32).reshape(-1, 4)
        bpy.data.images.remove(img)
        os.remove(path)
    finally:
        (r.resolution_x, r.resolution_y, r.resolution_percentage, scene.cycles.samples, r.filepath,
         r.image_settings.file_format, r.use_compositing, scene.view_settings.exposure,
         scene.cycles.use_denoising) = keep
    lum = 0.2126 * px[:, 0] + 0.7152 * px[:, 1] + 0.0722 * px[:, 2]
    return float(np.exp(np.mean(np.log(np.maximum(lum, 1e-4)))))


# Target log-average scene-linear luminance (after exposure) for auto_exposure(). The hand-tuned night look
# (+1.3 EV) sits at 0.11-0.14 on views 4964/4965; the furnished phone photos read a bit brighter; 0.14 suits the bare shell (dark furniture lowers it).
PHONE_KEY = 0.14


def auto_exposure(scene=None, key=None, bias_ev=0.0, clamp=(-6.0, 6.0)):
    """Phone-style auto exposure: set view_settings.exposure so the frame's log-average luminance lands on
    `key` (default PHONE_KEY). Needs scene.camera. Returns the exposure (EV)."""
    scene = scene or bpy.context.scene
    lav = measure_log_luminance(scene)
    ev = math.log2((key or PHONE_KEY) / max(lav, 1e-6)) + bias_ev
    ev = max(clamp[0], min(clamp[1], ev))
    scene.view_settings.exposure = ev
    return ev


PRESETS = {
    "lounge_night_warm": preset_lounge_night_warm,
    "daylight_overcast": preset_daylight_overcast,
}


def apply_preset(name, room=None, photo_look=True, camera=None, **kw):
    """apply_preset('lounge_night_warm' | 'daylight_overcast', room, photo_look=True, **preset_overrides).
    photo_look=True layers preset_photo_match_iphone() (exposure/WB of the lighting preset kept)."""
    rig = PRESETS[name](room=room, **kw)
    if photo_look:
        rig["compositor"] = preset_photo_match_iphone(camera=camera, set_camera=camera is not None)
    return rig


def wall_grazer(p0, p1, z, offset=0.12, lumens_per_m=350.0, kelvin=3000.0, spread_deg=55.0, tilt_deg=12.0,
                seg_len=0.6, width=0.03, name="grazer", collection=None):
    """Linear wall-grazing light: a row of narrow AREA lights `offset` m in front of a wall face (the line
    p0->p1, room on the LEFT), at height z, aimed straight down and tilted `tilt_deg` toward the wall, with a
    limited `spread_deg` so light skims the surface. Brings out relief on textured walls (sculpted tile, slats)
    the way soffit/cove spill and close downlights do in real interiors. Returns the light objects."""
    a3, b3 = Vector((p0[0], p0[1], z)), Vector((p1[0], p1[1], z))
    t = (b3 - a3).normalized()
    nl = Vector((-t.y, t.x, 0.0))                       # toward the room
    a3, b3 = a3 + nl * offset, b3 + nl * offset
    tilt = math.radians(tilt_deg)
    emit = (Vector((0, 0, -1)) * math.cos(tilt) - nl * math.sin(tilt)).normalized()
    Z = -emit
    X = t
    Y = Z.cross(X).normalized()
    X = Y.cross(Z).normalized()
    L = (b3 - a3).length
    n = max(1, int(math.ceil(L / seg_len)))
    root = bpy.data.objects.new(name, None)
    _link(root, collection)
    out = []
    for s in range(n):
        c = a3.lerp(b3, (s + 0.5) / n)
        ld = bpy.data.lights.new(f"{name}.{s:03d}", "AREA")
        ld.shape = "RECTANGLE"; ld.size = L / n; ld.size_y = width
        ld.energy = lumens_to_watts(lumens_per_m * L / n, "area")
        ld.color = kelvin_to_rgb(kelvin)
        if hasattr(ld, "spread"):
            ld.spread = math.radians(spread_deg)
        ob = bpy.data.objects.new(f"{name}.{s:03d}", ld)
        ob.matrix_world = Matrix((X, Y, Z)).transposed().to_4x4()
        ob.location = c
        ob.visible_camera = False
        _link(ob, collection)
        ob.parent = root
        ob.matrix_parent_inverse = root.matrix_world.inverted()
        out.append(ob)
    return out
