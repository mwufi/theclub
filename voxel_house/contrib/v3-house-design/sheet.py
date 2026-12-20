"""Per-layer top-view sheet of layout/house.json (system python3 + PIL). python3 sheet.py house.json out.png"""
import json, math, sys
from PIL import Image, ImageDraw, ImageFont

COL = {"air": None, "oak_planks": (196, 152, 98), "dark_planks": (98, 66, 42), "oak_log": (140, 100, 60),
       "stone_rough": (128, 124, 116), "stone_smooth": (196, 190, 176), "stone_carved": (214, 200, 170),
       "brick": (160, 78, 58), "clay_tile": (190, 110, 70), "quartz": (236, 234, 228), "wool_white": (240, 240, 240),
       "wool_grey": (150, 150, 155), "glass": (150, 210, 235), "moss_block": (90, 120, 60), "leaves": (60, 110, 50),
       "packed_earth": (120, 90, 60), "iron": (40, 40, 44), "lantern": (255, 200, 90), "hearth": (255, 110, 30)}
SUB = {"stair": "/", "slab": "=", "pane": "|", "post": "+", "fence": "#"}


def main(src, out, cell=34):
    d = json.load(open(src))
    X, Y, Z = d["size"]
    pal = d["palette"]
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 11); big = ImageFont.truetype("DejaVuSans-Bold.ttf", 15)
    except OSError:
        font = big = ImageFont.load_default()
    pw, ph = X * cell + 20, Y * cell + 44
    cols = 5
    rows = math.ceil(Z / cols)
    legend_h = 120
    img = Image.new("RGB", (cols * pw, rows * ph + legend_h), (250, 249, 246))
    dr = ImageDraw.Draw(img)
    for k in range(Z):
        ox, oy = (k % cols) * pw + 10, (k // cols) * ph + 30
        dr.text((ox, oy - 24), f"k={k}  (z {k}..{k + 1} m)", fill=(20, 20, 20), font=big)
        for j in range(Y):
            for i in range(X):
                c = pal[d["layers"][k][j][i]]
                x0, y0 = ox + i * cell, oy + (Y - 1 - j) * cell        # +y up on the page
                col = COL.get(c, (255, 0, 255))
                if col:
                    dr.rectangle([x0, y0, x0 + cell - 1, y0 + cell - 1], fill=col)
                else:
                    dr.rectangle([x0, y0, x0 + cell - 1, y0 + cell - 1], outline=(225, 222, 215))
        for s in d["subblocks"]:
            i, j, kk = s["at"]
            if kk != k:
                continue
            x0, y0 = ox + i * cell, oy + (Y - 1 - j) * cell
            col = COL.get(s["block"], (255, 0, 255))
            dr.rectangle([x0 + 4, y0 + 4, x0 + cell - 5, y0 + cell - 5], fill=col, outline=(0, 0, 0))
            lab = SUB[s["type"]] + (s.get("facing", "")[-2:] if s["type"] == "stair" else "")
            dr.text((x0 + 7, y0 + 10), lab, fill=(0, 0, 0), font=font)
        for p in d["props"]:
            x, y, z = p["at"]
            if not (k <= z < k + 1) and not (abs(z - k) < 1e-6):
                continue
            px, py = ox + x * cell, oy + (Y - y) * cell
            blk = p["asset"].startswith("block_")
            r = 4
            dr.ellipse([px - r, py - r, px + r, py + r], fill=(30, 90, 200) if blk else (30, 150, 60))
            a = p["rot_z"]
            fx, fy = math.sin(a), -math.cos(a)                          # front direction
            dr.line([px, py, px + fx * 10, py - fy * 10], fill=(0, 0, 0), width=2)
        for L in d["lights"]:
            x, y, z = L["at"]
            if k <= z < k + 1:
                px, py = ox + x * cell, oy + (Y - y) * cell
                dr.regular_polygon((px, py, 6), 4, fill=(255, 170, 0), outline=(120, 60, 0))
        for c in d["cameras"]:
            x, y, z = c["loc"]
            if k <= z < k + 1:
                px, py = ox + x * cell, oy + (Y - y) * cell
                tx, ty = c["look_at"][0], c["look_at"][1]
                ex, ey = ox + tx * cell, oy + (Y - ty) * cell
                dr.line([px, py, ex, ey], fill=(220, 0, 60), width=1)
                dr.ellipse([px - 5, py - 5, px + 5, py + 5], fill=(220, 0, 60))
                dr.text((px + 6, py - 6), c["name"].replace("cam_", ""), fill=(220, 0, 60), font=font)
    # legend
    lx, ly = 10, rows * ph + 6
    used = sorted({pal[ch] for L in d["layers"] for r in L for ch in r} - {"air"}
                  | {s["block"] for s in d["subblocks"]})
    for n, name in enumerate(used):
        x0, y0 = lx + (n % 8) * 140, ly + (n // 8) * 20
        dr.rectangle([x0, y0, x0 + 14, y0 + 14], fill=COL[name])
        dr.text((x0 + 18, y0), name, fill=(0, 0, 0), font=font)
    y2 = ly + 50
    dr.text((lx, y2), "sub-blocks: / stair (+x = rises toward +x)   = slab   | pane   + post   # fence     "
            "green dot = library asset, blue dot = V4 block furniture (tick = front)     "
            "orange diamond = light     red = camera -> look_at", fill=(0, 0, 0), font=font)
    dr.text((lx, y2 + 18), "page up = +y (north). South (y=0) is the two-storey window wall. "
            "Props/lights/cameras are drawn on the layer that contains their z.", fill=(0, 0, 0), font=font)
    img.save(out)
    print("saved", out, img.size)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
