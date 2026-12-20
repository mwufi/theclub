"""Ink-brush painter for tree-ring "stamp" prints (and any ring/brush artwork), pure numpy + PIL.

The painting is built stroke by stroke: concentric ring strokes laid down with a dry brush (individual bristles that
run out of ink along the stroke), a heavy broken bark stroke on the outline, radial checks where the brush skips, and
uneven sumi/indigo ink on cotton paper. A *guide* decides where ink lands: either a photo of a real print (rectified
to a square) or a procedural one. The guide only sets macro structure (outline, gaps, cracks, light/dark zones);
every mark in the output is a brush stroke.

    import inkprint as IP
    g = IP.guide_from_image("rect_middle.png", window=(0.088, 0.912))   # or IP.procedural_guide(seed=3)
    rgb = IP.paint_tree_ring(g, size=2048, seed=3)                      # HxWx3 uint8
    IP.save(rgb, "print_middle.png")
    mat = IP.blender_material("print_middle", "print_middle.png")       # inside Blender
"""
import math
import numpy as np
try:
    from PIL import Image, ImageFilter     # painting only; blender_material() works without PIL
except ImportError:
    Image = ImageFilter = None

PAPER = np.array([0.93, 0.925, 0.905])        # linear-ish 0..1 (sRGB values, written as sRGB)
INK = np.array([0.06, 0.065, 0.15])           # blue-black sumi/indigo
INK_WASH = np.array([0.46, 0.48, 0.62])       # diluted ink (grey-blue)


# ----------------------------------------------------------------------------------------------- guides
def _blur(a, r):
    im = Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(r)), np.float32) / 255.0


def guide_from_image(path, window=(0.0, 1.0), res=512, blur=1.5, paper_pct=75, ink_pct=1.5):
    """Ink-density guide (0..1, res x res) from a rectified photo of a print. `window` crops the art window
    (fractions of the image). Paper/ink levels come from luminance percentiles, so glare reads as paper."""
    im = Image.open(path).convert("L")
    w, h = im.size
    a, b = window
    im = im.crop((int(a * w), int(a * h), int(b * w), int(b * h))).resize((res, res), Image.LANCZOS)
    L = np.asarray(im, np.float32) / 255.0
    paper = np.percentile(L, paper_pct)
    ink = np.percentile(L, ink_pct)
    d = np.clip((paper - L) / max(paper - ink, 1e-3), 0, 1)
    d = _blur(d, blur)
    return _guide_dict(d)


