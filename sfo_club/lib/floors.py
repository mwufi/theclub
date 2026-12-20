"""SFO Club floors v2 (quality pass Q5): real geometry instead of painted-on detail.

* LVP: every plank is its own mesh island (7" x 48" = 0.178 x 1.22 m, 5 mm), with a 4-sided 45-degree micro-bevel,
  per-plank height lippage (+-0.15 mm) and a tiny cross-tilt, staggered end joints (>= 15 cm like a real
  install), clipped to the room by an exact boolean. Shader: printed oak decor (SFO_WoodGrain) addressed in each
  plank's own frame (face attributes), embossed-in-register grain (the bump follows the printed grain), darker
  painted bevel, urethane wear layer as a satin clear coat, scuffs / micro-scratches / traffic dulling.
* Carpet: loop-pile carpet tiles as real yarn loops (Blender hair-curves object, ~150k loops per m2, one
  Catmull-Rom loop per stitch, multi-level loop heights, pile lean) on a backing slab. Colour is a baked,
  per-tile-cropped "concrete cloud" design (floor_patterns.py) + per-loop heather (each loop picks one of four
  yarn greys with the design as probability), whitish flecks, dye-lot shift per tile, seam lines.
* Transition strip: a swept rubber reducer profile (ramp on the LVP side, rounded crown, lip over the carpet).

Install (drop-in replacement for architecture.floor_zones, same signature + extras):
    import floors; floors.install()            # architecture.floor_zones -> floors.floor_zones
    ARCH.build_room_measured()                 # now builds the v2 floors
Or call floors.floor_zones(...) directly. See NOTES.md for cost/quality knobs (FLOOR_DEFAULTS).
"""
import math
import bpy
import bmesh
import numpy as np
from mathutils import Vector

import materials as M
import floor_patterns as FP

# global defaults (override per call with keyword args, or edit here before building)
FLOOR_DEFAULTS = dict(
    lvp="planks",            # "planks" (geometry) | "slab" (legacy single slab + v1 material)
    plank_w=0.178, plank_l=1.22, plank_t=0.005, plank_angle=0.0,   # angle (deg) of the plank long axis from +X
    bevel=0.0008, joint_gap=0.0001, lippage=0.00015, tilt=0.0001, min_stagger=0.15, plank_seed=1,
    pile="loops",            # "loops" (hair curves) | "shader" (bump only, cheap)
    tile=(0.5, 0.5), install="monolithic", carpet_seed=7, tile_origin=None,
    gauge=0.00254, stitch=0.0027, pile_h=0.0032, pile_h_var=0.30, yarn_r=0.00062, lean_deg=14.0,
    pile_density=1.0,        # <1 thins loops (and fattens yarn to keep cover) for cheap previews
    pile_region=None,        # optional (x0, y0, x1, y1): grow loops only inside (rest falls back to shader)
    backing_t=0.0035,
    pattern_px=0.0025, smooth_edge=True, edge_samples=96,
)


# ----------------------------------------------------------------------------------------------------------
# geometry helpers
# ----------------------------------------------------------------------------------------------------------
def _signed_area(poly):
    p = np.asarray(poly, float)
    return 0.5 * float(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]))


def points_in_polygon(x, y, poly):
    """Vectorised even-odd test. x, y arrays; poly list of (x, y)."""
    p = np.asarray(poly, float)
    inside = np.zeros(x.shape, bool)
    n = len(p)
    for i in range(n):
        x1, y1 = p[i]; x2, y2 = p[(i + 1) % n]
        if y1 == y2:
            continue
        c = ((y1 > y) != (y2 > y))
        xi = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
        inside ^= c & (x < xi)
    return inside


def dist_to_polyline(x, y, pts):
    p = np.asarray(pts, float)
    d = np.full(x.shape, np.inf)
    for i in range(len(p) - 1):
        a, b = p[i], p[i + 1]
        ab = b - a
        L2 = max(float(ab @ ab), 1e-12)
        t = np.clip(((x - a[0]) * ab[0] + (y - a[1]) * ab[1]) / L2, 0.0, 1.0)
        dx = x - (a[0] + t * ab[0]); dy = y - (a[1] + t * ab[1])
        d = np.minimum(d, np.sqrt(dx * dx + dy * dy))
    return d


