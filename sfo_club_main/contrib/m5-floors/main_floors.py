"""
main_floors.py  --  SFO Club main room, brief M5: every floor finish and transition.

All real geometry, metres, z up, finished floor level z = 0.  Frame = the M0 main-room frame (origin at the
centre of the work-room door threshold, +y out of the door toward the bar, +x to the right, window on -x).

What it builds
--------------
  * PORCELAIN  -- large-format 600 x 1200 mm stone-look porcelain, every tile a separate slab with an eased
                  (micro-bevelled) rectified edge, +-0.3 mm lippage, 2 mm grout joints and per-tile print face
                  (each tile samples its own patch of the vein field, like a real 8-face print run).
                  Two lay zones: the star room (long axis along +y, joints measured at x = -0.08 + k*0.6 in
                  IMG_4975) and the bar zone (long axis along x, measured in IMG_4992). Running bond.
  * HEX MARBLE -- the white marble hexagon path from the door: 200 mm (point to point) regular hexagons with a
                  faceted "3D" top (two long facets meeting on a ridge, steeper end facets that read as the grey
                  triangles in IMG_4975 / 4986), 2.5 mm grey joints, cut cleanly against the porcelain.
  * MOSAIC     -- the 1" white hex mosaic strip in front of the bar: ~24 000 glazed chips with cushion edges,
                  black 6-petal "flower" rosettes on a staggered lattice, and a white + black border of 1"
                  liner pieces that follows the bar's curved return and squares off at the window end.
  * RUGS       -- the dark green lounge rugs (ellipse or rounded rectangle): a bound edge, a heathered
                  greige-green loop border band and a 2.5 mm higher carved cut-pile field.
  * STRIPS     -- brushed stainless transition strips (door threshold, kitchen doors, any polyline).
  * GROUT BEDS -- one per system (porcelain grey, marble grey, mosaic white), just under the tile faces.

Public API
----------
    import main_floors as FL
    root = FL.build_floors(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=5, **params)
    # individual builders (each returns its root object; all take location, rotation_z, collection, seed):
    FL.build_porcelain(region=None, ...)          FL.build_hex_marble(region=None, ...)
    FL.build_mosaic_strip(die_line=None, ...)     FL.build_rug(shape="ellipse", ...)
    FL.build_transition_strip(points, ...)
    FL.LAYOUT    # every polygon / line used, in the M0 frame, easy to override from M28
    FL.regions(**layout_overrides) -> dict of shapely geometries (floor, bar_zone, hex, mosaic, ...)

Needs shapely in the Blender venv:  /opt/bvenv/bin/pip install shapely
"""
import math
import bpy
import numpy as np

try:
    import shapely
    from shapely.geometry import Polygon, LineString, Point, MultiPolygon, box
    from shapely import affinity
    from shapely.ops import unary_union
except ImportError as e:  # pragma: no cover
    raise ImportError("main_floors needs shapely: /opt/bvenv/bin/pip install shapely") from e


# ============================================================================================ layout (M0 frame)
LAYOUT = dict(
    # finished-floor outline of the main room (low confidence beyond the star room; M0 plan v1)
    floor_outline=[(-5.6, 0.0), (7.0, 0.0), (7.0, -0.8), (12.0, -0.8), (12.0, 5.0), (7.5, 5.0), (7.5, 18.0),
                   (3.0, 18.0), (3.0, 23.5), (-7.0, 23.5), (-7.0, 22.0), (-21.0, 22.0), (-21.0, 6.0),
                   (-5.6, 6.0)],
    # bar zone: porcelain laid with the long side along x (IMG_4992)
    bar_zone=[(-21.0, 6.0), (-9.0, 6.0), (-9.0, 22.0), (-21.0, 22.0)],
    # 0.8 m square dark tile columns (floor is cut around them)
    columns=[(-8.2, 13.7), (-9.0, 19.5), (-18.5, 13.7), (-18.5, 19.5)],
    column_size=0.8,
    # --- hex marble path. West edge measured: IMG_4975 (door) and IMG_4986 (along the buffet)
    hex_west_edge=[(-0.29, 0.0), (0.18, 0.5), (0.92, 1.28), (1.85, 2.55), (2.70, 4.30), (3.34, 6.58),
                   (3.71, 7.65), (3.88, 8.64), (4.12, 10.0), (4.20, 12.0), (4.20, 18.0)],
    hex_corridor=dict(y0=0.0, y1=1.5, x_end=7.0),   # the branch toward the stair top / checkout
    hex_branch_width=1.6,          # path width before it reaches the buffet
    buffet_toe_x=5.6,              # counter toe (measured 5.5-5.6 in IMG_4986); the path runs under the toe
    buffet_y=(9.0, 18.0),
    # --- bar mosaic strip: die face line (guest side = -y). Window end -> straight -> curved return -> wall
    bar_front_y=21.0, bar_x=(-19.6, -10.2), bar_return_r=0.70, bar_wall_y=22.0,
    mosaic_width=1.10,
    # --- rugs (centre, semi-axes, rotation deg, shape). Big one measured from its edge in IMG_4975.
    rugs=[
        dict(name="rug_star", shape="ellipse", center=(-1.45, 5.5), size=(3.95, 3.70), rot=0.0, band=0.42),
        dict(name="rug_nook", shape="ellipse", center=(9.3, 2.2), size=(2.20, 1.55), rot=0.0, band=0.30),
        dict(name="rug_bar_a", shape="roundrect", center=(-13.8, 12.6), size=(2.4, 1.6), rot=0.0, band=0.30,
             corner=0.55),
        dict(name="rug_bar_b", shape="roundrect", center=(-17.6, 9.2), size=(2.0, 1.5), rot=0.0, band=0.30,
             corner=0.55),
    ],
    # --- metal transition strips
    strips=[
        dict(name="strip_door", points=[(-0.47, 0.0), (0.47, 0.0)], width=0.05),
        dict(name="strip_kitchen", points=[(-10.30, 22.0), (-9.30, 22.0)], width=0.05),
    ],
)

DEFAULTS = dict(
    # porcelain
    tile_w=0.60, tile_l=1.20, tile_gap=0.002, tile_stagger=0.5, tile_bevel=0.0012, tile_lippage=0.0003,
    star_origin=(-0.08, 0.0),      # a joint line measured at x = -0.08 (IMG_4975)
    bar_origin=(-21.0, 6.0),
    porcelain_color="5c5955",      # stone-look warm grey (sRGB): ~0.10 albedo, from floor/hex ratios in 4975/4976
    porcelain_vein_color="a7a49e",
    porcelain_vein=0.38,
    bar_zone_color=None,           # None = same tile; e.g. "4a4744" for a darker bar zone
    porcelain_grout="5a5855",
    porcelain_rough=0.30,
    # hex marble
    hex_R=0.100,                   # circumradius of the lattice cell (200 mm point to point)
    hex_gap=0.0025, hex_rise=0.0075, hex_end_slope=2.2, hex_angle=0.0,
    hex_origin=(0.0, 0.0),
    marble_color="e9e6e0", marble_vein_color="8e8c88", marble_grout="9c9993", marble_rough=0.20,
    hex_edge_strip=False,          # a thin metal strip along the hex / porcelain boundary (not seen in photos)
    # mosaic
    chip_across=0.0235, chip_gap=0.0020, chip_bevel=0.0011, chip_drop=0.0008,
    flower_spacing=0.19, liner_w=0.0225, liner_black_w=0.012, liner_len=0.050,
    chip_white="eeece6", chip_black="141414", mosaic_grout="d8d5cd",
    # rugs
    rug_field="24331f", rug_border="57544a", rug_binding="1f241b", rug_h=0.0105, rug_carve=0.0025,
    # parts on/off
    porcelain=True, hex_marble=True, mosaic=True, rugs=True, strips=True, grout=True,
)


