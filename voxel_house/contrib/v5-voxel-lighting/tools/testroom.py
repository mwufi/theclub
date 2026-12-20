"""V5 test bed: a 10 x 8 x 6 block room (8 x 6 m interior, 4 m storey) with a 6 x 3 window wall facing -Y,
a 2 x 2 side window, a stone hearth with a 2 x 1 firebox, lanterns, a hanging lantern, table lamp, sconces.
Stand-in voxel builder (exposed faces only, per-material meshes) until V1's blocks.py lands.
Usage: python testroom.py -- <preset day|evening|golden> <camera wide|window|hearth> <out.png> [res] [spp]"""
import sys, os, math, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.environ.get("SFO_LIB", "/home/claude/lib"))
import bpy
from mathutils import Vector
import materials as M
import voxel_lighting as VL

X, Y, Z = 10, 8, 6
def make_layout():
    g = [[["." for _ in range(X)] for _ in range(Y)] for _ in range(Z)]
    for j in range(Y):
        for i in range(X):
            g[0][j][i] = "P"                       # floor oak planks
            g[5][j][i] = "D"                       # ceiling dark planks
    for k in range(1, 5):
        for j in range(Y):
            for i in range(X):
                if i in (0, X - 1) or j in (0, Y - 1):
                    g[k][j][i] = "S" if k == 1 else "P"
    for k in range(1, 5):                           # timber posts at corners of window wall
        for i in (0, 1, 8, 9):
            if i in (1, 8):
                g[k][0][i] = "L"
    for i in range(1, 9):
        g[4][0][i] = "L"                            # lintel beam
    for i in range(2, 8):
        for k in range(1, 4):
            g[k][0][i] = "G"                        # window wall 6 x 3
    for j in (3, 4):
        for k in (2, 3):
            g[k][j][9] = "G"                        # side window
    for i in range(3, 7):                           # hearth surround
        for k in (1, 2):
            g[k][6][i] = "R"
    g[1][6][4] = g[1][6][5] = "."                   # firebox
    for k in (3, 4):
        g[k][6][4] = g[k][6][5] = "R"               # chimney breast
    for i in range(3, 7):
        g[0][5][i] = "T"                            # hearth apron
    for i in range(4, 6):
        g[0][6][i] = "T"
    layers = [["".join(row) for row in layer] for layer in g]
    return {"size": [X, Y, Z],
            "palette": {".": "air", "P": "oak_planks", "D": "dark_planks", "S": "stone_smooth", "R": "stone_rough",
                        "T": "stone_smooth", "L": "oak_log", "G": "glass"},
            "layers": layers,
            "subblocks": [{"type": "slab", "at": [7, 5, 1], "block": "oak_planks"}],
            "props": [],
            "lights": [{"kind": "hearth", "at": [5.0, 6.5, 1.1], "params": {"shell_size": [2.0, 1.0, 1.0], "width": 1.1}},
                       {"kind": "lantern", "at": [3.5, 6.5, 3.13]},
                       {"kind": "lantern", "at": [6.5, 6.5, 3.13]},
                       {"kind": "lantern", "at": [4.5, 3.5, 3.45], "hang_from_z": 5.0},
                       {"kind": "lamp", "at": [7.5, 5.5, 1.5]},
                       {"kind": "sconce", "at": [1.0, 2.5, 3.0], "facing": "+x"},
                       {"kind": "sconce", "at": [1.0, 4.5, 3.0], "facing": "+x"},
                       {"kind": "candle", "at": [7.25, 5.25, 1.5]}],
            "cameras": [{"name": "wide", "loc": [1.45, 1.4, 2.6], "look_at": [6.2, 6.3, 1.75], "lens_mm": 18},
                        {"name": "window", "loc": [5.2, 6.0, 2.3], "look_at": [4.6, 0.5, 2.4], "lens_mm": 18},
                        {"name": "hearth", "loc": [6.4, 3.4, 1.9], "look_at": [5.0, 6.4, 1.5], "lens_mm": 28}]}

