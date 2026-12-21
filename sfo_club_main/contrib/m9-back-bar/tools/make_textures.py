"""make_textures.py - M9 back bar: ORIGINAL 2D artwork baked once with PIL (system python3).

Writes into <out>/:
  labels_atlas.png   6 x 4 cells (512 x 320) of invented spirits / wine labels (fictional brands, no real marks)
  labels.json        per cell: background colour (for the shader-free fallbacks) + kind (spirit/wine/beer)
  spines_atlas.png   24 x 2 cells (96 x 768) of book spines with invented titles / authors
  spines.json        per spine: cloth colour (covers use it), foil colour
  tv_scores.png      1920 x 1080 generic sports graphic: standings table of an invented league
  tv_board.png       1920 x 1080 generic "tonight's matchups" board of invented team wordmarks
  pos_ui.png         800 x 600 generic point-of-sale order screen
  dispenser_ui.png   512 x 128 wine-dispenser price/volume strip

usage: python3 make_textures.py <out_dir> [seed]
"""
import json
import math
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FD = "/usr/share/fonts/truetype/"
FONTS = {
    "serif": FD + "dejavu/DejaVuSerif.ttf", "serif_b": FD + "dejavu/DejaVuSerif-Bold.ttf",
    "sans": FD + "dejavu/DejaVuSans.ttf", "sans_b": FD + "dejavu/DejaVuSans-Bold.ttf",
    "lserif": FD + "liberation/LiberationSerif-Regular.ttf", "lserif_b": FD + "liberation/LiberationSerif-Bold.ttf",
    "lserif_i": FD + "liberation/LiberationSerif-Italic.ttf", "lsans_b": FD + "liberation/LiberationSans-Bold.ttf",
    "lsans": FD + "liberation/LiberationSans-Regular.ttf", "fserif_bi": FD + "freefont/FreeSerifBoldItalic.ttf",
    "fsans_b": FD + "freefont/FreeSansBold.ttf", "mono": FD + "dejavu/DejaVuSansMono.ttf",
}


def F(key, size):
    try:
        return ImageFont.truetype(FONTS[key], size)
    except Exception:
        return ImageFont.load_default()


def ctext(d, xy, s, font, fill, anchor="mm", spacing=0):
    if spacing:
        # letter-spaced caps
        w = sum(d.textlength(c, font=font) for c in s) + spacing * (len(s) - 1)
        x = xy[0] - w / 2 if anchor[0] == "m" else xy[0]
        for c in s:
            d.text((x, xy[1]), c, font=font, fill=fill, anchor="l" + anchor[1])
            x += d.textlength(c, font=font) + spacing
    else:
        d.text(xy, s, font=font, fill=fill, anchor=anchor)


def fit(d, s, key, size, maxw):
    while size > 8:
        f = F(key, size)
        if d.textlength(s, font=f) <= maxw:
            return f
        size -= 2
    return F(key, 8)


# --------------------------------------------------------------------------------------------- labels
# Invented brand names. Checked to be generic word pairs, not real marks.
BRANDS = [
    ("FOGLINE", "DRY GIN", "spirit"), ("KESTREL HOLLOW", "STRAIGHT RYE", "spirit"),
    ("NINTH PIER", "LONDON DRY", "spirit"), ("SALTMARSH", "ISLAND MALT", "spirit"),
    ("VERDANCE", "AMARO ALPINO", "spirit"), ("HARROW & VINE", "BOURBON", "spirit"),
    ("COPPERWELL", "SMALL BATCH", "spirit"), ("ONDINE", "BLANC VERMOUTH", "spirit"),
    ("TIDEWATCH", "OVERPROOF RUM", "spirit"), ("CASA LOMBRA", "AGAVE BLANCO", "spirit"),
    ("GREYHAVEN", "VODKA", "spirit"), ("BRAMBLE & OAK", "APERITIVO", "spirit"),
    ("ALDER RIDGE", "PINOT NOIR", "wine"), ("SEACLIFF", "CHARDONNAY", "wine"),
    ("LOMA VERDE", "CABERNET", "wine"), ("WILLET BAY", "SAUV. BLANC", "wine"),
    ("PALE HERON", "ROSE", "wine"), ("NORTH FORK", "SYRAH", "wine"),
    ("MOSSWOOD", "BRUT", "wine"), ("COTE DU NORD", "BLANC", "wine"),
    ("HARBOR LIGHT", "PALE ALE", "beer"), ("FERRY YARD", "LAGER", "beer"),
    ("ORCHARD 9", "BITTERS", "spirit"), ("LAMPLIGHT", "CHERRY LIQUEUR", "spirit"),
]
LABEL_BG = ["f1ead8", "fbf8f1", "1b1b1d", "c9b48d", "2f4a3a", "7b1e22", "e6dcc3", "203047", "efe7d6", "d8c7a3",
            "f7f4ee", "3a2a20"]


def hexrgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def lum(c):
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def label(rng, i, W=512, H=320):
    name, kind, cat = BRANDS[i % len(BRANDS)]
    bg = hexrgb(rng.choice(LABEL_BG))
    dark = lum(bg) < 110
    ink = (236, 226, 200) if dark else rng.choice([(28, 26, 24), (60, 30, 24), (24, 40, 60), (30, 50, 38)])
    foil = rng.choice([(196, 160, 84), (178, 140, 70), (205, 205, 205), (150, 60, 40)])
    im = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(im)
    # paper tooth
    px = im.load()
    for _ in range(W * H // 18):
        x, y = rng.randrange(W), rng.randrange(H)
        k = rng.randint(-10, 10)
        c = px[x, y]
        px[x, y] = tuple(max(0, min(255, v + k)) for v in c)
    style = rng.randrange(4)
    m = 14
    if style in (0, 2):
        d.rectangle((m, m, W - m, H - m), outline=foil, width=3)
        d.rectangle((m + 8, m + 8, W - m - 8, H - m - 8), outline=ink, width=1)
    if style == 1:
        d.ellipse((W / 2 - 120, 30, W / 2 + 120, 270), outline=foil, width=4)
    if style == 3:
        d.rectangle((0, 0, W, 54), fill=foil)
        d.rectangle((0, H - 40, W, H), fill=ink)
    # emblem
    cx, cy = W / 2, 92
    e = rng.randrange(4)
    if e == 0:
        d.ellipse((cx - 34, cy - 34, cx + 34, cy + 34), outline=foil, width=3)
        d.polygon([(cx, cy - 22), (cx + 19, cy + 12), (cx - 19, cy + 12)], outline=ink, width=2)
    elif e == 1:
        d.polygon([(cx, cy - 34), (cx + 30, cy), (cx, cy + 34), (cx - 30, cy)], outline=foil, width=3)
        d.ellipse((cx - 8, cy - 8, cx + 8, cy + 8), fill=ink)
    elif e == 2:
        for k in range(12):
            a = k * math.pi / 6
            d.line((cx + 12 * math.cos(a), cy + 12 * math.sin(a), cx + 32 * math.cos(a), cy + 32 * math.sin(a)),
                   fill=foil, width=3)
    else:
        d.arc((cx - 40, cy - 30, cx + 40, cy + 50), 200, 340, fill=foil, width=4)
        d.line((cx - 30, cy + 10, cx + 30, cy + 10), fill=ink, width=2)
    ctext(d, (W / 2, 46 if style != 3 else 27), "EST. %d" % rng.randint(1868, 1996), F("sans", 16), ink if style != 3
          else bg, spacing=4)
    f = fit(d, name, rng.choice(["serif_b", "lserif_b", "fsans_b", "fserif_bi"]), 66, W - 70)
    ctext(d, (W / 2, 168), name, f, ink)
    d.line((W / 2 - 90, 206, W / 2 + 90, 206), fill=foil, width=2)
    ctext(d, (W / 2, 232), kind, F("sans_b", 26), foil if not dark else (226, 200, 140), spacing=3)
    ctext(d, (W / 2, 268), "%d%% ALC/VOL  -  %s ML" % (rng.choice([12, 13, 14, 40, 43, 45, 47, 24]),
                                                     rng.choice(["750", "700", "375"])),
          F("sans", 15), ink if style != 3 else bg)
    im = im.filter(ImageFilter.GaussianBlur(0.4))
    return im, bg, cat


# --------------------------------------------------------------------------------------------- spines
TITLES = ["The Salt Road", "Field Notes on Fog", "Atlas of Small Harbors", "A History of Ferries", "Cold Pastures",
          "The Lantern Year", "Coastal Gardens", "Of Wind and Copper", "Quiet Engines", "The Glass Orchard",
          "Night Ferry", "Notes from the Delta", "The Cartographer", "Low Tide", "Early Light", "Stone and Moss",
          "The Long Table", "Midnight Kitchen", "Islands", "The Last Lighthouse", "Paper Birds", "On Bridges",
          "The Weaver's Map", "Summer Fires", "The Orchard House", "Field Guide", "Common Ground", "Blue Hours",
          "Signal Hill", "Small Rooms", "The Ninth Wave", "Harbor Songs", "Grain", "Dust & Clay", "The Tidewater",
          "Collected Essays", "The Copper Pot", "Shorelines", "The Hollow Oak", "Pacific Light", "Fog Index",
          "Wild Fermentation Notes", "A Year of Bread", "Brick by Brick", "The Patient Garden", "North of Here",
          "Letters Home", "The Atlas"]
AUTHORS = ["M. ALDEN", "R. OKAFOR", "J. LINDQVIST", "S. MORENO", "T. HALE", "E. NAKAMURA", "C. BRANDT", "A. ROSSI",
           "P. KELLER", "L. ABERNATHY", "D. VOSS", "N. IBARRA", "K. ASHBY", "F. DUVAL", "H. QUINN", "B. SORENSEN"]
CLOTH = ["7b2420", "2f4a35", "1f2d44", "d8cfb8", "a67c45", "1c1c1e", "5a3624", "e9e2d0", "3e5a5a", "8a6a3a",
         "6d1c2a", "b9a27c", "263a2a", "c5b79a", "4a3b2e", "efe9dc", "8b8d7a", "2a2522"]


def spine(rng, i, W=96, H=768):
    cloth = hexrgb(rng.choice(CLOTH))
    dark = lum(cloth) < 120
    foil = rng.choice([(205, 170, 92), (214, 196, 150), (230, 228, 222), (30, 28, 26)] if dark else
                      [(40, 34, 30), (120, 30, 26), (30, 40, 60), (170, 135, 70)])
    im = Image.new("RGB", (W, H), cloth)
    d = ImageDraw.Draw(im)
    px = im.load()
    for _ in range(W * H // 10):
        x, y = rng.randrange(W), rng.randrange(H)
        k = rng.randint(-9, 9)
        c = px[x, y]
        px[x, y] = tuple(max(0, min(255, v + k)) for v in c)
    # raised bands / foil rules
    style = rng.randrange(4)
    if style in (0, 1):
        for y in (40, 52, H - 52, H - 40):
            d.rectangle((4, y, W - 4, y + 3), fill=foil)
    if style == 1:
        d.rectangle((6, 120, W - 6, 210), outline=foil, width=2)
    if style == 2:
        d.rectangle((0, 0, W, 70), fill=foil)
        d.rectangle((0, H - 70, W, H), fill=foil)
    # title: rotated (reads top-to-bottom, as US spines)
    title = TITLES[i % len(TITLES)]
    auth = rng.choice(AUTHORS)
    txt = Image.new("RGBA", (H, W), (0, 0, 0, 0))
    td = ImageDraw.Draw(txt)
    key = rng.choice(["serif_b", "lserif", "lserif_b", "sans_b", "lsans_b"])
    up = rng.random() < 0.5
    t = title.upper() if up else title
    f = fit(td, t, key, 44, H * 0.58)
    td.text((H * 0.40, W / 2), t, font=f, fill=foil + (255,), anchor="mm")
    fa = fit(td, auth, "sans", 22, H * 0.25)
    td.text((H * 0.82, W / 2), auth, font=fa, fill=foil + (255,), anchor="mm")
    txt = txt.rotate(-90, expand=True)
    im.paste(txt, (0, 0), txt)
    # shelf wear: darker top edge, faded
    for y in range(18):
        a = 1.0 - 0.25 * (1 - y / 18)
        for x in range(W):
            c = px[x, y]
            px[x, y] = tuple(int(v * a) for v in c)
    return im.filter(ImageFilter.GaussianBlur(0.35)), cloth, foil


# --------------------------------------------------------------------------------------------- screens
TEAMS = [("HBR", "HARBOR GULLS"), ("RDG", "RIDGE ELK"), ("SLT", "SALT FLATS"), ("FOG", "FOGHORNS"),
         ("CPR", "COPPER HAWKS"), ("MSA", "MESA RUNNERS"), ("TDW", "TIDEWATER"), ("NRD", "NORTH DRIFT"),
         ("PNE", "PINE RIVER"), ("ORE", "ORE CITY"), ("BLF", "BLUFF SHARKS"), ("CAN", "CANYON OWLS")]


def tv_scores(rng, W=1920, H=1080):
    im = Image.new("RGB", (W, H), (10, 18, 40))
    d = ImageDraw.Draw(im)
    for y in range(H):  # stadium-night gradient
        t = y / H
        d.line((0, y, W, y), fill=(int(14 + 30 * t), int(24 + 18 * t), int(60 + 40 * (1 - t))))
    for k in range(9):  # floodlight bokeh
        x, y, r = rng.randrange(W), rng.randrange(H // 3), rng.randint(40, 120)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(52, 62, 96))
    im = im.filter(ImageFilter.GaussianBlur(18))
    d = ImageDraw.Draw(im)
    # standings panel left
    x0, y0 = 120, 150
    d.rectangle((x0, y0, x0 + 760, y0 + 90), fill=(196, 32, 44))
    d.text((x0 + 30, y0 + 45), "COASTAL DIVISION", font=F("sans_b", 44), fill=(255, 255, 255), anchor="lm")
    rows = rng.sample(TEAMS, 8)
    for i, (ab, nm) in enumerate(rows):
        y = y0 + 110 + i * 92
        d.rectangle((x0, y, x0 + 760, y + 82), fill=(240, 242, 246) if i % 2 == 0 else (222, 226, 234))
        d.rectangle((x0, y, x0 + 90, y + 82), fill=[(196, 32, 44), (24, 60, 130), (30, 110, 70), (220, 150, 30)][i % 4])
        d.text((x0 + 45, y + 41), ab, font=F("sans_b", 30), fill=(255, 255, 255), anchor="mm")
        d.text((x0 + 115, y + 41), nm, font=F("sans_b", 36), fill=(20, 24, 34), anchor="lm")
        w, l = 12 - i - rng.randint(0, 1), 3 + i
        d.text((x0 + 730, y + 41), "%d-%d" % (w, l), font=F("sans_b", 38), fill=(20, 24, 34), anchor="rm")
    # right: abstract figure-free graphic - big score bug
    d.rounded_rectangle((1050, 300, 1800, 720), radius=24, fill=(18, 30, 64), outline=(240, 200, 80), width=6)
    a, b = rng.sample(TEAMS, 2)
    d.text((1230, 420), a[0], font=F("sans_b", 110), fill=(255, 255, 255), anchor="mm")
    d.text((1620, 420), b[0], font=F("sans_b", 110), fill=(255, 255, 255), anchor="mm")
    d.text((1230, 580), str(rng.randint(10, 31)), font=F("sans_b", 130), fill=(240, 200, 80), anchor="mm")
    d.text((1620, 580), str(rng.randint(3, 28)), font=F("sans_b", 130), fill=(240, 200, 80), anchor="mm")
    d.text((1425, 660), "FINAL", font=F("sans_b", 40), fill=(200, 210, 230), anchor="mm")
    # ticker
    d.rectangle((0, H - 110, W, H), fill=(14, 16, 22))
    d.rectangle((0, H - 110, 260, H), fill=(196, 32, 44))
    d.text((130, H - 55), "SCORES", font=F("sans_b", 40), fill=(255, 255, 255), anchor="mm")
    x = 300
    for _ in range(6):
        a, b = rng.sample(TEAMS, 2)
        s = "%s %d  %s %d" % (a[0], rng.randint(0, 35), b[0], rng.randint(0, 35))
        d.text((x, H - 55), s, font=F("sans_b", 36), fill=(235, 235, 235), anchor="lm")
        x += d.textlength(s, font=F("sans_b", 36)) + 80
    return im


def tv_board(rng, W=1920, H=1080):
    im = Image.new("RGB", (W, H), (22, 74, 190))
    d = ImageDraw.Draw(im)
    for y in range(H):
        t = y / H
        d.line((0, y, W, y), fill=(int(20 + 14 * t), int(66 + 30 * t), int(176 + 40 * t)))
    for k in range(40):  # soft diagonal light streaks
        x = rng.randrange(-400, W)
        d.line((x, 0, x + 500, H), fill=(40, 100, 220), width=rng.randint(2, 10))
    im = im.filter(ImageFilter.GaussianBlur(3))
    d = ImageDraw.Draw(im)
    d.text((W / 2, 110), "TONIGHT'S MATCHUPS", font=F("sans_b", 64), fill=(255, 255, 255), anchor="mm")
    names = [t[1] for t in TEAMS]
    rng.shuffle(names)
    keys = ["sans_b", "serif_b", "lsans_b", "fserif_bi", "lserif_b"]
    for r in range(3):
        for c in range(6):
            nm = names[(r * 6 + c) % len(names)]
            x, y = 190 + c * 308, 300 + r * 230
            d.ellipse((x - 26, y - 70, x + 26, y - 18), outline=(255, 255, 255), width=4)
            f = fit(d, nm, rng.choice(keys), 40, 280)
            d.text((x, y + 30), nm, font=f, fill=(255, 255, 255), anchor="mm")
    d.text((W / 2, H - 80), "KICKOFF 5:15 PM  -  ALL GAMES ON SCREEN 2", font=F("sans", 36), fill=(210, 225, 255),
           anchor="mm")
    return im


def pos_ui(rng, W=800, H=600):
    im = Image.new("RGB", (W, H), (236, 238, 240))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 60), fill=(32, 38, 48))
    d.text((20, 30), "BAR 2  -  TAB 14", font=F("sans_b", 26), fill=(255, 255, 255), anchor="lm")
    d.text((W - 20, 30), "7:42", font=F("sans_b", 26), fill=(255, 255, 255), anchor="rm")
    cols = [(46, 140, 110), (210, 120, 40), (60, 100, 180), (170, 60, 80), (120, 120, 130), (150, 120, 60)]
    items = ["DRAFT", "WINE", "COCKTAIL", "SPIRITS", "N/A BEV", "FOOD", "SIDES", "COFFEE", "MODS"]
    for i, it in enumerate(items):
        x, y = 20 + (i % 3) * 170, 80 + (i // 3) * 120
        d.rounded_rectangle((x, y, x + 158, y + 108), radius=10, fill=cols[i % len(cols)])
        d.text((x + 79, y + 54), it, font=F("sans_b", 22), fill=(255, 255, 255), anchor="mm")
    d.rectangle((540, 60, W, H), fill=(250, 250, 252))
    y = 90
    for k in range(6):
        d.text((560, y), rng.choice(["House Red", "Pale Ale", "Soda", "Gin & Tonic", "Fries", "Olives"]),
               font=F("sans", 20), fill=(30, 30, 30), anchor="lm")
        d.text((W - 20, y), "%d.00" % rng.randint(0, 16), font=F("sans", 20), fill=(30, 30, 30), anchor="rm")
        y += 40
    d.rounded_rectangle((560, H - 90, W - 20, H - 20), radius=10, fill=(46, 140, 110))
    d.text(((560 + W - 20) / 2, H - 55), "SEND", font=F("sans_b", 30), fill=(255, 255, 255), anchor="mm")
    return im


def dispenser_ui(rng, W=512, H=128):
    im = Image.new("RGB", (W, H), (8, 8, 10))
    d = ImageDraw.Draw(im)
    for k in range(4):
        x = 16 + k * 124
        d.rectangle((x, 16, x + 112, 112), outline=(70, 160, 220), width=2)
        d.text((x + 56, 44), ["1 oz", "3 oz", "5 oz", "TASTE"][k], font=F("sans_b", 22), fill=(200, 230, 255),
               anchor="mm")
        d.text((x + 56, 84), "%d" % rng.randint(4, 22), font=F("sans_b", 30), fill=(120, 220, 160), anchor="mm")
    return im


def main():
    out = sys.argv[1]
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 9
    os.makedirs(out, exist_ok=True)
    rng = random.Random(seed)
    # labels
    LW, LH, LC, LR = 512, 320, 6, 4
    atlas = Image.new("RGB", (LW * LC, LH * LR))
    meta = []
    for i in range(LC * LR):
        im, bg, cat = label(rng, i, LW, LH)
        atlas.paste(im, ((i % LC) * LW, (i // LC) * LH))
        meta.append(dict(i=i, name=BRANDS[i][0], kind=BRANDS[i][1], cat=cat, bg=bg))
    atlas.save(os.path.join(out, "labels_atlas.png"))
    json.dump(dict(cols=LC, rows=LR, cells=meta), open(os.path.join(out, "labels.json"), "w"), indent=1)
    # spines
    SW, SH, SC, SR = 96, 768, 24, 2
    atlas = Image.new("RGB", (SW * SC, SH * SR))
    meta = []
    for i in range(SC * SR):
        im, cloth, foil = spine(rng, i, SW, SH)
        atlas.paste(im, ((i % SC) * SW, (i // SC) * SH))
        meta.append(dict(i=i, cloth=cloth, foil=foil))
    atlas.save(os.path.join(out, "spines_atlas.png"))
    json.dump(dict(cols=SC, rows=SR, cells=meta), open(os.path.join(out, "spines.json"), "w"), indent=1)
    tv_scores(rng).save(os.path.join(out, "tv_scores.png"))
    tv_board(rng).save(os.path.join(out, "tv_board.png"))
    pos_ui(rng).save(os.path.join(out, "pos_ui.png"))
    dispenser_ui(rng).save(os.path.join(out, "dispenser_ui.png"))
    print("textures ->", out)


if __name__ == "__main__":
    main()
