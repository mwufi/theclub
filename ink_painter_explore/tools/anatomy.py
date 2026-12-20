"""Anatomy poster: every stage of inkprint.paint_tree_ring for one print, side by side."""
import sys, numpy as np
from PIL import Image, ImageDraw, ImageFont
import inkprint as IP, inkprint_traced as T

name = sys.argv[1] if len(sys.argv) > 1 else "middle"
seed = {"left": 3, "middle": 10, "right": 17}[name]
out = sys.argv[2] if len(sys.argv) > 2 else f"anatomy_{name}.png"
S = 2048
P = 420  # panel px
F = lambda s, w="Regular": ImageFont.truetype(f"/usr/share/fonts/opentype/inter/Inter-{w}.otf", s)

g = IP.guide_from_image(f"rect_{name}.png", window=(0.105, 0.895))
rec = {}
def trace(ev, **k):
    if ev == "phase_end":
        rec[k["phase"]] = k["acc"].copy()
        if "ring_radii" in k: rec["t"] = k["ring_radii"].copy()
        if "layers" in k: rec["layers"] = {a: b.copy() for a, b in k["layers"].items()}; rec["G"] = k["G"]
    if ev == "final":
        rec.update(cov=k["cov"], dk=k["dk"], paper=k["paper"], tooth=k["tooth"])
final = T.paint_tree_ring(g, size=S, seed=seed, trace=trace)

PAPER = np.array([236, 234, 228]); INK = np.array([16, 18, 40])
def mono(a, invert=True, lo=0, hi=1):
    a = np.clip((a - lo) / (hi - lo), 0, 1)
    rgb = PAPER[None, None] * (1 - a[..., None]) + INK[None, None] * a[..., None] if invert else np.repeat(a[..., None] * 255, 3, 2)
    return Image.fromarray(rgb.astype(np.uint8))
def fit(im): return im.convert("RGB").resize((P, P), Image.LANCZOS)

cx, cy = g["center"]; R = g["radius"]; nb = len(R)
th = np.linspace(-np.pi, np.pi, nb, endpoint=False) + np.pi / nb

# 1 photo
photo = Image.open(f"rect_{name}.png").convert("RGB")
w, h = photo.size; a, b = 0.105, 0.895
p1 = fit(photo.crop((int(a * w), int(a * h), int(b * w), int(b * h))))
# 2 density guide
p2 = fit(mono(g["density"]))
# 3 shaped guide + outline + centre
p3 = fit(mono(rec["G"])); d = ImageDraw.Draw(p3)
pts = [((cx + R[i] * np.cos(th[i])) * P, (cy + R[i] * np.sin(th[i])) * P) for i in range(nb)]
d.line(pts + [pts[0]], fill=(214, 64, 48), width=3)
d.ellipse([cx * P - 6, cy * P - 6, cx * P + 6, cy * P + 6], fill=(214, 64, 48))
# 4 ring plan (radii as fraction of outline)
p4 = Image.new("RGB", (P, P), tuple(PAPER)); d = ImageDraw.Draw(p4)
for i, ti in enumerate(rec["t"]):
    c = tuple(int(x) for x in np.array([60, 90, 170]) * (1 - i / len(rec["t"])) + np.array([214, 64, 48]) * (i / len(rec["t"])))
    q = [((cx + ti * R[j] * np.cos(th[j])) * P, (cy + ti * R[j] * np.sin(th[j])) * P) for j in range(nb)]
    d.line(q + [q[0]], fill=c, width=1)
# 5-7 per-phase layers
L = rec["layers"]
p5, p6, p7 = (fit(mono(L[k])) for k in ("rings", "radial", "bark"))
# 8 colour-coded layers
cols = {"rings": np.array([40, 70, 160]), "radial": np.array([214, 120, 30]), "bark": np.array([200, 40, 50])}
img = np.ones((S, S, 3)) * PAPER
for k in ("radial", "rings", "bark"):
    a_ = np.clip(L[k], 0, 1)[..., None] * (0.55 if k == "radial" else 0.9)
    img = img * (1 - a_) + cols[k] * a_
