#!/usr/bin/env python3
"""Compare two linear float renders (render.mjs --hdr / rt_render.mjs --hdr): mean ratio per channel, relative error.
   usage: hdrdiff.py a.f32 b.f32 [out_sheet.png a.png b.png]"""
import sys, numpy as np
def load(f):
    b=open(f,'rb').read(); i=b.index(b'\n'); W,H=map(int,b[:i].split()); return np.frombuffer(b[i+1:],np.float32).reshape(H,W,3)
a=load(sys.argv[1]); b=load(sys.argv[2])
la=a.mean(2); lb=b.mean(2)
print('mean A', a.reshape(-1,3).mean(0).round(3), 'mean B', b.reshape(-1,3).mean(0).round(3), 'ratio B/A', (b.reshape(-1,3).mean(0)/a.reshape(-1,3).mean(0)).round(3))
# blur both (PT is noisy) and compare
from PIL import Image, ImageFilter
def blur(x): return np.asarray(Image.fromarray(np.clip(x/ (np.percentile(la,99)+1e-6)*255/2,0,255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)),np.float32)
ba=blur(la); bb=blur(lb); m=ba>8
print('median luminance ratio B/A (blurred)', round(float(np.median(bb[m]/ba[m])),3), ' mean abs rel err', round(float(np.mean(np.abs(bb[m]-ba[m])/ba[m])),3))
if len(sys.argv)>3:
    r=np.clip(bb/np.maximum(ba,1)/2,0,1)  # 0.5 = equal
    heat=np.stack([np.clip((r-0.5)*4,0,1),np.full_like(r,0.15),np.clip((0.5-r)*4,0,1)],-1)
    A=Image.open(sys.argv[4]).convert('RGB'); B=Image.open(sys.argv[5]).convert('RGB'); Hm=Image.fromarray((heat*255).astype(np.uint8)).resize(A.size)
    s=Image.new('RGB',(A.width*3+16,A.height),(20,20,20)); s.paste(A,(0,0)); s.paste(B,(A.width+8,0)); s.paste(Hm,(2*A.width+16,0))
    from PIL import ImageDraw; d=ImageDraw.Draw(s)
    for i,t in enumerate(['path traced','realtime','ratio: red = RT brighter, blue = darker']): d.text((i*(A.width+8)+6,4),t,fill=(255,255,0))
    s.save(sys.argv[3]); print('wrote',sys.argv[3])
