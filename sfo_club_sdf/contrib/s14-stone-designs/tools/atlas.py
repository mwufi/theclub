#!/usr/bin/env python3
"""Design atlas from the engine's own normals (render.mjs --mode 2 --hdr x.f32 on atlas.json, cam s14_atlas).
usage: atlas.py normals.f32 out.png   -- hillshade with light from upper left, labels per column/row."""
import sys, numpy as np
from PIL import Image, ImageDraw
raw = open(sys.argv[1],'rb').read(); nl = raw.index(b'\n'); W,H = map(int, raw[:nl].split())
n = np.frombuffer(raw[nl+1:], np.float32).reshape(H,W,3)*2-1          # world normals
# wall-local: x along the wall (+world x), up (+z), out of the wall (-world y)
loc = np.stack([n[...,0], n[...,2], -n[...,1]], -1)
L = np.array([-0.35, 0.75, 0.45]); L /= np.linalg.norm(L)
sh = np.clip((loc*L).sum(-1), 0, 1)
img = (np.clip(0.12 + 1.05*sh, 0, 1)**(1/1.6)*255).astype(np.uint8)
im = Image.fromarray(img).convert('RGB')
names = ["1 SHELF","2 LENS","3 WEDGE","4 CORNER","5 NOTCH","6 SAIL","7 DIAG","8 PLAIN","0 LIP"]
orients = ["as cut","mirror x","flip y","turn 180"]
# columns: tiles 1..9 span x 0.015..1.05; the camera sees 1.15 m centred on 0.5325
pad = 70; out = Image.new('RGB', (W+pad, H+30), (30,30,30)); out.paste(im, (pad, 30)); d = ImageDraw.Draw(out)
mpp = W/(2*1.5*np.tan(np.radians(21)))
for i,nm in enumerate(names):
    x0 = (0.015+0.115*i - 0.5325)*mpp + W/2 + pad
    d.text((x0+4, 8), nm, fill=(255,220,120))
for r in range(8):   # rows from z 0.10, 4.8 cm; image centre z 0.292, top row first
    zc = 0.10 + 0.048*(r+0.5); y = (0.292 - zc)*mpp + H/2 + 30
    d.text((4, y-5), orients[r%4], fill=(255,220,120))
out.save(sys.argv[2]); print('wrote', sys.argv[2])
