# 3D edge model of the SDF room (numbers mirror modules/arch.glsl + furniture.glsl + fixtures.glsl as of 22:20).
import numpy as np
W,D=6.20,6.64; SZ=3.00; SW=0.40; FZ=3.12; ENTRY=2.838
PA=np.array([2.10,2.45]); PB=np.array([6.20,5.28]); PT=0.20
def smin(a,b,k):
    h=np.clip(0.5+0.5*(b-a)/k,0,1); return b*(1-h)+a*h-k*h*(1-h)
SAG=0.25
def _ang(a,b): return np.arctan2(a[...,0]*b[...,1]-a[...,1]*b[...,0],(a*b).sum(-1))
def pw_C():
    d=PB-PA; c=np.linalg.norm(d); t=d/c; n=np.array([-t[1],t[0]])
    R=(c*c*0.25+SAG*SAG)/(2*SAG); return (PA+PB)*0.5+n*(R-SAG), R
def pw_len():
    C,R=pw_C(); return abs(_ang(PA-C,PB-C))*R
def pw_frame(xy):
    """(u along room face from free end, v out into the room) - arch_pwFrame"""
    C,R=pw_C(); a=PA-C; b=PB-C; d=xy-C; sg=np.sign(_ang(a,b))
    return np.stack([sg*_ang(a,d)*R, R-np.linalg.norm(d,axis=-1)],-1)
def pw_point(u,v):
    """inverse of pw_frame"""
    C,R=pw_C(); a=PA-C; sg=np.sign(_ang(a,PB-C)); th=np.arctan2(a[1],a[0])+sg*np.asarray(u)/R
    r=R-np.asarray(v); return np.stack([C[0]+r*np.cos(th),C[1]+r*np.sin(th)],-1)
def soffit2(xy):
    x,y=xy[...,0],xy[...,1]
    walls=np.minimum(np.minimum(x-SW,(D-SW)-y),np.minimum((W-SW)-x,y-ENTRY))
    walls=np.minimum(walls,(y-x+1.97)*0.70710678-SW)
    q=pw_frame(xy); qx,qy=q[...,0],q[...,1]; L=pw_len()
    cap=np.hypot(qx-np.clip(qx,0,L),qy+PT*0.5)-(SW+PT*0.5)
    behind=np.maximum(qy+PT*0.5,-qx)
    return smin(walls,np.minimum(cap,behind),0.25)
def contour(fn,x0,x1,y0,y1,h=0.01):
    # marching squares -> list of point arrays (unordered points are fine for chamfer fitting)
    xs=np.arange(x0,x1,h); ys=np.arange(y0,y1,h); X,Y=np.meshgrid(xs,ys); F=fn(np.stack([X,Y],-1))
    pts=[]
    for a,b,ax in ((F[:,:-1],F[:,1:],1),(F[:-1,:],F[1:,:],0)):
        m=(a*b)<0; t=a[m]/(a[m]-b[m])
        if ax==1: px=X[:,:-1][m]+t*h; py=Y[:,:-1][m]
        else: px=X[:-1,:][m]; py=Y[:-1,:][m]+t*h
        pts.append(np.stack([px,py],-1))
    return np.concatenate(pts)
def seg(a,b,step=0.02):
    a=np.array(a,float); b=np.array(b,float); n=max(2,int(np.linalg.norm(b-a)/step)+1)
    return a+(b-a)*np.linspace(0,1,n)[:,None]
