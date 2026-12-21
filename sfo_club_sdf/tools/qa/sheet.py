#!/usr/bin/env python3
"""S16 QA sheet: photo | render | edge overlay | difference.
usage: sheet.py render.png IMG_4964 out.jpg [--label text]
- edge overlay: photo edges (red) and render edges (cyan) on a grey render; misplaced geometry shows as
  parallel red/cyan lines, matches turn white.
- difference: |log luminance| photo vs render after matching median exposure (blue = render darker,
  red = render brighter), plus mean-colour chips and stats printed to stdout as JSON."""
import sys, os, json
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
REF = "/mnt/project-files/sfo_club/ref"
a = sys.argv[1:]; label = ""
if "--label" in a: i = a.index("--label"); label = a[i+1]; del a[i:i+2]
rp, key, outp = a
r = Image.open(rp).convert("RGB")
ph = key if os.path.exists(key) else os.path.join(REF, key + ".jpeg")
p = Image.open(ph).convert("RGB").resize(r.size, Image.LANCZOS)
W, H = r.size

def lum(im):
    x = np.asarray(im, np.float32) / 255.0
    x = np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)
    return 0.2126 * x[..., 0] + 0.7152 * x[..., 1] + 0.0722 * x[..., 2]

def edges(im):
    g = np.asarray(im.convert("L").filter(ImageFilter.GaussianBlur(1.2)), np.float32)
    gx = np.zeros_like(g); gy = np.zeros_like(g)
    gx[:, 1:-1] = g[:, 2:] - g[:, :-2]; gy[1:-1] = g[2:] - g[:-2]
    m = np.hypot(gx, gy)
    t = np.percentile(m, 88)
    return m > max(t, 6)

lp, lr = lum(p), lum(r)
k = np.median(lp) / max(np.median(lr), 1e-4)
d = np.log2((lr * k + 1e-3) / (lp + 1e-3))
dd = np.clip(d / 2, -1, 1)
dif = np.zeros((H, W, 3), np.uint8)
dif[..., 0] = (np.clip(dd, 0, 1) * 255).astype(np.uint8)
dif[..., 2] = (np.clip(-dd, 0, 1) * 255).astype(np.uint8)
dif[..., 1] = (np.clip(1 - np.abs(dd) * 3, 0, 1) * 40).astype(np.uint8)
ep, er = edges(p), edges(r)
base = (np.asarray(r.convert("L"), np.float32) * 0.35).astype(np.uint8)
ov = np.stack([base] * 3, -1)
ov[ep & ~er] = (255, 60, 60); ov[er & ~ep] = (60, 230, 255); ov[ep & er] = (255, 255, 255)
# edge agreement score: fraction of photo edges with a render edge within 3 px
from PIL import ImageFilter as F
erd = np.asarray(Image.fromarray((er * 255).astype(np.uint8)).filter(F.MaxFilter(7))) > 0
epd = np.asarray(Image.fromarray((ep * 255).astype(np.uint8)).filter(F.MaxFilter(7))) > 0
recall = float((ep & erd).sum() / max(ep.sum(), 1)); prec = float((er & epd).sum() / max(er.sum(), 1))
mp = np.asarray(p, np.float32).reshape(-1, 3).mean(0); mr = np.asarray(r, np.float32).reshape(-1, 3).mean(0)
stats = dict(cam=key, exposure_ratio_render_to_photo=round(float(1 / k), 3), edge_recall=round(recall, 3),
             edge_precision=round(prec, 3), mean_abs_log2_lum=round(float(np.abs(d).mean()), 3),
             photo_mean_rgb=[int(x) for x in mp], render_mean_rgb=[int(x) for x in mr])
g = 6; c = Image.new("RGB", (W * 4 + g * 3, H + 40), (18, 18, 18))
for i, im in enumerate([p, r, Image.fromarray(ov), Image.fromarray(dif)]): c.paste(im, (i * (W + g), 22))
dr = ImageDraw.Draw(c)
for i, t in enumerate(["photo " + key, "SDF render", "edges: red photo / cyan render / white both", "log lum diff (red=render brighter)"]):
    dr.text((i * (W + g) + 4, 5), t, fill=(255, 230, 80))
dr.rectangle([W - 26, 26, W - 6, 46], fill=tuple(int(x) for x in mp)); dr.rectangle([2 * W + g - 26, 26, 2 * W + g - 6, 46], fill=tuple(int(x) for x in mr))
dr.text((W + g + 4, H + 26), f"{label}  exp x{stats['exposure_ratio_render_to_photo']}  edgeR {recall:.2f} P {prec:.2f}", fill=(200, 200, 200))
c.save(outp, quality=88); print(json.dumps(stats))
