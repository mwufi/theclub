"""M19 mural texture: an ORIGINAL contour-line landscape (pines, peaks, one bird) on a parchment ground.

Pure numpy (no PIL / scipy), so it runs both in system python and inside Blender's python.

How the picture is made
  1. A grey-scale TONE painting T(u, v) (0 = dark, 1 = paper) is composed from procedural layers, back to front:
     sky -> distant ridge -> peaks (gullies radiate from each apex, lit left face, shaded right face) ->
     pines (tapered trunk + branch strokes, flat foliage pads with sky holes, conical tiers).
  2. A fine, domain-warped squiggle noise is added, stronger in the dark areas.
  3. The result is drawn the way the real wall's artwork reads: as ISO-CONTOUR LINES of that field
     (constant pixel width, anti-aliased by the field's gradient) in green/teal ink, over posterised fills
     (sage, olive, salmon, peach, parchment) - a "topographic tracing" of a painting.
  4. Paper mottle, the lone bird (a solid silhouette), and an ink mask for the shader.

Frame: the texture covers the mural rectangle, u = 0..length (m) left to right as you face the wall,
v = 0..height (m) bottom to top. Row 0 of the arrays is the TOP edge.
"""
import math
import struct
import zlib

import numpy as np

# ---------------------------------------------------------------------------------------------------------
# palette (sRGB 0..255)
PAPER = (241, 226, 196)
FILLS = [  # by tone band, dark -> light; each band has a green and a warm option
    ((70, 92, 76), (84, 96, 74)),
    ((104, 118, 92), (138, 112, 84)),
    ((146, 148, 112), (190, 132, 98)),
    ((176, 170, 130), (212, 156, 118)),
    ((206, 190, 146), (224, 176, 134)),
    ((228, 206, 162), (232, 194, 150)),
    ((238, 220, 184), (238, 214, 176)),
    (PAPER, PAPER),
]
INK_DARK = (34, 64, 54)       # deep teal green
INK_LIGHT = (96, 112, 82)     # olive, for lines in the light areas
INK_WARM = (122, 80, 54)      # umber, a few lines in the warm mid tones
BIRD = (40, 60, 56)

# default composition (metres on the default 15.4 x 2.25 m mural; scaled to other sizes)
LAYOUT = dict(
    ridge=dict(base=0.95, amp=0.22),
    peaks=[  # centre u, apex v, half width left, right
        (4.3, 2.02, 1.9, 2.1),
        (10.7, 2.12, 1.6, 1.8),
        (12.55, 1.72, 1.1, 1.5),
        (0.6, 1.45, 1.4, 1.2),
    ],
    pines=[  # kind, base u, top v, spread (m), lean (m)
        ("conical", 0.9, 2.05, 1.0, 0.05),
        ("conical", 1.85, 1.75, 0.8, -0.04),
        ("umbrella", 7.3, 2.15, 5.2, 0.35),
        ("conical", 11.65, 1.62, 0.9, 0.0),
        ("umbrella", 14.35, 2.3, 2.6, -0.2),
    ],
    bird=(12.95, 1.98, 0.36, -14.0),  # u, v, wingspan, roll (deg)
)


# ---------------------------------------------------------------------------------------------------------
# noise
def _cr_weights(t):
    t2, t3 = t * t, t * t * t
    return (-0.5 * t3 + t2 - 0.5 * t, 1.5 * t3 - 2.5 * t2 + 1.0, -1.5 * t3 + 2.0 * t2 + 0.5 * t, 0.5 * t3 - 0.5 * t2)


def vnoise(H, W, cell_y, cell_x, rng, dtype=np.float32):
    """Smooth value noise in [-1, 1] approx, Catmull-Rom interpolated, cell sizes in px (may be anisotropic)."""
    gh = int(H / cell_y) + 6
    gw = int(W / cell_x) + 6
    g = rng.uniform(-1, 1, (gh, gw)).astype(dtype)
    ox, oy = rng.uniform(0, 1, 2)
    x = np.arange(W, dtype=np.float64) / cell_x + ox
    xi = np.floor(x).astype(np.int64)
    w = _cr_weights((x - xi).astype(dtype))
    tmp = sum(g[:, xi + k] * w[k][None, :] for k in range(4))
    y = np.arange(H, dtype=np.float64) / cell_y + oy
    yi = np.floor(y).astype(np.int64)
    w = _cr_weights((y - yi).astype(dtype))
    return sum(tmp[yi + k, :] * w[k][:, None] for k in range(4))


