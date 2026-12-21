#!/usr/bin/env python3
"""Photo | render crop pair for an issue.  usage: crop.py render.png IMG_xxxx x0 y0 x1 y1 out.jpg  (box in 0..1 of the frame)"""
import sys
from PIL import Image, ImageDraw, ImageOps
REF = "/mnt/project-files/sfo_club/ref/full"
rp, key, x0, y0, x1, y1, out = sys.argv[1], sys.argv[2], *map(float, sys.argv[3:7]), sys.argv[7]
r = Image.open(rp).convert("RGB"); p = ImageOps.exif_transpose(Image.open(f"{REF}/{key}.jpeg")).convert("RGB")
def cr(im): W, H = im.size; return im.crop((int(x0 * W), int(y0 * H), int(x1 * W), int(y1 * H)))
a, b = cr(p), cr(r); h = 360; a = a.resize((int(a.width * h / a.height), h), Image.LANCZOS); b = b.resize(a.size, Image.LANCZOS)
c = Image.new("RGB", (a.width * 2 + 6, h + 18), (15, 15, 15)); c.paste(a, (0, 18)); c.paste(b, (a.width + 6, 18))
d = ImageDraw.Draw(c); d.text((4, 3), f"photo {key}", fill=(255, 230, 80)); d.text((a.width + 10, 3), "SDF render", fill=(255, 230, 80))
c.save(out, quality=88); print(out)
