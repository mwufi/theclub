import sys
from PIL import Image, ImageDraw
# usage: crop.py img x0 y0 x1 y1 scale step out
src,x0,y0,x1,y1,s,st,out=sys.argv[1],*map(int,sys.argv[2:8]),sys.argv[8]
im=Image.open(src).convert('RGB').crop((x0,y0,x1,y1)); im=im.resize(((x1-x0)*s,(y1-y0)*s),Image.LANCZOS)
d=ImageDraw.Draw(im)
for x in range((x0//st+1)*st,x1,st):
    X=(x-x0)*s; d.line([(X,0),(X,im.size[1])],fill=(0,255,255) if x%(st*5)==0 else (0,120,160),width=1); d.text((X+2,2),str(x),fill=(255,255,0))
for y in range((y0//st+1)*st,y1,st):
    Y=(y-y0)*s; d.line([(0,Y),(im.size[0],Y)],fill=(0,255,255) if y%(st*5)==0 else (0,120,160),width=1); d.text((2,Y+2),str(y),fill=(255,255,0))
im.save(out)
