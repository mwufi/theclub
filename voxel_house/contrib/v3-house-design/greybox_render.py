"""Clay/grey-box renders of every camera in layout/house.json (stand-in geometry, not V1's builder).
/opt/bvenv/bin/python greybox_render.py layout/house.json previews/ [res_x] [spp] [cam_name ...]"""
import json, math, sys, os
import bpy, bmesh
from mathutils import Vector, Matrix

src, out = sys.argv[1], sys.argv[2]
RES = int(sys.argv[3]) if len(sys.argv) > 3 else 960
SPP = int(sys.argv[4]) if len(sys.argv) > 4 else 32
ONLY = sys.argv[5:]
d = json.load(open(src))
X, Y, Z = d["size"]
pal = d["palette"]

COL = {"oak_planks": (196, 152, 98), "dark_planks": (98, 66, 42), "oak_log": (140, 100, 60),
       "stone_rough": (128, 124, 116), "stone_smooth": (196, 190, 176), "stone_carved": (214, 200, 170),
       "brick": (160, 78, 58), "clay_tile": (190, 110, 70), "quartz": (236, 234, 228), "wool_white": (240, 240, 240),
       "wool_grey": (150, 150, 155), "moss_block": (90, 120, 60), "leaves": (60, 110, 50),
       "packed_earth": (120, 90, 60), "iron": (40, 40, 44), "lantern": (255, 200, 90), "hearth": (255, 110, 30)}
CLAY = (0.55, 0.55, 0.53)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
mats = {}


def lin(c):
    return tuple(((v / 255) ** 2.2) for v in c)


