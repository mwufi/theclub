"""M22 shelf objets: everything that sits on the cube bookcase (IMG_4990) and the curved shelf wall (IMG_4980-4982).

ORIGINAL pieces only: invented books (titles, authors, publisher marks in tex/), our own monoline letter design
for the S-F-O tiles (rasterised here from stroke definitions, no font), generic puzzle pieces / stacking blocks,
a generic red wire suspension-bridge model, hand-built vessels and plants.

Builders follow the shared contract (location, rotation_z, collection, seed, **params) -> root Empty:
    book_run_obj, book_stack_obj, letter_tile, letter_tiles, puzzle_piece, block_tower, wire_bridge,
    ring_vase, dried_bunch, stone_sphere, pebble, air_plant, orb_pot, snake_plant, amber_jar, amber_bowl,
    marble_bookend
Dressers:
    dress_bookcase(bookcase_root, layout="4990", seed=22)   # reads M21's root["cells"] (JSON list)
    dress_cell(cell, content, parent, collection, seed)     # one cell, content name from CONTENTS
    dress_shelf(x0, x1, z, depth, height, ..., style="greige")  # a run of shelf (curved shelf wall / back bar)
Frames: an objet's front faces local -Y, z = 0 is the surface it stands on, origin at the footprint centre.
A cell's frame: x along the run (x0..x1), "in" = from y_front toward y_back, z up from the cell floor.
"""
import json
import math
import os
import random

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
TEX_DIR = os.path.join(HERE, "tex")
TAU = 2.0 * math.pi
PFX = "so_"


# ======================================================================================================
# small helpers
# ======================================================================================================
def _srgb(c):
    """'rrggbb' or 0-255 tuple -> linear float tuple."""
    if isinstance(c, str):
        c = tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
    return tuple(((v / 255.0) ** 2.2) for v in c[:3])


def _coll(collection):
    return collection or bpy.context.scene.collection


def _root(name, location=(0, 0, 0), rotation_z=0.0, collection=None, parent=None):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "PLAIN_AXES"
    e.empty_display_size = 0.05
    _coll(collection).objects.link(e)
    if parent is not None:
        e.parent = parent
    e.location = location
    e.rotation_euler = (0, 0, rotation_z)
    return e


def _M(loc=(0, 0, 0), rz=0.0, ry=0.0, rx=0.0, scale=None):
    m = Matrix.Translation(Vector(loc)) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(ry, 4, "Y") @ \
        Matrix.Rotation(rx, 4, "X")
    if scale is not None:
        m = m @ Matrix.Diagonal(Vector((*scale, 1.0)))
    return m


def _np_mat(m):
    return np.array([list(r) for r in m], dtype=np.float64)


# ======================================================================================================
# mesh accumulator: parts in their own frames, merged into one object, with attributes
#   so_lc  (POINT vector)  part-local coordinates (+ random offset) -> grain / veins per part
#   so_rnd (FACE float)    per-part random
#   so_col (FACE colour)   per-part base colour (books, leaves)
#   so_tex (FACE float)    0 plain, 1 spine atlas, 2 cover atlas, 3 page block
#   UVMap                  per corner
# ======================================================================================================
class Acc:
    def __init__(self):
        self.V, self.LC, self.F, self.UV, self.MI = [], [], [], [], []
        self.COL, self.TEX, self.RND, self.SM = [], [], [], []
        self.mats = []
        self.n = 0

    def mi(self, name):
        if name not in self.mats:
            self.mats.append(name)
        return self.mats.index(name)

    def add(self, V, F, mat, M=None, UV=None, lc=None, lc_off=(0, 0, 0), col=(0.8, 0.8, 0.8), tex=0, rnd=0.0,
            smooth=True, face_mat=None, face_tex=None):
        """V (n,3) local; F list of index tuples; UV: list (per face) of lists of (u,v) or None -> box map (m)."""
        V = np.asarray(V, dtype=np.float64).reshape(-1, 3)
        lcv = (V if lc is None else np.asarray(lc, dtype=np.float64).reshape(-1, 3)) + np.asarray(lc_off)
        if M is not None:
            A = _np_mat(M)
            W = V @ A[:3, :3].T + A[:3, 3]
        else:
            W = V
        base = self.n
        self.V.append(W)
        self.LC.append(lcv)
        if UV is None:
            UV = _box_uv(V, F)
        im = self.mi(mat)
        fmi = [im] * len(F) if face_mat is None else [self.mi(m) for m in face_mat]
        ftx = [tex] * len(F) if face_tex is None else face_tex
        for k, f in enumerate(F):
            self.F.append(tuple(i + base for i in f))
            self.UV.append(UV[k])
            self.MI.append(fmi[k])
            self.TEX.append(ftx[k])
            self.COL.append(col)
            self.RND.append(rnd)
            self.SM.append(smooth)
        self.n += len(V)

    def add_bm(self, bm, mat, M=None, uv_fn=None, **kw):
        bm.verts.ensure_lookup_table()
        V = np.array([v.co[:] for v in bm.verts])
        F = [tuple(v.index for v in f.verts) for f in bm.faces]
        UV = None
        if uv_fn is not None:
            UV = []
            for f in bm.faces:
                UV.append([uv_fn(v.co, f.normal) for v in f.verts])
        self.add(V, F, mat, M=M, UV=UV, **kw)

    def build(self, name, collection=None, parent=None, weighted_normals=False, solidify=0.0):
        if self.n == 0:
            return None
        V = np.concatenate(self.V)
        me = bpy.data.meshes.new(name)
        me.from_pydata(V.tolist(), [], self.F)
        me.update()
        for m in self.mats:
            me.materials.append(mat(m))
        nf = len(self.F)
        me.polygons.foreach_set("material_index", self.MI)
        me.polygons.foreach_set("use_smooth", self.SM)
        lc = me.attributes.new("so_lc", "FLOAT_VECTOR", "POINT")
        lc.data.foreach_set("vector", np.concatenate(self.LC).ravel())
        a = me.attributes.new("so_rnd", "FLOAT", "FACE")
        a.data.foreach_set("value", self.RND)
        a = me.attributes.new("so_tex", "FLOAT", "FACE")
        a.data.foreach_set("value", self.TEX)
        a = me.attributes.new("so_col", "FLOAT_COLOR", "FACE")
        cols = np.ones((nf, 4))
        cols[:, :3] = np.array(self.COL)
        a.data.foreach_set("color", cols.ravel())
        uv = me.uv_layers.new(name="UVMap")
        flat = [c for f in self.UV for c in f]
        uv.data.foreach_set("uv", np.array(flat, dtype=np.float64).ravel())
        ob = bpy.data.objects.new(name, me)
        _coll(collection).objects.link(ob)
        if parent is not None:
            ob.parent = parent
        if solidify:
            s = ob.modifiers.new("solidify", "SOLIDIFY")
            s.thickness = solidify
            s.offset = 0.0
        if weighted_normals:
            ob.modifiers.new("wn", "WEIGHTED_NORMAL").keep_sharp = True
        return ob


def _box_uv(V, F):
    out = []
    for f in F:
        P = V[list(f)]
        if len(f) >= 3:
            n = np.cross(P[1] - P[0], P[2] - P[0])
        else:
            n = np.array([0, 0, 1.0])
        ax = int(np.argmax(np.abs(n)))
        a, b = [(1, 2), (0, 2), (0, 1)][ax]
        out.append([(p[a], p[b]) for p in P])
    return out


