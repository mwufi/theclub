import sys
from PIL import Image, ImageOps, ImageDraw
src,out,x0,y0,x1,y1,scale,step=sys.argv[1],sys.argv[2],*map(float,sys.argv[3:9])
im=ImageOps.exif_transpose(Image.open(src)).convert('RGB')
im=im.crop((int(x0),int(y0),int(x1),int(y1)))
im=im.resize((int(im.width*scale),int(im.height*scale)))
d=ImageDraw.Draw(im)
s=int(step)
import math
for X in range(int(math.ceil(x0/s))*s,int(x1),s):
    px=(X-x0)*scale; d.line([(px,0),(px,im.height)],fill=(255,0,0) if X%(5*s)==0 else (0,255,255),width=1)
    d.text((px+2,2),str(X),fill=(255,0,0))
for Y in range(int(math.ceil(y0/s))*s,int(y1),s):
    py=(Y-y0)*scale; d.line([(0,py),(im.width,py)],fill=(255,0,0) if Y%(5*s)==0 else (0,255,255),width=1)
    d.text((2,py+2),str(Y),fill=(255,0,0))
im.save(out,quality=90)
print(im.size)
