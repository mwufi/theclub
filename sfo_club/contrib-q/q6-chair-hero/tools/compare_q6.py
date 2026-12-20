"""Q6 comparison sheet (system python3 + PIL). usage: python3 compare_q6.py FINALDIR REFDIR SIMPNG OUT"""
import sys
from PIL import Image, ImageDraw
F, REF, SIM, OUT = sys.argv[1:5]
W = 1800
def fit(im, w): return im.resize((w, int(im.height * w / im.width)))
def label(im, t):
    d = ImageDraw.Draw(im); d.rectangle((0, 0, 9 * len(t) + 12, 20), fill=(0, 0, 0)); d.text((6, 4), t, fill=(255, 220, 120)); return im
rows = []
r = Image.open(f"{REF}/IMG_4970.jpeg"); rw, rh = r.size
ref70 = r.crop((0, int(rh * 0.42), int(rw * 0.62), rh))
rows.append([label(fit(ref70, 600), "photo IMG_4970 (chairs)"), label(fit(Image.open(f"{F}/render_chairs_rear_v2.png"), 600), "before: v2 chair (room scene)"),
             label(fit(Image.open(f"{F}/render_chairs_rear_hero.png"), 600), "after: Q6 hero chair (room scene)")])
rows.append([label(fit(Image.open(f"{F}/render_4970_v2.png"), 600), "cam_4970 v2"), label(fit(Image.open(f"{F}/render_4970_hero.png"), 600), "cam_4970 hero"),
             label(fit(Image.open(f"{F}/render_chair_low_hero.png"), 600), "cam_chair_low hero (seeded tilt/swivel)")])
r = Image.open(f"{REF}/IMG_4965.jpeg"); rw, rh = r.size
h = Image.open(f"{F}/render_4965_hero.png"); hw_, hh = h.size
box = lambda w, hh_: (int(w * 0.45), int(hh_ * 0.58), w, hh_)
rows.append([label(fit(r.crop(box(rw, rh)), 900), "photo IMG_4965"), label(fit(h.crop(box(hw_, hh)), 900), "cam_4965 hero")])
studio = [Image.open(f"{F}/chair_hero_{v}.png") for v in ("front", "side", "rear", "macro_roll", "macro_seat", "macro_base")]
rows.append([label(fit(s, 600), "studio " + n) for s, n in zip(studio[:3], ("front", "side", "rear"))])
rows.append([label(fit(s, 600), "studio " + n) for s, n in zip(studio[3:], ("macro: roll end, pebble grain, wear", "macro: simulated welts + stitches", "macro: cast base, casters"))])
rows.append([label(fit(Image.open(SIM), 900), "sling simulation fields")])
H = sum(max(i.height for i in row) for row in rows)
S = Image.new("RGB", (W, H), (18, 18, 20)); y = 0
for row in rows:
    x = 0
    for im in row: S.paste(im, (x, y)); x += im.width
    y += max(i.height for i in row)
S.save(OUT, quality=88); print(S.size)
