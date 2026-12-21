"""Draw lattice member outlines (front plane x=0) over a photo: overlay.py layout.json IMG_4965 out.jpg [crop x0 y0 x1 y1]"""
import json,numpy as np,sys
from PIL import Image,ImageDraw
S3=3**0.5
def members(spec):
  if isinstance(spec,dict):            # layout.json: end points from gen_layout
    import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import gen_layout as g
    out=[]
    for kind,off,ea,eb,lev in spec['members']:
      cl=g.line({'h':'r','v':'v','+':'+','-':'-'}[kind]+str(off)); out.append((g.isect(cl,g.line(ea)),g.isect(cl,g.line(eb))))
    return out
  out=[]
  for kind,a,u0,u1 in spec:
    if kind=='h': out.append(((u0,a),(u1,a)))
    elif kind=='+': out.append(((a+u0/S3,u0),(a+u1/S3,u1)))   # z=S3*(y-c)
    elif kind=='v': out.append(((a,u0),(a,u1)))
    else: out.append(((a-u0/S3,u0),(a-u1/S3,u1)))             # z=S3*(d-y)
  return out
def draw(cam,spec,outp,X=0.0,w=0.075,crop=None):
  c=json.load(open('/home/claude/sfo_sdf/core/cams.json'))[cam]
  from PIL import ImageOps; im=ImageOps.exif_transpose(Image.open(f'/mnt/project-files/sfo_club/ref/full/{cam}.jpeg')).convert('RGB'); W,H=im.size
  R=np.array(c['R_cv2world']); P=np.array(c['pos']); f=c['f_px_long']*max(W,H)/c['long_px']
  def pr(y,z):
    q=(np.array([X,y,z])-P)@R; return (f*q[0]/q[2]+W/2, f*q[1]/q[2]+H/2)
  d=ImageDraw.Draw(im)
  for (y0,z0),(y1,z1) in members(spec):
    t=np.array([y1-y0,z1-z0]); t/=np.linalg.norm(t); n=np.array([-t[1],t[0]])*w/2
    pts=[(y0+n[0],z0+n[1]),(y1+n[0],z1+n[1]),(y1-n[0],z1-n[1]),(y0-n[0],z0-n[1])]
    d.polygon([pr(*p) for p in pts],outline=(0,255,255))
    d.line([pr(y0,z0),pr(y1,z1)],fill=(255,0,255),width=2)
  if crop: im=im.crop(crop)
  im.save(outp)
if __name__=='__main__':
  spec=json.load(open(sys.argv[1])); draw(sys.argv[2],spec,sys.argv[3],crop=tuple(map(int,sys.argv[4:8])) if len(sys.argv)>4 else None)
