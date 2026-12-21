"""photo crop | render, side by side (system python3 + PIL).
usage: python3 compare_m8.py <ref_dir> <render_dir> <out_dir>"""
import sys, os
from PIL import Image, ImageDraw
ref, ren, out = sys.argv[1:4]
PAIRS = [
    # (photo, crop box in the 2576x1932 original, render, label)
    ("IMG_4991.jpeg", (0, 250, 1500, 1375), "render_hero.png", "hero_4991"),
    ("IMG_4989.jpeg", (400, 450, 2376, 1932), "render_context.png", "context_4989"),
    ("IMG_4991.jpeg", (60, 380, 1000, 1085), "render_macro.png", "macro_4991"),
    ("IMG_4992.jpeg", (1100, 0, 2576, 1100), "render_side.png", "side_4992"),
    ("IMG_4991.jpeg", (40, 360, 560, 750), "render_detail.png", "detail_4991"),
]
H = 720
for ph, box, rn, lab in PAIRS:
    p, r = os.path.join(ref, ph), os.path.join(ren, rn)
    if not (os.path.exists(p) and os.path.exists(r)):
        continue
    a = Image.open(p).convert("RGB").crop(box)
    b = Image.open(r).convert("RGB")
    a = a.resize((int(a.width * H / a.height), H))
    b = b.resize((int(b.width * H / b.height), H))
    im = Image.new("RGB", (a.width + b.width + 12, H + 34), (20, 20, 20))
    im.paste(a, (0, 34)); im.paste(b, (a.width + 12, 34))
    d = ImageDraw.Draw(im)
    d.text((8, 10), f"photo {ph} (crop)", fill=(230, 230, 230))
    d.text((a.width + 20, 10), f"M8 render ({rn})", fill=(230, 230, 230))
    im.save(os.path.join(out, f"compare_{lab}.jpg"), quality=88)
    print("wrote", lab)
