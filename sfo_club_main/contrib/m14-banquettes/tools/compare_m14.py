"""Photo crop | render sheets for M14. usage: python3 compare_m14.py REFDIR RENDERDIR OUTDIR (system python + PIL)"""
import os
import sys

from PIL import Image, ImageDraw

REF, REN, OUT = sys.argv[1:4]
H = 560
SHEETS = {
    "compare_mural_4996": [("IMG_4996.jpeg", (300, 1330, 2576, 1800), "photo IMG_4996"),
                           ("m14_green_ctx.png", None, "render: context"),
                           ("m14_green_hero.png", None, "render: hero"),
                           ("m14_green_macro.png", None, "render: macro")],
    "compare_fireplace_4978": [("IMG_4978.jpeg", (0, 1500, 2576, 1932), "photo IMG_4978"),
                               ("IMG_4976.jpeg", (700, 1050, 2200, 1450), "photo IMG_4976"),
                               ("m14_grey_ctx.png", None, "render: context"),
                               ("m14_grey_hero.png", None, "render: hero"),
                               ("m14_pillow_macro.png", None, "render: pillows"),
                               ("m14_pillow_studio.png", None, "render: velvet + knit")],
    "compare_window_4992": [("IMG_4992.jpeg", (0, 1250, 1000, 1700), "photo IMG_4992"),
                            ("m14_sofa_ctx.png", None, "render: island"),
                            ("m14_sofa_hero.png", None, "render: hero")],
}
os.makedirs(OUT, exist_ok=True)
for name, items in SHEETS.items():
    tiles = []
    for f, box, label in items:
        p = os.path.join(REF if f.startswith("IMG") else REN, f)
        if not os.path.exists(p):
            continue
        im = Image.open(p).convert("RGB")
        if box:
            im = im.crop(box)
        im = im.resize((int(im.width * H / im.height), H), Image.LANCZOS)
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, 8 + 7 * len(label), 20), fill=(0, 0, 0))
        d.text((5, 4), label, fill=(255, 255, 255))
        tiles.append(im)
    # two rows if wide
    rows, row, w = [], [], 0
    for t in tiles:
        if w + t.width > 3000 and row:
            rows.append(row)
            row, w = [], 0
        row.append(t)
        w += t.width
    rows.append(row)
    W = max(sum(t.width for t in r) for r in rows)
    sheet = Image.new("RGB", (W, H * len(rows)), (20, 20, 20))
    for i, r in enumerate(rows):
        x = 0
        for t in r:
            sheet.paste(t, (x, i * H))
            x += t.width
    sheet.save(os.path.join(OUT, name + ".jpg"), quality=86)
    print(name, sheet.size)
