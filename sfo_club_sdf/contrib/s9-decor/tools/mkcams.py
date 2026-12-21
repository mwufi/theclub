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
 "s9_top":     look((5.05,5.55,2.62),(6.08,5.90,2.55),35),
 "s9_low":     look((5.10,5.55,2.10),(6.08,5.95,1.97),35),
 "s9_fern":    look((5.45,5.55,2.70),(6.05,5.68,2.62),50),
 "s9_desk":    look((1.80,5.50,1.12),(2.20,6.25,0.80),35),
 "s9_bags":    look((2.05,4.25,0.95),(2.82,5.36,0.32),32),
}
import os
cams["s9_4972"]=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"cam_4972.json")))
scene={"title":"S9 decor test","include":["../../scenes/room.json"],
       "cameras":cams}
json.dump(scene,open(sys.argv[1],'w'),indent=1)
