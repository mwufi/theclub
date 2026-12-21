# Edge-model camera fitting helpers: projection, overlays, chamfer cost against Canny edges.
import numpy as np, cv2, sys, json
from scipy.spatial.transform import Rotation as Rot
sys.path.insert(0,__file__.rsplit('/',1)[0]); import model
P3,G=model.build()
COL={'soffit':(0,255,255),'cove':(0,200,255),'grid':(255,0,255),'print':(0,0,255),'cred':(0,255,0),'shelf':(0,255,0),
     'sf':(255,128,0),'frost':(255,128,0),'pend':(255,255,0),'ptop':(255,255,0),'pjoint':(255,255,0),'bench':(0,128,255)}
F1920=1575.0
def Kmat(W,H): f=F1920*max(W,H)/1920.0; return f,np.array([W/2,H/2])
def project(pos,R,W,H,P=P3):
    f,c=Kmat(W,H); X=(P-pos)@R   # cam = R^T (X-pos) -> row form (X-pos)@R
    ok=X[:,2]>0.05; uv=f*X[:,:2]/np.maximum(X[:,2:],1e-6)+c
    ok&=(uv[:,0]>=0)&(uv[:,0]<W)&(uv[:,1]>=0)&(uv[:,1]<H); return uv,ok,X[:,2]
def edges(img):
    g=cv2.cvtColor(img,cv2.COLOR_BGR2GRAY); g=cv2.GaussianBlur(g,(5,5),1.2)
    e=cv2.Canny(g,30,90); dt=cv2.distanceTransform(255-e,cv2.DIST_L2,3); return e,dt
def overlay(img,pos,R,path=None):
    H,W=img.shape[:2]; uv,ok,_=project(pos,R,W,H); ok&=visible(pos); o=img.copy()
    for g in np.unique(G):
        m=ok&(G==g); c=COL.get(str(g),(255,255,255))
        for u,v in uv[m].astype(int): cv2.circle(o,(u,v),1,c,-1)
    if path: cv2.imwrite(path,o)
    return o
def pose_vec(pos,R): return np.r_[pos,Rot.from_matrix(R).as_rotvec()]
def vec_pose(x): return x[:3],Rot.from_rotvec(x[3:]).as_matrix()
# occluders in plan: the partition room face (arc) and its back face, z < soffit
_u=np.linspace(-0.05,model.pw_len()+0.05,24)
OCC=[model.pw_point(_u,0*_u), model.pw_point(_u,0*_u-model.PT)]
ONPART=np.isin(G,['ptop','pjoint','pend','bench'])
def visible(pos,P=P3):
    vis=np.ones(len(P),bool); a=pos[:2]; b=P[:,:2]
    for poly in OCC:
        for i in range(len(poly)-1):
            c,d=poly[i],poly[i+1]
            def cr(o,p,q): return (p[...,0]-o[...,0])*(q[...,1]-o[...,1])-(p[...,1]-o[...,1])*(q[...,0]-o[...,0])
            s1=cr(a,b,c); s2=cr(a,b,d); s3=cr(c,d,a[None]); s4=cr(c,d,b)
            hit=(s1*s2<0)&(s3*s4<0)
            vis&=~hit
    vis|=ONPART
    vis&=P[:,2]<3.2
    return vis
WGT=np.ones(len(P3))
for g in np.unique(G):
    m=G==g; WGT[m]=1.0/np.sqrt(m.sum())   # each group counts ~sqrt(length)
def cost(x,dt,tau=12.0,groups=None,prior=None,wp=0.0):
    pos,R=vec_pose(x); H,W=dt.shape; uv,ok,z=project(pos,R,W,H)
    ok&=visible(pos)
    if groups is not None: ok&=np.isin(G,groups)
    if ok.sum()<30: return 1.0
    d=dt[uv[ok,1].astype(int),uv[ok,0].astype(int)]
    c=-np.sum(WGT[ok]*np.maximum(0,1-(d/tau)**2))/10.0
    if prior is not None: c+=wp*np.sum((x-prior)**2)
    return c