def bm_rbox(w, d, h, r=0.002, seg=2, center_z=False):
    """Rounded box, x in +-w/2, y in +-d/2, z in 0..h (or centred)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(w, d, h), verts=bm.verts)
    if not center_z:
        bmesh.ops.translate(bm, vec=(0, 0, h / 2), verts=bm.verts)
    if r > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=r, segments=seg, profile=0.5, affect="EDGES",
                        clamp_overlap=True)
    bm.normal_update()
    return bm


def lathe(acc, prof, mat, M=None, n=48, rnd=0.0, col=(0.8, 0.8, 0.8), rmod=None, smooth=True, lc_off=(0, 0, 0)):
    """Revolve profile [(r, z), ...] about z. r == 0 points become poles. rmod(theta, z, r) -> r'."""
    V, F, UV, LC = [], [], [], []
    rings = []
    L = [0.0]
    for i in range(1, len(prof)):
        L.append(L[-1] + math.hypot(prof[i][0] - prof[i - 1][0], prof[i][1] - prof[i - 1][1]))
    for k, (r, z) in enumerate(prof):
        if r <= 1e-7:
            rings.append([len(V)])
            V.append((0, 0, z))
            continue
        ring = []
        for j in range(n):
            th = TAU * j / n
            rr = rmod(th, z, r) if rmod else r
            ring.append(len(V))
            V.append((rr * math.cos(th), rr * math.sin(th), z))
        rings.append(ring)
    for k in range(len(rings) - 1):
        A, B = rings[k], rings[k + 1]
        if len(A) == 1 and len(B) == 1:
            continue
        for j in range(n):
            j1 = (j + 1) % n
            u0, u1 = j / n, (j + 1) / n
            v0, v1 = L[k], L[k + 1]
            if len(A) == 1:
                F.append((A[0], B[j1], B[j]))
                UV.append([(u0, v0), (u1, v1), (u0, v1)])
            elif len(B) == 1:
                F.append((A[j], A[j1], B[0]))
                UV.append([(u0, v0), (u1, v0), (u0, v1)])
            else:
                F.append((A[j], A[j1], B[j1], B[j]))
                UV.append([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    # profile goes outward+up: faces as built face outward when the profile runs bottom->top on the outside
    acc.add(np.array(V), F, mat, M=M, UV=UV, rnd=rnd, col=col, smooth=smooth, lc_off=lc_off)


def tube(acc, P, R, mat, M=None, sides=6, col=(0.8, 0.8, 0.8), rnd=0.0, cap=True, lc_s=False):
    """Tube along polyline P (n,3) with radii R (n,) (scalar ok)."""
    P = np.asarray(P, dtype=np.float64)
    n = len(P)
    R = np.full(n, R) if np.isscalar(R) else np.asarray(R)
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-12
    up = np.array([0, 0, 1.0]) if abs(T[0][2]) < 0.9 else np.array([1.0, 0, 0])
    N = np.cross(T[0], up)
    N /= np.linalg.norm(N)
    V, LC, F, UV = [], [], [], []
    s_acc = 0.0
    for i in range(n):
        if i > 0:
            # parallel transport
            N = N - np.dot(N, T[i]) * T[i]
            N /= np.linalg.norm(N) + 1e-12
            s_acc += np.linalg.norm(P[i] - P[i - 1])
        B = np.cross(T[i], N)
        for j in range(sides):
            a = TAU * j / sides
            V.append(P[i] + R[i] * (math.cos(a) * N + math.sin(a) * B))
            LC.append((i / max(1, n - 1), a, s_acc) if lc_s else V[-1])
    for i in range(n - 1):
        for j in range(sides):
            j1 = (j + 1) % sides
            F.append((i * sides + j, i * sides + j1, (i + 1) * sides + j1, (i + 1) * sides + j))
            UV.append([(j / sides, i), ((j + 1) / sides, i), ((j + 1) / sides, i + 1), (j / sides, i + 1)])
    if cap:
        F.append(tuple(reversed(range(sides))))
        UV.append([(0, 0)] * sides)
        F.append(tuple((n - 1) * sides + j for j in range(sides)))
        UV.append([(0, 0)] * sides)
    acc.add(np.array(V), F, mat, M=M, UV=UV, lc=np.array(LC), col=col, rnd=rnd)


def icosphere(acc, r, mat, M=None, sub=3, scale=(1, 1, 1), disp=None, rnd=0.0, col=(0.8, 0.8, 0.8), lc_off=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    for v in bm.verts:
        p = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
        if disp is not None:
            p = p + v.co.normalized() * disp(v.co)
        v.co = p
    acc.add_bm(bm, mat, M=M, rnd=rnd, col=col, lc_off=lc_off)
    bm.free()


def _vnoise(seed):
    """Cheap smooth 3D value noise (sum of random sines) -> callable(Vector) in ~[-1, 1]."""
    rng = random.Random(seed)
    waves = [(Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized() * rng.uniform(0.6, 1.6),
              rng.uniform(0, TAU), rng.uniform(0.5, 1.0)) for _ in range(9)]

    def f(p, freq=1.0):
        s = 0.0
        for d, ph, a in waves:
            s += a * math.sin(d.dot(p) * freq + ph)
        return s / 4.0
    return f


# ======================================================================================================
# materials (built once, all prefixed so_)
# ======================================================================================================
class _NT:
    def __init__(self, mt):
        self.nt = mt.node_tree
        self.N, self.L = self.nt.nodes, self.nt.links

    def n(self, kind, **kw):
        nd = self.N.new(kind)
        for k, v in kw.items():
            if k.startswith("i_"):
                key = k[2:].replace("_", " ")
                sock = nd.inputs.get(key)
                if sock is None:
                    sock = nd.inputs[int(key)] if key.isdigit() else None
                if sock is not None:
                    self.set(sock, v)
            else:
                setattr(nd, k, v)
        return nd

    def set(self, sock, v):
        if hasattr(v, "is_output") or hasattr(v, "links"):
            self.L.new(v, sock)
        else:
            sock.default_value = v

    def math(self, op, a, b=0.0, c=None, clamp=False):
        nd = self.N.new("ShaderNodeMath")
        nd.operation = op
        nd.use_clamp = clamp
        self.set(nd.inputs[0], a)
        self.set(nd.inputs[1], b)
        if c is not None:
            self.set(nd.inputs[2], c)
        return nd.outputs[0]

    def mix(self, fac, a, b):
        nd = self.N.new("ShaderNodeMix")
        nd.data_type = "RGBA"
        self.set(nd.inputs["Factor"], fac)
        self.set(nd.inputs[6], a)
        self.set(nd.inputs[7], b)
        return nd.outputs[2]

    def attr(self, name, kind="GEOMETRY"):
        nd = self.N.new("ShaderNodeAttribute")
        nd.attribute_name = name
        nd.attribute_type = kind
        return nd

    def ramp(self, fac, stops):
        nd = self.N.new("ShaderNodeValToRGB")
        self.set(nd.inputs[0], fac)
        cr = nd.color_ramp
        for i, (p, c) in enumerate(stops):
            e = cr.elements[i] if i < 2 else cr.elements.new(p)
            e.position = p
            e.color = (*c, 1.0) if len(c) == 3 else c
        return nd.outputs[0]


def _new_mat(name):
    mt = bpy.data.materials.new(name)
    mt.use_nodes = True
    nt = mt.node_tree
    for nd in list(nt.nodes):
        if nd.type != "OUTPUT_MATERIAL":
            nt.nodes.remove(nd)
    return mt


def _bsdf(T, mt, **kw):
    b = T.n("ShaderNodeBsdfPrincipled")
    for k, v in kw.items():
        key = {"base": "Base Color", "rough": "Roughness", "metal": "Metallic", "trans": "Transmission Weight",
               "ior": "IOR", "coat": "Coat Weight", "coat_rough": "Coat Roughness", "sheen": "Sheen Weight",
               "sheen_tint": "Sheen Tint", "sss": "Subsurface Weight", "sss_r": "Subsurface Radius",
               "sss_scale": "Subsurface Scale", "spec": "Specular IOR Level", "normal": "Normal",
               "alpha": "Alpha", "emit": "Emission Color", "emit_s": "Emission Strength"}[k]
        T.set(b.inputs[key], v)
    out = [n for n in T.N if n.type == "OUTPUT_MATERIAL"][0]
    T.L.new(b.outputs[0], out.inputs[0])
    return b


def _lc(T):
    return T.attr("so_lc").outputs["Vector"]


def _rnd(T):
    return T.attr("so_rnd").outputs["Fac"]


def _bump(T, h, strength=0.2, dist=0.001):
    b = T.n("ShaderNodeBump", i_Strength=strength, i_Distance=dist)
    T.set(b.inputs["Height"], h)
    return b.outputs[0]


def _noise(T, vec, scale, detail=4.0, rough=0.55, dist=0.0, dim="3D"):
    nd = T.n("ShaderNodeTexNoise", noise_dimensions=dim)
    T.set(nd.inputs["Vector"], vec)
    nd.inputs["Scale"].default_value = scale
    nd.inputs["Detail"].default_value = detail
    nd.inputs["Roughness"].default_value = rough
    nd.inputs["Distortion"].default_value = dist
    return nd


def _img(path, colorspace="sRGB"):
    im = bpy.data.images.get(os.path.basename(path))
    if im is None:
        im = bpy.data.images.load(path)
        im.colorspace_settings.name = colorspace
    return im


def _mat_wood(name, light, dark, rough=0.5, coat=0.25, grain_scale=55.0, whitewash=0.0, tone=0.08):
    """Light hardwood on so_lc (grain along local x of each part) with per-part tone from so_rnd."""
    mt = _new_mat(name)
    T = _NT(mt)
    lc = _lc(T)
    sep = T.n("ShaderNodeSeparateXYZ")
    T.set(sep.inputs[0], lc)
    rnd = _rnd(T)
    # grain coordinates: stretched along x, warped by low noise -> flat-sawn stripes
    comb = T.n("ShaderNodeCombineXYZ")
    T.set(comb.inputs[0], T.math("MULTIPLY", sep.outputs[0], 0.06))
    T.set(comb.inputs[1], T.math("ADD", sep.outputs[1], T.math("MULTIPLY", rnd, 13.7)))
    T.set(comb.inputs[2], T.math("ADD", sep.outputs[2], T.math("MULTIPLY", rnd, 7.1)))
    warp = _noise(T, comb.outputs[0], 6.0, 3.0, 0.5)
    wave = T.n("ShaderNodeTexWave", wave_type="BANDS", bands_direction="Y", wave_profile="SAW")
    T.set(wave.inputs["Vector"], comb.outputs[0])
    wave.inputs["Scale"].default_value = grain_scale
    wave.inputs["Distortion"].default_value = 9.0
    wave.inputs["Detail"].default_value = 3.0
    wave.inputs["Detail Scale"].default_value = 1.5
    g = T.math("POWER", wave.outputs["Fac"], 2.5)
    vm = T.n("ShaderNodeVectorMath", operation="MULTIPLY")
    T.set(vm.inputs[0], lc)
    vm.inputs[1].default_value = (2.0, 60.0, 60.0)
    fine = _noise(T, vm.outputs[0], 1.0)
    f = T.math("ADD", T.math("MULTIPLY", g, 0.65), T.math("MULTIPLY", fine.outputs["Fac"], 0.35))
    f = T.math("ADD", f, T.math("MULTIPLY", T.math("SUBTRACT", warp.outputs["Fac"], 0.5), 0.3))
    col = T.ramp(f, [(0.25, light), (0.85, dark)])
    # per-part tone
    hsv = T.n("ShaderNodeHueSaturation")
    T.set(hsv.inputs["Color"], col)
    T.set(hsv.inputs["Value"], T.math("ADD", 1.0 - tone, T.math("MULTIPLY", rnd, 2 * tone)))
    T.set(hsv.inputs["Hue"], T.math("ADD", 0.49, T.math("MULTIPLY", rnd, 0.02)))
    c = hsv.outputs[0]
    if whitewash > 0:
        c = T.mix(whitewash, c, (0.86, 0.84, 0.80, 1))
    nrm = _bump(T, f, 0.06, 0.0004)
    _bsdf(T, mt, base=c, rough=rough, coat=coat, coat_rough=0.3, normal=nrm)
    return mt


def _mat_book(name):
    mt = _new_mat(name)
    T = _NT(mt)
    uv = T.n("ShaderNodeUVMap", uv_map="UVMap")
    sp = T.n("ShaderNodeTexImage", interpolation="Cubic")
    sp.image = _img(os.path.join(TEX_DIR, "spines_atlas.png"))
    cv = T.n("ShaderNodeTexImage", interpolation="Cubic")
    cv.image = _img(os.path.join(TEX_DIR, "covers_atlas.png"))
    T.L.new(uv.outputs[0], sp.inputs[0])
    T.L.new(uv.outputs[0], cv.inputs[0])
    tex = T.attr("so_tex").outputs["Fac"]
    col = T.attr("so_col").outputs["Color"]
    f1 = T.math("COMPARE", tex, 1.0, 0.25)
    f2 = T.math("COMPARE", tex, 2.0, 0.25)
    lc = _lc(T)
    cloth = _noise(T, lc, 900.0, 2.0, 0.6)
    blot = _noise(T, lc, 40.0, 3.0, 0.6)
    cc = T.mix(T.math("MULTIPLY", T.math("SUBTRACT", blot.outputs["Fac"], 0.5), 0.35), col,
               (0.5, 0.48, 0.44, 1))
    c = T.mix(f1, cc, sp.outputs[0])
    c = T.mix(f2, c, cv.outputs[0])
    # shelf wear: slightly lighter, rougher on the edges is handled by geometry; add a faint dust tint
    nrm = _bump(T, cloth.outputs["Fac"], 0.12, 0.0003)
    _bsdf(T, mt, base=c, rough=T.math("ADD", 0.55, T.math("MULTIPLY", f2, -0.1)), sheen=0.25,
          sheen_tint=(0.9, 0.9, 0.9, 1), normal=nrm)
    return mt


def _mat_pages(name):
    mt = _new_mat(name)
    T = _NT(mt)
    lc = _lc(T)
    # page lines: lc.x is the across-thickness coordinate of each book
    wv = T.n("ShaderNodeTexWave", wave_type="BANDS", bands_direction="X", wave_profile="SIN")
    T.set(wv.inputs["Vector"], lc)
    wv.inputs["Scale"].default_value = 900.0
    wv.inputs["Distortion"].default_value = 2.0
    wv.inputs["Detail"].default_value = 2.0
    n = _noise(T, lc, 300.0, 2.0)
    f = T.math("ADD", T.math("MULTIPLY", wv.outputs["Fac"], 0.7), T.math("MULTIPLY", n.outputs["Fac"], 0.3))
    rnd = _rnd(T)
    base = T.mix(rnd, (0.80, 0.76, 0.66, 1), (0.88, 0.86, 0.80, 1))
    c = T.mix(T.math("MULTIPLY", f, 0.25), base, (0.55, 0.50, 0.42, 1))
    _bsdf(T, mt, base=c, rough=0.85, normal=_bump(T, f, 0.15, 0.0002))
    return mt


def _mat_marble(name, base, vein, vein_w=0.04, scale=9.0, rough=0.22, sss=0.0, warm=None):
    mt = _new_mat(name)
    T = _NT(mt)
    lc = _lc(T)
    wv = T.n("ShaderNodeTexWave", wave_type="BANDS", bands_direction="DIAGONAL", wave_profile="SIN")
    T.set(wv.inputs["Vector"], lc)
    wv.inputs["Scale"].default_value = scale
    wv.inputs["Distortion"].default_value = 14.0
    wv.inputs["Detail"].default_value = 6.0
    wv.inputs["Detail Roughness"].default_value = 0.6
    v = T.math("POWER", T.math("ABSOLUTE", T.math("SUBTRACT", wv.outputs["Fac"], 0.5)), 0.5)
    v = T.math("SUBTRACT", 1.0, T.math("DIVIDE", v, math.sqrt(vein_w) * 2.2), clamp=True)
    cloud = _noise(T, lc, 14.0, 5.0, 0.6)
    c = T.mix(T.math("MULTIPLY", T.math("SUBTRACT", cloud.outputs["Fac"], 0.4), 0.6), base, warm or base)
    c = T.mix(T.math("MULTIPLY", v, 0.85), c, vein)
    kw = dict(base=c, rough=rough, normal=_bump(T, cloud.outputs["Fac"], 0.02, 0.0005))
    if sss:
        kw.update(sss=sss, sss_r=(1.0, 0.8, 0.6), sss_scale=0.02)
    _bsdf(T, mt, **kw)
    return mt


def _mat_glaze(name, color, rough=0.55, speck=0.04, coat=0.0, speck_col=(0.02, 0.02, 0.02)):
    mt = _new_mat(name)
    T = _NT(mt)
    lc = _lc(T)
    n = _noise(T, lc, 600.0, 2.0)
    sp = T.math("GREATER_THAN", n.outputs["Fac"], 1.0 - speck)
    c = T.mix(sp, (*_srgb(color), 1), (*speck_col, 1))
    big = _noise(T, lc, 25.0, 3.0)
    c = T.mix(T.math("MULTIPLY", T.math("SUBTRACT", big.outputs["Fac"], 0.5), 0.25), c, (0.5, 0.5, 0.5, 1))
    _bsdf(T, mt, base=c, rough=T.math("ADD", rough, T.math("MULTIPLY", big.outputs["Fac"], 0.1)), coat=coat,
          normal=_bump(T, n.outputs["Fac"], 0.08, 0.0003))
    return mt


def _mat_glass(name, absorb=(0.55, 0.22, 0.06), density=25.0, rough=0.02, tint=(1, 1, 1)):
    mt = _new_mat(name)
    T = _NT(mt)
    b = _bsdf(T, mt, base=(*tint, 1), rough=rough, trans=1.0, ior=1.5)
    if density > 0:
        out = [n for n in T.N if n.type == "OUTPUT_MATERIAL"][0]
        va = T.n("ShaderNodeVolumeAbsorption", i_Density=density)
        va.inputs["Color"].default_value = (*absorb, 1)
        T.L.new(va.outputs[0], out.inputs["Volume"])
    return mt


def _mat_simple(name, color, rough=0.5, metal=0.0, coat=0.0, sheen=0.0, trans=0.0, bump=0.0, bscale=400.0):
    mt = _new_mat(name)
    T = _NT(mt)
    kw = dict(base=(*color, 1), rough=rough, metal=metal, coat=coat, sheen=sheen, trans=trans)
    if bump:
        kw["normal"] = _bump(T, _noise(T, _lc(T), bscale, 3.0).outputs["Fac"], bump, 0.0005)
    _bsdf(T, mt, **kw)
    return mt


def _mat_leaf(name, dark, light, tip=None, band=0.0, rough=0.45, sheen=0.0, trans=0.15):
    """so_lc = (t across -1..1, s along 0..1, rnd). so_col tints per leaf."""
    mt = _new_mat(name)
    T = _NT(mt)
    lc = _lc(T)
    sep = T.n("ShaderNodeSeparateXYZ")
    T.set(sep.inputs[0], lc)
    s = sep.outputs[1]
    c = T.mix(T.math("MULTIPLY", s, 0.6), (*dark, 1), (*light, 1))
    if band > 0:  # sansevieria cross bands: irregular wavy stripes along the leaf, pale margin
        comb = T.n("ShaderNodeCombineXYZ")
        T.set(comb.inputs[0], T.math("MULTIPLY", sep.outputs[0], 0.15))
        T.set(comb.inputs[1], s)
        T.set(comb.inputs[2], sep.outputs[2])
        wv = T.n("ShaderNodeTexWave", wave_type="BANDS", bands_direction="Y", wave_profile="SIN")
        T.set(wv.inputs["Vector"], comb.outputs[0])
        wv.inputs["Scale"].default_value = band
        wv.inputs["Distortion"].default_value = 7.0
        wv.inputs["Detail"].default_value = 4.0
        bands = T.math("GREATER_THAN", wv.outputs["Fac"], 0.62)
        c = T.mix(T.math("MULTIPLY", bands, 0.8), (*dark, 1), (*light, 1))
        edge = T.math("GREATER_THAN", T.math("ABSOLUTE", sep.outputs[0]), 0.9)
        c = T.mix(T.math("MULTIPLY", edge, 0.6), c, (0.30, 0.28, 0.10, 1))
    if tip is not None:
        f = T.math("MULTIPLY", T.math("SUBTRACT", s, 0.55), 2.2, clamp=True)
        c = T.mix(f, c, (*tip, 1))
    mixn = T.n("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY", i_Factor=1.0)
    T.set(mixn.inputs[6], c)
    T.set(mixn.inputs[7], T.attr("so_col").outputs["Color"])
    nz = _noise(T, lc, 60.0, 3.0)
    _bsdf(T, mt, base=mixn.outputs[2], rough=rough, sheen=sheen, sheen_tint=(0.9, 0.95, 0.9, 1),
          sss=trans, sss_r=(0.4, 1.0, 0.3), sss_scale=0.002, normal=_bump(T, nz.outputs["Fac"], 0.05, 0.0003))
    return mt


def _mat_tile_face(name, mask_img):
    """Maple tile with printed ink where the glyph mask (alpha, UV 0..1 on the front face) is set."""
    mt = _mat_wood(name, (0.68, 0.56, 0.38), (0.52, 0.38, 0.22), rough=0.45, coat=0.0, grain_scale=40.0, tone=0.05)
    T = _NT(mt)
    b = [n for n in T.N if n.type == "BSDF_PRINCIPLED"][0]
    wood = b.inputs["Base Color"].links[0].from_socket
    uv = T.n("ShaderNodeUVMap", uv_map="UVMap")
    im = T.n("ShaderNodeTexImage", interpolation="Cubic", extension="CLIP")
    im.image = mask_img
    T.L.new(uv.outputs[0], im.inputs[0])
    # slight ink wear: noise erodes the mask a little
    wear = _noise(T, _lc(T), 700.0, 2.0)
    worn = T.math("GREATER_THAN", wear.outputs["Fac"], 0.68)
    a = T.math("MULTIPLY", im.outputs["Alpha"], T.math("SUBTRACT", 1.0, T.math("MULTIPLY", worn, 0.35)), clamp=True)
    c = T.mix(a, wood, (0.012, 0.012, 0.011, 1))
    T.L.new(c, b.inputs["Base Color"])
    T.L.new(T.math("ADD", 0.42, T.math("MULTIPLY", a, 0.4)), b.inputs["Roughness"])
    T.L.new(T.math("SUBTRACT", 0.5, T.math("MULTIPLY", a, 0.35)), b.inputs["Specular IOR Level"])
    return mt


_MATS = {
    "so_book": lambda n: _mat_book(n),
    "so_pages": lambda n: _mat_pages(n),
    "so_maple": lambda n: _mat_wood(n, (0.78, 0.62, 0.42), (0.58, 0.41, 0.24), rough=0.5, coat=0.2),
    "so_block": lambda n: _mat_wood(n, (0.56, 0.37, 0.19), (0.40, 0.24, 0.11), rough=0.6, coat=0.0,
                                    grain_scale=70.0, tone=0.12),
    "so_birch_white": lambda n: _mat_wood(n, (0.86, 0.82, 0.74), (0.70, 0.64, 0.54), rough=0.55, coat=0.1,
                                          grain_scale=35.0, whitewash=0.35, tone=0.03),
    "so_red_wire": lambda n: _mat_simple(n, (0.62, 0.012, 0.010), rough=0.28, coat=0.6),
    "so_ceramic_black": lambda n: _mat_glaze(n, "1a1a1a", rough=0.62, speck=0.05, speck_col=(0.08, 0.08, 0.08)),
    "so_ceramic_cream": lambda n: _mat_glaze(n, "d8ccb4", rough=0.6, speck=0.03, speck_col=(0.25, 0.2, 0.15)),
    "so_concrete_white": lambda n: _mat_glaze(n, "cfccc4", rough=0.85, speck=0.08, speck_col=(0.3, 0.3, 0.3)),
    "so_marble_white": lambda n: _mat_marble(n, (0.80, 0.79, 0.76, 1), (0.42, 0.42, 0.42, 1), vein_w=0.03,
                                             warm=(0.76, 0.73, 0.68, 1)),
    "so_marble_nero": lambda n: _mat_marble(n, (0.02, 0.02, 0.022, 1), (0.75, 0.74, 0.72, 1), vein_w=0.02,
                                            scale=6.0, rough=0.18),
    "so_alabaster": lambda n: _mat_marble(n, (0.86, 0.84, 0.80, 1), (0.70, 0.66, 0.60, 1), vein_w=0.06,
                                          scale=4.0, rough=0.35, sss=1.0),
    "so_stone_pebble": lambda n: _mat_glaze(n, "c9c5bc", rough=0.7, speck=0.12, speck_col=(0.12, 0.12, 0.12)),
    "so_brass": lambda n: _mat_simple(n, (0.80, 0.58, 0.30), rough=0.25, metal=1.0),
    "so_amber_glass": lambda n: _mat_glass(n, absorb=(0.62, 0.20, 0.035), density=9.0),
    "so_amber_dark": lambda n: _mat_glass(n, absorb=(0.45, 0.07, 0.03), density=60.0),
    "so_soil": lambda n: _mat_simple(n, (0.035, 0.026, 0.02), rough=0.95, bump=0.5, bscale=900),
    "so_gravel": lambda n: _mat_glaze(n, "8d8a84", rough=0.8, speck=0.2, speck_col=(0.05, 0.05, 0.05)),
    "so_leaf_snake": lambda n: _mat_leaf(n, (0.018, 0.045, 0.022), (0.09, 0.15, 0.08), band=9.0, rough=0.38,
                                         trans=0.05),
    "so_leaf_tilla": lambda n: _mat_leaf(n, (0.16, 0.22, 0.15), (0.32, 0.38, 0.30), rough=0.7, sheen=0.6,
                                         trans=0.1),
    "so_leaf_tilla_purple": lambda n: _mat_leaf(n, (0.14, 0.18, 0.14), (0.25, 0.28, 0.24),
                                                tip=(0.16, 0.04, 0.16), rough=0.65, sheen=0.5, trans=0.1),
    "so_dried": lambda n: _mat_simple(n, (0.42, 0.33, 0.12), rough=0.85, bump=0.3, bscale=2000),
    "so_dried_stem": lambda n: _mat_simple(n, (0.20, 0.17, 0.08), rough=0.8),
}


def mat(name):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    if name in _MATS:
        m = _MATS[name](name)
        m.name = name
        return m
    raise KeyError(name)


# ======================================================================================================
# books
# ======================================================================================================
_META = {}


def _atlas(kind):
    if kind not in _META:
        _META[kind] = json.load(open(os.path.join(TEX_DIR, kind + ".json")))
    return _META[kind]


def _spine_cells(family):
    cells = _atlas("spines")["cells"]
    return [c for c in cells if c["family"] == family] or cells


def _arc(c, r, a0, a1, n):
    return [(c[0] + r[0] * math.cos(a0 + (a1 - a0) * i / n), c[1] + r[1] * math.sin(a0 + (a1 - a0) * i / n))
            for i in range(n + 1)]


def book_geom(acc, t, d, h, cell, M, kind="hard", cover_cell=None, rnd=0.0, rng=None):
    """One book. Local: x = thickness (-t/2..t/2), spine at y = 0 facing -Y, fore-edge at y = d, z = 0..h.
    kind 'hard' (boards + square + rounded spine + hinge groove) or 'soft' (paperback, flat spine)."""
    rng = rng or random.Random(1)
    body = _srgb(cell["body"])
    hard = kind == "hard"
    bt = min(0.0028, t * 0.12) if hard else 0.0006
    sq = 0.0028 if hard else 0.0
    bulge = (0.12 * t if hard else 0.0)
    # --- cover: C-shaped profile (outer polyline, inner polyline with equal counts), extruded 0..h
    ns = 10
    outer, inner = [], []
    # spine arc from x=-t/2 to +t/2 through y=-bulge
    arc_o = [(-t / 2 * math.cos(a), -bulge * math.sin(a) - 0.0) for a in
             np.linspace(0, math.pi, ns + 1)][::-1]  # from x=-t/2..+t/2
    arc_o = [(-x, y) for (x, y) in arc_o]
    arc_o.sort(key=lambda p: p[0])
    arc_i = [(x * (t / 2 - bt) / (t / 2), y * max(0.0, bulge - bt) / max(bulge, 1e-6) + (bt if bulge <= bt else 0))
             for (x, y) in arc_o]
    groove = 0.0008 if hard else 0.0
    # left board (x<0) from fore-edge to spine, then arc, then right board spine to fore-edge
    yo = [d + sq, 0.009, 0.006, 0.0035]
    xo_l = [-t / 2, -t / 2, -t / 2 + groove, -t / 2]
    outer = [(xo_l[i], yo[i]) for i in range(4)] + arc_o[1:-1] + [(-xo_l[i], yo[i]) for i in (3, 2, 1, 0)]
    inner = [(xo_l[i] + bt, yo[i]) for i in range(4)] + arc_i[1:-1] + [(-xo_l[i] - bt, yo[i]) for i in (3, 2, 1, 0)]
    inner = [(x, max(y, 0.0) if i not in (0, len(inner) - 1) else y) for i, (x, y) in enumerate(inner)]
    m = len(outer)
    V = []
    for z in (0.0, h):
        V += [(x, y, z) for (x, y) in outer]
    for z in (0.0, h):
        V += [(x, y, z) for (x, y) in inner]
    O0, O1, I0, I1 = 0, m, 2 * m, 3 * m
    F, UV, TX = [], [], []
    # spine atlas cell mapping (u across spine, v up)
    u0, u1, v0, v1 = cell["u0"], cell["u1"], cell["v0"], cell["v1"]
    pad = 0.04 * (u1 - u0)
    i_sp0, i_sp1 = 3, m - 4          # outer indices bounding the spine region
    span = max(outer[i_sp1][0] - outer[i_sp0][0], 1e-6)

    def su(x):
        return u0 + pad + (u1 - u0 - 2 * pad) * (x - outer[i_sp0][0]) / span
    for i in range(m - 1):
        a, b = outer[i], outer[i + 1]
        F.append((O0 + i, O0 + i + 1, O1 + i + 1, O1 + i))
        if i_sp0 <= i < i_sp1:
            UV.append([(su(a[0]), v0), (su(b[0]), v0), (su(b[0]), v1), (su(a[0]), v1)])
            TX.append(1)
        elif cover_cell is not None and i >= i_sp1 and a[0] > 0:   # right (+x) board = front cover
            c0, c1, w0, w1 = cover_cell["u0"], cover_cell["u1"], cover_cell["v0"], cover_cell["v1"]
            uy = lambda y: c0 + (c1 - c0) * min(1, max(0, y / (d + sq)))
            UV.append([(uy(a[1]), w0), (uy(b[1]), w0), (uy(b[1]), w1), (uy(a[1]), w1)])
            TX.append(2)
        else:
            UV.append([(a[1], 0), (b[1], 0), (b[1], h), (a[1], h)])
            TX.append(0)
        # inner surface (faces inward)
        F.append((I0 + i + 1, I0 + i, I1 + i, I1 + i + 1))
        UV.append([(0, 0)] * 4)
        TX.append(0)
    # caps (top/bottom rims) and fore-edge board ends
    for i in range(m - 1):
        F.append((O0 + i + 1, O0 + i, I0 + i, I0 + i + 1))
        F.append((O1 + i, O1 + i + 1, I1 + i + 1, I1 + i))
        UV += [[(0, 0)] * 4, [(0, 0)] * 4]
        TX += [0, 0]
    for (o, ii) in ((0, 0), (m - 1, m - 1)):
        F.append((O0 + o, O1 + o, I1 + ii, I0 + ii) if o == 0 else (O1 + o, O0 + o, I0 + ii, I1 + ii))
        UV.append([(0, 0)] * 4)
        TX.append(0)
    lcv = np.array(V) + np.array([rnd * 3.1, rnd * 5.3, 0])
    acc.add(np.array(V), F, "so_book", M=M, UV=UV, lc=lcv, col=body, face_tex=TX, rnd=rnd)
    # --- page block with slightly concave fore-edge (and a softly rounded spine side)
    pt = t / 2 - bt - 0.0002
    yb0 = 0.0015 + (bulge * 0.6 if hard else 0.0)
    nx = 9
    xs = np.linspace(-pt, pt, nx)
    conc = 0.0012 if hard else 0.0004
    fore = [(x, d - 0.0004 - conc * (1 - (x / pt) ** 2)) for x in xs]
    back = [(x, yb0 - (bulge * 0.5 * (1 - (x / pt) ** 2) if hard else 0)) for x in xs[::-1]]
    poly = fore + back
    k = len(poly)
    za, zb = sq, h - sq
    PV = [(x, y, za) for x, y in poly] + [(x, y, zb) for x, y in poly]
    PF = [tuple(range(k))[::-1], tuple(range(k, 2 * k))]
    for i in range(k):
        j = (i + 1) % k
        PF.append((i, j, k + j, k + i))
    acc.add(np.array(PV), PF, "so_pages", M=M, lc=np.array(PV) + np.array([0, rnd * 3, 0]), rnd=rng.random(),
            face_tex=[3] * len(PF))


def _pick_book(rng, family, h_range, d_max, t_range=(0.012, 0.04)):
    cells = _spine_cells(family)
    cell = rng.choice(cells)
    h = rng.uniform(*h_range)
    d = min(d_max, h * rng.uniform(0.62, 0.78))
    t = rng.uniform(*t_range)
    if rng.random() < 0.12:
        t *= 0.5
    kind = "hard" if rng.random() < 0.8 else "soft"
    return cell, t, d, h, kind


def book_run(acc, x0, x1, rng, family="design", h_range=(0.20, 0.26), d_max=0.22, y=0.02, z=0.0,
             lean_end="auto", similar=0.7, max_h=None):
    """Upright books between x0..x1 (spines toward -Y at y). Books in a run share a height band with jitter.
    Returns the x where the run ended."""
    x = x0
    base_h = rng.uniform(*h_range)
    if max_h:
        base_h = min(base_h, max_h - 0.01)
    books = []
    while True:
        cell, t, d, h, kind = _pick_book(rng, family, h_range, d_max)
        if rng.random() < similar:
            h = base_h * rng.uniform(0.94, 1.04)
        if max_h:
            h = min(h, max_h - 0.006)
        d = min(d_max, h * rng.uniform(0.64, 0.76))
        if x + t > x1:
            break
        books.append((x + t / 2, t, d, h, cell, kind))
        x += t + rng.uniform(0.0, 0.0015)
    if not books:
        return x0
    leaning = lean_end is True or (lean_end == "auto" and rng.random() < 0.45 and len(books) > 3)
    for i, (cx, t, d, h, cell, kind) in enumerate(books):
        M = Matrix.Translation((cx, y, z))
        yy = y + rng.uniform(0.0, 0.012)
        M = Matrix.Translation((cx, yy, z)) @ Matrix.Rotation(rng.uniform(-0.01, 0.01), 4, "Z")
        if leaning and i == len(books) - 1 and x1 - (cx + t / 2) > 0.03:
            # last book leans on its neighbour: pivot about its bottom-left edge
            ang = min(0.55, math.atan2(x1 - (cx + t / 2), h) * 0.9)
            M = Matrix.Translation((cx - t / 2, yy, z)) @ Matrix.Rotation(-ang, 4, "Y") @ \
                Matrix.Translation((t / 2, 0, 0))
        book_geom(acc, t, d, h, cell, M, kind=kind, rnd=rng.random(), rng=rng)
    return books[-1][0] + books[-1][1] / 2


def book_stack(acc, cx, n, rng, family="design", y=0.02, z=0.0, w_range=(0.18, 0.26), d_range=(0.13, 0.20),
               cover_top=True, align="center", rz=0.0):
    """Flat stack of n books (spines toward -Y), widest at the bottom-ish. Returns (top z, max width)."""
    zz = z
    covers = _atlas("covers")["cells"]
    wmax = 0.0
    sizes = sorted([rng.uniform(*w_range) for _ in range(n)], reverse=True)
    for i in range(n):
        if rng.random() < 0.3:
            sizes[i] *= rng.uniform(0.92, 1.0)
        cell = rng.choice(_spine_cells(family))
        hh = sizes[i]                      # the book's height lies along x when flat
        t = rng.uniform(0.012, 0.035)
        d = min(rng.uniform(*d_range), hh * 0.8)
        cov = None
        if cover_top and i == n - 1:
            cs = [c for c in covers if c["spine"] == cell["i"]]
            cov = cs[0] if cs else rng.choice(covers)
            cell = _atlas("spines")["cells"][cov["spine"]]
        off = {"center": 0.0, "left": hh / 2, "right": -hh / 2}[align]
        M = Matrix.Translation((cx + off + rng.uniform(-0.006, 0.006), y + rng.uniform(0, 0.008), zz + t / 2)) @ \
            Matrix.Rotation(rz + rng.uniform(-0.03, 0.03), 4, "Z") @ Matrix.Translation((hh / 2, 0, 0)) @ \
            Matrix.Rotation(-math.pi / 2, 4, "Y")
        # after Ry(-90): local z (height) -> world -x, local x (thickness) -> world +z
        book_geom(acc, t, d, hh, cell, M @ Matrix.Translation((0, 0, 0)), kind="hard" if rng.random() < 0.85 else "soft",
                  cover_cell=cov, rnd=rng.random(), rng=rng)
        zz += t
        wmax = max(wmax, hh)
    return zz, wmax


def book_run_obj(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=1, length=0.5, family="design",
                 h_range=(0.20, 0.26), d_max=0.22, parent=None, name="so_books"):
    root = _root("so_book_run", location, rotation_z, collection, parent)
    acc = Acc()
    book_run(acc, -length / 2, length / 2, random.Random(seed), family, h_range, d_max, y=0.0)
    acc.build(name, collection, root)
    return root


def book_stack_obj(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=1, count=4, family="design",
                   parent=None, name="so_book_stack"):
    root = _root("so_book_stack", location, rotation_z, collection, parent)
    acc = Acc()
    book_stack(acc, 0.0, count, random.Random(seed), family, y=0.0)
    acc.build(name, collection, root)
    return root


# ======================================================================================================
# letter tiles: our own monoline geometric letters, rasterised from strokes (no font)
# ======================================================================================================
def _L(x0, y0, x1, y1):
    return ("L", x0, y0, x1, y1)


def _A(cx, cy, rx, ry, a0, a1):
    return ("A", cx, cy, rx, ry, a0, a1)


GLYPHS = {  # (advance width, strokes) on a cap-height = 1 grid
    "A": (0.84, [_L(0, 0, .42, 1), _L(.42, 1, .84, 0), _L(.16, .34, .68, .34)]),
    "B": (0.66, [_L(0, 0, 0, 1), _L(0, 1, .36, 1), _A(.36, .755, .245, .245, 90, -90), _L(0, .51, .38, .51),
                 _A(.38, .255, .255, .255, 90, -90), _L(0, 0, .38, 0)]),
    "C": (0.86, [_A(.5, .5, .5, .5, 42, 318)]),
    "D": (0.80, [_L(0, 0, 0, 1), _L(0, 1, .3, 1), _A(.3, .5, .5, .5, 90, -90), _L(0, 0, .3, 0)]),
    "E": (0.58, [_L(0, 0, 0, 1), _L(0, 1, .58, 1), _L(0, .52, .48, .52), _L(0, 0, .58, 0)]),
    "F": (0.56, [_L(0, 0, 0, 1), _L(0, 1, .56, 1), _L(0, .54, .46, .54)]),
    "G": (0.92, [_A(.5, .5, .5, .5, 40, 360), _L(1.0, .5, .58, .5)]),
    "H": (0.72, [_L(0, 0, 0, 1), _L(.72, 0, .72, 1), _L(0, .52, .72, .52)]),
    "I": (0.0, [_L(0, 0, 0, 1)]),
    "J": (0.52, [_L(.52, 1, .52, .28), _A(.26, .28, .26, .28, 0, -180)]),
    "K": (0.66, [_L(0, 0, 0, 1), _L(.64, 1, 0, .38), _L(.2, .58, .68, 0)]),
    "L": (0.54, [_L(0, 1, 0, 0), _L(0, 0, .54, 0)]),
    "M": (0.92, [_L(0, 0, 0, 1), _L(0, 1, .46, .3), _L(.46, .3, .92, 1), _L(.92, 1, .92, 0)]),
    "N": (0.74, [_L(0, 0, 0, 1), _L(0, 1, .74, 0), _L(.74, 0, .74, 1)]),
    "O": (1.0, [_A(.5, .5, .5, .5, 0, 360)]),
    "P": (0.62, [_L(0, 0, 0, 1), _L(0, 1, .34, 1), _A(.34, .74, .26, .26, 90, -90), _L(0, .48, .34, .48)]),
    "Q": (1.0, [_A(.5, .5, .5, .5, 0, 360), _L(.62, .28, .98, -.06)]),
    "R": (0.66, [_L(0, 0, 0, 1), _L(0, 1, .34, 1), _A(.34, .74, .26, .26, 90, -90), _L(0, .48, .34, .48),
                 _L(.3, .48, .66, 0)]),
    "S": (0.62, [_A(.31, .75, .28, .25, 25, 270), _A(.31, .25, .31, .25, 90, -155)]),
    "T": (0.70, [_L(0, 1, .70, 1), _L(.35, 1, .35, 0)]),
    "U": (0.72, [_L(0, 1, 0, .36), _A(.36, .36, .36, .36, 180, 360), _L(.72, .36, .72, 1)]),
    "V": (0.78, [_L(0, 1, .39, 0), _L(.39, 0, .78, 1)]),
    "W": (1.06, [_L(0, 1, .26, 0), _L(.26, 0, .53, .7), _L(.53, .7, .8, 0), _L(.8, 0, 1.06, 1)]),
    "X": (0.72, [_L(0, 1, .72, 0), _L(0, 0, .72, 1)]),
    "Y": (0.72, [_L(0, 1, .36, .5), _L(.72, 1, .36, .5), _L(.36, .5, .36, 0)]),
    "Z": (0.66, [_L(0, 1, .66, 1), _L(.66, 1, 0, 0), _L(0, 0, .66, 0)]),
    "0": (0.60, [_A(.3, .5, .3, .5, 0, 360)]),
    "1": (0.30, [_L(0, .8, .3, 1), _L(.3, 1, .3, 0)]),
    "2": (0.62, [_A(.3, .7, .3, .3, 165, -35), _L(.546, .528, 0, 0), _L(0, 0, .62, 0)]),
    "3": (0.60, [_A(.29, .75, .26, .25, 155, -90), _A(.29, .27, .3, .27, 90, -155)]),
    "4": (0.66, [_L(.46, 0, .46, 1), _L(.46, 1, 0, .3), _L(0, .3, .66, .3)]),
    "5": (0.62, [_L(.58, 1, .07, 1), _L(.07, 1, .04, .56), _A(.31, .31, .31, .31, 128, -150)]),
    "6": (0.62, [_A(.31, .3, .3, .3, 0, 360), _L(.05, .45, .42, 1)]),
    "7": (0.60, [_L(0, 1, .6, 1), _L(.6, 1, .18, 0)]),
    "8": (0.62, [_A(.31, .76, .24, .24, 0, 360), _A(.31, .27, .3, .27, 0, 360)]),
    "9": (0.62, [_A(.31, .7, .3, .3, 0, 360), _L(.57, .55, .2, 0)]),
}
# our own letter values (by rough frequency); pass values= to override
LETTER_VALUES = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ",
                         [1, 3, 3, 2, 1, 4, 2, 4, 1, 8, 5, 1, 3, 1, 1, 3, 10, 1, 1, 1, 2, 4, 4, 8, 4, 10]))


def _stroke_segments(strokes, ox, oy, s):
    segs = []
    for st in strokes:
        if st[0] == "L":
            _, x0, y0, x1, y1 = st
            segs.append(((ox + x0 * s, oy + y0 * s), (ox + x1 * s, oy + y1 * s)))
        else:
            _, cx, cy, rx, ry, a0, a1 = st
            n = max(8, int(abs(a1 - a0) / 6))
            pts = [(ox + (cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n))) * s,
                    oy + (cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) * s) for i in range(n + 1)]
            segs += list(zip(pts[:-1], pts[1:]))
    return segs


