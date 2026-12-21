"""M22 shelf objets: bake the ORIGINAL book spine + cover atlases (system python3 + PIL).

Every title, author and publisher mark here is invented. Run:
    python3 tools/make_textures.py <out_tex_dir>
Writes spines_atlas.png (+ spines.json) and covers_atlas.png (+ covers.json).
"""
import json
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "tex")
os.makedirs(OUT, exist_ok=True)

FD = "/usr/share/fonts/truetype/"
FONTS = {
    "serif": FD + "crosextra/Caladea-Regular.ttf",
    "serif_b": FD + "crosextra/Caladea-Bold.ttf",
    "serif_i": FD + "crosextra/Caladea-Italic.ttf",
    "sans": FD + "crosextra/Carlito-Regular.ttf",
    "sans_b": FD + "crosextra/Carlito-Bold.ttf",
    "dserif": FD + "dejavu/DejaVuSerif.ttf",
    "dsans_b": FD + "dejavu/DejaVuSans-Bold.ttf",
    "free_serif": FD + "freefont/FreeSerif.ttf",
    "free_serif_i": FD + "freefont/FreeSerifItalic.ttf",
    "free_sans": FD + "freefont/FreeSans.ttf",
    "lib_serif": FD + "liberation/LiberationSerif-Regular.ttf",
}

# Invented titles + authors. Two families: the curated "design shelf" of IMG_4990 (cream / sage / olive / black /
# oxblood), and the greige wrapped books of the curved shelf wall (IMG_4980-4982).
TITLES = [
    ("The Long Approach", "M. Ferrante-Hale"), ("Field Notes on Light", "J. Oduya"), ("Salt & Timber", "R. Ingersoll"),
    ("A House of Small Rooms", "E. Vantongeren"), ("Holding Pattern", "S. Achterberg"), ("The Quiet Runway", "L. Marchetti"),
    ("Paper Harbours", "D. Kwiatek"), ("Under the Fog Line", "A. Sorensen-Bay"), ("Grain and Grain", "T. Okonkwo"),
    ("Clay, Ash, Glaze", "H. Lindqvist"), ("The Mapmaker's Daughter", "C. Arrowood"), ("Ninety Bridges", "P. Delacroix-Shaw"),
    ("Coastal Botany", "N. Ferreira"), ("Valley of Echoes", "G. Whitcombe"), ("Midnight Departures", "K. Ishikawa-Reed"),
    ("The Patient Garden", "B. Holloway"), ("Stone Upon Stone", "F. Abernethy"), ("On Making Things", "Y. Castellano"),
    ("The Cartographer's Year", "W. Pembridge"), ("Weather of the Bay", "I. Novak"), ("A Field Guide to Moss", "O. Bergström"),
    ("Thread & Needle", "V. Achebe-Lunn"), ("Ladders of Smoke", "R. Takahashi"), ("Hearth", "M. Oyelaran"),
    ("Collected Small Hours", "J. Mbeki-Strand"), ("Iron, Glass, Air", "S. Varga"), ("The Lantern Keepers", "A. Quist"),
    ("North by Kitchen", "E. Dunmore"), ("Letters to a Gardener", "L. Fairweather"), ("Rivers Run Upward", "T. Halvorsen"),
    ("The Night Ferry", "D. Ostrowski"), ("Forty Kinds of Bread", "P. Antonelli-Ward"), ("Signal & Noise of Cities", "K. Rao"),
    ("Brass and Bone", "C. Eriksdottir"), ("The Weaver's Map", "H. Moreau"), ("Pacific Tables", "G. Nakamura-Cole"),
    ("Slow Architecture", "U. Brandt"), ("Coming Home Late", "N. Aldana"), ("Fog Country", "R. Whitlock"),
    ("Twelve Chairs", "B. Szabo"), ("The Orchard Book", "F. Lachance"), ("Light Years Below", "Z. Oyelowo"),
    ("Carving Water", "M. Dusseldorp"), ("Small Fires", "A. Kowalczyk"), ("Glass Houses", "S. Benedetti"),
    ("The Tide Tables", "W. Ashgrove"), ("Of Ferns and Feathers", "E. Rosales"), ("Cedar Year", "J. Thorvaldsen"),
    ("Departures Board", "L. Okafor"), ("The Kindness of Tables", "P. Rautio"), ("Kitchen Weather", "D. Albescu"),
    ("Low Tide Atlas", "C. Morrow"), ("The Blue Hour", "Y. Haddad"), ("Walls That Breathe", "T. Vasquez-Oyen"),
    ("Pocket Wilderness", "R. Mahlangu"), ("A Year in Clay", "G. Fontaine"), ("Tunnels & Towers", "H. Lindgren"),
    ("Gather", "S. Abara"), ("The Linen Room", "B. Calloway"), ("Second Breakfast", "K. Juhasz"),
    ("Brightwater", "M. Teague"), ("Notes from a Layover", "I. Petrov-Lane"), ("Inland", "A. Mwangi"),
    ("Wood, Wind, Wire", "E. Castellanos"),
]

