#!/usr/bin/env python3
"""Write look-at cameras (core/cams.json format) for the S8 close-ups into a scene JSON."""
import json, sys, numpy as np
def look(pos, tgt, f_long=1787, long_px=2576, portrait=False, up=(0,0,1)):
    pos=np.array(pos,float); fwd=np.array(tgt,float)-pos; fwd/=np.linalg.norm(fwd)
    right=np.cross(fwd,up); right/=np.linalg.norm(right); down=np.cross(fwd,right)
    R=np.stack([right,down,fwd],1)
    return dict(pos=list(pos),R_cv2world=R.tolist(),f_px_long=f_long,long_px=long_px,portrait=portrait,aspect=0.75 if portrait else 4/3)
cams={
 "s8_print1": look([0.715,5.55,1.6],[0.715,6.64,1.592], f_long=3900),
 "s8_print2": look([2.296,5.55,1.6],[2.296,6.64,1.605], f_long=3900),
 "s8_print3": look([3.852,5.55,1.6],[3.852,6.64,1.611], f_long=3900),
 "s8_wall":   look([2.45,3.2,1.45],[2.45,6.64,1.3], f_long=1500),
 "s8_plates": look([3.732,6.05,1.05],[3.81,6.64,0.88], f_long=2400),
 "s8_ceiling":look([3.3,3.9,1.5],[3.3,5.3,3.12], f_long=1300),
 "s8_ceil_close":look([2.1,4.6,2.3],[2.0,5.4,3.12], f_long=1800),
 "s8_ceil_diff":look([2.4,5.2,2.4],[2.19,5.9,3.12], f_long=1800),
 "s8_sign":  look([3.732,6.25,0.86],[3.732,6.585,0.81], f_long=2600),
 "s8_dl":    look([3.4,4.9,2.6],[3.65,5.36,3.12], f_long=3000),
 "s8_thermo": look([0.2,6.2,1.25],[0.12,6.64,1.2], f_long=2600),
}
out=sys.argv[1]; sc=json.load(open(out)); sc["cameras"]=cams; json.dump(sc,open(out,'w'),indent=1); print("cams ->",out)