def _raster(segs, res, width):
    """Anti-aliased monoline mask (res x res, float) from segments in 0..1 tile coords, round caps."""
    g = (np.arange(res) + 0.5) / res
    X, Y = np.meshgrid(g, g)
    D = np.full(X.shape, 9.0)
    for (ax, ay), (bx, by) in segs:
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy + 1e-12
        t = np.clip(((X - ax) * dx + (Y - ay) * dy) / L2, 0, 1)
        d = np.hypot(X - (ax + t * dx), Y - (ay + t * dy))
        np.minimum(D, d, out=D)
    aa = 1.2 / res
    return np.clip((width / 2 - D) / aa + 0.5, 0, 1)


def glyph_image(letter, value=None, res=768, cap=0.56, weight=0.135):
    """bpy image (RGBA, alpha = ink) for a tile face: centred letter, small value bottom-right."""
    key = "so_tile_%s_%s" % (letter, value)
    im = bpy.data.images.get(key)
    if im is not None:
        return im
    adv, strokes = GLYPHS[letter.upper()]
    s = cap
    ox = 0.5 - adv * s / 2 - (0.03 if value is not None else 0)
    oy = 0.5 - s / 2 + 0.01
    segs = _stroke_segments(strokes, ox, oy, s)
    mask = _raster(segs, res, weight * s * 1.0)
    if value is not None:
        vs = 0.13
        digits = str(value)
        x = 0.80 - sum(GLYPHS[c][0] * vs + 0.03 for c in digits) / 2
        dseg = []
        for c in digits:
            dseg += _stroke_segments(GLYPHS[c][1], x, 0.12, vs)
            x += GLYPHS[c][0] * vs + 0.035
        mask = np.maximum(mask, _raster(dseg, res, 0.12 * vs))
    px = np.zeros((res, res, 4), dtype=np.float32)
    px[..., :3] = 0.0
    px[..., 3] = mask
    im = bpy.data.images.new(key, res, res, alpha=True, float_buffer=False)
    im.pixels.foreach_set(px.ravel())
    im.pack()
    return im


