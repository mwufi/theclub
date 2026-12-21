import sys
from PIL import Image, ImageDraw
# ticks.py src out [x0 y0 x1 y1 scale]
src,out=sys.argv[1],sys.argv[2]
im=Image.open(src).convert('RGB'); W,H=im.size
x0,y0,x1,y1,s=(list(map(int,sys.argv[3:8])) if len(sys.argv)>3 else [0,0,W,H,1])
im=im.crop((x0,y0,x1,y1)).resize(((x1-x0)*s,(y1-y0)*s),Image.LANCZOS)
ov=Image.new('RGBA',im.size,(0,0,0,0)); d=ImageDraw.Draw(ov)
st=50 if s==1 else (20 if s==2 else 10)
for x in range((x0//st+1)*st,x1,st):
    X=(x-x0)*s; d.line([(X,0),(X,im.size[1])],fill=(255,0,255,110 if x%100==0 else 50),width=1); d.text((X+2,2),str(x),fill=(255,255,0,255)); d.text((X+2,im.size[1]-12),str(x),fill=(255,255,0,255))
for y in range((y0//st+1)*st,y1,st):
    Y=(y-y0)*s; d.line([(0,Y),(im.size[0],Y)],fill=(255,0,255,110 if y%100==0 else 50),width=1); d.text((2,Y+2),str(y),fill=(255,255,0,255)); d.text((im.size[0]-30,Y+2),str(y),fill=(255,255,0,255))
Image.alpha_composite(im.convert('RGBA'),ov).convert('RGB').save(out,quality=90)
