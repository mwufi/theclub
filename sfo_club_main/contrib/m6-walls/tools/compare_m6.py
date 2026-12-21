"""compare_m6.py - side-by-side sheets: reference photo crop | M6 render. System python3 + PIL.

usage: python3 compare_m6.py <ref/full dir> <renders dir> <out dir>
"""
import os
import sys

from PIL import Image, ImageDraw, ImageOps

ref, rd, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)

# (sheet name, [(photo, crop box in the EXIF-upright full-res photo)], [renders])
SHEETS = [
    ("shimmer", [("IMG_4979", (0, 1650, 1000, 2250)), ("IMG_4985", (2050, 1150, 2576, 1500))],
     ["render_shimmer.png", "render_shimmer_macro.png"]),
    ("phone_rooms", [("IMG_4991", (1450, 780, 2300, 1500)), ("IMG_4985", (1480, 1230, 2300, 1650))],
     ["render_phone.png", "render_phone_macro.png"]),
    ("kitchen_doors", [("IMG_4991", (450, 850, 1120, 1420))], ["render_kitchen.png"]),
    ("fixtures", [("IMG_4985", (0, 1250, 600, 1650)), ("IMG_4979", (1050, 1700, 1932, 2300))],
     ["render_fixtures.png", "render_fixtures_macro.png"]),
    ("context_4979", [("IMG_4979", None)], ["render_ctx_4979.png"]),
    ("context_4985", [("IMG_4985", None)], ["render_ctx_4985.png"]),
    ("context_4991", [("IMG_4991", None)], ["render_ctx_4991.png"]),
]
H = 560


def fit(im, h=H):
    return im.resize((max(1, int(im.width * h / im.height)), h), Image.LANCZOS)


for name, crops, renders in SHEETS:
    tiles = []
    for img, box in crops:
        p = ImageOps.exif_transpose(Image.open(os.path.join(ref, img + ".jpeg"))).convert("RGB")
        tiles.append((fit(p.crop(box) if box else p), f"photo {img[4:]}"))
    for r in renders:
        fp = os.path.join(rd, r)
        if os.path.exists(fp):
            tiles.append((fit(Image.open(fp).convert("RGB")), "M6 render"))
    W = sum(t.width for t, _ in tiles) + 8 * (len(tiles) - 1)
    sheet = Image.new("RGB", (W, H + 28), (20, 20, 20))
    d = ImageDraw.Draw(sheet)
    x = 0
    for t, lab in tiles:
        sheet.paste(t, (x, 28))
        d.text((x + 6, 8), lab, fill=(230, 230, 230))
        x += t.width + 8
    sheet.save(os.path.join(out, f"compare_{name}.jpg"), quality=88)
    print("wrote", name)