# palettes (sRGB 0-255): cloth/paper body, ink
DESIGN = [  # IMG_4990
    ((232, 226, 210), (40, 38, 34)), ((240, 236, 226), (45, 50, 45)), ((222, 214, 192), (60, 52, 40)),
    ((150, 160, 128), (238, 234, 220)), ((104, 118, 86), (232, 226, 205)), ((78, 92, 64), (228, 214, 170)),
    ((62, 74, 58), (215, 205, 175)), ((40, 40, 38), (226, 218, 196)), ((28, 30, 32), (200, 170, 110)),
    ((120, 44, 40), (236, 226, 204)), ((150, 84, 58), (242, 232, 214)), ((196, 178, 140), (50, 44, 36)),
    ((172, 186, 170), (40, 50, 44)), ((245, 242, 236), (150, 50, 42)), ((210, 200, 176), (90, 40, 34)),
    ((88, 72, 56), (226, 206, 160)),
]
GREIGE = [  # IMG_4980-4982 wrapped books
    ((122, 116, 106), (232, 226, 214)), ((150, 144, 132), (40, 38, 34)), ((96, 92, 86), (222, 214, 196)),
    ((176, 168, 154), (54, 50, 46)), ((70, 66, 62), (206, 196, 176)), ((200, 192, 178), (70, 64, 58)),
    ((136, 124, 104), (238, 232, 220)), ((110, 104, 96), (210, 180, 120)),
]


def font(key, size):
    return ImageFont.truetype(FONTS[key], size)


def fit(draw, text, key, size, maxw):
    while size > 8:
        f = font(key, size)
        w = draw.textlength(text, font=f)
        if w <= maxw:
            return f
        size -= 2
    return font(key, 8)


