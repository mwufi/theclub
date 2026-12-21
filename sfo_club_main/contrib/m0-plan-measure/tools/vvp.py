"""Vertical vanishing point from long near-vertical LSD segments -> pitch, roll for given f."""
import numpy as np, cv2, sys
from PIL import Image
im=np.array(Image.open(sys.argv[1]).convert('L')); f=float(sys.argv[2]); minlen=float(sys.argv[3]) if len(sys.argv)>3 else 150
H,W=im.shape
L=cv2.createLineSegmentDetector().detect(im)[0].reshape(-1,4)
ln=np.hypot(L[:,2]-L[:,0],L[:,3]-L[:,1]); a=np.degrees(np.arctan2(L[:,3]-L[:,1],L[:,2]-L[:,0]))%180
m=(ln>minlen)&(np.abs(a-90)<12); L=L[m]; ln=ln[m]
P1=np.c_[L[:,:2],np.ones(len(L))]; P2=np.c_[L[:,2:],np.ones(len(L))]; Ls=np.cross(P1,P2); Ls/=np.hypot(Ls[:,0],Ls[:,1])[:,None]
rng=np.random.default_rng(1); best=None
for _ in range(2000):
    i,j=rng.choice(len(L),2,replace=False); v=np.cross(Ls[i],Ls[j])
    if abs(v[2])>1e-12: v=v/v[2]
    d=np.abs(Ls@v)/ (np.linalg.norm(v[:2]) if abs(v[2])<1e-12 else 1)
    # angular residual
    mid=(L[:,:2]+L[:,2:])/2; s=L[:,2:]-L[:,:2]
    dd=v[:2]-mid*v[2]; c=np.abs((dd*s).sum(1))/np.linalg.norm(dd,axis=1)/np.linalg.norm(s,axis=1)
    e=np.degrees(np.arccos(np.clip(c,0,1))); inl=e<0.5; sc=ln[inl].sum()
    if best is None or sc>best[0]: best=(sc,v,inl)
sc,v,inl=best
A=Ls[inl]*ln[inl][:,None]; v=np.linalg.svd(A)[2][-1]
d=np.array([(v[0]-W/2*v[2])/f,(v[1]-H/2*v[2])/f,v[2]]); d/=np.linalg.norm(d)
if d[1]>0: d=-d  # up = -y cam
pitch=np.degrees(np.arcsin(d[2])); roll=np.degrees(np.arctan2(d[0],-d[1]))
print(sys.argv[1],'n',inl.sum(),'of',len(L),'vvp',np.round(v/ (v[2] if abs(v[2])>1e-9 else 1),1),'pitch(up+) %.2f roll %.2f'%(pitch,roll))
