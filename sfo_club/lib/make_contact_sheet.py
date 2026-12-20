"""Assemble previews/assets/*.png into a labelled contact sheet (system python3 with PIL).
Usage: python3 make_contact_sheet.py [out.png] [name ...]"""
import os
import sys
from PIL import Image, ImageDraw, ImageFont

LIB = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(LIB, "previews", "assets")
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(LIB, "previews", "assets_sheet.png")
order = sys.argv[2:]
if not order:
    try:
        import ast
        src = open(os.path.join(LIB, "assets.py")).read()
        i = src.index("BUILDERS = {")
        order = [l.split('"')[1] for l in src[i:src.index("}", i)].splitlines()[1:] if '"' in l]
    except Exception:
        order = sorted(f[:-4] for f in os.listdir(SRC) if f.endswith(".png"))
files = [(n, os.path.join(SRC, n + ".png")) for n in order if os.path.exists(os.path.join(SRC, n + ".png"))]
cols = 6
tile = 300
lab = 26
rows = (len(files) + cols - 1) // cols
sheet = Image.new("RGB", (cols * tile, rows * (tile + lab)), (30, 30, 30))
d = ImageDraw.Draw(sheet)
try:
    font = ImageFont.truetype("DejaVuSans.ttf", 15)
except Exception:
    font = ImageFont.load_default()
for i, (n, f) in enumerate(files):
    im = Image.open(f).convert("RGB").resize((tile, tile), Image.LANCZOS)
    x, y = (i % cols) * tile, (i // cols) * (tile + lab)
    sheet.paste(im, (x, y))
    d.text((x + 6, y + tile + 4), n, fill=(235, 235, 235), font=font)
sheet.save(out)
print("wrote", out, len(files), "tiles")
