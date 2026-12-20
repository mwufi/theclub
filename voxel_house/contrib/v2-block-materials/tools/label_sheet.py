"""System python3 + PIL: label the swatch sheet and build the close-up contact sheet."""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

V2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PV = os.path.join(V2, "previews")


def font(sz):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",):
        if os.path.exists(f):
            return ImageFont.truetype(f, sz)
    return ImageFont.load_default()


def label_sheet():
    im = Image.open(os.path.join(PV, "swatch_sheet_raw.png")).convert("RGB")
    lab = json.load(open(os.path.join(PV, "swatch_sheet_labels.json")))["labels"]
    d = ImageDraw.Draw(im)
    f = font(max(14, im.width // 90))
    for L in lab:
        tw = d.textlength(L["id"], font=f)
        x, y = L["x"] - tw / 2, L["y"] + 6
        d.rectangle((x - 4, y - 2, x + tw + 4, y + f.size + 4), fill=(20, 20, 20))
        d.text((x, y), L["id"], fill=(240, 240, 240), font=f)
    im.save(os.path.join(PV, "swatch_sheet.png"))


def close_sheet(ids):
    W = 480
    cols = 7
    rows = (len(ids) + cols - 1) // cols
    sh = Image.new("RGB", (cols * W, rows * (W + 28)), "white")
    d = ImageDraw.Draw(sh)
    f = font(20)
    for i, k in enumerate(ids):
        p = os.path.join(PV, "close", f"{k}.png")
        if not os.path.exists(p):
            continue
        im = Image.open(p).convert("RGB").resize((W, W))
        x, y = (i % cols) * W, (i // cols) * (W + 28)
        sh.paste(im, (x, y + 28))
        d.text((x + 6, y + 3), k, fill="black", font=f)
    sh.save(os.path.join(PV, "close_sheet.jpg"), quality=90)


if __name__ == "__main__":
    ids = ["oak_planks", "dark_planks", "oak_log", "oak_log_x", "plaster", "quartz",
           "stone_rough", "stone_smooth", "stone_carved", "brick", "clay_tile", "packed_earth",
           "wool_white", "wool_grey", "moss_block", "leaves", "glass", "iron",
           "hearth", "embers", "lantern", "window_frame"]
    if "sheet" in sys.argv[1:] or len(sys.argv) == 1:
        label_sheet()
    if "close" in sys.argv[1:] or len(sys.argv) == 1:
        close_sheet(ids)