def build():
    P=[]; G=[]
    def add(p,g): P.append(p); G.append(np.full(len(p),g))
    # soffit edge (fascia bottom z 3.00, fascia top/light slot z 3.07)
    c=contour(soffit2,0.2,6.2,2.84,6.6)
    c=c[(c[:,1]>ENTRY+0.05)]
    add(np.c_[c,np.full(len(c),SZ)],'soffit'); add(np.c_[c,np.full(len(c),3.07)],'cove')
    # entry zone ceiling edge along y=ENTRY handled by contour; wall-ceiling (soffit) junctions
    add(seg((0.0,D,SZ),(W,D,SZ)),'walltop'); add(seg((W,PB[1],SZ),(W,D,SZ)),'walltop')
    add(seg((0,ENTRY,SZ),(0,D,SZ)),'walltop')
    # vertical corners
    add(seg((0,D,0),(0,D,SZ)),'corner'); add(seg((W,D,0),(W,D,SZ)),'corner'); add(seg((W,PB[1],0),(W,PB[1],SZ)),'corner')
    # partition room face: top/bottom lines, free end verticals
    A2=pw_point(0.0,-PT); L=pw_len(); uu=np.linspace(0,L,int(L/0.02))
    add(seg((*PA,0.0),(*PA,SZ)),'pend'); add(seg((*A2,0.0),(*A2,SZ)),'pend')
    pf=pw_point(uu,0*uu)
    add(np.c_[pf,np.full(len(uu),SZ)],'ptop'); add(np.c_[pf,np.full(len(uu),1.10)],'pjoint')
    # floor lines
    add(seg((0,D,0.10),(W,D,0.10)),'base'); add(seg((W,PB[1],0.0),(W,D,0.0)),'floor')
    add(seg((0,0,0.0),(0,D,0.0)),'floor')
    # bench front edge (z 0.45) + bottom
    ub=np.linspace(-0.06,2.90,150); bp=pw_point(ub,0*ub+0.46)
    add(np.c_[bp,np.full(len(ub),0.45)],'bench'); add(np.c_[bp,np.full(len(ub),0.40)],'bench')
    # credenza (against end wall face x=6.161), top z .87, depth .58, length 1.36 from desk wall
    EX=6.161; cx=EX-0.58
    add(seg((cx,D,0.87),(cx,D-1.36,0.87)),'cred'); add(seg((cx,D,0.84),(cx,D-1.36,0.84)),'cred')
    add(seg((cx,D-1.36,0.0),(cx,D-1.36,0.87)),'cred'); add(seg((cx+.05,D-1.36,0.09),(cx+0.05,D,0.09)),'cred')
    add(seg((cx,D-1.36,0.87),(EX,D-1.36-0.30,0.87)),'cred')
    for z in (1.82,2.34):
        for zz in (z,z-0.04): add(seg((EX-0.25,D,zz),(EX-0.25,D-1.34,zz)),'shelf')
    # prints
    for px in (0.89,2.49,4.02):
        y=D-0.032; h=0.385
        for a,b in (((px-h,y,1.59-h),(px+h,y,1.59-h)),((px-h,y,1.59+h),(px+h,y,1.59+h)),((px-h,y,1.59-h),(px-h,y,1.59+h)),((px+h,y,1.59-h),(px+h,y,1.59+h))):
            add(seg(a,b),'print')
    # desks top front edge
    add(seg((0.18,D-0.66,0.74),(4.83,D-0.66,0.74)),'desk')
    # ceiling grid (only inside the field)
    gx=[1.70+1.2167*k for k in range(-1,4)]; gy=[3.74+0.6167*k for k in range(-1,5)]
    for X in gx:
        p=seg((X,2.8,FZ),(X,6.6,FZ),0.02); p=p[soffit2(p[:,:2])>0.03]; add(p,'grid')
    for Y in gy:
        p=seg((0.3,Y,FZ),(6.1,Y,FZ),0.02); p=p[soffit2(p[:,:2])>0.03]; add(p,'grid')
    # downlights / diffuser
    for c0,r in (((3.65,5.36),0.07),((5.67,5.36),0.07)):
        t=np.linspace(0,2*np.pi,40); add(np.c_[c0[0]+r*np.cos(t),c0[1]+r*np.sin(t),np.full(40,FZ)],'dl')
    d0=np.array([2.19,5.9]); h=0.30
    for a,b in (((-h,-h),(h,-h)),((h,-h),(h,h)),((h,h),(-h,h)),((-h,h),(-h,-h))):
        add(seg((*(d0+a),FZ),(*(d0+b),FZ)),'diff')
    # storefront
    for X in (0.09,0.96,1.0,1.92,1.97): add(seg((X,0,0),(X,0,2.85)),'sf')
    add(seg((0,0,2.85),(1.97,0,2.85)),'sf'); add(seg((0,0,0.0),(1.97,0,0.0)),'sf')
    r=np.array([1,1])/np.sqrt(2)
    for s in (0.0,0.9,1.8): q=np.array([1.97,0])+r*s; add(seg((*q,0),(*q,2.85)),'sf')
    q=np.array([1.97,0])+r*3.0; add(seg((1.97,0,2.85),(*q,2.85)),'sf'); add(seg((1.97,0,0),(*q,0)),'sf')
    add(seg((0,0,1.25),(1.97,0,1.25)),'frost'); add(seg((1.97,0,1.25),(*q,1.25)),'frost')
    return np.concatenate(P),np.concatenate(G)
if __name__=='__main__':
    P,G=build(); print(P.shape, {g:int((G==g).sum()) for g in np.unique(G)})
