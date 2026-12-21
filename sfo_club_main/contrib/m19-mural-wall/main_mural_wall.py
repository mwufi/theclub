"""M19 mural wall: the long printed mural over the green banquette, south wall of the bar zone (IMG_4996).

An ORIGINAL artwork, generated procedurally by mural_texture.py (contour-line pines, peaks and one bird in green and
ochre on parchment), printed on a matte, linen-embossed commercial wallcovering, hung in 1.37 m drops on a
gypsum wall, and lit by a row of recessed downlights in the soffit that throw scallops down the wall.

    import sys; sys.path[:0] = [".../sfo_club_main/contrib/m19-mural-wall",
                                ".../sfo_club/contrib-q/q2-lighting-physics", ".../sfo_club/lib"]
    import main_mural_wall as MW
    root = MW.build(location=(-21.0, 6.0, 0.0), rotation_z=0.0)      # M0's mural wall, x -21 .. -5.6 at y = 6

Local frame: the wall face is the plane y = 0 and faces +y; the mural runs x = 0 .. length (x = 0 at the WINDOW end
when placed with rotation_z = 0 at (-21, 6, 0)); z is up from the floor. Seen from the room the image reads left to
right from local x = length (the east end) to x = 0, so texture u = 0 is the east end.
Builders take (location, rotation_z, collection, seed, **params) and return the root object (an empty).
"""
import math
import os
import sys

import bpy
import bmesh
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import mural_texture as MT  # noqa: E402

try:
    import lighting_physical as LP
except Exception:   # pragma: no cover - lights are optional
    LP = None

DEFAULTS = dict(
    length=15.4,          # M0: x -21 -> -5.6
    z0=0.30,              # bottom of the printed area (hidden behind the banquette back)
    z1=2.55,              # top of the mural = underside of the soffit
    wall_t=0.12,
    drop_w=1.37,          # wallcovering roll width (54")
    px_mm=1.25,           # texture resolution, mm per pixel (12320 x 1800 for the default wall)
    downlights=True,
    dl_spacing=1.30,
    dl_offset=0.32,       # from the wall face to the downlight centre
    dl_lumens=800.0,
    dl_kelvin=2700.0,
    dl_end_margin=0.55,
    soffit=False,         # context only: M3 owns the real dark venetian-plaster soffit
    soffit_depth=1.6,
    soffit_t=0.06,
)


# ---------------------------------------------------------------------------------------------------------
def texture_paths(tex_dir=None, seed=19, length=15.4, height=2.25, px_mm=1.25, layout=None, force=False):
    """Generate (or reuse) the mural's colour and ink-mask PNGs. Returns (color_path, ink_path)."""
    tex_dir = tex_dir or os.path.join(HERE, "tex")
    tag = f"s{seed}_{length:.2f}x{height:.2f}_{px_mm:g}mm"
    pc = os.path.join(tex_dir, f"m19_mural_{tag}_color.png")
    pi = os.path.join(tex_dir, f"m19_mural_{tag}_ink.png")
    if force or layout is not None or not (os.path.exists(pc) and os.path.exists(pi)):
        MT.generate_files(tex_dir, prefix=f"m19_mural_{tag}", length=length, height=height, px_mm=px_mm,
                          seed=seed, layout=layout)
    return pc, pi


def _img(path, colorspace):
    for im in bpy.data.images:
        if im.filepath and os.path.abspath(bpy.path.abspath(im.filepath)) == os.path.abspath(path):
            return im
    im = bpy.data.images.load(path)
    im.colorspace_settings.name = colorspace
    return im


