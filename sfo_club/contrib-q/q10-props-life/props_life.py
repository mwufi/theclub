"""Q10 props-life: believable detail and wear for the SFO Club work room.

    import props_life as PL
    PL.install()                       # assets.build(...) now returns the v2 props below
    ... build the room ...
    PL.dress_room(desk_x=DESK_X, desk_y=D - DD / 2, desk_d=DD, chairs=CHAIR_XY, ...)   # props, cable, wear

Builders (all registered with assets.build, same mount conventions as assets.py: front faces -Y, metres):
  laptop_open        14-inch class laptop: rounded unibody, individual keycaps, trackpad, speaker grilles,
                     hinge, black glass display whose image is a generated document/editor UI (notch, menu bar,
                     sidebar, paragraphs with glyph-level texture, selection highlight, blue button)
  water_glass        thick-based tumbler, water with meniscus, tiny wall bubbles (air IOR inside water)
  bowl_spoon         white ceramic bowl with a teaspoon (IMG_4965, desk 2)
  table_tent_sign    black wooden U base + two clear acrylic sheets + 0.095 x 0.127 card with the real
                     "Stay Connected / WI-FI NAME / The Club SFO / PASSWORD / ..." layout (Carlito font, OFL)
  outlet_plate       standard duplex plate: pillow-edge plate, two receptacle faces with real recessed slots
                     and ground holes, slotted centre screw (white painted), plate/receptacle colour mismatch
  data_plate         two blue keystone jacks with contact pins, label window, two screws
  thermostat         rounded body, reflective LCD with segment digits, buttons, vent slots
  rolling_suitcase   rounded polycarbonate shell with moulded vertical grooves, recessed seam with a real
                     tooth-by-tooth zipper, sliders + pulls, spinner wheels with forks/treads, telescopic handle
  backpack           nylon body with weave shader, front pocket, coil zippers following the surface, webbing
                     straps, grab handle; settle_backpack() drops it with Blender cloth (pressure) against the
                     suitcase/floor so it slumps like IMG_4964
Physics / wear:
  rope_sim(...)      verlet cable with gravity, bending, friction and box colliders -> charger cable to grommet
  add_dust / add_smudges / add_scuffs / add_floor_wear / add_desk_polish   node-level wear injectors that wrap
                     any Principled BSDF (base colour + roughness) without touching the rest of the material
"""
import math
import os
import random

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree

import assets as A
from assets import MB, catmull, _rrect, _circle, _root, _link

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_PATHS = [os.path.join(HERE, "fonts", "Carlito-Regular.ttf"),
              "/usr/share/fonts/truetype/crosextra/Carlito-Regular.ttf"]
TAU = math.tau


# ======================================================================================================
# node helper
# ======================================================================================================
def _is_sock(v):
    return isinstance(v, bpy.types.NodeSocket)


class NT:
    """Very small node DSL: every op accepts sockets or constants and returns an output socket."""

    def __init__(self, m, x0=-1400, y0=-600):
        self.m = m
        self.nt = m.node_tree
        self.n = self.nt.nodes
        self.l = self.nt.links
        self._x, self._y = x0, y0

    def node(self, typ, **props):
        nd = self.n.new(typ)
        for k, v in props.items():
            setattr(nd, k, v)
        nd.location = (self._x, self._y)
        self._y -= 40
        return nd

    def set(self, sock, v):
        if _is_sock(v):
            self.l.new(v, sock)
        else:
            sock.default_value = v

    def math(self, op, a, b=0.0, c=None, clamp=False):
        nd = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        self.set(nd.inputs[0], a)
        self.set(nd.inputs[1], b)
        if c is not None:
            self.set(nd.inputs[2], c)
        return nd.outputs[0]

    def add(self, a, b): return self.math("ADD", a, b)
    def mul(self, a, b): return self.math("MULTIPLY", a, b)
    def sub(self, a, b): return self.math("SUBTRACT", a, b)
    def mx(self, a, b): return self.math("MAXIMUM", a, b)

    def vmath(self, op, a, b=None, scale=None):
        nd = self.node("ShaderNodeVectorMath", operation=op)
        self.set(nd.inputs[0], a)
        if b is not None:
            self.set(nd.inputs[1], b)
        if scale is not None:
            self.set(nd.inputs["Scale"], scale)
        return nd.outputs[1] if op in ("LENGTH", "DOT_PRODUCT", "DISTANCE") else nd.outputs[0]

    def smooth(self, x, a, b):
        """smoothstep(a, b, x) in 0..1 (b < a inverts)."""
        nd = self.node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP", clamp=True)
        self.set(nd.inputs["Value"], x)
        nd.inputs["From Min"].default_value = a
        nd.inputs["From Max"].default_value = b
        return nd.outputs[0]

    def maprange(self, x, a, b, c=0.0, d=1.0):
        nd = self.node("ShaderNodeMapRange", clamp=True)
        self.set(nd.inputs["Value"], x)
        nd.inputs["From Min"].default_value = a
        nd.inputs["From Max"].default_value = b
        nd.inputs["To Min"].default_value = c
        nd.inputs["To Max"].default_value = d
        return nd.outputs[0]

    def sep(self, v):
        nd = self.node("ShaderNodeSeparateXYZ")
        self.set(nd.inputs[0], v)
        return nd.outputs

    def comb(self, x, y, z):
        nd = self.node("ShaderNodeCombineXYZ")
        for i, v in enumerate((x, y, z)):
            self.set(nd.inputs[i], v)
        return nd.outputs[0]

    def coord(self, kind="Object"):
        if kind == "World":
            return self.node("ShaderNodeNewGeometry").outputs["Position"]
        return self.node("ShaderNodeTexCoord").outputs[kind]

    def normal(self):
        return self.node("ShaderNodeNewGeometry").outputs["Normal"]

    def noise(self, vec, scale, detail=3.0, rough=0.55, distortion=0.0, dims="3D"):
        nd = self.node("ShaderNodeTexNoise", noise_dimensions=dims)
        self.set(nd.inputs["Vector"], vec)
        nd.inputs["Scale"].default_value = scale
        nd.inputs["Detail"].default_value = detail
        nd.inputs["Roughness"].default_value = rough
        nd.inputs["Distortion"].default_value = distortion
        return nd.outputs["Fac"]

    def voronoi(self, vec, scale, feature="F1", rnd=1.0):
        nd = self.node("ShaderNodeTexVoronoi", feature=feature)
        self.set(nd.inputs["Vector"], vec)
        nd.inputs["Scale"].default_value = scale
        nd.inputs["Randomness"].default_value = rnd
        return nd.outputs

    def mix(self, fac, a, b, kind="RGBA"):
        nd = self.node("ShaderNodeMix", data_type=kind, clamp_factor=True)
        self.set(nd.inputs["Factor"], fac)
        if kind == "RGBA":
            self.set(nd.inputs[6], a)
            self.set(nd.inputs[7], b)
            return nd.outputs[2]
        if kind == "FLOAT":
            self.set(nd.inputs[2], a)
            self.set(nd.inputs[3], b)
            return nd.outputs[0]
        self.set(nd.inputs[4], a)
        self.set(nd.inputs[5], b)
        return nd.outputs[1]

    def rgb(self, c):
        nd = self.node("ShaderNodeRGB")
        nd.outputs[0].default_value = (*c[:3], 1.0)
        return nd.outputs[0]

    def value(self, v):
        nd = self.node("ShaderNodeValue")
        nd.outputs[0].default_value = v
        return nd.outputs[0]

    def bump(self, height, strength=0.3, distance=0.001, normal=None):
        nd = self.node("ShaderNodeBump")
        self.set(nd.inputs["Height"], height)
        nd.inputs["Strength"].default_value = strength
        nd.inputs["Distance"].default_value = distance
        if normal is not None:
            self.set(nd.inputs["Normal"], normal)
        return nd.outputs[0]


def _new_mat(name, color=(0.5, 0.5, 0.5), rough=0.5, metal=0.0, **kw):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m, None
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    names = {"trans": "Transmission Weight", "ior": "IOR", "coat": "Coat Weight", "coat_rough": "Coat Roughness",
             "sheen": "Sheen Weight", "sheen_rough": "Sheen Roughness", "sss": "Subsurface Weight",
             "aniso": "Anisotropic", "spec": "Specular IOR Level", "alpha": "Alpha"}
    for k, v in kw.items():
        b.inputs[names[k]].default_value = v
    m.diffuse_color = (*color, 1)
    return m, b


