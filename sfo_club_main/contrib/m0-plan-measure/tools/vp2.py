import numpy as np, sys
L=np.load(sys.argv[1]+'.npy')
rng=np.random.default_rng(0)
ang=np.degrees(np.arctan2(L[:,3]-L[:,1],L[:,2]-L[:,0]))%180
ln=np.hypot(L[:,2]-L[:,0],L[:,3]-L[:,1])
H=np.c_[L[:,:2],np.ones(len(L))]; T=np.c_[L[:,2:],np.ones(len(L))]
Ls=np.cross(H,T); Ls/=np.hypot(Ls[:,0],Ls[:,1])[:,None]
def angerr(i,v):
    # angle between segment and line from its midpoint to vp
    m=(L[i,:2]+L[i,2:])/2
    if abs(v[2])<1e-12: d=v[:2]
    else: d=v[:2]/v[2]-m
    s=L[i,2:]-L[i,:2]
    c=abs(np.dot(d,s))/np.linalg.norm(d)/np.linalg.norm(s)
    return np.degrees(np.arccos(min(1,c)))
def ransac(ids,th=1.0,it=3000):
    best=[]
    for _ in range(it):
        a,b=rng.choice(ids,2,replace=False); v=np.cross(Ls[a],Ls[b])
        if np.linalg.norm(v)<1e-12: continue
        inl=[i for i in ids if angerr(i,v)<th]
        if sum(ln[inl])>sum(ln[best]) if best else True: best=inl
    A=Ls[best]*ln[best][:,None]; v=np.linalg.svd(A)[2][-1]
    return v,best
fam=eval(sys.argv[2])
out={}
for name,cond in fam.items():
    ids=[i for i in range(len(L)) if eval(cond)]
    v,inl=ransac(ids)
    print(name,len(ids),len(inl),'vp', v/v[2] if abs(v[2])>1e-9 else v)
    out[name]=(v,inl)
np.save(sys.argv[1]+'_vps.npy',np.array([out[k][0] for k in fam]))
import pickle; pickle.dump(out,open(sys.argv[1]+'_vps.pkl','wb'))
