"""Region medians of per-light-group passes vs the photo (IMG_4964 regions)."""
import sys, os; sys.path.insert(0, os.path.dirname(__file__)); import look, numpy as np
from PIL import Image
P=np.asarray(Image.open('/mnt/project-files/sfo_club/ref/IMG_4964.jpeg').convert('RGB')).astype(float)/255
def reg(x,x0,x1,y0,y1): h,w=x.shape[:2]; return x[int(y0/10*h):int(y1/10*h), int(x0/10*w):int(x1/10*w)].reshape(-1,3)
R=[("wall",(0.5,5,4.4,4.6),(0.3,5,3.3,4.4)),("mat",(1.85,2.05,5.0,5.4),(0.7,0.9,5.0,5.4)),("carpet",(0.5,3,8.6,9.6),(0.3,2.5,8.6,9.8)),("ceiling",(1,4,0.5,1.8),(1,4,0.5,1.8))]
L={v:look.load(f'out/pass_{v}.f32') for v in sys.argv[1:]}
Y=lambda c: c@[0.2126,0.7152,0.0722]
for n,r,p in R: print(n, {v:round(float(np.median(Y(reg(a,*r)))),4) for v,a in L.items()}, 'photo sRGB',(reg(P,*p).mean(0)*255).round())