def catmull_rom_centripetal(pts, n=96):
    """Smooth resample through the control points (no overshoot); keeps end points; ~n points total."""
    P = [np.asarray(p, float) for p in pts]
    if len(P) < 3:
        return [tuple(p) for p in P]
    P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]
    seglen = [np.linalg.norm(P[i + 2] - P[i + 1]) for i in range(len(P) - 3)]
    tot = sum(seglen)
    out = []
    for i in range(len(P) - 3):
        p0, p1, p2, p3 = P[i:i + 4]

        def tj(ti, a, b):
            return ti + max(np.linalg.norm(b - a), 1e-9) ** 0.5
        t0 = 0.0; t1 = tj(t0, p0, p1); t2 = tj(t1, p1, p2); t3 = tj(t2, p2, p3)
        k = max(2, int(round(n * seglen[i] / tot)))
        for t in np.linspace(t1, t2, k, endpoint=False):
            a1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
            a2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
            a3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
            b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
            b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
            c = (t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2
            out.append(tuple(c))
    out.append(tuple(P[-2]))
    return out


def _smooth_carpet(carpet_poly, carpet_edge, n):
    """Resample the free edge smoothly and splice it back into the carpet polygon."""
    edge = catmull_rom_centripetal(carpet_edge, n)
    if carpet_poly is None:
        return None, edge
    cp = [tuple(map(float, p)) for p in carpet_poly]
    ce = [tuple(map(float, p)) for p in carpet_edge]

    def idx(p):
        for i, q in enumerate(cp):
            if abs(q[0] - p[0]) < 1e-6 and abs(q[1] - p[1]) < 1e-6:
                return i
        return None
    i0, i1 = idx(ce[0]), idx(ce[-1])
    if i0 is None or i1 is None:
        return cp, edge
    if i0 <= i1 and cp[i0:i1 + 1] == ce:
        return cp[:i0] + edge + cp[i1 + 1:], edge
    if i1 <= i0 and cp[i1:i0 + 1] == ce[::-1]:
        return cp[:i1] + edge[::-1] + cp[i0 + 1:], edge
    return cp, edge


def _prism_obj(name, poly, z0, z1, collection):
    bm = bmesh.new()
    poly = list(poly)
    if _signed_area(poly) < 0:
        poly = poly[::-1]
    bot = [bm.verts.new((p[0], p[1], z0)) for p in poly]
    top = [bm.verts.new((p[0], p[1], z1)) for p in poly]
    bm.faces.new(bot[::-1]); bm.faces.new(top)
    n = len(poly)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bot[i], bot[j], top[j], top[i]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    collection.objects.link(ob)
    return ob


def _link(ob, collection):
    (collection or bpy.context.scene.collection).objects.link(ob)
    return ob


# ----------------------------------------------------------------------------------------------------------
# LVP planks
# ----------------------------------------------------------------------------------------------------------
def plank_layout(bbox, plank_w, plank_l, angle_deg=0.0, min_stagger=0.15, seed=1):
    """Running-bond layout like a real floating-floor install: each row starts with the offcut of the previous
    row when it is long enough, joints >= min_stagger from the row before. Returns list of planks
    (cx, cy, length, row, rand3) in the ROTATED frame (u along planks)."""
    rng = np.random.default_rng(seed)
    x0, y0, x1, y1 = bbox
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    us = [x * ca + y * sa for x, y in corners]; vs = [-x * sa + y * ca for x, y in corners]
    u0, u1, v0, v1 = min(us), max(us), min(vs), max(vs)
    out = []
    prev_joints = []
    row = 0
    v = v0
    carry = rng.uniform(0.3, 1.0) * plank_l
    while v < v1:
        # first plank length: offcut carried over, re-drawn until joints clear the previous row
        for _ in range(40):
            first = carry
            joints = [u0 + first + k * plank_l for k in range(int((u1 - u0) / plank_l) + 2)]
            ok = all(min(abs(j - pj) for pj in prev_joints) >= min_stagger for j in joints) if prev_joints else True
            if ok and first >= 0.2:
                break
            carry = rng.uniform(0.2, 1.0) * plank_l
        u = u0
        L = first
        while u < u1:
            out.append(((u + L / 2), v + plank_w / 2, L, row, tuple(rng.random(3))))
            u += L
            L = plank_l
        tail = u - u1                     # what was left of the last plank = next row's starter offcut
        carry = tail if tail > 0.2 else rng.uniform(0.25, 1.0) * plank_l
        prev_joints = joints
        v += plank_w
        row += 1
    return out, (ca, sa)


def build_planks(region_poly, cut_poly=None, name="floor.lvp", collection=None, material=None, **kw):
    """Individual LVP planks over region_poly (minus cut_poly, e.g. the carpet), top surface at z=0."""
    o = dict(FLOOR_DEFAULTS, **kw)
    pw, pl, pt, b = o["plank_w"], o["plank_l"], o["plank_t"], o["bevel"]
    rng = np.random.default_rng(o["plank_seed"] + 101)
    xs = [p[0] for p in region_poly]; ys = [p[1] for p in region_poly]
    bbox = (min(xs) - 0.05, min(ys) - 0.05, max(xs) + 0.05, max(ys) + 0.05)
    planks, (ca, sa) = plank_layout(bbox, pw, pl, o["plank_angle"], o["min_stagger"], o["plank_seed"])

    def w(u, v):  # rotated frame -> world
        return (u * ca - v * sa, u * sa + v * ca)
    verts, faces, f_o, f_r = [], [], [], []
    for (cu, cv, L, row, r3) in planks:
        hu, hv = L / 2, pw / 2
        dz = float(rng.normal(0, o["lippage"]))
        tilt = float(rng.normal(0, o["tilt"]))      # height difference across the width
        u0, u1, v0, v1 = cu - hu, cu + hu, cv - hv, cv + hv
        # ring 0: top face inset by bevel; ring 1: full outline, bevel depth down; ring 2: bottom
        rings = []
        g2 = o["joint_gap"] / 2
        for (ins, zoff) in ((b + g2, 0.0), (g2, -b), (g2, -pt)):
            ring = []
            for (uu, vv) in ((u0 + ins, v0 + ins), (u1 - ins, v0 + ins), (u1 - ins, v1 - ins), (u0 + ins, v1 - ins)):
                x, y = w(uu, vv)
                z = -pt if zoff <= -pt + 1e-9 else zoff + dz + tilt * ((vv - cv) / pw)
                ring.append(len(verts)); verts.append((x, y, z))
            rings.append(ring)
        t, m, btm = rings
        fl = [tuple(t)]
        for i in range(4):
            j = (i + 1) % 4
            fl.append((m[i], m[j], t[j], t[i]))          # bevel
            fl.append((btm[i], btm[j], m[j], m[i]))      # side
        fl.append(tuple(btm[::-1]))
        ou, ov = w(u0, v0)
        for f in fl:
            faces.append(f)
            f_o.append((ou, ov, L)); f_r.append(r3)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    a_o = me.attributes.new("plank_o", "FLOAT_VECTOR", "FACE")
    a_o.data.foreach_set("vector", np.asarray(f_o, np.float32).ravel())
    a_r = me.attributes.new("plank_r", "FLOAT_VECTOR", "FACE")
    a_r.data.foreach_set("vector", np.asarray(f_r, np.float32).ravel())
    me.shade_flat()
    ob = bpy.data.objects.new(name, me)
    _link(ob, collection)
    ob["plank_axis"] = (ca, sa)
    if kw.get("_no_clip"):
        return ob
    # clip: intersect with the region, subtract the carpet (exact boolean keeps the face attributes)
    tmp = bpy.data.collections.new("_floor_cutters")
    bpy.context.scene.collection.children.link(tmp)
    cutters = []
    reg = _prism_obj("_cut_region", region_poly, -0.05, 0.05, tmp); cutters.append(reg)
    md = ob.modifiers.new("clip", "BOOLEAN"); md.operation = "INTERSECT"; md.solver = "EXACT"; md.object = reg
    if cut_poly:
        cp = _prism_obj("_cut_carpet", cut_poly, -0.05, 0.05, tmp); cutters.append(cp)
        md2 = ob.modifiers.new("carpet", "BOOLEAN"); md2.operation = "DIFFERENCE"; md2.solver = "EXACT"
        md2.object = cp
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    new = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
    ob.modifiers.clear()
    old = ob.data; ob.data = new; new.name = name
    bpy.data.meshes.remove(old)
    for c in cutters:
        me_c = c.data; bpy.data.objects.remove(c); bpy.data.meshes.remove(me_c)
    bpy.data.collections.remove(tmp)
    new.materials.clear()
    new.materials.append(material or lvp_plank_material())
    return ob


# ----------------------------------------------------------------------------------------------------------
# LVP material (per-plank frame from face attributes)
# ----------------------------------------------------------------------------------------------------------
def lvp_plank_material(name="lvp_floor_oak_planks", angle_deg=0.0, plank_w=None):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    plank_w = plank_w or FLOOR_DEFAULTS["plank_w"]
    m, t, b, out = M._new_material(name)
    seed = t.value("seed", 0.0)
    contrast = t.value("plank_contrast", 1.3)
    at_o = t.node("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name="plank_o")
    at_r = t.node("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name="plank_r")
    ox, oy, plen = t.sep(at_o.outputs["Vector"])
    r1, r2, r3 = t.sep(at_r.outputs["Vector"])
    px, py, pz = t.sep(t.texco().outputs["Object"])
    a = math.radians(angle_deg); ca, sa = math.cos(a), math.sin(a)
    dx, dy = t.sub(px, ox), t.sub(py, oy)
    lu = t.add(t.mul(dx, ca), t.mul(dy, sa))                 # along the plank (m)
    lv = t.sub(t.mul(dy, ca), t.mul(dx, sa))                 # across (m)
    # printed decor: ~8 designs repeat (like real LVP); each plank = one design + its own offset along it
    design = t.floor(t.mul(r1, 8.0))
    vec = t.comb(t.add(lu, t.mul(r2, 3.0)), t.sub(lv, plank_w * 0.5), 0.0)
    lc = t.rgb("light_color", M.srgb("a6866a")); dc = t.rgb("dark_color", M.srgb("62493a"))
    wood = t.group("SFO_WoodGrain", Vector=vec, Light_Color=lc, Dark_Color=dc, Ring_Density=95.0,
                   Ring_Contrast=0.55, Figure_Contrast=0.5, Pore_Strength=0.65,
                   Seed=t.add(seed, t.mul(design, 3.1)), Cathedral=0.8, Pith_Depth=0.04,
                   Board_Tone_Variation=0.0, Board_Hue_Variation=0.0,
                   Streak_Amount=t.value("distress", 0.55), Knot_Amount=t.value("knot_amount", 0.35),
                   Streak_Color=M.srgb("2a170c"))
    wood.name = wood.label = "Wood Grain (params)"
    hs = t.node("ShaderNodeHueSaturation")
    t.set(hs.inputs["Hue"], t.add(0.5, t.mul(t.mul(t.sub(r3, 0.5), 0.02), contrast)))
    t.set(hs.inputs["Saturation"], t.add(1.0, t.mul(t.mul(t.sub(r1, 0.5), 0.15), contrast)))
    t.set(hs.inputs["Value"], t.add(1.0, t.mul(t.mul(t.sub(r2, 0.5), 0.26), contrast)))
    t.set(hs.inputs["Fac"], 1.0)
    t.set(hs.inputs["Color"], wood.outputs["Color"])
    col = hs.outputs[0]
    grad, _ = t.noise(t.comb(t.mul(lu, 0.8), design, 0.0), scale=1.5, detail=1.0, w=seed)
    col = t.scalec(col, t.add(0.9, t.mul(grad, 0.2)))
    # painted micro-bevel: faces whose normal leans away from +Z (the 45-degree bevel) are printed darker
    nx, ny, nz = t.sep(t.node("ShaderNodeNewGeometry").outputs["Normal"])
    on_bevel = t.sub(1.0, t.smooth(nz, 0.85, 0.97))
    col = t.mixc(t.mul(on_bevel, t.value("bevel_paint", 0.55)), col, M.srgb("4a2e1c"))
    # ---- wear layer: scuffs, micro scratches, traffic dulling (world-space, continuous across planks)
    wp = t.texco().outputs["Object"]
    traffic, _ = t.noise(t.vmath("MULTIPLY", wp, (1.0, 1.0, 0.0)), scale=0.6, detail=3.0, rough=0.5)
    traffic = t.smooth(traffic, 0.45, 0.75)
    scr = None
    for k, (ang, sc) in enumerate(((0.3, 900.0), (1.9, 700.0), (2.7, 1100.0))):
        rot = t.node("ShaderNodeVectorRotate", rotation_type="Z_AXIS")
        t.set(rot.inputs["Vector"], wp); t.set(rot.inputs["Angle"], ang)
        sv = t.vmath("MULTIPLY", rot.outputs[0], (1.0, 40.0, 0.0))        # long thin lines
        n1, _ = t.noise(sv, scale=sc / 40.0, detail=1.0, rough=0.5, w=float(k * 7))
        line = t.smooth(t.absv(t.sub(n1, 0.5)), 0.012, 0.0)                # thin ridges
        gate, _ = t.noise(wp, scale=6.0, detail=1.0, w=float(k * 3 + 1))
        line = t.mul(line, t.smooth(gate, 0.55, 0.7))
        scr = line if scr is None else t.mx(scr, line)
    scuff_amt = t.value("scuffs", 1.0)
    scr = t.mul(t.mul(scr, scuff_amt), t.add(0.35, t.mul(traffic, 0.65)))
    heel, _ = t.noise(wp, scale=14.0, detail=2.0, rough=0.6, w=11.0)
    heel = t.mul(t.mul(t.smooth(heel, 0.70, 0.76), scuff_amt), 0.5)
    col = t.mixc(t.mul(scr, 0.08), col, M.srgb("c8b8a8"))            # scratches whiten the wear layer a bit
    col = t.mixc(heel, col, M.srgb("2b2520"))                          # rubber heel marks
    rough_base = t.value("roughness", 0.55)
    P = M.P
    P(b, Base_Color=col, Roughness=t.add(rough_base, t.mul(t.sub(wood.outputs["Figure"], 0.5), 0.1)),
      Specular_IOR_Level=0.3)
    coat_r = t.add(t.add(t.value("coat_roughness", 0.24), t.mul(traffic, 0.10)), t.mul(scr, 0.35))
    P(b, Coat_Weight=t.value("coat_weight", 0.85), Coat_Roughness=coat_r, Coat_IOR=1.5)
    # embossed in register: the pores/rings that are PRINTED are also PRESSED into the wear layer
    emb_s = t.value("emboss", 1.0)
    emb, _ = t.noise(t.comb(t.mul(lu, 0.05), lv, 0.0), scale=600.0, detail=2.0)
    h = t.add(t.mul(t.mul(wood.outputs["Height"], 0.00025), emb_s),
              t.add(t.mul(emb, 0.00004), t.mul(scr, -0.00002)))
    bump = t.bump(h)
    P(b, Normal=bump)
    P(b, Coat_Normal=t.bump(t.add(t.mul(t.mul(wood.outputs["Height"], 0.00018), emb_s), t.mul(scr, -0.00003))))
    m.diffuse_color = M.srgb("a06a45")
    return m


# ----------------------------------------------------------------------------------------------------------
# carpet
# ----------------------------------------------------------------------------------------------------------
_CARPET_IMG = {}


def carpet_design_image(bbox, name="carpet_design", **kw):
    """Bake the installed tile design over bbox into a packed float image. Returns (image, meta)."""
    o = dict(FLOOR_DEFAULTS, **kw)
    origin = o["tile_origin"] or (bbox[0], bbox[1])
    arr, meta = FP.bake_carpet_image(bbox, px_m=o["pattern_px"], tile=o["tile"], origin=origin,
                                     install=o["install"], seed=o["carpet_seed"])
    nx, ny = meta["nx"], meta["ny"]
    img = bpy.data.images.get(name)
    if img is not None:
        bpy.data.images.remove(img)
    img = bpy.data.images.new(name, nx, ny, alpha=True, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"
    # blender pixel order: rows of x, starting at y=0 -> transpose to [ny, nx, 4]
    img.pixels.foreach_set(np.ascontiguousarray(arr.transpose(1, 0, 2)).ravel())
    img.pack()
    _CARPET_IMG[name] = (arr, meta)
    return img, arr, meta


def _design_sampler(t, img, meta):
    """Image texture node addressed by object XY (meters) over the baked bbox."""
    x0, y0, x1, y1 = meta["bbox"]
    sx = meta["nx"] * meta["px_m"]; sy = meta["ny"] * meta["px_m"]
    p = t.texco().outputs["Object"]
    uv = t.vmath("MULTIPLY", t.vmath("SUBTRACT", p, (x0, y0, 0.0)), (1.0 / sx, 1.0 / sy, 0.0))
    tex = t.node("ShaderNodeTexImage", interpolation="Linear", extension="EXTEND")
    tex.image = img
    t.set(tex.inputs["Vector"], uv)
    r, g, bb = t.sep(tex.outputs["Color"])
    return r, g, bb, tex.outputs["Alpha"]


YARNS = ("67768a", "a2b0c0", "c8d2de", "e6ecf3")     # charcoal, mid, light, pale (sRGB)
FLECK = "eef1f4"


def carpet_yarn_material(img, meta, name="carpet_grey_yarn"):
    """Shader for the loop curves: per-loop heather (attribute 'yarn_r' per curve) driven by the design."""
    m = bpy.data.materials.get(name)
    if m:
        bpy.data.materials.remove(m)
    m, t, b, out = M._new_material(name)
    p, hgt, fleck, seam = _design_sampler(t, img, meta)
    ar = t.node("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name="yarn_r")
    rr, rf, rt = t.sep(ar.outputs["Vector"])
    spread = t.value("heather", 0.7)
    x = t.clamp01(t.add(p, t.mul(t.sub(rr, 0.5), spread)))
    ramp = t.node("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.interpolation = "CONSTANT"
    while len(cr.elements) < 4:
        cr.elements.new(0.5)
    for el, pos, hx in zip(cr.elements, (0.0, 0.25, 0.5, 0.75), YARNS):
        el.position = pos; el.color = M.srgb(hx)
    t.set(ramp.inputs[0], x)
    col = ramp.outputs[0]
    col = t.mixc(t.mul(t.math("LESS_THAN", rf, t.mul(fleck, 0.8)), 1.0), col, M.srgb(FLECK))
    # per-loop tone jitter (twist / filament bundle) and a slight lighter tip vs root
    ci = t.node("ShaderNodeHairInfo")
    tipf = t.sub(1.0, t.absv(t.sub(t.mul(ci.outputs["Intercept"], 2.0), 1.0)))   # 0 at roots, 1 at loop crown
    col = t.scalec(col, t.mul(t.add(0.9, t.mul(rt, 0.2)), t.add(0.82, t.mul(tipf, 0.18))))
    col = t.scalec(col, t.value("brightness", 1.1))
    M.P(b, Base_Color=col, Roughness=t.value("roughness", 0.62), Specular_IOR_Level=0.35,
        Sheen_Weight=t.value("sheen", 0.35), Sheen_Roughness=0.5,
        Subsurface_Weight=t.value("translucency", 0.15), Subsurface_Radius=(0.6, 0.6, 0.6),
        Subsurface_Scale=0.0006)
    m.diffuse_color = M.srgb("8a8c8e")
    return m


def carpet_base_material(img, meta, name="carpet_grey_tile", shader_pile=False):
    """Backing under the loops (shadowed yarn roots) or, with shader_pile=True, the whole carpet as a cheap
    bump-mapped surface that matches the loop version's design."""
    m = bpy.data.materials.get(name)
    if m:
        bpy.data.materials.remove(m)
    m, t, b, out = M._new_material(name)
    p, hgt, fleck, seam = _design_sampler(t, img, meta)
    px, py, pz = t.sep(t.texco().outputs["Object"])
    lp = t.voronoi(t.comb(t.mul(px, 1.0 / FLOOR_DEFAULTS["stitch"]), t.mul(py, 1.0 / FLOOR_DEFAULTS["gauge"]), 0.0),
                   scale=1.0, feature="F1", rand=0.3)
    yn, _ = t.white(lp.outputs["Position"])
    x = t.clamp01(t.add(p, t.mul(t.sub(yn, 0.5), 0.85)))
    ramp = t.node("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.interpolation = "CONSTANT"
    while len(cr.elements) < 4:
        cr.elements.new(0.5)
    for el, pos, hx in zip(cr.elements, (0.0, 0.25, 0.5, 0.75), YARNS):
        el.position = pos; el.color = M.srgb(hx)
    t.set(ramp.inputs[0], x)
    col = t.mixc(t.mul(fleck, 0.6), ramp.outputs[0], M.srgb(FLECK))
    loop = t.sub(1.0, t.smooth(lp.outputs["Distance"], 0.15, 0.6))
    if shader_pile:
        col = t.scalec(col, t.mul(t.add(0.72, t.mul(loop, 0.28)), t.add(0.6, t.mul(seam, 0.4))))
        M.P(b, Base_Color=col, Roughness=0.9, Sheen_Weight=0.6, Sheen_Roughness=0.4, Specular_IOR_Level=0.2)
        M.P(b, Normal=t.bump(t.add(t.mul(loop, 0.0012), t.mul(seam, 0.0006))))
    else:
        col = t.scalec(col, 0.45)
        M.P(b, Base_Color=col, Roughness=0.95, Specular_IOR_Level=0.1)
    m.diffuse_color = M.srgb("7d7e7e")
    return m


def build_pile(carpet_poly, z0, arr, meta, material, edge=None, edge_clear=0.0, name="floor.carpet_pile",
               collection=None, **kw):
    """Loop pile as a hair-curves object: one 5-point Catmull-Rom loop per stitch, rows per tile (gauge apart,
    along the tile's tufting direction), heights from the design (multi-level loop) + jitter, lean along the
    tufting direction. Returns the object (None when nothing to grow)."""
    o = dict(FLOOR_DEFAULTS, **kw)
    rng = np.random.default_rng(o["carpet_seed"] + 5)
    dens = max(0.05, float(o["pile_density"]))
    g = o["gauge"] / math.sqrt(dens); s = o["stitch"] / math.sqrt(dens)
    yr = o["yarn_r"] / math.sqrt(dens) ** 0.5
    h0 = o["pile_h"]
    lean = math.tan(math.radians(o["lean_deg"]))
    xs_all, ys_all, dirs = [], [], []
    reg = o["pile_region"]
    for tl in meta["tiles"]:
        tx0, ty0, tw, th = tl["x"], tl["y"], tl["w"], tl["h"]
        if reg and (tx0 > reg[2] or ty0 > reg[3] or tx0 + tw < reg[0] or ty0 + th < reg[1]):
            continue
        rot = tl["rot"] % 2          # tufting along X (0) or Y (1) inside this tile
        along, across = (tw, th) if rot == 0 else (th, tw)
        na = int(along / s); nc = int(across / g)
        if na < 1 or nc < 1:
            continue
        ia, ic = np.meshgrid(np.arange(na), np.arange(nc), indexing="ij")
        a = (ia + 0.5) * (along / na); c = (ic + 0.5) * (across / nc)
        # in a tufted row consecutive stitches alternate slightly (needle wander)
        c = c + (ia % 2 - 0.5) * 0.15 * g
        a = a.ravel(); c = c.ravel()
        if rot == 0:
            x, y = tx0 + a, ty0 + c
        else:
            x, y = tx0 + c, ty0 + a
        xs_all.append(x); ys_all.append(y); dirs.append(np.full(x.shape, rot, np.int8))
    if not xs_all:
        return None
    x = np.concatenate(xs_all); y = np.concatenate(ys_all); rdir = np.concatenate(dirs)
    keep = points_in_polygon(x, y, carpet_poly)
    if reg:
        keep &= (x >= reg[0]) & (x <= reg[2]) & (y >= reg[1]) & (y <= reg[3])
    if edge is not None and edge_clear > 0:
        near = keep.copy()
        d = dist_to_polyline(x[near], y[near], edge)
        kk = np.where(near)[0]
        keep[kk[d < edge_clear]] = False
    x, y, rdir = x[keep], y[keep], rdir[keep]
    n = len(x)
    if n == 0:
        return None
    # design lookup per loop
    bx0, by0 = meta["bbox"][0], meta["bbox"][1]
    pi = np.clip(((x - bx0) / meta["px_m"]).astype(np.int64), 0, meta["nx"] - 1)
    pj = np.clip(((y - by0) / meta["px_m"]).astype(np.int64), 0, meta["ny"] - 1)
    hm = arr[pi, pj, 1]
    h = h0 * (1.0 + o["pile_h_var"] * (hm - 0.5) * 2.0) * (1.0 + rng.normal(0, 0.07, n))
    h = np.clip(h, 0.4 * h0, 1.6 * h0)
    # loop frame: along = tufting dir; jitter positions & yaw a little
    jx = rng.normal(0, 0.12 * s, n); jy = rng.normal(0, 0.12 * g, n)
    yaw = rng.normal(0, 0.25, n) + np.where(rdir == 0, 0.0, math.pi / 2)
    ca, sa = np.cos(yaw), np.sin(yaw)
    half = 0.5 * s * (1.0 + rng.normal(0, 0.08, n))
    # local loop profile (along, up) for 5 points: foot, shoulder, crown, shoulder, foot
    prof_a = np.array([-1.0, -0.78, 0.0, 0.78, 1.0])
    prof_z = np.array([0.0, 0.80, 1.0, 0.80, 0.0])
    bulge = rng.normal(0, 0.25, n)       # crown sideways offset (open, splayed loops)
    A = prof_a[None, :] * half[:, None]
    Z = prof_z[None, :] * h[:, None]
    S = (np.array([0, 0.5, 1.0, 0.5, 0])[None, :] * bulge[:, None] * g * 0.4)
    A = A + lean * Z                      # pile lay
    PX = x[:, None] + jx[:, None] + A * ca[:, None] - S * sa[:, None]
    PY = y[:, None] + jy[:, None] + A * sa[:, None] + S * ca[:, None]
    PZ = z0 + Z - 0.0003
    pos = np.stack([PX, PY, PZ], -1).astype(np.float32).reshape(-1, 3)
    rad = np.tile(np.array([0.9, 1.0, 1.0, 1.0, 0.9], np.float32), n) * np.float32(yr)
    cv = bpy.data.hair_curves.new(name)
    cv.add_curves([5] * n)
    cv.attributes["position"].data.foreach_set("vector", pos.ravel())
    ra = cv.attributes.get("radius") or cv.attributes.new("radius", "FLOAT", "POINT")
    ra.data.foreach_set("value", rad)
    yr_attr = cv.attributes.new("yarn_r", "FLOAT_VECTOR", "CURVE")
    yr_attr.data.foreach_set("vector", rng.random((n, 3), dtype=np.float32).ravel())
    cv.materials.append(material)
    ob = bpy.data.objects.new(name, cv)
    _link(ob, collection)
    ob["loops"] = int(n)
    return ob


# ----------------------------------------------------------------------------------------------------------
# transition strip
# ----------------------------------------------------------------------------------------------------------
def build_reducer(edge, width=0.035, carpet_t=0.007, name="floor.carpet_edge", collection=None, material=None):
    """Swept rubber carpet-to-LVP reducer along the (open) edge polyline, carpet on its LEFT. Profile across
    (from the LVP side, -w/2, to the carpet side, +w/2): feather edge on the LVP, concave ramp, rounded crown
    ~1.5 mm above the carpet pile, short lip down onto the carpet."""
    hw = width / 2
    top = carpet_t + 0.0015
    prof = [(-hw, 0.0002), (-hw * 0.92, 0.0009), (-hw * 0.65, top * 0.42), (-hw * 0.38, top * 0.78),
            (-hw * 0.15, top * 0.96), (0.0, top), (hw * 0.25, top * 0.98), (hw * 0.55, top * 0.9),
            (hw * 0.80, carpet_t * 0.92), (hw, carpet_t * 0.72)]
    E = [Vector((p[0], p[1])) for p in edge]
    n = len(E)
    verts, faces = [], []
    for i in range(n):
        d0 = (E[i] - E[i - 1]).normalized() if i > 0 else None
        d1 = (E[i + 1] - E[i]).normalized() if i < n - 1 else None
        dd = (d0 + d1) if (d0 is not None and d1 is not None) else (d0 if d1 is None else d1)
        dd.normalize()
        nl = Vector((-dd.y, dd.x))
        k = 1.0
        if d0 is not None and d1 is not None:
            k = 1.0 / max(0.5, Vector((-d0.y, d0.x)).dot(nl))
        for (a, z) in prof:
            q = E[i] + nl * a * k
            verts.append((q.x, q.y, z))
    m = len(prof)
    for i in range(n - 1):
        for j in range(m - 1):
            a0 = i * m + j
            faces.append((a0, a0 + 1, a0 + m + 1, a0 + m))
    # bottom + end caps
    for i in range(n - 1):
        faces.append((i * m, (i + 1) * m, (i + 1) * m + m - 1, i * m + m - 1))
    faces.append(tuple(range(m - 1, -1, -1)))
    faces.append(tuple((n - 1) * m + j for j in range(m)))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    me.shade_smooth()
    me.materials.append(material or reducer_material())
    ob = bpy.data.objects.new(name, me)
    _link(ob, collection)
    return ob


def reducer_material(name="carpet_edge_rubber"):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m, t, b, out = M._new_material(name)
    wp = t.texco().outputs["Object"]
    n, _ = t.noise(wp, scale=300.0, detail=3.0)
    dust, _ = t.noise(wp, scale=40.0, detail=3.0, rough=0.6)
    dust = t.mul(t.smooth(dust, 0.55, 0.85), t.value("dust", 0.2))
    col = t.mixc(t.mul(dust, 0.25), M.srgb("0c0c0c"), M.srgb("4a4744"))
    M.P(b, Base_Color=col, Roughness=t.add(0.55, t.add(t.mul(n, 0.12), t.mul(dust, 0.25))),
        Specular_IOR_Level=0.35)
    M.P(b, Normal=t.bump(t.mul(n, 0.00008)))
    m.diffuse_color = M.srgb("141414")
    return m


# ----------------------------------------------------------------------------------------------------------
# public: drop-in replacement for architecture.floor_zones
# ----------------------------------------------------------------------------------------------------------
def floor_zones(outline, carpet_poly=None, carpet_edge=None, edge_w=0.035, carpet_t=0.007, margin=0.12,
                floor_material="lvp_floor_oak", carpet_material="carpet_grey", edge_material="carpet_edge_black",
                name="floor", collection=None, **kw):
    """Same signature/returns as architecture.floor_zones (dict floor, carpet, strip) plus 'pile' and
    'subfloor'. Extra keyword args override FLOOR_DEFAULTS (see module doc). Material-name args are honoured
    when lvp='slab' / pile='shader' would otherwise use the v1 materials."""
    import architecture as ARCH
    o = dict(FLOOR_DEFAULTS, **kw)
    region = ARCH.offset_polygon(outline, margin)
    if carpet_edge and o["smooth_edge"]:
        carpet_poly, carpet_edge = _smooth_carpet(carpet_poly, carpet_edge, o["edge_samples"])
    out = dict(floor=None, carpet=None, strip=None, pile=None, subfloor=None)
    # subfloor (dark, catches nothing visible; closes any gap)
    mb = ARCH.MB()
    mb.prism(region, -0.03, -o["plank_t"] - 0.0002, "metal_black")
    out["subfloor"] = mb.finish(f"{name}.subfloor", collection)
    if o["lvp"] == "planks":
        out["floor"] = build_planks(region, carpet_poly, name=name, collection=collection,
                                    material=lvp_plank_material(angle_deg=o["plank_angle"], plank_w=o["plank_w"]),
                                    **{k: v for k, v in kw.items() if k in FLOOR_DEFAULTS})
    else:
        mb = ARCH.MB()
        mb.prism(region, -0.02, 0.0, floor_material)
        out["floor"] = mb.finish(name, collection)
    if carpet_poly:
        xs = [p[0] for p in carpet_poly]; ys = [p[1] for p in carpet_poly]
        bbox = (min(xs) - 0.01, min(ys) - 0.01, max(xs) + 0.01, max(ys) + 0.01)
        origin = o["tile_origin"] or (min(xs), max(ys))      # tiles start in the wall corner (snap y to top)
        o2 = dict(o, tile_origin=(origin[0], origin[1] - math.ceil((origin[1] - bbox[1]) / o["tile"][1]) * o["tile"][1]))
        img, arr, meta = carpet_design_image(bbox, name=f"{name}.carpet_design",
                                             **{k: v for k, v in o2.items() if k in FLOOR_DEFAULTS})
        loops = o["pile"] == "loops"
        z_back = (carpet_t - o["pile_h"]) if loops else carpet_t
        base_mat = carpet_base_material(img, meta, name=f"{carpet_material}_tile", shader_pile=not loops or bool(o["pile_region"]))
        cb = ARCH.MB()
        cb.prism(carpet_poly, 0.0005, z_back, base_mat)
        out["carpet"] = cb.finish(f"{name}.carpet", collection)
        if loops:
            ym = carpet_yarn_material(img, meta, name=f"{carpet_material}_yarn")
            out["pile"] = build_pile(carpet_poly, z_back, arr, meta, ym, edge=carpet_edge,
                                     edge_clear=edge_w * 0.5 - 0.004, name=f"{name}.carpet_pile",
                                     collection=collection, **{k: v for k, v in o.items() if k in FLOOR_DEFAULTS})
            if o["pile_region"]:
                # outside the grown region the backing acts as the shader-only carpet at full height
                pass
    if carpet_edge:
        out["strip"] = build_reducer(carpet_edge, width=edge_w, carpet_t=carpet_t, name=f"{name}.carpet_edge",
                                     collection=collection, material=reducer_material())
    # curves render settings that suit the pile
    scn = bpy.context.scene
    if hasattr(scn, "cycles_curves"):
        scn.cycles_curves.shape = "THICK"
        scn.cycles_curves.subdivisions = 2
    return out


def install():
    """Make architecture.floor_zones build the v2 floors (build_room / build_room_measured pick it up)."""
    import architecture as ARCH
    if not hasattr(ARCH, "_floor_zones_v1"):
        ARCH._floor_zones_v1 = ARCH.floor_zones
    ARCH.floor_zones = floor_zones
    return floor_zones
