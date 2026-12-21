#!/usr/bin/env python3
"""photo crop | render for every crop camera in tools/qa/crops.json rendered in a QA round dir. usage: cropsheet.py qa_dir"""
import sys, os, json, re
from PIL import Image, ImageDraw, ImageOps
d = sys.argv[1]; J = json.load(open(os.path.join(os.path.dirname(__file__), "crops.json")))
for k, c in J["cameras"].items():
    rp = os.path.join(d, "raw", k + ".png")
    if not os.path.exists(rp): continue
    m = re.search(r"of (IMG_\d+) \(([^)]*)\)", c["note"]); key = m.group(1); box = [float(v) for v in m.group(2).split(",")]
    p = ImageOps.exif_transpose(Image.open(f"/mnt/project-files/sfo_club/ref/full/{key}.jpeg")).convert("RGB"); W, H = p.size
    p = p.crop((int(box[0]*W), int(box[1]*H), int(box[2]*W), int(box[3]*H)))
    r = Image.open(rp).convert("RGB"); h = 480; s = h / r.height; r = r.resize((int(r.width*s), h), Image.LANCZOS); p = p.resize(r.size, Image.LANCZOS)
    o = Image.new("RGB", (r.width*2 + 6, h + 18), (15, 15, 15)); o.paste(p, (0, 18)); o.paste(r, (r.width + 6, 18))
    dr = ImageDraw.Draw(o); dr.text((4, 3), f"photo {key} crop", fill=(255, 230, 80)); dr.text((r.width + 10, 3), f"SDF {k}", fill=(255, 230, 80))
    o.save(os.path.join(d, k + ".jpg"), quality=88); print("crop sheet", k)
