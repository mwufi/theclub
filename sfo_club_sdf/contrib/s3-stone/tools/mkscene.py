import json, math, numpy as np
def look(pos, tgt, hfov=68, aspect=4/3, long_px=1200):
    pos=np.array(pos,float); f=np.array(tgt,float)-pos; f/=np.linalg.norm(f)
    r=np.cross(f,[0,0,1]); r/=np.linalg.norm(r); d=np.cross(f,r)  # cv: x right, y down, z fwd
    R=np.stack([r,d,f],1)
    return {"pos":pos.tolist(),"R_cv2world":R.tolist(),"f_px_long":0.5*long_px/math.tan(math.radians(hfov/2)),"long_px":long_px,"portrait":False,"aspect":aspect}
cams={
 "stone_macro": look([2.2,6.3,1.42],[2.55,6.64,1.32]),   # ~0.5 m, oblique, like IMG_4966
 "stone_front": look([2.4,5.9,1.35],[2.4,6.64,1.35],hfov=50),
 "stone_graze": look([0.6,5.0,1.6],[3.2,6.64,1.5],hfov=60),
 "stone_corner": look([1.0,5.2,1.5],[-0.1,6.64,1.2],hfov=70),
}
scene={"title":"S3 stone look-dev","modules":["modules/stone.glsl","contrib/s3-stone/testroom.glsl"],
 "env":[0.05,0.045,0.04],"exposure":0.0,"wb":[1,0.97,0.9],"look":0,"maxBounce":3,
 "lights":[
  {"type":"rect","pos":[3.1,6.25,3.0],"size":[0.03,6.2],"u":[0,1,0],"v":[1,0,0],"color":[1,0.8,0.6],"power":400},
  {"type":"spot","pos":[2.6,6.35,3.0],"dir":[0,0.25,-1],"angle":60,"blend":0.5,"radius":0.03,"color":[1,0.85,0.7],"power":600},
  {"type":"sphere","pos":[1.5,4.0,2.5],"radius":0.2,"color":[1,0.9,0.8],"power":150}],
 "cameras":cams}
json.dump(scene,open('/home/claude/sfo_sdf/contrib/s3-stone/stone_test.json','w'),indent=1)
