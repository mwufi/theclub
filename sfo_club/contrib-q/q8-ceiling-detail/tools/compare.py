"""ref | before | after sheets (system python3 + PIL)."""
import sys
from PIL import Image, ImageOps, ImageDraw
REF = "/mnt/project-files/sfo_club/ref/"
BEFORE = "/mnt/project-files/sfo_club/renders/final/"
A = "/root/work/final/"
def fit(im, h):
    return im.resize((int(im.width * h / im.height), h), Image.LANCZOS)
def sheet(items, out, h=760):
    ims = [fit(i, h) for i, _ in items]
    W = sum(i.width for i in ims) + 12 * (len(ims) - 1)
    s = Image.new("RGB", (W, h + 34), (20, 20, 20))
    d = ImageDraw.Draw(s)
    x = 0
    for im, (_, lab) in zip(ims, items):
        s.paste(im.convert("RGB"), (x, 34)); d.text((x + 8, 10), lab, fill=(235, 235, 235)); x += im.width + 12
    s.save(out, quality=90)
for k in ("4964", "4968"):
    sheet([(ImageOps.exif_transpose(Image.open(REF + f"IMG_{k}.jpeg")), f"photo IMG_{k}"),
           (Image.open(BEFORE + f"render_{k}.png"), "before (current library)"),
           (Image.open(A + f"{k}_q8.png"), "after: Q8 ceiling.py")], A + f"compare_{k}.jpg")
# close-up: photo crop vs ceil_up / diffuser / strobe
full = ImageOps.exif_transpose(Image.open(REF + "full/IMG_4964.jpeg"))
s = full.width / 900
crop = full.crop(tuple(int(v * s) for v in (0, 80, 400, 380)))
sheet([(crop, "photo IMG_4964 (crop, full res)"), (Image.open(A + "ceil_up_q8.png"), "Q8: same devices, close camera")],
      A + "compare_closeup.jpg", h=640)
sheet([(Image.open(A + "ceil_diffuser_q8.png"), "plaque diffuser + smoke detector + soffit"),
       (Image.open(A + "strobe_q8.png"), "speaker-strobe (FIRE, prismatic lens)")], A + "details.jpg", h=640)
