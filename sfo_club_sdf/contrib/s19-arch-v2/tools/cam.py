"""Look-at camera helper: python3 cam.py name px py pz tx ty tz [f_px_long] [portrait] -> prints JSON camera entry."""
import json, sys, numpy as np
def lookat(pos, tgt, f=1787, portrait=False, up=(0,0,1)):
    pos=np.array(pos,float); z=np.array(tgt,float)-pos; z/=np.linalg.norm(z)
    x=np.cross(z, up); x/=np.linalg.norm(x); y=np.cross(z, x)
    R=np.stack([x,y,z],1)   # columns: cv x (right), y (down), z (forward) in world
    return {"pos":list(pos),"R_cv2world":R.tolist(),"f_px_long":f,"long_px":2576,"portrait":portrait,
            "aspect":0.75 if portrait else 4/3,"lookat":list(tgt),"note":"s19 look-at"}
if __name__=="__main__":
    a=sys.argv[1:]; v=list(map(float,a[1:7]))
    print(json.dumps({a[0]:lookat(v[:3],v[3:6], float(a[7]) if len(a)>7 else 1787, len(a)>8 and a[8]=='1')}))