# ============================================================================================ small helpers
def _srgb(hexstr):
    hexstr = hexstr.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(hexstr[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


def _link(ob, collection):
    (collection or bpy.context.scene.collection).objects.link(ob)
    return ob


def _root(name, location, rotation_z, collection):
    r = bpy.data.objects.new(name, None)
    r.empty_display_type = "PLAIN_AXES"
    r.empty_display_size = 0.5
    r.location = location
    r.rotation_euler = (0.0, 0.0, rotation_z)
    return _link(r, collection)


def _child(ob, root):
    ob.parent = root
    ob.matrix_parent_inverse.identity()
    return ob


def _polys(g):
    """Flatten any shapely geometry to a list of Polygons."""
    if g is None or g.is_empty:
        return []
    if isinstance(g, Polygon):
        return [g]
    if hasattr(g, "geoms"):
        out = []
        for x in g.geoms:
            out += _polys(x)
        return out
    return []


class MeshAcc:
    """Accumulates verts / faces (+ per-face material index and float attributes); one bpy mesh at the end."""

    def __init__(self, attrs=()):
        self.v = []
        self.f = []
        self.mi = []
        self.n = 0
        self.attrs = {a: [] for a in attrs}

    def add(self, verts, faces, mi=0, **attr):
        base = self.n
        self.v.append(np.asarray(verts, float).reshape(-1, 3))
        self.n += len(self.v[-1])
        for f in faces:
            self.f.append([base + i for i in f])
            self.mi.append(mi)
            for k in self.attrs:
                self.attrs[k].append(attr.get(k, 0.0))

    def build(self, name, mats, collection=None, smooth=False):
        me = bpy.data.meshes.new(name)
        V = np.concatenate(self.v) if self.v else np.zeros((0, 3))
        me.from_pydata(V.tolist(), [], self.f)
        for m in mats:
            me.materials.append(m)
        if self.f:
            me.polygons.foreach_set("material_index", np.asarray(self.mi, np.int32))
            for k, vals in self.attrs.items():
                a = me.attributes.new(k, "FLOAT", "FACE")
                a.data.foreach_set("value", np.asarray(vals, np.float32))
            me.polygons.foreach_set("use_smooth", np.full(len(self.f), smooth))
        me.validate(clean_customdata=False)
        me.update()
        ob = bpy.data.objects.new(name, me)
        return _link(ob, collection)


def _ccw(pts):
    pts = np.asarray(pts, float)
    a = 0.5 * np.sum(pts[:, 0] * np.roll(pts[:, 1], -1) - np.roll(pts[:, 0], -1) * pts[:, 1])
    return pts if a > 0 else pts[::-1]


def _clean_ring(pts, min_edge):
    """Drop vertices that make edges shorter than min_edge or are collinear."""
    pts = list(map(tuple, pts))
    changed = True
    while changed and len(pts) > 3:
        changed = False
        for i in range(len(pts)):
            a = np.array(pts[i - 1]); b = np.array(pts[i]); c = np.array(pts[(i + 1) % len(pts)])
            cr = (b - a)[0] * (c - b)[1] - (b - a)[1] * (c - b)[0]
            if np.linalg.norm(b - a) < min_edge or abs(cr) < 1e-10:
                pts.pop(i)
                changed = True
                break
    return np.array(pts)


def _inset(pts, d):
    """Mitred inward offset of a CCW ring by d (per-vertex, keeps vertex correspondence)."""
    p = np.asarray(pts, float)
    e_prev = p - np.roll(p, 1, 0)
    e_next = np.roll(p, -1, 0) - p
    def nrm(e):
        L = np.linalg.norm(e, axis=1, keepdims=True); L[L == 0] = 1
        e = e / L
        return np.stack([-e[:, 1], e[:, 0]], 1)   # left normal = inward for CCW
    n1 = nrm(e_prev); n2 = nrm(e_next)
    dot = np.clip(np.sum(n1 * n2, 1), -0.8, 1.0)
    return p + d * (n1 + n2) / (1.0 + dot)[:, None]


def add_slab(acc, poly, z_top, z_bot, bevel, drop, mi=0, zfun=None, **attr):
    """One tile / chip: bevelled top (ngon), bevel ring, walls down to z_bot. poly = shapely Polygon.
    zfun(x, y) -> extra z (lippage plane). Holes fall back to a flat triangulated top."""
    from mathutils.geometry import tessellate_polygon
    ext = _ccw(np.asarray(poly.exterior.coords)[:-1])
    ext = _clean_ring(ext, max(2.2 * bevel, 1e-4))
    if len(ext) < 3:
        return
    zf = (lambda P: zfun(P[:, 0], P[:, 1])) if zfun else (lambda P: 0.0 * P[:, 0])
    n = len(ext)
    if poly.interiors:
        loops = [ext] + [np.asarray(r.coords)[:-1] for r in poly.interiors]
        allp = np.concatenate(loops)
        tris = tessellate_polygon([[(x, y, 0.0) for x, y in L] for L in loops])
        V = np.c_[allp, z_top + zf(allp)]
        acc.add(V, [list(t)[::-1] if True else t for t in tris], mi, **attr)
        Vw = np.r_[np.c_[ext, z_top + zf(ext)], np.c_[ext, np.full(n, z_bot)]]
        acc.add(Vw, [[i, (i + 1) % n, n + (i + 1) % n, n + i][::-1] for i in range(n)], mi, **attr)
        return
    use_bev = bevel > 0 and poly.area > (6 * bevel) ** 2
    if use_bev:
        inn = _inset(ext, bevel)
        V = np.r_[np.c_[inn, z_top + zf(inn)], np.c_[ext, z_top - drop + zf(ext)], np.c_[ext, np.full(n, z_bot)]]
        faces = [list(range(n))]
        faces += [[n + i, n + (i + 1) % n, (i + 1) % n, i] for i in range(n)]
        faces += [[2 * n + i, 2 * n + (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    else:
        V = np.r_[np.c_[ext, z_top + zf(ext)], np.c_[ext, np.full(n, z_bot)]]
        faces = [list(range(n))]
        faces += [[n + i, n + (i + 1) % n, (i + 1) % n, i] for i in range(n)]
    acc.add(V, faces, mi, **attr)


# ============================================================================================ regions
def _offset_line(pts, d):
    """Offset a polyline sideways by d (positive = left of travel)."""
    P = np.asarray(pts, float)
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    N = np.stack([-T[:, 1], T[:, 0]], 1)
    return P + d * N


def _smooth(pts, n=200):
    """Centripetal Catmull-Rom through the points (keeps the ends)."""
    P = np.asarray(pts, float)
    P = np.r_[[2 * P[0] - P[1]], P, [2 * P[-1] - P[-2]]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        t0 = 0.0
        t1 = t0 + np.linalg.norm(p1 - p0) ** 0.5 + 1e-9
        t2 = t1 + np.linalg.norm(p2 - p1) ** 0.5 + 1e-9
        t3 = t2 + np.linalg.norm(p3 - p2) ** 0.5 + 1e-9
        m = max(2, int(n * np.linalg.norm(p2 - p1) / max(1e-9, np.sum(np.linalg.norm(np.diff(P, axis=0), axis=1)))))
        for t in np.linspace(t1, t2, m, endpoint=False):
            A1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
            A2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
            A3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
            B1 = (t2 - t) / (t2 - t0) * A1 + (t - t0) / (t2 - t0) * A2
            B2 = (t3 - t) / (t3 - t1) * A2 + (t - t1) / (t3 - t1) * A3
            out.append((t2 - t) / (t2 - t1) * B1 + (t - t1) / (t2 - t1) * B2)
    out.append(P[-2])
    return np.array(out)


def bar_die_line(L=None, step=0.02):
    """Die face polyline in the M0 frame: window end -> east along y = bar_front_y -> curved return -> wall."""
    L = L or LAYOUT
    y = L["bar_front_y"]; x0, x1 = L["bar_x"]; r = L["bar_return_r"]
    xc = x1 - r
    pts = [(x0, y)] + [(x, y) for x in np.arange(x0 + step, xc, 0.25)]
    for a in np.linspace(-math.pi / 2, 0.0, 40)[0:]:
        pts.append((xc + r * math.cos(a), y + r + r * math.sin(a)))
    if L["bar_wall_y"] > y + r:
        pts.append((x1, L["bar_wall_y"]))
    return np.array(pts)


def mosaic_outer_line(L=None, width=None):
    """Outer edge of the mosaic strip, ordered: die at the window end -> end leg -> along the bar -> around the
    return -> the back wall. Corners at the window end are rounded (r = 0.12)."""
    L = L or LAYOUT
    W = width or L["mosaic_width"]
    y = L["bar_front_y"]; x0, x1 = L["bar_x"]; r = L["bar_return_r"]; xc = x1 - r
    rc = 0.12
    pts = [(x0, y - 0.0)]
    pts += [(x0, yy) for yy in np.linspace(y - 0.02, y - W + rc, 12)]
    for a in np.linspace(math.pi, 1.5 * math.pi, 12)[1:-1]:
        pts.append((x0 + rc + rc * math.cos(a), y - W + rc + rc * math.sin(a)))
    pts += [(x, y - W) for x in np.arange(x0 + rc, xc, 0.25)]
    R = r + W
    for a in np.linspace(-math.pi / 2, 0.0, 60):
        pts.append((xc + R * math.cos(a), y + r + R * math.sin(a)))
    if L["bar_wall_y"] > y + r:
        pts.append((xc + R, L["bar_wall_y"]))
    return np.array(pts)


def regions(**over):
    """All floor regions as shapely geometry (M0 frame). Keyword overrides replace LAYOUT entries."""
    L = dict(LAYOUT); L.update(over)
    floor = Polygon(L["floor_outline"]).buffer(0)
    s = L["column_size"] / 2
    cols = unary_union([box(x - s, y - s, x + s, y + s) for x, y in L["columns"]])
    floor = floor.difference(cols)
    # hex path
    W = _smooth(L["hex_west_edge"], 240)
    c = L["hex_corridor"]
    yb0, yb1 = L["buffet_y"]
    east = []
    for x, y in W:
        if y < yb0 - 0.3:
            east.append((x + L["hex_branch_width"], y))
    east = [p for p in east if p[1] >= c["y1"] - 0.6]
    branch = Polygon(list(map(tuple, W)) + [(L["buffet_toe_x"], yb1), (L["buffet_toe_x"], yb0)]
                     + [(min(x, L["buffet_toe_x"]), y) for x, y in east[::-1]]
                     + [(W[0][0] + L["hex_branch_width"] + 2.0, c["y1"])]).buffer(0)
    corridor = box(min(W[:, 0]) - 1, c["y0"], c["x_end"], c["y1"])
    west_cut = Polygon([(-30, -5)] + list(map(tuple, W)) + [(W[-1][0], 30), (-30, 30)]).buffer(0)
    hexr = unary_union([branch, corridor]).difference(west_cut).intersection(floor)
    hexr = hexr.buffer(0.02).buffer(-0.02)          # smooth tiny kinks
    # mosaic strip
    die = bar_die_line(L)
    outer = mosaic_outer_line(L)
    mos = Polygon(list(map(tuple, outer)) + list(map(tuple, die[::-1]))).buffer(0)
    mos = mos.intersection(floor)
    bar_zone = Polygon(L["bar_zone"])
    por = floor.difference(hexr).difference(mos)
    return dict(floor=floor, hex=hexr, mosaic=mos, porcelain=por,
                porcelain_star=por.difference(bar_zone), porcelain_bar=por.intersection(bar_zone),
                hex_west=W, die=die, mosaic_outer=outer, layout=L)


# ============================================================================================ materials
def _mat(name):
    m = bpy.data.materials.get(name)
    if m:
        return m, None
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    return m, nt


class _N:
    def __init__(self, nt):
        self.nt = nt

    def __call__(self, typ, **kw):
        n = self.nt.nodes.new(typ)
        for k, v in kw.items():
            if k.startswith("in_"):
                n.inputs[k[3:].replace("_", " ")].default_value = v
            else:
                setattr(n, k, v)
        return n

    def L(self, a, b):
        self.nt.links.new(a, b)

    def _in(self, sock, x):
        if isinstance(x, bpy.types.NodeSocket):
            self.L(x, sock)
        else:
            sock.default_value = x

    def math(self, op, a, b=0.0, c=None, clamp=False):
        n = self("ShaderNodeMath", operation=op, use_clamp=clamp)
        self._in(n.inputs[0], a); self._in(n.inputs[1], b)
        if c is not None:
            self._in(n.inputs[2], c)
        return n.outputs[0]

    def vmath(self, op, a, b=None, scale=None):
        n = self("ShaderNodeVectorMath", operation=op)
        self._in(n.inputs[0], a)
        if b is not None:
            self._in(n.inputs[1], b)
        if scale is not None:
            self._in(n.inputs["Scale"], scale)
        return n.outputs[0] if op not in ("LENGTH", "DOT_PRODUCT", "DISTANCE") else n.outputs[1]

    def mix(self, f, a, b, blend="MIX"):
        n = self("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        self._in(n.inputs[0], f); self._in(n.inputs[6], a); self._in(n.inputs[7], b)
        return n.outputs[2]

    def mixf(self, f, a, b):
        n = self("ShaderNodeMix", data_type="FLOAT")
        self._in(n.inputs[0], f); self._in(n.inputs[2], a); self._in(n.inputs[3], b)
        return n.outputs[0]

    def attr(self, name):
        return self("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=name).outputs["Fac"]

    def rgb(self, name, hexstr):
        n = self("ShaderNodeRGB", name="param:" + name, label=name)
        n.outputs[0].default_value = _srgb(hexstr)
        return n.outputs[0]

    def val(self, name, v):
        n = self("ShaderNodeValue", name="param:" + name, label=name)
        n.outputs[0].default_value = v
        return n.outputs[0]

    def noise(self, vec, scale, detail=2.0, rough=0.5, dist=0.0, dims="3D", w=None):
        n = self("ShaderNodeTexNoise", noise_dimensions=dims)
        self._in(n.inputs["Vector"], vec)
        self._in(n.inputs["Scale"], scale)
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = dist
        return n

    def ramp(self, fac, stops, interp="LINEAR"):
        n = self("ShaderNodeValToRGB")
        n.color_ramp.interpolation = interp
        els = n.color_ramp.elements
        while len(els) < len(stops):
            els.new(0.5)
        for e, (pos, col) in zip(els, stops):
            e.position = pos
            e.color = col if len(col) == 4 else (*col, 1.0)
        self._in(n.inputs[0], fac)
        return n.outputs[0]


def _tile_coords(N, scale_vec=(17.31, 41.97, 7.13), attr="tile_rand"):
    """Object coords shifted by a per-tile random offset -> every tile shows its own patch of the pattern."""
    tc = N("ShaderNodeTexCoord").outputs["Object"]
    r = N.attr(attr)
    off = N.vmath("SCALE", scale_vec, scale=r)
    return N.vmath("ADD", tc, off), r


def _vein_field(N, co, scale, distortion, sharp, seed_off=(0.0, 0.0, 0.0), halo=0.35):
    """Stone veins: warped sine bands -> a thin core plus a soft halo, fading in and out along their length.
    Returns a 0..~1 mask."""
    co2 = N.vmath("ADD", co, seed_off)
    wv = N("ShaderNodeTexWave", wave_type="BANDS", bands_direction="DIAGONAL", wave_profile="SIN")
    N.L(co2, wv.inputs["Vector"])
    wv.inputs["Scale"].default_value = scale
    wv.inputs["Distortion"].default_value = distortion
    wv.inputs["Detail"].default_value = 2.5
    wv.inputs["Detail Scale"].default_value = 1.2
    wv.inputs["Detail Roughness"].default_value = 0.5
    core = N.math("POWER", wv.outputs["Fac"], sharp)
    soft = N.math("MULTIPLY", N.math("POWER", wv.outputs["Fac"], max(1.5, sharp / 6.0)), halo)
    f = N.math("MAXIMUM", core, soft)
    brk = N.noise(co2, scale * 1.3, detail=2.0)
    mr = N("ShaderNodeMapRange")
    N.L(brk.outputs["Fac"], mr.inputs["Value"])
    mr.inputs["From Min"].default_value = 0.40
    mr.inputs["From Max"].default_value = 0.62
    return N.math("MULTIPLY", f, mr.outputs[0])


def mat_porcelain(p, name="M5_porcelain", color=None):
    color = color or p["porcelain_color"]
    name = f"{name}_{color}"
    m, nt = _mat(name)
    if nt is None:
        return m
    N = _N(nt)
    out = N("ShaderNodeOutputMaterial"); b = N("ShaderNodeBsdfPrincipled")
    N.L(b.outputs[0], out.inputs[0])
    co, r = _tile_coords(N)
    base = N.rgb("base_color", color)
    vcol = N.rgb("vein_color", p["porcelain_vein_color"])
    vamt = N.val("vein_amount", p["porcelain_vein"])
    # cloudy body: two greys driven by soft noise
    cl = N.noise(co, 1.3, detail=6.0, rough=0.58).outputs["Fac"]
    cl_hi = N.mix(0.5, base, (1, 1, 1, 1), "MULTIPLY")
    dark = N.mix(0.12, base, (0, 0, 0, 1))
    light = N.mix(0.10, base, (1, 1, 1, 1))
    body = N.mix(N.ramp(cl, [(0.30, (0, 0, 0)), (0.70, (1, 1, 1))]), dark, light)
    # fine aggregate speckle (printed porcelain grain)
    sp = N.noise(co, 220.0, detail=1.0).outputs["Fac"]
    spm = N.ramp(sp, [(0.62, (0, 0, 0)), (0.72, (1, 1, 1))])
    body = N.mix(N.math("MULTIPLY", spm, 0.10), body, (0.02, 0.02, 0.02, 1))
    # veins: one wide soft family + one hair-line family
    v1 = _vein_field(N, co, 0.45, 3.0, 8.0, halo=0.6)
    v2 = _vein_field(N, co, 1.3, 5.0, 50.0, (11.3, 3.7, 5.1), halo=0.15)
    soft = N.noise(co, 0.8, detail=3.0).outputs["Fac"]
    vv = N.math("MAXIMUM", N.math("MULTIPLY", v1, 0.7), N.math("MULTIPLY", v2, 0.35))
    # broad pale clouds (the soft white drifts of IMG_4975)
    pc = N.noise(co, 0.7, detail=5.0, rough=0.6, dist=0.6).outputs["Fac"]
    vv = N.math("MAXIMUM", vv, N.math("MULTIPLY", N.ramp(pc, [(0.55, (0, 0, 0)), (0.80, (1, 1, 1))]), 0.45))
    vv = N.math("MULTIPLY", vv, vamt)
    col = N.mix(vv, body, vcol)
    # per-tile batch shade +-3 %
    shade = N.math("MULTIPLY_ADD", r, 0.06, 0.97)
    col = N.mix(1.0, col, N("ShaderNodeCombineColor").outputs[0], "MULTIPLY") if False else col
    hsv = N("ShaderNodeHueSaturation")
    N.L(col, hsv.inputs["Color"])
    N.L(shade, hsv.inputs["Value"])
    N.L(hsv.outputs[0], b.inputs["Base Color"])
    # satin glaze: roughness with soft variation + slightly rougher in veins (matte print ink)
    rr = N.noise(co, 6.0, detail=3.0).outputs["Fac"]
    rough = N.math("MULTIPLY_ADD", rr, 0.10, N.math("ADD", N.val("roughness", p["porcelain_rough"]), -0.05))
    rough = N.math("ADD", rough, N.math("MULTIPLY", vv, 0.06))
    N.L(rough, b.inputs["Roughness"])
    b.inputs["Specular IOR Level"].default_value = 0.5
    # micro relief: structured "stone" surface (very small)
    bump = N("ShaderNodeBump", in_Strength=0.08, in_Distance=0.0003)
    N.L(N.noise(co, 35.0, detail=4.0).outputs["Fac"], bump.inputs["Height"])
    N.L(bump.outputs[0], b.inputs["Normal"])
    return m


def mat_marble(p, name="M5_marble_hex"):
    m, nt = _mat(name)
    if nt is None:
        return m
    N = _N(nt)
    out = N("ShaderNodeOutputMaterial"); b = N("ShaderNodeBsdfPrincipled")
    N.L(b.outputs[0], out.inputs[0])
    co, r = _tile_coords(N, (5.31, 9.77, 3.13))
    base = N.rgb("base_color", p["marble_color"])
    vcol = N.rgb("vein_color", p["marble_vein_color"])
    cl = N.noise(co, 9.0, detail=6.0, rough=0.62).outputs["Fac"]
    grey_cloud = N.mix(0.10, base, vcol)
    body = N.mix(N.ramp(cl, [(0.45, (0, 0, 0)), (0.75, (1, 1, 1))]), base, grey_cloud)
    v1 = _vein_field(N, co, 2.4, 4.5, 16.0, halo=0.5)
    v2 = _vein_field(N, co, 6.0, 6.0, 45.0, (4.4, 8.8, 1.2), halo=0.2)
    vv = N.math("MAXIMUM", N.math("MULTIPLY", v1, 0.55), N.math("MULTIPLY", v2, 0.8))
    col = N.mix(vv, body, vcol)
    hsv = N("ShaderNodeHueSaturation")
    N.L(col, hsv.inputs["Color"])
    N.L(N.math("MULTIPLY_ADD", r, 0.05, 0.975), hsv.inputs["Value"])
    N.L(hsv.outputs[0], b.inputs["Base Color"])
    b.inputs["Subsurface Weight"].default_value = 0.08
    b.inputs["Subsurface Radius"].default_value = (0.004, 0.003, 0.0025)
    b.inputs["Subsurface Scale"].default_value = 1.0
    rr = N.noise(co, 14.0, detail=2.0).outputs["Fac"]
    N.L(N.math("MULTIPLY_ADD", rr, 0.08, N.val("roughness", p["marble_rough"])), b.inputs["Roughness"])
    # honed micro-pits + rounded arrises (bevel shader)
    bev = N("ShaderNodeBevel", samples=6)
    bev.inputs["Radius"].default_value = 0.0012
    bump = N("ShaderNodeBump", in_Strength=0.05, in_Distance=0.0002)
    N.L(N.noise(co, 400.0, detail=1.0).outputs["Fac"], bump.inputs["Height"])
    N.L(bev.outputs[0], bump.inputs["Normal"])
    N.L(bump.outputs[0], b.inputs["Normal"])
    return m


def mat_grout(hexcol, name):
    name = f"{name}_{hexcol}"
    m, nt = _mat(name)
    if nt is None:
        return m
    N = _N(nt)
    out = N("ShaderNodeOutputMaterial"); b = N("ShaderNodeBsdfPrincipled")
    N.L(b.outputs[0], out.inputs[0])
    co = N("ShaderNodeTexCoord").outputs["Object"]
    base = N.rgb("grout_color", hexcol)
    dirt = N.noise(co, 3.0, detail=5.0).outputs["Fac"]
    sand = N.noise(co, 900.0, detail=1.0).outputs["Fac"]
    c = N.mix(N.ramp(dirt, [(0.4, (0, 0, 0)), (0.75, (0.35, 0.35, 0.35))]), base, (0.05, 0.045, 0.04, 1))
    c = N.mix(N.math("MULTIPLY", sand, 0.25), c, (0.0, 0.0, 0.0, 1))
    N.L(c, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.92
    bump = N("ShaderNodeBump", in_Strength=0.4, in_Distance=0.0003)
    N.L(sand, bump.inputs["Height"])
    N.L(bump.outputs[0], b.inputs["Normal"])
    return m


def mat_mosaic(p, name="M5_mosaic_chip"):
    m, nt = _mat(name)
    if nt is None:
        return m
    N = _N(nt)
    out = N("ShaderNodeOutputMaterial"); b = N("ShaderNodeBsdfPrincipled")
    N.L(b.outputs[0], out.inputs[0])
    r = N.attr("tile_rand")
    blk = N.attr("chip_black")
    white = N.rgb("white", p["chip_white"])
    black = N.rgb("black", p["chip_black"])
    co = N("ShaderNodeTexCoord").outputs["Object"]
    # kiln variation: whites drift slightly warm / cool, blacks slightly grey
    tint = N.mix(r, (0.985, 0.98, 0.965, 1), (1.0, 1.0, 1.0, 1))
    w2 = N.mix(1.0, white, tint, "MULTIPLY")
    pin = N.noise(co, 1500.0, detail=1.0).outputs["Fac"]        # glaze pinholes
    w2 = N.mix(N.ramp(pin, [(0.70, (0, 0, 0)), (0.78, (0.5, 0.5, 0.5))]), w2, (0.55, 0.54, 0.5, 1))
    b2 = N.mix(N.math("MULTIPLY", r, 0.5), black, (0.06, 0.06, 0.06, 1))
    N.L(N.mix(blk, w2, b2), b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.10
    b.inputs["Coat Weight"].default_value = 0.6
    b.inputs["Coat Roughness"].default_value = 0.06
    # glaze waviness
    bump = N("ShaderNodeBump", in_Strength=0.15, in_Distance=0.0002)
    N.L(N.noise(co, 180.0, detail=2.0).outputs["Fac"], bump.inputs["Height"])
    N.L(bump.outputs[0], b.inputs["Normal"])
    N.L(bump.outputs[0], b.inputs["Coat Normal"])
    return m


def mat_rug(hexcol, name, kind="field", hexcol2=None):
    name = f"{name}_{hexcol}"
    m, nt = _mat(name)
    if nt is None:
        return m
    N = _N(nt)
    out = N("ShaderNodeOutputMaterial"); b = N("ShaderNodeBsdfPrincipled")
    N.L(b.outputs[0], out.inputs[0])
    co = N("ShaderNodeTexCoord").outputs["Object"]
    base = N.rgb("color", hexcol)
    tuft = N("ShaderNodeTexVoronoi", feature="F1")
    N.L(co, tuft.inputs["Vector"])
    tuft.inputs["Scale"].default_value = 170.0 if kind == "field" else 150.0
    tuft.inputs["Randomness"].default_value = 0.9
    fib = N.noise(co, 900.0, detail=2.0).outputs["Fac"]
    # pile "shading": brushed areas a touch lighter / darker
    shd = N.noise(co, 0.9, detail=3.0, rough=0.6).outputs["Fac"]
    if kind == "field":
        # tuft tips catch light, crevices between tufts go near black
        tip = N.mix(1.0, base, (1.9, 1.9, 1.8, 1), "MULTIPLY")
        crev = N.mix(0.6, base, (0, 0, 0, 1))
        c = N.mix(N.ramp(tuft.outputs["Distance"], [(0.05, (1, 1, 1)), (0.55, (0, 0, 0))]), crev, tip)
        c = N.mix(N.math("MULTIPLY", fib, 0.5), c, crev)
        c = N.mix(N.math("MULTIPLY", shd, 0.45), c, N.mix(0.25, base, (1, 1, 1, 1)))
        b.inputs["Roughness"].default_value = 0.85
        b.inputs["Sheen Weight"].default_value = 0.35
        b.inputs["Sheen Roughness"].default_value = 0.4
        N.L(N.mix(0.35, base, (1, 1, 1, 1)), b.inputs["Sheen Tint"])
        hstr, hd = 1.0, 0.0035
    else:
        # heathered loop: light + dark yarn plies
        heather = N.noise(co, 600.0, detail=1.0).outputs["Fac"]
        lo = N.mix(0.45, base, (0, 0, 0, 1)); hi = N.mix(0.25, base, (1, 1, 1, 1))
        c = N.mix(N.ramp(heather, [(0.35, (0, 0, 0)), (0.65, (1, 1, 1))]), lo, hi)
        c = N.mix(N.ramp(tuft.outputs["Distance"], [(0.0, (1, 1, 1)), (0.7, (0, 0, 0))]),
                  N.mix(0.4, c, (0, 0, 0, 1)), c)
        b.inputs["Roughness"].default_value = 0.9
        b.inputs["Sheen Weight"].default_value = 0.25
        b.inputs["Sheen Roughness"].default_value = 0.45
        hstr, hd = 1.0, 0.003
    N.L(c, b.inputs["Base Color"])
    bump = N("ShaderNodeBump", in_Strength=hstr, in_Distance=hd)
    h = N.math("ADD", N.math("MULTIPLY", tuft.outputs["Distance"], -1.0), N.math("MULTIPLY", fib, 0.4))
    N.L(h, bump.inputs["Height"])
    N.L(bump.outputs[0], b.inputs["Normal"])
    return m


def mat_stainless(name="M5_brushed_stainless"):
    m, nt = _mat(name)
    if nt is None:
        return m
    N = _N(nt)
    out = N("ShaderNodeOutputMaterial"); b = N("ShaderNodeBsdfPrincipled")
    N.L(b.outputs[0], out.inputs[0])
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Base Color"].default_value = (0.62, 0.61, 0.59, 1)
    co = N("ShaderNodeTexCoord").outputs["Object"]
    mp = N("ShaderNodeMapping")
    N.L(co, mp.inputs["Vector"])
    mp.inputs["Scale"].default_value = (2.0, 900.0, 900.0)   # brushing along local x
    br = N.noise(mp.outputs[0], 1.0, detail=3.0).outputs["Fac"]
    scuff = N.noise(co, 30.0, detail=4.0).outputs["Fac"]
    N.L(N.math("MULTIPLY_ADD", scuff, 0.12, 0.22), b.inputs["Roughness"])
    b.inputs["Anisotropic"].default_value = 0.5
    bump = N("ShaderNodeBump", in_Strength=0.25, in_Distance=0.0001)
    N.L(br, bump.inputs["Height"])
    N.L(bump.outputs[0], b.inputs["Normal"])
    tg = N("ShaderNodeTangent", direction_type="RADIAL", axis="Z")
    N.L(tg.outputs[0], b.inputs["Tangent"])
    return m


# ============================================================================================ porcelain
def tile_pieces(region, tile_w, tile_l, gap, stagger, origin, angle_deg):
    """Running-bond rectangles (long side along the angle) clipped to region. Returns list of (Polygon, row, col)."""
    ox, oy = origin
    reg = affinity.rotate(affinity.translate(region, -ox, -oy), -angle_deg, origin=(0, 0))
    minx, miny, maxx, maxy = reg.bounds
    j0, j1 = int(math.floor(miny / tile_w)) - 1, int(math.ceil(maxy / tile_w)) + 1
    boxes, ids = [], []
    for j in range(j0, j1):
        off = ((j * stagger) % 1.0) * tile_l
        i0 = int(math.floor((minx - off) / tile_l)) - 1
        i1 = int(math.ceil((maxx - off) / tile_l)) + 1
        for i in range(i0, i1):
            u0 = off + i * tile_l
            boxes.append(box(u0 + gap / 2, j * tile_w + gap / 2, u0 + tile_l - gap / 2, (j + 1) * tile_w - gap / 2))
            ids.append((j, i))
    boxes = np.array(boxes, dtype=object)
    shapely.prepare(reg)
    inside = shapely.contains(reg, boxes)
    hit = shapely.intersects(reg, boxes)
    out = []
    for k in np.nonzero(hit)[0]:
        g = boxes[k] if inside[k] else boxes[k].intersection(reg)
        for pc in _polys(g):
            if pc.area < 0.0006:
                continue
            pc = affinity.translate(affinity.rotate(pc, angle_deg, origin=(0, 0)), ox, oy)
            out.append((pc, ids[k][0], ids[k][1]))
    return out


def build_porcelain(region=None, location=(0, 0, 0), rotation_z=0.0, collection=None, seed=5, name="M5_porcelain",
                    **params):
    """Porcelain slabs over region (default: both lay zones from LAYOUT). Returns the root Empty."""
    p = dict(DEFAULTS); p.update(params)
    rng = np.random.default_rng(seed)
    root = _root(name, location, rotation_z, collection)
    if region is None:
        R = regions()
        zones = [("star", R["porcelain_star"], 90.0, p["star_origin"], p["porcelain_color"]),
                 ("bar", R["porcelain_bar"], 0.0, p["bar_origin"], p["bar_zone_color"] or p["porcelain_color"])]
    else:
        zones = [("zone", region, params.get("angle", 90.0), params.get("origin", p["star_origin"]),
                  p["porcelain_color"])]
    for zname, reg, ang, org, colr in zones:
        acc = MeshAcc(attrs=("tile_rand",))
        pieces = tile_pieces(reg, p["tile_w"], p["tile_l"], p["tile_gap"], p["tile_stagger"], org, ang)
        lip = p["tile_lippage"]
        for pc, j, i in pieces:
            c = pc.centroid
            dz = rng.normal(0, lip * 0.5)
            ax, ay = rng.normal(0, lip / 0.6, 2) * 0.5
            zfun = (lambda X, Y, c=c, dz=dz, ax=ax, ay=ay: dz + ax * (X - c.x) + ay * (Y - c.y))
            add_slab(acc, pc, 0.0, -0.0025, p["tile_bevel"], 0.0007, 0, zfun, tile_rand=float(rng.random()))
        ob = acc.build(f"{name}_{zname}", [mat_porcelain(p, color=colr)], collection)
        _child(ob, root)
        if p["grout"]:
            g = _grout_plane(reg, -0.0018, mat_grout(p["porcelain_grout"], "M5_grout_porcelain"),
                             f"{name}_{zname}_grout", collection)
            _child(g, root)
    return root


def _grout_plane(region, z, mat, name, collection):
    from mathutils.geometry import tessellate_polygon
    acc = MeshAcc()
    for pc in _polys(region.buffer(0.004, join_style=2)):
        loops = [np.asarray(pc.exterior.coords)[:-1]] + [np.asarray(r.coords)[:-1] for r in pc.interiors]
        allp = np.concatenate(loops)
        tris = tessellate_polygon([[(x, y, 0.0) for x, y in L] for L in loops])
        V = np.c_[allp, np.full(len(allp), z)]
        F = []
        for t in tris:
            a, b_, c = t
            P = allp[[a, b_, c]]
            cr = (P[1, 0] - P[0, 0]) * (P[2, 1] - P[0, 1]) - (P[1, 1] - P[0, 1]) * (P[2, 0] - P[0, 0])
            F.append([a, b_, c] if cr > 0 else [a, c, b_])
        acc.add(V, F, 0)
    return acc.build(name, [mat], collection)


# ============================================================================================ hex marble
def _hex_template(Rt, rise, end_slope):
    """Facets of one faceted hex (pointy ends along +x). Returns list of (polygon xy (k,2), plane (a,b,c)) with
    z = a*x + b*y + c, and the outline (6,2). Height = min over edge planes; flats slope s, ends slope s*end_slope."""
    ang = np.radians(np.arange(6) * 60.0)
    V = np.c_[Rt * np.cos(ang), Rt * np.sin(ang)]           # v0 = +x point
    apo = Rt * math.sqrt(3) / 2
    s = rise / apo
    planes = []
    for i in range(6):
        a, b = V[i], V[(i + 1) % 6]
        mid = (a + b) / 2
        n = -mid / np.linalg.norm(mid)                         # inward normal
        flat = abs(mid[0]) < 1e-9 * Rt + 1e-12 or abs(n[0]) < 1e-6
        si = s if flat else s * end_slope
        # d(p) = n.(p - a); z = si * d
        planes.append((si * n[0], si * n[1], -si * (n @ a)))
    facets = []
    for i in range(6):
        poly = V.copy()
        for j in range(6):
            if j == i:
                continue
            # keep z_i <= z_j  <=>  (a_i-a_j) x + (b_i-b_j) y + (c_i-c_j) <= 0
            A = planes[i][0] - planes[j][0]; B = planes[i][1] - planes[j][1]; C = planes[i][2] - planes[j][2]
            poly = _clip_halfplane(poly, A, B, C)
            if len(poly) < 3:
                break
        if len(poly) >= 3:
            facets.append((poly, planes[i]))
    return facets, V, planes


def _clip_halfplane(poly, A, B, C):
    out = []
    n = len(poly)
    for k in range(n):
        P = poly[k]; Q = poly[(k + 1) % n]
        fp = A * P[0] + B * P[1] + C; fq = A * Q[0] + B * Q[1] + C
        if fp <= 1e-12:
            out.append(P)
        if (fp < -1e-12 and fq > 1e-12) or (fp > 1e-12 and fq < -1e-12):
            t = fp / (fp - fq)
            out.append(P + t * (Q - P))
    return np.array(out) if out else np.zeros((0, 2))


def build_hex_marble(region=None, location=(0, 0, 0), rotation_z=0.0, collection=None, seed=11,
                     name="M5_hex_marble", **params):
    p = dict(DEFAULTS); p.update(params)
    rng = np.random.default_rng(seed)
    root = _root(name, location, rotation_z, collection)
    region = region if region is not None else regions()["hex"]
    R = p["hex_R"]; Rt = R - p["hex_gap"] / math.sqrt(3)
    facets, Vh, planes = _hex_template(Rt, p["hex_rise"], p["hex_end_slope"])
    ang = math.radians(p["hex_angle"]); ca, sa = math.cos(ang), math.sin(ang)
    ox, oy = p["hex_origin"]
    # lattice (pointy along x): columns 1.5R apart, rows sqrt(3)R apart, odd columns shifted half a row
    reg_l = affinity.rotate(affinity.translate(region, -ox, -oy), -p["hex_angle"], origin=(0, 0))
    minx, miny, maxx, maxy = reg_l.bounds
    shapely.prepare(reg_l)
    acc = MeshAcc(attrs=("tile_rand",))
    zb = -0.003
    cols = range(int(minx / (1.5 * R)) - 2, int(maxx / (1.5 * R)) + 3)
    for i in cols:
        cx = 1.5 * R * i
        rows = range(int(miny / (math.sqrt(3) * R)) - 2, int(maxy / (math.sqrt(3) * R)) + 3)
        for j in rows:
            cy = math.sqrt(3) * R * (j + 0.5 * (i % 2))
            hexp = Polygon(Vh + (cx, cy))
            if not reg_l.intersects(hexp):
                continue
            full = reg_l.contains(hexp)
            tr = float(rng.random())
            dz = rng.normal(0, 0.0002)
            tilt = rng.normal(0, 0.0002 / R, 2)
            def zf(X, Y, pl):  # plane z + lippage
                return pl[0] * (X - cx) + pl[1] * (Y - cy) + pl[2] + dz + tilt[0] * (X - cx) + tilt[1] * (Y - cy)
            if full:
                pieces = [(fp + (cx, cy), pl) for fp, pl in facets]
                outline = Vh + (cx, cy)
            else:
                clip = hexp.intersection(reg_l)
                if clip.area < 0.0012:
                    continue
                pieces = []
                for fp, pl in facets:
                    g = Polygon(fp + (cx, cy)).intersection(clip)
                    for pc in _polys(g):
                        if pc.area > 1e-7:
                            pieces.append((_ccw(np.asarray(pc.exterior.coords)[:-1]), pl))
                outs = _polys(clip)
                if not outs:
                    continue
                outline = _ccw(np.asarray(max(outs, key=lambda g: g.area).exterior.coords)[:-1])
            for fp, pl in pieces:
                X = fp[:, 0]; Y = fp[:, 1]
                Z = zf(X, Y, pl)
                acc.add(np.c_[X, Y, Z], [list(range(len(fp)))], 0, tile_rand=tr)
            # walls: z at the outline = min of the planes (continuous height field)
            Zo = np.min([zf(outline[:, 0], outline[:, 1], pl) for pl in planes], axis=0)
            n = len(outline)
            Vw = np.r_[np.c_[outline, Zo], np.c_[outline, np.full(n, zb)]]
            acc.add(Vw, [[n + k, n + (k + 1) % n, (k + 1) % n, k] for k in range(n)], 0, tile_rand=tr)
    ob = acc.build(name + "_tiles", [mat_marble(p)], collection)
    # back to region frame
    ob.data.transform(_mat2d(ang, ox, oy))
    _child(ob, root)
    if p["grout"]:
        _child(_grout_plane(region, -0.0012, mat_grout(p["marble_grout"], "M5_grout_marble"),
                            name + "_grout", collection), root)
    if p["hex_edge_strip"]:
        for k, pc in enumerate(_polys(region)):
            _child(build_transition_strip(np.asarray(pc.exterior.coords), width=0.008, closed=True,
                                          name=f"{name}_edge{k}", collection=collection), root)
    return root


def _mat2d(ang, ox, oy):
    from mathutils import Matrix
    return Matrix.Translation((ox, oy, 0)) @ Matrix.Rotation(ang, 4, "Z")


# ============================================================================================ mosaic strip
def _path_frames(pts, step):
    """Resample a polyline at ~step; returns points and left normals."""
    P = np.asarray(pts, float)
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    s = np.r_[0, np.cumsum(seg)]
    n = max(2, int(round(s[-1] / step)) + 1)
    ss = np.linspace(0, s[-1], n)
    Q = np.c_[np.interp(ss, s, P[:, 0]), np.interp(ss, s, P[:, 1])]
    T = np.gradient(Q, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    Nl = np.stack([-T[:, 1], T[:, 0]], 1)
    return Q, Nl


def build_mosaic_strip(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=21, name="M5_bar_mosaic",
                       layout=None, **params):
    """The white 1" hex mosaic with black flowers and a white/black liner border along the bar front."""
    p = dict(DEFAULTS); p.update(params)
    rng = np.random.default_rng(seed)
    root = _root(name, location, rotation_z, collection)
    R_ = regions(**(layout or {}))
    strip = R_["mosaic"]
    outer = R_["mosaic_outer"]
    acc = MeshAcc(attrs=("tile_rand", "chip_black"))
    # ---- border liners (outer white row, black row) along the outer edge; inward = toward the die
    Q, Nl = _path_frames(outer, p["liner_len"])
    # make the normal point into the strip
    mid = len(Q) // 2
    if not strip.contains(Point(*(Q[mid] + Nl[mid] * 0.05))):
        Nl = -Nl
    g = p["chip_gap"]; w = p["liner_w"]
    wb = p["liner_black_w"]
    bands = [(g / 2, g / 2 + w, 0.0), (1.5 * g + w, 1.5 * g + w + wb, 1.0)]
    clipper = strip.buffer(-0.0005)
    shapely.prepare(clipper)
    for t0, t1, black in bands:
        for k in range(len(Q) - 1):
            a0 = Q[k] + Nl[k] * t0; a1 = Q[k + 1] + Nl[k + 1] * t0
            b0 = Q[k] + Nl[k] * t1; b1 = Q[k + 1] + Nl[k + 1] * t1
            T = (Q[k + 1] - Q[k]); T /= max(np.linalg.norm(T), 1e-9)
            sh = T * g / 2
            quad = Polygon([a0 + sh, a1 - sh, b1 - sh, b0 + sh])
            if not quad.is_valid or quad.area < 1e-6:
                continue
            pc = quad if clipper.contains(quad) else quad.intersection(clipper)
            for pp in _polys(pc):
                if pp.area > 4e-5:
                    add_slab(acc, pp, 0.0, -0.002, p["chip_bevel"], p["chip_drop"], 0,
                             tile_rand=float(rng.random()), chip_black=black)
    # ---- field of hex chips (flat-topped rows along x)
    field = strip.difference(LineString(outer).buffer(w + wb + 2.5 * g, cap_style=2)).buffer(-g / 2)
    pitch = p["chip_across"] + g            # centre spacing along a row (flat-to-flat + joint)
    rc = p["chip_across"] / math.sqrt(3)    # chip circumradius
    Rl = pitch / math.sqrt(3)               # lattice circumradius
    ang = np.radians(np.arange(6) * 60.0 + 30.0)   # flat top/bottom? -> pointy sides: rows along x
    tmpl = np.c_[rc * np.cos(ang), rc * np.sin(ang)]
    minx, miny, maxx, maxy = field.bounds
    dy = 1.5 * Rl
    ys = np.arange(miny - dy, maxy + dy, dy)
    centers = []
    for r_i, y in enumerate(ys):
        off = 0.5 * pitch * (r_i % 2)
        xs = np.arange(minx - pitch + off, maxx + pitch, pitch)
        centers.append(np.c_[xs, np.full(len(xs), y), np.full(len(xs), r_i)])
    C = np.concatenate(centers)
    nC = len(C)
    x0 = minx - pitch
    dc = np.round((C[:, 0] - x0) / (pitch / 2)).astype(int)
    rr = C[:, 2].astype(int)
    index = {(int(a), int(b)): k for k, (a, b) in enumerate(zip(rr, dc))}
    # flowers: staggered lattice of rosette centres, snapped to a chip; the 6 neighbours turn black
    fs = p["flower_spacing"]
    black = np.zeros(nC, bool)
    centre_of_flower = np.zeros(nC, bool)
    for k, y in enumerate(np.arange(miny + fs * 0.45, maxy, fs * math.sqrt(3) / 2)):
        for x in np.arange(minx + fs * 0.35 + (k % 2) * fs / 2, maxx, fs):
            r = int(round((y - ys[0]) / dy))
            c = int(round((x - x0) / (pitch / 2)))
            if (c - r) % 2:
                c += 1
            if (r, c) not in index:
                continue
            petals = [(r, c - 2), (r, c + 2), (r - 1, c - 1), (r - 1, c + 1), (r + 1, c - 1), (r + 1, c + 1)]
            ks = [index.get(q) for q in petals]
            if any(q is None for q in ks):
                continue
            # the whole rosette must sit inside the field
            pts = [Point(*C[q, :2]) for q in ks]
            if not all(field.contains(pt.buffer(rc)) for pt in pts):
                continue
            for q in ks:
                black[q] = True
            centre_of_flower[index[(r, c)]] = True
    polys = shapely.polygons([tmpl + C[k, :2] for k in range(nC)])
    shapely.prepare(field)
    inside = shapely.contains(field, polys)
    hit = shapely.intersects(field, polys)
    # fast path: full chips from a template (inset ring top, cushion ring, wall to the bed)
    apo = rc * math.sqrt(3) / 2
    inn = tmpl * (apo - p["chip_bevel"]) / apo
    zb = -0.002
    tv = np.r_[np.c_[inn, np.zeros(6)], np.c_[tmpl, np.full(6, -p["chip_drop"])], np.c_[tmpl, np.full(6, zb)]]
    tf = [list(range(6))]
    tf += [[6 + i, 6 + (i + 1) % 6, (i + 1) % 6, i] for i in range(6)]
    tf += [[12 + i, 12 + (i + 1) % 6, 6 + (i + 1) % 6, 6 + i] for i in range(6)]
    full = np.nonzero(inside)[0]
    rnd = rng.random(nC)
    jit = rng.normal(0, 0.00012, nC)
    for k in full:
        V = tv + (C[k, 0], C[k, 1], 0.0)
        V[:12, 2] += jit[k]
        acc.add(V, tf, 0, tile_rand=float(rnd[k]), chip_black=float(black[k]))
    for k in np.nonzero(hit & ~inside)[0]:
        g = polys[k].intersection(field)
        for pc in _polys(g):
            if pc.area > 0.12 * polys[k].area:
                add_slab(acc, pc, 0.0, zb, p["chip_bevel"], p["chip_drop"], 0,
                         tile_rand=float(rnd[k]), chip_black=float(black[k]))
    ob = acc.build(name + "_chips", [mat_mosaic(p)], collection)
    _child(ob, root)
    if p["grout"]:
        _child(_grout_plane(strip, -0.0010, mat_grout(p["mosaic_grout"], "M5_grout_mosaic"),
                            name + "_grout", collection), root)
    ob["n_chips"] = int(len(full))
    ob["n_flowers"] = int(centre_of_flower.sum())
    return root


# ============================================================================================ rugs
def rug_outline(shape, size, corner=0.5, n=360):
    """Closed outline (n,2) and outward normals of an ellipse or a rounded rectangle centred at 0."""
    a, b = size
    if shape == "ellipse":
        t = np.linspace(0, 2 * np.pi, n, endpoint=False)
        P = np.c_[a * np.cos(t), b * np.sin(t)]
        Nn = np.c_[np.cos(t) / a, np.sin(t) / b]
    else:
        r = min(corner, a, b)
        ax, by = a - r, b - r
        per = 4 * (ax + by) + 2 * np.pi * r
        s = np.linspace(0, per, n, endpoint=False)
        P = np.zeros((n, 2)); Nn = np.zeros((n, 2))
        segs = [("L", (ax, -by), (ax, by), (1, 0)), ("A", (ax, by), 0.0),
                ("L", (ax, by), (-ax, by), (0, 1)), ("A", (-ax, by), 0.5 * np.pi),
                ("L", (-ax, by), (-ax, -by), (-1, 0)), ("A", (-ax, -by), np.pi),
                ("L", (-ax, -by), (ax, -by), (0, -1)), ("A", (ax, -by), 1.5 * np.pi)]
        lens = [2 * by, 0.5 * np.pi * r, 2 * ax, 0.5 * np.pi * r, 2 * by, 0.5 * np.pi * r, 2 * ax, 0.5 * np.pi * r]
        cum = np.r_[0, np.cumsum(lens)]
        for k, sg in enumerate(segs):
            m = (s >= cum[k]) & (s < cum[k + 1])
            u = s[m] - cum[k]
            if sg[0] == "L":
                p0, p1, nn = np.array(sg[1]), np.array(sg[2]), np.array(sg[3], float)
                d = (p1 - p0) / max(np.linalg.norm(p1 - p0), 1e-9)
                P[m] = p0 + u[:, None] * d + nn * r
                Nn[m] = nn
            else:
                c = np.array(sg[1]); phi = sg[2] + u / r
                Nn[m] = np.c_[np.cos(phi), np.sin(phi)]
                P[m] = c + r * Nn[m]
    Nn /= np.linalg.norm(Nn, axis=1, keepdims=True)
    return P, Nn


def build_rug(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=31, name="M5_rug", shape="ellipse",
              size=(2.0, 1.5), band=0.35, corner=0.55, **params):
    """A bound rug: binding roll, heathered loop border band, carved (higher) cut-pile field.
    location = centre on the floor; size = semi-axes (ellipse) or half-extents (roundrect)."""
    p = dict(DEFAULTS); p.update(params)
    H = p["rug_h"]; cv = p["rug_carve"]
    rng = np.random.default_rng(seed)
    P, Nn = rug_outline(shape, size, corner, n=int(np.clip(2 * np.pi * max(size) / 0.02, 180, 1600)))
    # profile across the edge (inward distance t, z); border band to t=band, field beyond
    prof = [(0.0, 0.0), (0.0, H * 0.55), (0.0012, H * 0.85), (0.004, H * 1.00), (0.008, H * 1.02),
            (0.011, H * 0.93), (0.014, H * 0.97), (0.03, H), (band - 0.006, H), (band - 0.002, H * 0.97),
            (band - 0.0005, H * 1.04), (band + 0.0015, H + cv * 0.85), (band + 0.006, H + cv)]
    lim = min(size) if shape != "ellipse" else min(size) ** 2 / max(size)
    t_in = [band + 0.006 + k * 0.25 for k in range(1, 40) if band + 0.006 + k * 0.25 < 0.8 * lim]
    prof += [(t, H + cv) for t in t_in]
    n = len(P)
    rings = []
    for t, z in prof:
        Q = P - t * Nn
        rings.append(np.c_[Q, np.full(n, z)])
    V = np.concatenate(rings + [np.array([[0.0, 0.0, H + cv]])])
    faces, mi = [], []
    nb = len(prof)
    for r in range(nb - 1):
        mid_t = 0.5 * (prof[r][0] + prof[r + 1][0])
        m = 0 if mid_t < 0.0135 else (1 if mid_t < band else 2)
        for i in range(n):
            j = (i + 1) % n
            faces.append([r * n + i, r * n + j, (r + 1) * n + j, (r + 1) * n + i][::-1])
            mi.append(m)
    c = len(V) - 1
    for i in range(n):
        faces.append([(nb - 1) * n + i, (nb - 1) * n + (i + 1) % n, c][::-1])
        mi.append(2)
    me = bpy.data.meshes.new(name)
    me.from_pydata(V.tolist(), [], faces)
    for m in (mat_rug(p["rug_binding"], "M5_rug_binding", "border"), mat_rug(p["rug_border"], "M5_rug_border", "border"),
              mat_rug(p["rug_field"], "M5_rug_field", "field")):
        me.materials.append(m)
    me.polygons.foreach_set("material_index", np.asarray(mi, np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    me.update()
    ob = bpy.data.objects.new(name, me)
    ob.location = location
    ob.rotation_euler = (0, 0, rotation_z)
    # fix normals up (faces were built CW from above by construction -> check)
    if me.polygons[len(faces) - 1].normal.z < 0:
        for poly in me.polygons:
            poly.flip()
        me.update()
    return _link(ob, collection)


def build_rug_pile(rug_obj, shape, size, band, corner=0.55, focus=(0.0, 0.0), radius=0.6, seed=7, H=None,
                   carve=None, spacing=0.0032, name=None, collection=None):
    """Real yarn for close-ups: hair curves over the part of a rug within `radius` of `focus` (rug-local xy).
    Field = cut-pile tufts (taller, leaning), border = short loop-pile stubs. ~ (pi r^2 / spacing^2) strands."""
    p = dict(DEFAULTS)
    H = H if H is not None else p["rug_h"]; carve = carve if carve is not None else p["rug_carve"]
    rng = np.random.default_rng(seed)
    P, Nn = rug_outline(shape, size, corner, n=720)
    outline = Polygon(P)
    inner = Polygon(P - band * Nn).buffer(0)
    n_est = int(math.pi * radius ** 2 / spacing ** 2)
    pts = np.asarray(focus) + rng.uniform(-radius, radius, (int(n_est * 1.3), 2))
    pts = pts[np.hypot(*(pts - focus).T) < radius]
    shapely.prepare(outline); shapely.prepare(inner)
    inside = shapely.contains_xy(outline.buffer(-0.012), pts[:, 0], pts[:, 1])
    pts = pts[inside]
    in_field = shapely.contains_xy(inner.buffer(0.0015), pts[:, 0], pts[:, 1])
    k = len(pts)
    lean = rng.normal(0, 0.35, (k, 2))
    zb = np.where(in_field, H + carve - 0.003, H - 0.003)
    L = np.where(in_field, rng.uniform(0.0045, 0.0065, k), rng.uniform(0.0022, 0.0032, k))
    pos = np.zeros((k, 3, 3))
    for j, f in enumerate((0.0, 0.55, 1.0)):
        bend = f * f
        pos[:, j, 0] = pts[:, 0] + lean[:, 0] * L * bend * (1.0 if j else 0)
        pos[:, j, 1] = pts[:, 1] + lean[:, 1] * L * bend * (1.0 if j else 0)
        pos[:, j, 2] = zb + L * f
    cv = bpy.data.hair_curves.new(name or (rug_obj.name + "_pile"))
    cv.add_curves([3] * k)
    cv.position_data.foreach_set("vector", pos.reshape(-1).astype(np.float32))
    rad = cv.attributes.get("radius") or cv.attributes.new("radius", "FLOAT", "POINT")
    r = np.where(in_field, 0.00075, 0.0008)
    rad.data.foreach_set("value", np.repeat(r[:, None] * np.array([1.0, 0.8, 0.45]), 1, 0).reshape(-1).astype(np.float32))
    pa = cv.attributes.new("in_field", "FLOAT", "CURVE")
    pa.data.foreach_set("value", in_field.astype(np.float32))
    cv.materials.append(_pile_material(p))
    ob = bpy.data.objects.new(cv.name, cv)
    _link(ob, collection)
    ob.parent = rug_obj
    ob.matrix_parent_inverse.identity()
    ob["n_strands"] = int(k)
    return ob


def _pile_material(p, name="M5_rug_yarn"):
    m, nt = _mat(name)
    if nt is None:
        return m
    N = _N(nt)
    out = N("ShaderNodeOutputMaterial"); b = N("ShaderNodeBsdfPrincipled")
    N.L(b.outputs[0], out.inputs[0])
    f = N.attr("in_field")
    fc = N.rgb("field", p["rug_field"]); bc = N.rgb("border", p["rug_border"])
    hi = N("ShaderNodeHairInfo")
    rnd = hi.outputs["Random"]
    # heathered border plies, slightly varied field yarn; tips lighter than roots
    bh = N.mix(N.math("GREATER_THAN", rnd, 0.5), N.mix(0.35, bc, (0, 0, 0, 1)), N.mix(0.2, bc, (1, 1, 1, 1)))
    fy = N.mix(N.math("MULTIPLY", rnd, 0.6), fc, N.mix(0.3, fc, (1, 1, 1, 1)))
    c = N.mix(f, bh, fy)
    c = N.mix(N.math("SUBTRACT", 1.0, hi.outputs["Intercept"]), c, N.mix(0.6, c, (0, 0, 0, 1)))
    N.L(c, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.75
    b.inputs["Sheen Weight"].default_value = 0.3
    return m


# ============================================================================================ strips
def build_transition_strip(points, location=(0, 0, 0), rotation_z=0.0, collection=None, seed=0,
                           name="M5_strip", width=0.05, height=0.0025, closed=False, **params):
    """Brushed stainless low-profile strip swept along a polyline (floor plane). Brushing runs along the strip."""
    P = np.asarray(points, float)[:, :2]
    if closed and np.allclose(P[0], P[-1]):
        P = P[:-1]
    w = width / 2
    prof = [(-w, 0.0), (-w + 0.0015, height * 0.75), (-w + 0.004, height), (w - 0.004, height),
            (w - 0.0015, height * 0.75), (w, 0.0)]
    straight = (len(P) == 2)
    if straight:
        d = P[1] - P[0]; L = float(np.linalg.norm(d)); ang = math.atan2(d[1], d[0])
        Q = np.array([[0.0, 0.0], [L, 0.0]]); Nl = np.array([[0.0, 1.0], [0.0, 1.0]])
    else:
        Q = P
        T = np.gradient(np.r_[Q, Q[:1]] if closed else Q, axis=0)[:len(Q)]
        T /= np.linalg.norm(T, axis=1, keepdims=True)
        Nl = np.stack([-T[:, 1], T[:, 0]], 1)
    n = len(Q); m = len(prof)
    V = []
    for k in range(n):
        for (u, z) in prof:
            V.append((Q[k, 0] + Nl[k, 0] * u, Q[k, 1] + Nl[k, 1] * u, z))
    F = []
    segs = n if closed else n - 1
    for k in range(segs):
        k2 = (k + 1) % n
        for j in range(m - 1):
            F.append([k * m + j, k2 * m + j, k2 * m + j + 1, k * m + j + 1])
    if not closed:
        F.append(list(range(m))[::-1])
        F.append([(n - 1) * m + j for j in range(m)])
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], F)
    me.materials.append(mat_stainless())
    me.update()
    ob = bpy.data.objects.new(name, me)
    if straight:
        ob.location = (location[0] + P[0, 0], location[1] + P[0, 1], location[2])
        ob.rotation_euler = (0, 0, ang)
    else:
        ob.location = location
    return _link(ob, collection)


# ============================================================================================ everything
def build_floors(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=5, name="M5_floors", layout=None,
                 **params):
    """The whole main-room floor in the M0 frame. Returns the root Empty; parts are children."""
    p = dict(DEFAULTS); p.update(params)
    L = dict(LAYOUT); L.update(layout or {})
    R = regions(**(layout or {}))
    root = _root(name, location, rotation_z, collection)
    if p["porcelain"]:
        for zname, reg, ang, org, colr in [("star", R["porcelain_star"], 90.0, p["star_origin"], p["porcelain_color"]),
                                           ("bar", R["porcelain_bar"], 0.0, p["bar_origin"],
                                            p["bar_zone_color"] or p["porcelain_color"])]:
            q = dict(params); q.update(angle=ang, origin=org, porcelain_color=colr)
            _child(build_porcelain(reg, collection=collection, seed=seed + len(zname), name=f"M5_porcelain_{zname}", **q),
                   root)
    if p["hex_marble"]:
        _child(build_hex_marble(R["hex"], collection=collection, seed=seed + 11, **params), root)
    if p["mosaic"]:
        _child(build_mosaic_strip(collection=collection, seed=seed + 21, layout=layout, **params), root)
    if p["rugs"]:
        for k, rg in enumerate(L["rugs"]):
            ob = build_rug((rg["center"][0], rg["center"][1], 0.0), math.radians(rg.get("rot", 0.0)), collection,
                           seed + 31 + k, rg["name"], rg["shape"], rg["size"], rg.get("band", 0.35),
                           rg.get("corner", 0.55), **params)
            _child(ob, root)
            ob.matrix_parent_inverse.identity()
    if p["strips"]:
        for s in L["strips"]:
            _child(build_transition_strip(s["points"], collection=collection, name="M5_" + s["name"],
                                          width=s.get("width", 0.05)), root)
    return root
