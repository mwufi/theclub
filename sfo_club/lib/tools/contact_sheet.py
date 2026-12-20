"""Assemble previews/mat_*.png into a labelled contact sheet. Run with system python3 (PIL)."""
import os, sys, json
from PIL import Image, ImageDraw, ImageFont
LIB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, LIB)
PV = os.path.join(LIB, "previews")
# NAMES without importing bpy
src = open(os.path.join(LIB, "materials.py")).read()
start = src.index("NAMES = [") + len("NAMES = ")
names = eval(src[start:src.index("]", start) + 1])
times = json.load(open(os.path.join(PV, "render_times.json"))) if os.path.exists(os.path.join(PV, "render_times.json")) else {}
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(PV, "materials_sheet.png")
tiles = [(n, os.path.join(PV, f"mat_{n}.png")) for n in names if os.path.exists(os.path.join(PV, f"mat_{n}.png"))]
w, h = Image.open(tiles[0][1]).size
cols = 6
rows = (len(tiles) + cols - 1) // cols
lab = 24
sheet = Image.new("RGB", (cols * w, rows * (h + lab)), (24, 24, 24))
d = ImageDraw.Draw(sheet)
try:
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
except Exception:
    font = ImageFont.load_default()
for i, (n, p) in enumerate(tiles):
    x, y = (i % cols) * w, (i // cols) * (h + lab)
    sheet.paste(Image.open(p).convert("RGB").resize((w, h)), (x, y))
    t = f"{n}  ({times.get(n, '?')}s)"
    d.text((x + 6, y + h + 4), t, fill=(235, 235, 235), font=font)
sheet.save(out)
print("wrote", out, sheet.size)