def mural_material(color_path, ink_path, length, drop_w=1.37, name="m19_mural_wallcovering"):
    """Printed matte wallcovering:
      * base colour = the mural image (UV), ink lines a touch glossier than the paper (ink mask -> roughness)
      * linen emboss: crossed fine waves (1.1 mm pitch) + 0.4 mm noise, object-space metres, bump only
      * butt seams every drop_w along the wall: a hairline groove plus a faint lap shadow
    Params: Value nodes 'param:emboss', 'param:seam', 'param:paper_rough', 'param:ink_rough'."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    N.clear()
    out = N.new("ShaderNodeOutputMaterial")
    out.location = (900, 0)
    bs = N.new("ShaderNodeBsdfPrincipled")
    bs.location = (600, 0)
    L.new(bs.outputs[0], out.inputs[0])

    def val(nm, v, loc):
        n = N.new("ShaderNodeValue")
        n.name = n.label = "param:" + nm
        n.outputs[0].default_value = v
        n.location = loc
        return n.outputs[0]

    uv = N.new("ShaderNodeTexCoord")
    uv.location = (-1400, 0)
    tc = N.new("ShaderNodeTexImage")
    tc.image = _img(color_path, "sRGB")
    tc.interpolation = "Cubic"
    tc.location = (-600, 300)
    ti = N.new("ShaderNodeTexImage")
    ti.image = _img(ink_path, "Non-Color")
    ti.location = (-600, 0)
    L.new(uv.outputs["UV"], tc.inputs[0])
    L.new(uv.outputs["UV"], ti.inputs[0])
    # seams: a faint lap shadow on the colour
    sep = N.new("ShaderNodeSeparateXYZ")
    sep.location = (-1200, -300)
    L.new(uv.outputs["UV"], sep.inputs[0])
    mu = N.new("ShaderNodeMath")
    mu.operation = "MULTIPLY"
    mu.inputs[1].default_value = length / drop_w
    mu.location = (-1000, -300)
    L.new(sep.outputs[0], mu.inputs[0])
    fr = N.new("ShaderNodeMath")
    fr.operation = "PINGPONG"   # distance to the nearest integer, 0..0.5
    fr.inputs[1].default_value = 0.5
    fr.location = (-850, -300)
    L.new(mu.outputs[0], fr.inputs[0])
    sm = N.new("ShaderNodeMapRange")
    sm.location = (-700, -300)
    sm.inputs["From Min"].default_value = 0.0
    sm.inputs["From Max"].default_value = 0.0006 / drop_w    # 0.6 mm wide seam
    sm.inputs["To Min"].default_value = 1.0
    sm.inputs["To Max"].default_value = 0.0
    sm.clamp = True
    L.new(fr.outputs[0], sm.inputs["Value"])
    seam_amt = val("seam", 1.0, (-700, -520))
    seam = N.new("ShaderNodeMath")
    seam.operation = "MULTIPLY"
    seam.location = (-500, -400)
    L.new(sm.outputs[0], seam.inputs[0])
    L.new(seam_amt, seam.inputs[1])
    darken = N.new("ShaderNodeMix")
    darken.data_type = "RGBA"
    darken.blend_type = "MULTIPLY"
    darken.location = (-250, 300)
    darken.inputs["B"].default_value = (0.82, 0.80, 0.78, 1)
    sf = N.new("ShaderNodeMath")
    sf.operation = "MULTIPLY"
    sf.inputs[1].default_value = 0.5
    sf.location = (-350, -400)
    L.new(seam.outputs[0], sf.inputs[0])
    L.new(sf.outputs[0], darken.inputs["Factor"])
    L.new(tc.outputs["Color"], darken.inputs["A"])
    L.new(darken.outputs["Result"], bs.inputs["Base Color"])
    # roughness: paper vs ink
    pr = val("paper_rough", 0.86, (-250, -50))
    ir = val("ink_rough", 0.70, (-250, -150))
    mr = N.new("ShaderNodeMix")
    mr.data_type = "FLOAT"
    mr.location = (0, -50)
    L.new(ti.outputs["Color"], mr.inputs["Factor"])
    L.new(pr, mr.inputs["A"])
    L.new(ir, mr.inputs["B"])
    L.new(mr.outputs["Result"], bs.inputs["Roughness"])
    bs.inputs["Specular IOR Level"].default_value = 0.35
    # linen emboss in object-space metres (the wall's local x along the wall, z up)
    obc = uv.outputs["Object"]
    sep2 = N.new("ShaderNodeSeparateXYZ")
    sep2.location = (-1200, -700)
    L.new(obc, sep2.inputs[0])
    nz = N.new("ShaderNodeTexNoise")
    nz.location = (-1000, -950)
    nz.inputs["Scale"].default_value = 900.0
    nz.inputs["Detail"].default_value = 3.0
    L.new(obc, nz.inputs["Vector"])

    def wave(src, loc):
        w = N.new("ShaderNodeTexWave")
        w.wave_type = "BANDS"
        w.bands_direction = "X"
        w.location = loc
        w.inputs["Scale"].default_value = 1.0 / 0.0011     # 1.1 mm pitch (X of a 1-D vector)
        w.inputs["Distortion"].default_value = 2.0
        w.inputs["Detail"].default_value = 1.0
        cmb = N.new("ShaderNodeCombineXYZ")
        cmb.location = (loc[0] - 180, loc[1])
        L.new(src, cmb.inputs[0])
        L.new(cmb.outputs[0], w.inputs["Vector"])
        return w.outputs["Fac"]
    wu = wave(sep2.outputs["X"], (-800, -650))
    wv = wave(sep2.outputs["Z"], (-800, -800))
    mx = N.new("ShaderNodeMath")
    mx.operation = "MAXIMUM"
    mx.location = (-600, -700)
    L.new(wu, mx.inputs[0])
    L.new(wv, mx.inputs[1])
    ad = N.new("ShaderNodeMath")
    ad.operation = "MULTIPLY_ADD"
    ad.location = (-450, -750)
    ad.inputs[1].default_value = 0.6
    L.new(nz.outputs["Fac"], ad.inputs[0])
    L.new(mx.outputs[0], ad.inputs[2])
    emb = val("emboss", 1.0, (-450, -950))
    bump = N.new("ShaderNodeBump")
    bump.location = (300, -600)
    bump.inputs["Distance"].default_value = 0.00012
    L.new(emb, bump.inputs["Strength"])
    sub = N.new("ShaderNodeMath")
    sub.operation = "SUBTRACT"
    sub.location = (100, -700)
    L.new(ad.outputs[0], sub.inputs[0])
    sk = N.new("ShaderNodeMath")
    sk.operation = "MULTIPLY"
    sk.inputs[1].default_value = 3.0
    sk.location = (-50, -850)
    L.new(seam.outputs[0], sk.inputs[0])
    L.new(sk.outputs[0], sub.inputs[1])
    L.new(sub.outputs[0], bump.inputs["Height"])
    L.new(bump.outputs["Normal"], bs.inputs["Normal"])
    return m


def _flat(name, color, rough):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    return m


def _box(name, x0, x1, y0, y1, z0, z1, mat, coll, parent):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, z)) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        bm.faces.new([vs[i] for i in f])
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    ob.parent = parent
    return ob


def _mural_sheet(name, length, z0, z1, mat, coll, parent, drop_w):
    """The printed sheet: one quad strip per drop (real seams in the mesh), 0.5 mm proud of the wall, UV 0..1."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    xs = [0.0]
    while xs[-1] + drop_w < length - 1e-6:
        xs.append(xs[-1] + drop_w)
    xs.append(length)
    y = 0.0005
    for i in range(len(xs) - 1):
        a, b = xs[i], xs[i + 1]
        v = [bm.verts.new(p) for p in ((a, y, z0), (b, y, z0), (b, y, z1), (a, y, z1))]
        f = bm.faces.new(v)
        for lp, (uu, vv) in zip(f.loops, ((a, 0), (b, 0), (b, 1), (a, 1))):
            lp[uvl].uv = (1.0 - uu / length, vv)   # seen from the room (+y), image left = local +x end
    bm.normal_update()
    for f in bm.faces:
        if f.normal.y < 0:
            f.normal_flip()
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    ob.parent = parent
    return ob


