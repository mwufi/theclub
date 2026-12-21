"""Photo crop | render side-by-side sheets (system python3 + PIL).
python3 tools/compare.py <ref_full_dir> <renders_dir> <out_dir>"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ref, rd, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)
F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
# (sheet, photo, crop as fractions of the full photo, render)
SHEETS = [
    ("compare_case", "IMG_4990.jpeg", (0.20, 0.45, 1.0, 1.0), "render_case.png"),
    ("compare_sfo", "IMG_4990.jpeg", (0.40, 0.58, 0.80, 0.78), "render_sfo.png"),
    ("compare_mid", "IMG_4990.jpeg", (0.23, 0.60, 0.62, 0.95), "render_mid.png"),
    ("compare_low", "IMG_4990.jpeg", (0.48, 0.70, 1.0, 1.0), "render_low.png"),
    ("compare_shelf", "IMG_4981.jpeg", (0.0, 0.25, 1.0, 0.60), "render_shelf.png"),
]
H = 720
for name, photo, (a, b, c, d), rend in SHEETS:
    p = os.path.join(ref, photo)
    if not os.path.exists(p):
        p = os.path.join(ref, "..", "..", "contrib", "m9-back-bar", "ref_extra", photo)
    rp = os.path.join(rd, rend)
    if not (os.path.exists(p) and os.path.exists(rp)):
        print("skip", name)
        continue
    im = Image.open(p)
    W0, H0 = im.size
    cr = im.crop((int(a * W0), int(b * H0), int(c * W0), int(d * H0)))
    r = Image.open(rp).convert("RGB")
    cr = cr.resize((int(cr.width * H / cr.height), H))
    r = r.resize((int(r.width * H / r.height), H))
    sheet = Image.new("RGB", (cr.width + r.width + 12, H + 40), (20, 20, 20))
    sheet.paste(cr, (0, 40))
    sheet.paste(r, (cr.width + 12, 40))
    d_ = ImageDraw.Draw(sheet)
    d_.text((10, 8), "photo %s (crop)" % photo, fill=(235, 235, 235), font=F)
    d_.text((cr.width + 22, 8), "M22 render: %s" % rend, fill=(235, 235, 235), font=F)
    sheet.save(os.path.join(out, name + ".jpg"), quality=88)
    print("wrote", name)
