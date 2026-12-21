"""Side-by-side sheets of reference photo crops and M13 renders (system python3 with PIL).

usage: python3 compare_m13.py REF_DIR REF_PUBLIC_DIR RENDER_DIR OUT_DIR
"""
import os
import sys

from PIL import Image, ImageDraw

REF, PUB, RD, OUT = sys.argv[1:5]


def load(path, h):
    im = Image.open(path).convert("RGB")
    return im.resize((int(im.width * h / im.height), h), Image.LANCZOS)


def crop(path, box_frac):
    im = Image.open(path).convert("RGB")
    W, H = im.size
    x0, y0, x1, y1 = box_frac
    return im.crop((int(x0 * W), int(y0 * H), int(x1 * W), int(y1 * H)))


def sheet(name, tiles, h=520):
    ims = []
    for label, im in tiles:
        im = im.resize((int(im.width * h / im.height), h), Image.LANCZOS)
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, 8 + 7 * len(label), 18), fill=(0, 0, 0))
        d.text((4, 3), label, fill=(255, 255, 255))
        ims.append(im)
    W = sum(i.width for i in ims) + 8 * (len(ims) - 1)
    out = Image.new("RGB", (W, h), "white")
    x = 0
    for i in ims:
        out.paste(i, (x, 0))
        x += i.width + 8
    out.save(os.path.join(OUT, name), quality=90)


os.makedirs(OUT, exist_ok=True)
R = lambda n: Image.open(os.path.join(RD, f"m13_{n}.png")).convert("RGB")  # noqa: E731
# IMG_4986: the dining floor (chairs + marble dining table by the buffet)
sheet("compare_4986.jpg", [("IMG_4986 crop", crop(os.path.join(REF, "full/IMG_4986.jpeg"), (0.50, 0.50, 0.90, 0.86))),
                           ("M13 vignette", R("vig4986"))])
# public photo 006: bistro table + two green chairs, neutral light
sheet("compare_006.jpg", [("public 006 crop", crop(os.path.join(PUB, "corgan/TheClubSFO_006_jpg.jpg"), (0.84, 0.60, 1.0, 0.98))),
                          ("M13 vignette", R("vig006")), ("M13 chair", R("chair34").crop((150, 80, 650, 720)))])
# IMG_4996 + public 001: bistro tables by the banquette
sheet("compare_4996.jpg", [("IMG_4996 crop", crop(os.path.join(REF, "full/IMG_4996.jpeg"), (0.30, 0.80, 0.90, 1.0))),
                           ("M13 vignette", R("vig4996"))], h=420)
sheet("compare_001.jpg", [("public 001 crop", crop(os.path.join(PUB, "corgan/TheClubSFO_001_jpg.jpg"), (0.23, 0.56, 0.77, 0.86))),
                          ("M13 vignette", R("vig4996"))], h=420)
# hero close-ups
sheet("hero_sheet.jpg", [("set", R("hero")), ("edge", R("macro_edge")), ("card", R("macro_card")), ("leg", R("macro_leg"))],
      h=480)
print("ok")