def limestone(name, rough=False):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); nt = m.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial"); p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tc = nt.nodes.new("ShaderNodeTexCoord"); nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 6 if rough else 3; nz.inputs["Detail"].default_value = 8
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.42, 0.39, 0.33, 1) if rough else (0.62, 0.58, 0.50, 1)
    ramp.color_ramp.elements[1].color = (0.62, 0.58, 0.50, 1) if rough else (0.74, 0.70, 0.62, 1)
    nt.links.new(nz.outputs["Fac"], ramp.inputs[0]); nt.links.new(ramp.outputs[0], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.85
    bv = nt.nodes.new("ShaderNodeBevel"); bv.inputs["Radius"].default_value = 0.02
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.35 if rough else 0.12
    nt.links.new(nz.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bv.outputs[0], bump.inputs["Normal"])
    nt.links.new(bump.outputs[0], p.inputs["Normal"]); nt.links.new(p.outputs[0], out.inputs["Surface"])
    return m

class _Mats(dict):
    """Block id -> material. V2's block_materials.get() when present, else library / flat stand-ins."""
    def __missing__(self, k):
        try:
            sys.path.insert(0, "/mnt/project-files/voxel_house/contrib/v2-block-materials")
            import block_materials as BM
            m = BM.get(k)
        except Exception:
            flat = {"brick": (0.45, 0.2, 0.13), "clay_tile": (0.55, 0.3, 0.2), "quartz": (0.85, 0.84, 0.8),
                    "wool_white": (0.8, 0.78, 0.72), "wool_grey": (0.35, 0.35, 0.34), "moss_block": (0.12, 0.2, 0.05),
                    "leaves": (0.08, 0.16, 0.04), "packed_earth": (0.3, 0.22, 0.15), "iron": (0.04, 0.04, 0.04),
                    "stone_carved": (0.7, 0.67, 0.6)}
            m = VL._principled("stand_" + k, flat.get(k, (0.5, 0.5, 0.5)), rough=0.8,
                               metal=0.8 if k == "iron" else 0.0)
        self[k] = m
        return m

USE_V2 = os.path.isdir("/mnt/project-files/voxel_house/contrib/v2-block-materials")

def block_mats():
    m = _Mats()
    if not USE_V2:
        m.update({"oak_planks": M.get("wood_cabinet_oak"), "dark_planks": M.get("wood_desk_walnut"),
                  "oak_log": M.get("wood_lattice_teak"), "stone_smooth": limestone("stand_stone_smooth"),
                  "stone_rough": limestone("stand_stone_rough", True)})
    return m

FLOOR_OVERRIDE = "lvp_floor_oak"

def build(layout):
    coll = bpy.data.collections.new("blocks"); bpy.context.scene.collection.children.link(coll)
    mats = block_mats(); mats_floor = M.get(FLOOR_OVERRIDE)
    (X, Y, Z), g = VL._cells(layout)
    solid = lambda c: g.get(c, "air") not in ("air", "glass", "hearth", "lantern")
    geo = {}
    dirs = [((1,0,0),[(1,0,0),(1,1,0),(1,1,1),(1,0,1)]), ((-1,0,0),[(0,0,0),(0,0,1),(0,1,1),(0,1,0)]),
            ((0,1,0),[(0,1,0),(0,1,1),(1,1,1),(1,1,0)]), ((0,-1,0),[(0,0,0),(1,0,0),(1,0,1),(0,0,1)]),
            ((0,0,1),[(0,0,1),(1,0,1),(1,1,1),(0,1,1)]), ((0,0,-1),[(0,0,0),(0,1,0),(1,1,0),(1,0,0)])]
    for c, t in g.items():
        if not solid(c): continue
        for d, quad in dirs:
            n = (c[0]+d[0], c[1]+d[1], c[2]+d[2])
            if solid(n): continue
            key = "floor" if (t == "oak_planks" and d == (0,0,1) and c[2] == 0) else t
            V, F = geo.setdefault(key, ([], []))
            o = len(V); V += [(c[0]+q[0], c[1]+q[1], c[2]+q[2]) for q in quad]; F.append((o, o+1, o+2, o+3))
    for sb in layout.get("subblocks", []):      # stand-in shapes; V1 builds the real ones
        i, j, k = sb["at"]; V, F = geo.setdefault(sb.get("block", "oak_planks"), ([], []))
        t = sb["type"]
        if t == "stair":
            fx = sb.get("facing", "+x")
            bx = [(i, i+1, j, j+1, k, k+0.5)]
            half = {"+x": (i+0.5, i+1, j, j+1), "-x": (i, i+0.5, j, j+1), "+y": (i, i+1, j+0.5, j+1), "-y": (i, i+1, j, j+0.5)}[fx]
            bx.append((*half, k+0.5, k+1))
        elif t == "post":
            n = sb.get("length", 1); ax = sb.get("axis", "z")
            bx = [{"z": (i+0.375, i+0.625, j+0.375, j+0.625, k, k+n), "x": (i, i+n, j+0.375, j+0.625, k+0.375, k+0.625),
                   "y": (i+0.375, i+0.625, j, j+n, k+0.375, k+0.625)}[ax]]
        elif t in ("pane", "fence"):
            fc = sb.get("facing", "+y")
            if fc in ("+z", "-z"):
                z0 = k if sb.get("align", "-z") == "-z" else k + 0.9375
                bx = [(i, i+1, j, j+1, z0, z0+0.0625)]
            elif fc in ("+x", "-x"):
                bx = [(i+0.47, i+0.53, j, j+1, k, k+1)]
            else:
                bx = [(i, i+1, j+0.47, j+0.53, k, k+1)]
        else:
            top = sb.get("half", "bottom") == "top"
            bx = [(i, i+1, j, j+1, k+0.5 if top else k, k+1 if top else k+0.5)]
        for b in bx:
            v, f = VL._box_geo(*b, off=len(V)); V += v; F += f
    for key, (V, F) in geo.items():
        me = bpy.data.meshes.new(key); me.from_pydata(V, [], F);
        me.materials.append(mats_floor if key == "floor" else mats[key])
        ob = bpy.data.objects.new("blk_" + key, me); coll.objects.link(ob)
        import bmesh; bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bm.to_mesh(me); bm.free()
    # windows: pane per glass cell centred in the cell + iron mullions on cell edges
    iron = VL._iron(); glass = bpy.data.materials.get("glass_clear") or M.get("glass_clear")
    panes, mull = [], []
    for c, t in g.items():
        if t != "glass": continue
        i, j, k = c
        xs = [(c2[0], c2[1]) for c2 in [(i-1,j),(i+1,j)]]
        along_x = g.get((i, j-1, k)) == "air" or g.get((i, j+1, k)) == "air" or j in (0, Y-1)
        if along_x:
            yc = j + 0.5
            panes.append((i, i+1, yc-0.006, yc+0.006, k, k+1))
            mull += [(i-0.02, i+0.02, yc-0.035, yc+0.035, k, k+1), (i+0.98, i+1.02, yc-0.035, yc+0.035, k, k+1),
                     (i, i+1, yc-0.035, yc+0.035, k-0.02, k+0.02), (i, i+1, yc-0.035, yc+0.035, k+0.98, k+1.02),
                     (i+0.49, i+0.51, yc-0.02, yc+0.02, k, k+1)]
        else:
            xc = i + 0.5
            panes.append((xc-0.006, xc+0.006, j, j+1, k, k+1))
            mull += [(xc-0.035, xc+0.035, j-0.02, j+0.02, k, k+1), (xc-0.035, xc+0.035, j+0.98, j+1.02, k, k+1),
                     (xc-0.035, xc+0.035, j, j+1, k-0.02, k+0.02), (xc-0.035, xc+0.035, j, j+1, k+0.98, k+1.02),
                     (xc-0.02, xc+0.02, j+0.49, j+0.51, k, k+1)]
        # reveal: fill the glass cell's outer and inner half with nothing (open reveal) -> walls show block depth
    VL._boxes("window_glass", panes, glass, coll)
    VL._boxes("window_mullions", mull, iron, coll)
    # stand-in exterior ground (V6 replaces): earthy grass albedo ~0.12
    gm = VL._principled("stand_ground", (0.10, 0.12, 0.06), rough=0.95)
    S = 150
    VL._mesh("ground", [(-S,-S,0.995),(S,-S,0.995),(S,S,0.995),(-S,S,0.995)], [(0,1,2,3)], gm, coll)
    return coll

def camera(layout, name):
    c = next(c for c in layout["cameras"] if c["name"] == name)
    cd = bpy.data.cameras.new(name); cd.lens = c["lens_mm"]; cd.sensor_width = 36
    ob = bpy.data.objects.new("cam_" + name, cd); bpy.context.scene.collection.objects.link(ob)
    ob.location = c["loc"]; d = Vector(c["look_at"]) - Vector(c["loc"])
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler(); bpy.context.scene.camera = ob
    return ob

if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    preset, cam, out = argv[0], argv[1], argv[2]
    res = int(argv[3]) if len(argv) > 3 else 960; spp = int(argv[4]) if len(argv) > 4 else 64
    kw = eval(argv[5]) if len(argv) > 5 else {}
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    sc = bpy.context.scene
    lay = VL.load_layout(os.environ["LAYOUT"]) if os.environ.get("LAYOUT") else make_layout()
    t0 = time.time(); build(lay); camera(lay, cam)
    VL.render_config(sc, "preview", (res, int(res * 2 / 3)), samples=spp)
    rig = VL.apply_preset("voxel_" + preset, sc, lay, **kw)
    print("RIG", rig.get("exposure"), rig.get("sun_azimuth"), "build", round(time.time() - t0, 1))
    sc.render.filepath = out; sc.render.image_settings.file_format = "PNG"
    t1 = time.time(); bpy.ops.render.render(write_still=True); print("RENDER_S", round(time.time() - t1, 1))
    if len(argv) > 6: bpy.ops.wm.save_as_mainfile(filepath=argv[6])
