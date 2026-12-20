"""Voxel house integrator: layout -> blocks -> materials -> props -> lights -> cameras -> renders.
Uses contrib pieces when present (V1 blocks, V2 materials, V3 layout, V4 furniture, V5 lighting, V6 exterior),
otherwise built-in stand-ins.  /opt/bvenv/bin/python assemble.py [--render cam|all] [--res 960] [--samples 48]"""
import sys, os, json, math, argparse, importlib, time
import bpy, bmesh
from mathutils import Vector

LIB = os.environ.get("SFO_LIB", "/home/claude/lib")
VH = os.environ.get("VH", "/mnt/project-files/voxel_house")
sys.path.insert(0, LIB)
import materials as M, lighting as L

GAPS = []  # (area, note) collected while assembling
def gap(area, note):
    if (area, note) not in GAPS: GAPS.append((area, note)); print("GAP:", area, "-", note)

def try_import(piece, module):
    d = os.path.join(VH, "contrib", piece)
    if os.path.exists(os.path.join(d, module + ".py")):
        sys.path.insert(0, d)
        try:
            return importlib.import_module(module)
        except Exception as e:
            print("import failed", piece, e)
    return None

# ---------------- layout ----------------
def standin_layout():
    X, Y, Z = 14, 10, 7
    pal = {".": "air", "S": "stone_rough", "P": "oak_planks", "D": "dark_planks", "L": "oak_log",
           "G": "glass", "H": "hearth", "B": "brick", "s": "stone_smooth"}
    layers = []
    for k in range(Z):
        rows = []
        for j in range(Y):
            r = ""
            for i in range(X):
                edge = i in (0, X-1) or j in (0, Y-1)
                corner = i in (0, X-1) and j in (0, Y-1)
                c = "."
                if k == 0: c = "D"                       # floor slab
                elif k == 6: c = "P" if not edge else "L"  # ceiling
                elif corner: c = "L"
                elif edge:
                    c = "S" if k == 1 else "P"
                    if k == 5: c = "L"                  # top beam ring
                    if j == 0 and 2 <= i <= 11 and 1 <= k <= 4: c = "G"  # window wall
                    if j == 0 and i in (5, 8) and 1 <= k <= 4: c = "L"   # mullion posts
                    if i == X-1 and 3 <= j <= 6 and k <= 4: c = "s"      # hearth wall
                    if i == 0 and j == 5 and k in (1, 2): c = "."        # door
                if i == X-2 and 4 <= j <= 5 and k == 1: c = "H"
                if i == X-2 and j in (3, 6) and 1 <= k <= 4: c = "B"
                if i == X-2 and 3 <= j <= 6 and k == 3: c = "s"
                r += c
            rows.append(r)
        layers.append(rows)
    inv = {v: k for k, v in pal.items()}
    return {"size": [X, Y, Z], "palette": pal, "layers": layers, "subblocks": [], "props": [
                {"asset": "potted_fern", "at": [2.0, 7.5, 1.0]}, {"asset": "book_stack", "at": [11.5, 3.5, 4.02]}],
            "lights": [{"kind": "hearth", "at": [12.5, 5.0, 1.3]}],
            "cameras": [{"name": "cam_wide", "loc": [1.6, 8.6, 2.6], "look_at": [9.5, 3.0, 2.2], "lens_mm": 20},
                        {"name": "cam_hearth", "loc": [8.5, 5.0, 2.0], "look_at": [13.0, 5.0, 2.0], "lens_mm": 28}]}

def load_layout():
    p = os.path.join(VH, "contrib/v3-house-design/layout/house.json")
    if os.path.exists(p):
        return json.load(open(p)), "V3"
    return standin_layout(), "stand-in"

