import numpy as np, sys, cv2
from PIL import Image, ImageOps, ImageDraw
# usage: rect.py img R.npy f plane(z|y|x) value  a0 a1 b0 b1 ppu out [step]
src,Rf,f,pl,val,a0,a1,b0,b1,ppu,out=sys.argv[1:12]; step=float(sys.argv[12]) if len(sys.argv)>12 else 0.5
f=float(f); val=float(val); a0,a1,b0,b1,ppu=map(float,(a0,a1,b0,b1,ppu))
img=np.array(ImageOps.exif_transpose(Image.open(src)).convert('RGB'))
H,W=img.shape[:2]; R=np.load(Rf)  # rows world axes in cam
K=np.array([[f,0,W/2],[0,f,H/2],[0,0,1]])
nA=int((a1-a0)*ppu); nB=int((b1-b0)*ppu)
A=np.linspace(a0,a1,nA); B=np.linspace(b1,b0,nB)  # B top = max
AA,BB=np.meshgrid(A,B)
if pl=='z': P=np.stack([AA,BB,np.full_like(AA,val)],-1)   # a=X,b=Y
elif pl=='y': P=np.stack([AA,np.full_like(AA,val),BB],-1) # a=X,b=Z
else: P=np.stack([np.full_like(AA,val),AA,BB],-1)        # a=Y,b=Z
cam=P@R   # world->cam: cam = R^T... rows of R are world axes in cam => cam = sum Pi*R[i]
p=cam@K.T; z=p[...,2]
u=(p[...,0]/z).astype(np.float32); v=(p[...,1]/z).astype(np.float32)
u[z<=0]=-1; v[z<=0]=-1
o=cv2.remap(img,u,v,cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)
im=Image.fromarray(o); d=ImageDraw.Draw(im)
k=np.ceil(a0/step)
while k*step<a1:
    x=(k*step-a0)*ppu; d.line([(x,0),(x,nB)],fill=(255,0,0),width=1); d.text((x+2,2),f'{k*step:g}',fill=(255,0,0)); k+=1
k=np.ceil(b0/step)
while k*step<b1:
    y=(b1-k*step)*ppu; d.line([(0,y),(nA,y)],fill=(0,200,255),width=1); d.text((2,y+2),f'{k*step:g}',fill=(0,200,255)); k+=1
im.save(out,quality=90); print(im.size)
