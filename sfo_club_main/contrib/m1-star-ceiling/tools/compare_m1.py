"""photo | render comparison sheets for M1 (system python3 + PIL).
python3 tools/compare_m1.py <ref_dir (sfo_club_main/ref)> <renders_dir> <out_dir>"""
import os
import sys

from PIL import Image, ImageDraw, ImageOps

ref, ren, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)


def photo(name, crop=None):
    full = os.path.join(ref, "full", name)
    im = ImageOps.exif_transpose(Image.open(full if os.path.exists(full) else os.path.join(ref, name)))
    if crop:
        W, H = im.size
        im = im.crop((int(crop[0] * W), int(crop[1] * H), int(crop[2] * W), int(crop[3] * H)))
    return im.convert("RGB")


PAIRS = {  # render -> (photo, crop as fractions or None, label)
    "4983": ("IMG_4983.jpeg", None, "IMG_4983 - looking up at night"),
    "4979": ("IMG_4979.jpeg", None, "IMG_4979 - the oval edge and soffit"),
    "4986": ("IMG_4986.jpeg", None, "IMG_4986 - toward the 2nd oval"),
    "hero": ("IMG_4979.jpeg", (0.45, 0.05, 0.95, 0.30), "IMG_4979 crop - joints, speaker, mirror holes"),
    "drum": ("IMG_4986.jpeg", (0.05, 0.45, 0.65, 0.62), "IMG_4986 crop - 2nd oval + drum"),
    "macro": ("IMG_4983.jpeg", (0.0, 0.0, 0.5, 0.2), "IMG_4983 crop - discs and crescents"),
    "edge": ("IMG_4986.jpeg", (0.55, 0.10, 1.0, 0.50), "IMG_4986 crop - rim, cove line, shadow gap"),
}
H = 760
sheets = []
for key, (ph, crop, label) in PAIRS.items():
    rp = os.path.join(ren, f"render_{key}.png")
    if not os.path.exists(rp):
        continue
    a = photo(ph, crop)
    b = Image.open(rp).convert("RGB")
    a = a.resize((int(a.width * H / a.height), H), Image.LANCZOS)
    b = b.resize((int(b.width * H / b.height), H), Image.LANCZOS)
    sheet = Image.new("RGB", (a.width + b.width + 12, H + 40), (18, 18, 18))
    sheet.paste(a, (0, 40))
    sheet.paste(b, (a.width + 12, 40))
    d = ImageDraw.Draw(sheet)
    d.text((10, 12), "PHOTO  " + label, fill=(230, 230, 230))
    d.text((a.width + 22, 12), f"RENDER  M1 star ceiling  ({key})", fill=(230, 230, 230))
    sheet.save(os.path.join(out, f"compare_{key}.jpg"), quality=88)
    sheets.append(sheet)
print("sheets:", len(sheets))
