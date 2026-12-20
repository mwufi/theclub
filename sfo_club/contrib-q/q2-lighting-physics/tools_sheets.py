"""Q2 comparison sheets (system python3 + PIL + numpy): photo | before (current library) | after (Q2 physical)."""
import sys, json, math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
REF, BEFORE, AFTER, OUT = sys.argv[1:5]
os.makedirs(OUT, exist_ok=True)
try:
    F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
    FS = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
except Exception:
    F = FS = ImageFont.load_default()


def row(key, H=600):
    ims = []
    for path, lab in ((f"{REF}/IMG_{key}.jpeg", f"photo IMG_{key}"), (f"{BEFORE}/render_{key}.png", "before: lighting.py preset + grazers + fill"),
                      (f"{AFTER}/render_{key}.png", "after: Q2 physical rig, calibrated")):
        if not os.path.exists(path):
            continue
        im = Image.open(path).convert("RGB")
        im = im.resize((int(im.width * H / im.height), H), Image.LANCZOS)
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, im.width, 30], fill=(0, 0, 0))
        d.text((8, 4), lab, font=FS, fill=(255, 255, 255))
        ims.append(im)
    W = sum(i.width for i in ims) + 8 * (len(ims) - 1)
    out = Image.new("RGB", (W, H), (255, 255, 255))
    x = 0
    for i in ims:
        out.paste(i, (x, 0)); x += i.width + 8
    return out


keys = sys.argv[5].split(",")
rows = [row(k) for k in keys]
W = max(r.width for r in rows)
sheet = Image.new("RGB", (W, sum(r.height for r in rows) + 8 * (len(rows) - 1)), (255, 255, 255))
y = 0
for r in rows:
    sheet.paste(r, (0, y)); y += r.height + 8
sheet.save(f"{OUT}/q2_before_after_vs_photo.jpg", quality=90)
for k, r in zip(keys, rows):
    r.save(f"{OUT}/compare_{k}.jpg", quality=90)
print("sheet", sheet.size)

# lux plan
lp = f"{AFTER}/lux.npy"
if os.path.exists(lp):
    lux = np.load(lp)
    ext = json.load(open(f"{AFTER}/lux.json"))["extent"]
    v = np.clip(np.log10(np.maximum(lux, 1)) / math.log10(1000), 0, 1)
    stops = np.array([[20, 20, 60], [40, 80, 160], [40, 170, 150], [230, 210, 60], [250, 120, 40], [255, 255, 255]], float)
    t = v * (len(stops) - 1)
    i0 = np.clip(t.astype(int), 0, len(stops) - 2)
    f = (t - i0)[..., None]
    rgb = (stops[i0] * (1 - f) + stops[i0 + 1] * f).astype(np.uint8)
    im = Image.fromarray(rgb).resize((lux.shape[1] * 3, lux.shape[0] * 3), Image.NEAREST)
    d = ImageDraw.Draw(im)
    s = im.width / (ext[1] - ext[0])
    for (x_, y_, lab) in [(0.9, 6.3, "desk 1"), (2.5, 6.3, "desk 2"), (4.0, 6.3, "desk 3"), (1.0, 1.2, "LVP floor"), (1.5, 4.8, "carpet"), (3.1, 4.35, "under downlight"), (5.9, 5.6, "credenza")]:
        px, py = int((x_ - ext[0]) * s), int((ext[3] - y_) * s)
        r_ = lux[int((ext[3] - y_) * lux.shape[0] / (ext[3] - ext[2])), int((x_ - ext[0]) * lux.shape[1] / (ext[1] - ext[0]))]
        d.text((px, py), f"{lab} {r_:.0f} lx", font=FS, fill=(0, 0, 0))
    bar = Image.new("RGB", (im.width, 60), (255, 255, 255))
    db = ImageDraw.Draw(bar)
    for xx in range(im.width):
        vv = xx / im.width * (len(stops) - 1)
        j = min(int(vv), len(stops) - 2); ff = vv - j
        db.line([(xx, 0), (xx, 25)], fill=tuple(int(c) for c in stops[j] * (1 - ff) + stops[j + 1] * ff))
    for L in (1, 3, 10, 30, 100, 300, 1000):
        xx = int(math.log10(L) / 3 * im.width)
        db.text((min(xx, im.width - 50), 30), f"{L} lx", font=FS, fill=(0, 0, 0))
    full = Image.new("RGB", (im.width, im.height + 60), (255, 255, 255))
    full.paste(im, (0, 0)); full.paste(bar, (0, im.height))
    full.save(f"{OUT}/lux_plan.png")
    print("lux mean", lux.mean(), "median", np.median(lux))

# IES polar
ip = "/tmp/ies.json"
if os.path.exists(ip):
    d = json.load(open(ip))
    S = 520
    im = Image.new("RGB", (S, S), (255, 255, 255))
    dr = ImageDraw.Draw(im)
    cx, cy, R = S // 2, 60, S - 120
    for fr in (0.25, 0.5, 0.75, 1.0):
        dr.arc([cx - R * fr, cy - R * fr, cx + R * fr, cy + R * fr], 0, 180, fill=(200, 200, 200))
    for a in range(0, 91, 15):
        for sg in (1, -1):
            dr.line([(cx, cy), (cx + sg * R * math.sin(math.radians(a)), cy + R * math.cos(math.radians(a)))], fill=(220, 220, 220))
    pts = []
    for th, r in zip(d["theta"], d["rel"]):
        if th <= 90:
            pts.append((th, r))
    poly = [(cx + R * r * math.sin(math.radians(t)), cy + R * r * math.cos(math.radians(t))) for t, r in pts]
    poly2 = [(cx - R * r * math.sin(math.radians(t)), cy + R * r * math.cos(math.radians(t))) for t, r in pts]
    dr.line(poly, fill=(200, 60, 30), width=3); dr.line(poly2, fill=(200, 60, 30), width=3)
    dr.text((10, 8), f"Simulated reflector downlight (Monte-Carlo, 400k rays): 1100 lm, peak {d['peak']:.0f} cd,", font=FS, fill=(0, 0, 0))
    dr.text((10, 28), f"beam {d['beam']:.0f} deg (50 %), cut-off 45 deg, efficiency {d['eff']*100:.0f} %", font=FS, fill=(0, 0, 0))
    im.save(f"{OUT}/downlight_candela_polar.png")
