"""Side-by-side sheets (system python3 + PIL): photo crop | render."""
from PIL import Image, ImageDraw
import sys
REF = "/mnt/project-files/sfo_club_main/ref/full/IMG_4978.jpeg"
OUT = "/home/claude/m17/out"
def pair(ref_box, render, out, h=720, label=("IMG_4978 (photo)", "M17 render")):
    im = Image.open(REF)
    w, hh = im.size
    a = im.crop(tuple(int(v) for v in (ref_box[0]*w, ref_box[1]*hh, ref_box[2]*w, ref_box[3]*hh)))
    b = Image.open(render).convert("RGB")
    a = a.resize((int(a.width * h / a.height), h)); b = b.resize((int(b.width * h / b.height), h))
    s = Image.new("RGB", (a.width + b.width + 12, h + 34), (20, 20, 20))
    s.paste(a, (0, 34)); s.paste(b, (a.width + 12, 34))
    d = ImageDraw.Draw(s); d.text((8, 10), label[0], fill=(230, 230, 230)); d.text((a.width + 20, 10), label[1], fill=(230, 230, 230))
    s.save(out, quality=90)
pair((0.52, 0.30, 1.0, 0.80), f"{OUT}/render_context.png", f"{OUT}/m17_compare_context.jpg")
pair((0.84, 0.36, 1.0, 0.62), f"{OUT}/render_hero.png", f"{OUT}/m17_compare_hero.jpg")
