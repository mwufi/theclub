"""Q5 comparison sheets: before (v1 floors) | after (floors.py v2) | photo. System python + PIL.
usage: python3 q5_compare.py BEFORE_DIR AFTER_DIR REF_DIR OUT_DIR"""
import sys, os
from PIL import Image, ImageOps, ImageDraw
bd, ad, rf, od = sys.argv[1:5]
os.makedirs(od, exist_ok=True)


def lab(im, txt):
    d = ImageDraw.Draw(im); d.rectangle((0, 0, 9 * len(txt) + 12, 22), fill=(0, 0, 0)); d.text((6, 5), txt, fill=(255, 255, 255))
    return im


for key in ("4964", "4965"):
    b = Image.open(os.path.join(bd, f"render_{key}.png")).convert("RGB")
    a = Image.open(os.path.join(ad, f"render_{key}.png")).convert("RGB")
    p = ImageOps.exif_transpose(Image.open(os.path.join(rf, f"IMG_{key}.jpeg"))).convert("RGB").resize(a.size)
    W, H = a.size
    s = Image.new("RGB", (3 * W, H))
    for i, (im, t) in enumerate(((b, "before (v1 floors)"), (a, "after (Q5 floors.py)"), (p, f"photo IMG_{key}"))):
        s.paste(lab(im.copy(), t), (i * W, 0))
    s.save(os.path.join(od, f"q5_compare_{key}.jpg"), quality=90)
for key in ("floor_edge", "floor_macro"):
    b = Image.open(os.path.join(bd, f"render_{key}.png")).convert("RGB")
    a = Image.open(os.path.join(ad, f"render_{key}.png")).convert("RGB")
    W, H = a.size
    s = Image.new("RGB", (2 * W, H))
    s.paste(lab(b, "before (v1 floors)"), (0, 0)); s.paste(lab(a, "after (Q5 floors.py)"), (W, 0))
    s.save(os.path.join(od, f"q5_compare_{key}.jpg"), quality=90)
print("ok")
