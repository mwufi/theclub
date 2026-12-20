#!/usr/bin/env python3
"""photo | render side by side.  usage: compare.py render.png IMG_4964 out.png  (photo key or path)"""
import sys, os
from PIL import Image, ImageDraw
REF = "/mnt/project-files/sfo_club/ref"
r = Image.open(sys.argv[1]).convert("RGB")
ph = sys.argv[2]; ph = ph if os.path.exists(ph) else os.path.join(REF, ph + ".jpeg")
p = Image.open(ph).convert("RGB").resize(r.size, Image.LANCZOS)
c = Image.new("RGB", (r.width * 2 + 8, r.height), (20, 20, 20)); c.paste(p, (0, 0)); c.paste(r, (r.width + 8, 0))
d = ImageDraw.Draw(c); d.text((6, 4), "photo", fill=(255, 255, 0)); d.text((r.width + 14, 4), "SDF render", fill=(255, 255, 0))
c.save(sys.argv[3]); print("wrote", sys.argv[3])
