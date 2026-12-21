import json,numpy as np,cv2
from PIL import Image
c=json.load(open('/home/claude/sfo_sdf/core/cams.json'))['IMG_4965']
im=Image.open('/mnt/project-files/sfo_club/ref/full/IMG_4965.jpeg'); W,H=im.size; a=np.asarray(im)
R=np.array(c['R_cv2world']); P=np.array(c['pos']); f=c['f_px_long']*max(W,H)/c['long_px']
s=0.003; y0,y1,z0,z1=2.6,6.7,-0.05,3.2
ys=np.arange(y0,y1,s); zs=np.arange(z1,z0,-s)
Y,Z=np.meshgrid(ys,zs); pw=np.stack([np.zeros_like(Y),Y,Z],-1)-P
pc=pw@R; u=(f*pc[...,0]/pc[...,2]+W/2).astype(np.float32); v=(f*pc[...,1]/pc[...,2]+H/2).astype(np.float32)
out=cv2.remap(a,u,v,cv2.INTER_LINEAR)
cv2.imwrite('rect_raw.png',out[...,::-1])
g=cv2.cvtColor(out,cv2.COLOR_RGB2GRAY)
lsd=cv2.createLineSegmentDetector(0)
L=lsd.detect(g)[0].reshape(-1,4)
segs=[]
for x1,r1,x2,r2 in L:
  l=np.hypot(x2-x1,r2-r1)*s
  if l<0.25: continue
  Y1,Z1,Y2,Z2=y0+x1*s,z1-r1*s,y0+x2*s,z1-r2*s
  if Y1>Y2: Y1,Z1,Y2,Z2=Y2,Z2,Y1,Z1
  ang=np.degrees(np.arctan2(Z2-Z1,Y2-Y1))
  segs.append((ang,Y1,Z1,Y2,Z2,l))
segs.sort()
vis=out.copy()//2
for ang,Y1,Z1,Y2,Z2,l in segs:
  col=(255,60,60) if ang>20 else ((60,160,255) if ang<-20 else (60,255,60))
  cv2.line(vis,(int((Y1-y0)/s),int((z1-Z1)/s)),(int((Y2-y0)/s),int((z1-Z2)/s)),col,2)
cv2.imwrite('lsd.png',vis[...,::-1])
for sg in segs: print('%6.1f  (%.2f,%.2f)-(%.2f,%.2f) L%.2f'%sg)
