import sys, os
from PIL import Image, ImageDraw
d = sys.argv[1]; names = sys.argv[3:]; out = sys.argv[2]
ims = [Image.open(os.path.join(d, n + ".png")).convert("RGB") for n in names]
w, h = ims[0].size; cols = min(5, len(ims)); rows = (len(ims) + cols - 1) // cols
S = Image.new("RGB", (cols * w, rows * h + rows * 22), (20, 20, 20)); dr = ImageDraw.Draw(S)
for i, (n, im) in enumerate(zip(names, ims)):
    x, y = (i % cols) * w, (i // cols) * (h + 22)
    S.paste(im, (x, y)); dr.text((x + 6, y + h + 4), n, fill=(230, 230, 230))
S.save(out, quality=90)