def noise_tex(img, rng, amt=6):
    """Cloth/paper tooth: faint blotch + fibre noise baked in."""
    w, h = img.size
    n = Image.effect_noise((w // 4, h // 4), 40).resize((w, h), Image.BILINEAR)
    n = n.filter(ImageFilter.GaussianBlur(1.2))
    base = img.convert("RGB")
    return Image.blend(base, Image.merge("RGB", (n, n, n)), amt / 255.0 * 4).convert("RGB")


def spine(rng, w, h, title, author, pal, style, idx):
    """Horizontal canvas (h x w), text left->right; rotated afterwards so it reads top->bottom on the book."""
    body, ink = pal
    L, S = h, w  # long, short
    im = Image.new("RGB", (L, S), body)
    d = ImageDraw.Draw(im)
    tkey = rng.choice(["serif", "serif_b", "sans_b", "dserif", "free_serif", "lib_serif", "serif_i", "dsans_b"])
    caps = rng.random() < 0.55
    t = title.upper() if caps else title
    # bands / rules
    if style == 0:  # two thin rules at head and tail
        for x in (int(L * 0.06), int(L * 0.94)):
            d.rectangle([x - 3, int(S * 0.12), x + 3, int(S * 0.88)], fill=ink)
    elif style == 1:  # colour block for the author
        blk = tuple(int(c * 0.82) for c in body) if sum(body) > 380 else tuple(min(255, int(c * 1.3) + 12) for c in body)
        d.rectangle([int(L * 0.74), 0, L, S], fill=blk)
    elif style == 2:  # label panel
        d.rectangle([int(L * 0.10), int(S * 0.16), int(L * 0.70), int(S * 0.84)], outline=ink, width=3)
    tsize = int(S * rng.uniform(0.42, 0.56))
    fT = fit(d, t, tkey, tsize, L * (0.56 if style == 1 else 0.60))
    ty = S / 2
    x0 = L * (0.12 if style != 2 else 0.14)
    d.text((x0, ty), t, font=fT, fill=ink, anchor="lm")
    akey = rng.choice(["sans", "free_sans", "serif", "free_serif_i"])
    a = author.upper() if rng.random() < 0.6 else author
    fA = fit(d, a, akey, int(S * 0.30), L * 0.15)
    d.text((L * 0.855 if style != 1 else L * 0.865, ty), a, font=fA, fill=ink, anchor="mm")
    # tiny invented publisher mark at the tail: a dot, a ring or a little roof
    mx, my, r = L * 0.975, S / 2, S * 0.16
    m = idx % 3
    if m == 0:
        d.ellipse([mx - r, my - r, mx + r, my + r], fill=ink)
    elif m == 1:
        d.ellipse([mx - r, my - r, mx + r, my + r], outline=ink, width=3)
    else:
        d.polygon([(mx - r, my + r), (mx + r, my + r), (mx, my - r)], fill=ink)
    im = noise_tex(im, rng, 5)
    # rotate so the text runs top -> bottom with the book standing (spine cell is S wide, L tall)
    return im.rotate(-90, expand=True)


def cover(rng, w, h, title, author, pal, style):
    body, ink = pal
    im = Image.new("RGB", (w, h), body)
    d = ImageDraw.Draw(im)
    tkey = rng.choice(["serif", "serif_b", "dserif", "free_serif", "sans_b"])
    words = title.upper().split() if rng.random() < 0.6 else title.split()
    lines, cur = [], ""
    for wd in words:
        if len(cur) + len(wd) > 12 and cur:
            lines.append(cur)
            cur = wd
        else:
            cur = (cur + " " + wd).strip()
    lines.append(cur)
    if style == 0:  # centred title in a ruled frame
        d.rectangle([w * 0.08, h * 0.07, w * 0.92, h * 0.93], outline=ink, width=3)
        y = h * 0.30
    elif style == 1:  # title low-left, rule above
        d.rectangle([w * 0.1, h * 0.55, w * 0.9, h * 0.555], fill=ink)
        y = h * 0.60
    else:  # plain cloth with a small blind-stamped square
        d.rectangle([w * 0.42, h * 0.42, w * 0.58, h * 0.55], outline=tuple(int(c * 0.86) for c in body), width=4)
        return noise_tex(im, rng, 6)
    for ln in lines:
        f = fit(d, ln, tkey, int(h * 0.075), w * 0.76)
        d.text((w / 2 if style == 0 else w * 0.1, y), ln, font=f, fill=ink, anchor="mt" if style == 0 else "lt")
        y += h * 0.088
    fa = fit(d, author.upper(), "sans", int(h * 0.04), w * 0.7)
    d.text((w / 2 if style == 0 else w * 0.1, h * 0.84), author.upper(), font=fa, fill=ink,
           anchor="mt" if style == 0 else "lt")
    return noise_tex(im, rng, 6)


def main():
    rng = random.Random(22)
    SW, SH = 160, 1280          # spine cell (1:8)
    cols, rows = 32, 3
    atlas = Image.new("RGB", (SW * cols, SH * rows))
    cells = []
    n = cols * rows
    for i in range(n):
        title, author = TITLES[i % len(TITLES)]
        fam = "greige" if i >= 64 else "design"
        pal = (GREIGE if fam == "greige" else DESIGN)[rng.randrange(len(GREIGE if fam == "greige" else DESIGN))]
        style = rng.randrange(4)
        im = spine(rng, SW, SH, title, author, pal, style, i)
        c, r = i % cols, i // cols
        atlas.paste(im, (c * SW, r * SH))
        cells.append(dict(i=i, title=title, author=author, family=fam, body=pal[0], ink=pal[1],
                          u0=c / cols, u1=(c + 1) / cols, v0=1 - (r + 1) / rows, v1=1 - r / rows))
    atlas.save(os.path.join(OUT, "spines_atlas.png"))
    json.dump(dict(cols=cols, rows=rows, cells=cells), open(os.path.join(OUT, "spines.json"), "w"), indent=0)

    CW, CH = 512, 680
    ccols, crows = 8, 4
    catlas = Image.new("RGB", (CW * ccols, CH * crows))
    ccells = []
    for i in range(ccols * crows):
        # covers share the spine palette of the same index so a flat stack's top book matches its spine
        sc = cells[i if i < 24 else 64 + (i - 24)]
        im = cover(rng, CW, CH, sc["title"], sc["author"], (tuple(sc["body"]), tuple(sc["ink"])), rng.randrange(3))
        c, r = i % ccols, i // ccols
        catlas.paste(im, (c * CW, r * CH))
        ccells.append(dict(i=i, spine=sc["i"], u0=c / ccols, u1=(c + 1) / ccols, v0=1 - (r + 1) / crows,
                           v1=1 - r / crows))
    catlas.save(os.path.join(OUT, "covers_atlas.png"))
    json.dump(dict(cols=ccols, rows=crows, cells=ccells), open(os.path.join(OUT, "covers.json"), "w"), indent=0)
    print("ok", OUT)


if __name__ == "__main__":
    main()