def letter_tile(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=1, letter="S", value="auto",
                size=0.165, thick=0.022, lean_deg=7.0, parent=None):
    """Oversized wooden letter tile standing on its bottom edge, leaning back lean_deg (front = -Y)."""
    rng = random.Random(seed)
    root = _root("so_tile_" + letter, location, rotation_z, collection, parent)
    val = LETTER_VALUES.get(letter.upper()) if value == "auto" else value
    mname = "so_tile_face_%s_%s" % (letter, val)
    if bpy.data.materials.get(mname) is None:
        m = _mat_tile_face(mname, glyph_image(letter, val))
        m.name = mname
        _MATS[mname] = lambda n: bpy.data.materials[n]
    acc = Acc()
    bm = bm_rbox(size, thick, size, r=0.0022, seg=3)

    def uvf(co, n):
        if n.y < -0.9:
            return ((co.x + size / 2) / size, co.z / size)
        return (-1.0, -1.0)
    lean = math.radians(lean_deg)
    M = Matrix.Rotation(-lean, 4, "X") @ Matrix.Translation((0, thick / 2, 0))
    acc.add_bm(bm, mname, M=M, uv_fn=uvf, rnd=rng.random(), lc_off=(rng.uniform(0, 5), rng.uniform(0, 5), 0))
    bm.free()
    ob = acc.build("so_tile_" + letter, collection, root, weighted_normals=True)
    root["so_footprint"] = (size, thick + size * math.sin(lean))
    return root


