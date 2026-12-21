"""gridcrop.py IMG x0 y0 x1 y1 out [scale] [step] : crop with labelled full-res pixel grid for reading coordinates."""
import sys
from PIL import Image, ImageDraw
src,x0,y0,x1,y1,out=sys.argv[1],*map(int,sys.argv[2:6]),sys.argv[6]
sc=float(sys.argv[7]) if len(sys.argv)>7 else 1.0; st=int(sys.argv[8]) if len(sys.argv)>8 else 50
im=Image.open(src).convert('RGB').crop((x0,y0,x1,y1)); im=im.resize((int(im.width*sc),int(im.height*sc)))
d=ImageDraw.Draw(im)
for x in range((x0//st+1)*st,x1,st):
    X=(x-x0)*sc; big=x%(st*2)==0; d.line([(X,0),(X,im.height)],fill=(255,0,0) if big else (255,150,150),width=1)
    if big: d.text((X+2,2),str(x),fill=(255,255,0))
for y in range((y0//st+1)*st,y1,st):
    Y=(y-y0)*sc; big=y%(st*2)==0; d.line([(0,Y),(im.width,Y)],fill=(0,200,255) if big else (150,220,255),width=1)
    if big: d.text((2,Y+2),str(y),fill=(0,255,0))
im.save(out,quality=90)
