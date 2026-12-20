#!/usr/bin/env python3
"""Writes the S9 test scene (room + stand-in shelves + close-up look-at cameras)."""
import json, numpy as np, sys
def look(pos, tgt, f_mm=24.0, aspect=4/3, portrait=False):
    pos=np.array(pos,float); fwd=np.array(tgt,float)-pos; fwd/=np.linalg.norm(fwd)
    right=np.cross(fwd,[0,0,1]); right/=np.linalg.norm(right); down=np.cross(fwd,right)
    R=np.stack([right,down,fwd],1)   # world = R * cv
    return {"pos":list(pos),"R_cv2world":R.tolist(),"f_px_long":2576*f_mm/34.6,"long_px":2576,
            "portrait":portrait,"aspect":aspect,"lookat":list(tgt)}
cams={
 "s9_shelves": look((4.80,5.35,2.05),(6.1,6.0,2.10),30),
 "s9_top":     look((5.30,5.82,2.52),(6.08,6.02,2.45),35),
 "s9_low":     look((5.35,5.85,2.00),(6.08,5.95,1.92),35),
 "s9_fern":    look((5.60,5.70,2.62),(6.05,5.84,2.52),50),
 "s9_desk":    look((0.95,5.55,1.10),(1.15,6.25,0.80),35),
 "s9_bags":    look((1.25,3.85,0.95),(2.15,4.95,0.30),30),
}
scene={"title":"S9 decor test","include":["../../scenes/room.json"],
       "cameras":cams}
json.dump(scene,open(sys.argv[1],'w'),indent=1)