# ---------------- materials ----------------
STANDIN_MATS = {"oak_planks": "lvp_floor_oak", "dark_planks": "wood_desk_walnut", "oak_log": "wood_cabinet_oak",
    "stone_rough": "stone_tile_sculpted", "stone_smooth": "quartz_white", "stone_carved": "stone_tile_sculpted",
    "quartz": "quartz_white", "wool_white": "carpet_grey", "wool_grey": "carpet_grey", "glass": "glass_clear",
    "moss_block": "moss_preserved", "leaves": "plant_leaf", "iron": "metal_black", "lantern": "led_warm_emission"}
_flat = {"brick": (0.42, 0.16, 0.10), "clay_tile": (0.55, 0.25, 0.14), "packed_earth": (0.25, 0.17, 0.10),
         "hearth": (0.05, 0.04, 0.035)}
V2 = None
def block_material(bid):
    if V2 is not None:
        try: return V2.get(bid)
        except Exception as e: print("V2 get failed", bid, e)
    if bid in STANDIN_MATS: return M.get(STANDIN_MATS[bid])
    gap("materials", f"no library material for block '{bid}' (flat stand-in used)")
    m = bpy.data.materials.get("standin_" + bid) or bpy.data.materials.new("standin_" + bid)
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*_flat.get(bid, (0.5, 0.5, 0.5)), 1)
    return m

# ---------------- blocks (stand-in builder) ----------------
NONCULL = {"glass", "leaves", "lantern"}
def standin_build(layout, coll):
    X, Y, Z = layout["size"]; pal = layout["palette"]
    grid = {}
    for k, layer in enumerate(layout["layers"]):
        for j, row in enumerate(layer):
            for i, ch in enumerate(row):
                b = pal.get(ch, "air")
                if b != "air": grid[(i, j, k)] = b
    by = {}
    for p, b in grid.items(): by.setdefault(b, []).append(p)
    dirs = [((1,0,0),), ((-1,0,0),), ((0,1,0),), ((0,-1,0),), ((0,0,1),), ((0,0,-1),)]
    objs = []
    for b, cells in by.items():
        bm = bmesh.new()
        for (i, j, k) in cells:
            for (d,) in dirs:
                n = (i+d[0], j+d[1], k+d[2])
                nb = grid.get(n)
                if nb and nb not in NONCULL and not (b in NONCULL and nb == b) : continue
                if nb == b and b in NONCULL: continue
                ax = [a for a in range(3) if d[a] != 0][0]; s = d[ax]
                o = [i, j, k]; o[ax] += 1 if s > 0 else 0
                u, v = [a for a in range(3) if a != ax]
                quad = []
                for du, dv in ((0,0),(1,0),(1,1),(0,1)):
                    c = list(o); c[u] += du; c[v] += dv; quad.append(bm.verts.new(c))
                f = bm.faces.new(quad)
                f.normal_update()
                if f.normal[ax] * s < 0: f.normal_flip()
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        me = bpy.data.meshes.new("blk_" + b); bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new("blk_" + b, me); coll.objects.link(ob)
        ob.data.materials.append(block_material(b))
        if b != "glass":
            bv = ob.modifiers.new("bevel", "BEVEL"); bv.width = 0.006; bv.segments = 2; bv.limit_method = "ANGLE"
        objs.append(ob)
    gap("blocks", "no voxel/grid builder in library; wrote a face-culling stand-in (no per-block seams/jitter)")
    return objs

# ---------------- props ----------------
def place_props(layout, coll):
    V4 = try_import("v4-furniture", "furniture")
    import assets as A
    try:
        import decor; decor.install()
    except Exception as e: print("decor install", e)
    try:
        import chair; chair.install()
    except Exception as e: print("chair install", e)
    for p in layout.get("props", []):
        name, at, rz = p["asset"], p["at"], p.get("rot_z", 0.0)
        ob = None
        for mod in (V4, A):
            if mod is None: continue
            try:
                ob = mod.build(name, location=tuple(at), rotation_z=rz, **p.get("params", {})); break
            except Exception as e:
                last = e
        if ob is None: gap("props", f"asset '{name}' not buildable ({last})")