def downlight_positions(length, spacing=1.30, offset=0.32, end_margin=0.55):
    """Local (x, y) of the soffit downlights: evenly spaced, centred, end_margin from each end."""
    n = max(int((length - 2 * end_margin) / spacing) + 1, 1)
    sp = (length - 2 * end_margin) / max(n - 1, 1)
    return [(end_margin + i * sp, offset) for i in range(n)]


def _soffit(name, length, z, depth, t, holes, mat, coll, parent, hole_r=0.047):
    """Context-only soffit slab with real holes for the downlights (M3 builds the finished one)."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(length, depth, t), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(length / 2, depth / 2, z + t / 2), verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    ob.parent = parent
    if holes:
        cm = bpy.data.meshes.new(name + "_cut")
        bm = bmesh.new()
        for (hx, hy) in holes:
            r = bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=hole_r, radius2=hole_r, depth=t * 3)
            bmesh.ops.translate(bm, vec=(hx, hy, z + t / 2), verts=r["verts"])
        bm.to_mesh(cm)
        bm.free()
        cut = bpy.data.objects.new(name + "_cut", cm)
        coll.objects.link(cut)
        mod = ob.modifiers.new("holes", "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.solver = "EXACT"
        mod.object = cut
        cut.hide_render = True
        cut.hide_viewport = True
        cut.parent = parent
    return ob


def build(location=(-21.0, 6.0, 0.0), rotation_z=0.0, collection=None, seed=19, name="m19_mural_wall",
          tex_dir=None, layout=None, **params):
    """Build the mural wall. Returns the root empty. params: see DEFAULTS."""
    p = dict(DEFAULTS)
    p.update(params)
    coll = collection or bpy.context.scene.collection
    root = bpy.data.objects.new(name, None)
    root.empty_display_type = "PLAIN_AXES"
    coll.objects.link(root)
    root.location = location
    root.rotation_euler = (0, 0, rotation_z)
    L, z0, z1 = p["length"], p["z0"], p["z1"]
    pc, pi = texture_paths(tex_dir, seed, L, z1 - z0, p["px_mm"], layout)
    mat = mural_material(pc, pi, L, p["drop_w"])
    gyp = _flat("m19_gypsum_paint", (0.62, 0.58, 0.52), 0.9)
    _box(name + "_wall", 0.0, L, -p["wall_t"], 0.0, 0.0, z1 + 0.25, gyp, coll, root)
    sheet = _mural_sheet(name + "_print", L, z0, z1, mat, coll, root, p["drop_w"])
    root["m19_texture"] = pc
    holes = downlight_positions(L, p["dl_spacing"], p["dl_offset"], p["dl_end_margin"]) if p["downlights"] else []
    if p["soffit"]:
        plaster = _flat("m19_soffit_proxy", (0.06, 0.045, 0.035), 0.45)
        _soffit(name + "_soffit_proxy", L, z1, p["soffit_depth"], p["soffit_t"], holes, plaster, coll, root)
    if p["downlights"] and LP is not None:
        for k, (hx, hy) in enumerate(holes):
            # built in the wall's local frame, then parented (identity parent inverse) -> follows the root
            d = LP.downlight_fixture((hx, hy, z1), lumens=p["dl_lumens"], kelvin=p["dl_kelvin"],
                                     name=f"{name}_dl{k:02d}", collection=coll)
            for ob in (d["light"], d["trim"], d["lens"]):
                ob.parent = root
    return root
