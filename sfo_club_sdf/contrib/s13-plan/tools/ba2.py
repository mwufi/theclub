import numpy as np, json, ast, sys, importlib
from scipy.optimize import least_squares
from scipy.sparse import lil_matrix
from scipy.spatial.transform import Rotation as Rot
import obs
CAMS=json.load(open('/home/claude/sfo_sdf/core/cams.json'))
S7=json.load(open('/home/claude/sfo_sdf/contrib/s7-furniture/s7.json'))['cameras']['s7_4973']
LV='/mnt/project-files/sfo_club/lib/cams/'
FPH=1787*1200/2576
def lookat(pos,tgt):
    pos=np.array(pos,float); f=np.array(tgt,float)-pos; f/=np.linalg.norm(f); r=np.cross(f,[0,0,1]); r/=np.linalg.norm(r); d=np.cross(f,r)
    return np.stack([r,d,f],1)
VIEWS={}
def addv(n,W,H,R0,p0,fg,fixed=False): VIEWS[n]=dict(W=W,H=H,R0=np.array(R0,float),p0=np.array(p0,float),fg=fg,fixed=fixed)
for n in ['IMG_4963','IMG_4964','IMG_4965','IMG_4974']:
    W,H=(900,1200) if CAMS[n]['portrait'] else (1200,900); addv(n,W,H,CAMS[n]['R_cv2world'],CAMS[n]['pos'],'ph')
addv('IMG_4973',1200,900,S7['R_cv2world'],S7['pos'],'ph')
addv('IMG_4969',1200,900,lookat([2.45,3.9,1.4],[2.45,6.64,1.3]),[2.45,3.9,1.4],'ph')
addv('IMG_4971',1200,900,lookat([3.9,5.3,1.6],[3.9,6.64,1.6]),[3.9,5.3,1.6],'ph')
addv('IMG_4970',1200,900,lookat([4.1,5.0,1.6],[4.1,6.64,1.0]),[4.1,5.0,1.6],'ph')
addv('IMG_4972',1200,900,lookat([4.6,5.4,1.5],[6.3,6.2,2.2]),[4.6,5.4,1.5],'ph')
addv('IMG_4968',1200,900,lookat([1.0,4.5,1.6],[0,6.6,2.8]),[1.0,4.5,1.6],'ph')
addv('v2p5',675,1200,lookat([3.6,5.6,1.6],[6.2,6.0,1.6]),[3.6,5.6,1.6],'vid')
addv('v3p0',675,1200,np.load(LV+'lv3_R.npy'),[3.5,5.6,1.6],'vid')
#addv('v6p0',675,1200,lookat([1.3,3.4,1.6],[1.9,0,1.6]),[1.3,3.4,1.6],'vid')
addv('v7p0',675,1200,np.load(LV+'lv7_R.npy'),[0.45,4.3,1.7],'vid')
EXTRA=json.load(open('views_extra.json')) if len(sys.argv)>2 else {}
F=obs.F
names=[]
for t in F:
    for e in t['xyz']:
        for nd in ast.walk(ast.parse(e,mode='eval')):
            if isinstance(nd,ast.Name) and nd.id not in names: names.append(nd.id)
INIT=dict(yD=6.64,xE=6.18,xS=-0.1,zS=3.0,zC=3.12,dd=0.66,dC=0.58,dS=0.25,zCr=0.87,zS1=2.34,zS2=1.82,zB=0.45,zH=2.95,pw=0.77,ph=0.77,
  pa=3.72,pb=0.53,pc=0.0,xF=2.1,xSC=1.97,xSM=0.98,xSJ=0.09)
vlist=[v for v in VIEWS if any(v in t['obs'] for t in F)]
fgroups=sorted(set(VIEWS[v]['fg'] for v in vlist))
NC=6*len(vlist); NF=len(fgroups); NP=len(names)
SRC='def _pts('+','.join(names)+'):\n    return ['+','.join('('+','.join(t['xyz'])+')' for t in F)+']\n'
_ns={}; exec(SRC,_ns); _pts=_ns['_pts']
tvars=[]
for t in F:
    s=set()
    for e in t['xyz']:
        for nd in ast.walk(ast.parse(e,mode='eval')):
            if isinstance(nd,ast.Name): s.add(names.index(nd.id))
    tvars.append(sorted(s))
def unpack(x):
    cams={}
    for k,v in enumerate(vlist):
        cams[v]=(Rot.from_rotvec(x[6*k:6*k+3]).as_matrix()@VIEWS[v]['R0'], x[6*k+3:6*k+6])
    fs={g:x[NC+i] for i,g in enumerate(fgroups)}
    P=dict(zip(names,x[NC+NF:]))
    return cams,fs,P
def guess(n,cams):
    if n in INIT: return INIT[n]
    return {'x':3.0,'y':5.0,'z':1.5}.get(n[0],3.0)
def x0():
    v=[]
    for n in vlist: v+=[0,0,0]+list(VIEWS[n]['p0'])
    v+=[FPH if g=='ph' else 984 for g in fgroups]
    v+=[guess(n,None) for n in names]
    return np.array(v,float)
PRIOR=dict(zC=(3.12,0.04),dd=(0.66,0.03),xS=(-0.10,0.05),yD=(6.64,0.10))
CAMZ=dict(IMG_4964=(1.62,0.05),IMG_4965=(1.60,0.05),IMG_4963=(1.60,0.05),v7p0=(1.65,0.10))
import os
for kv in os.environ.get('S13PRI','').split(';'):
    if kv: k,m,sg=kv.split(','); PRIOR[k]=(float(m),float(sg))
