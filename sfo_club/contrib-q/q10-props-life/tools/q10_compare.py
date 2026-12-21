"""photo | before | after sheets for Q10.  python3 q10_compare.py REFDIR RENDERDIR OUTDIR"""
import sys, os
from PIL import Image, ImageOps, ImageDraw, ImageFont
REF, RD, OUT = sys.argv[1:4]
os.makedirs(OUT, exist_ok=True)
try:
    F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
except Exception:
    F = ImageFont.load_default()
CROPS = {  # detail views: reference crop box (on the EXIF-upright full-res photo)
    "q10_desk": ("IMG_4965", (1880, 1060, 2480, 1360)),
    "q10_bags": ("IMG_4964", (380, 1560, 1080, 2140)),
    "q10_wall": ("IMG_4970", (900, 380, 1500, 860)),
}
def lab(im, t):
    d = ImageDraw.Draw(im); d.rectangle((0, 0, 12 + 13 * len(t), 32), fill=(0, 0, 0)); d.text((6, 4), t, fill=(255, 255, 255), font=F)
    return im
def fit(im, h):
    return im.resize((int(im.width * h / im.height), h), Image.LANCZOS)
H = 560
for key in ("4964", "4965", "4970", "q10_desk", "q10_bags", "q10_wall"):
    b = os.path.join(RD, f"render_{key}_before.png"); a = os.path.join(RD, f"render_{key}_after.png")
    if not (os.path.exists(a) and os.path.exists(b)):
        print("skip", key); continue
    if key in CROPS:
        nm, box = CROPS[key]
        ph = ImageOps.exif_transpose(Image.open(os.path.join(REF, "full", nm + ".jpeg"))).convert("RGB").crop(box)
        plab = f"photo {nm[4:]} (crop)"
    else:
        ph = ImageOps.exif_transpose(Image.open(os.path.join(REF, f"IMG_{key}.jpeg"))).convert("RGB"); plab = f"photo {key}"
    ims = [lab(fit(ph, H), plab), lab(fit(Image.open(b).convert("RGB"), H), "before"), lab(fit(Image.open(a).convert("RGB"), H), "after (Q10)")]
    sheet = Image.new("RGB", (sum(i.width for i in ims) + 20, H), (20, 20, 20))
    x = 0
    for i in ims:
        sheet.paste(i, (x, 0)); x += i.width + 10
    sheet.save(os.path.join(OUT, f"q10_compare_{key}.jpg"), quality=90)
    print("sheet", key)
