"""system python3 + PIL: draw loop_field.json as front elevation + plan."""
import json, sys
from PIL import Image, ImageDraw
d = json.load(open(sys.argv[1])); out = sys.argv[2]
S = 110; W = int(14 * S) + 80
im = Image.new("RGB", (W, 640), (16, 16, 18)); dr = ImageDraw.Draw(im)
zu = d["z_under"]
ox, oz = 40, 40
def E(x, z): return (ox + x * S, oz + (zu + 0.32 - z) * S)
dr.rectangle([E(0, zu + 0.30), E(13.5, zu)], fill=(110, 70, 40))
dr.line([E(0, 1.07), E(13.5, 1.07)], fill=(90, 90, 90), width=2)
dr.text(E(0.05, 1.12), "bar top 1.07 m", fill=(150, 150, 150))
for l in d["loops"]:
    P = l["P"]
    dr.line([E(p[0], p[2]) for p in P], fill=(255, 250, 230), width=3)
oy = 400
def Pn(x, y): return (ox + x * S, oy + (2.1 - y) * S)
dr.line([Pn(*p) for p in d["outline"]], fill=(150, 100, 60), width=3)
dr.line([Pn(0, 0), Pn(13.5, 0)], fill=(60, 110, 80), width=3)
for l in d["loops"]:
    P = l["P"]
    dr.line([Pn(p[0], p[1]) for p in P], fill=(255, 250, 230), width=2)
    for p in (P[0], P[-1]):
        dr.ellipse([Pn(p[0] - 0.02, p[1] + 0.02), Pn(p[0] + 0.02, p[1] - 0.02)], fill=(190, 190, 200))
dr.text((ox, 10), "M8 loop field, seed 8: front elevation (top) and plan (bottom), 1 m = %d px. Back-bar wall at the green line." % S, fill=(220, 220, 220))
im.save(out)
