"""Compose comparison sheets (system python3 + PIL): reference crop left, render right."""
from PIL import Image, ImageDraw
import os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
def fit(p, h):
    im = Image.open(p).convert("RGB"); return im.resize((int(im.width * h / im.height), h), Image.LANCZOS)
def row(ims, labels, gap=12):
    W = sum(i.width for i in ims) + gap * (len(ims) - 1); H = max(i.height for i in ims) + 28
    c = Image.new("RGB", (W, H), (255, 255, 255)); d = ImageDraw.Draw(c); x = 0
    for i, l in zip(ims, labels):
        c.paste(i, (x, 28)); d.text((x + 4, 6), l, fill=(0, 0, 0)); x += i.width + gap
    return c
for ref, ren, out, h in (("crop_4978_trough", "ledge_context", "compare_4978_trough", 420),
                         ("crop_4990_crown", "crown_context", "compare_4990_crown", 620),
                         ("crop_4979_box", "box_context", "compare_4979_box", 520),
                         ("crop_4979_buffet", "buffet", "compare_4979_buffet", 360)):
    if os.path.exists(f"previews/{ren}.png"):
        row([fit(f"ref_crops/{ref}.jpg", h), fit(f"previews/{ren}.png", h)],
            [f"photo {ref.split('_')[1]}", f"M20 render: {ren}"]).save(f"previews/{out}.jpg", quality=90)
if all(os.path.exists(f"previews/{v}.png") for v in ("ledge_hero", "macro")):
    row([fit("previews/ledge_hero.png", 560), fit("previews/macro.png", 560)], ["ledge_hero", "macro"]).save(
        "previews/hero_sheet.jpg", quality=90)
print("ok")
