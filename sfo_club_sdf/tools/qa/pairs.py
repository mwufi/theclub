#!/usr/bin/env python3
"""Montage of photo/render pairs. usage: pairs.py qa_dir suffix(prev|pt) out.jpg CAM [CAM...]  (each pair ~W 360/side)"""
import sys, os
from PIL import Image, ImageDraw
REF = "/mnt/project-files/sfo_club/ref"
d, suf, out, cams = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
tiles = []
for c in cams:
    rp = os.path.join(d, "raw", f"{c}_{suf}.png")
    if not os.path.exists(rp): continue
    r = Image.open(rp).convert("RGB"); p = Image.open(os.path.join(REF, c + ".jpeg")).convert("RGB")
    s = 380 / max(r.size); sz = (int(r.width * s), int(r.height * s))
    t = Image.new("RGB", (sz[0] * 2 + 4, sz[1] + 16), (15, 15, 15))
    t.paste(p.resize(sz, Image.LANCZOS), (0, 16)); t.paste(r.resize(sz, Image.LANCZOS), (sz[0] + 4, 16))
    ImageDraw.Draw(t).text((3, 2), f"{c}  photo | SDF {suf}", fill=(255, 230, 80)); tiles.append(t)
cols = 2; W = max(t.width for t in tiles); H = max(t.height for t in tiles)
m = Image.new("RGB", (W * cols + 6, H * ((len(tiles) + cols - 1) // cols)), (15, 15, 15))
for i, t in enumerate(tiles): m.paste(t, ((i % cols) * (W + 6), (i // cols) * H))
m.save(out, quality=85); print(out, m.size)
