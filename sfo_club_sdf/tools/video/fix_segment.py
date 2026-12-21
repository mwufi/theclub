# Re-solve the rotation over a segment where only vertical lines are visible (the walk past the slat partition):
# pitch/roll from vertical line segments, yaw from the essential-matrix chain rescaled to the segment's end yaws.
import sys,json;sys.path.insert(0,__file__.rsplit('/',1)[0]);import fit,chain,vprot,cv2,numpy as np
from scipy.optimize import least_squares
J=json.load(open(sys.argv[1])); a,b=int(sys.argv[2]),int(sys.argv[3]); out=sys.argv[4]
K=np.array([[787.5,0,270],[0,787.5,480],[0,0,1.]])
def ypr(R): f=R[:,2]; return np.arctan2(f[1],f[0]),np.arcsin(np.clip(f[2],-1,1))
def make(y,p,r):
    f=np.array([np.cos(p)*np.cos(y),np.cos(p)*np.sin(y),np.sin(p)]); r0=np.cross(f,[0,0,1]); r0/=np.linalg.norm(r0); d0=np.cross(f,r0)
    rr=np.cos(r)*r0+np.sin(r)*d0; dd=np.cross(f,rr); return np.c_[rr,dd,f]
Ra=np.array(J[str(a)]['R']); Rb=np.array(J[str(b)]['R']); C=chain.chain(a,Ra)
ya=ypr(Ra)[0]; yb=ypr(Rb)[0]
yc=np.unwrap([ypr(C[k])[0] for k in range(a,b+1)]); dy=np.unwrap([ya,yb])[1]-ya
scale=dy/(yc[-1]-yc[0]) if abs(yc[-1]-yc[0])>1e-3 else 1.0
print('chain yaw change',np.degrees(yc[-1]-yc[0]),'target',np.degrees(dy),'scale',scale)
pr_prev=None
for i,k in enumerate(range(a,b+1)):
    y=ya+(yc[i]-yc[0])*scale
    im=cv2.imread('work/frames/f_%03d.jpg'%k); L,ln=vprot.segments(im); n=vprot.normals(L,K)
    p0,r0=(ypr(C[k])[1],0.0) if pr_prev is None else pr_prev
    for thr in (4,2):
        R=make(y,p0,r0); vz=R.T@np.array([0,0,1.]); use=np.abs(n@vz)<np.sin(np.radians(thr))
        if use.sum()<5: break
        nn=n[use]; w=np.sqrt(ln[use]/40)
        s=least_squares(lambda q: np.r_[w*(nn@(make(y,q[0],q[1]).T@np.array([0,0,1.]))), 0.2*q[1]],[p0,r0],loss='soft_l1',f_scale=0.01)
        p0,r0=s.x
    pr_prev=(p0,r0)
    if a<k<b: J[str(k)]['R']=make(y,p0,r0).tolist()
    print(k,'yaw',round(np.degrees(y),1),'pitch',round(np.degrees(p0),1),'roll',round(np.degrees(r0),1),'vlines',int(use.sum()))
json.dump(J,open(out,'w'))
