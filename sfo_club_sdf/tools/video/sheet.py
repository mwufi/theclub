# contact sheet: video frame | render, for a list of path indices
import sys,glob,os;from PIL import Image
rd=sys.argv[1]; out=sys.argv[2]; idx=[int(a) for a in sys.argv[3:]]
w,h=180,320; S=Image.new('RGB',(w*2*min(len(idx),6),h*((len(idx)+5)//6)))
for j,i in enumerate(idx):
    a=Image.open('work/frames/f_%03d.jpg'%(i+1)).resize((w,h)); p='%s/r_%03d.png'%(rd,i)
    b=Image.open(p).resize((w,h)) if os.path.exists(p) else Image.new('RGB',(w,h))
    S.paste(a,((j%6)*2*w,(j//6)*h)); S.paste(b,((j%6)*2*w+w,(j//6)*h))
S.save(out)
