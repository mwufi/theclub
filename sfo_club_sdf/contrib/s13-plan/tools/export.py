import numpy as np, json, sys
sys.argv=[sys.argv[0]]
import ba2
from ba2 import *
x=np.load('xsol.npy'); cams,fs,P=unpack(x)
out={}
for v in vlist:
    R,p=cams[v]; W,H=VIEWS[v]['W'],VIEWS[v]['H']; f=fs[VIEWS[v]['fg']]
    key=v if v.startswith('IMG') else 'video_t'+v[1:].replace('p','.')
    long=max(W,H)
    out[key]=dict(pos=[round(float(a),4) for a in p],R_cv2world=R.round(6).tolist(),
        f_px_long=round(float(f*(2576/long if v.startswith('IMG') else 1)),1),long_px=2576 if v.startswith('IMG') else long,
        portrait=bool(H>W),aspect=round(W/H,4),note='S13 joint refit')
json.dump(out,open('cams_solved.json','w'),indent=1)
yx=lambda X: P['pa']+P['pb']*(X-4)+P['pc']*(X-4)**2
json.dump({k:float(v) for k,v in P.items()},open('params_solved.json','w'),indent=1)
print(json.dumps({k:round(float(P[k]),3) for k in INIT if k in P}))
