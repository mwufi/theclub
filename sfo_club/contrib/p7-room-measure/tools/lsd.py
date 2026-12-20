import cv2, numpy as np, sys, json
src,out,minlen=sys.argv[1],sys.argv[2],float(sys.argv[3])
img=cv2.imread(src)  # cv2 ignores exif? use PIL transposed copy
from PIL import Image, ImageOps
img=cv2.cvtColor(np.array(ImageOps.exif_transpose(Image.open(src)).convert('RGB')),cv2.COLOR_RGB2BGR)
g=cv2.cvtColor(img,cv2.COLOR_BGR2GRAY)
lsd=cv2.createLineSegmentDetector()
L=lsd.detect(g)[0].reshape(-1,4)
ln=np.hypot(L[:,2]-L[:,0],L[:,3]-L[:,1])
L=L[ln>minlen]
np.save(out+'.npy',L)
vis=img.copy()//2
for i,(x0,y0,x1,y1) in enumerate(L):
    a=np.degrees(np.arctan2(y1-y0,x1-x0))%180
    col=tuple(int(c) for c in cv2.applyColorMap(np.uint8([[a/180*255]]),cv2.COLORMAP_HSV)[0,0])
    cv2.line(vis,(int(x0),int(y0)),(int(x1),int(y1)),col,3)
    cv2.putText(vis,str(i),(int((x0+x1)/2),int((y0+y1)/2)),cv2.FONT_HERSHEY_SIMPLEX,0.8,(255,255,255),2)
cv2.imwrite(out+'.jpg',cv2.resize(vis,None,fx=0.5,fy=0.5))
print(len(L))
