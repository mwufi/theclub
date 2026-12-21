# Relative rotations between consecutive video frames (KLT + essential matrix), chained.
import cv2, numpy as np, glob, json, sys
fr=sorted(glob.glob(sys.argv[1]+'/f_*.jpg'))
im0=cv2.imread(fr[0]); H,W=im0.shape[:2]
f=1575*H/1920.0; K=np.array([[f,0,W/2],[0,f,H/2],[0,0,1]])
out=[]; prev=cv2.cvtColor(im0,cv2.COLOR_BGR2GRAY)
for i in range(1,len(fr)):
    g=cv2.cvtColor(cv2.imread(fr[i]),cv2.COLOR_BGR2GRAY)
    m=g.mean()
    p0=cv2.goodFeaturesToTrack(prev,1500,0.005,8)
    p1,st,_=cv2.calcOpticalFlowPyrLK(prev,g,p0,None,winSize=(21,21),maxLevel=4)
    pb,st2,_=cv2.calcOpticalFlowPyrLK(g,prev,p1,None,winSize=(21,21),maxLevel=4)
    ok=(st[:,0]==1)&(st2[:,0]==1)&(np.linalg.norm(pb-p0,axis=2)[:,0]<1.0)
    a,b=p0[ok,0],p1[ok,0]
    a=a.astype(np.float64); b=b.astype(np.float64)
    E,msk=cv2.findEssentialMat(a,b,K,method=cv2.RANSAC,prob=0.999,threshold=1.0); E=E[:3]
    n,R,t,msk2=cv2.recoverPose(E,a,b,K,mask=msk.copy())
    # also pure-rotation homography estimate
    Hm,mh=cv2.findHomography(a,b,cv2.RANSAC,2.0)
    Rh=np.linalg.inv(K)@Hm@K; u,s,vt=np.linalg.svd(Rh); Rh=u@vt
    flow=np.median(np.linalg.norm(b-a,axis=1))
    out.append(dict(i=i,n=int(ok.sum()),inl=int(msk.sum()),R=R.tolist(),t=t[:,0].tolist(),Rh=Rh.tolist(),flow=float(flow),mean=float(m)))
    ang=np.degrees(np.arccos(np.clip((np.trace(R)-1)/2,-1,1))); angh=np.degrees(np.arccos(np.clip((np.trace(Rh)-1)/2,-1,1)))
    print(i,ok.sum(),int(msk.sum()),f'{ang:.2f} {angh:.2f} flow {flow:.1f} t {np.round(t[:,0],2)} mean {m:.0f}')
    prev=g
json.dump(dict(K=K.tolist(),W=W,H=H,pairs=out),open(sys.argv[2],'w'))
