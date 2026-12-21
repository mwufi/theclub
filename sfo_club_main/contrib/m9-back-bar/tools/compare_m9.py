"""compare_m9.py - photo crop | render side-by-side sheets for M9 (system python3 + PIL).
usage: python3 compare_m9.py <ref_dir> <render_dir> <out_dir>"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont, ImageOps

ref, rd, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)
F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
PAIRS = [  # (name, photo, crop box as fractions, render view)
    ("context", "IMG_4989.jpeg", (0.17, 0.43, 0.97, 0.83), "context"),
    ("hero_window_end", "IMG_4989.jpeg", (0.30, 0.50, 0.50, 0.70), "hero"),
    ("hero_taps_dispensers", "IMG_4989.jpeg", (0.42, 0.50, 0.68, 0.70), "hero2"),
    ("kitchen_end", "IMG_4991.jpeg", (0.0, 0.30, 0.21, 0.76), "right"),
    ("books_bottles", "IMG_4991.jpeg", (0.0, 0.33, 0.15, 0.66), "books"),
    ("macro_riser", "IMG_4992.jpeg", (0.82, 0.55, 1.0, 0.72), "macro"),
]
H = 720
for name, photo, box, view in PAIRS:
    p = os.path.join(ref, photo)
    r = os.path.join(rd, "render_%s.png" % view)
    if not (os.path.exists(p) and os.path.exists(r)):
        continue
    im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
    W0, H0 = im.size
    c = im.crop((int(box[0] * W0), int(box[1] * H0), int(box[2] * W0), int(box[3] * H0)))
    c = c.resize((max(1, int(c.width * H / c.height)), H), Image.LANCZOS)
    rr = Image.open(r).convert("RGB")
    rr = rr.resize((int(rr.width * H / rr.height), H), Image.LANCZOS)
    sheet = Image.new("RGB", (c.width + rr.width + 12, H + 40), (18, 18, 18))
    sheet.paste(c, (0, 40))
    sheet.paste(rr, (c.width + 12, 40))
    d = ImageDraw.Draw(sheet)
    d.text((10, 8), "photo %s (crop)" % photo, font=F, fill=(230, 230, 230))
    d.text((c.width + 22, 8), "M9 render: %s" % view, font=F, fill=(230, 230, 230))
    sheet.save(os.path.join(out, "compare_%s.jpg" % name), quality=90)
    print("compare", name)
