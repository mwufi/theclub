"""Compose preview sheets (system python3 + PIL)."""
from PIL import Image, ImageDraw
import os
os.chdir(os.path.join(os.path.dirname(__file__), ".."))
def fit(p, h):
    im = Image.open(p).convert("RGB"); return im.resize((int(im.width * h / im.height), h), Image.LANCZOS)
def row(ims, gap=12, label=None):
    W = sum(i.width for i in ims) + gap * (len(ims) - 1); H = max(i.height for i in ims)
    c = Image.new("RGB", (W, H), (255, 255, 255)); x = 0
    for i in ims: c.paste(i, (x, 0)); x += i.width + gap
    return c
H = 900
row([fit("ref/crop_4976.jpg" if os.path.exists("ref/crop_4976.jpg") else "previews/ref_crop_4976.jpg", H), fit("previews/context.png", H)]).save("previews/compare_4976.jpg", quality=90)
row([fit("previews/hero.png", H), fit("previews/fire_macro.png", int(H * 0.6))]).save("previews/hero_sheet.jpg", quality=90)
v = [f for f in ("var_s0_f1", "var_s0_f12", "var_s3_f1", "var_s7_f30") if os.path.exists(f"previews/{f}.png")]
if v:
    row([fit(f"previews/{f}.png", 300) for f in v], gap=6).save("previews/flame_variants.jpg", quality=90)
print("ok")
