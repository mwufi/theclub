"""Side-by-side sheets (system python3 + PIL): python3 tools/compare.py
context: IMG_4990 | render_context;  hero: IMG_4990 crop | render_hero (+ macro)."""
from PIL import Image, ImageDraw
H = "/home/user/m21"
REF = "/mnt/project-files/sfo_club_main/ref/full/IMG_4990.jpeg"
ref = Image.open(REF).convert("RGB")
W, Hh = ref.size


def label(im, text):
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 8 * len(text) + 16, 24], fill=(0, 0, 0))
    d.text((8, 6), text, fill=(255, 255, 255))
    return im


def sheet(pairs, out, h=720):
    ims = []
    for im, t in pairs:
        im = im.resize((int(im.width * h / im.height), h), Image.LANCZOS)
        ims.append(label(im, t))
    s = Image.new("RGB", (sum(i.width for i in ims) + 8 * (len(ims) - 1), h), (255, 255, 255))
    x = 0
    for i in ims:
        s.paste(i, (x, 0))
        x += i.width + 8
    s.save(out, quality=90)


ctx = Image.open(f"{H}/out/render_context.png").convert("RGB")
sheet([(ref, "photo IMG_4990"), (ctx, "M21 render, camera matched (proxy books + ferns)")], f"{H}/previews/m21_compare_context.jpg")
crop = ref.crop((int(W * 0.40), int(H and Hh * 0.47), int(W * 0.80), int(Hh * 0.92)))
hero = Image.open(f"{H}/out/render_hero.png").convert("RGB")
mac = Image.open(f"{H}/out/render_macro.png").convert("RGB")
sheet([(crop, "photo crop"), (hero, "M21 hero"), (mac, "M21 macro: mitres, reveals, inset back")], f"{H}/previews/m21_compare_hero.jpg", h=600)