def letter_tiles(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=1, word="SFO", values=(1, 4, 1),
                 size=0.165, gap=0.012, lean_deg=7.0, parent=None):
    """A word of tiles in a row centred on location (the S-F-O set of IMG_4990 by default)."""
    root = _root("so_tiles_" + word, location, rotation_z, collection, parent)
    rng = random.Random(seed)
    n = len(word)
    w = n * size + (n - 1) * gap
    for i, ch in enumerate(word):
        x = -w / 2 + size / 2 + i * (size + gap) + rng.uniform(-0.004, 0.004)
        v = values[i] if values and i < len(values) else "auto"
        letter_tile((x, rng.uniform(-0.006, 0.006), 0), rng.uniform(-0.04, 0.04), collection, seed + i, ch, v,
                    size, lean_deg=lean_deg + rng.uniform(-1.5, 1.5), parent=root)
    root["so_width"] = w
    return root


# ======================================================================================================
# puzzle piece, stacking-block tower
# ======================================================================================================
def _puzzle_outline(S, sides, knob=0.135, neck=0.105, reach=0.16, corner=0.012, n_arc=22):
    """Closed outline (x, z) of a square piece of side S. sides = (bottom, right, top, left), +1 tab, -1 blank, 0 flat."""
    corners = [(-S / 2, 0), (S / 2, 0), (S / 2, S), (-S / 2, S)]
    pts = []
    for k in range(4):
        A, B = np.array(corners[k]), np.array(corners[(k + 1) % 4])
        dvec = (B - A) / S
        nrm = np.array([dvec[1], -dvec[0]])     # outward normal (counter-clockwise outline)
        # corner fillet at A
        pts.append(tuple(A + dvec * corner))
        sg = sides[k]
        if sg != 0:
            mid = (A + B) / 2
            C = mid + nrm * sg * reach * S
            P1 = mid - dvec * neck * S
            P2 = mid + dvec * neck * S
            pts.append(tuple(P1))
            a0 = math.atan2(*(P1 - C)[::-1])
            a1 = math.atan2(*(P2 - C)[::-1])
            af = math.atan2(*(nrm * sg)[::-1])
            best = None
            for dlt in ((a1 - a0) % TAU, (a1 - a0) % TAU - TAU):
                am = a0 + dlt / 2
                err = abs(math.atan2(math.sin(am - af), math.cos(am - af)))
                if best is None or err < best[0]:
                    best = (err, dlt)
            dlt = best[1]
            r = knob * S
            for i in range(n_arc + 1):
                a = a0 + dlt * i / n_arc
                pts.append((C[0] + r * math.cos(a), C[1] + r * math.sin(a)))
            pts.append(tuple(P2))
        pts.append(tuple(B - dvec * corner))
        # fillet arc around corner B
        B2 = np.array(corners[(k + 2) % 4])
        d2 = (B2 - B) / S
        cc = B - dvec * corner + d2 * corner
        a_start = math.atan2(*(np.array(pts[-1]) - cc)[::-1])
        for i in range(1, 4):
            a = a_start + (math.pi / 2) * i / 4
            pts.append((cc[0] + corner * math.cos(a), cc[1] + corner * math.sin(a)))
    return pts


def _extrude_outline(acc, pts, thick, mat_name, M, bevel=0.0018, rnd=0.0, lc_off=(0, 0, 0)):
    """Outline in the x-z plane, extruded along y (-thick/2..thick/2), caps bevelled."""
    bm = bmesh.new()
    vs = [bm.verts.new((x, -thick / 2, z)) for x, z in pts]
    f = bm.faces.new(vs)
    bm.normal_update()
    if f.normal.y > 0:
        f.normal_flip()
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    nv = [e for e in r["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, thick, 0), verts=nv)
    bm.normal_update()
    cap_edges = [e for e in bm.edges if abs(e.verts[0].co.y - e.verts[1].co.y) < 1e-7]
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=cap_edges, offset=bevel, segments=2, profile=0.5, affect="EDGES",
                        clamp_overlap=True)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 8])
    bm.normal_update()
    acc.add_bm(bm, mat_name, M=M, rnd=rnd, lc_off=lc_off)
    bm.free()


def puzzle_piece(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=1, size=0.15, thick=0.032,
                 sides=(0, -1, 1, 1), lean_deg=4.0, material="so_birch_white", lying=False, parent=None):
    """Oversized wooden jigsaw piece standing upright (front -Y). sides = (bottom, right, top, left)."""
    rng = random.Random(seed)
    root = _root("so_puzzle_piece", location, rotation_z, collection, parent)
    pts = _puzzle_outline(size, sides)
    acc = Acc()
    if lying:
        M = Matrix.Translation((0, -size / 2, thick / 2)) @ Matrix.Rotation(-math.pi / 2, 4, "X")
    else:
        M = Matrix.Rotation(-math.radians(lean_deg), 4, "X") @ Matrix.Translation((0, thick / 2, 0))
    _extrude_outline(acc, pts, thick, material, M, rnd=rng.random(), lc_off=(rng.uniform(0, 9), rng.uniform(0, 9), 0))
    acc.build("so_puzzle_piece", collection, root, weighted_normals=True)
    return root


