"""Compare sheets (system python3 + PIL): python3 make_sheets.py <out_dir> <ref_dir>"""
import sys, os
from PIL import Image, ImageDraw
O, REF = sys.argv[1], sys.argv[2]
def lab(im, t):
    d = ImageDraw.Draw(im); d.rectangle([0, 0, 9 * len(t) + 12, 22], fill=(0, 0, 0)); d.text((6, 5), t, fill=(255, 255, 255)); return im
# matched cameras: floor band (lower 48 %) photo | render
rows = []
for v in ["4975", "4986", "4991", "4992", "4976"]:
    f = os.path.join(O, f"final_cam_{v}.png")
    if not os.path.exists(f): continue
    a = Image.open(os.path.join(REF, f"IMG_{v}.jpeg")).convert("RGB").resize((1000, 750))
    b = Image.open(f).convert("RGB").resize((1000, 750))
    s = Image.new("RGB", (2000, 750)); s.paste(lab(a, f"photo IMG_{v}"), (0, 0)); s.paste(lab(b, "M5 floors, M0 camera, grey shell"), (1000, 0))
    s.save(os.path.join(O, f"cmp_{v}.jpg"), quality=88)
    rows.append(s.crop((0, 390, 2000, 750)))
if rows:
    sh = Image.new("RGB", (2000, 360 * len(rows))); [sh.paste(r, (0, 360 * i)) for i, r in enumerate(rows)]
    sh.resize((1400, int(1400 / 2000 * sh.height))).save(os.path.join(O, "m5_cams_sheet.jpg"), quality=85)
# close-ups vs photo crops
full = os.path.join(REF, "full")
crops = dict(hex_close=("IMG_4975.jpeg", (1450, 1550, 1900, 1932)), mosaic_end=("IMG_4991.jpeg", (850, 1450, 1700, 1932)),
             rug_edge=("IMG_4976.jpeg", (1100, 1500, 1900, 1932)), porcelain=("IMG_4975.jpeg", (1150, 1150, 1800, 1650)),
             hex_macro=("IMG_4986.jpeg", (2250, 1500, 2576, 1800)), mosaic_macro=("IMG_4992.jpeg", (1300, 1500, 1750, 1932)))
tiles = []
for v in ["hex_close", "hex_macro", "porcelain", "mosaic_end", "mosaic_macro", "rug_edge", "rug_macro"]:
    f = os.path.join(O, f"final_{v}.png")
    if not os.path.exists(f): continue
    r = Image.open(f).convert("RGB").resize((600, 450))
    if v in crops:
        img, bx = crops[v]; c = Image.open(os.path.join(full, img)).convert("RGB").crop(bx)
        c.thumbnail((600, 450)); cc = Image.new("RGB", (600, 450), (20, 20, 20)); cc.paste(c, ((600 - c.width) // 2, (450 - c.height) // 2))
        lab(cc, f"photo {img[4:8]}")
    else:
        cc = Image.new("RGB", (600, 450), (20, 20, 20)); lab(cc, "(no photo this close)")
    t = Image.new("RGB", (1200, 450)); t.paste(cc, (0, 0)); t.paste(lab(r, f"M5 {v}"), (600, 0)); tiles.append(t)
sh = Image.new("RGB", (2400, 450 * ((len(tiles) + 1) // 2)), (20, 20, 20))
for i, t in enumerate(tiles): sh.paste(t, ((i % 2) * 1200, (i // 2) * 450))
sh.save(os.path.join(O, "m5_sheet.jpg"), quality=86)
print("ok", len(rows), len(tiles))
