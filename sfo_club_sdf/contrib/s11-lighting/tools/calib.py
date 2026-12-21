"""Solve exposure (EV, stops) + white balance (kelvin, engine's Bradford WB) so the display of render regions matches the
same surfaces in the photo.  usage: calib.py render.f32 PHOTO  "rx0 rx1 ry0 ry1 : px0 px1 py0 py1" [more regions...]
(regions in tenths of width/height of render : photo)"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(__file__)); import look
from PIL import Image
a=look.load(sys.argv[1]); ph=sys.argv[2]; ph=ph if os.path.exists(ph) else f'/mnt/project-files/sfo_club/ref/{ph}.jpeg'
P=np.asarray(Image.open(ph).convert('RGB')).astype(np.float64)/255
def reg(x,x0,x1,y0,y1): h,w=x.shape[:2]; return x[int(y0/10*h):int(y1/10*h), int(x0/10*w):int(x1/10*w)].reshape(-1,3)
src=[]; tgt=[]
for r in sys.argv[3:]:
    A,B=r.split(':'); A=[float(v) for v in A.split()]; B=[float(v) for v in B.split()]
    src.append(np.median(reg(a,*A),0)); tgt.append(reg(P,*B).mean(0))
src=np.array(src); tgt=np.array(tgt)
best=None
for K in range(2600,7001,100):
    for ev in np.arange(-4,6,0.05):
        out=look.display_k(src[None],ev,K)[0]; e=np.sum((np.log(out+0.02)-np.log(tgt+0.02))**2)
        if best is None or e<best[0]: best=(e,K,ev,out)
e,K,ev,out=best
print('kelvin %d  EV %.2f  err %.4f'%(K,ev,e))
for t,o in zip(tgt,out): print(' photo',(t*255).round(0),' render',(o*255).round(0))