def mat(name):
    if name in mats:
        return mats[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    if name == "glass":
        b.inputs["Transmission Weight"].default_value = 1.0
        b.inputs["Roughness"].default_value = 0.0
        b.inputs["IOR"].default_value = 1.5
    elif name == "hearth":
        b.inputs["Base Color"].default_value = (0.02, 0.02, 0.02, 1)
        b.inputs["Emission Color"].default_value = (1.0, 0.35, 0.08, 1)
        b.inputs["Emission Strength"].default_value = 25.0
    elif name == "prop":
        b.inputs["Base Color"].default_value = (0.75, 0.75, 0.73, 1)
        b.inputs["Roughness"].default_value = 0.6
    elif name == "propv4":
        b.inputs["Base Color"].default_value = (0.42, 0.47, 0.55, 1)
        b.inputs["Roughness"].default_value = 0.6
    else:   # muted tint of the block colour over clay so the layout reads
        c = lin(COL.get(name, (180, 180, 180)))
        b.inputs["Base Color"].default_value = tuple(0.5 * a + 0.5 * cc for a, cc in zip(CLAY, c)) + (1,)
        b.inputs["Roughness"].default_value = 0.85
    mats[name] = m
    return m


def cell(i, j, k):
    if 0 <= i < X and 0 <= j < Y and 0 <= k < Z:
        return pal[d["layers"][k][j][i]]
    return "air"


OPEN = {"air", "glass", "leaves", "lantern"}
FACES = [((1, 0, 0), [(1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)]), ((-1, 0, 0), [(0, 1, 0), (0, 0, 0), (0, 0, 1), (0, 1, 1)]),
         ((0, 1, 0), [(1, 1, 0), (0, 1, 0), (0, 1, 1), (1, 1, 1)]), ((0, -1, 0), [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)]),
         ((0, 0, 1), [(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]), ((0, 0, -1), [(0, 1, 0), (1, 1, 0), (1, 0, 0), (0, 0, 0)])]
by_type = {}
for k in range(Z):
    for j in range(Y):
        for i in range(X):
            t = cell(i, j, k)
            if t == "air":
                continue
            for n, quad in FACES:
                nb = cell(i + n[0], j + n[1], k + n[2])
                if t == "glass":
                    if nb == "glass":
                        continue
                elif nb not in OPEN:
                    continue
                by_type.setdefault(t, []).append([(i + a, j + b, k + c) for a, b, c in quad])
for t, quads in by_type.items():
    verts, faces = [], []
    for q in quads:
        faces.append(list(range(len(verts), len(verts) + 4)))
        verts += q
    me = bpy.data.meshes.new("blk_" + t)
    me.from_pydata(verts, [], faces)
    me.materials.append(mat(t))
    ob = bpy.data.objects.new("blk_" + t, me)
    sc.collection.objects.link(ob)


def add_box(name, lo, hi, m, rot_z=0.0, pivot=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    ob = bpy.data.objects.new(name, me)
    S = Matrix.Diagonal([h - l for l, h in zip(lo, hi)] + [1.0])
    M = Matrix.Translation([(l + h) / 2 for l, h in zip(lo, hi)]) @ S
    if rot_z and pivot is not None:
        p = Vector(pivot)
        M = Matrix.Translation(p) @ Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Translation(-p) @ M
    ob.matrix_world = M
    me.materials.append(m)
    sc.collection.objects.link(ob)
    return ob


# sub-blocks
for s in d["subblocks"]:
    i, j, k = s["at"]
    m = mat(s["block"])
    t = s["type"]
    if t == "slab":
        z0 = k + (0.5 if s.get("half") == "top" else 0.0)
        add_box("slab", (i, j, z0), (i + 1, j + 1, z0 + 0.5), m)
    elif t == "stair":
        add_box("stair_lo", (i, j, k), (i + 1, j + 1, k + 0.5), m)
        f = s.get("facing", "+x")
        lo, hi = [i, j, k + 0.5], [i + 1, j + 1, k + 1]
        ax = "xyz".index(f[1])
        if f[0] == "+":
            lo[ax] += 0.5
        else:
            hi[ax] -= 0.5
        add_box("stair_hi", lo, hi, m)
    elif t == "pane":
        f, a = s.get("facing", "+y"), s.get("align", "")
        ax = "xyz".index(f[1])
        lo, hi = [i, j, k], [i + 1, j + 1, k + 1]
        th = 0.0625
        if a.startswith("-"):
            hi[ax] = lo[ax] + th
        elif a.startswith("+"):
            lo[ax] = hi[ax] - th
        else:
            lo[ax] += 0.5 - th / 2; hi[ax] = lo[ax] + th
        add_box("pane", lo, hi, m)
    elif t == "post":
        ax = s.get("axis", "z")
        L = s.get("length", 1)
        lo, hi = [i + 0.375, j + 0.375, k + 0.375], [i + 0.625, j + 0.625, k + 0.625]
        a = "xyz".index(ax)
        lo[a] = [i, j, k][a]; hi[a] = lo[a] + L
        for al in s.get("align", "").split(","):
            if len(al) == 2:
                b = "xyz".index(al[1]); base = [i, j, k][b]
                if al[0] == "-":
                    lo[b], hi[b] = base, base + 0.25
                else:
                    lo[b], hi[b] = base + 0.75, base + 1
        add_box("post", lo, hi, m)
    elif t == "fence":
        ax = s.get("axis", "x")
        c = (j + 0.5) if ax == "x" else (i + 0.5)
        if s.get("align") == "-y":
            c = j + 0.06
        for z0, z1 in ((k + 0.88, k + 1.0), (k + 0.45, k + 0.53)):
            if ax == "x":
                add_box("rail", (i, c - 0.04, z0), (i + 1, c + 0.04, z1), m)
            else:
                add_box("rail", (c - 0.04, j, z0), (c + 0.04, j + 1, z1), m)
        if ax == "x":
            add_box("fpost", (i, c - 0.05, k), (i + 0.1, c + 0.05, k + 1.0), m)
        else:
            add_box("fpost", (c - 0.05, j, k), (c + 0.05, j + 0.1, k + 1.0), m)

# prop proxies: (w, d, h) bottom-centre, front -Y; wall-mounted ones extend -Y from the origin
DIMS = {"block_table": (2.0, 1.0, 0.75), "block_bench": (2.0, 0.375, 0.44), "block_chair": (0.5, 0.5, 0.94),
        "block_stool": (0.375, 0.375, 0.5), "block_bed": (1.0, 2.0, 0.6), "block_bookshelf": (1.0, 0.375, 2.0),
        "block_chest": (0.875, 0.5625, 0.5625), "block_workbench": (2.0, 0.75, 0.875), "block_rug": (2.0, 3.0, 0.015),
        "block_planter": (0.5, 0.5, 0.5), "potted_fern": (0.6, 0.6, 0.6), "vase_ceramic": (0.14, 0.14, 0.2),
        "stacked_stones_decor": (0.1, 0.1, 0.16), "book_stack": (0.26, 0.2, 0.09), "small_framed_art": (0.22, 0.03, 0.34),
        "framed_print": (0.75, 0.035, 0.75), "water_glass": (0.07, 0.07, 0.12), "glass_votive_smoke": (0.066, 0.066, 0.075),
        "decor_bowl_amber": (0.19, 0.19, 0.045)}
for p in d["props"]:
    a, prm = p["asset"], p.get("params", {})
    w, dd, h = DIMS.get(a, (0.3, 0.3, 0.3))
    w, dd, h = prm.get("w", w), prm.get("d", dd), prm.get("h", h)
    if a == "block_bed" and prm.get("w", 1.0) >= 2.0:
        dd = 2.0
    if a == "block_planter" and prm.get("size"):
        w = dd = h = prm["size"]
    if a in ("framed_print",):
        w = h = prm.get("size", 0.75)
    if a == "potted_fern":
        h = prm.get("pot_height", 0.25) + 0.35
    x, y, z = p["at"]
    yc = y - dd / 2 if a in ("framed_print",) else y
    add_box(a, (x - w / 2, yc - dd / 2, z), (x + w / 2, yc + dd / 2, z + h),
            mat("propv4" if a.startswith("block_") else "prop"), p.get("rot_z", 0.0), (x, y, z))

# lights: warm points at lanterns, area glow at the hearth
for L in d["lights"]:
    x, y, z = L["at"]
    if L["kind"] == "hearth":
        ld = bpy.data.lights.new("hearth", "POINT"); ld.energy = 600; ld.color = (1.0, 0.45, 0.15)
        ld.shadow_soft_size = 0.3
        pos = (x + 0.3, y, z + 0.3)
    else:
        ld = bpy.data.lights.new("lantern", "POINT"); ld.energy = 25; ld.color = (1.0, 0.68, 0.38)
        ld.shadow_soft_size = 0.06
        pos = (x, y, z + 0.2)
    ob = bpy.data.objects.new(ld.name, ld); ob.location = pos; sc.collection.objects.link(ob)

# daylight: sun from the south-east, sky-blue world, ground plane outside
sun = bpy.data.lights.new("sun", "SUN"); sun.energy = 4.0; sun.angle = math.radians(0.53)
sun.color = (1.0, 0.95, 0.88)
so = bpy.data.objects.new("sun", sun)
dirv = Vector((-0.45, 0.8, -0.55)).normalized()          # light travels north-west and down
so.rotation_euler = (-dirv).to_track_quat("Z", "Y").to_euler()
sc.collection.objects.link(so)
w = bpy.data.worlds.new("w"); w.use_nodes = True
bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0.45, 0.6, 0.85, 1); bg.inputs[1].default_value = 1.2
sc.world = w
add_box("ground", (-60, -60, 0.9), (60, 60, 0.98), mat("packed_earth"))

r = sc.render
r.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = SPP
sc.cycles.use_adaptive_sampling = True; sc.cycles.use_denoising = True
sc.cycles.use_light_tree = True; sc.cycles.max_bounces = 8; sc.cycles.sample_clamp_indirect = 10
r.resolution_x, r.resolution_y = RES, int(RES * 0.625)
r.threads_mode = "FIXED"; r.threads = 4
sc.view_settings.view_transform = "AgX"; sc.view_settings.exposure = 0.8
os.makedirs(out, exist_ok=True)
for c in d["cameras"]:
    if ONLY and c["name"] not in ONLY:
        continue
    cd = bpy.data.cameras.new(c["name"]); cd.lens = c["lens_mm"]; cd.sensor_width = 36; cd.clip_start = 0.05
    co = bpy.data.objects.new(c["name"], cd); sc.collection.objects.link(co)
    co.location = c["loc"]
    co.rotation_euler = (Vector(c["look_at"]) - Vector(c["loc"])).to_track_quat("-Z", "Y").to_euler()
    sc.camera = co
    r.filepath = os.path.join(out, f"greybox_{c['name']}.png")
    bpy.ops.render.render(write_still=True)
    print("rendered", r.filepath, flush=True)
