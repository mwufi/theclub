import numpy as np, json
A=np.array([2.1,2.45]); B=np.array([6.2,5.28]); SAG=0.25; W=0.40; T=0.20; EY=2.838
d=B-A; c=np.linalg.norm(d); t=d/c; n=np.array([-t[1],t[0]])
R=(c*c/4+SAG**2)/(2*SAG); C=(A+B)/2+n*(R-SAG)
a0=np.arctan2(*(A-C)[::-1]); a1=np.arctan2(*(B-C)[::-1]); sg=np.sign(a1-a0)
def at(u,v): ang=a0+sg*u/R; r=R-v; return C+r*np.array([np.cos(ang),np.sin(ang)])
L=abs(a1-a0)*R
pts=[(0.4,EY),(0.4,6.24),(5.8,6.24)]
# down x=5.8 to the partition offset curve
us=np.linspace(L,0,200); curve=[at(u,W) for u in us]
i0=[i for i,p in enumerate(curve) if p[0]<=5.8][0]
pts.append(tuple(curve[i0]))
for u in np.linspace(us[i0],0,7)[1:]: pts.append(tuple(at(u,W)))
# cap around the free end (centre u=0, v=-T/2, radius W+T/2) until it meets y=EY
cen=at(0,-T/2); tang=-sg*np.array([-np.sin(a0),np.cos(a0)])  # direction of decreasing u
nr=(at(0,W)-cen)/np.linalg.norm(at(0,W)-cen)
for th in np.linspace(0,np.pi/2,10)[1:]:
    p=cen+(W+T/2)*(np.cos(th)*nr+np.sin(th)*tang/np.linalg.norm(tang))
    if p[1]<EY: break
    pts.append(tuple(p))
pts.append((pts[-1][0]-0.0,EY)); pts=[(round(float(x),3),round(float(y),3)) for x,y in pts]
print(json.dumps(pts)); print('L=%.3f R=%.2f'%(L,R))
