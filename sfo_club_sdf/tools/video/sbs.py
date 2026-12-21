# video | render side-by-side MP4 from a render dir (r_XXX.png indexed by path frame) + the 12 fps stills
#   python tools/video/sbs.py <renderdir> <out.mp4> [label]
import sys,os,subprocess,glob
from PIL import Image,ImageDraw
rd,out=sys.argv[1],sys.argv[2]; label=sys.argv[3] if len(sys.argv)>3 else 'SDF render'
tmp=out+'_frames'; os.makedirs(tmp,exist_ok=True)
rs=sorted(glob.glob(rd+'/r_*.png')); n=0; w=360; h=640
last=None
for i in range(86):
    p='%s/r_%03d.png'%(rd,i)
    if os.path.exists(p): last=Image.open(p).convert('RGB').resize((w,h),Image.LANCZOS)
    if last is None: continue
    a=Image.open('work/frames/f_%03d.jpg'%(i+1)).convert('RGB').resize((w,h),Image.LANCZOS)
    S=Image.new('RGB',(2*w,h+28),(12,12,12)); S.paste(a,(0,28)); S.paste(last,(w,28))
    d=ImageDraw.Draw(S); d.text((8,8),'phone video  t=%.2fs'%(i/12),fill=(230,230,230)); d.text((w+8,8),label,fill=(230,230,230))
    S.save('%s/s_%03d.jpg'%(tmp,n),quality=92); n+=1
subprocess.run(['ffmpeg','-y','-v','error','-framerate','12','-i',tmp+'/s_%03d.jpg','-c:v','libx264','-pix_fmt','yuv420p','-crf','20','-movflags','+faststart',out],check=True)
print(n,'frames ->',out)