def fbm(H, W, cell, rng, octaves=4, gain=0.5, lac=2.0, aniso=1.0):
    out = np.zeros((H, W), np.float32)
    a, c, tot = 1.0, float(cell), 0.0
    for _ in range(octaves):
        if c < 1.5:
            break
        out += a * vnoise(H, W, max(c * aniso, 1.0), c, rng)
        tot += a
        a *= gain
        c /= lac
    return out / max(tot, 1e-6)


def noise1d(n, cell, rng, octaves=4):
    return fbm(1, n, cell, rng, octaves)[0]


def warp_sample(f, dy, dx):
    """Bilinear gather of f at (row + dy, col + dx), clamped."""
    H, W = f.shape
    yy = np.arange(H, dtype=np.float32)[:, None] + dy
    xx = np.arange(W, dtype=np.float32)[None, :] + dx
    np.clip(yy, 0, H - 1.001, out=yy)
    np.clip(xx, 0, W - 1.001, out=xx)
    y0 = yy.astype(np.int32)
    x0 = xx.astype(np.int32)
    ty = yy - y0
    tx = xx - x0
    a = f[y0, x0] * (1 - tx) + f[y0, x0 + 1] * tx
    b = f[y0 + 1, x0] * (1 - tx) + f[y0 + 1, x0 + 1] * tx
    return a * (1 - ty) + b * ty


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------------------------------------------------
class Canvas:
    """Tone canvas in metres. s = metres per pixel."""

    def __init__(self, length, height, s, rng):
        self.L, self.Hm, self.s, self.rng = length, height, s, rng
        self.W = int(round(length / s))
        self.H = int(round(height / s))
        self.T = np.ones((self.H, self.W), np.float32)
        self.dark = np.zeros((self.H, self.W), np.float32)   # 0..1 "this is foliage/bark" (more squiggle)
        self.warm = np.zeros((self.H, self.W), np.float32)   # 0..1 bias of the fills toward salmon/ochre
        self.wob = fbm(self.H, self.W, 0.05 / s, rng, 3)          # edge wobble for strokes (hand-drawn edges)

    def px(self, u, v):
        return u / self.s, (self.Hm - v) / self.s

    def box(self, u0, u1, v0, v1, pad=0.0):
        j0 = max(int((u0 - pad) / self.s), 0)
        j1 = min(int(math.ceil((u1 + pad) / self.s)), self.W)
        i0 = max(int((self.Hm - v1 - pad) / self.s), 0)
        i1 = min(int(math.ceil((self.Hm - v0 + pad) / self.s)), self.H)
        if j1 <= j0 or i1 <= i0:
            return None
        u = ((np.arange(j0, j1) + 0.5) * self.s).astype(np.float32)[None, :]
        v = (self.Hm - (np.arange(i0, i1) + 0.5) * self.s).astype(np.float32)[:, None]
        return (slice(i0, i1), slice(j0, j1)), u, v

    def comp(self, sl, alpha, tone, dark=None, warm=None):
        T = self.T[sl]
        T += (tone - T) * alpha
        if warm is not None:
            Wm = self.warm[sl]
            Wm += (warm - Wm) * alpha
        if dark is not None:
            D = self.dark[sl]
            D += (dark - D) * alpha


# ---------------------------------------------------------------------------------------------------------
# layers
def paint_sky(cv):
    rng = cv.rng
    cell = 1.6 / cv.s
    n = fbm(cv.H, cv.W, cell, rng, octaves=5)
    v = (cv.Hm - (np.arange(cv.H) + 0.5) * cv.s)[:, None] / cv.Hm
    cv.T[:] = 0.975 + 0.025 * n - 0.02 * (1 - v)
    # a few wisps (they give the sparse contour lines seen in the real sky)
    w = fbm(cv.H, cv.W, 0.9 / cv.s, rng, octaves=4, aniso=0.35)
    cv.T -= 0.075 * smoothstep(0.3, 0.65, w)


