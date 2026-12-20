#!/usr/bin/env python3
"""Writes s7.json: the room scene + look-at close-up cameras for the furniture."""
import json, numpy as np, sys, os
CAM4973={"pos": [3.99, 5.324, 1.343], "R_cv2world": [[0.2739771830054754, -0.3294592770586568, 0.9035447348927288], [-0.9617206044798228, -0.08850512219784315, 0.2593459509298515], [-0.00547559232854, -0.9400124616752334, -0.3410961591456572]], "f_px_long": 1787, "long_px": 2576, "portrait": False, "aspect": 1.3333333333333333, "note": "S7 refit on credenza corners"}
CAM4973["portrait"]=False
def look(pos, tgt, portrait=False, roll=0.0):
    p=np.array(pos,float); f=np.array(tgt,float)-p; f/=np.linalg.norm(f)
    r=np.cross(f,[0,0,1.0]); r/=np.linalg.norm(r); d=np.cross(f,r)
    R=np.stack([r,d,f],1)
    return {"pos":list(pos),"R_cv2world":R.tolist(),"f_px_long":1787,"long_px":2576,
            "portrait":portrait,"aspect":0.75 if portrait else 4/3,"note":"S7 look-at"}
cams={
 "s7_4973": CAM4973,
 "s7_credenza": look((4.55,5.55,1.45),(6.0,5.75,0.65)),
 "s7_shelves":  look((3.7,5.45,1.55),(6.1,5.65,1.55),portrait=True),
 "s7_desk":     look((2.55,5.15,1.45),(2.5,6.3,0.72)),
 "s7_grommet":  look((2.62,5.85,0.98),(2.48,6.36,0.74)),
 "s7_deskrow":  look((2.4,3.9,1.5),(2.5,6.4,0.7)),
 "s7_flap":     look((5.0,5.25,0.75),(5.67,5.3,0.6)),
 "s7_waste":    look((2.9,1.1,1.45),(2.45,2.3,0.7)),
}
here=os.path.dirname(os.path.abspath(__file__))
json.dump({"title":"S7 furniture test","include":["../../scenes/room.json"],"cameras":cams},
          open(os.path.join(here,"..","s7.json"),"w"),indent=1)
print("ok")
