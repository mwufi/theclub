import numpy as np,json,sys
def look(pos,tgt,portrait=False,up=(0,0,1)):
  pos=np.array(pos,float); f=np.array(tgt,float)-pos; f/=np.linalg.norm(f)
  r=np.cross(f,up); r/=np.linalg.norm(r); d=np.cross(f,r)   # cv: x right, y down, z fwd
  R=np.stack([r,d,f],1)
  return {"pos":list(pos),"R_cv2world":R.tolist(),"f_px_long":1787,"long_px":2576,"portrait":portrait,"aspect":0.75 if portrait else 4/3,"note":"S4 look-at"}
cams={
 "S4_4967":look((0.80,4.50,1.55),(0.0,4.55,2.35)),
 "S4_moss_macro":look((0.32,4.45,2.05),(-0.08,4.52,2.22)),
 "S4_joint":look((0.45,5.0,1.75),(0.0,5.12,1.70)),
 "S4_wall":look((3.2,3.3,1.55),(0.0,3.5,1.55)),
 "S4_door":look((1.9,2.4,1.5),(0.0,1.2,1.2)),
}
room=json.load(open('/home/claude/sfo_sdf/scenes/room.json'))
mods=[m for m in room["modules"] if any(k in m for k in sys.argv[1:])] if len(sys.argv)>1 else room["modules"]
sc={"title":"S4 lattice look-dev (room + cameras)","include":["../../scenes/lighting.json"],"modules":["../../"+m for m in mods],"cameras":cams}
json.dump(sc,open('lattice_test.json','w'),indent=1)
