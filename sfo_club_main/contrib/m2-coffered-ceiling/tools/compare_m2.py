"""Photo | render sheets for M2 (system python3 + PIL).
python3 tools/compare_m2.py <ref_dir_with_full_jpegs> <render_dir> <out_dir>"""
import os
import sys
from PIL import Image, ImageDraw

ref, ren, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)
H = 720
# (sheet name, photo, crop box as fractions (l, t, r, b), render)
PAIRS = [
    ("compare_hero_4988", "IMG_4988.jpeg", (0.20, 0.18, 0.90, 0.70), "m2_hero.png"),
    ("compare_wide_4988", "IMG_4988.jpeg", (0.0, 0.0, 1.0, 1.0), "m2_match4988.png"),
    ("compare_column_4990", "IMG_4990.jpeg", (0.0, 0.0, 0.75, 0.55), "m2_column.png"),
    ("compare_wide_4989", "IMG_4989.jpeg", (0.0, 0.0, 1.0, 0.75), "m2_context.png"),
]


def fit(im, h):
    return im.resize((int(im.width * h / im.height), h), Image.LANCZOS)


for name, ph, (l, t, r, b), rn in PAIRS:
    p = os.path.join(ref, ph)
    q = os.path.join(ren, rn)
    if not (os.path.exists(p) and os.path.exists(q)):
        print("skip", name)
        continue
    a = Image.open(p).convert("RGB")
    W, Hh = a.size
    a = fit(a.crop((int(l * W), int(t * Hh), int(r * W), int(b * Hh))), H)
    c = fit(Image.open(q).convert("RGB"), H)
    sheet = Image.new("RGB", (a.width + c.width + 12, H + 34), (20, 20, 20))
    sheet.paste(a, (0, 34))
    sheet.paste(c, (a.width + 12, 34))
    d = ImageDraw.Draw(sheet)
    d.text((8, 10), f"photo {ph}", fill=(230, 230, 230))
    d.text((a.width + 20, 10), f"render {rn} (M2 coffered ceiling, context stubs only)", fill=(230, 230, 230))
    sheet.save(os.path.join(out, name + ".jpg"), quality=88)
    print("wrote", name)

# macro sheet
ms = [os.path.join(ren, f) for f in ("m2_macro.png", "m2_leds.png") if os.path.exists(os.path.join(ren, f))]
if ms:
    ims = [fit(Image.open(m).convert("RGB"), H) for m in ms]
    sheet = Image.new("RGB", (sum(i.width for i in ims) + 12 * (len(ims) - 1), H), (20, 20, 20))
    x = 0
    for i in ims:
        sheet.paste(i, (x, 0))
        x += i.width + 12
    sheet.save(os.path.join(out, "macro_sheet.jpg"), quality=88)
    print("wrote macro_sheet")
