"""Time-lapse of the painter: renders frames as strokes land, encodes an MP4.
usage: python3 timelapse.py middle out.mp4"""
import sys, os, subprocess, collections, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import inkprint as IP, inkprint_traced as T

name = sys.argv[1]; out = sys.argv[2]
seed = {"left": 3, "middle": 10, "right": 17}[name]
S, V = 2048, 1080          # paint size, video size
FR = {"rings": 210, "radial": 110, "bark": 24}
g = IP.guide_from_image(f"rect_{name}.png", window=(0.105, 0.895))

# pass 1: count stamp calls per phase
cnt = collections.Counter()
T.paint_tree_ring(g, size=S, seed=seed, trace=lambda ev, **k: cnt.update([k["phase"]]) if ev == "stroke" else None, snap_every=1)
every = {p: max(1, cnt[p] // FR[p]) for p in FR}
print(cnt, every)

fdir = f"/tmp/frames_{name}"; os.makedirs(fdir, exist_ok=True)
for f in os.listdir(fdir): os.remove(os.path.join(fdir, f))
rng = np.random.default_rng(1)
tooth = Image.fromarray((rng.normal(0.5, 0.15, (V // 2, V // 2)).clip(0, 1) * 255).astype(np.uint8)).resize((V, V), Image.BILINEAR)
tooth = np.asarray(tooth, np.float32) / 255 - 0.5
PAPER = IP.PAPER * (1 + 0.025 * tooth[..., None])
FONT = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-Medium.otf", 30)
LABEL = {"rings": "1 · ring strokes, laid centre → bark, 9 bristles each",
         "radial": "2 · radial drag: dry brush streaks across the rings",
         "bark": "3 · broken bark outline", "done": "finished print"}
state = {"i": 0, "n": collections.Counter()}

def small(a, r):
    im = Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8)).resize((V, V), Image.BOX)
    return np.asarray(im.filter(ImageFilter.GaussianBlur(r)), np.float32) / 255

def frame(acc, dark, phase, u=None, v=None):
    cov = np.clip(small(acc, 0.75) * 1.35, 0, 1)
    dk = np.clip(small(dark, 0.6) / np.maximum(cov, 1e-3), 0, 1)
    inkc = IP.INK * dk[..., None] + IP.INK_WASH * (1 - dk[..., None])
    c = np.clip(cov * (1 - 0.25 * tooth), 0, 1)[..., None]
    rgb = PAPER * (1 - c) + inkc * c
    im = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    if u is not None and len(u):            # the brush: where the last stroke landed
        k = max(1, len(u) // 60)
        for x, y in zip(u[::k] * V, v[::k] * V):
            d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(214, 64, 48))
    d.text((36, V - 64), LABEL[phase], font=FONT, fill=(60, 60, 75))
    im.save(f"{fdir}/{state['i']:05d}.jpg", quality=92); state["i"] += 1

def trace(ev, **k):
    if ev == "stroke":
        p = k["phase"]; state["n"][p] += 1
        if state["n"][p] % every[p] == 0:
            frame(k["acc"], k["dark"], p, k["u"], k["v"])
final = T.paint_tree_ring(g, size=S, seed=seed, trace=trace, snap_every=1)
last = Image.fromarray(final).resize((V, V), Image.LANCZOS)
d = ImageDraw.Draw(last); d.text((36, V - 64), LABEL["done"], font=FONT, fill=(60, 60, 75))
for _ in range(60):
    last.save(f"{fdir}/{state['i']:05d}.jpg", quality=92); state["i"] += 1
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30", "-i", f"{fdir}/%05d.jpg",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-movflags", "+faststart", out], check=True)
print("wrote", out, state["i"], "frames")
