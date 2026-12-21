"""Compose preview sheets (system python3 + PIL). Run after tools/batch.sh."""
from PIL import Image, ImageOps
import os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.makedirs("previews/ref", exist_ok=True)   # sheets with photo crops live under a ref/ dir: the public sync skips ref/
REF = "/mnt/project-files/sfo_club_main/ref/full"

def fit(im, h):
    if isinstance(im, str):
        im = Image.open(im)
    im = im.convert("RGB")
    return im.resize((max(1, int(im.width * h / im.height)), h), Image.LANCZOS)

def row(ims, gap=12):
    W = sum(i.width for i in ims) + gap * (len(ims) - 1); H = max(i.height for i in ims)
    c = Image.new("RGB", (W, H), (255, 255, 255)); x = 0
    for i in ims:
        c.paste(i, (x, 0)); x += i.width + gap
    return c

# 1) IMG_4978 vs the render through M0's IMG_4978 camera: same crop window on both
ph = ImageOps.exif_transpose(Image.open(f"{REF}/IMG_4978.jpeg"))
rd = Image.open("previews/ctx4978.png")
box = (0.33, 0.52, 0.48, 0.82)          # fractions of the frame around the mobile
def crop(im):
    W, H = im.size
    return im.crop((int(box[0] * W), int(box[1] * H), int(box[2] * W), int(box[3] * H)))
row([fit(ph, 700), fit(rd, 700)]).save("previews/ref/compare_4978_full.jpg", quality=88)
row([fit(crop(ph), 800), fit(crop(rd), 800)]).save("previews/ref/compare_4978.jpg", quality=90)
# 2) IMG_5039 crops vs the hero / ring
row([fit("ref/crop_5039_top.jpg", 1000), fit("previews/hero.png", 1000), fit("previews/ring.png", 600)]).save(
    "previews/ref/compare_5039.jpg", quality=88)
# 3) close-ups
row([fit("previews/macro.png", 900), fit("previews/studio.png", 900)]).save("previews/closeups.jpg", quality=90)
# 4) seed variants
v = [f"previews/var_seed{s}.png" for s in (1, 2, 3) if os.path.exists(f"previews/var_seed{s}.png")]
if v:
    row([fit("previews/hero.png", 500)] + [fit(p, 500) for p in v], gap=6).save("previews/seed_variants.jpg", quality=88)
print("ok")