def block_tower(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=1, layers=17, block=(0.090, 0.030, 0.0215),
                missing=0.16, slide=0.25, parent=None):
    """Stacking-block tower: 3 blocks per layer, alternating 90 deg, mid-game (some pulled, some slid)."""
    rng = random.Random(seed)
    root = _root("so_block_tower", location, rotation_z, collection, parent)
    L, W, H = block
    acc = Acc()
    bm0 = bm_rbox(L, W, H, r=0.0016, seg=2)
    for li in range(layers):
        rot = (li % 2) * math.pi / 2
        z = li * H * 0.998
        present = [True, True, True]
        if 1 < li < layers - 2 and rng.random() < missing * 2.2:
            k = rng.choice([0, 1, 2]) if rng.random() < 0.4 else rng.choice([0, 2])
            present[k] = False
            if not present[1]:
                pass
            if sum(present) < 2:
                present[1] = True
        for k in range(3):
            if not present[k]:
                continue
            off = (k - 1) * (W + 0.0004)
            s = rng.uniform(-0.004, 0.004) + (rng.choice([-1, 1]) * rng.uniform(0.008, 0.022) if rng.random() < slide * 0.3 else 0)
            M = Matrix.Rotation(rot + rng.uniform(-0.02, 0.02), 4, "Z") @ \
                Matrix.Translation((s, off + rng.uniform(-0.0012, 0.0012), z))
            acc.add_bm(bm0, "so_block", M=M, rnd=rng.random(),
                       lc_off=(rng.uniform(0, 30), rng.uniform(0, 30), rng.uniform(0, 30)))
    bm0.free()
    acc.build("so_block_tower", collection, root, weighted_normals=True)
    root["so_height"] = layers * H
    return root


# ======================================================================================================
# red wire suspension bridge model
# ======================================================================================================
def wire_bridge(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=1, length=0.30, tower_h=0.17,
                deck_z=0.035, width=0.04, wire_r=0.0009, parent=None):
    """Generic suspension bridge model bent from red wire: two portal towers, catenary main cables,
    hanger wires, a ladder deck on end piers. Origin centre, long axis along x."""
    root = _root("so_wire_bridge", location, rotation_z, collection, parent)
    acc = Acc()
    m = "so_red_wire"
    a = length * 0.27             # tower x
    hw = width / 2
    # towers: two legs tapering slightly, 3 portal struts, tops
    for sx in (-1, 1):
        x = sx * a
        for sy in (-1, 1):
            tube(acc, [(x, sy * hw * 1.05, 0.0), (x, sy * hw * 0.85, tower_h)], 0.0022, m, sides=8)
        for zz in (deck_z - 0.004, tower_h * 0.55, tower_h * 0.93):
            k = 1.05 - 0.2 * zz / tower_h
            tube(acc, [(x, -hw * k, zz), (x, hw * k, zz)], 0.0016, m, sides=6)
        # X-bracing below the deck
        tube(acc, [(x, -hw, 0.002), (x, hw, deck_z - 0.006)], wire_r, m)
        tube(acc, [(x, hw, 0.002), (x, -hw, deck_z - 0.006)], wire_r, m)
    # end piers
    for sx in (-1, 1):
        x = sx * length / 2
        for sy in (-1, 1):
            tube(acc, [(x, sy * hw, 0), (x, sy * hw, deck_z)], 0.0016, m)
        tube(acc, [(x, -hw, deck_z), (x, hw, deck_z)], 0.0016, m)
    # deck: two chords + cross ties + zigzag truss on each side
    xs = np.linspace(-length / 2, length / 2, 41)
    for sy in (-1, 1):
        tube(acc, [(x, sy * hw, deck_z) for x in xs], 0.0012, m, sides=6, cap=True)
        tube(acc, [(x, sy * hw, deck_z - 0.006) for x in xs], wire_r, m, sides=5)
        zz = [(x, sy * hw, deck_z - (0.006 if i % 2 else 0.0)) for i, x in enumerate(xs[::2])]
        tube(acc, zz, wire_r * 0.9, m, sides=5)
    for x in xs[::4]:
        tube(acc, [(x, -hw, deck_z), (x, hw, deck_z)], wire_r, m, sides=5)
    # main cables (parabolic): anchor -> tower top -> sag -> tower top -> anchor; hangers every ~10 mm
    sag_z = deck_z + 0.012

    def cable_z(x):
        if abs(x) <= a:
            return sag_z + (tower_h - sag_z) * (x / a) ** 2
        t = (abs(x) - a) / (length / 2 - a)
        return tower_h + (deck_z + 0.004 - tower_h) * (t * 0.85 + 0.15 * t * t)
    xc = np.linspace(-length / 2, length / 2, 121)
    for sy in (-1, 1):
        yc = sy * hw * 0.88
        tube(acc, [(x, yc, cable_z(x)) for x in xc], 0.0013, m, sides=6)
        for x in np.arange(-length / 2 + 0.012, length / 2 - 0.006, 0.0105):
            if abs(abs(x) - a) < 0.006:
                continue
            ztop = cable_z(x)
            if ztop - deck_z < 0.003:
                continue
            tube(acc, [(x, yc, deck_z), (x, yc, ztop)], wire_r * 0.75, m, sides=4, cap=False)
    acc.build("so_wire_bridge", collection, root)
    root["so_footprint"] = (length, width)
    return root


# ======================================================================================================
# vessels: ring (stacked-bubble) vase / pot, orb pot, amber jar + bowl
# ======================================================================================================
def _ring_profile(rings, r_base, ring_h, bulge, taper, wall=0.005, rim_r=None, closed_top=False, floor=0.008):
    """Outer profile bottom->top then inner back down: a stack of rounded 'tyres'."""
    out = [(0.0, 0.0), (r_base * 0.82, 0.0), (r_base * 0.9, 0.002)]
    radii = [r_base * (1.0 + taper * i / max(1, rings - 1)) for i in range(rings)]
    zz = 0.0
    for i, R in enumerate(radii):
        for k in range(1, 13):
            t = k / 12.0
            r = R * (1 - bulge) + R * bulge * math.sin(math.pi * t) ** 0.55
            out.append((r, zz + ring_h * t))
        zz += ring_h
    top = zz
    rim = rim_r if rim_r is not None else radii[-1] * (1 - bulge) * 0.85
    out.append((rim, top + 0.002))
    inner = [(rim - wall, top + 0.002), (rim - wall, top - 0.01)]
    for i in reversed(range(rings)):
        R = radii[i] - wall
        z0 = i * ring_h
        inner.append((max(rim - wall, R * (1 - bulge * 0.6)), z0 + ring_h * 0.5))
    inner = [(r, z) for r, z in inner if z > floor]
    inner += [(inner[-1][0] * 0.9, floor), (0.0, floor)]
    return out + inner, top


