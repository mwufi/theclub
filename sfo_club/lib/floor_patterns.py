"""Pure-numpy pattern synthesis for floors.py (no bpy): the cloudy "concrete" carpet-tile design and its
tile layout. Kept separate so it can be previewed/tested outside Blender.

All fields are periodic (spectral synthesis), sizes in meters.
"""
import numpy as np


def spectral_field(n, period_m, beta=3.0, stretch=(1.0, 1.0), k_lo=0.0, k_hi=None, seed=0):
    """Periodic gaussian random field, n x n samples over a period_m x period_m square, power ~ k^-beta.
    stretch=(sx, sy): >1 elongates features along that axis. k in cycles/m. Returns zero-mean, unit-std."""
    rng = np.random.default_rng(seed)
    fx = np.fft.fftfreq(n, d=period_m / n)
    fy = np.fft.rfftfreq(n, d=period_m / n)
    KX, KY = np.meshgrid(fx, fy, indexing="ij")
    k = np.sqrt((KX * stretch[0]) ** 2 + (KY * stretch[1]) ** 2)
    k[0, 0] = 1.0
    amp = k ** (-beta / 2.0)
    if k_lo:
        amp *= 1.0 - np.exp(-(k / k_lo) ** 4)
    if k_hi:
        amp *= np.exp(-(k / k_hi) ** 2)
    amp[0, 0] = 0.0
    spec = amp * (rng.standard_normal(KX.shape) + 1j * rng.standard_normal(KX.shape))
    f = np.fft.irfft2(spec, s=(n, n))
    f -= f.mean()
    return (f / (f.std() + 1e-12)).astype(np.float32)


def bilinear_wrap(img, x, y):
    """Sample a periodic 2D array at float pixel coords (x = axis 0, y = axis 1), wrapping."""
    n0, n1 = img.shape[:2]
    x0 = np.floor(x).astype(np.int64); y0 = np.floor(y).astype(np.int64)
    fx = (x - x0).astype(np.float32); fy = (y - y0).astype(np.float32)
    if img.ndim == 3:
        fx = fx[..., None]; fy = fy[..., None]
    x0 %= n0; y0 %= n1
    x1 = (x0 + 1) % n0; y1 = (y0 + 1) % n1
    a = img[x0, y0] * (1 - fx) + img[x1, y0] * fx
    b = img[x0, y1] * (1 - fx) + img[x1, y1] * fx
    return a * (1 - fy) + b * fy


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def concrete_cloud_master(n=2048, period_m=4.0, seed=7, contrast=1.0):
    """Master design (periodic over period_m) like IMG_4964/4965's carpet: mid-grey ground, soft lighter clouds,
    irregular darker blotches with crisp-ish edges, whitish streaky flecks, everything slightly drawn out along
    the tufting direction (axis 0 = X). Returns float32 n x n x 3:
      [...,0] p   = probability a loop uses a LIGHT yarn (0..1)  -> colour
      [...,1] hgt = loop-height modulation 0..1 (multi-level loop texture, correlated with p)
      [...,2] fleck mask 0..1 (whitish streak clusters)."""
    st = (0.75, 1.25)           # features ~1.7x longer along X than across
    big = spectral_field(n, period_m, beta=3.4, stretch=st, k_lo=0.35, seed=seed)
    mid = spectral_field(n, period_m, beta=2.6, stretch=st, k_lo=1.0, seed=seed + 1)
    fine = spectral_field(n, period_m, beta=1.6, stretch=(0.6, 1.4), k_lo=6.0, k_hi=120.0, seed=seed + 2)
    wx = spectral_field(n, period_m, beta=3.0, k_lo=0.8, seed=seed + 3)
    wy = spectral_field(n, period_m, beta=3.0, k_lo=0.8, seed=seed + 4)
    # domain warp: displace the blotch field by a smooth vector field -> torn, organic edges
    px = n / period_m
    ii, jj = np.meshgrid(np.arange(n, dtype=np.float32), np.arange(n, dtype=np.float32), indexing="ij")
    warp = 0.06 * px                                            # 6 cm warp amplitude
    blot = spectral_field(n, period_m, beta=2.9, stretch=st, k_lo=0.9, seed=seed + 5)
    blot = bilinear_wrap(blot, ii + wx * warp, jj + wy * warp)
    blot = blot + 0.35 * fine
    dark = smoothstep(0.85, 1.35, blot)                         # dark blotches (~15% of area)
    # whitish streaky flecks: ridges of a stretched field, broken up
    rid = spectral_field(n, period_m, beta=2.2, stretch=(0.45, 1.6), k_lo=3.0, seed=seed + 6)
    rid = 1.0 - np.abs(rid)
    gate = smoothstep(0.1, 0.9, mid + 0.5 * big)
    fleck = smoothstep(0.80, 0.97, rid) * gate
    # darker crack-like veins (ridges of a warped mid-scale field)
    vf = spectral_field(n, period_m, beta=2.4, stretch=st, k_lo=2.0, seed=seed + 8)
    vf = bilinear_wrap(vf, ii + wx * warp * 0.5, jj + wy * warp * 0.5)
    vein = smoothstep(0.90, 0.985, 1.0 - np.abs(vf)) * smoothstep(-0.3, 0.6, -mid)
    p = 0.55 + contrast * (0.03 * big + 0.09 * mid + 0.07 * fine)
    p = p - contrast * 0.18 * dark - contrast * 0.18 * vein + contrast * 0.20 * fleck
    p = np.clip(p, 0.04, 0.97)
    hgt = np.clip(0.5 + 0.35 * (p - 0.55) * 2 + 0.15 * fine, 0.0, 1.0)
    return np.stack([p, hgt, fleck], axis=-1).astype(np.float32)


