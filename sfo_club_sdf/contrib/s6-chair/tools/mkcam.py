#!/usr/bin/env python3
"""look-at camera in the cams.json format.  mkcam.py name px py pz tx ty tz [f_scale]  -> prints JSON entry"""
import sys, json, numpy as np
def cam(pos, tgt, fs=1.0, portrait=False):
    pos=np.array(pos,float); f=np.array(tgt,float)-pos; f/=np.linalg.norm(f)
    r=np.cross(f,[0,0,1.0]); r/=np.linalg.norm(r); d=np.cross(f,r)   # cv: x right, y down, z fwd
    R=np.stack([r,d,f],1)
    return {"pos":list(pos),"R_cv2world":R.tolist(),"f_px_long":1787*fs,"long_px":2576,"portrait":portrait,"aspect":0.75 if portrait else 4/3}
if __name__=="__main__":
    a=sys.argv; print(json.dumps({a[1]:cam(list(map(float,a[2:5])),list(map(float,a[5:8])),float(a[8]) if len(a)>8 else 1.0)}))
