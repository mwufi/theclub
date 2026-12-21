"""photo crop | render side-by-side sheets + item sheet (system python3 + PIL)."""
from PIL import Image, ImageOps, ImageDraw
import sys, os
OUT = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/m23/out"
REF = "/mnt/project-files/sfo_club_main/ref/full"


def crop(name, box):
    im = ImageOps.exif_transpose(Image.open(f"{REF}/{name}"))
    w, h = im.size
    return im.crop((int(w * box[0]), int(h * box[1]), int(w * box[2]), int(h * box[3])))


def pair(a, b, path, label_a, label_b, H=720):
    a = a.resize((int(a.width * H / a.height), H))
    b = b.resize((int(b.width * H / b.height), H))
    S = Image.new("RGB", (a.width + b.width + 12, H + 34), (20, 20, 20))
    S.paste(a, (0, 34)); S.paste(b, (a.width + 12, 34))
    d = ImageDraw.Draw(S)
    d.text((8, 10), label_a, fill=(230, 230, 230)); d.text((a.width + 20, 10), label_b, fill=(230, 230, 230))
    S.save(path, quality=90)


def matched(name, render, box, path, H=720):
    """full photo | full render (same solved camera), then the same crop of both, enlarged."""
    ph = ImageOps.exif_transpose(Image.open(f"{REF}/{name}"))
    rd = Image.open(render).convert("RGB")
    ph = ph.resize(rd.size)
    pair(ph, rd, path.replace(".jpg", "_full.jpg"), f"{name} (photo)", "M23 render, M0 solved camera", H=H)
    w, h = rd.size
    bx = (int(w * box[0]), int(h * box[1]), int(w * box[2]), int(h * box[3]))
    pair(ph.crop(bx), rd.crop(bx), path, f"{name} (crop)", "M23 render (same crop)", H=H)


matched("IMG_4986.jpeg", f"{OUT}/run_4986.png", (0.60, 0.42, 1.0, 0.88), f"{OUT}/m23_compare_4986.jpg")
matched("IMG_4979.jpeg", f"{OUT}/run_4979.png", (0.40, 0.60, 1.0, 0.86), f"{OUT}/m23_compare_4979.jpg")
pair(crop("IMG_4986.jpeg", (0.86, 0.55, 1.0, 0.80)), Image.open(f"{OUT}/run_hero.png"),
     f"{OUT}/m23_compare_hero.jpg", "IMG_4986 (crop, chafer end)", "M23 render: hero close-up")
items = sorted(f for f in os.listdir(OUT) if f.startswith(("c_", "d_")) and f.endswith(".png"))
ims = [Image.open(f"{OUT}/{f}").resize((450, 320)) for f in items]
S = Image.new("RGB", (900, 320 * ((len(ims) + 1) // 2)), (20, 20, 20))
for i, im in enumerate(ims):
    S.paste(im, ((i % 2) * 450, (i // 2) * 320))
S.save(f"{OUT}/items_sheet.jpg", quality=90)
print("ok", items)