def _principleds(m):
    if m is None or not m.use_nodes:
        return []
    return [n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"]


def _input_src(sock):
    """Current driver of an input: the linked output socket, else a constant (tuple/float)."""
    if sock.is_linked:
        return sock.links[0].from_socket
    v = sock.default_value
    try:
        return tuple(v)
    except TypeError:
        return float(v)


def _reroute(nt, b, name, new_src):
    s = b.inputs[name]
    for lk in list(s.links):
        nt.l.remove(lk)
    nt.set(s, new_src)


def _tagged(m, tag):
    if m.get("pl_" + tag):
        return True
    m["pl_" + tag] = 1
    return False


# ======================================================================================================
# WEAR (node injectors). Each wraps every Principled BSDF of the material; idempotent per material.
# ======================================================================================================
def add_dust(m, amount=0.10, color=(0.34, 0.32, 0.29), specks=1.0, scale=1.0):
    """Faint settled dust: up-facing, patchy, a little heavier in shallow crevices (AO), plus single specks.
    Best on dark surfaces (black metal/plastic shelves, the sign base, the laptop's keyboard deck)."""
    if m is None or _tagged(m, "dust"):
        return m
    for b in _principleds(m):
        nt = NT(m)
        nz = nt.sep(nt.normal())[2]
        up = nt.smooth(nz, 0.35, 0.95)
        co = nt.coord("Object")
        patch = nt.maprange(nt.noise(co, 9.0 * scale, 4, 0.6), 0.38, 0.72, 0.25, 1.0)
        ao = nt.node("ShaderNodeAmbientOcclusion", only_local=True, samples=8)
        ao.inputs["Distance"].default_value = 0.012
        crev = nt.maprange(ao.outputs["AO"], 1.0, 0.55, 0.0, 0.8)
        mask = nt.mul(nt.mul(up, patch), nt.add(1.0, crev))
        vo = nt.voronoi(co, 900.0 * scale)
        dot = nt.smooth(vo[0], 0.16, 0.05)
        rnd = nt.sep(vo[1])[0]
        speck = nt.mul(nt.mul(dot, nt.smooth(rnd, 0.82, 0.9)), nt.mul(up, specks))
        fac = nt.math("MINIMUM", nt.add(nt.mul(mask, amount), nt.mul(speck, 0.55)), 1.0)
        _reroute(nt, b, "Base Color", nt.mix(fac, _input_src(b.inputs["Base Color"]), (*color, 1)))
        _reroute(nt, b, "Roughness", nt.mix(fac, _input_src(b.inputs["Roughness"]), 0.92, kind="FLOAT"))
    return m


def _fingerprint_mask(nt, co, scale=28.0, density=0.45, ridge=0.00048, radius=0.0085, seed=0.0):
    """Scattered fingerprints: Voronoi cells -> elliptical whorl of ridges (period `ridge` m) around each
    feature point, present in a `density` fraction of cells. Returns (print_mask, ridges)."""
    co2 = nt.vmath("ADD", nt.vmath("SCALE", co, scale=scale), (seed * 1.7, seed * 2.3, seed * 0.9))
    vo = nt.voronoi(co2, 1.0)                                   # work in cell units: no scale ambiguity
    local = nt.vmath("SUBTRACT", co2, vo[2])
    local = nt.vmath("SCALE", local, scale=1.0 / scale)         # back to metres
    rnd = nt.sep(vo[1])
    warp = nt.noise(co2, 300.0 / scale, 2, 0.5)
    lx, ly, lz = nt.sep(local)
    # elliptical: squash one axis by a per-cell factor (rnd.y), skew with rnd.z
    sq = nt.maprange(rnd[1], 0.0, 1.0, 1.15, 1.6)
    r = nt.vmath("LENGTH", nt.comb(nt.add(lx, nt.mul(ly, nt.sub(rnd[2], 0.5))), nt.mul(ly, sq), lz))
    rw = nt.add(r, nt.mul(nt.sub(warp, 0.5), ridge * 1.6))
    ridges = nt.add(0.5, nt.mul(0.5, nt.math("SINE", nt.mul(rw, TAU / ridge))))
    inside = nt.smooth(r, radius, radius * 0.45)
    present = nt.smooth(rnd[0], 1.0 - density, 1.0 - density + 0.04)
    return nt.mul(inside, present), ridges


def add_smudges(m, strength=1.0, density=0.45, scale=28.0, haze=0.035, seed=0.0, zone=None):
    """Fingerprints + smear haze on glossy/glass surfaces: raises roughness in whorled patches (visible in
    reflections, the way real prints read). zone=(axis, lo, hi) limits prints to an object-space band."""
    if m is None or _tagged(m, "smudge"):
        return m
    for b in _principleds(m):
        nt = NT(m, -1700, -1200)
        co = nt.coord("Object")
        pm, rid = _fingerprint_mask(nt, co, scale=scale, density=density, seed=seed)
        if zone is not None:
            ax, lo, hi = zone
            c = nt.sep(co)["XYZ".index(ax)]
            pm = nt.mul(pm, nt.mul(nt.smooth(c, lo - 0.02, lo), nt.smooth(c, hi + 0.02, hi)))
        smear = nt.maprange(nt.noise(nt.vmath("MULTIPLY", co, (1.0, 4.0, 1.0)), 7.0, 3, 0.6), 0.45, 0.75, 0.0, 1.0)
        dr = nt.add(nt.mul(nt.mul(pm, nt.add(0.35, nt.mul(rid, 0.65))), 0.22 * strength), nt.mul(smear, haze * strength))
        r0 = _input_src(b.inputs["Roughness"])
        _reroute(nt, b, "Roughness", nt.math("MINIMUM", nt.add(r0, dr), 1.0))
        if b.inputs["Coat Weight"].default_value > 0 or b.inputs["Coat Weight"].is_linked:
            c0 = _input_src(b.inputs["Coat Roughness"])
            _reroute(nt, b, "Coat Roughness", nt.math("MINIMUM", nt.add(c0, dr), 1.0))
    return m


def add_scuffs(m, z_max=0.10, strength=1.0, color=(0.16, 0.155, 0.15), world=True, scale=1.0):
    """Shoe/caster scuffs on a dark base: horizontal grey rubber streaks and dulled patches, concentrated
    below z_max (world height by default)."""
    if m is None or _tagged(m, "scuff"):
        return m
    for b in _principleds(m):
        nt = NT(m, -1700, -1800)
        co = nt.coord("World") if world else nt.coord("Object")
        z = nt.sep(co)[2]
        low = nt.smooth(z, z_max * 1.4, z_max * 0.3)
        streak_co = nt.vmath("MULTIPLY", co, (6.0 * scale, 6.0 * scale, 110.0 * scale))
        streak = nt.smooth(nt.noise(streak_co, 1.0, 3, 0.55), 0.60, 0.74)
        blot = nt.smooth(nt.noise(co, 14.0 * scale, 3, 0.6), 0.62, 0.78)
        nick = nt.smooth(nt.voronoi(nt.vmath("MULTIPLY", co, (1.0, 1.0, 3.0)), 60.0 * scale)[0], 0.07, 0.02)
        fac = nt.math("MINIMUM", nt.mul(low, nt.mul(nt.add(nt.add(streak, nt.mul(blot, 0.5)), nick), 0.75 * strength)), 1.0)
        _reroute(nt, b, "Base Color", nt.mix(fac, _input_src(b.inputs["Base Color"]), (*color, 1)))
        _reroute(nt, b, "Roughness", nt.mix(fac, _input_src(b.inputs["Roughness"]), 0.85, kind="FLOAT"))
    return m


def add_floor_wear(m, spots, mode="carpet", strength=1.0):
    """Wear rings where chairs live: caster arcs (concentric streaks around each chair centre) and a
    trampled annulus. spots = [(x, y, radius)] in world metres. carpet: crushed pile reads darker and a
    touch shinier; lvp: micro-scratches dull and lighten the satin finish."""
    if m is None or not spots or _tagged(m, "floorwear"):
        return m
    for b in _principleds(m):
        nt = NT(m, -1900, -2400)
        p = nt.coord("World")
        px, py, _ = nt.sep(p)
        xy = nt.comb(px, py, 0.0)
        total = 0.0
        for (x, y, r) in spots:
            d = nt.vmath("DISTANCE", xy, (x, y, 0.0))
            ring = nt.mul(nt.smooth(d, r * 0.25, r * 0.75), nt.smooth(d, r * 1.35, r * 0.95))
            total = nt.mx(total, ring) if _is_sock(total) else ring
            # caster arcs: thin concentric streaks broken up by noise
            arc = nt.math("FRACT", nt.add(nt.mul(d, 55.0), nt.mul(nt.noise(p, 3.0, 2), 1.5)))
            arcs = nt.mul(nt.smooth(arc, 0.0, 0.12), nt.smooth(arc, 0.35, 0.2))
            total = nt.mx(total, nt.mul(nt.mul(arcs, ring), 0.8))
        brk = nt.maprange(nt.noise(p, 2.2, 3, 0.6), 0.35, 0.7, 0.35, 1.0)
        w = nt.mul(nt.mul(total, brk), strength)
        c0 = _input_src(b.inputs["Base Color"])
        r0 = _input_src(b.inputs["Roughness"])
        if mode == "carpet":
            col = nt.mix(nt.mul(w, 0.16), c0, (0.0, 0.0, 0.0, 1.0))
            rough = nt.sub(r0, nt.mul(w, 0.12))
        else:
            sc = nt.smooth(nt.noise(nt.vmath("MULTIPLY", p, (1.0, 1.0, 1.0)), 900.0, 1, 0.5), 0.55, 0.62)
            col = nt.mix(nt.mul(w, nt.add(0.05, nt.mul(sc, 0.12))), c0, (0.85, 0.80, 0.72, 1.0))
            rough = nt.add(r0, nt.mul(w, nt.add(0.10, nt.mul(sc, 0.15))))
        _reroute(nt, b, "Base Color", col)
        _reroute(nt, b, "Roughness", nt.math("MAXIMUM", rough, 0.05))
    return m


def add_desk_polish(m, front_y=-0.33, band=0.20, strength=1.0):
    """Forearm/elbow polish: lower roughness in a patchy band behind the desk front edge (object space,
    up-facing only), and faint ghost rings where cups sit."""
    if m is None or _tagged(m, "polish"):
        return m
    for b in _principleds(m):
        nt = NT(m, -1900, -3000)
        co = nt.coord("Object")
        x, y, _ = nt.sep(co)
        up = nt.smooth(nt.sep(nt.normal())[2], 0.8, 0.95)
        bandm = nt.mul(nt.smooth(y, front_y + band, front_y + band * 0.3), nt.smooth(y, front_y - 0.01, front_y + 0.02))
        patch = nt.maprange(nt.noise(co, 6.0, 3, 0.6), 0.4, 0.7, 0.2, 1.0)
        w = nt.mul(nt.mul(up, nt.mul(bandm, patch)), strength)
        r0 = _input_src(b.inputs["Roughness"])
        _reroute(nt, b, "Roughness", nt.math("MAXIMUM", nt.sub(r0, nt.mul(w, 0.14)), 0.06))
    return m


# ======================================================================================================
# local materials
# ======================================================================================================
def _mat_anodized(name="pl_laptop_shell", color=(0.030, 0.032, 0.036)):
    m, b = _new_mat(name, color, 0.36, 1.0, aniso=0.15)
    if b is None:
        return m
    nt = NT(m)
    co = nt.coord("Object")
    blast = nt.noise(co, 4000.0, 1, 0.5)                    # bead-blast micro texture
    _reroute(nt, b, "Roughness", nt.maprange(blast, 0.3, 0.7, 0.31, 0.42))
    _reroute(nt, b, "Normal", nt.bump(blast, 0.04, 0.0002))
    add_smudges(m, strength=0.9, density=0.5, haze=0.03)
    return m


def _mat_keycap():
    """Matte black keycaps with the shine of use concentrated on the home row / space bar."""
    m, b = _new_mat("pl_keycap", (0.007, 0.007, 0.008), 0.6, 0.0, spec=0.3)
    if b is None:
        return m
    nt = NT(m)
    co = nt.coord("Object")
    d = nt.vmath("LENGTH", nt.vmath("MULTIPLY", nt.vmath("SUBTRACT", co, (0.0, -0.005, 0.0)), (1.0, 1.8, 0.0)))
    shine = nt.smooth(d, 0.11, 0.02)
    _reroute(nt, b, "Roughness", nt.sub(0.62, nt.mul(shine, 0.3)))
    return m


def _mat_grille():
    """Speaker grille: hexagonal perforations as a dark dot mask on the anodized deck (object space)."""
    m, b = _new_mat("pl_grille", (0.030, 0.032, 0.036), 0.38, 1.0)
    if b is None:
        return m
    nt = NT(m)
    co = nt.coord("Object")
    vo = nt.voronoi(nt.vmath("MULTIPLY", co, (1.0, 1.0, 1.0)), 1100.0, rnd=0.0)
    hole = nt.smooth(vo[0], 0.32, 0.22)
    _reroute(nt, b, "Base Color", nt.mix(hole, (0.030, 0.032, 0.036, 1), (0.0, 0.0, 0.0, 1)))
    _reroute(nt, b, "Metallic", nt.sub(1.0, hole))
    return m


def _mat_rubber(name="pl_rubber", color=(0.012, 0.012, 0.012), rough=0.75):
    m, b = _new_mat(name, color, rough)
    return m


def _screen_image(w=1600, h=1109, seed=7):
    """Generate the laptop display image (sRGB bytes -> float pixels): black glass with a document-editor
    window as in IMG_4965 (light UI, sidebar, paragraphs, purple selection, blue button, menu bar + notch)."""
    name = "pl_screen_doc"
    img = bpy.data.images.get(name)
    if img is not None:
        return img
    rng = random.Random(seed)
    a = np.zeros((h, w, 3), np.uint8)
    # active area (MBP-class 14"): 4.0 mm side bezels, 6 mm top, 13 mm chin on a 310.6 x 215.2 mm front
    px = w / 0.3106
    x0, x1 = int(0.0041 * px), w - int(0.0041 * px)
    y0, y1 = int(0.0062 * px), h - int(0.0128 * px)     # y from TOP of image
    aw, ah = x1 - x0, y1 - y0

    def rect(xa, ya, xb, yb, c):
        xa, xb = max(int(xa), 0), min(int(xb), w)
        ya, yb = max(int(ya), 0), min(int(yb), h)
        if xb > xa and yb > ya:
            a[ya:yb, xa:xb] = c

    def text_line(xa, ya, length, xh, col, cap=0.0):
        """Glyph-level fake text: letters as small boxes with ascenders/descenders, word gaps."""
        x = xa
        end = xa + length
        while x < end - 4:
            wl = rng.randint(2, 9)
            for k in range(wl):
                lw = rng.choice((2, 3, 3, 3, 4, 4, 5)) * xh / 6.0
                if x + lw > end:
                    break
                asc = rng.random()
                top = ya - (xh * 0.55 if asc < 0.22 or (k == 0 and rng.random() < cap) else 0)
                bot = ya + xh + (xh * 0.4 if 0.22 <= asc < 0.32 else 0)
                rect(x, top, x + lw, bot, col)
                x += lw + max(1, xh / 6.0)
            x += xh * 0.75

    ui = (246, 246, 248)
    rect(x0, y0, x1, y1, (252, 252, 253))
    mb_h = int(ah * 0.026)
    rect(x0, y0, x1, y0 + mb_h, (232, 233, 238))                         # menu bar
    for k in range(5):
        text_line(x0 + 30 + k * 52, y0 + mb_h * 0.3, 36, mb_h * 0.38, (40, 40, 45))
    for k in range(5):
        rect(x1 - 30 - k * 34, y0 + mb_h * 0.28, x1 - 16 - k * 34, y0 + mb_h * 0.72, (50, 50, 55))
    nw = int(0.0325 * px)
    rect(w / 2 - nw / 2, y0, w / 2 + nw / 2, y0 + mb_h, (0, 0, 0))          # notch
    tb0, tb1 = y0 + mb_h, y0 + mb_h + int(ah * 0.06)
    rect(x0, tb0, x1, tb1, (238, 239, 243))                              # window toolbar
    for k, c in enumerate(((236, 95, 90), (245, 190, 80), (98, 196, 85))):
        cx, cy = x0 + 18 + k * 16, (tb0 + tb1) / 2
        rect(cx - 5, cy - 5, cx + 5, cy + 5, c)
    for k in range(9):
        rect(x0 + 260 + k * 38, tb0 + 14, x0 + 284 + k * 38, tb1 - 14, (170, 172, 180))
    rect(x1 - 120, tb0 + 12, x1 - 30, tb1 - 12, (45, 110, 225))           # blue share button
    text_line(x1 - 108, tb0 + 20, 66, 6, (255, 255, 255))
    rect(x0, tb1, x1, tb1 + 1, (215, 216, 222))
    sb = int(aw * 0.15)
    rect(x0, tb1 + 1, x0 + sb, y1, ui)                                   # sidebar
    rect(x0 + sb, tb1 + 1, x0 + sb + 1, y1, (220, 221, 226))
    y = tb1 + 24
    for k in range(22):
        ind = 14 + (12 if rng.random() < 0.4 else 0)
        if k == 5:
            rect(x0 + 6, y - 6, x0 + sb - 6, y + 14, (210, 214, 236))
        text_line(x0 + ind, y, rng.randint(50, sb - ind - 20), 7, (70, 72, 80), cap=1.0)
        y += 24
    # page: two columns of paragraphs, first one partly selected (purple), like the photo
    pg0, pg1 = x0 + sb + 46, x1 - 46
    colw = (pg1 - pg0 - 40) // 2
    for col in range(2):
        cx = pg0 + col * (colw + 40)
        y = tb1 + 40
        para = 0
        while y < y1 - 60:
            nlines = rng.randint(3, 8)
            if rng.random() < 0.25:                                       # heading
                text_line(cx, y, colw * rng.uniform(0.3, 0.6), 9, (25, 25, 30), cap=1.0)
                y += 26
            for ln in range(nlines):
                L = colw if ln < nlines - 1 else colw * rng.uniform(0.2, 0.85)
                if col == 0 and para == 0 and ln < 6:
                    rect(cx - 2, y - 4, cx + L + 2, y + 11, (196, 186, 240))
                text_line(cx, y, L, 7, (55, 56, 62), cap=0.15 if ln else 1.0)
                y += 15
            if col == 1 and para == 1:                                    # small figure row
                for k in range(3):
                    rect(cx + k * 70, y + 8, cx + k * 70 + 58, y + 50, (205 - 20 * k, 210, 225))
                y += 60
            y += 18
            para += 1
    # rounded top display corners
    r = int(0.005 * px)
    yy, xx = np.mgrid[0:r, 0:r]
    out = (xx - r) ** 2 + (yy - r) ** 2 > r * r
    for (sx, sy) in ((x0, y0), (x1 - r, y0)):
        blk = a[sy:sy + r, sx:sx + r]
        mk = out if sx == x0 else out[:, ::-1]
        blk[mk] = 0
    img = bpy.data.images.new(name, w, h, alpha=False)
    f = (a[::-1].astype(np.float32) / 255.0)
    rgba = np.concatenate([f, np.ones((h, w, 1), np.float32)], axis=2)
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    return img


def _mat_screen(strength=1.6):
    """Black display glass (reflective, smudged) emitting the generated document image."""
    m, b = _new_mat("pl_screen", (0.0, 0.0, 0.0), 0.04, 0.0, ior=1.52)
    if b is None:
        return m
    nt = NT(m)
    tex = nt.node("ShaderNodeTexImage", image=_screen_image(), interpolation="Cubic")
    nt.set(tex.inputs["Vector"], nt.coord("UV"))
    _reroute(nt, b, "Emission Color", tex.outputs["Color"])
    b.inputs["Emission Strength"].default_value = strength
    m["param_strength"] = strength
    add_smudges(m, strength=0.7, density=0.35, haze=0.02, seed=3.0)
    return m


def _mat_glass(name="pl_glass_soda", tint=(0.96, 0.98, 0.97)):
    m, b = _new_mat(name, tint, 0.0, 0.0, trans=1.0, ior=1.52)
    if b is not None:
        add_smudges(m, strength=0.6, density=0.4, haze=0.015, scale=32.0, seed=1.0)
    return m


def _mat_water():
    m, b = _new_mat("pl_water", (1.0, 1.0, 1.0), 0.0, 0.0, trans=1.0, ior=1.333)
    if b is not None:
        nt = NT(m)
        vol = nt.node("ShaderNodeVolumeAbsorption")
        vol.inputs["Color"].default_value = (0.90, 0.97, 0.98, 1)
        vol.inputs["Density"].default_value = 0.6
        out = next(n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL")
        nt.l.new(vol.outputs[0], out.inputs["Volume"])
    return m


def _mat_bubble():
    m, b = _new_mat("pl_air_in_water", (1.0, 1.0, 1.0), 0.0, 0.0, trans=1.0, ior=1.0 / 1.333)
    return m


def _mat_acrylic():
    m, b = _new_mat("pl_acrylic", (0.97, 0.985, 0.98), 0.0, 0.0, trans=1.0, ior=1.49)
    if b is not None:
        add_smudges(m, strength=0.8, density=0.5, haze=0.03, scale=40.0, seed=5.0)
        add_dust(m, amount=0.04, specks=0.8)
        _thin_sheet_shadows(m, b)
    return m


def _thin_sheet_shadows(m, b, tint=(0.97, 0.98, 0.975)):
    """Thin flat sheets barely displace light: let non-camera rays pass (tinted) so whatever sits behind the
    sheet is lit by direct and bounced light."""
    nt = NT(m)
    out = next(n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL")
    lp = nt.node("ShaderNodeLightPath")
    tr = nt.node("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (*tint, 1)
    mx = nt.node("ShaderNodeMixShader")
    # camera rays see the real refractive sheet; every other ray (shadow, diffuse bounce) passes, because
    # with refractive caustics off Cycles would otherwise kill diffuse->glass paths and starve the card
    nt.l.new(lp.outputs["Is Camera Ray"], mx.inputs[0])
    nt.l.new(tr.outputs[0], mx.inputs[1])
    nt.l.new(b.outputs[0], mx.inputs[2])
    nt.l.new(mx.outputs[0], out.inputs["Surface"])


def _mat_card():
    m, b = _new_mat("pl_card_peach", (0.92, 0.55, 0.27), 0.62, 0.0, sheen=0.15)
    if b is not None:
        nt = NT(m)
        co = nt.coord("Object")
        fib = nt.noise(nt.vmath("MULTIPLY", co, (1.0, 1.0, 3.0)), 2500.0, 2, 0.5)
        _reroute(nt, b, "Base Color", nt.mix(nt.mul(fib, 0.12), (0.92, 0.55, 0.27, 1), (0.76, 0.43, 0.20, 1)))
        _reroute(nt, b, "Normal", nt.bump(fib, 0.05, 0.0002))
    return m


def _mat_ink():
    m, b = _new_mat("pl_ink", (0.035, 0.026, 0.018), 0.45)
    return m


def _mat_painted_wood_black():
    """Black satin-painted hardwood (sign base) with worn arrises showing brown wood, dust on top."""
    m, b = _new_mat("pl_wood_black", (0.016, 0.015, 0.014), 0.35, 0.0, coat=0.3, coat_rough=0.25)
    if b is None:
        return m
    nt = NT(m)
    bev = nt.node("ShaderNodeBevel", samples=6)
    bev.inputs["Radius"].default_value = 0.0012
    n0 = nt.normal()
    edge = nt.smooth(nt.vmath("DOT_PRODUCT", bev.outputs[0], n0), 0.985, 0.90)
    co = nt.coord("Object")
    brk = nt.smooth(nt.noise(co, 180.0, 3, 0.6), 0.55, 0.7)
    wear = nt.mul(edge, brk)
    _reroute(nt, b, "Base Color", nt.mix(wear, (0.016, 0.015, 0.014, 1), (0.16, 0.09, 0.05, 1)))
    _reroute(nt, b, "Roughness", nt.mix(wear, 0.35, 0.6, kind="FLOAT"))
    add_dust(m, amount=0.12)
    return m


def _mat_ceramic():
    m, b = _new_mat("pl_ceramic_glaze", (0.86, 0.86, 0.84), 0.12, 0.0, coat=0.6, coat_rough=0.05, sss=0.05)
    return m


def _mat_steel():
    m, b = _new_mat("pl_steel_brushed", (0.78, 0.77, 0.75), 0.22, 1.0, aniso=0.6)
    if b is not None:
        add_smudges(m, strength=0.5, density=0.6, haze=0.03)
    return m


def _mat_plate(name="pl_plate_white", color=(0.84, 0.835, 0.81), rough=0.28):
    """Glossy device-plate plastic with finger smudges round the receptacles."""
    m, b = _new_mat(name, color, rough, 0.0, sss=0.03)
    if b is not None:
        add_smudges(m, strength=0.8, density=0.55, haze=0.02, scale=60.0, seed=2.0)
    return m


def _mat_receptacle():
    return _new_mat("pl_receptacle", (0.82, 0.80, 0.74), 0.32, 0.0, sss=0.03)[0]


def _mat_brass():
    return _new_mat("pl_brass", (0.80, 0.62, 0.36), 0.3, 1.0)[0]


def _mat_jack_blue():
    return _new_mat("pl_jack_blue", (0.03, 0.20, 0.72), 0.32, 0.0)[0]


def _mat_lcd():
    """Reflective grey-green LCD under a clear window: digits are a separate dark mesh."""
    m, b = _new_mat("pl_lcd", (0.30, 0.33, 0.29), 0.08, 0.0, coat=1.0, coat_rough=0.03)
    return m


def _mat_polycarb():
    """Black polycarbonate luggage shell: glossy coat over a fine matte grain, scuffs and scratches."""
    m, b = _new_mat("pl_polycarb", (0.010, 0.010, 0.012), 0.45, 0.0, coat=0.8, coat_rough=0.12)
    if b is None:
        return m
    nt = NT(m)
    co = nt.coord("Object")
    grain = nt.noise(co, 1800.0, 2, 0.5)
    _reroute(nt, b, "Normal", nt.bump(grain, 0.05, 0.0002))
    # scratches: long thin anisotropic noise lines in random directions (2 sets)
    s1 = nt.smooth(nt.noise(nt.vmath("MULTIPLY", co, (300.0, 4.0, 300.0)), 1.0, 2, 0.5), 0.76, 0.80)
    s2 = nt.smooth(nt.noise(nt.vmath("MULTIPLY", co, (4.0, 300.0, 300.0)), 1.0, 2, 0.5), 0.77, 0.81)
    scr = nt.mx(s1, s2)
    lowz = nt.smooth(nt.sep(co)[2], 0.35, 0.10)
    scuff = nt.smooth(nt.noise(co, 25.0, 4, 0.6), 0.64, 0.78)
    w = nt.math("MINIMUM", nt.add(nt.mul(scr, 0.6), nt.mul(scuff, nt.mul(lowz, 0.8))), 1.0)
    _reroute(nt, b, "Base Color", nt.mix(w, (0.010, 0.010, 0.012, 1), (0.09, 0.09, 0.09, 1)))
    _reroute(nt, b, "Coat Roughness", nt.mix(w, 0.10, 0.5, kind="FLOAT"))
    add_smudges(m, strength=0.6, density=0.35, haze=0.03, seed=7.0)
    return m


def _mat_nylon(name="pl_nylon", color=(0.016, 0.016, 0.018), period=0.0007):
    """600D polyester / ballistic nylon: basket weave bump from two band textures, fibre sheen."""
    m, b = _new_mat(name, color, 0.62, 0.0, sheen=0.3, sheen_rough=0.4)
    if b is None:
        return m
    nt = NT(m)
    co = nt.coord("Object")
    x, y, z = nt.sep(co)
    f = TAU / period
    wx = nt.math("SINE", nt.mul(nt.add(x, y), f))
    wz = nt.math("SINE", nt.mul(z, f))
    check = nt.math("SINE", nt.mul(nt.add(nt.add(x, y), z), f * 0.5))
    weave = nt.add(nt.mul(nt.mx(wx, 0.0), nt.math("GREATER_THAN", check, 0.0)),
                   nt.mul(nt.mx(wz, 0.0), nt.math("LESS_THAN", check, 0.0)))
    slub = nt.noise(co, 120.0, 2, 0.5)
    _reroute(nt, b, "Normal", nt.bump(nt.add(weave, nt.mul(slub, 0.4)), 0.25, 0.00025))
    _reroute(nt, b, "Base Color", nt.mix(nt.mul(slub, 0.5), (*color, 1), (0.035, 0.035, 0.038, 1)))
    add_dust(m, amount=0.03, specks=0.6)
    return m


def _mat_webbing():
    m, b = _new_mat("pl_webbing", (0.012, 0.012, 0.013), 0.55, 0.0, sheen=0.4)
    if b is None:
        return m
    nt = NT(m)
    co = nt.coord("Object")
    rib = nt.math("SINE", nt.mul(nt.sep(co)[2], TAU / 0.0012))
    _reroute(nt, b, "Normal", nt.bump(rib, 0.25, 0.0002))
    return m


def _mat_braid():
    """Braided cable jacket: diagonal cross-hatch bump along the cable (UV u along length)."""
    m, b = _new_mat("pl_braid_black", (0.010, 0.010, 0.011), 0.55, 0.0, sheen=0.15, sheen_rough=0.5)
    if b is None:
        return m
    nt = NT(m)
    co = nt.coord("Object")
    x, y, z = nt.sep(co)
    s1 = nt.math("SINE", nt.mul(nt.add(nt.add(x, y), z), TAU / 0.0011))
    s2 = nt.math("SINE", nt.mul(nt.sub(nt.add(x, y), z), TAU / 0.0011))
    _reroute(nt, b, "Normal", nt.bump(nt.mul(s1, s2), 0.25, 0.0002))
    return m


_LOCAL_MATS = {
    "pl_laptop_shell": _mat_anodized, "pl_keycap": _mat_keycap, "pl_grille": _mat_grille,
    "pl_rubber": _mat_rubber, "pl_screen": _mat_screen, "pl_glass_soda": _mat_glass, "pl_water": _mat_water,
    "pl_air_in_water": _mat_bubble, "pl_acrylic": _mat_acrylic, "pl_card_peach": _mat_card, "pl_ink": _mat_ink,
    "pl_wood_black": _mat_painted_wood_black, "pl_ceramic_glaze": _mat_ceramic, "pl_steel_brushed": _mat_steel,
    "pl_plate_white": _mat_plate, "pl_receptacle": _mat_receptacle, "pl_brass": _mat_brass,
    "pl_jack_blue": _mat_jack_blue, "pl_lcd": _mat_lcd, "pl_polycarb": _mat_polycarb, "pl_nylon": _mat_nylon,
    "pl_webbing": _mat_webbing, "pl_braid_black": _mat_braid,
}


def mat(name):
    if name in _LOCAL_MATS:
        m = bpy.data.materials.get(name)
        return m if m is not None else _LOCAL_MATS[name]()
    return A.mat(name)


class PMB(MB):
    """MB that resolves pl_* materials locally."""

    def _tag(self, verts, m, faces=None):
        if isinstance(m, str):
            m = mat(m)
        return MB._tag(self, verts, m, faces)

    def rbox(self, w, d, h, r, center, m, seg=4, z_axis_rr=True):
        """Box with rounded vertical edges (plan radius r)."""
        cx, cy, cz = center
        poly = [(cx + x, cy + y) for x, y in _rrect(w, d, r, seg)]
        return self.prism(poly, cz - h / 2, cz + h / 2, m)

    def rbox_xz(self, w, h, y0, y1, r, cxz, m, seg=4):
        """Slab in the XZ plane between y0 (front) and y1 (back) with rounded corners seen from the front.
        cxz = (x, z) centre."""
        cx, cz = cxz
        poly = _rrect(w, h, r, seg)
        mx = Matrix.Translation((cx, y1, cz)) @ Matrix.Rotation(math.pi / 2, 4, "X")
        return self.prism(poly, 0.0, y1 - y0, m, mx=mx)


def _bool_cut(ob, cutter_mb, solver="EXACT"):
    """Cut real cavities: Boolean DIFFERENCE with the cutter mesh (cut walls take the cutter's material),
    applied immediately so cached copies stay self-contained."""
    cutter = cutter_mb.finish(ob.name + ".cutter", ob.parent, smooth=False)
    cutter.hide_render = True
    cutter.display_type = "WIRE"
    m = ob.modifiers.new("cut", "BOOLEAN")
    m.operation = "DIFFERENCE"
    m.solver = solver
    m.object = cutter
    try:
        m.material_mode = "TRANSFER"
        m.use_self = True                 # cutter pieces overlap (U-ground = disc + slot)
        m.use_hole_tolerant = True
    except Exception:
        pass
    try:
        vl = bpy.context.view_layer
        vl.update()
        if not any(o == ob for o in vl.objects):
            raise RuntimeError("not in view layer")
        vl.update()
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
        old = ob.data
        ob.modifiers.clear()
        ob.data = me
        if old.users == 0:
            bpy.data.meshes.remove(old)
        cm = cutter.data
        bpy.data.objects.remove(cutter)
        bpy.data.meshes.remove(cm)
    except Exception as e:                                   # leave the live modifier (cutter hidden)
        print("[props_life] boolean kept live:", e)
    return ob


# ======================================================================================================
# LAPTOP
# ======================================================================================================
KEY_ROWS = [  # (row height in u, [key widths in u]) from the back row to the front; 14.5 u wide
    (0.80, [1.45] + [1.0] * 12 + [1.05]),
    (1.0, [1.0] * 13 + [1.5]),
    (1.0, [1.5] + [1.0] * 13),
    (1.0, [1.75] + [1.0] * 11 + [1.75]),
    (1.0, [2.25] + [1.0] * 10 + [2.25]),
    (1.0, [1.0, 1.0, 1.0, 1.25, 5.0, 1.25, 1.0, 1.0, 1.0, 1.0]),
]


def laptop_open(w=0.3126, d=0.2212, base_t=0.0105, lid_t=0.0050, angle_deg=112, screen_strength=1.6,
                corner_r=0.011, port_side="right"):
    """14-inch class laptop (unbranded), lid open. Origin: bottom centre; front faces -Y.
    root['port'] = local position of the side USB-C port (for cables)."""
    root = _root("laptop_open")
    foot = 0.0008
    b = PMB()
    b.prism(_rrect(w, d, corner_r, 8), foot, foot + base_t, "pl_laptop_shell")
    b.finish("laptop.base", root, bevel=0.0018, bseg=3, angle=30)
    # rubber feet
    f = PMB()
    for sx in (-1, 1):
        for sy in (-1, 1):
            f.cyl(0.0075, foot + 0.0002, (sx * (w / 2 - 0.022), sy * (d / 2 - 0.022), foot / 2), "pl_rubber", segs=20)
    f.finish("laptop.feet", root, bevel=0.0002)
    zt = foot + base_t
    # keyboard well + keycaps
    u = 0.0191
    uy = 0.0185
    kw = 14.5 * u
    gap = 0.0027
    y = d / 2 - 0.012
    k = PMB()
    well_y1 = y + 0.002
    rows_h = sum(r[0] for r in KEY_ROWS) * uy
    well_y0 = y - rows_h - 0.002
    k.box2(-kw / 2 - 0.002, kw / 2 + 0.002, well_y0, well_y1, zt - 0.0008, zt - 0.0002, "plastic_black")
    keys = PMB()
    for rh, widths in KEY_ROWS:
        hh = rh * uy
        x = -kw / 2
        for kwu in widths:
            ww = kwu * u
            cxk, cyk = x + ww / 2, y - hh / 2
            keys.rbox(ww - gap, hh - gap, 0.0009, 0.0011, (cxk, cyk, zt - 0.00005), "pl_keycap", seg=3)
            x += ww
        y -= hh
    k.finish("laptop.well", root, smooth=False)
    keys.finish("laptop.keys", root, bevel=0.0003, bseg=1, angle=50)
    # trackpad (glass, flush, hairline gap) and speaker grilles
    t = PMB()
    tp_w, tp_d = 0.150, 0.080
    tpy = -d / 2 + 0.012 + tp_d / 2
    t.prism([(x, tpy + yy) for x, yy in _rrect(tp_w, tp_d, 0.006, 6)], zt - 0.0004, zt + 0.00002, "pl_laptop_shell")
    gx = kw / 2 + (w / 2 - kw / 2) / 2 + 0.001
    for sx in (-1, 1):
        t.prism([(sx * gx + x, (well_y0 + well_y1) / 2 + yy) for x, yy in _rrect(0.0095, well_y1 - well_y0, 0.002, 2)],
                zt - 0.0002, zt + 0.00003, "pl_grille")
    t.finish("laptop.deck", root, smooth=False)
    # side ports (right side): USB-C, HDMI-ish, SD slot as dark recesses
    p = PMB()
    side = 1 if port_side == "right" else -1
    xs = side * (w / 2 + 0.0002)
    for (yc, ww, hh) in ((d / 2 - 0.045, 0.0088, 0.0032), (d / 2 - 0.065, 0.014, 0.0045), (d / 2 - 0.095, 0.0245, 0.0018)):
        p.box2(xs - 0.0006, xs + 0.0001, yc - ww / 2, yc + ww / 2, foot + base_t / 2 - hh / 2, foot + base_t / 2 + hh / 2,
               "plastic_black")
    p.finish("laptop.ports", root, smooth=False)
    root["port"] = (side * w / 2, d / 2 - 0.045, foot + base_t / 2)
    # hinge barrel
    h = PMB()
    h.cyl(0.0042, w - 0.07, (0, d / 2 - 0.0035, zt + 0.0005), "pl_laptop_shell", axis="X", segs=24)
    h.finish("laptop.hinge_barrel", root)
    # lid on a hinge empty
    hinge = bpy.data.objects.new("laptop.hinge", None)
    hinge.empty_display_size = 0.03
    _link(hinge, root)
    hinge.location = (0, d / 2 - 0.0035, zt + 0.0005)
    hinge.rotation_euler = (-math.radians(angle_deg - 90), 0, 0)
    lid_h = d - 0.004
    L = PMB()
    poly = [(x, yy + lid_h / 2 + 0.002) for x, yy in _rrect(w, lid_h, corner_r, 8)]
    mxl = Matrix.Translation((0, lid_t, 0)) @ Matrix.Rotation(math.pi / 2, 4, "X")
    L.prism(poly, 0.0, lid_t, "pl_laptop_shell", mx=mxl)
    L.finish("laptop.lid", hinge, bevel=0.0012, bseg=3, angle=30)
    # front: one black glass quad; the image contains bezel, notch and display
    s = PMB()
    fw, fh = w - 0.002, lid_h - 0.002
    z0 = 0.002 + 0.001
    s.quad([(-fw / 2, -0.0002, z0), (fw / 2, -0.0002, z0), (fw / 2, -0.0002, z0 + fh), (-fw / 2, -0.0002, z0 + fh)],
           "pl_screen")
    s.finish("laptop.screen", hinge, smooth=False, uv="fit_xz", recalc=False)
    mat("pl_screen").node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = screen_strength
    return root


# ======================================================================================================
# TABLEWARE
# ======================================================================================================
def water_glass(height=0.105, r=0.036, fill=0.55, bubbles=60, seed=3):
    """Thick-based tumbler (soda-lime, smudged) with water: meniscus, slight overlap into the wall for
    a clean nested interface, and small air bubbles clinging to the inner wall below the waterline."""
    root = _root("water_glass")
    rng = random.Random(seed)
    m = PMB()
    rb = r * 0.88
    base = 0.011
    wall = 0.0022
    prof = [(0, 0), (rb - 0.003, 0), (rb, 0.0025), (r, height - 0.001), (r - 0.0006, height),
            (r - wall + 0.0004, height), (r - wall, height - 0.001), (rb - wall, base + 0.002),
            (rb - wall - 0.004, base), (0, base - 0.0008)]
    m.lathe(prof, "pl_glass_soda", segs=64)
    m.finish("glass", root, bevel=0.0, recalc=True)

    def rin(z):
        return (rb - wall) + (r - wall - (rb - wall)) * (z - base) / (height - base)

    if fill > 0:
        wv = PMB()
        zt = base + (height - base) * fill
        ov = 0.0002
        rt = rin(zt) + ov
        prof = [(0, base - 0.0008 + ov), (rb - wall - 0.004, base + ov), (rb - wall + ov, base + 0.002),
                (rt - 0.0002, zt - 0.0012), (rt - 0.0006, zt + 0.0006), (rt - 0.0016, zt + 0.0002),
                (rt - 0.004, zt), (0, zt)]
        wv.lathe(prof, "pl_water", segs=64)
        wv.finish("water", root, recalc=True)
        if bubbles:
            bb = PMB()
            for i in range(bubbles):
                z = rng.uniform(base + 0.003, zt - 0.003)
                a = rng.uniform(0, TAU)
                br = rng.choice((0.00025, 0.0003, 0.0004, 0.0005, 0.0007))
                rr = rin(z) - br * 0.7
                bb.sphere(br, (rr * math.cos(a), rr * math.sin(a), z), "pl_air_in_water", u=10, v=6)
            bb.finish("bubbles", root)
    return root


def bowl_spoon(diameter=0.118, height=0.052, spoon=True):
    """White glazed bowl on a foot ring with a stainless teaspoon leaning on the rim (IMG_4965)."""
    root = _root("bowl_spoon")
    r = diameter / 2
    m = PMB()
    prof = [(0, 0.003), (0.022, 0.003), (0.023, 0.0), (0.027, 0.0), (0.028, 0.004), (0.035, 0.008),
            (r * 0.82, height * 0.45), (r * 0.97, height * 0.86), (r, height), (r - 0.0035, height),
            (r * 0.94 - 0.003, height * 0.84), (r * 0.78 - 0.003, height * 0.42), (0.03, 0.0095), (0, 0.0085)]
    m.lathe(prof, "pl_ceramic_glaze", segs=64)
    m.finish("bowl", root, subsurf=1)
    if spoon:
        s = PMB()
        # spoon bowl: squashed half-ellipsoid shell (lathe in local frame then transform)
        L = 0.135
        bowl_l, bowl_w = 0.042, 0.027
        prof = [(0.0, -0.0055), (0.4, -0.0052), (0.7, -0.0042), (0.9, -0.0025), (1.0, 0.0), (0.97, 0.0007),
                (0.86, -0.0016), (0.66, -0.0033), (0.37, -0.0043), (0.0, -0.0046)]
        ring = 32
        bm = s.bm
        rings = []
        for (q, z) in prof:
            rr = []
            for k in range(ring):
                a = TAU * k / ring
                rr.append(bm.verts.new((q * bowl_w / 2 * math.cos(a), q * bowl_l / 2 * math.sin(a), z)))
            rings.append(rr)
        fcs = []
        for r0, r1 in zip(rings, rings[1:]):
            for k in range(ring):
                fcs.append(bm.faces.new((r0[k], r0[(k + 1) % ring], r1[(k + 1) % ring], r1[k])))
        c0 = bm.verts.new((0, 0, -0.0055))
        c1 = bm.verts.new((0, 0, -0.0046))
        for k in range(ring):
            fcs.append(bm.faces.new((rings[0][(k + 1) % ring], rings[0][k], c0)))
            fcs.append(bm.faces.new((rings[-1][k], rings[-1][(k + 1) % ring], c1)))
        s._tag([v for rr in rings for v in rr] + [c0, c1], "pl_steel_brushed", fcs)
        # handle: tapered flat sweep from the bowl tip upward
        pts = catmull([Vector((0, bowl_l / 2 - 0.002, 0.0)), Vector((0, bowl_l / 2 + 0.02, 0.004)),
                       Vector((0, bowl_l / 2 + 0.06, 0.006)), Vector((0, L - bowl_l / 2, 0.004))], seg=10)
        n = len(pts)
        sc = [((0.35 + 0.65 * (i / (n - 1)) ** 1.5) * (1.0 if i < n - 4 else 0.8), 1.0) for i in range(n)]
        s.sweep(pts, _rrect(0.012, 0.0018, 0.0008, 2), "pl_steel_brushed", side=(1, 0, 0), scales=sc)
        sp = s.finish("spoon", root, subsurf=1)
        # rest it in the bowl: bowl part near the far wall, handle over the near rim
        rz = -0.55
        sp.rotation_euler = (math.radians(25), 0, rz)        # handle rests on the far rim
        off = Matrix.Rotation(rz, 3, "Z") @ Vector((0.0, -0.005, 0.0))
        sp.location = (off.x, off.y, 0.026)
    return root


# ======================================================================================================
# SIGN
# ======================================================================================================
def _load_font():
    for p in FONT_PATHS:
        if os.path.exists(p):
            f = bpy.data.fonts.get(os.path.basename(p))
            if f is None:
                f = bpy.data.fonts.load(p, check_existing=True)
            return f
    return None


def _text(name, body, size, parent, loc, m, spacing=1.0, width_fit=None):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.size = size
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.space_character = spacing
    cu.space_line = 0.95
    f = _load_font()
    if f is not None:
        cu.font = f
    cu.materials.append(mat(m))
    ob = _link(bpy.data.objects.new(name, cu), parent)
    ob.location = loc
    ob.rotation_euler = (math.pi / 2, 0, 0)
    return ob


def table_tent_sign(text="Stay\nConnected", card_w=0.095, card_h=0.127, network="The Club SFO",
                    password="clubsfo", base_w=0.115, post_h=0.050, base_d=0.030):
    """Wi-Fi sign as in IMG_4970: black wooden U base (bar + two posts with slots), card sandwiched between
    two 2 mm clear acrylic sheets standing in the slots. Text layout measured from the photo."""
    root = _root("table_tent_sign")
    b = PMB()
    bar_h = 0.016
    post_w = 0.011
    b.box2(-base_w / 2, base_w / 2, -base_d / 2, base_d / 2, 0.0, bar_h, "pl_wood_black")
    for sx in (-1, 1):
        x1 = sx * base_w / 2
        x0 = x1 - sx * post_w
        b.box2(min(x0, x1), max(x0, x1), -base_d / 2, base_d / 2, bar_h - 0.001, post_h, "pl_wood_black")
    b.finish("sign.base", root, bevel=0.0012, bseg=2, angle=40)
    # acrylic sheets (slot is 5.5 mm: 2 + 2 sheets + 0.4 mm card + play)
    ac = PMB()
    sw = base_w - 2 * post_w + 0.008
    sh = card_h + 0.010
    z0 = bar_h - 0.010
    for yy in (-0.0024, 0.0024):
        ac.box2(-sw / 2, sw / 2, yy - 0.001, yy + 0.001, z0, z0 + sh, "pl_acrylic")
    ac.finish("sign.acrylic", root, bevel=0.0004, bseg=2)
    c = PMB()
    cz0 = z0 + 0.004
    c.box2(-card_w / 2, card_w / 2, -0.0002, 0.0002, cz0, cz0 + card_h, "pl_card_peach")
    c.finish("sign.card", root, smooth=False)
    yf = -0.00025
    top = cz0 + card_h
    # positions measured on the photo (from the card top): title lines at 0.0197 / 0.035 m, cap ~12 mm
    lines = text.split("\n")
    for i, ln in enumerate(lines):
        _text(f"sign.title{i}", ln, 0.0168, root, (0, yf, top - 0.0197 - 0.0153 * i), "pl_ink", spacing=0.98)
    _text("sign.k1", "WI-FI NAME", 0.0042, root, (0, yf, top - 0.0863), "pl_ink", spacing=1.35)
    _text("sign.v1", network, 0.0060, root, (0, yf, top - 0.0942), "pl_ink")
    _text("sign.k2", "PASSWORD", 0.0042, root, (0, yf, top - 0.1068), "pl_ink", spacing=1.35)
    _text("sign.v2", password, 0.0052, root, (0, yf, top - 0.1150), "pl_ink")
    return root


# ======================================================================================================
# WALL DEVICES
# ======================================================================================================
def _screw(mb, center, r=0.0034, head_h=0.0014, slot=True, angle=None, m="pl_plate_white", rng=None):
    """Oval-head slotted screw seen from the front (axis along -Y). Slot angle random like real installs."""
    cx, cy, cz = center
    prof = [(0, 0), (r, 0), (r * 0.97, head_h * 0.35), (r * 0.8, head_h * 0.75), (r * 0.45, head_h * 0.97), (0, head_h)]
    mx = Matrix.Translation((cx, cy, cz)) @ Matrix.Rotation(math.pi / 2, 4, "X")
    mb.lathe(prof, m, segs=32, mx=mx)
    cut = None
    if slot:
        a = angle if angle is not None else (rng or random).uniform(0, math.pi)
        cut = PMB()
        cut.box((r * 2.4, head_h * 1.3, 0.0008), (0, 0, 0), "plastic_black")
        mxs = Matrix.Translation((cx, cy - head_h * 1.05, cz)) @ Matrix.Rotation(a, 4, "Y")
        bmesh.ops.transform(cut.bm, matrix=mxs, verts=cut.bm.verts)
    return cut


def _plate_body(root, name, w, h, t):
    """Pillow-edged 1-gang plate: back slab + slightly smaller front slab, heavily rounded."""
    p = PMB()
    p.rbox_xz(w, h, -t * 0.55, 0.0, 0.004, (0, h / 2), "pl_plate_white", seg=4)
    p.rbox_xz(w - 0.003, h - 0.003, -t, -t * 0.55 + 0.0002, 0.003, (0, h / 2), "pl_plate_white", seg=4)
    return p.finish(name, root, bevel=0.0012, bseg=3, angle=30)


def _tmp_mesh(mb):
    me = bpy.data.meshes.new("pl_tmp")
    mb.bm.to_mesh(me)
    mb.bm.free()
    return me


def outlet_plate(w=0.0700, h=0.1143, t=0.0055, seed=1):
    """Standard duplex receptacle + 1-gang plate (IMG_4970): pillow-edged plate, two receptacle faces with
    recessed hot/neutral slots and U-ground holes (real cavities), slotted centre screw."""
    rng = random.Random(seed)
    root = _root("outlet_plate")
    _plate_body(root, "outlet.plate", w, h, t)
    r = PMB()
    rec = PMB()
    yf = -t - 0.0016                                   # receptacle faces stand 1.6 mm proud of the plate
    for zc in (h / 2 + 0.0193, h / 2 - 0.0193):
        r.rbox_xz(0.0345, 0.0275, yf, -t + 0.002, 0.0105, (0, zc), "pl_receptacle", seg=6)
        for (x0, ww, hh) in ((-0.0064, 0.0019, 0.0079), (0.0064, 0.0019, 0.0094)):      # hot / neutral
            rec.box2(x0 - ww / 2, x0 + ww / 2, yf - 0.002, yf + 0.003, zc + 0.003 - hh / 2, zc + 0.003 + hh / 2,
                     "plastic_black")                    # blind slots, 3 mm deep with a black floor
        rec.cyl(0.0024, 0.005, (0, yf + 0.0005, zc - 0.0075), "plastic_black", axis="Y", segs=20)   # U ground
        rec.box2(-0.0024, 0.0024, yf - 0.002, yf + 0.003, zc - 0.0075, zc - 0.0052, "plastic_black")
    ob = r.finish("outlet.receptacles", root, bevel=0.0006, bseg=2, angle=30)
    _bool_cut(ob, rec)
    s = PMB()
    cut = _screw(s, (0, -t, h / 2), rng=rng)
    _bool_cut(s.finish("outlet.screw", root), cut)
    return root


def data_plate(w=0.0700, h=0.1143, t=0.0055, ports=2, seed=2):
    """1-gang data plate: two blue keystone jacks (RJ45 openings with gold contact pins), label window."""
    rng = random.Random(seed)
    root = _root("data_plate")
    _plate_body(root, "data.plate", w, h, t)
    j = PMB()
    k2 = PMB()
    pins = PMB()
    yf = -t - 0.0010
    zc = h / 2 + 0.002
    for k in range(ports):
        xc = (k - (ports - 1) / 2) * 0.0158
        j.box2(xc - 0.0073, xc + 0.0073, yf, -0.0008, zc - 0.0085, zc + 0.0095, "pl_jack_blue")
        k2.box2(xc - 0.0058, xc + 0.0058, yf - 0.002, yf + 0.0045, zc - 0.0055, zc + 0.0045, "plastic_black")
        k2.box2(xc - 0.0024, xc + 0.0024, yf - 0.002, yf + 0.0045, zc - 0.0075, zc - 0.0054, "plastic_black")
        for q in range(8):                                  # gold contacts on the top of the opening
            px = xc - 0.0046 + q * 0.0013
            pins.box2(px - 0.0003, px + 0.0003, yf + 0.0015, yf + 0.0044, zc + 0.0036, zc + 0.0044, "pl_brass")
    pins.box2(-0.016, 0.016, -t - 0.0002, -t + 0.0002, h / 2 + 0.024, h / 2 + 0.033, "pl_receptacle")   # label
    _bool_cut(j.finish("data.jacks", root, bevel=0.0004, bseg=1), k2)
    pins.finish("data.pins", root, smooth=False)
    s = PMB()
    c1 = _screw(s, (0, -t, h / 2 + 0.0405), rng=rng)
    c2 = _screw(s, (0, -t, h / 2 - 0.0405), rng=rng)
    _me = _tmp_mesh(c2)
    c1.bm.from_mesh(_me)
    bpy.data.meshes.remove(_me)
    _bool_cut(s.finish("data.screws", root), c1)
    _text("data.label", "A-12   A-13", 0.0036, root, (0, -t - 0.00025, h / 2 + 0.0285), "pl_ink", spacing=1.1)
    return root


def thermostat(w=0.088, h=0.118, t=0.024, temp="72"):
    """Wall thermostat: pillowed white body, recessed LCD window with segment digits, three buttons, vents."""
    root = _root("thermostat")
    p = PMB()
    p.rbox_xz(w, h, -t * 0.6, 0.0, 0.010, (0, h / 2), "pl_plate_white", seg=6)
    p.rbox_xz(w - 0.006, h - 0.006, -t, -t * 0.6 + 0.0005, 0.008, (0, h / 2), "pl_plate_white", seg=6)
    p.finish("thermostat.body", root, bevel=0.003, bseg=4, angle=30)
    d = PMB()
    zl = h * 0.62
    d.rbox_xz(0.050, 0.030, -t - 0.0003, -t + 0.001, 0.002, (0, zl), "pl_lcd", seg=3)
    for k in range(3):
        d.cyl(0.0042, 0.0016, (-0.018 + k * 0.018, -t - 0.0006, h * 0.27), "pl_plate_white", axis="Y", segs=20)
    for k in range(7):                                  # vent slots, top and bottom
        x = -0.024 + k * 0.008
        d.box2(x - 0.0022, x + 0.0022, -t * 0.55, -t * 0.25, h - 0.0005, h + 0.0003, "plastic_black")
        d.box2(x - 0.0022, x + 0.0022, -t * 0.55, -t * 0.25, -0.0003, 0.0005, "plastic_black")
    d.finish("thermostat.front", root, bevel=0.0005, bseg=2)
    _text("thermostat.digits", temp, 0.018, root, (-0.004, -t - 0.00035, zl), "pl_ink")
    _text("thermostat.unit", "°F", 0.0055, root, (0.014, -t - 0.00035, zl + 0.005), "pl_ink")
    return root


# ======================================================================================================
# LUGGAGE
# ======================================================================================================
def _rounded_box_mesh(hx, hy, hz, r, cuts, grooves=None, seam=None):
    """Cube -> rounded box by projection; optional grooves on +-Y faces (list of x centres) and a
    recessed seam band at |y| < seam on the side faces. Returns a bmesh."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    inner = Vector((hx - r, hy - r, hz - r))
    for v in bm.verts:
        p = Vector((v.co.x * 2 * hx, v.co.y * 2 * hy, v.co.z * 2 * hz))
        q = Vector((max(-inner.x, min(inner.x, p.x)), max(-inner.y, min(inner.y, p.y)),
                    max(-inner.z, min(inner.z, p.z))))
        dv = p - q
        n = dv.normalized() if dv.length > 1e-9 else Vector((0, 0, 1))
        p = q + n * r
        if grooves and abs(n.y) > 0.6:
            fade = min(1.0, max(0.0, (hz - 0.06 - abs(p.z)) / 0.04))
            depth = 0.0
            for gx_, gw, gd in grooves:
                tt = (p.x - gx_) / gw
                if abs(tt) < 1:
                    depth = max(depth, gd * math.cos(tt * math.pi / 2) ** 2)
            p -= n * depth * fade * abs(n.y)
        if seam and abs(p.y) < seam * 1.6 and abs(n.y) < 0.7:
            tt = max(0.0, 1 - (abs(p.y) / (seam * 1.6)) ** 2)
            p -= n * 0.0045 * tt
        v.co = p
    return bm


def rolling_suitcase(w=0.36, d=0.23, h=0.55, handle_ext=0.36, seed=4):
    """Black polycarbonate carry-on spinner: rounded shell with moulded grooves, recessed seam with a real
    zipper (tape + ~500 teeth + two sliders and pulls), spinner wheels (housing, swivel fork, twin treaded
    wheels), telescopic handle and padded top handle. Origin: floor centre."""
    root = _root("rolling_suitcase")
    wz = 0.07
    hx, hy, hz = w / 2, d / 2, h / 2
    cz = wz + hz
    r = 0.045
    grooves = [(x, 0.016, 0.005) for x in (-0.12, -0.06, 0.0, 0.06, 0.12)]
    bm = _rounded_box_mesh(hx, hy, hz, r, 44, grooves=grooves, seam=0.006)
    bmesh.ops.translate(bm, vec=(0, 0, cz), verts=bm.verts)
    me = bpy.data.meshes.new("case.shell")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat("pl_polycarb"))
    me.shade_smooth()
    shell = _link(bpy.data.objects.new("case.shell", me), root)
    # zipper on the seam: perimeter of the XZ rounded rect at y = 0, inset into the recess
    zp = PMB()
    ri = r - 0.0042
    path = []
    for (ccx, ccz, a0) in ((hx - r, hz - r, 0), (-hx + r, hz - r, 90), (-hx + r, -hz + r, 180), (hx - r, -hz + r, 270)):
        for k in range(10):
            a = math.radians(a0 + 90 * k / 9)
            path.append(Vector((ccx + (r - 0.0040) * math.cos(a), 0, cz + ccz + (r - 0.0040) * math.sin(a))))
    # resample uniformly
    segs = [(path[i], path[(i + 1) % len(path)]) for i in range(len(path))]
    total = sum((b_ - a_).length for a_, b_ in segs)
    pitch = 0.0032
    nT = int(total / pitch)
    pts = []
    acc = 0.0
    si = 0
    a_, b_ = segs[0]
    sl = (b_ - a_).length
    for i in range(nT):
        s_ = i * pitch
        while s_ > acc + sl:
            acc += sl
            si += 1
            a_, b_ = segs[si]
            sl = (b_ - a_).length
        tt = (s_ - acc) / sl
        pts.append((a_.lerp(b_, tt), (b_ - a_).normalized()))
    for i, (pp, tg) in enumerate(pts):
        # skip the bottom run (hinge side on real cases)
        if pp.z < wz + 0.05:
            continue
        nrm = Vector((tg.z, 0, -tg.x))          # outward in XZ for a CCW path
        side = 1 if i % 2 else -1
        mxx = Matrix.Translation(pp + nrm * 0.0008 + Vector((0, side * 0.0012, 0)))
        rot = Matrix((tg, Vector((0, 1, 0)), nrm)).transposed().to_4x4()
        zp.box((0.0022, 0.0042, 0.0016), (0, 0, 0), "plastic_black")
        zp.bm.verts.ensure_lookup_table()
        vs = [zp.bm.verts[j] for j in range(len(zp.bm.verts) - 8, len(zp.bm.verts))]
        bmesh.ops.transform(zp.bm, matrix=mxx @ rot, verts=vs)
    zp.finish("case.zipper_teeth", root, smooth=False)
    tape = PMB()
    tp = [pp - Vector((tg.z, 0, -tg.x)) * 0.0004 for pp, tg in pts if pp.z >= wz + 0.05]
    tape.sweep(tp, [(-0.0075, -0.0004), (0.0075, -0.0004), (0.0075, 0.0004), (-0.0075, 0.0004)], "pl_webbing",
               side=(0, 1, 0), cap=True)
    tape.finish("case.zipper_tape", root, smooth=False)
    # sliders + pulls at the top centre
    sl_ = PMB()
    for sx in (-1, 1):
        x = sx * 0.035
        z = cz + hz - 0.0005
        sl_.rbox(0.016, 0.012, 0.007, 0.003, (x, 0, z + 0.003), "metal_black", seg=3)
        sl_.box((0.008, 0.003, 0.03), (x + sx * 0.014, 0, z + 0.006), "metal_black", rot=(0, math.radians(80 * sx), 0))
    sl_.finish("case.sliders", root, bevel=0.0012, bseg=2)
    # top carry handle (on the +Y back half top) and telescopic handle housing
    hd = PMB()
    hy0 = 0.045
    pts_h = catmull([Vector((-0.075, hy0, cz + hz - 0.004)), Vector((-0.06, hy0, cz + hz + 0.022)),
                     Vector((0.06, hy0, cz + hz + 0.022)), Vector((0.075, hy0, cz + hz - 0.004))], seg=8)
    hd.sweep(pts_h, _rrect(0.026, 0.012, 0.0055, 3), "plastic_black", side=(0, 1, 0))
    for sx in (-1, 1):
        hd.rbox(0.03, 0.03, 0.008, 0.008, (sx * 0.075, hy0, cz + hz + 0.001), "plastic_black")
    hb = d / 2 - 0.03
    hd.rbox(0.25, 0.05, 0.012, 0.012, (0, hb, cz + hz + 0.002), "plastic_black")
    gz = cz + hz + 0.006 + handle_ext
    grip = catmull([Vector((-0.105, hb, gz - 0.01)), Vector((-0.095, hb, gz + 0.012)), Vector((0.095, hb, gz + 0.012)),
                    Vector((0.105, hb, gz - 0.01))], seg=8)
    hd.sweep(grip, _rrect(0.028, 0.022, 0.009, 3), "plastic_black", side=(0, 1, 0))
    hd.finish("case.handles", root, bevel=0.0015, bseg=2, subsurf=1)
    tb = PMB()
    for sx in (-1, 1):
        x = sx * 0.1
        tb.rbox(0.020, 0.013, handle_ext * 0.55, 0.004, (x, hb, cz + hz + 0.006 + handle_ext * 0.275), "metal_black", seg=3)
        tb.rbox(0.017, 0.0105, handle_ext * 0.5 + 0.02, 0.0035, (x, hb, gz - handle_ext * 0.25), "metal_chrome", seg=3)
    tb.finish("case.tubes", root)
    # spinner wheels
    wh = PMB()
    rubber = "pl_rubber"
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * (hx - 0.038), sy * (hy - 0.038)
            wh.rbox(0.062, 0.062, 0.024, 0.018, (cx, cy, wz - 0.002), "plastic_black", seg=4)   # corner housing
            wh.cyl(0.010, 0.012, (cx, cy, wz - 0.018), "metal_black", segs=16)                   # swivel
            wh.box2(cx - 0.006, cx + 0.006, cy - 0.022, cy + 0.006, 0.026, wz - 0.020, "plastic_black")  # fork
            for k in (-1, 1):
                tread = [(0.0, -0.0062), (0.020, -0.0062), (0.024, -0.0052), (0.026, -0.003), (0.0265, 0.0),
                         (0.026, 0.003), (0.024, 0.0052), (0.020, 0.0062), (0.0, 0.0062)]
                mxw = Matrix.Translation((cx + k * 0.0105, cy - 0.008, 0.0265)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
                wh.lathe(tread, rubber, segs=32, mx=mxw)
                wh.cyl(0.006, 0.0135, (cx + k * 0.0105, cy - 0.008, 0.0265), "metal_chrome", axis="X", segs=16)
    wh.finish("case.wheels", root, bevel=0.002, bseg=2)
    shell["collider"] = True
    m_ = shell.modifiers.new("Subsurf", "SUBSURF")
    m_.levels = 0
    m_.render_levels = 1
    return root


def _surface_path(bvh, pts, out_dir_fn, offset=0.0015):
    """Project points onto a BVH surface by casting rays inward from outside along -out_dir_fn(p)."""
    res = []
    for p in pts:
        o = out_dir_fn(p)
        hit = bvh.ray_cast(p + o * 0.2, -o, 0.4)
        if hit[0] is not None:
            res.append((hit[0] + hit[1] * offset, hit[1]))
    return res


def backpack(w=0.30, d=0.17, h=0.44, seed=5, lean_deg=8.0, fullness=0.6, lean_side_deg=0.0):
    """Black polyester laptop backpack: soft body (for cloth settling), front pocket, coil zippers that follow
    the surface (teeth + sliders + cord pulls), webbing straps with padding, grab loop.
    Origin floor centre, straps on +Y. settle_backpack() relaxes it with Blender cloth."""
    root = _root("backpack")
    rng = random.Random(seed)
    piv = bpy.data.objects.new("backpack.pivot", None)
    piv.empty_display_size = 0.05
    _link(piv, root)
    piv.rotation_euler = (math.radians(lean_deg), math.radians(lean_side_deg), 0)
    piv.location = (0, d * 0.35, 0)
    yo = -d * 0.35
    b = PMB()
    A._soft_body(b, w, d, h, (0, yo, 0), "pl_nylon", rng, front_bulge=0.02 * fullness + 0.005, taper=0.08,
                 segs=48, rows=26, jitter=0.002)
    bmesh.ops.remove_doubles(b.bm, verts=b.bm.verts, dist=0.0015)     # collapsed dome ring -> clean pole
    body = b.finish("backpack.body", piv, subsurf=1, recalc=True)
    body["cloth_body"] = True
    me = body.data
    bvh = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
    parts = []
    p = PMB()
    A._soft_body(p, w * 0.76, 0.075, h * 0.46, (0, yo - d / 2 + 0.018, 0.03), "pl_nylon", rng, front_bulge=0.012,
                 dome=0.3, jitter=0.0015, segs=32, rows=14)
    bmesh.ops.remove_doubles(p.bm, verts=p.bm.verts, dist=0.0015)
    parts.append(p.finish("backpack.pocket", piv, subsurf=1, recalc=True))
    # zippers: main compartment arc over the top (front side) and pocket arc
    zmb = {"main": PMB(), "pocket": PMB()}

    def zipper(path_pts, bvh_, out_fn, label):
        z = zmb[label]
        proj = _surface_path(bvh_, path_pts, out_fn, offset=0.0012)
        if len(proj) < 4:
            return
        pts_ = [q for q, _ in proj]
        tot = sum((b2 - a2).length for a2, b2 in zip(pts_, pts_[1:]))
        n = max(4, int(tot / 0.0028))
        res = []
        for i in range(n):
            s_ = tot * i / (n - 1)
            acc = 0.0
            for (a2, n2), (b2, nb) in zip(proj, proj[1:]):
                L = (b2 - a2).length
                if acc + L >= s_ or (b2 is pts_[-1]):
                    t_ = 0 if L == 0 else min(1.0, (s_ - acc) / L)
                    res.append((a2.lerp(b2, t_), n2.lerp(nb, t_).normalized()))
                    break
                acc += L
        tape = []
        for i, (q, nn) in enumerate(res):
            tg = (res[min(i + 1, len(res) - 1)][0] - res[max(i - 1, 0)][0]).normalized()
            bi = nn.cross(tg).normalized()
            side = 1 if i % 2 else -1
            M_ = Matrix((tg, bi, nn)).transposed().to_4x4()
            M_.translation = q + bi * side * 0.0009 + nn * 0.0006
            z.box((0.0018, 0.0034, 0.0013), (0, 0, 0), "plastic_black")
            z.bm.verts.ensure_lookup_table()
            vs = [z.bm.verts[j] for j in range(len(z.bm.verts) - 8, len(z.bm.verts))]
            bmesh.ops.transform(z.bm, matrix=M_, verts=vs)
            tape.append(q)
        # slider + cord pull near one end
        q, nn = res[int(len(res) * 0.22)]
        z.sphere(0.0055, q + nn * 0.004, "metal_black", scale=(1.0, 1.0, 0.6), u=12, v=8)
        pull = [q + nn * 0.006, q + nn * 0.008 - Vector((0, 0, 0.02)), q + nn * 0.006 - Vector((0, 0, 0.045))]
        z.sweep(catmull(pull, seg=4), _circle(0.0016, 8), "pl_webbing", side=(1, 0, 0))
        z.sphere(0.004, pull[-1], "plastic_black", scale=(1, 1, 1.6), u=10, v=6)
        return tape

    def out_front(p_):
        return Vector((p_.x * 0.3, -1.0, 0.0)).normalized()

    def out_top(p_):
        return Vector((p_.x / max(w / 2, 1e-3), -0.3, 0.6)).normalized()

    arc = []
    for i in range(41):
        t = i / 40
        a = math.pi * t
        x = -w * 0.43 * math.cos(a)
        zz = h * (0.30 + 0.62 * math.sin(a) ** 0.6)
        arc.append(Vector((x, yo - d * 0.18, zz)))
    zipper(arc, bvh, lambda p_: Vector((p_.x / (w / 2), -0.6, max(0.0, (p_.z - h * 0.6) / h) * 3)).normalized(), "main")
    pk = parts[0].data
    bvh_p = BVHTree.FromPolygons([v.co.copy() for v in pk.vertices], [tuple(p.vertices) for p in pk.polygons])
    parc = []
    for i in range(31):
        t = i / 30
        a = math.pi * t
        parc.append(Vector((-w * 0.30 * math.cos(a), yo - d / 2 - 0.02, 0.03 + h * 0.46 * (0.45 + 0.5 * math.sin(a) ** 0.7))))
    zipper(parc, bvh_p, out_front, "pocket")
    parts.append(zmb["main"].finish("backpack.zipper_main", piv, smooth=False))
    zp_ob = zmb["pocket"].finish("backpack.zipper_pocket", piv, smooth=False)
    zp_ob["cloth_target_id"] = "pocket"            # follows the pocket, which follows the body
    parts[0]["cloth_id"] = "pocket"
    parts.append(zp_ob)
    # straps, padding and grab loop (back side)
    s = PMB()
    for sx in (-1, 1):
        pts = catmull([Vector((sx * 0.06, yo + d / 2 - 0.01, h * 0.9)), Vector((sx * 0.075, yo + d / 2 + 0.035, h * 0.7)),
                       Vector((sx * 0.095, yo + d / 2 + 0.045, h * 0.4)), Vector((sx * 0.115, yo + d / 2 + 0.02, h * 0.12)),
                       Vector((sx * 0.12, yo + d / 2 - 0.01, h * 0.05))], seg=10)
        s.sweep(pts, _rrect(0.064, 0.016, 0.0075, 3), "pl_nylon", side=(1, 0, 0))
        tail = catmull([Vector((sx * 0.12, yo + d / 2 - 0.005, h * 0.07)), Vector((sx * 0.135, yo + d / 2 + 0.01, h * 0.02)),
                        Vector((sx * 0.13, yo + d / 2 + 0.03, 0.004))], seg=6)
        s.sweep(tail, _rrect(0.025, 0.0018, 0.0008, 2), "pl_webbing", side=(1, 0, 0))
    hp = catmull([Vector((-0.035, yo + 0.012, h - 0.008)), Vector((-0.02, yo + 0.014, h + 0.03)),
                  Vector((0.02, yo + 0.014, h + 0.03)), Vector((0.035, yo + 0.012, h - 0.008))], seg=8)
    s.sweep(hp, _rrect(0.024, 0.0025, 0.0010, 2), "pl_webbing", side=(0, 1, 0))
    parts.append(s.finish("backpack.straps", piv, bevel=0.0015, bseg=2))
    for ob in parts:
        ob["cloth_follow"] = True
    return root


# ======================================================================================================
# PHYSICS: cable (verlet) and backpack settling (Blender cloth)
# ======================================================================================================
def rope_sim(a, a_dir, b, b_dir, length, seg=0.004, boxes=(), floor_z=0.0, radius=0.0019, steps=900,
             iters=30, bend=0.35, friction=0.85, bulge=(0.0, -1.0, 0.0), seed=1):
    """Position-based (verlet) cable between pinned ends a, b with fixed exit directions.
    boxes: [(xmin, xmax, ymin, ymax, ztop)] solid blocks (desk, laptop) the cable lies on or around.
    Returns a list of Vectors. Pure python, ~1 s for 80 nodes."""
    rng = random.Random(seed)
    a, b, a_dir, b_dir = Vector(a), Vector(b), Vector(a_dir).normalized(), Vector(b_dir).normalized()
    n = max(8, int(length / seg))
    L0 = length / n
    # initial: lifted arc bulging toward `bulge` so the cable starts longer than the span
    span = (b - a).length
    sag = math.sqrt(max(0.0, (length ** 2 - span ** 2))) * 0.45
    P = []
    bv = Vector(bulge).normalized()
    for i in range(n + 1):
        t = i / n
        base = a.lerp(b, t)
        lift = Vector((0, 0, 0.015 * math.sin(math.pi * t)))
        P.append(base + bv * sag * math.sin(math.pi * t) + lift +
                 Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), 0)) * 0.0005)
    P[1] = a + a_dir * L0
    P[n - 1] = b - b_dir * L0
    Q = [p.copy() for p in P]
    pinned = {0, 1, n - 1, n}
    g = Vector((0, 0, -9.81))
    dt = 1.0 / 240.0
    for st in range(steps):
        for i in range(n + 1):
            if i in pinned:
                continue
            v = (P[i] - Q[i]) * 0.985
            Q[i] = P[i].copy()
            P[i] = P[i] + v + g * dt * dt
        for _ in range(iters):
            for i in range(n):
                d = P[i + 1] - P[i]
                ln = d.length or 1e-9
                corr = d * (0.5 * (ln - L0) / ln)
                if i not in pinned:
                    P[i] += corr
                if i + 1 not in pinned:
                    P[i + 1] -= corr
            for i in range(n - 1):          # bending (i, i+2) soft constraint
                d = P[i + 2] - P[i]
                ln = d.length or 1e-9
                corr = d * (0.5 * bend * (ln - 2 * L0) / ln)
                if ln < 2 * L0:
                    if i not in pinned:
                        P[i] += corr
                    if i + 2 not in pinned:
                        P[i + 2] -= corr
            for i in range(n + 1):
                if i in pinned:
                    continue
                p = P[i]
                if p.z < floor_z + radius:
                    p.z = floor_z + radius
                for (x0, x1, y0, y1, zt) in boxes:
                    if x0 - radius < p.x < x1 + radius and y0 - radius < p.y < y1 + radius and p.z < zt + radius:
                        dz = zt + radius - p.z
                        dx = min(p.x - (x0 - radius), (x1 + radius) - p.x)
                        dy = min(p.y - (y0 - radius), (y1 + radius) - p.y)
                        if dz <= dx and dz <= dy:
                            p.z = zt + radius
                            # contact friction: damp horizontal motion
                            Q[i].x = p.x + (Q[i].x - p.x) * (1 - friction)
                            Q[i].y = p.y + (Q[i].y - p.y) * (1 - friction)
                            Q[i].z = p.z
                        elif dx < dy:
                            p.x = x0 - radius if p.x - x0 < x1 - p.x else x1 + radius
                        else:
                            p.y = y0 - radius if p.y - y0 < y1 - p.y else y1 + radius
    return P


def cable_object(points, radius=0.0019, name="cable", material="pl_braid_black", collection=None):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 4
    cu.use_fill_caps = True
    sp = cu.splines.new("NURBS")
    sp.points.add(len(points) - 1)
    for p, q in zip(sp.points, points):
        p.co = (q.x, q.y, q.z, 1.0)
    sp.use_endpoint_u = True
    sp.order_u = 4
    sp.resolution_u = 3
    cu.materials.append(mat(material))
    ob = bpy.data.objects.new(name, cu)
    (collection or bpy.context.collection).objects.link(ob)
    return ob


def usb_c_plug(location, direction, collection=None, name="cable.plug"):
    """Overmoulded USB-C plug (12 x 6.5 x 22 mm boot + 8.3 x 2.5 mm shell), pointing along `direction`."""
    mb = PMB()
    mb.rbox(0.019, 0.012, 0.0062, 0.003, (0.0, 0.0, 0.0), "plastic_black", seg=3)
    mb.box((0.007, 0.0083, 0.0025), (-0.012, 0.0, 0.0), "metal_chrome")
    mb.cyl(0.0024, 0.008, (0.013, 0, 0), "plastic_black", axis="X", segs=16, r2=0.0018)
    prev = A._TARGET
    A._TARGET = collection
    try:
        ob = mb.finish(name, None, bevel=0.0008, bseg=2)
    finally:
        A._TARGET = prev
    dv = Vector(direction).normalized()
    ob.rotation_euler = Vector((-1, 0, 0)).rotation_difference(dv).to_euler() if dv.dot(Vector((-1, 0, 0))) > -0.999 \
        else Euler((0, 0, math.pi))
    ob.location = location
    return ob


def charger_cable(laptop_root, grommet_xy, desk_z, desk_box, laptop_box, length=0.36, side_entry=(-1, 0),
                  collection=None, seed=2):
    """USB-C cable from the laptop's side port to the desk power grommet, simulated to lie naturally.
    grommet_xy: (x, y) of the point on the grommet lid edge the cable enters (world)."""
    mw = laptop_root.matrix_world
    port_local = Vector(laptop_root.get("port", (0.156, 0.065, 0.006)))
    port = mw @ port_local
    out_dir = (mw.to_3x3() @ Vector((1 if port_local.x > 0 else -1, 0, 0))).normalized()
    plug_len = 0.024
    plug_c = port + out_dir * (plug_len / 2 - 0.004)
    usb_c_plug(plug_c, out_dir, collection=collection)
    a = port + out_dir * (plug_len + 0.002)
    a.z = port.z
    gx, gy = grommet_xy
    b = Vector((gx, gy, desk_z + 0.0012))
    pts = rope_sim(a, out_dir, b, Vector((side_entry[0], side_entry[1], -0.6)), length,
                   boxes=[desk_box, laptop_box], seed=seed)
    pts.append(b + Vector((side_entry[0] * 0.004, side_entry[1] * 0.004, -0.03)))
    return cable_object(pts, name="cable.charger", collection=collection)


def settle_backpack(bp_root, colliders=(), frames=46, pressure=1.0, quality=8, floor_z=0.0, lift=0.012,
                    bending=0.3, mass=0.01, verbose=False, compression=0.5):
    """Drop the backpack body with Blender cloth (internal pressure keeps it part-full) onto the floor and
    against `colliders` (objects, e.g. the suitcase shell); attached parts follow via Surface Deform.
    Freezes the result to plain meshes. Returns the number of simulated frames."""
    scn = bpy.context.scene
    body = next((o for o in bp_root.children_recursive if o.get("cloth_body")), None)
    if body is None:
        return 0
    follow = [o for o in bp_root.children_recursive if o.get("cloth_follow")]
    tmp = []
    fl = bpy.data.meshes.new("pl_tmp_floor")
    s = 3.0
    fl.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    flo = bpy.data.objects.new("pl_tmp_floor", fl)
    scn.collection.objects.link(flo)
    loc = bp_root.matrix_world.translation
    flo.location = (loc.x, loc.y, floor_z)
    flo.modifiers.new("Collision", "COLLISION")
    flo.collision.thickness_outer = 0.004
    flo.collision.cloth_friction = 15.0
    tmp.append(flo)
    added = []
    for c in colliders:
        if c.collision is None or not any(m.type == "COLLISION" for m in c.modifiers):
            c.modifiers.new("Collision", "COLLISION")
            added.append(c)
        c.collision.thickness_outer = 0.004
        c.collision.cloth_friction = 10.0
    zs = [v.co.z for v in body.data.vertices]
    ztop = max(zs) - 0.14 * (max(zs) - min(zs))
    pole = [v.index for v in body.data.vertices if v.co.z > ztop]      # crumple-prone top pole
    if lift:
        bp_root.location.z += lift            # start just above the floor (no initial penetration)
        bpy.context.view_layer.update()
    # the body's subsurf goes after the cloth
    for m in list(body.modifiers):
        body.modifiers.remove(m)
    cl = body.modifiers.new("Cloth", "CLOTH")
    st = cl.settings
    st.quality = quality
    st.mass = mass
    st.tension_stiffness = 20.0
    st.compression_stiffness = compression        # low: the fabric buckles instead of standing as a tube
    st.shear_stiffness = 2.0
    st.bending_stiffness = bending
    st.use_pressure = True
    st.uniform_pressure_force = pressure
    st.air_damping = 2.0
    cl.collision_settings.use_self_collision = True
    cl.collision_settings.self_distance_min = 0.003
    cl.collision_settings.distance_min = 0.004
    cl.collision_settings.collision_quality = 4
    cl.point_cache.frame_start = 1
    cl.point_cache.frame_end = frames + 1
    sd = body.modifiers.new("Subsurf", "SUBSURF")
    sd.levels = 0
    sd.render_levels = 1
    # attach parts: strip their own stack first (bind must see the raw mesh), restore after the bake
    saved = {}
    for o in follow:
        cfg = []
        for m in list(o.modifiers):
            if m.type == "SUBSURF":
                cfg.append(("SUBSURF", dict(levels=m.levels, render_levels=m.render_levels)))
            elif m.type == "BEVEL":
                cfg.append(("BEVEL", dict(width=m.width, segments=m.segments, limit_method=m.limit_method,
                                          angle_limit=m.angle_limit, harden_normals=m.harden_normals,
                                          use_clamp_overlap=m.use_clamp_overlap)))
            o.modifiers.remove(m)
        saved[o.name] = cfg
        m = o.modifiers.new("SurfaceDeform", "SURFACE_DEFORM")
        tid = o.get("cloth_target_id")
        m.target = next((t for t in follow if t.get("cloth_id") == tid), body) if tid else body
        m.falloff = 4.0
        bpy.context.view_layer.update()
        with bpy.context.temp_override(object=o, active_object=o):
            bpy.ops.object.surfacedeform_bind(modifier=m.name)
        if not m.is_bound:
            print("[props_life] surface deform bind failed for", o.name)
    f0 = scn.frame_current
    for f in range(1, frames + 2):
        scn.frame_set(f)
        if verbose and f % 5 == 0:
            ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
            zs = [(ev.matrix_world @ v.co).z for v in ev.data.vertices]
            print(f"[settle] frame {f}: z {min(zs):.3f}..{max(zs):.3f}")
    dg = bpy.context.evaluated_depsgraph_get()
    baked = [(o, bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg))
             for o in [body] + follow]
    for o, me in baked:
        # nothing below the floor (attached parts are not colliders themselves)
        mw = o.matrix_world
        mi = mw.inverted()
        for v in me.vertices:
            wv = mw @ v.co
            if wv.z < floor_z + lift + 0.0015:
                wv.z = floor_z + lift + 0.0015
                v.co = mi @ wv
        o.modifiers.clear()
        old = o.data
        o.data = me
        if old.users == 0:
            bpy.data.meshes.remove(old)
    # relax the spiky folds the cloth leaves around the top pole (the real bag has a sewn top panel)
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bm.verts.ensure_lookup_table()
    vs = [bm.verts[i] for i in pole if i < len(bm.verts)]
    for _ in range(8):
        bmesh.ops.smooth_vert(bm, verts=vs, factor=0.6, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.to_mesh(body.data)
    bm.free()
    sd = body.modifiers.new("Subsurf", "SUBSURF")
    sd.levels = 0
    sd.render_levels = 1
    for o in follow:
        for typ, cfg in saved.get(o.name, []):
            m = o.modifiers.new(typ.title(), typ)
            for k, v in cfg.items():
                setattr(m, k, v)
    if lift:
        bp_root.location.z -= lift
    for o in tmp:
        bpy.data.objects.remove(o)
    for c in added:
        for m in [m for m in c.modifiers if m.type == "COLLISION"]:
            c.modifiers.remove(m)
    scn.frame_set(f0)
    return frames


# ======================================================================================================
# install + room dressing
# ======================================================================================================
NEW = {
    "laptop_open": (laptop_open, "tabletop",
                    "14-inch class laptop v2: unibody, keycaps, trackpad, grilles, document UI on black glass"),
    "water_glass": (water_glass, "tabletop", "Tumbler v2: thick base, water with meniscus and wall bubbles"),
    "bowl_spoon": (bowl_spoon, "tabletop", "White glazed bowl with a brushed-steel teaspoon"),
    "table_tent_sign": (table_tent_sign, "tabletop",
                        "Wi-Fi sign v2: black wood U base, acrylic sheets, peach card with the real text layout"),
    "outlet_plate": (outlet_plate, "wall", "Duplex receptacle v2 with recessed slots and slotted screw"),
    "data_plate": (data_plate, "wall", "Data plate v2: two blue keystone jacks with contacts, label, screws"),
    "thermostat": (thermostat, "wall", "Thermostat v2: LCD with digits, buttons, vents"),
    "rolling_suitcase": (rolling_suitcase, "floor",
                         "Carry-on spinner v2: grooved polycarbonate shell, real zipper, spinner wheels"),
    "backpack": (backpack, "floor", "Backpack v2: woven nylon, surface zippers, webbing; cloth-settle ready"),
}


def install():
    """Make assets.build(...) return the v2 props (drops cached v1 prototypes)."""
    for name, (fn, mount, info) in NEW.items():
        A.BUILDERS[name] = fn
        A.MOUNT[name] = mount
        A.INFO[name] = (info, A.INFO.get(name, ("", ["prop"]))[1])
        for k in [k for k in A._CACHE if k[0] == name]:
            del A._CACHE[k]
        if name not in A.NAMES:
            A.NAMES.append(name)


def apply_wear(chairs_xy=(), lvp_spots=(), strength=1.0, desk_front_y=-0.33):
    """Room-wide subtle realism on the shared library materials (in place):
    dust on dark surfaces, smudges on glossy ones, scuffs on the black rubber base, chair wear on floors,
    elbow polish on the desks."""
    g = lambda n: bpy.data.materials.get(n)
    add_dust(g("metal_black"), amount=0.10 * strength)            # shelves, storefront frames
    add_dust(g("plastic_black"), amount=0.08 * strength)
    add_smudges(g("metal_chrome"), strength=0.5 * strength, density=0.35, haze=0.015)
    add_smudges(g("leather_black"), strength=0.4 * strength, density=0.3, haze=0.02)
    add_smudges(g("quartz_white"), strength=0.5 * strength, density=0.3, haze=0.02, scale=12.0)
    add_scuffs(g("carpet_edge_black"), z_max=0.10, strength=strength)
    spots = [(x, y, 0.42) for (x, y) in chairs_xy]
    add_floor_wear(g("carpet_grey"), spots, mode="carpet", strength=strength)
    add_floor_wear(g("lvp_floor_oak"), list(lvp_spots), mode="lvp", strength=strength)
    add_desk_polish(g("wood_desk_walnut"), front_y=desk_front_y, strength=strength)


def dress_room(desk_x, desk_cy, desk_d=0.66, desk_w=1.55, desk_h=0.74, chairs_xy=(), suitcase=(2.30, 4.98, 0.25),
               collection=None, wear=True, cable=True, settle=True, lvp_spots=((5.3, 5.6), (5.0, 4.3))):
    """Place the Q10 props like the photos (IMG_4964/4965/4970) and add cable + wear.
    desk_x: desk centres; desk_cy: desk centre y (desks back onto +Y wall). Returns dict of created roots."""
    coll = collection or bpy.context.collection
    out = {}
    gy = desk_cy + 0.05                                       # grommet centre (assets.desk_workstation default)
    # desk 1 (left): laptop left of the grommet, water glass to its left (IMG_4965 crop)
    lx = desk_x[0] - 0.30
    ly = desk_cy - 0.07
    lap = A.build("laptop_open", collection=coll, location=(lx, ly, desk_h), rotation_z=0.04)
    out["laptop"] = lap
    out["glass"] = A.build("water_glass", collection=coll, location=(lx - 0.215, ly - 0.07, desk_h))
    out["bowl"] = A.build("bowl_spoon", collection=coll, location=(desk_x[1] + 0.24, desk_cy - 0.12, desk_h),
                          rotation_z=0.4)
    out["sign"] = A.build("table_tent_sign", collection=coll, location=(desk_x[1] + 0.45, desk_cy + desk_d / 2 - 0.07,
                                                                         desk_h), rotation_z=0.03)
    sx, sy, srz = suitcase
    case = A.build("rolling_suitcase", collection=coll, location=(sx, sy, 0.0), rotation_z=srz)
    out["suitcase"] = case
    # backpack slumped against the suitcase's left side, as in IMG_4964
    ca, sa = math.cos(srz), math.sin(srz)
    bx, by = sx - 0.36 * ca + 0.10 * sa, sy - 0.36 * sa - 0.10 * ca      # left of the case, a bit forward
    bp = A.build("backpack", collection=coll, cache=False, location=(bx, by, 0.0),
                 rotation_z=srz + 0.35, lean_deg=4.0, lean_side_deg=20.0)
    out["backpack"] = bp
    bpy.context.view_layer.update()
    if settle:
        shell = next(o for o in case.children_recursive if o.name.startswith("case.shell"))
        try:
            out["settle_frames"] = settle_backpack(bp, colliders=[shell])
        except Exception as e:                                 # keep the room buildable if cloth fails
            print("[props_life] backpack settle failed:", e)
    if cable:
        bpy.context.view_layer.update()
        hw, hd = desk_w / 2, desk_d / 2
        dx = desk_x[0]
        desk_box = (dx - hw, dx + hw, desk_cy - hd, desk_cy + hd, desk_h)
        c = math.cos(0.04)
        lap_box = (lx - 0.16, lx + 0.16, ly - 0.115, ly + 0.115, desk_h + 0.012)
        out["cable"] = charger_cable(lap, (dx + 0.05, gy + 0.0425 - 0.005), desk_h, desk_box, lap_box,
                                     length=0.36, side_entry=(0.3, 1.0), collection=coll)
    if wear:
        apply_wear(chairs_xy=chairs_xy, lvp_spots=[(x, y, 0.6) for x, y in lvp_spots])
    return out
