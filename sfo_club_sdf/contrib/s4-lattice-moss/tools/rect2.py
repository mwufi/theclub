import json,numpy as np,sys
from PIL import Image,ImageDraw
cam=sys.argv[1]; y0,y1,z0,z1=map(float,sys.argv[2:6]); s=float(sys.argv[6]); X=float(sys.argv[8]) if len(sys.argv)>8 else 0.0
c=json.load(open('/home/claude/sfo_sdf/core/cams.json'))[cam]
im=Image.open(f'/mnt/project-files/sfo_club/ref/full/{cam}.jpeg'); W,H=im.size; a=np.asarray(im)
R=np.array(c['R_cv2world']); P=np.array(c['pos']); f=c['f_px_long']*max(W,H)/c['long_px']
ys=np.arange(y0,y1,s); zs=np.arange(z1,z0,-s)
Y,Z=np.meshgrid(ys,zs); pw=np.stack([np.full_like(Y,X),Y,Z],-1)-P
pc=pw@R; u=f*pc[...,0]/pc[...,2]+W/2; v=f*pc[...,1]/pc[...,2]+H/2
ok=(pc[...,2]>0)&(u>=0)&(u<W-1)&(v>=0)&(v<H-1)
out=np.zeros(Y.shape+(3,),np.uint8); out[ok]=a[v[ok].astype(int),u[ok].astype(int)]
img=Image.fromarray(out); d=ImageDraw.Draw(img)
for yy in np.arange(np.ceil(y0*10)/10,y1,0.1):
  x=int((yy-y0)/s); major=abs(yy*2-round(yy*2))<1e-6
  d.line([(x,0),(x,img.height)],fill=(255,0,0) if major else (0,140,255),width=1); 
  if major: d.text((x+2,2),f'{yy:.1f}',fill=(255,255,0))
for zz in np.arange(np.ceil(z0*10)/10,z1,0.1):
  r=int((z1-zz)/s); major=abs(zz*2-round(zz*2))<1e-6
  d.line([(0,r),(img.width,r)],fill=(255,0,0) if major else (0,140,255),width=1)
  if major: d.text((2,r+2),f'{zz:.1f}',fill=(255,255,0))
img.save(sys.argv[7]); print(img.size)