def paint_ridge(cv, base, amp):
    rng = cv.rng
    sl, u, v = cv.box(0, cv.L, 0, base + amp * 1.6)
    n = noise1d(cv.W, 2.6 / cv.s, rng, 5)[sl[1]][None, :]
    top = base + amp * n
    a = smoothstep(0.004, -0.004, v - top)
    tex = fbm(a.shape[0], a.shape[1], 0.25 / cv.s, rng, 4, aniso=0.5)
    tone = 0.80 + 0.06 * tex - 0.10 * smoothstep(-0.02, -0.3, v - top) + 0.08 * smoothstep(-0.3, -0.8, v - top)
    cv.comp(sl, a, tone, 0.1, 0.45)
    cv.ridge_top = (sl, top)


def paint_treeline(cv, rng, density=26.0):
    """A band of small rounded conifers along the ridge foot (the visible band just above the banquette)."""
    sl0, top = cv.ridge_top
    topf = top[0]
    j0 = sl0[1].start
    n = int(cv.L * density)
    us = np.sort(rng.uniform(0, cv.L, n))
    layer = _new_layer(cv)
    # continuous forest band under the crowns, ragged lower edge
    sl, u, v = cv.box(0, cv.L, 0, float(topf.max()) + 0.01)
    tb = topf[sl[1].start - j0: sl[1].stop - j0][None, :]
    Hh, Ww = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
    edge = tb - 0.22 - 0.10 * noise1d(Ww, 0.6 / cv.s, rng, 4)[None, :]
    a = smoothstep(0.004, -0.004, v - (tb - 0.06)) * smoothstep(-0.004, 0.004, v - edge - 0.03 * cv.wob[sl])
    tex = fbm(Hh, Ww, 0.05 / cv.s, rng, 3)
    _layer_put(layer, sl, a, np.clip(0.46 + 0.14 * tex + 0.25 * smoothstep(tb - 0.1, edge, v), 0.2, 0.8), 0.8, 0.15)
    for u0 in us:
        j = min(int(u0 / cv.s) - j0, len(topf) - 1)
        vb = topf[j] - rng.uniform(0.04, 0.16)
        h = rng.uniform(0.10, 0.26) * (1.3 if rng.random() < 0.15 else 1.0)
        w = h * rng.uniform(0.28, 0.45)
        bx = cv.box(u0 - w, u0 + w, vb - 0.05, vb + h + 0.02)
        if bx is None:
            continue
        sl, u, v = bx
        y = (v - vb) / h
        half = w * np.clip(1 - y, 0, None) ** 0.9 * (0.8 + 0.2 * np.sin(y * 31 + u0))
        Hh, Ww = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        tuft = fbm(Hh, Ww, 0.03 / cv.s, rng, 2)
        a = smoothstep(0.01, -0.01, np.abs(u - u0) - half - 0.02 * tuft) * (y > -0.1) * (y < 1)
        side = (u - u0) / np.maximum(half, 1e-3)
        tone = 0.36 + 0.12 * smoothstep(0.4, -0.4, side) + 0.12 * tuft + 0.1 * y
        _layer_put(layer, sl, a, np.clip(tone, 0.1, 0.8), 0.8, 0.1)
    _flush(cv, layer)


def paint_peak(cv, cu, apex, hl, hr):
    rng = cv.rng
    base = -0.2
    sl, u, v = cv.box(cu - hl * 1.3, cu + hr * 1.3, base, apex + 0.1)
    du = u - cu
    hw = np.where(du < 0, hl, hr)
    k = np.abs(du) / hw
    # concave flanks that flare out towards the foot, a shoulder on one side, a craggy, slightly blunt summit
    prof = apex - (apex - base) * (k ** 0.85)
    sh_side = 1.0 if (int(cu * 7) % 2) else -1.0
    sh = np.exp(-((du * sh_side / hw - 0.42) / 0.16) ** 2) * 0.16 * (apex - base)
    prof = prof + sh - 0.04 * np.exp(-(du / 0.12) ** 2)
    nn = sl[1].stop - sl[1].start
    n = noise1d(nn, 1.1 / cv.s, rng, 6)[None, :]
    crag = noise1d(nn, 0.09 / cv.s, rng, 3)[None, :]
    top = prof + 0.14 * n * np.clip(k * 2.5, 0, 1) + 0.026 * crag
    a = smoothstep(0.003, -0.003, v - top)
    # radial gullies from the apex
    depth = np.maximum(apex + 0.25 - v, 0.05)
    theta = du / depth                                  # constant along lines radiating from the apex
    Hh, Ww = a.shape
    rng2 = np.random.default_rng(rng.integers(1 << 30))
    g = np.zeros_like(a)
    for f, amp in ((14.0, 1.0), (33.0, 0.6), (80.0, 0.3)):
        ph = rng2.uniform(0, 100)
        lut = noise1d(4096, 4096 / (f * 2.4), rng2, 2)
        idx = np.clip(((theta * 0.5 + 1.2) / 2.4 * 4096 + ph), 0, 4095).astype(np.int32)
        g += amp * lut[idx]
    g /= 1.75
    bl = fbm(Hh, Ww, 0.35 / cv.s, rng, 4)
    # ridge line wanders down from the apex: lit left face, shaded right face
    ridge = 0.12 * np.sin((apex - v) * 2.1 + cu) * (apex - v)
    lit = smoothstep(0.06, -0.06, du - ridge)
    tone = 0.56 + 0.22 * lit + 0.24 * g + 0.05 * bl
    # snow / bright scree near the summit, dark forest at the foot
    tone += 0.12 * smoothstep(0.35, 0.0, apex - v) * smoothstep(0.1, 0.5, g + 0.3 * bl)
    tone -= 0.20 * smoothstep(1.3, 0.3, v) * smoothstep(-0.2, 0.4, fbm(Hh, Ww, 0.12 / cv.s, rng, 3) + 0.2)
    cv.comp(sl, a, np.clip(tone, 0.2, 0.97), 0.45, 0.35 + 0.35 * lit)


