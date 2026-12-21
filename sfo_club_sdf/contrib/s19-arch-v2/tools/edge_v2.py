"""Inner soffit edge (cove LED path) for arch.glsl v2: numpy port of arch_soffit2, guide path projected onto
its zero set. Prints the polyline counter-clockwise like S2's edge.py. Keep constants in sync with arch.glsl."""
import numpy as np, json
A=np.array([1.601,2.356]); B=np.array([6.306,5.309]); SAG=-0.17; W=0.40; T=0.20; EY=2.838; AW=6.306; AD=6.64
d=B-A; c=np.linalg.norm(d); t=d/c; n=np.array([-t[1],t[0]]); s=abs(SAG); R=(c*c/4+s*s)/(2*s)
C=(A+B)/2+n*np.sign(SAG)*(R-s)
def ang(a,b): return np.arctan2(a[0]*b[1]-a[1]*b[0], a@b)
sg=np.sign(ang(A-C,B-C)); L=abs(ang(A-C,B-C))*R
def frame(p): dd=p-C; return np.array([sg*ang(A-C,dd)*R, np.sign(SAG)*(R-np.linalg.norm(dd))])
def smin(a,b,k): h=max(k-abs(a-b),0)/k; return min(a,b)-h*h*k*0.25
def soffit2(p):
    x,y=p; walls=min(min(x-W,(AD-W)-y),min((AW-W)-x,y-EY)); walls=min(walls,(y-x+1.97)*0.70710678-W)
    q=frame(p); cap=np.hypot(q[0]-np.clip(q[0],0,L), q[1]+T*0.5)-(W+T*0.5); behind=max(q[1]+T*0.5,-q[0])
    return smin(walls,min(cap,behind),0.25)
def at(u,v): a0=np.arctan2(*(A-C)[::-1]); ang_=a0+sg*u/R; r=R-np.sign(SAG)*v; return C+r*np.array([np.cos(ang_),np.sin(ang_)])
def proj(p):
    p=np.array(p,float)
    for _ in range(30):
        f=soffit2(p)
        if abs(f)<1e-6: break
        e=1e-4; g=np.array([soffit2(p+[e,0])-f, soffit2(p+[0,e])-f])/e; p=p-f*g/(g@g)
    return p
guide=[(0.4,EY),(0.4,4.5),(0.4,6.24),(3.0,6.24),(AW-0.4,6.24)]
# end wall down to the partition offset
guide+= [(AW-0.4,y) for y in np.linspace(6.0,5.6,3)]
guide+= [tuple(at(u,W)) for u in np.linspace(L-0.6,0,8)]
cen=at(0,-T/2); dirU=at(-0.01,-T/2)-cen; dirU/=np.linalg.norm(dirU); nr=at(0,W)-cen; nr/=np.linalg.norm(nr)
for th in np.linspace(0,np.pi/2,6)[1:]:
    p=cen+(W+T/2)*(np.cos(th)*nr+np.sin(th)*dirU)
    if p[1]<EY+0.02: break
    guide.append(tuple(p))
pts=[proj(g) for g in guide]
pts.append(np.array([pts[-1][0],EY])) if abs(pts[-1][1]-EY)>0.01 else None
out=[(round(float(x),3),round(float(y),3)) for x,y in pts]
# drop near-duplicates
o2=[out[0]]
for p in out[1:]:
    if np.hypot(p[0]-o2[-1][0],p[1]-o2[-1][1])>0.05: o2.append(p)
print(json.dumps(o2)); print('L=%.3f R=%.2f C=%s max|f|=%.4f'%(L,R,np.round(C,3),max(abs(soffit2(np.array(p))) for p in o2)))
