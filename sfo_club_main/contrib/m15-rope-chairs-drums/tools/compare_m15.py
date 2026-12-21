"""Photo | render comparison sheets for M15. usage: python3 compare_m15.py REFDIR PUBDIR PREVIEWDIR"""
import sys
from PIL import Image, ImageDraw
REF, PUB, PV = sys.argv[1:4]


def crop(path, box, h):
    im = Image.open(path)
    s = im.size[0] / 1200 if box and max(box) <= 1200 else 1.0
    if box:
        im = im.crop(tuple(int(v * s) for v in box))
    return im.resize((int(im.size[0] * h / im.size[1]), h))


def row(ims, labels, out, h):
    W = sum(i.size[0] for i in ims) + 10 * (len(ims) - 1)
    s = Image.new("RGB", (W, h + 28), (20, 20, 20))
    d = ImageDraw.Draw(s)
    x = 0
    for im, lb in zip(ims, labels):
        s.paste(im, (x, 28))
        d.text((x + 6, 8), lb, fill=(230, 230, 230))
        x += im.size[0] + 10
    s.save(out, quality=90)


h = 600
row([crop(f"{REF}/IMG_4976.jpeg", (400, 480, 820, 690), h), crop(f"{PV}/m15_vignette.png", None, h)],
    ["IMG_4976 (crop)", "M15 vignette (fireplace, banquette, wall = stand-ins)"], f"{PV}/compare_4976.jpg", h)
p = Image.open(f"{PUB}/corgan/TheClubSFO_005_jpg.jpg")
w, hh = p.size
pc = p.crop((int(w * 0.57), int(hh * 0.55), int(w * 0.85), hh))
pc = pc.resize((int(pc.size[0] * h / pc.size[1]), h))
row([pc, crop(f"{PV}/m15_front34.png", (150, 180, 1000, 1000), h), crop(f"{PV}/m15_macro_weave.png", None, h)],
    ["TheClubSFO_005 (public photo, crop)", "M15 front 3/4", "M15 macro: loops + over/under lacing"],
    f"{PV}/compare_005.jpg", h)
row([crop(f"{REF}/IMG_4976.jpeg", (640, 590, 720, 680), h), crop(f"{REF}/IMG_4975.jpeg", (600, 560, 680, 650), h),
     crop(f"{PV}/m15_drum.png", None, h), crop(f"{PV}/m15_drum_macro.png", None, h)],
    ["IMG_4976 drum", "IMG_4975 drum", "M15 drum", "M15 drum macro"], f"{PV}/compare_drum.jpg", h)
print("ok")
