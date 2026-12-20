"""Side-by-side photo | render sheet. usage: python3 compare.py TAG OUT.jpg key1,key2,... [height]"""
import sys
from PIL import Image
tag, out, keys = sys.argv[1], sys.argv[2], sys.argv[3].split(",")
h = int(sys.argv[4]) if len(sys.argv) > 4 else 360
base = "/home/claude/sfo_club"
rows = []
for k in keys:
    ims = []
    for p in (f"{base}/ref/IMG_{k}.jpeg", f"{base}/renders/{tag}render_{k}.png" if tag.endswith("/") else f"{base}/renders/render_{k}{tag}.png"):
        try:
            i = Image.open(p).convert("RGB")
        except FileNotFoundError:
            i = Image.new("RGB", (h, h), "grey")
        ims.append(i.resize((int(i.width * h / i.height), h)))
    r = Image.new("RGB", (ims[0].width + ims[1].width + 8, h), "white")
    r.paste(ims[0], (0, 0)); r.paste(ims[1], (ims[0].width + 8, 0)); rows.append(r)
cols = 2 if len(rows) > 2 else 1
import math
nr = math.ceil(len(rows) / cols)
cw = max(r.width for r in rows)
s = Image.new("RGB", (cw * cols + 12 * (cols - 1), nr * (h + 8)), "white")
for i, r in enumerate(rows):
    s.paste(r, ((i % cols) * (cw + 12), (i // cols) * (h + 8)))
s.save(out, quality=86)
