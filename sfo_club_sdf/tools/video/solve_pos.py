# Keyframe positions with the solved rotation fixed (linear least squares on hand-read points),
# then a smooth (PCHIP) position path through the keyframes.
import sys,json;sys.path.insert(0,__file__.rsplit('/',1)[0]);import fit,numpy as np
from scipy.interpolate import PchipInterpolator
def pos_ls(R,pts,W=540,H=960):
    f,c=fit.Kmat(W,H); A=[];b=[]
    for X,(u,v) in pts:
        X=np.array(X,float); m=np.array([(u-c[0])/f,(v-c[1])/f,1.0])
        d=R@m; d/=np.linalg.norm(d)          # world ray direction; pos + s d = X  -> (I - d d^T)(X - pos) = 0
        P=np.eye(3)-np.outer(d,d); A.append(P); b.append(P@X)
    A=np.vstack(A); b=np.concatenate(b); return np.linalg.lstsq(A,b,rcond=None)[0]
def reproj(R,pos,pts,W=540,H=960):
    f,c=fit.Kmat(W,H); e=[]
    for X,uv in pts:
        x=(np.array(X)-pos)@R; e.append(np.linalg.norm(f*x[:2]/x[2]+c-np.array(uv)))
    return np.round(e,1)
if __name__=='__main__':
    rot={int(k):np.array(v) for k,v in json.load(open('work/rot.json')).items()}
    kf=json.load(open(sys.argv[1])); P={}
    for k,pts in kf.items():
        k=int(k); p=pos_ls(rot[k],pts); P[k]=p; print(k,np.round(p,3),reproj(rot[k],p,pts))
    ks=sorted(P); it=PchipInterpolator(ks,np.array([P[k] for k in ks]),extrapolate=True)
    allk=np.arange(1,87); pos=it(allk)
    json.dump({int(k):pos[i].tolist() for i,k in enumerate(allk)},open('work/pos.json','w'))
