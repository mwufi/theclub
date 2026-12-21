"""Render M21 previews. usage: python render_views.py <view> [res_x] [samples] [exposure]
views: context (camera matched to IMG_4990), hero (3/4 close-up), macro (joint close-up), elev (ortho front)
Proxy dressing (NOT part of M21): simple book blocks in some boxes and a quick Boston-fern crown in the trough,
so the boxes read at photo scale. M22 (objets) and M20 (fern crown) do the real ones."""
import sys, math, time, random
HERE = "/home/user/m21"
sys.path[:0] = [HERE, HERE + "/lib", HERE + "/ctx"]
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix
bpy.ops.wm.read_factory_settings(use_empty=True)
import materials as M
import lighting_physical as LP
import main_cube_bookcase as CB

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
view = argv[0] if argv else "context"
resx = int(argv[1]) if len(argv) > 1 else 1200
spp = int(argv[2]) if len(argv) > 2 else 128
expo = float(argv[3]) if len(argv) > 3 and argv[3] not in ("noferns",) else None
ferns = "noferns" not in argv
sc = bpy.context.scene
coll = sc.collection

place = CB.plan_placement()
root = CB.build(seed=21, **place)
bpy.context.view_layer.update()


def box(name, x0, x1, y0, y1, z0, z1, mat, parent=None):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = x0 + (v.co.x + 0.5) * (x1 - x0)
        v.co.y = y0 + (v.co.y + 0.5) * (y1 - y0)
        v.co.z = z0 + (v.co.z + 0.5) * (z1 - z0)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.0015, segments=2, affect="EDGES", clamp_overlap=True)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    for pl in me.polygons:
        pl.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if parent is not None:
        ob.parent = parent
    return ob


