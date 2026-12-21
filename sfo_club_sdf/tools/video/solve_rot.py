# Global rotation solve over all frames: Manhattan line residuals per frame + relative rotations from the
# essential-matrix chain + weak anchors (P7 lv3 at t=3 s, lv7 at t=7 s, hand PnP keyframes).
import sys,json;sys.path.insert(0,__file__.rsplit('/',1)[0]);import fit,chain,vprot,cv2,numpy as np
from scipy.optimize import least_squares
from scipy.sparse import lil_matrix
from scipy.spatial.transform import Rotation as Rot
N=86; f,c=fit.Kmat(540,960); K=np.array([[f,0,c[0]],[0,f,c[1]],[0,0,1]])
segs={}
for k in range(1,N+1):
    L,ln=vprot.segments(cv2.imread('work/frames/f_%03d.jpg'%k)); segs[k]=(vprot.normals(L,K),ln)
anch=json.loads(sys.argv[1]) if len(sys.argv)>1 else {}
A={}
A[37]=(np.load('/mnt/project-files/sfo_club/lib/cams/lv3_R.npy'),3.0)
pass
for k,v in anch.items(): A[int(k)]=(fit.vec_pose(np.array(v[0]))[1],v[1])
C=chain.chain(37,A[37][0]); x=np.concatenate([Rot.from_matrix(C[k]).as_rotvec() for k in range(1,N+1)])
Rrel={k:chain.Rh[k] for k in range(1,N)}   # cam_{k+1} = Rrel[k] cam_k  =>  R_{k+1} = R_k Rrel^T
WREL=1.0/np.radians(0.3); WLINE=1.0/np.radians(0.5)
for it,thr in enumerate((4.0,2.0,1.5)):
    Rs=[Rot.from_rotvec(x[3*i:3*i+3]).as_matrix() for i in range(N)]
    use={}
    for k in range(1,N+1):
        n,ln=segs[k]; dc=Rs[k-1].T  # rows: world axes in cam coords -> R^T e_i = column i of R^T = row i of R ... use R.T rows
        dc=np.eye(3)@Rs[k-1]       # row i = e_i^T R = (R^T e_i)^T
        r=np.abs(n@dc.T); a=np.argmin(r,1); ok=r[np.arange(len(n)),a]<np.sin(np.radians(thr))
        use[k]=(n[ok],a[ok],np.sqrt(ln[ok]/40.0))
    def res(x):
        Rs=Rot.from_rotvec(x.reshape(-1,3)).as_matrix(); out=[]
        for k in range(1,N+1):
            n,a,w=use[k]
            if len(n): dc=Rs[k-1][a] ; out.append(WLINE*w*np.einsum('ij,ij->i',n,dc))  # Rs[k-1][a] = row a of R = R^T e_a
        for k in range(1,N):
            E=Rs[k].T@ (Rs[k-1]@Rrel[k].T)   # should be identity
            out.append(WREL*Rot.from_matrix(E).as_rotvec())
        for k,(Ra,s) in A.items():
            out.append((1.0/np.radians(s))*Rot.from_matrix(Ra.T@Rs[k-1]).as_rotvec())
        return np.concatenate(out)
    # sparse jacobian structure
    rows=[];m=0;S=[]
    for k in range(1,N+1):
        nk=len(use[k][0]); S.append((m,nk,[k-1])); m+=nk
    for k in range(1,N): S.append((m,3,[k-1,k])); m+=3
    for k in A: S.append((m,3,[k-1])); m+=3
    J=lil_matrix((m,3*N),dtype=int)
    for (r0,nr,fs) in S:
        for fi in fs: J[r0:r0+nr,3*fi:3*fi+3]=1
    sol=least_squares(res,x,jac_sparsity=J,loss='soft_l1',f_scale=2.0,x_scale=1.0,max_nfev=200)
    x=sol.x; r=res(x); print('iter',it,'cost',round(sol.cost,1),'lines',sum(len(use[k][0]) for k in use))
Rs=Rot.from_rotvec(x.reshape(-1,3)).as_matrix()
for k,(Ra,s) in A.items(): print('anchor',k,round(chain.angle(Ra,Rs[k-1]),2))
json.dump({k+1:Rs[k].tolist() for k in range(N)},open('work/rot.json','w'))
print('per-frame lines',[len(use[k][0]) for k in range(1,N+1)])
