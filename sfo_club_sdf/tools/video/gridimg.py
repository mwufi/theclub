import cv2,sys
im=cv2.imread(sys.argv[1]); H,W=im.shape[:2]
for x in range(0,W,50): cv2.line(im,(x,0),(x,H),(0,0,255) if x%100==0 else (0,128,255),1); cv2.putText(im,str(x),(x+2,12),0,0.35,(0,0,255),1)
for y in range(0,H,50): cv2.line(im,(0,y),(W,y),(0,0,255) if y%100==0 else (0,128,255),1); cv2.putText(im,str(y),(2,y-2),0,0.35,(0,0,255),1)
cv2.imwrite(sys.argv[2],im)
