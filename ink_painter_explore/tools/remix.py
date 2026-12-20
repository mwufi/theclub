"""Remixes of the ink painter: palettes, brush characters, imaginary trees, non-tree guides."""
import os, sys, numpy as np
from PIL import Image, ImageDraw, ImageFont
import inkprint as IP, inkprint_traced as T

OUT = sys.argv[1] if len(sys.argv) > 1 else "remixes"
os.makedirs(OUT, exist_ok=True)
S = 1400
REF = "/mnt/project-files/sfo_club/ref"
real = {n: IP.guide_from_image(f"rect_{n}.png", window=(0.105, 0.895)) for n in ("left", "middle", "right")}
seed = {"left": 3, "middle": 10, "right": 17}

def shape_guide(kind, res=512):
    im = Image.new("L", (res, res), 0); d = ImageDraw.Draw(im); c = res / 2
    if kind == "star":
        pts = [(c + (0.40 if i % 2 == 0 else 0.20) * res * np.cos(np.pi * i / 5 - np.pi / 2),
                c + (0.40 if i % 2 == 0 else 0.20) * res * np.sin(np.pi * i / 5 - np.pi / 2)) for i in range(10)]
        d.polygon(pts, fill=235)
    elif kind == "heart":
        t = np.linspace(0, 2 * np.pi, 400)
        x = 16 * np.sin(t) ** 3; y = 13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)
        d.polygon(list(zip(c + x * res / 42, c - y * res / 42 - res * 0.03)), fill=235)
    a = np.asarray(im, np.float32) / 255
    a = a * (0.8 + 0.2 * np.random.default_rng(0).random(a.shape))
    return IP._guide_dict(IP._blur(a, 2.0))

def mottled(g, seed, amt=0.7):
    """Procedural guides are uniformly inked; add low-frequency light/dark zones like a real inked log."""
    rng = np.random.default_rng(seed); d = g["density"]; n = d.shape[0]
    z = sum(np.asarray(Image.fromarray((rng.random((k, k)) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), np.float32) / 255 / (i + 1)
            for i, k in enumerate((4, 9, 20)))
    z = (z - z.min()) / (z.max() - z.min())
    return IP._guide_dict(d * (1 - amt + amt * z))

def photo_guide(path, box):
    im = Image.open(path).convert("L").crop(box)
    tmp = "/tmp/_guide.png"; im.save(tmp)
    return IP.guide_from_image(tmp, paper_pct=85, ink_pct=5, blur=2.5)

V = np.array
remixes = [
    # palettes on the real prints
    ("hanko", "Hanko vermilion", real["middle"], seed["middle"], dict(ink=V([0.70, 0.12, 0.08]), ink_wash=V([0.88, 0.52, 0.45]), paper_col=V([0.95, 0.92, 0.85]))),
    ("walnut", "Walnut ink / sepia", real["left"], seed["left"], dict(ink=V([0.20, 0.11, 0.05]), ink_wash=V([0.62, 0.48, 0.35]), paper_col=V([0.93, 0.88, 0.78]))),
    ("negative", "White ink on indigo", real["right"], seed["right"], dict(ink=V([0.95, 0.94, 0.90]), ink_wash=V([0.55, 0.60, 0.78]), paper_col=V([0.08, 0.10, 0.26]))),
    ("gilded", "Gold leaf on black", real["middle"], seed["middle"] + 1, dict(ink=V([0.92, 0.74, 0.36]), ink_wash=V([0.45, 0.36, 0.20]), paper_col=V([0.06, 0.06, 0.06]))),
    # brush characters
    ("wet", "Wet brush: 30 bristles, flooded", real["middle"], seed["middle"], dict(bristles=30, radial_strokes=200, ink_body=2.4, wash=0.0, guide_gamma=0.4, guide_floor=0.1)),
    ("bonedry", "Bone dry: 3 bristles, wild rings", real["middle"], seed["middle"], dict(bristles=3, ring_jitter=0.8, ink_body=0.75, radial_strokes=600, guide_gamma=1.6, ring_weight=0.7, wash=0.8)),
    ("storm", "Storm: 7,000 radial drags", real["left"], seed["left"], dict(radial_strokes=7000, radial_weight=0.9, ring_weight=0.6)),
    ("sparse", "Young tree: 28 rings", real["right"], seed["right"], dict(rings=28, bristles=14)),
    # imaginary trees
    ("oak1", "Imaginary tree #1 (procedural guide)", mottled(IP.procedural_guide(seed=1), 1), 1, {}),
    ("oak2", "Imaginary tree #2, few cracks", mottled(IP.procedural_guide(seed=7, cracks=2, gaps=1, wobble=0.05), 7), 7, dict(ink=V([0.10, 0.22, 0.16]), ink_wash=V([0.45, 0.58, 0.50]))),
    ("oak3", "Imaginary tree #3, split log", mottled(IP.procedural_guide(seed=42, cracks=9, gaps=4, wobble=0.16), 42, 0.85), 42, {}),
    ("oak4", "Imaginary tree #4, sapling", mottled(IP.procedural_guide(seed=5, radius=0.22, cracks=3), 5, 0.5), 5, dict(rings=24)),
    # non-tree guides
    ("star", "Star-shaped trunk", mottled(shape_guide("star"), 3, 0.5), 4, dict(ink=V([0.10, 0.12, 0.35]))),
    ("heart", "Heart-shaped trunk", mottled(shape_guide("heart"), 8, 0.5), 9, dict(ink=V([0.55, 0.06, 0.12]), ink_wash=V([0.85, 0.55, 0.60]))),
    ("lounge", "Guide = lounge photo IMG_4963", photo_guide(f"{REF}/IMG_4963.jpeg", (0, 0, 900, 900)) if os.path.exists(f"{REF}/IMG_4963.jpeg") else IP.procedural_guide(seed=11), 11, {}),
    ("stone", "Guide = stone tile photo IMG_4966", photo_guide(f"{REF}/IMG_4966.jpeg", (0, 0, 900, 900)) if os.path.exists(f"{REF}/IMG_4966.jpeg") else IP.procedural_guide(seed=12), 12, dict(ink=V([0.18, 0.16, 0.14]), ink_wash=V([0.6, 0.58, 0.55]))),
]
for key, title, g, sd, kw in remixes:
    p = f"{OUT}/{key}.png"
    if not os.path.exists(p):
        Image.fromarray(T.paint_tree_ring(g, size=S, seed=sd, **kw)).save(p)
    print("ok", key)

# contact sheet
P, pad, cap, cols = 400, 24, 44, 4
F = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-Medium.otf", 18)
H1 = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-SemiBold.otf", 40)
rows = (len(remixes) + cols - 1) // cols
W = cols * P + (cols + 1) * pad; H = 110 + rows * (P + cap + pad)
sh = Image.new("RGB", (W, H), (250, 249, 245)); d = ImageDraw.Draw(sh)
d.text((pad, 34), "Ink painter remixes", font=H1, fill=(20, 20, 30))
for i, (key, title, *_ ) in enumerate(remixes):
    r, c = divmod(i, cols); x = pad + c * (P + pad); y = 110 + r * (P + cap + pad)
    sh.paste(Image.open(f"{OUT}/{key}.png").resize((P, P), Image.LANCZOS), (x, y))
    d.text((x, y + P + 10), title, font=F, fill=(40, 40, 50))
sh.save(f"{OUT}/remix_sheet.png"); print("sheet")
