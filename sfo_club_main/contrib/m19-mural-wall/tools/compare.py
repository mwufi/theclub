"""Build the M19 preview sheets (system python3 + PIL). usage: python3 tools/compare.py <m19_dir> <ref_full_IMG_4996.jpeg>"""
import sys, os
from PIL import Image, ImageDraw
Image.MAX_IMAGE_PIXELS = None
D = sys.argv[1]; REF = sys.argv[2]
out = os.path.join(D, "previews"); os.makedirs(out, exist_ok=True)
ref = Image.open(REF).convert("RGB")


def side(a, b, path, label_a="render", label_b="IMG_4996"):
    h = 900
    a = a.resize((int(a.width * h / a.height), h), Image.LANCZOS)
    b = b.resize((int(b.width * h / b.height), h), Image.LANCZOS)
    c = Image.new("RGB", (a.width + b.width + 12, h + 40), (20, 20, 20))
    c.paste(a, (0, 40)); c.paste(b, (a.width + 12, 40))
    d = ImageDraw.Draw(c)
    d.text((10, 12), label_a, fill=(230, 230, 230)); d.text((a.width + 22, 12), label_b, fill=(230, 230, 230))
    c.save(path, quality=90)


r = lambda n: Image.open(os.path.join(D, "out", n)).convert("RGB")
side(r("render_context.png"), ref, os.path.join(out, "m19_compare_context.jpg"), "M19 render, camera fitted to IMG_4996")
side(r("render_hero.png"), ref.crop((1300, 500, 2576, 1460)), os.path.join(out, "m19_compare_hero.jpg"),
     "M19 hero (bird, peaks, downlight scallops)", "IMG_4996 crop")
tex = [f for f in os.listdir(os.path.join(D, "tex")) if f.endswith("_color.png")][0]
im = Image.open(os.path.join(D, "tex", tex)).convert("RGB")
im.resize((im.width // 4, im.height // 4), Image.LANCZOS).save(os.path.join(out, "mural_full_quarter.jpg"), quality=88)
side(im.crop((9400, 250, 10600, 1150)), ref.crop((1100, 700, 1900, 1300)), os.path.join(out, "m19_compare_linework.jpg"),
     "M19 texture 1:1 (1.25 mm/px)", "IMG_4996 crop (line style)")
side(r("render_macro.png"), ref.crop((1500, 800, 2100, 1250)), os.path.join(out, "m19_compare_macro.jpg"),
     "M19 macro (print + linen emboss + seam)", "IMG_4996 crop")
for n in ("render_context.png", "render_hero.png", "render_macro.png", "render_elev.png"):
    Image.open(os.path.join(D, "out", n)).convert("RGB").save(os.path.join(out, n.replace(".png", ".jpg")), quality=90)
print("ok")