def tile_layout(x0, y0, x1, y1, tile=(0.5, 0.5), origin=(0.0, 0.0), install="monolithic", seed=3):
    """Tiles covering a rectangle. Returns list of dicts: ix, iy, x, y (min corner), w, h, rot (quarter turns),
    off (crop offset in the master, meters), dye (small per-tile tone shift), id."""
    rng = np.random.default_rng(seed)
    tw, th = tile
    i0 = int(np.floor((x0 - origin[0]) / tw)); i1 = int(np.ceil((x1 - origin[0]) / tw))
    j0 = int(np.floor((y0 - origin[1]) / th)); j1 = int(np.ceil((y1 - origin[1]) / th))
    out = []
    for j in range(j0, j1):
        shift = 0.5 * tw if (install == "ashlar" and j % 2) else 0.0
        for i in range(i0 - (1 if shift else 0), i1):
            if install == "quarter_turn":
                rot = (i + j) % 2
            elif install == "random":
                rot = int(rng.integers(0, 4))
            else:
                rot = 0
            out.append(dict(ix=i, iy=j, x=origin[0] + i * tw + shift, y=origin[1] + j * th, w=tw, h=th, rot=rot,
                            off=(float(rng.uniform(0, 100)), float(rng.uniform(0, 100))),
                            dye=float(rng.normal(0.0, 1.0)), id=len(out)))
    return out


def bake_carpet_image(bbox, px_m=0.0025, tile=(0.5, 0.5), origin=(0.0, 0.0), install="monolithic", seed=7,
                      master=None, master_period=4.0, contrast=1.0, dye_lot=0.015, seam=0.0012):
    """Bake the installed carpet (every tile = its own crop of the master, rotated per install method) into an
    image over bbox=(x0,y0,x1,y1). Returns (img float32 [nx, ny, 4] with axis0 = X, meta dict).
    Channels: R p (light-yarn probability incl. per-tile dye-lot shift), G loop height mod, B fleck,
    A seam mask (1 inside tile, ->0 within `seam` of a tile edge)."""
    x0, y0, x1, y1 = bbox
    if master is None:
        master = concrete_cloud_master(seed=seed, period_m=master_period, contrast=contrast)
    n = master.shape[0]
    pm = n / master_period
    nx = int(np.ceil((x1 - x0) / px_m)); ny = int(np.ceil((y1 - y0) / px_m))
    xs = x0 + (np.arange(nx) + 0.5) * px_m
    ys = y0 + (np.arange(ny) + 0.5) * px_m
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    tiles = tile_layout(x0, y0, x1, y1, tile, origin, install, seed + 11)
    img = np.zeros((nx, ny, 4), np.float32)
    for t in tiles:
        m = (X >= t["x"]) & (X < t["x"] + t["w"]) & (Y >= t["y"]) & (Y < t["y"] + t["h"])
        if not m.any():
            continue
        lx = X[m] - t["x"]; ly = Y[m] - t["y"]
        # rotate inside the tile (about its centre) by quarter turns
        cx, cy = t["w"] / 2, t["h"] / 2
        u, v = lx - cx, ly - cy
        for _ in range(t["rot"] % 4):
            u, v = -v, u
        u += cx; v += cy
        mx = (u + t["off"][0]) * pm; my = (v + t["off"][1]) * pm
        s = bilinear_wrap(master, mx, my)
        s[:, 0] = np.clip(s[:, 0] + dye_lot * t["dye"], 0.0, 1.0)
        e = np.minimum(np.minimum(lx, t["w"] - lx), np.minimum(ly, t["h"] - ly))
        img[m, :3] = s
        img[m, 3] = smoothstep(0.0, max(seam, 1e-6), e)
    meta = dict(bbox=(x0, y0, x1, y1), px_m=px_m, nx=nx, ny=ny, tiles=tiles)
    return img, meta


def preview_rgb(img, dark=(0.29, 0.30, 0.31), light=(0.78, 0.78, 0.77), fleck=(0.92, 0.92, 0.90)):
    """Quick sRGB-ish preview of a baked image (mean yarn colour), uint8 [ny, nx, 3] (image rows = -Y)."""
    p = img[..., 0:1]
    col = np.array(dark) * (1 - p) + np.array(light) * p
    col = col * (1 - 0.5 * img[..., 2:3]) + np.array(fleck) * 0.5 * img[..., 2:3]
    col *= (0.75 + 0.25 * img[..., 3:4])
    out = (np.clip(col, 0, 1) * 255).astype(np.uint8)
    return np.flipud(out.transpose(1, 0, 2))