p8 = fit(Image.fromarray(img.astype(np.uint8)))
# 9 blurred coverage
p9 = fit(mono(rec["cov"]))
# 10 strong ink vs wash map
m = rec["cov"] > 0.05
img = np.ones((S, S, 3)) * PAPER
img[m] = (INK * rec["dk"][..., None] + np.array([150, 170, 230]) * (1 - rec["dk"][..., None]))[m]
p10 = fit(Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)))
# 11 close-up of the final (bristle marks + paper tooth)
ys, xs = np.nonzero(rec["layers"]["bark"] > 0.5)
k = len(xs) // 3; zx, zy = int(xs[k]), int(ys[k])
z = 240; x0 = int(np.clip(zx - z // 2, 0, S - z)); y0 = int(np.clip(zy - z // 2, 0, S - z))
p11 = Image.fromarray(final[y0:y0 + z, x0:x0 + z]).resize((P, P), Image.LANCZOS)
# 12 final
p12 = fit(Image.fromarray(final))

panels = [
    (p1, "1  Photo of the print", "The real print, rectified to a square.\nOnly used as a guide; no pixels are copied."),
    (p2, "2  Ink-density guide", "Luminance -> density via percentiles,\nso glare counts as paper. Blurred 1.5 px."),
    (p3, "3  Shaped guide + outline", "Smoothstep 0.18..0.8. Red: bark outline R(θ),\n95th pct radius in 180 angular bins."),
    (p4, "4  Ring plan", "~100 rings, denser toward the bark (×1.35→0.7),\njittered ±35%, shared eccentric warp."),
    (p5, "5  Ring strokes", "Each ring = overlapping 0.25–1.2 rad strokes;\n9 bristles each, running dry along the stroke."),
    (p6, "6  Radial drag", "1,600 short outward dry-brush strokes\nthat streak across the rings."),
    (p7, "7  Bark stroke", "14 bristle passes on the outline, broken\nwherever the noisy ink load drops."),
    (p8, "8  All three, colour-coded", "Blue rings · orange radial drag · red bark.\nMax-composited (ink never stacks darker)."),
    (p9, "9  Ink body", "Coverage blurred to brush-mark scale\nand pushed ×1.35."),
    (p10, "10  Sumi vs. wash", "Dark: full-strength blue-black (dark guide,\nloaded bristle). Light blue: diluted wash."),
    (p11, "11  Close-up of the final", "Individual bristle tracks, dry-brush skips,\nand cotton-paper tooth showing through."),
    (p12, "12  Final", "Paper × (1 − ink) + ink colour × ink."),
]
cols_n, pad, cap = 4, 28, 92
rows = (len(panels) + cols_n - 1) // cols_n
W = cols_n * P + (cols_n + 1) * pad
H = 150 + rows * (P + cap + pad) + pad
sheet = Image.new("RGB", (W, H), (250, 249, 245)); d = ImageDraw.Draw(sheet)
d.text((pad, 34), f"How the ink paintings are made  ·  print_{name}", font=F(44, "SemiBold"), fill=(20, 20, 30))
d.text((pad, 94), "inkprint.paint_tree_ring: a photo guides where ink lands; every mark is a simulated brush stroke.", font=F(22), fill=(90, 90, 100))
for i, (im, t1, t2) in enumerate(panels):
    r, c = divmod(i, cols_n)
    x = pad + c * (P + pad); y = 150 + r * (P + cap + pad)
    sheet.paste(im, (x, y)); d.rectangle([x, y, x + P - 1, y + P - 1], outline=(215, 213, 205))
    d.text((x, y + P + 10), t1, font=F(20, "SemiBold"), fill=(20, 20, 30))
    d.multiline_text((x, y + P + 38), t2, font=F(15), fill=(95, 95, 105), spacing=4)
sheet.save(out)
print("wrote", out)
