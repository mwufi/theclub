import numpy as np, pickle, sys
name,W,H,sx,sy=sys.argv[1],float(sys.argv[2]),float(sys.argv[3]),float(sys.argv[4]),float(sys.argv[5])
o=pickle.load(open(name+'_vps.pkl','rb')); import os; f=float(os.environ.get("F","1787"))
Ki=np.linalg.inv(np.array([[f,0,W/2],[0,f,H/2],[0,0,1]]))
def d(v): r=Ki@(v/v[2]); return r/np.linalg.norm(r)
dx=sx*d(o['x'][0]); dy=sy*d(o['y'][0])
dy=dy-(dy@dx)*dx; dy/=np.linalg.norm(dy); dz=np.cross(dx,dy)
print('dz',dz); np.save(name+'_R0.npy',np.array([dx,dy,dz]))
