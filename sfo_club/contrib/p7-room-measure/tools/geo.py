import numpy as np
f=1787.; W,H=1932,2576
R=np.load('/home/claude/p7/l64_R.npy')
Ki=np.linalg.inv(np.array([[f,0,W/2],[0,f,H/2],[0,0,1]]))
def ray(u,v): return R@(Ki@[u,v,1.])
def g(u,v):
    r=ray(u,v); return np.hypot(r[0],r[1])/(-r[2])
def floor(u,v,hc):
    r=ray(u,v); t=-hc/r[2]; return r*t
def on_ceiling(u,v,hz):  # hz above camera
    r=ray(u,v); t=hz/r[2]; return r*t
def on_Y(u,v,Y):
    r=ray(u,v); t=Y/r[1]; return r*t
def on_X(u,v,X):
    r=ray(u,v); t=X/r[0]; return r*t
