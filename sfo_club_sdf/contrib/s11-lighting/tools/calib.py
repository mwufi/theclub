"""Solve exposure (EV) + white balance so the display of a render region matches the same surface in the photo.
usage: calib.py render.f32 PHOTO  rx0 rx1 ry0 ry1  px0 px1 py0 py1   (regions in tenths of width/height)"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(__file__)); import look
from PIL import Image
a=look.load(sys.argv[1]); ph=sys.argv[2]; ph=ph if os.path.exists(ph) else f'/mnt/project-files/sfo_club/ref/{ph}.jpeg'
P=np.asarray(Image.open(ph).convert('RGB')).astype(np.float64)/255
r=[float(x) for x in sys.argv[3:11]]
def reg(x,x0,x1,y0,y1): h,w=x.shape[:2]; return x[int(y0/10*h):int(y1/10*h), int(x0/10*w):int(x1/10*w)].reshape(-1,3).mean(0)
src=reg(a,*r[:4]).astype(np.float64); tgt=reg(P,*r[4:])
g=np.zeros(3)  # log2 gains per channel
for it in range(200):
    out=look.display(src[None,None,:],0,2**g)[0,0]
    g+=1.5*(np.log2(np.maximum(tgt,1e-4))-np.log2(np.maximum(out,1e-4)))*2.2/1.0*0.3
gains=2**g; Y=gains@[0.2126,0.7152,0.0722]
print('target',(tgt*255).round(1),'got',(look.display(src[None,None,:],0,gains)[0,0]*255).round(1))
print('EV %.3f  wb %s'%(np.log2(Y), np.round(gains/Y,4).tolist()))