def flat(name, hexc, rough, metal=0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m, t, b, out = M._new_material(name)
    M.P(b, Base_Color=M.srgb(hexc), Roughness=rough, Metallic=metal)
    return m


# ---- proxy books (parented to the bookcase root, in its local frame) --------------------------------------
rng = random.Random(4)
covers = ["e9e2d2", "d9d0bd", "5d6b55", "3f4c3c", "8a2f24", "c9b48a", "2b2b2b", "e2dccd", "6f7f68", "b9a27a"]
cm = [flat(f"proxy_cover_{c}", c, 0.55) for c in covers]
pages = flat("proxy_pages", "e8e0cc", 0.8)
for s in __import__("json").loads(root["cells"]):
    if rng.random() < 0.3:
        continue
    x0, x1, z, h, yb = s["x0"], s["x1"], s["z"], s["h"], s["y_back"]
    w = x1 - x0
    if rng.random() < 0.55 and h > 0.28:
        # an upright row of books against one side
        n = rng.randint(4, 9)
        x = x0 + 0.01 if rng.random() < 0.5 else x1 - 0.01 - n * 0.032
        for k in range(n):
            bw = rng.uniform(0.018, 0.04)
            bh = min(h - 0.03, rng.uniform(0.2, 0.27))
            bd = rng.uniform(0.14, 0.19)
            box("proxy_book", x, x + bw, yb - bd - 0.01, yb - 0.01, z, z + bh, rng.choice(cm), root)
            x += bw + 0.0015
    else:
        # a flat stack
        n = rng.randint(2, 6)
        zz = z
        cxm = rng.uniform(x0 + 0.13, x1 - 0.13) if w > 0.3 else (x0 + x1) / 2
        for k in range(n):
            bw, bt, bd = rng.uniform(0.15, 0.24), rng.uniform(0.015, 0.035), rng.uniform(0.11, 0.17)
            dx = rng.uniform(-0.01, 0.01)
            box("proxy_book", cxm - bw / 2 + dx, cxm + bw / 2 + dx, yb - bd - 0.05, yb - 0.05, zz, zz + bt,
                rng.choice(cm), root)
            zz += bt

# ---- proxy fern crown ---------------------------------------------------------------------------------------
if ferns:
    import plants_real as PR
    PR.install()

    class _NoVessel:
        rim_z, in_r = 0.0, 0.0

        def collide(self, P, m):
            return P

    tr = __import__("json").loads(root["trough_json"])
    acc = PR.Acc()
    frng = random.Random(7)
    L = tr["x1"] - tr["x0"]
    nf = int(L * 140)
    for i in range(nf):
        x = tr["x0"] + 0.04 + (L - 0.08) * frng.random()
        y = tr["y0"] + 0.03 + (tr["y1"] - tr["y0"] - 0.06) * frng.random()
        a = frng.choice((-math.pi / 2, math.pi / 2, 0.0, math.pi)) + frng.gauss(0, 0.6)
        base = np.array([x, y, tr["soil_z"]])
        Lf = frng.uniform(0.28, 0.5)
        outer = frng.random() < 0.6
        turn = math.radians(frng.uniform(30, 70) if outer else frng.uniform(5, 30))
        alpha = frng.uniform(5, 12) if outer else frng.uniform(2, 5)
        PR.nephrolepis_frond(acc, frng, base, a, Lf, math.radians(frng.uniform(70, 88)), turn, alpha, _NoVessel(),
                             None, frng.random(), 1, twist=frng.uniform(-0.6, 0.6))
    fob = acc.finish("proxy_fern_crown", root)
    fob.parent = root

# ---- room context --------------------------------------------------------------------------------------------
floor = box("floor", -16, -2, 4, 20, -0.05, 0.0, flat("floor_dark", "2a2d28", 0.7))
sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
bg = sc.world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (0.85, 0.72, 0.58, 1)
bg.inputs[1].default_value = 0.05
if view == "context":
    try:
        import main_columns as MC
        MC.build_tile_column(location=(-8.2, 13.7, 0.0), rotation_z=0.0, collection=coll, seed=1)
    except Exception as e:
        print("column failed", e)
    try:
        import main_coffered_ceiling as CC
        cr = CC.coffered_ceiling(location=(-12.0, 12.0, 0.0), rotation_z=0.0, collection=coll, seed=7, nx=5, ny=8,
                                 pitch=(2.15, 1.15), z0=2.9, ceiling_z=3.2)
    except Exception as e:
        print("coffers failed", e)
        box("ceiling", -16, -2, 4, 20, 3.0, 3.05, flat("ceil", "c9a070", 0.6))
    # the star room beyond (bright, out of focus): a pale ceiling at 3.45 + a warm wall far away
    sm, st, sb, _ = M._new_material("star_glow")
    M.P(sb, Base_Color=(0.6, 0.58, 0.55, 1), Emission_Color=(1.0, 0.86, 0.7, 1), Emission_Strength=1.2)
    box("star_ceiling", -8.0, 6.0, 0.0, 22.0, 3.45, 3.5, sm)
    box("far_wall", 6.0, 6.2, 0.0, 22.0, 0.0, 3.45, M.get("drywall_white"))
    for k in range(6):
        ld = bpy.data.lights.new(f"star{k}", "AREA")
        ld.size = 3.0
        ld.energy = 900
        ld.color = (1.0, 0.82, 0.62)
        lo = bpy.data.objects.new(f"star{k}", ld)
        coll.objects.link(lo)
        lo.location = (-3.0 + (k % 2) * 4.0, 6.0 + (k // 2) * 5.0, 3.4)
# warm key from the coffer zone above the camera side + soft fill
for i, (loc, en, sz) in enumerate((((-10.6, 11.2, 2.85), 80, 1.6), ((-10.6, 13.2, 2.85), 70, 1.6),
                                    ((-10.6, 9.0, 2.85), 70, 1.6), ((-11.8, 11.0, 1.4), 60, 3.0))):
    ld = bpy.data.lights.new(f"key{i}", "AREA")
    ld.size = sz
    ld.energy = en
    ld.color = (1.0, 0.78, 0.55)
    lo = bpy.data.objects.new(f"key{i}", ld)
    coll.objects.link(lo)
    lo.location = loc
    lo.rotation_euler = (0.0, math.radians(-35 if i < 3 else -90), 0.0)

# ---- camera --------------------------------------------------------------------------------------------------
cam = bpy.data.cameras.new("cam")
co = bpy.data.objects.new("cam", cam)
coll.objects.link(co)
sc.camera = co
cam.sensor_fit = "HORIZONTAL"
cam.sensor_width = 36.0
resy = int(resx * 0.75)


def look(loc, tgt, lens):
    co.location = loc
    d = Vector(tgt) - Vector(loc)
    co.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam.lens = lens


def W(xl, yl, zl):
    return tuple(root.matrix_world @ Vector((xl, yl, zl)))


if view == "context":
    R = np.load(HERE + "/ctx/IMG_4990_R.npy")
    C = np.load(HERE + "/ctx/IMG_4990_C_m21.npy")
    right, down, fwd = R[:, 0], R[:, 1], R[:, 2]
    rot = Matrix(((right[0], -down[0], -fwd[0]), (right[1], -down[1], -fwd[1]), (right[2], -down[2], -fwd[2])))
    co.matrix_world = Matrix.Translation(Vector(C)) @ rot.to_4x4()
    cam.lens = 36.0 * 1787 / 2576
elif view == "hero":
    look(W(2.25, -1.25, 1.05), W(1.65, 0.0, 0.85), 40.0)
elif view == "macro":
    look(W(1.55, -0.42, 0.98), W(1.42, 0.05, 0.90), 55.0)
elif view == "elev":
    look(W(2.081, -10.0, 0.92), W(2.081, 0.0, 0.92), 50.0)
    cam.type = "ORTHO"
    cam.ortho_scale = 4.4
    resy = int(resx * 2.0 / 4.4)
LP.setup_render_physical(sc, "final", resolution=(resx, resy))
sc.cycles.samples = spp
sc.cycles.adaptive_threshold = 0.02
if view not in ("elev",):
    try:
        LP.physical_camera(co, lens_mm=cam.lens, focus="auto")
    except Exception as e:
        print("physcam", e)
    if view == "context":
        cam.dof.use_dof = False
vs = sc.view_settings
vs.use_white_balance = True
vs.white_balance_temperature = float(__import__("os").environ.get("M21_WB", "3900"))
vs.white_balance_tint = -10.0
vs.exposure = expo if expo is not None else 0.4
sc.render.compositor_device = "CPU"
sc.render.image_settings.file_format = "PNG"
sc.render.filepath = f"{HERE}/out/render_{view}.png"
t = time.time()
bpy.ops.render.render(write_still=True)
print("render s", round(time.time() - t, 1))