def ring_vase(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=1, rings=3, r_base=0.045, ring_h=0.04,
              bulge=0.25, taper=-0.18, material="so_ceramic_black", rim_r=None, parent=None, name="so_ring_vase"):
    """Stacked-bubble vessel (the ribbed black vase / stacked pot of IMG_4990). Returns root; root['so_top']."""
    rng = random.Random(seed)
    root = _root(name, location, rotation_z, collection, parent)
    prof, top = _ring_profile(rings, r_base, ring_h, bulge, taper, rim_r=rim_r)
    acc = Acc()
    nz = _vnoise(seed)
    lathe(acc, prof, material, n=64, rnd=rng.random(),
          rmod=lambda th, z, r: r * (1 + 0.006 * nz(Vector((math.cos(th) * 4, math.sin(th) * 4, z * 30)))))
    acc.build(name, collection, root)
    root["so_top"] = top
    root["so_rim"] = prof[len(prof) // 2][0]
    return root


def dried_bunch(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=1, stems=9, height=(0.10, 0.17),
                spread=0.35, mouth_r=0.015, parent=None):
    """Dried flower stems (yarrow-like flat clusters and round button heads) springing from a vase mouth at z=0."""
    rng = random.Random(seed)
    root = _root("so_dried", location, rotation_z, collection, parent)
    acc = Acc()
    for i in range(stems):
        az = TAU * i / stems + rng.uniform(-0.3, 0.3)
        tilt = rng.uniform(0.05, spread)
        L = rng.uniform(*height)
        base = Vector((math.cos(az) * mouth_r * 0.5, math.sin(az) * mouth_r * 0.5, -0.06))
        d = Vector((math.cos(az) * math.sin(tilt), math.sin(az) * math.sin(tilt), math.cos(tilt)))
        P = [base + d * (L * s) + Vector((0, 0, -0.01 * s * s)) for s in np.linspace(0, 1, 8)]
        tube(acc, [tuple(p) for p in P], np.linspace(0.0014, 0.0009, 8), "so_dried_stem", sides=5)
        head = P[-1]
        col = (rng.uniform(0.85, 1.1),) * 3
        if rng.random() < 0.6:  # flat-topped cluster of tiny florets
            for k in range(rng.randint(30, 48)):
                rr = 0.024 * math.sqrt(rng.random())
                a = rng.uniform(0, TAU)
                c = head + Vector((rr * math.cos(a), rr * math.sin(a), 0.004 - 9 * rr * rr + rng.uniform(0, 0.003)))
                icosphere(acc, rng.uniform(0.0028, 0.0042), "so_dried", M=Matrix.Translation(c), sub=1,
                          rnd=rng.random(), col=col)
        else:  # round button head
            nzf = _vnoise(seed + i)
            icosphere(acc, rng.uniform(0.011, 0.016), "so_dried", M=Matrix.Translation(head), sub=2,
                      disp=lambda v: 0.0012 * nzf(v * 400), rnd=rng.random(), col=col)
    acc.build("so_dried", collection, root)
    return root


def orb_pot(acc, r, mat_name, M=None, opening=0.55, wall=0.004):
    """Sphere vessel with a round opening on top (air-plant orb). z=0 at its bottom."""
    prof = []
    amax = math.pi - math.asin(opening)
    for i in range(0, 25):
        a = amax * i / 24
        prof.append((r * math.sin(a) if i else 0.0, r - r * math.cos(a)))
    ri = r - wall
    zt = prof[-1][1]
    rt = prof[-1][0]
    prof.append((rt - wall * 0.9, zt))
    for i in range(24, -1, -1):
        a = amax * i / 24
        z = r - ri * math.cos(a)
        if z > zt:
            continue
        prof.append((ri * math.sin(a) if i else 0.0, z))
    lathe(acc, prof, mat_name, M=M, n=48)
    return zt


def amber_jar(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=1, r=0.048, h=0.085, wall=0.005,
              lid=True, material="so_amber_dark", parent=None):
    """Thick amber glass lidded jar (IMG_4990 bottom row)."""
    root = _root("so_amber_jar", location, rotation_z, collection, parent)
    acc = Acc()
    sh = 0.018
    prof = [(0, 0), (r * 0.8, 0), (r * 0.97, 0.004), (r, 0.012), (r, h - sh)]
    for i in range(1, 7):
        a = (math.pi / 2) * i / 6
        prof.append((r - sh * 0.5 * (1 - math.cos(a)) * 1.0 - (r * 0.22) * (1 - math.cos(a)), h - sh + sh * math.sin(a)))
    rn = prof[-1][0]
    prof += [(rn, h + 0.006), (rn - wall, h + 0.006), (rn - wall, h - sh)]
    prof += [(r - wall, h - sh - 0.004), (r - wall, 0.012), (r * 0.8 - wall, wall + 0.004), (0, wall + 0.006)]
    lathe(acc, prof, material, n=64)
    if lid:
        z0 = h + 0.0065
        lp = [(0, z0), (rn + 0.006, z0), (rn + 0.007, z0 + 0.006), (rn * 0.7, z0 + 0.012), (rn * 0.30, z0 + 0.014),
              (rn * 0.26, z0 + 0.026), (rn * 0.18, z0 + 0.032), (0, z0 + 0.033)]
        lathe(acc, lp, material, n=64)
    acc.build("so_amber_jar", collection, root)
    return root


def amber_bowl(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=1, r=0.115, h=0.062, material="so_amber_glass",
               parent=None):
    """Thick 'pebble' bowl of amber glass (IMG_4981): rounded torus-like rim, shallow inner dish."""
    root = _root("so_amber_bowl", location, rotation_z, collection, parent)
    acc = Acc()
    prof = [(0, 0), (r * 0.55, 0)]
    for i in range(1, 17):
        a = -math.pi / 2 + math.pi * i / 16
        prof.append((r * 0.70 + r * 0.30 * math.cos(a), h / 2 + h / 2 * math.sin(a)))
    for i in range(1, 9):
        t = i / 8
        prof.append((r * 0.70 * (1 - t) ** 1.2, h * (0.92 - 0.55 * math.sin(math.pi / 2 * t))))
    prof[-1] = (0.0, prof[-1][1])
    lathe(acc, prof, material, n=72)
    acc.build("so_amber_bowl", collection, root)
    return root


# ======================================================================================================
# stones
# ======================================================================================================
def stone_sphere(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=1, r=0.055, material="so_marble_white",
                 stand=False, parent=None):
    """Polished stone sphere; stand=True puts it on a small black-ceramic ring."""
    root = _root("so_stone_sphere", location, rotation_z, collection, parent)
    acc = Acc()
    z0 = 0.0
    if stand:
        prof = [(r * 0.30, 0), (r * 0.42, 0), (r * 0.44, 0.004), (r * 0.40, 0.012), (r * 0.34, 0.014),
                (r * 0.30, 0.012), (r * 0.30, 0)]
        lathe(acc, prof, "so_ceramic_black", n=48)
        z0 = 0.014 - r * (1 - math.cos(math.asin(min(0.99, 0.34))))
    rng = random.Random(seed)
    icosphere(acc, r, material, M=Matrix.Translation((0, 0, z0 + r)), sub=5, rnd=rng.random(),
              lc_off=(rng.uniform(0, 9), rng.uniform(0, 9), rng.uniform(0, 9)))
    acc.build("so_stone_sphere", collection, root)
    return root


def _pebble_geom(acc, r, M, seed, flat=0.62, mat_name="so_stone_pebble"):
    nz = _vnoise(seed)
    rng = random.Random(seed)
    icosphere(acc, r, mat_name, M=M, sub=4, scale=(1.0, rng.uniform(0.75, 0.9), flat),
              disp=lambda v: r * 0.05 * nz(v * (6.0 / r)) + r * 0.015 * nz(v * (25.0 / r)),
              rnd=rng.random())


def pebble(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=1, r=0.045, flat=0.62, parent=None):
    root = _root("so_pebble", location, rotation_z, collection, parent)
    acc = Acc()
    rng = random.Random(seed)
    _pebble_geom(acc, r, Matrix.Translation((0, 0, r * flat * 0.92)), seed, flat)
    acc.build("so_pebble", collection, root)
    return root


def marble_bookend(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=1, w=0.095, d=0.085, h=0.125,
                   fan=6, fan_corner="right", parent=None):
    """White marble block bookend with a brass fan inlay radiating from a bottom corner (IMG_4981/4982).
    fan_corner: the bottom corner the fan springs from ('right' or 'left'), so a pair mirrors."""
    root = _root("so_bookend", location, rotation_z, collection, parent)
    rng = random.Random(seed)
    acc = Acc()
    bm = bm_rbox(w, d, h, r=0.0025, seg=3)
    acc.add_bm(bm, "so_marble_white", rnd=rng.random(), lc_off=(rng.uniform(0, 9), rng.uniform(0, 9), 0))
    bm.free()
    # brass strips: thin boxes 1.6 mm wide, 0.35 mm proud, on the front (-Y) face, from the bottom-right corner
    sx = 1.0 if fan_corner == "right" else -1.0
    o = Vector((sx * (w / 2 - 0.006), -d / 2, 0.006))
    for i in range(fan):
        a = math.radians(98 + (172 - 98) * i / max(1, fan - 1))
        if sx < 0:
            a = math.pi - a
        dirv = Vector((math.cos(a), 0, math.sin(a)))
        # length until it hits the block edge
        lx = (w - 0.012) / max(1e-6, abs(dirv.x))
        lz = (h - 0.012) / max(1e-6, abs(dirv.z))
        L = min(lx, lz)
        c = o + dirv * (L / 2)
        sb = bm_rbox(L, 0.0007, 0.0016, r=0.0, center_z=True)
        M = Matrix.Translation((c.x, -d / 2 - 0.00015, c.z)) @ Matrix.Rotation(-a, 4, "Y")
        acc.add_bm(sb, "so_brass", M=M)
        sb.free()
    acc.build("so_bookend", collection, root, weighted_normals=True)
    return root


# ======================================================================================================
# plants
# ======================================================================================================
def _ribbon(acc, centre, side, normal, widths, fold, mat_name, col, rnd, nt=5):
    """Leaf surface from a centreline (n,3), side + normal frames (n,3), widths (n,); V fold depth * width."""
    n = len(centre)
    V, LC, F, UV = [], [], [], []
    for i in range(n):
        s = i / (n - 1)
        for j in range(nt):
            t = -1 + 2 * j / (nt - 1)
            p = centre[i] + side[i] * (t * widths[i] / 2) + normal[i] * (fold * widths[i] * (abs(t) ** 1.6 - 0.3))
            V.append(p)
            LC.append((t, s, rnd))
    for i in range(n - 1):
        for j in range(nt - 1):
            a = i * nt + j
            F.append((a, a + 1, a + nt + 1, a + nt))
            UV.append([(j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1)])
    acc.add(np.array(V), F, mat_name, UV=UV, lc=np.array(LC), col=col, rnd=rnd)


def _leaf_frames(P):
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-12
    return T


def snake_plant(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=1, leaves=8, height=(0.17, 0.30),
                width=(0.028, 0.045), pot="rings", pot_r=0.055, parent=None):
    """Sansevieria in a stacked-ring black pot with a gravel top. Leaves are thick V-folded banded blades."""
    rng = random.Random(seed)
    root = _root("so_snake_plant", location, rotation_z, collection, parent)
    pz = 0.0
    if pot == "rings":
        p = ring_vase((0, 0, 0), 0.0, collection, seed, rings=3, r_base=pot_r, ring_h=0.036, bulge=0.32, taper=-0.08,
                      material="so_ceramic_black", rim_r=pot_r * 0.78, parent=root, name="so_pot")
        pz = p["so_top"] - 0.012
        rim = pot_r * 0.78 - 0.005
    else:
        rim = pot_r
    acc = Acc()
    # gravel top: soil disc + pebbles
    lathe(acc, [(0, pz), (rim, pz), (rim, pz - 0.004)], "so_soil", n=40)
    for k in range(int(260 * (rim / 0.04) ** 2)):
        rr = rim * 0.96 * math.sqrt(rng.random())
        a = rng.uniform(0, TAU)
        icosphere(acc, rng.uniform(0.0022, 0.0042), "so_gravel",
                  M=Matrix.Translation((rr * math.cos(a), rr * math.sin(a), pz + 0.001)), sub=1,
                  scale=(1, rng.uniform(0.7, 1), 0.6), rnd=rng.random())
    acc.build("so_gravel", collection, root)
    la = Acc()
    for i in range(leaves):
        az = TAU * i / leaves * 0.618 * 3 + rng.uniform(-0.3, 0.3)
        rr = rng.uniform(0.0, rim * 0.55)
        base = np.array([rr * math.cos(az), rr * math.sin(az), pz - 0.01])
        L = rng.uniform(*height) * (0.85 if rr > rim * 0.35 else 1.0)
        W = rng.uniform(*width)
        lean = rng.uniform(0.04, 0.22) + rr / rim * 0.25
        outv = np.array([math.cos(az), math.sin(az), 0.0])
        n = 26
        ss = np.linspace(0, 1, n)
        P = np.array([base + np.array([0, 0, L * s]) + outv * (L * lean * s * s) for s in ss])
        T = _leaf_frames(P)
        side0 = np.array([-math.sin(az), math.cos(az), 0.0])
        tw = rng.uniform(-0.9, 0.9)
        SIDE, NRM = [], []
        for k in range(n):
            ang = tw * ss[k]
            sd = side0 * math.cos(ang) + np.cross(T[k], side0) * math.sin(ang)
            sd = sd - np.dot(sd, T[k]) * T[k]
            sd /= np.linalg.norm(sd)
            SIDE.append(sd)
            NRM.append(np.cross(T[k], sd))
        wprof = np.array([W * (0.42 + 0.58 * math.sin(math.pi * min(1.0, s * 1.15)) ** 0.5) *
                          (1 - 0.97 * max(0.0, (s - 0.72) / 0.28) ** 1.3) for s in ss])
        g = rng.uniform(0.75, 1.15)
        _ribbon(la, P, np.array(SIDE), np.array(NRM), wprof, rng.uniform(0.10, 0.22), "so_leaf_snake",
                (g, g, g * rng.uniform(0.9, 1.05)), rng.random(), nt=7)
    la.build("so_snake_leaves", collection, root, solidify=0.0022)
    return root


def air_plant(location=(0, 0, 0), rotation_z=0.0, collection=None, seed=1, base="stone", leaves=34, size=0.065,
              purple=True, parent=None):
    """Tillandsia rosette. base: 'stone' (on a white pebble), 'orb' (in a white concrete orb pot) or None."""
    rng = random.Random(seed)
    root = _root("so_air_plant", location, rotation_z, collection, parent)
    acc = Acc()
    z = 0.0
    if base == "stone":
        r = size * 0.62
        _pebble_geom(acc, r, Matrix.Translation((0, 0, r * 0.6 * 0.92)), seed, flat=0.6)
        z = r * 0.6 * 1.75
    elif base == "orb":
        z = orb_pot(acc, size * 0.55, "so_concrete_white") - 0.012
    acc.build("so_air_plant_base", collection, root)
    la = Acc()
    m = "so_leaf_tilla_purple" if purple else "so_leaf_tilla"
    for i in range(leaves):
        f = i / leaves
        az = i * 2.39996 + rng.uniform(-0.15, 0.15)
        polar = math.radians(12 + 70 * f ** 0.8 + rng.uniform(-6, 6))   # inner leaves upright, outer flaring
        L = size * (0.65 + 0.6 * f ** 0.5) * rng.uniform(0.8, 1.1)
        W = size * rng.uniform(0.07, 0.10)
        d0 = np.array([math.sin(polar) * math.cos(az), math.sin(polar) * math.sin(az), math.cos(polar)])
        outv = np.array([math.cos(az), math.sin(az), 0.0])
        curl = rng.uniform(0.2, 0.6) * (0.4 + f)
        n = 14
        ss = np.linspace(0, 1, n)
        P = np.array([np.array([0, 0, z + 0.004]) + d0 * (L * s) + outv * (curl * L * s * s * 0.5) -
                      np.array([0, 0, curl * L * s ** 3 * 0.35]) for s in ss])
        T = _leaf_frames(P)
        sd0 = np.array([-math.sin(az), math.cos(az), 0.0])
        SIDE = np.array([(sd0 - np.dot(sd0, t) * t) / (np.linalg.norm(sd0 - np.dot(sd0, t) * t) + 1e-9) for t in T])
        NRM = np.cross(T, SIDE)
        wprof = W * (1 - ss) ** 1.1 + 0.0004
        g = rng.uniform(0.85, 1.15)
        _ribbon(la, P, SIDE, NRM, wprof, 0.35, m, (g, g, g), rng.random(), nt=5)
    la.build("so_air_plant", collection, root, solidify=0.0011)
    return root


# ======================================================================================================
# cell dressing
# ======================================================================================================
CONTENTS = ["books_upright", "books_flat", "books_mixed", "books_flat_lean", "tiles_sfo", "tower", "bridge",
            "sphere", "sphere_glass", "airplant_stone", "airplant_orb", "snake_plant", "vase_dried",
            "vase_cream", "amber_jar", "amber_bowl_on_books", "bookends_greige", "empty"]


def _cell_frame(cell):
    """Matrix from cell space (x along run from x0, y = depth into the cell from the front, z up) to parent."""
    sgn = 1.0 if cell["y_back"] >= cell["y_front"] else -1.0
    M = Matrix.Translation((cell["x0"], cell["y_front"], cell["z"]))
    if sgn < 0:
        M = M @ Matrix.Diagonal((1, -1, 1, 1))  # mirror (keeps x along the run); objets are re-rotated below
    return M, sgn


def _place(fn, cell, parent, collection, x, ydepth, rz=0.0, **kw):
    """Instantiate an objet builder at cell-space (x, depth) on the cell floor; front faces the viewer."""
    sgn = 1.0 if cell["y_back"] >= cell["y_front"] else -1.0
    loc = (cell["x0"] + x, cell["y_front"] + sgn * ydepth, cell["z"])
    rot = rz + (0.0 if sgn > 0 else math.pi)
    return fn(location=loc, rotation_z=rot, collection=collection, parent=parent, **kw)


def _books_acc_obj(acc, cell, parent, collection, name):
    sgn = 1.0 if cell["y_back"] >= cell["y_front"] else -1.0
    ob = acc.build(name, collection, parent)
    if ob is not None:
        ob.location = (cell["x0"], cell["y_front"], cell["z"])
        ob.rotation_euler = (0, 0, 0.0 if sgn > 0 else math.pi)
        if sgn < 0:   # rotated 180: x runs backwards, so shift to keep it inside x0..x1
            ob.location.x = cell["x1"]
    return ob


def dress_cell(cell, content, parent=None, collection=None, seed=1, family="design"):
    """Fill one cell. cell = dict(x0, x1, z, h, y_back, y_front[, id]). Returns the list of created roots."""
    rng = random.Random(seed)
    W = cell["x1"] - cell["x0"]
    H = cell["h"]
    D = abs(cell["y_back"] - cell["y_front"])
    made = []
    acc = Acc()
    d_max = max(0.10, D - 0.05)
    hb = (min(0.19, H - 0.03), min(0.25, H - 0.015))
    yb = max(0.012, D - d_max - 0.02) * rng.uniform(0.6, 1.0)

    def P(fn, x, depth, rz=0.0, **kw):
        made.append(_place(fn, cell, parent, collection, x, depth, rz, **kw))
        return made[-1]

    if content == "books_upright":
        x0 = rng.uniform(0.01, 0.04) if rng.random() < 0.5 else W * rng.uniform(0.25, 0.5)
        x1 = W - rng.uniform(0.01, 0.05)
        if rng.random() < 0.5:
            x0, x1 = 0.012, W * rng.uniform(0.55, 0.95)
        book_run(acc, x0, x1, rng, family, hb, d_max, y=yb, max_h=H)
    elif content == "books_flat":
        cx = W * rng.uniform(0.25, 0.5)
        book_stack(acc, cx, rng.randint(3, 6), rng, family, y=yb + 0.01, w_range=(0.17, min(0.27, W * 0.8)),
                   d_range=(0.12, min(0.2, d_max)))
    elif content == "books_flat_lean":
        top, wmax = book_stack(acc, 0.02 + 0.12, rng.randint(4, 6), rng, family, y=yb + 0.01,
                               w_range=(0.16, min(0.25, W * 0.6)), d_range=(0.12, min(0.19, d_max)))
        x = 0.02 + 0.12 + wmax / 2 + 0.01
        if W - x > 0.06:
            book_run(acc, x, W - 0.01, rng, family, hb, d_max, y=yb, lean_end=True, max_h=H)
    elif content == "books_mixed":
        x = book_run(acc, 0.012, W * rng.uniform(0.35, 0.55), rng, family, hb, d_max, y=yb, lean_end=False, max_h=H)
        book_stack(acc, x + 0.02 + 0.11, rng.randint(2, 4), rng, family, y=yb + 0.01,
                   w_range=(0.15, min(0.24, W - x - 0.04)), d_range=(0.12, min(0.19, d_max)))
    elif content == "tiles_sfo":
        size = min(0.165, H * 0.62)
        P(letter_tiles, 0.05 + 1.5 * size + 0.012, D * 0.45, word="SFO", values=(1, 4, 1), size=size, seed=seed)
        x = 0.05 + 3 * size + 0.024 + 0.01
        P(puzzle_piece, x + size * 0.55, D * 0.42, rz=rng.uniform(-0.08, 0.05), size=size * 0.9, sides=(0, -1, 1, 1),
          seed=seed + 1)
        x += size * 1.2
        xe = book_run(acc, x, min(W - size * 1.25, x + 0.30), rng, family, (min(0.20, H - 0.04), min(0.24, H - 0.02)),
                      d_max, y=yb, lean_end=False, max_h=H)
        if W - xe > size * 1.1:
            P(puzzle_piece, xe + size * 0.62, D * 0.45, rz=rng.uniform(-0.05, 0.08), size=size * 0.9,
              sides=(0, 1, 1, -1), seed=seed + 2)
    elif content == "tower":
        layers = max(8, min(18, int((H - 0.02) / 0.0215)))
        P(block_tower, W / 2, D * 0.45, rz=rng.uniform(-0.2, 0.2), layers=layers, seed=seed)
    elif content == "bridge":
        L = min(0.30, W * 0.62)
        P(wire_bridge, W * 0.40, D * 0.42, rz=rng.uniform(-0.1, 0.1), length=L, tower_h=min(0.17, H * 0.5))
        if W > 0.4:
            P(stone_sphere, W * 0.82, D * 0.45, r=0.05, material="so_marble_nero", seed=seed)
    elif content == "sphere":
        P(stone_sphere, W * rng.uniform(0.4, 0.6), D * 0.45, r=0.055, seed=seed, stand=True)
    elif content == "sphere_glass":
        P(stone_sphere, W * 0.55, D * 0.5, r=0.055, material="so_alabaster", seed=seed, stand=True)
    elif content == "airplant_stone":
        top, wmax = book_stack(acc, 0.02 + 0.10, rng.randint(2, 4), rng, family, y=yb + 0.01,
                               w_range=(0.15, min(0.22, W * 0.55)), d_range=(0.12, min(0.18, d_max)))
        P(air_plant, min(W - 0.07, 0.02 + 0.10 + wmax / 2 + 0.08), D * 0.45, base="stone", seed=seed, purple=False)
    elif content == "airplant_orb":
        top, wmax = book_stack(acc, W * 0.5 - 0.12, 1, rng, family, y=yb + 0.01, w_range=(min(0.26, W * 0.8),) * 2,
                               d_range=(0.14, min(0.18, d_max)))
        made.append(air_plant(location=(0, 0, 0), collection=collection, parent=parent, base="orb", seed=seed))
        sgn = 1.0 if cell["y_back"] >= cell["y_front"] else -1.0
        made[-1].location = (cell["x0"] + W * 0.5, cell["y_front"] + sgn * D * 0.5, cell["z"] + top)
    elif content == "snake_plant":
        P(snake_plant, W * 0.5, D * 0.5, seed=seed, height=(min(0.17, H - 0.17), min(0.30, H - 0.12)),
          pot_r=min(0.055, W * 0.2))
    elif content == "vase_dried":
        v = P(ring_vase, W * 0.55, D * 0.45, rings=3, r_base=0.04, ring_h=0.034, bulge=0.3, taper=-0.12, seed=seed)
        made.append(dried_bunch(location=(0, 0, v["so_top"]), collection=collection, parent=v, seed=seed,
                                height=(0.06, min(0.12, H - v["so_top"] - 0.03))))
        if W > 0.3:
            book_run(acc, 0.012, W * 0.55 - 0.07, rng, family, hb, d_max, y=yb, lean_end=False, max_h=H)
    elif content == "vase_cream":
        P(ring_vase, W * 0.5, D * 0.45, rings=4, r_base=0.032, ring_h=0.028, bulge=0.42, taper=0.15,
          material="so_ceramic_cream", seed=seed, name="so_cream_vase")
    elif content == "amber_jar":
        P(amber_jar, W * 0.5, D * 0.45, seed=seed)
    elif content == "amber_bowl_on_books":
        top, wmax = book_stack(acc, W * 0.5 - 0.12, rng.randint(3, 4), rng, "greige", y=yb + 0.01,
                               w_range=(0.22, min(0.27, W * 0.8)), d_range=(0.15, min(0.2, d_max)))
        b = amber_bowl(location=(0, 0, 0), collection=collection, parent=parent, seed=seed)
        sgn = 1.0 if cell["y_back"] >= cell["y_front"] else -1.0
        b.location = (cell["x0"] + W * 0.5, cell["y_front"] + sgn * D * 0.5, cell["z"] + top)
        made.append(b)
    elif content == "bookends_greige":
        P(marble_bookend, 0.06, D * 0.5, seed=seed)
        book_run(acc, 0.115, W - 0.115, rng, "greige", (min(0.21, H - 0.03), min(0.25, H - 0.02)), d_max, y=yb,
                 lean_end=False, similar=0.9, max_h=H)
        P(marble_bookend, W - 0.06, D * 0.5, seed=seed + 1, fan_corner="left")
    ob = _books_acc_obj(acc, cell, parent, collection, "so_books_%s" % cell.get("id", "c"))
    if ob is not None:
        made.append(ob)
    return made


# What IMG_4990 shows, cell by cell, read left -> right per tier (top, middle, bottom). Used to match the photo;
# cells beyond the read part of the run get a seeded mix from FILL.
PLAN_4990 = {
    "top": ["books_flat_lean", "vase_dried", "tiles_sfo", "snake_plant", "airplant_orb", "books_upright"],
    "mid": ["books_flat_lean", "sphere_glass", "tower", "airplant_stone", "books_flat", "books_upright",
            "books_mixed"],
    "bot": ["vase_cream", "books_mixed", "amber_jar", "books_upright", "bridge", "books_upright", "airplant_stone"],
}
FILL = ["books_upright", "books_upright", "books_flat", "books_mixed", "books_flat_lean", "vase_dried", "sphere",
        "amber_jar", "airplant_stone", "vase_cream", "empty"]


def _tiers(cells):
    zs = sorted(set(round(c["z"], 2) for c in cells))
    groups = []
    for z in zs:
        if groups and z - groups[-1][-1] < 0.12:
            groups[-1].append(z)
        else:
            groups.append([z])
    tiers = []
    for g in groups:
        tiers.append(sorted([c for c in cells if g[0] - 1e-6 <= round(c["z"], 2) <= g[-1] + 1e-6],
                            key=lambda c: c["x0"]))
    return tiers   # bottom -> top


def plan_cells(cells, layout="4990", seed=22):
    """Assign a content name to every cell. Returns list of (cell, content)."""
    rng = random.Random(seed)
    tiers = _tiers(cells)
    names = {0: "bot", len(tiers) - 1: "top"}
    out = []
    for ti, row in enumerate(tiers):
        key = names.get(ti, "mid")
        plan = list(PLAN_4990[key]) if layout == "4990" else []
        # the S-F-O tiles go to the widest top-tier cell
        for ci, c in enumerate(row):
            W = c["x1"] - c["x0"]
            if plan:
                content = plan.pop(0)
            else:
                content = rng.choice(FILL)
            if content == "tiles_sfo" and W < 0.75:
                plan.insert(0, content)
                content = "books_upright"
            if content == "tower" and c["h"] < 0.3:
                content = "books_flat"
            if content == "snake_plant" and c["h"] < 0.30:
                content = "airplant_stone"
            if content == "bridge" and W < 0.3:
                content = "books_upright"
            out.append((c, content))
    return out


def dress_bookcase(bookcase_root, layout="4990", seed=22, collection=None, cells=None):
    """Dress M21's cube bookcase. Reads bookcase_root['cells'] (JSON list of {id,x0,x1,z,h,y_back,y_front} in the
    root's local frame) unless cells= is given. Everything is parented to bookcase_root."""
    if cells is None:
        raw = bookcase_root["cells"]
        cells = json.loads(raw) if isinstance(raw, str) else [dict(c) for c in raw]
    collection = collection or (bookcase_root.users_collection[0] if bookcase_root.users_collection else None)
    plan = plan_cells(cells, layout, seed)
    root = _root("so_bookcase_objets", (0, 0, 0), 0.0, collection, bookcase_root)
    for i, (c, content) in enumerate(plan):
        if content != "empty":
            dress_cell(c, content, root, collection, seed * 100 + i)
    root["so_plan"] = json.dumps([(c.get("id", str(i)), n) for i, (c, n) in enumerate(plan)])
    return root


def dress_shelf(x0, x1, z, y_front, y_back, height, parent=None, collection=None, seed=7, style="greige",
                pattern=("bookends_greige", "amber_bowl_on_books", "books_flat", "vase_cream", "books_upright"),
                seg_w=(0.45, 0.8)):
    """Dress a straight run of open shelf (e.g. a curved-shelf-wall segment or a back-bar shelf): split into
    segments and fill each with the pattern. style 'greige' = the wrapped books of IMG_4980-4982."""
    rng = random.Random(seed)
    x = x0
    k = 0
    made = []
    while x1 - x > 0.25:
        w = min(x1 - x, rng.uniform(*seg_w))
        cell = dict(id="s%d" % k, x0=x, x1=x + w, z=z, h=height, y_front=y_front, y_back=y_back)
        made += dress_cell(cell, pattern[k % len(pattern)], parent, collection, seed * 31 + k, family=style)
        x += w + rng.uniform(0.02, 0.08)
        k += 1
    return made
