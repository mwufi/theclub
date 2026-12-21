#!/usr/bin/env python3
"""Writes the S14 look-dev scenes: stone_test.json (macro/mid cams) and atlas.json (designs in a grid)."""
import json, math, numpy as np, os
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def look(pos, tgt, hfov=68, aspect=4/3, long_px=1200):
    pos=np.array(pos,float); f=np.array(tgt,float)-pos; f/=np.linalg.norm(f)
    r=np.cross(f,[0,0,1]); r/=np.linalg.norm(r); d=np.cross(f,r)
    return {"pos":pos.tolist(),"R_cv2world":np.stack([r,d,f],1).tolist(),
            "f_px_long":0.5*long_px/math.tan(math.radians(hfov/2)),"long_px":long_px,"portrait":False,"aspect":aspect}
cove = {"type":"rect","pos":[3.1,6.30,3.0],"size":[0.03,6.2],"u":[0,1,0],"v":[1,0,0],"color":[1,0.8,0.6],"power":500}
mods = ["modules/stone.glsl","contrib/s3-stone/testroom.glsl"]
base = {"env":[0.05,0.045,0.04],"exposure":-0.7,"wb":[1,0.97,0.9],"look":0,"maxBounce":3}
test = dict(base, title="S14 stone look-dev", modules=mods, lights=[cove,
  {"type":"spot","pos":[2.6,6.35,3.0],"dir":[0,0.25,-1],"angle":60,"blend":0.5,"radius":0.03,"color":[1,0.85,0.7],"power":600},
  {"type":"sphere","pos":[1.5,4.0,2.5],"radius":0.2,"color":[1,0.9,0.8],"power":150}],
  cameras={
   # ~0.45 m, oblique along the wall, light from above: framed like IMG_4966
   "s14_macro": look([2.36,6.38,1.40],[2.62,6.64,1.30],hfov=64),
   # ~1.2 m, looking up the wall: like the stone fields in IMG_4967
   "s14_mid": look([2.4,5.45,1.25],[2.3,6.64,1.75],hfov=60),
   "s14_front": look([2.4,5.9,1.35],[2.4,6.64,1.35],hfov=50),
  })
json.dump(test, open(os.path.join(D,"stone_test.json"),"w"), indent=1)
# atlas: 9 design columns x 8 rows (orientations 0..3 twice), no column stagger, grazing strip above
atlas = dict(base, title="S14 design atlas", modules=mods, defines=["STONE_ATLAS"], lights=[
  {"type":"rect","pos":[0.42,6.50,0.75],"size":[0.02,1.6],"u":[0,1,0],"v":[1,0,0],"color":[1,0.95,0.9],"power":60},
  {"type":"sphere","pos":[0.42,5.2,0.3],"radius":0.3,"color":[1,1,1],"power":6}],
  cameras={"s14_atlas": look([0.5325,5.14,0.292],[0.5325,6.64,0.292],hfov=42,aspect=2.7)})
json.dump(atlas, open(os.path.join(D,"atlas.json"),"w"), indent=1)
print("ok")
