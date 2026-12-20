"""photo | before | after sheets. usage: python3 wc_compare.py AFTER_DIR OUT_DIR views [before_dir] [crop]"""
import sys, os
from PIL import Image, ImageDraw
after, out, views = sys.argv[1], sys.argv[2], sys.argv[3].split(",")
before = sys.argv[4] if len(sys.argv) > 4 else "/mnt/project-files/sfo_club/renders/final"
os.makedirs(out, exist_ok=True)
for v in views:
    ims = [Image.open(f"/mnt/project-files/sfo_club/ref/IMG_{v}.jpeg"), Image.open(f"{before}/render_{v}.png"),
           Image.open(f"{after}/render_{v}.png")]
    H = 600
    ims = [im.convert("RGB").resize((int(im.width * H / im.height), H), Image.LANCZOS) for im in ims]
    S = Image.new("RGB", (sum(i.width for i in ims) + 20, H + 30), (255, 255, 255))
    x = 0
    d = ImageDraw.Draw(S)
    for im, lab in zip(ims, ["photo", "before (v1)", "after (Q3 woodcraft)"]):
        S.paste(im, (x, 30)); d.text((x + 8, 8), f"IMG_{v} {lab}", fill=(0, 0, 0)); x += im.width + 10
    S.save(f"{out}/compare_{v}.jpg", quality=90)
    print("wrote", v)
