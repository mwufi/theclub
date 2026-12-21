# Absolute camera rotation per frame from line segments aligned with the room's Manhattan axes
# (desk wall x, lattice/end wall y, verticals z), started from a guess (rotation chain) and refined.
import cv2,numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Rot
_lsd=cv2.createLineSegmentDetector(0) if hasattr(cv2,'createLineSegmentDetector') else None
def segments(img,minlen=25):
    g=cv2.cvtColor(img,cv2.COLOR_BGR2GRAY)
    if _lsd is not None: L=_lsd.detect(g)[0]
    else:
        e=cv2.Canny(cv2.GaussianBlur(g,(5,5),1.2),40,120); L=cv2.HoughLinesP(e,1,np.pi/360,40,minLineLength=minlen,maxLineGap=3)
    L=L.reshape(-1,4); ln=np.hypot(L[:,2]-L[:,0],L[:,3]-L[:,1]); return L[ln>=minlen],ln[ln>=minlen]
def normals(L,K):
    Ki=np.linalg.inv(K); a=np.c_[L[:,:2],np.ones(len(L))]@Ki.T; b=np.c_[L[:,2:],np.ones(len(L))]@Ki.T
    n=np.cross(a,b); return n/np.linalg.norm(n,axis=1,keepdims=True)
AX=np.eye(3)
def refine(img,R0,K,thr_deg=(3.0,1.5),extra_dirs=()):
    L,ln=segments(img); n=normals(L,K); dirs=np.vstack([AX]+[np.array(extra_dirs).reshape(-1,3)] if len(extra_dirs) else [AX])
    rv=Rot.from_matrix(R0).as_rotvec(); info={}
    for thr in thr_deg:
        R=Rot.from_rotvec(rv).as_matrix(); dc=dirs@R           # rows: world dirs in camera coords (R^T d)
        r=np.abs(n@dc.T); k=np.argmin(r,1); s=np.sin(np.radians(thr)); use=r[np.arange(len(n)),k]<s
        if use.sum()<8: break
        nn=n[use]; kk=k[use]; w=np.sqrt(ln[use]/ln[use].mean())
        def res(x):
            R=Rot.from_rotvec(x).as_matrix(); dc=dirs@R; return w*np.einsum('ij,ij->i',nn,dc[kk])
        rv=least_squares(res,rv,loss='soft_l1',f_scale=np.sin(np.radians(0.5))).x
        info=dict(n=int(use.sum()),per_axis=[int((kk==i).sum()) for i in range(len(dirs))],rms=float(np.degrees(np.sqrt(np.mean(res(rv)**2)))))
    return Rot.from_rotvec(rv).as_matrix(),info