def _stroke(cv, pts, radii, tone_fn, layer, dark=0.55, warm=0.85):
    """Tapered stroke through pts (metres) with radii per point; composites into a tree layer dict."""
    pts = np.asarray(pts, np.float32)
    radii = np.asarray(radii, np.float32)
    for k in range(len(pts) - 1):
        p0, p1 = pts[k], pts[k + 1]
        r0, r1 = radii[k], radii[k + 1]
        rm = max(r0, r1)
        bx = cv.box(min(p0[0], p1[0]), max(p0[0], p1[0]), min(p0[1], p1[1]), max(p0[1], p1[1]), pad=rm + 2 * cv.s)
        if bx is None:
            continue
        sl, u, v = bx
        d = p1 - p0
        ll = float(d @ d) + 1e-12
        t = np.clip(((u - p0[0]) * d[0] + (v - p0[1]) * d[1]) / ll, 0, 1)
        qx = p0[0] + t * d[0] - u
        qy = p0[1] + t * d[1] - v
        dist = np.sqrt(qx * qx + qy * qy)
        r = r0 + (r1 - r0) * t
        dist = dist - (0.35 * r + 0.004) * cv.wob[sl]
        a = np.clip((r - dist) / cv.s + 0.5, 0, 1)
        # across-stroke coordinate (-1..1) for cylinder shading
        side = (qx * (-d[1]) + qy * d[0]) / math.sqrt(ll) / np.maximum(r, 1e-6)
        tone = tone_fn(u, v, side)
        _layer_put(layer, sl, a, tone, dark, warm)


def _layer_put(layer, sl, a, tone, dark, warm=0.15):
    A = layer["a"][sl]
    upd = a > A
    T = layer["t"][sl]
    T[upd] = (tone * np.ones_like(a))[upd]
    A[upd] = a[upd]
    D = layer["d"][sl]
    D[upd] = dark
    layer["w"][sl][upd] = warm


