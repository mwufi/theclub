#!/usr/bin/env python3
"""Add look-at cameras to a scene JSON: mkcams.py scene.json name px py pz lx ly lz [f_px_long] ..."""
import json, sys, numpy as np
def cam(pos, look, f=2000, aspect=4/3):
    pos=np.array(pos,float); fwd=np.array(look,float)-pos; fwd/=np.linalg.norm(fwd)
    right=np.cross(fwd,[0,0,1]); right/=np.linalg.norm(right); down=np.cross(fwd,right)
    R=np.stack([right,down,fwd],1)
    return {"pos":pos.tolist(),"R_cv2world":R.tolist(),"f_px_long":f,"long_px":2576,"portrait":False,"aspect":aspect}
s=json.load(open(sys.argv[1])); a=sys.argv[2:]
while a:
    n=a[0]; v=list(map(float,a[1:7])); f=float(a[7]) if len(a)>7 and not a[7][0].isalpha() else 2000
    s.setdefault("cameras",{})[n]=cam(v[:3],v[3:],f); a=a[8:] if len(a)>7 and not a[7][0].isalpha() else a[7:]
json.dump(s,open(sys.argv[1],'w'),indent=1)
