"""Q4 comparison sheets: photo | before | after (system python3 + PIL)."""
from PIL import Image, ImageDraw
import sys
R = "/tmp/q4f/"; REF = "/mnt/project-files/sfo_club/ref/"
out = sys.argv[1]
def lab(im, t):
    d = ImageDraw.Draw(im); d.rectangle((0, 0, 9 * len(t) + 16, 26), fill=(0, 0, 0)); d.text((8, 7), t, fill=(255, 255, 255)); return im
rows = [("IMG_4967.jpeg", "4967m"), ("IMG_4967.jpeg", "4967macro"), ("IMG_4965.jpeg", "4965")]
W, H = 800, 600
sheet = Image.new("RGB", (W * 3, H * len(rows)), (20, 20, 20))
for i, (ph, key) in enumerate(rows):
    p = Image.open(REF + ph).convert("RGB")
    if key == "4967macro":   # photo crop at the same scale as the macro camera
        w, h = p.size; p = p.crop((int(w * .3), int(h * .3), int(w * .62), int(h * .62)))
    sheet.paste(lab(p.resize((W, H)), "photo " + ph[4:8]), (0, i * H))
    for j, tag in enumerate(("before", "after")):
        try:
            im = Image.open(f"{R}render_{key}_{tag}.png").convert("RGB").resize((W, H))
        except FileNotFoundError:
            im = Image.new("RGB", (W, H))
        sheet.paste(lab(im, f"{tag}: {key}"), ((j + 1) * W, i * H))
sheet.save(out, quality=90)