def _bezier(p0, p1, p2, n):
    t = np.linspace(0, 1, n)[:, None]
    return (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t * t * p2


def _pad(cv, layer, cu, cv_, rx, ry, rng, droop=0.0):
    """A flat foliage pad: lumpy ellipse, lit top, dark underside, holes of sky, needle-tuft texture."""
    bx = cv.box(cu - rx * 1.3, cu + rx * 1.3, cv_ - ry * 1.6 - droop, cv_ + ry * 1.5, pad=0.02)
    if bx is None:
        return
    sl, u, v = bx
    Hh, Ww = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
    x = (u - cu) / rx
    y = (v - cv_ + droop * x * x) / ry
    lump = fbm(Hh, Ww, max(min(rx, ry) * 0.9 / cv.s, 2), rng, 4)
    tuft = fbm(Hh, Ww, 0.035 / cv.s, rng, 3)
    sdf = np.sqrt(x * x + y * y * (1.0 + 0.6 * (y < 0))) - 1.0 + 0.35 * lump + 0.12 * tuft
    a = smoothstep(0.03, -0.03, sdf)
    holes = smoothstep(0.45, 0.62, fbm(Hh, Ww, 0.09 / cv.s, rng, 3) + 0.25 * (sdf + 0.6))
    a *= 1 - holes
    shade = np.clip(0.5 + 0.5 * y, 0, 1)                    # 0 underside .. 1 top
    tone = 0.20 + 0.34 * shade + 0.16 * tuft + 0.10 * lump
    _layer_put(layer, sl, a, np.clip(tone, 0.08, 0.85), 1.0, 0.12)


def _new_layer(cv):
    return dict(a=np.zeros((cv.H, cv.W), np.float32), t=np.ones((cv.H, cv.W), np.float32),
                d=np.zeros((cv.H, cv.W), np.float32), w=np.zeros((cv.H, cv.W), np.float32))


def _flush(cv, layer):
    a = layer["a"]
    cv.T += (layer["t"] - cv.T) * a
    cv.dark += (layer["d"] - cv.dark) * a
    cv.warm += (layer["w"] - cv.warm) * a


def _bark(cv, rng):
    plates = fbm(cv.H, cv.W, 0.06 / cv.s, rng, 3, aniso=3.0)

    def tone(u, v, side):
        i = np.clip(((cv.Hm - v) / cv.s).astype(np.int32), 0, cv.H - 1)
        j = np.clip((u / cv.s).astype(np.int32), 0, cv.W - 1)
        p = plates[i, j]
        return np.clip(0.50 + 0.16 * p - 0.18 * np.clip(side, -1, 1) - 0.12 * np.abs(side) ** 3, 0.15, 0.8)
    return tone


def paint_umbrella_pine(cv, bu, top, spread, lean, rng):
    """Old windswept pine: stout leaning trunk, forking limbs, a broad flat-topped crown of foliage pads."""
    layer = _new_layer(cv)
    bark = _bark(cv, rng)
    base = -0.15
    h = top - base
    n = 28
    t = np.linspace(0, 1, n)
    tu = bu + lean * t ** 1.4 + 0.05 * np.sin(t * 4.0 + rng.uniform(0, 6)) * h / 2
    tv = base + t * h * 0.84
    tr = 0.065 * h * (1 - 0.7 * t) + 0.05 * np.clip(1 - t / 0.07, 0, 1)
    _stroke(cv, np.c_[tu, tv], tr, bark, layer)
    limb_tone = lambda u, v, s_: np.clip(0.42 + 0.06 * np.sin(u * 37) - 0.16 * np.clip(s_, -1, 1), 0.15, 0.7)
    pads = []

    def limb(p0, ang, length, r0, depth):
        bend = rng.uniform(-0.25, 0.25)
        d = np.array([math.cos(ang), math.sin(ang)])
        nrm = np.array([-d[1], d[0]])
        p2 = p0 + d * length + nrm * bend * length * 0.3 - np.array([0, 0.04 * length])
        p1 = p0 + d * length * 0.5 + nrm * bend * length * 0.4
        pts = _bezier(p0, p1, p2, 12)
        _stroke(cv, pts, np.linspace(r0, r0 * 0.45, len(pts)), limb_tone, layer)
        if depth < 2:
            for _ in range(rng.integers(2, 4)):
                q = pts[int(rng.uniform(0.45, 0.9) * (len(pts) - 1))]
                a2 = ang + rng.uniform(-0.55, 0.55) + (0.25 if math.cos(ang) > 0 else -0.25) * 0
                limb(q, a2 + rng.uniform(-0.2, 0.35) * np.sign(math.cos(ang) + 1e-9), length * rng.uniform(0.35, 0.6),
                     r0 * 0.55, depth + 1)
        npads = 2 if depth == 2 else 1
        for _ in range(npads):
            pads.append((p2[0] + rng.uniform(-0.08, 0.08), p2[1] + rng.uniform(0.0, 0.07),
                         rng.uniform(0.16, 0.34) * (1.25 - 0.25 * depth), rng.uniform(0.08, 0.14)))

    nl = 8
    for k in range(nl):
        f = 0.40 + 0.56 * k / (nl - 1) + rng.uniform(-0.03, 0.03)
        i0 = int(f * (n - 1))
        side = -1 if k % 2 == 0 else 1
        if rng.random() < 0.3:
            side = -side
        reach = spread * 0.5 * (1.0 - 0.55 * (f - 0.40) / 0.56) * rng.uniform(0.7, 1.0)
        ang = math.pi / 2 - side * rng.uniform(1.05, 1.5)
        limb(np.array([tu[i0], tv[i0]]), ang, reach * 0.75, tr[i0] * 0.42, 0)
    # flat-topped crown mass over the top of the trunk
    for _ in range(5):
        pads.append((tu[-1] + rng.uniform(-0.3, 0.3) * spread / 2, tv[-1] + rng.uniform(0.0, 0.12),
                     rng.uniform(0.25, 0.4) * spread / 4, rng.uniform(0.1, 0.16)))
    for (pu, pv, rx, ry) in pads:
        _pad(cv, layer, pu, pv, max(rx, 0.12), ry, rng, droop=0.03)
    _flush(cv, layer)


def paint_conical_pine(cv, bu, top, spread, lean, rng):
    layer = _new_layer(cv)
    bark = _bark(cv, rng)
    base = -0.15
    h = top - base
    _stroke(cv, [(bu, base), (bu + lean * 0.5, base + 0.5 * h), (bu + lean, top)], [0.035, 0.022, 0.006], bark, layer)
    tiers = int(10 + 5 * rng.random())
    limb_tone = lambda u, v, s_: np.clip(0.38 - 0.12 * np.clip(s_, -1, 1), 0.15, 0.7)
    for k in range(tiers):
        f = 0.25 + 0.75 * k / (tiers - 1) + rng.uniform(-0.02, 0.02)
        w = (spread * 0.5 * max(1.0 - f, 0.0) ** 0.8 + 0.04) * rng.uniform(0.7, 1.25)
        cu = bu + lean * f
        cv_ = base + f * h
        for sgn in (-1, 1):
            if rng.random() < 0.15:
                continue                                  # a missing limb here and there
            ww = w * rng.uniform(0.6, 1.1)
            tip = (cu + sgn * ww, cv_ - rng.uniform(0.02, 0.09))
            _stroke(cv, [(cu, cv_), (cu + sgn * ww * 0.5, cv_ + 0.01), tip], [0.01, 0.007, 0.003], limb_tone, layer)
            for m in range(rng.integers(1, 3)):
                q = rng.uniform(0.35, 0.9)
                _pad(cv, layer, cu + sgn * ww * q, cv_ - 0.02 * q + rng.uniform(-0.02, 0.03),
                     ww * rng.uniform(0.3, 0.5), rng.uniform(0.05, 0.09), rng, droop=0.05)
    _pad(cv, layer, bu + lean, top - 0.06, 0.09, 0.1, rng)
    _flush(cv, layer)


# ---------------------------------------------------------------------------------------------------------
# bird: an original soaring silhouette (polygon, metres, centred, wingspan 1)
def _bird_poly():
    pts = []
    # right wing leading edge (bent at the wrist), tip, trailing edge
    for t in np.linspace(0, 1, 18):
        pts.append((0.05 + 0.45 * t, 0.02 + 0.10 * math.sin(t * math.pi * 0.85) - 0.05 * t * t))
    pts += [(0.5, -0.02), (0.44, -0.035), (0.47, -0.05), (0.40, -0.05), (0.42, -0.07), (0.33, -0.06)]
    for t in np.linspace(1, 0, 14):
        pts.append((0.05 + 0.28 * t, -0.02 + 0.05 * math.sin(t * math.pi) - 0.03 * t))
    # tail (slightly forked)
    pts += [(0.04, -0.06), (0.06, -0.15), (0.0, -0.12), (-0.06, -0.15), (-0.04, -0.06)]
    # left wing (a touch higher: banking)
    for t in np.linspace(0, 1, 14):
        pts.append((-0.05 - 0.28 * t, -0.02 + 0.06 * math.sin(t * math.pi) + 0.01 * t))
    pts += [(-0.36, -0.03), (-0.43, -0.04), (-0.41, -0.02), (-0.49, -0.015), (-0.46, 0.0), (-0.52, 0.02)]
    for t in np.linspace(1, 0, 18):
        pts.append((-0.05 - 0.47 * t, 0.03 + 0.12 * math.sin(t * math.pi * 0.85) - 0.03 * t * t))
    # head
    pts += [(-0.03, 0.05), (-0.015, 0.085), (0.015, 0.085), (0.03, 0.05)]
    return np.array(pts, np.float32)


def _poly_mask(px, py, poly):
    """Even-odd point in polygon on grids px (1,W), py (H,1); 4x supersampled by the caller."""
    inside = np.zeros(np.broadcast(px, py).shape, bool)
    n = len(poly)
    for k in range(n):
        x0, y0 = poly[k]
        x1, y1 = poly[(k + 1) % n]
        if y0 == y1:
            continue
        cond = (py > min(y0, y1)) & (py <= max(y0, y1))
        xint = x0 + (py - y0) * (x1 - x0) / (y1 - y0)
        inside ^= cond & (px < xint)
    return inside


def bird_alpha(cv, bu, bv, span, roll_deg):
    poly = _bird_poly() * span
    c, s_ = math.cos(math.radians(roll_deg)), math.sin(math.radians(roll_deg))
    poly = poly @ np.array([[c, s_], [-s_, c]], np.float32)
    poly += np.array([bu, bv], np.float32)
    bx = cv.box(poly[:, 0].min(), poly[:, 0].max(), poly[:, 1].min(), poly[:, 1].max(), pad=0.01)
    sl, u, v = bx
    acc = np.zeros((v.shape[0], u.shape[1]), np.float32)
    for oy in (-0.375, -0.125, 0.125, 0.375):
        for ox in (-0.375, -0.125, 0.125, 0.375):
            acc += _poly_mask(u + ox * cv.s, v + oy * cv.s, poly)
    return sl, acc / 16.0


# ---------------------------------------------------------------------------------------------------------
def generate(length=15.4, height=2.25, px_mm=1.25, seed=19, layout=None, levels=7, line_mult=3, line_px=None, fill_lift=0.6):
    """Returns dict(color=uint8 HxWx3 sRGB, ink=uint8 HxW (255 = ink), tone=float32, meta=...)."""
    rng = np.random.default_rng(seed)
    s = px_mm / 1000.0
    lay = layout or LAYOUT
    su = length / 15.4
    sv = height / 2.25
    cv = Canvas(length, height, s, rng)
    paint_sky(cv)
    paint_ridge(cv, lay["ridge"]["base"] * sv, lay["ridge"]["amp"] * sv)
    paint_treeline(cv, rng)
    for (cu, ap, hl, hr) in sorted(lay["peaks"], key=lambda p: p[1]):
        paint_peak(cv, cu * su, ap * sv, hl * su, hr * su)
    for (kind, bu, top, spread, lean) in lay["pines"]:
        r2 = np.random.default_rng(rng.integers(1 << 30))
        if kind == "umbrella":
            paint_umbrella_pine(cv, bu * su, top * sv, spread * su, lean * su, r2)
        else:
            paint_conical_pine(cv, bu * su, top * sv, spread * su, lean * su, r2)
    T = cv.T
    H, W = T.shape

    # ---- squiggle detail: domain-warped fine noise, stronger in the dark (foliage, bark) areas
    cell = 0.024 / s
    det = fbm(H, W, cell, rng, octaves=3, gain=0.55)
    wy = fbm(H, W, 0.07 / s, rng, 2) * (0.022 / s)
    wx = fbm(H, W, 0.07 / s, rng, 2) * (0.022 / s)
    det = warp_sample(det, wy, wx)
    del wy, wx
    amp = 0.018 + 0.04 * smoothstep(0.95, 0.84, T) + 0.18 * np.clip(1 - T, 0, 1) + 0.06 * cv.dark
    Td = T + amp * det
    del det
    # a finer scribble octave only in the dark masses (foliage, bark): dense line work like the reference
    det2 = fbm(H, W, 0.012 / s, rng, octaves=2)
    wy = fbm(H, W, 0.03 / s, rng, 2) * (0.008 / s)
    det2 = warp_sample(det2, wy, wy.T[:H, :W] if False else wy[::-1])
    Td += 0.07 * cv.dark * np.clip(1.2 - T, 0, 1) * det2
    del det2, wy

    # ---- posterised fills
    N = levels
    f = np.clip(Td, 0, 0.9999) * N
    band = np.floor(f).astype(np.int32)
    warm_sel = smoothstep(0.25, 0.65, cv.warm + 0.45 * fbm(H, W, 0.35 / s, rng, 4))
    fill = np.empty((H, W, 3), np.float32)
    for c in range(3):
        idx = [min(int(round((k + fill_lift) * len(FILLS) / N)), len(FILLS) - 1) for k in range(N)]
        g = np.array([FILLS[i][0][c] for i in idx], np.float32)
        w_ = np.array([FILLS[i][1][c] for i in idx], np.float32)
        fill[..., c] = g[band] * (1 - warm_sel) + w_[band] * warm_sel

    # ---- contour lines of Td: constant pixel width via the gradient
    gy, gx = np.gradient(Td)
    NL = N * line_mult
    gm = np.sqrt(gx * gx + gy * gy) * NL + 1e-4
    del gx, gy
    fl = np.clip(Td, 0, 0.9999) * NL
    dist = np.abs(fl - np.round(fl)) / gm
    del fl                     # distance to the nearest iso line, in px
    lw = line_px if line_px is not None else max(1.0, 2.5 / px_mm)   # ~2.5 mm wide lines
    width = lw * (0.75 + 0.6 * np.clip(1 - T, 0, 1))
    ink = np.clip(width * 0.5 - dist + 0.5, 0, 1)
    ink *= smoothstep(0.975, 0.935, Td)                       # no lines in the palest paper
    del dist, gm, f
    # ink colour
    t_ = np.clip((T - 0.25) / 0.6, 0, 1)[..., None]
    inkc = np.array(INK_DARK, np.float32) * (1 - t_) + np.array(INK_LIGHT, np.float32) * t_
    warm = (smoothstep(0.35, 0.6, fbm(H, W, 0.3 / s, rng, 3)) * smoothstep(0.35, 0.5, T) *
            smoothstep(0.85, 0.7, T))[..., None] * 0.7
    inkc = inkc * (1 - warm) + np.array(INK_WARM, np.float32) * warm
    del t_, warm
    col = fill * (1 - ink[..., None]) + inkc * ink[..., None]
    del fill, inkc

    # ---- paper: mottle + fibre, printed ink slightly broken (dry spots)
    mott = fbm(H, W, 0.4 / s, rng, 5)
    fib = vnoise(H, W, 0.6 / px_mm, 4.0 / px_mm, rng)
    col *= (1 + 0.035 * mott + 0.018 * fib)[..., None]

    # ---- the lone bird
    bu, bv, span, roll = lay["bird"]
    sl, ba = bird_alpha(cv, bu * su, bv * sv, span * min(su, sv) ** 0.5, roll)
    sub = col[sl]
    sub += (np.array(BIRD, np.float32) - sub) * ba[..., None]
    ink[sl] = np.maximum(ink[sl], ba)

    color = np.clip(col + rng.uniform(-1.5, 1.5, (H, W, 1)).astype(np.float32), 0, 255).astype(np.uint8)
    meta = dict(length=length, height=height, px_mm=px_mm, seed=seed, size=(W, H))
    return dict(color=color, ink=(ink * 255).astype(np.uint8), tone=T, meta=meta)


# ---------------------------------------------------------------------------------------------------------
def write_png(path, arr):
    """Minimal PNG writer (8-bit gray or RGB), no dependencies."""
    arr = np.ascontiguousarray(arr)
    if arr.ndim == 2:
        h, w = arr.shape
        ct, ch = 0, 1
    else:
        h, w, ch = arr.shape
        ct = 2 if ch == 3 else 6
    raw = np.empty((h, 1 + w * ch), np.uint8)
    raw[:, 0] = 0
    raw[:, 1:] = arr.reshape(h, w * ch)
    comp = zlib.compress(raw.tobytes(), 6)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    with open(path, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n")
        fh.write(chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, ct, 0, 0, 0)))
        fh.write(chunk(b"IDAT", comp))
        fh.write(chunk(b"IEND", b""))


def generate_files(out_dir, prefix="m19_mural", **kw):
    import os
    os.makedirs(out_dir, exist_ok=True)
    r = generate(**kw)
    pc = os.path.join(out_dir, prefix + "_color.png")
    pi = os.path.join(out_dir, prefix + "_ink.png")
    write_png(pc, r["color"])
    write_png(pi, r["ink"])
    return pc, pi, r["meta"]


if __name__ == "__main__":
    import sys
    import time
    t0 = time.time()
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    px = float(sys.argv[2]) if len(sys.argv) > 2 else 1.25
    print(generate_files(out, px_mm=px), f"{time.time() - t0:.1f}s")
