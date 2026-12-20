#!/usr/bin/env python3
"""S7: refit the IMG_4973 camera (incl. focal length) on credenza corners picked in the 1200 px photo.
Unknowns: camera pos+rot, focal, credenza depth D, back length L, front-right offset s (right end skew)."""
import numpy as np, json
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Rot
I=np.array([(240,365),(395,322),(854,336),(1032,434),(292,683),(975,755),(480,665),(395,600)],float)
XE=6.161
def W(D,L,s):
    xf=XE-D; yR=6.64-L
    return np.array([(xf,6.637,0.87),(XE,6.637,0.87),(XE,yR,0.87),(xf,yR-s,0.87),(xf+0.02,6.62,0.0),
                     (xf+0.02,yR-s+0.004,0.09),(xf+0.02,6.184,0.09),(XE,6.64,0.0)])   # last: stone/end-wall floor corner (behind? use knee back)
R0=np.array(json.load(open('/home/claude/sfo_sdf/core/cams.json'))['IMG_4973']['R_cv2world'])
def proj(x):
    R=Rot.from_rotvec(x[3:6]).as_matrix()@R0; v=(W(*x[7:10])-x[:3])@R; f=x[6]
    return np.stack([600+f*v[:,0]/v[:,2],450+f*v[:,1]/v[:,2]],1),R
n=7  # use first 7 points
def r(x): return (proj(x)[0][:n]-I[:n]).ravel()
best=None
for f0 in (400,600,832):
  for s0 in (0.0,0.3):
    o=least_squares(r,np.r_[4.2,5.6,1.4,0,0,0,f0,0.55,1.9,s0],bounds=([2,4,0.8,-1,-1,-1,250,0.4,1.4,-0.2],[5.5,6.5,2.0,1,1,1,1500,0.75,2.3,0.6]))
    if best is None or o.cost<best.cost: best=o
x=best.x; P,R=proj(x)
print('pos',x[:3].round(3),'f',x[6].round(0),'D L s',x[7:].round(3),'rms',np.sqrt(np.mean(best.fun**2)).round(1))
print((P[:n]-I[:n]).round(0).tolist())
json.dump({"pos":x[:3].round(3).tolist(),"R_cv2world":R.tolist(),"f_px_long":float(x[6]*2576/1200),"long_px":2576,"portrait":False,"aspect":4/3,
  "note":"S7 refit on credenza corners (focal free)"},open('/tmp/cam4973.json','w'))
