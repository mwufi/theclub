"""rectify.py IMG yaw Cx Cy Cz plane(z|x|y) value a0 a1 b0 b1 ppm out : orthographic rectification of a plane."""
import sys, numpy as np, cv2
sys.path.insert(0, __import__('os').path.dirname(__file__)); from geo import Cam
from PIL import Image, ImageDraw
img,yaw,Cx,Cy,Cz,pl,val,a0,a1,b0,b1,ppm,out=sys.argv[1:14]
c=Cam(img,float(yaw),(float(Cx),float(Cy),float(Cz)))
im=np.array(Image.open(f'ref/IMG_{img}_u.jpg').convert('RGB'))
a0,a1,b0,b1,ppm,val=map(float,(a0,a1,b0,b1,ppm,val))
A=np.arange(a0,a1,1/ppm); B=np.arange(b1,b0,-1/ppm); AA,BB=np.meshgrid(A,B)
if pl=='z': P=np.stack([AA,BB,np.full_like(AA,val)],-1)
elif pl=='y': P=np.stack([AA,np.full_like(AA,val),BB],-1)
else: P=np.stack([np.full_like(AA,val),AA,BB],-1)
d=(P-c.C)@c.A  # world -> cam coords
p=d@c.K.T; z=p[...,2]; u=(p[...,0]/z).astype(np.float32); v=(p[...,1]/z).astype(np.float32); u[z<=0]=-1; v[z<=0]=-1
o=cv2.remap(im,u,v,cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)
I=Image.fromarray(o); dr=ImageDraw.Draw(I)
for k in np.arange(np.ceil(a0),a1,0.5):
    x=(k-a0)*ppm; dr.line([(x,0),(x,I.height)],fill=(255,0,0) if k%1==0 else (255,140,140),width=1); dr.text((x+2,2),f'{k:g}',fill=(255,255,0))
for k in np.arange(np.ceil(b0),b1,0.5):
    y=(b1-k)*ppm; dr.line([(0,y),(I.width,y)],fill=(0,200,255) if k%1==0 else (140,220,255),width=1); dr.text((2,y+2),f'{k:g}',fill=(0,255,0))
I.save(out,quality=90); print(I.size)