# ---------------- lights / cameras ----------------
def lights_standin(layout, mode):
    scn = bpy.context.scene
    if mode == "day":
        L.sky_world(strength=1.0)
        sun = bpy.data.lights.new("sun", "SUN"); sun.energy = 4.0; sun.angle = math.radians(0.53)
        so = bpy.data.objects.new("sun", sun); scn.collection.objects.link(so)
        so.rotation_euler = (math.radians(50), 0, math.radians(200))  # sun from the -y window side
    else:
        L.world_fill(strength=0.01)
    for l in layout.get("lights", []):
        x, y, z = l["at"]
        ld = bpy.data.lights.new(l["kind"], "POINT"); ld.color = L.kelvin_to_rgb(1900 if l["kind"] == "hearth" else 2400)
        ld.energy = 300 if l["kind"] == "hearth" else 40; ld.shadow_soft_size = 0.25
        o = bpy.data.objects.new(l["kind"], ld); o.location = (x, y, z); scn.collection.objects.link(o)
    gap("lighting", "no fire/hearth, lantern/candle or sun+sky (physical sky) preset; point-light stand-ins")

def cameras(layout):
    out = []
    for c in layout["cameras"]:
        cd = bpy.data.cameras.new(c["name"]); cd.lens = c.get("lens_mm", 24); cd.clip_start = 0.05
        ob = bpy.data.objects.new(c["name"], cd); ob.location = c["loc"]; bpy.context.scene.collection.objects.link(ob)
        d = Vector(c["look_at"]) - Vector(c["loc"]); ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        out.append(ob)
    return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--render", default="")
    ap.add_argument("--res", type=int, default=960); ap.add_argument("--samples", type=int, default=48)
    ap.add_argument("--mode", default="day"); ap.add_argument("--out", default="/home/claude/vh/out")
    ap.add_argument("--exposure", type=float, default=0.0)
    a = ap.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else sys.argv[1:])
    global V2
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scn = bpy.context.scene
    V2 = try_import("v2-block-materials", "block_materials")
    layout, src = load_layout(); print("layout:", src)
    coll = bpy.data.collections.new("VoxelHouse"); scn.collection.children.link(coll)
    V1 = try_import("v1-block-kit", "blocks")
    if V1:
        if V2 and hasattr(V1, "BLOCK_MATERIALS"):
            pass
        V1.build_layout(layout, collection=coll)
    else:
        standin_build(layout, coll)
    place_props(layout, coll)
    V5 = try_import("v5-lighting", "voxel_lighting")
    fn = getattr(V5, f"preset_voxel_{a.mode}", None) if V5 else None
    if fn: fn(scn, layout)
    else: lights_standin(layout, a.mode)
    V6 = try_import("v6-exterior", "exterior")
    if V6: V6.build_exterior(layout)
    else: gap("exterior", "nothing outside the windows yet (sky only)")
    cams = cameras(layout)
    L.setup_render(scn, preset="preview", resolution=(a.res, int(a.res * 0.75)), samples=a.samples,
                   exposure=a.exposure, white_balance_k=5000 if a.mode == "day" else 3200)
    os.makedirs(a.out, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(a.out, "voxel_house.blend"))
    if a.render:
        for c in cams:
            if a.render != "all" and c.name != a.render: continue
            scn.camera = c
            if a.exposure == 0.0:
                ev = L.auto_exposure(scn, bias_ev=-0.3); print("auto EV", c.name, round(ev, 2))
            scn.render.filepath = os.path.join(a.out, f"{c.name}_{a.mode}.png")
            t = time.time(); bpy.ops.render.render(write_still=True); print("rendered", c.name, round(time.time()-t), "s")
    json.dump(GAPS, open(os.path.join(a.out, "gaps.json"), "w"), indent=1)

main()