for k in os.environ.get('S13DROP','').split(','):
    PRIOR.pop(k,None)
PRI=[]  # (index-fn, residual)
def priors(x,cams,P):
    r=[]
    for i,g in enumerate(fgroups):
        if g=='ph': r.append((x[NC+i]-FPH)*10)
    r.append(P['pc']*5)
    r.append((P['zB']-0.45)/0.02*2)
    for v in vlist: r.append((cams[v][1][2]-1.55)/0.25*2)
    for k,(m,sg) in PRIOR.items(): r.append((P[k]-m)/sg*2)
    for v,(m,sg) in CAMZ.items():
        if v in cams: r.append((cams[v][1][2]-m)/sg*2)
    return r
def resid(x,detail=False):
    cams,fs,P=unpack(x); r=[]; det=[]
    XS=_pts(*[P[n] for n in names])
    for t,X in zip(F,XS):
        X=np.array(X,float)
        for v,uv in t['obs'].items():
            if v not in cams: continue
            R,p=cams[v]; c=(X-p)@R; W,H=VIEWS[v]['W'],VIEWS[v]['H']; f=fs[VIEWS[v]['fg']]
            z=max(c[2],0.05); pu=W/2+f*c[0]/z; pv=H/2+f*c[1]/z
            r+=[pu-uv[0],pv-uv[1]]; det.append((t['name'],v,pu-uv[0],pv-uv[1]))
    nobs=len(r)
    r+=priors(x,cams,P)
    return (np.array(r),det,nobs) if detail else np.array(r)
def sparsity():
    rows=[]
    for ti,t in enumerate(F):
        for v in t['obs']:
            if v not in vlist: continue
            k=vlist.index(v); cols=list(range(6*k,6*k+6))+[NC+fgroups.index(VIEWS[v]['fg'])]+[NC+NF+j for j in tvars[ti]]
            rows+= [cols,cols]
    rows+=[[NC+i] for i,g in enumerate(fgroups) if g=='ph']
    rows+=[[NC+NF+names.index('pc')],[NC+NF+names.index('zB')]]
    rows+=[[6*k+5] for k in range(len(vlist))]
    rows+=[[NC+NF+names.index(k)] for k in PRIOR]
    rows+=[[6*vlist.index(v)+5] for v in CAMZ if v in vlist]
    A=lil_matrix((len(rows),len(x0())),dtype=int)
    for i,c in enumerate(rows):
        for j in c: A[i,j]=1
    return A
def solve(x,free_cams=True,loss='soft_l1',fs=4):
    A=sparsity()
    if not free_cams:
        mask=np.ones(len(x),bool); mask[:NC]=False
        # cameras that are not 'trusted' stay free
        for k,v in enumerate(vlist):
            if v in ('IMG_4969','IMG_4971','IMG_4970','IMG_4972','IMG_4968','v2p5','v3p0','v6p0','v7p0'): mask[6*k:6*k+6]=True
        def r2(y): z=x.copy(); z[mask]=y; return resid(z)
        o=least_squares(r2,x[mask],jac_sparsity=A[:,mask],loss=loss,f_scale=fs,max_nfev=300)
        x=x.copy(); x[mask]=o.x; return x
    o=least_squares(resid,x,jac_sparsity=A,loss=loss,f_scale=fs,max_nfev=500)
    return o.x
def report(x):
    r,det,nobs=resid(x,True); cams,fs,P=unpack(x)
    print('rms',np.sqrt(np.mean(r[:nobs]**2)).round(2),'focals',{g:round(float(v),1) for g,v in fs.items()})
    for v in vlist:
        R,p=cams[v]; e=[np.hypot(a,b) for (n,vv,a,b) in det if vv==v]
        print(f'{v:9s} pos {np.round(p,3)} fwd {np.round(R[:,2],3)}  n={len(e)} rms={np.sqrt(np.mean(np.square(e))):.1f}')
    print({k:round(float(P[k]),3) for k in INIT if k in P})
    yx=lambda X: P['pa']+P['pb']*(X-4)+P['pc']*(X-4)**2
    print('partition y at xE', round(yx(P['xE']),3), ' at xF', round(yx(P['xF']),3), 'angle', round(np.degrees(np.arctan(P['pb'])),1))
    for d in sorted(det,key=lambda d:-np.hypot(d[2],d[3]))[:10]: print('  big',d[0],d[1],round(d[2],1),round(d[3],1))
def init_tracks(x):
    import itertools
    cams,fs,P=unpack(x); glob=set(INIT)
    for ti,t in enumerate(F):
        loc=[j for j in tvars[ti] if names[j] not in glob]
        if not loc: continue
        def rr(y):
            z=x.copy(); z[NC+NF+np.array(loc)]=y; r,det,n=resid(z,True)
            return np.array([q for d in det if d[0]==t['name'] for q in d[2:]])
        best=None
        grids=[]
        for j in loc:
            c=names[j][0]; grids.append({'x':[0.5,2,3.5,5,6],'y':[1,2.5,4,5.5,6.5],'z':[0.3,1,1.8,2.6]}.get(c,[1,3,5]))
        for g in itertools.product(*grids):
            o=least_squares(rr,np.array(g,float),max_nfev=50)
            if best is None or o.cost<best.cost: best=o
        x[NC+NF+np.array(loc)]=best.x
    return x
if __name__=='__main__':
    x=x0(); x=init_tracks(x); print('--- init'); report(x)
    x=solve(x,free_cams=False); print('--- stage A (P7/S7 cams fixed)'); report(x)
    x=solve(x,free_cams=True); print('--- stage B (all free)'); report(x)
    np.save(os.environ.get('S13OUT','xsol.npy'),x)
