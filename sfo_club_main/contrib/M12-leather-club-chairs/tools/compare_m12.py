"""Side-by-side sheets: reference photo crop | render. system python3 (PIL)."""
import sys
from PIL import Image, ImageDraw
REF = "/mnt/project-files/sfo_club_main/ref/full/IMG_%s.jpeg"
OUT = "/home/claude/m12/out/"

def crop(n, box):
    im = Image.open(REF % n); W, H = im.size
    return im.crop((int(box[0] * W), int(box[1] * H), int(box[2] * W), int(box[3] * H)))

def pair(a, b, out, h=700, labels=("photo", "render")):
    a = a.resize((int(a.width * h / a.height), h)); b = b.resize((int(b.width * h / b.height), h))
    sh = Image.new("RGB", (a.width + b.width + 12, h + 34), (20, 20, 20))
    sh.paste(a, (0, 34)); sh.paste(b, (a.width + 12, 34))
    d = ImageDraw.Draw(sh)
    d.text((8, 10), labels[0], fill=(230, 230, 230)); d.text((a.width + 20, 10), labels[1], fill=(230, 230, 230))
    sh.save(out, quality=88)

pair(crop("4987", (0.36, 0.60, 0.86, 1.0)), Image.open(OUT + "render_row4987.png").convert("RGB"),
     OUT + "compare_4987_rows.jpg", labels=("IMG_4987 (crop)", "M12 club_chair_row, back-to-back rows"))
pair(crop("4996", (0.08, 0.62, 0.62, 1.0)), Image.open(OUT + "render_tub4996.png").convert("RGB"),
     OUT + "compare_4996_tub.jpg", labels=("IMG_4996 (crop)", "M12 tub_chair x3"))
pair(crop("4992", (0.0, 0.62, 0.42, 1.0)), Image.open(OUT + "render_hero.png").convert("RGB"),
     OUT + "compare_4992_hero.jpg", labels=("IMG_4992 (crop)", "M12 club_chair hero (taupe, sled)"))
pair(crop("4989", (0.0, 0.70, 0.62, 1.0)), Image.open(OUT + "render_lineup.png").convert("RGB"),
     OUT + "compare_4989_lineup.jpg", labels=("IMG_4989 (crop)", "M12 lineup: taupe/sled, camel/legs, cream, tan tub"))
print("ok")
