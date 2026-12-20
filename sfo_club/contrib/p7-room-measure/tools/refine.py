import numpy as np, pickle, sys
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Rot
name=sys.argv[1]; W,Hh=int(sys.argv[2]),int(sys.argv[3]); fam=eval(sys.argv[4])  # fam: {'x':ids,'y':ids,'z':ids}
L=np.load(name+'.npy'); ln=np.hypot(L[:,2]-L[:,0],L[:,3]-L[:,1])
R0=np.load(sys.argv[5]) if len(sys.argv)>5 else None
cx,cy=W/2,Hh/2
def res(p):
    f=p[3]; R=Rot.from_rotvec(p[:3]).as_matrix()  # R: world->cam ; columns = world axes in cam
    K=np.array([[f,0,cx],[0,f,cy],[0,0,1]])
    out=[]
    for k,ax in (('x',0),('y',1),('z',2)):
        v=K@R[:,ax]
        for i in fam[k]:
            m=(L[i,:2]+L[i,2:])/2; s=L[i,2:]-L[i,:2]
            d=v[:2]-m*v[2]
            # sine of angle between s and d
            out.append(np.sqrt(ln[i])*(s[0]*d[1]-s[1]*d[0])/np.linalg.norm(s)/np.linalg.norm(d))
    return out
p0=np.r_[Rot.from_matrix(R0.T).as_rotvec(),float(__import__("os").environ.get("F","1787"))]
fixf=len(sys.argv)>6
if fixf:
    r=least_squares(lambda q: res(np.r_[q,float(__import__("os").environ.get("F","1787"))]),p0[:3]); p=np.r_[r.x,float(__import__("os").environ.get("F","1787"))]
else:
    r=least_squares(res,p0); p=r.x
R=Rot.from_rotvec(p[:3]).as_matrix()
print('f',p[3],'rms deg',np.degrees(np.sqrt(np.mean(np.arcsin(np.clip(np.array(res(p))/np.sqrt(np.concatenate([ln[fam[k]] for k in 'xyz'])),-1,1))**2))))
np.save(name+'_R.npy',R.T); np.save(name+'_f.npy',p[3])
print(R.T)