def procedural_guide(seed=0, res=512, radius=0.36, cracks=5, gaps=2, wobble=0.10):
    """Guide for an imaginary print: irregular disc, radial cracks, a few missing chunks of bark."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:res, 0:res] / res - 0.5
    cx, cy = rng.normal(0, 0.02, 2)
    r = np.hypot(xx - cx, yy - cy); th = np.arctan2(yy - cy, xx - cx)
    k = np.arange(1, 7)
    amp = rng.normal(0, wobble, 6) / k; ph = rng.uniform(0, 2 * np.pi, 6)
    R = radius * (1 + sum(amp[i] * np.cos(k[i] * th + ph[i]) for i in range(6)))
    d = (r < R).astype(np.float32) * (0.75 + 0.25 * rng.random((res, res)))
    for _ in range(cracks):
        a0 = rng.uniform(-np.pi, np.pi); wdt = rng.uniform(0.01, 0.05)
        da = np.angle(np.exp(1j * (th - a0)))
        d *= 1 - ((np.abs(da) < wdt * (r / radius + 0.2)) & (r > rng.uniform(0, 0.6) * R))
    for _ in range(gaps):
        a0 = rng.uniform(-np.pi, np.pi); wdt = rng.uniform(0.2, 0.6)
        da = np.angle(np.exp(1j * (th - a0)))
        d *= 1 - ((np.abs(da) < wdt) & (r > R * rng.uniform(0.75, 0.95)))
    return _guide_dict(_blur(d, 2.0))


def _guide_dict(d):
    res = d.shape[0]
    m = d > 0.22
    yy, xx = np.mgrid[0:res, 0:res] / res
    wsum = max(m.sum(), 1)
    cx, cy = (xx * m).sum() / wsum, (yy * m).sum() / wsum
    r = np.hypot(xx - cx, yy - cy); th = np.arctan2(yy - cy, xx - cx)
    nb = 180
    bins = ((th + np.pi) / (2 * np.pi) * nb).astype(int) % nb
    R = np.zeros(nb)
    for i in range(nb):
        rr = r[(bins == i) & m]
        R[i] = np.percentile(rr, 95) if rr.size > 20 else np.nan
    good = ~np.isnan(R)
    R = np.interp(np.arange(nb), np.arange(nb)[good], R[good], period=nb)
    # circular smoothing
    kern = np.exp(-0.5 * (np.arange(-12, 13) / 4.5) ** 2); kern /= kern.sum()
    R = np.convolve(np.concatenate([R[-12:], R, R[:12]]), kern, "same")[12:-12]
    return dict(density=d, center=(cx, cy), radius=R)


def _sample(img, u, v):
    """Bilinear sample of a square float image at normalised coords u (x), v (y) in 0..1."""
    n = img.shape[0]
    x = np.clip(u * (n - 1), 0, n - 1.001); y = np.clip(v * (n - 1), 0, n - 1.001)
    x0 = x.astype(int); y0 = y.astype(int); fx = x - x0; fy = y - y0
    return (img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x0 + 1] * fx * (1 - fy)
            + img[y0 + 1, x0] * (1 - fx) * fy + img[y0 + 1, x0 + 1] * fx * fy)


def _noise1d(rng, n, scale):
    """Smooth 1D noise, n samples, correlation length ~scale samples, range ~[-1, 1]."""
    m = max(2, int(n / max(scale, 1)) + 3)
    knots = rng.uniform(-1, 1, m)
    return np.interp(np.linspace(0, m - 3, n), np.arange(m), knots)


# ----------------------------------------------------------------------------------------------- painter
def paint_tree_ring(guide, size=2048, seed=0, rings=None, bristles=9, ring_jitter=0.35, bark_weight=1.0,
                    guide_gamma=0.8, wash=0.35, paper_tex=0.025, deposit_px=1.1, ring_weight=0.95,
                    radial_strokes=1600, radial_weight=0.7, guide_floor=0.18, guide_ceiling=0.8,
                    ink_body=1.35, trace=None, ink=None, ink_wash=None, paper_col=None, snap_every=None):
    """Paint a tree-ring print with a dry ink brush, following `guide` (guide_from_image / procedural_guide).
    Returns an HxWx3 uint8 sRGB image of the art window (paper + ink)."""
    rng = np.random.default_rng(seed)
    G0 = guide["density"]
    G = np.clip((G0 - guide_floor) / (guide_ceiling - guide_floor), 0, 1)
    G = G * G * (3 - 2 * G)                         # smoothstep: paper noise/glare -> 0, solid ink -> 1
    cx, cy = guide["center"]
    Rb = guide["radius"]
    nb = len(Rb)
    S = size
    acc = np.zeros((S, S), np.float32)        # ink coverage (max-composited strokes)
    dark = np.zeros((S, S), np.float32)       # full-strength vs wash
    Rmean = float(np.mean(Rb))
    if rings is None:
        rings = int(np.clip(Rmean * S / 9.0, 40, 140))      # ~ one ring per ~9 px at 2k

    def Rof(th):
        f = (th + np.pi) / (2 * np.pi) * nb
        i0 = np.floor(f).astype(int) % nb; fr = f - np.floor(f)
        return Rb[i0] * (1 - fr) + Rb[(i0 + 1) % nb] * fr

    phase = {"name": "rings"}
    layers = {k: np.zeros((S, S), np.float32) for k in ("rings", "radial", "bark")}
    nstamp = {"n": 0}
    def stamp(u, v, cov, dk):
        x = (u * S).astype(np.int64); y = (v * S).astype(np.int64)
        ok = (x >= 0) & (x < S) & (y >= 0) & (y < S) & (cov > 0.02)
        x, y, cov, dk = x[ok], y[ok], cov[ok], dk[ok]
        np.maximum.at(acc, (y, x), cov)
        np.maximum.at(dark, (y, x), dk * cov)
        np.maximum.at(layers[phase["name"]], (y, x), cov)
        nstamp["n"] += 1
        if trace is not None and snap_every and nstamp["n"] % snap_every == 0:
            trace("stroke", acc=acc, dark=dark, phase=phase["name"], u=u, v=v)

    # ring radii (normalised to the outline): denser toward the bark, jittered
    t = np.cumsum(rng.uniform(1 - ring_jitter, 1 + ring_jitter, rings) * np.linspace(1.35, 0.7, rings))
    t = 0.02 + 0.96 * t / t[-1]
    # a few global low-frequency deformations shared by all rings (growth eccentricity)
    warp_amp = rng.normal(0, 0.02, 4); warp_ph = rng.uniform(0, 2 * np.pi, 4)
    for ti in t:
        circ = 2 * np.pi * ti * Rmean * S
        n = int(circ * 1.6) + 64
        th = np.linspace(-np.pi, np.pi, n, endpoint=False) + rng.uniform(0, 2 * np.pi)
        th = np.angle(np.exp(1j * th))
        wob = sum(warp_amp[k] * np.cos((k + 2) * th + warp_ph[k]) for k in range(4))
        wob += 0.012 * _noise1d(rng, n, n / 18)
        rr = ti * Rof(th) * (1 + wob)
        spacing = Rmean / rings
        width = spacing * rng.uniform(0.55, 0.95)                    # stroke width (normalised units)
        # split the ring into overlapping strokes; each stroke has its own load and depletion
        pos = 0
        while pos < n:
            L = int(rng.uniform(0.25, 1.2) * n / (2 * np.pi))       # 0.25..1.2 rad
            L = min(max(16, L), n - pos)
            seg = slice(pos, pos + L)
            s = np.linspace(0, 1, L)
            load = rng.uniform(0.75, 1.0)
            deplete = rng.uniform(0.15, 0.65)
            press = 0.8 + 0.2 * _noise1d(rng, L, L / 3)
            for b in range(bristles):
                off = (b / max(bristles - 1, 1) - 0.5) * width * (0.9 + 0.2 * press)
                bink = load - deplete * s * rng.uniform(0.6, 1.4) + 0.35 * _noise1d(rng, L, rng.uniform(4, 30))
                bink = np.clip(bink, 0, 1)
                rr_b = rr[seg] + off
                u = cx + rr_b * np.cos(th[seg]); v = cy + rr_b * np.sin(th[seg])
                g = np.clip(_sample(G, u, v), 0, 1) ** guide_gamma
                # dry brush: bristle skips where load is low or the paper tooth catches it
                skip = rng.random(L) < (0.25 * (1 - bink) + 0.1)
                cov = np.where(skip, 0.0, np.clip(bink * 1.4, 0, 1)) * np.clip(g * 1.6, 0, 1) * ring_weight
                dk = np.clip((_sample(G0, u, v) - 0.25) / 0.6, 0, 1) ** 1.3 * (1 - wash * (1 - bink))
                for jitter in range(int(math.ceil(deposit_px))):
                    stamp(u + rng.normal(0, 0.25 / S, L), v + rng.normal(0, 0.25 / S, L), cov, dk)
            if pos + L >= n:
                break
            pos += max(8, int(L * rng.uniform(0.7, 0.95)))

    if trace: trace("phase_end", phase="rings", acc=acc, dark=dark, ring_radii=t)
    phase["name"] = "radial"
    # radial drag: the stamp/brush is dragged outward, leaving streaky dry-brush marks across the rings
    for k in range(radial_strokes):
        th0 = rng.uniform(-np.pi, np.pi)
        Rk = float(Rof(np.array([th0]))[0])
        r0 = rng.uniform(0.0, 0.75) * Rk; r1 = min(Rk * 1.01, r0 + rng.uniform(0.15, 0.6) * Rk)
        L = max(12, int((r1 - r0) * S * 1.6))
        s_ = np.linspace(0, 1, L)
        curve = rng.normal(0, 0.04) * s_ ** 2                       # slight sweep of the hand
        rr_ = r0 + (r1 - r0) * s_
        thl = th0 + curve
        wdt = rng.uniform(0.004, 0.02)                               # tangential brush width (normalised)
        nbr = rng.integers(5, 12)
        load = rng.uniform(0.6, 1.0); dep = rng.uniform(0.2, 0.8)
        for b in range(nbr):
            off = (b / max(nbr - 1, 1) - 0.5) * wdt
            bink = np.clip(load - dep * s_ + 0.4 * _noise1d(rng, L, rng.uniform(3, 20)), 0, 1)
            u = cx + rr_ * np.cos(thl) - off * np.sin(thl); v = cy + rr_ * np.sin(thl) + off * np.cos(thl)
            g = np.clip(_sample(G, u, v), 0, 1) ** guide_gamma
            skip = rng.random(L) < (0.3 * (1 - bink) + 0.08)
            cov = np.where(skip, 0.0, np.clip(bink * 1.3, 0, 1)) * np.clip(g * 1.5, 0, 1) * radial_weight
            dk = np.clip((_sample(G0, u, v) - 0.25) / 0.6, 0, 1) ** 1.3
            stamp(u, v, cov, dk)

    if trace: trace("phase_end", phase="radial", acc=acc, dark=dark)
    phase["name"] = "bark"
    # bark: a heavy, broken outline stroke with a few wide bristle groups
    n = int(2 * np.pi * Rmean * S * 1.6)
    th = np.linspace(-np.pi, np.pi, n, endpoint=False)
    rr = Rof(th)
    for b in range(14):
        off = rng.uniform(-0.012, 0.004)
        bink = np.clip(0.9 + 0.5 * _noise1d(rng, n, rng.uniform(20, 120)), 0, 1)
        u = cx + (rr + off) * np.cos(th); v = cy + (rr + off) * np.sin(th)
        g = np.clip(_sample(G, u, v) * 1.3, 0, 1)
        cov = (bink > 0.45) * g * bark_weight
        stamp(u, v, cov, np.ones(n))

    if trace: trace("phase_end", phase="bark", acc=acc, dark=dark, layers=layers, G=G)
    return finish(acc, dark, rng, S, size, paper_tex, ink_body, ink, ink_wash, paper_col, trace)


def finish(acc, dark, rng, S, size, paper_tex=0.025, ink_body=1.35, ink=None, ink_wash=None, paper_col=None, trace=None):
    INK_ = INK if ink is None else np.asarray(ink); WASH_ = INK_WASH if ink_wash is None else np.asarray(ink_wash)
    PAPER_ = PAPER if paper_col is None else np.asarray(paper_col)
    # soften to brush-mark scale, mix strong ink and wash
    cov = np.clip(_blur(acc, 1.5 * size / 2048) * ink_body, 0, 1)
    dk = _blur(dark, 1.2) / np.maximum(cov, 1e-3)
    dk = np.clip(dk, 0, 1)
    inkc = INK_[None, None, :] * dk[..., None] + WASH_[None, None, :] * (1 - dk[..., None])
    # paper: cotton rag tooth + faint mottling
    tooth = rng.normal(0, 1, (S // 2, S // 2)).astype(np.float32)
    tooth = np.asarray(Image.fromarray(((tooth * 0.15 + 0.5).clip(0, 1) * 255).astype(np.uint8))
                       .resize((S, S), Image.BILINEAR), np.float32) / 255 - 0.5
    mott = _blur(rng.random((S // 16, S // 16)).astype(np.float32), 1.0)
    mott = np.asarray(Image.fromarray((mott * 255).astype(np.uint8)).resize((S, S), Image.BICUBIC), np.float32) / 255
    paper = PAPER_[None, None, :] * (1 + paper_tex * tooth[..., None] + 0.015 * (mott[..., None] - 0.5))
    # ink sits in the tooth: coverage a bit lower on high tooth
    c = np.clip(cov * (1 - 0.25 * tooth), 0, 1)[..., None]
    rgb = paper * (1 - c) + inkc * c
    if trace: trace("final", cov=cov, dk=dk, paper=paper, tooth=tooth)
    return (np.clip(rgb, 0, 1) * 255).astype(np.uint8)


def save(rgb, path):
    Image.fromarray(rgb).save(path)
    return path


# ----------------------------------------------------------------------------------------------- Blender
def blender_material(name, image_path, roughness=0.8):
    """Paper material using the painted image (UV-mapped, 0..1 over the art window). Call inside Blender."""
    import bpy
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tex = nt.nodes.new("ShaderNodeTexImage")
    uv = nt.nodes.new("ShaderNodeUVMap")
    img = bpy.data.images.load(image_path, check_existing=True)
    img.colorspace_settings.name = "sRGB"
    tex.image = img
    tex.interpolation = "Cubic"
    nt.links.new(uv.outputs["UV"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.25
    # ink is slightly glossier than the paper
    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "MULTIPLY_ADD"
    nt.links.new(tex.outputs["Color"], inv.inputs[0]); inv.inputs[1].default_value = 0.3; inv.inputs[2].default_value = 0.52
    nt.links.new(inv.outputs[0], bsdf.inputs["Roughness"])
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    return m
