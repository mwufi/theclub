# Joint camera-path solve over all frames (rotation + position per frame):
#   Manhattan line residuals (vanishing directions) per frame, relative rotations from the essential-matrix chain,
#   hand-read 2D-3D points at keyframes (reprojection), essential-matrix translation directions, smooth motion.
import sys,json;sys.path.insert(0,__file__.rsplit('/',1)[0]);import fit,chain,vprot,cv2,numpy as np
from scipy.optimize import least_squares
from scipy.sparse import lil_matrix
from scipy.spatial.transform import Rotation as Rot
N=86; W,H=540,960; f,c=fit.Kmat(W,H); K=np.array([[f,0,c[0]],[0,f,c[1]],[0,0,1]])
kf={int(k):v for k,v in json.load(open(sys.argv[1])).items()}
init_pos=json.load(open(sys.argv[2])) if len(sys.argv)>2 else None
S_REL=float(dict(a.split('=') for a in sys.argv[3:]).get('srel',0.6)) if len(sys.argv)>3 else 0.6
segs={k:None for k in range(1,N+1)}
for k in range(1,N+1):
    L,ln=vprot.segments(cv2.imread('work/frames/f_%03d.jpg'%k)); segs[k]=(vprot.normals(L,K),ln)
vo={p['i']:p for p in json.load(open('work/vo.json'))['pairs']}
lv3=np.load('/mnt/project-files/sfo_club/lib/cams/lv3_R.npy')
C=chain.chain(37,lv3)
_k85=json.load(open('work/kf_out.json'))['85']; C2=chain.chain(85,fit.vec_pose(np.array(_k85))[1])
SPLIT=int(dict(a.split('=') for a in sys.argv[3:]).get('split',58)) if len(sys.argv)>3 else 58
R0=np.array([Rot.from_matrix(C[k] if k<=SPLIT else C2[k]).as_rotvec() for k in range(1,N+1)])
if init_pos: P0=np.array([init_pos[str(k)] for k in range(1,N+1)])
else: P0=np.tile([2.0,4.5,1.6],(N,1))
x=np.c_[R0,P0].ravel()
# S13's solved video stills (contrib/s13-plan/tools/cams_solved.json), same room frame: pose anchors
S13={}
try:
    _s=json.load(open('/mnt/project-files/sfo_club_sdf/contrib/s13-plan/tools/cams_solved.json'))
    for key,fr in (('video_t2.5',31),('video_t3.0',37),('video_t7.0',85)):
        if key in _s: S13[fr]=(np.array(_s[key]['R_cv2world']),np.array(_s[key]['pos']))
except Exception as e: print('no S13 anchors',e)
W_S13R=1/np.radians(2.0); W_S13P=1/0.10
def unpack(x): X=x.reshape(N,6); return Rot.from_rotvec(X[:,:3]).as_matrix(),X[:,3:]
W_LINE=1/np.radians(0.5); W_REL=1/np.radians(S_REL); W_PT=1/12.0; W_ACC=1/0.03; W_DIR=1/0.35; W_LV3=1/np.radians(2.0)
def assign(x,thr):
    Rs,_=unpack(x); use={}
    for k in range(1,N+1):
        n,ln=segs[k]; dc=Rs[k-1]; r=np.abs(n@dc); a=np.argmin(r,1); ok=r[np.arange(len(n)),a]<np.sin(np.radians(thr))
        use[k]=(n[ok],a[ok],np.sqrt(ln[ok]/40.0))
    return use
def build(use):
    blocks=[]  # (nres, frames)
    for k in range(1,N+1): blocks.append((len(use[k][0]),[k-1]))
    for k in range(1,N): blocks.append((3,[k-1,k]))
    for k in range(1,N):
        if vo[k]['inl']>60: blocks.append((3,[k-1,k]))
    for k,pts in kf.items(): blocks.append((2*len(pts),[k-1]))
    for k in range(2,N): blocks.append((3,[k-2,k-1,k]))
    blocks.append((3,[36]))
    for k in range(1,N+1): blocks.append((1,[k-1]))
    for k in S13: blocks.append((6,[k-1]))
    m=sum(b[0] for b in blocks); J=lil_matrix((m,6*N),dtype=int); r0=0
    for nr,fs in blocks:
        for fi in fs: J[r0:r0+nr,6*fi:6*fi+6]=1
        r0+=nr
    return J
def res(x,use):
    Rs,P=unpack(x); out=[]
    for k in range(1,N+1):
        n,a,w=use[k]
        if len(n): out.append(W_LINE*w*np.einsum('ij,ij->i',n,Rs[k-1].T[a]))
    for k in range(1,N):
        E=Rs[k].T@(Rs[k-1]@chain.Rh[k].T); out.append(W_REL*Rot.from_matrix(E).as_rotvec())
    for k in range(1,N):
        p=vo[k]
        if p['inl']>60:
            t=np.array(p['t']); Rr=np.array(p['R']); dcam=-Rr.T@t           # cam_{k+1} centre in cam_k coords (unit)
            d=Rs[k-1].T@(P[k]-P[k-1]); s=np.linalg.norm(d)
            out.append(W_DIR*min(1.0,s/0.03)*(d/max(s,1e-6)-dcam))
    for k,pts in kf.items():
        for X,uv in pts:
            q=(np.array(X)-P[k-1])@Rs[k-1]; out.append(W_PT*(f*q[:2]/max(q[2],0.05)+c-np.array(uv)))
    for k in range(2,N): out.append(W_ACC*(P[k]-2*P[k-1]+P[k-2]))
    out.append(W_LV3*Rot.from_matrix(lv3.T@Rs[36]).as_rotvec())
    out.append(Rs[:,2,0]/np.sin(np.radians(6.0)))   # roll prior: camera x axis stays level (phone held upright)
    for k,(Ra,pa) in S13.items():
        out.append(W_S13R*Rot.from_matrix(Ra.T@Rs[k-1]).as_rotvec()); out.append(W_S13P*(P[k-1]-pa))
    return np.concatenate(out)
for thr in (3.0,1.5):
    use=assign(x,thr); J=build(use)
    s=least_squares(res,x,args=(use,),jac_sparsity=J,loss='soft_l1',f_scale=2.0,max_nfev=300,x_scale='jac')
    x=s.x; print('thr',thr,'cost',round(s.cost,1),s.status)
Rs,P=unpack(x)
for k,pts in kf.items():
    e=[np.linalg.norm(f*((np.array(X)-P[k-1])@Rs[k-1])[:2]/((np.array(X)-P[k-1])@Rs[k-1])[2]+c-np.array(uv)) for X,uv in pts]
    print(k,np.round(P[k-1],2),np.round(e,0))
json.dump({str(k+1):dict(pos=P[k].tolist(),R=Rs[k].tolist()) for k in range(N)},open('work/joint.json','w'))
print('path', np.round(P[::6],2).tolist())
