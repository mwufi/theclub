# keyframe pose from hand-read 2D-3D correspondences (frames are 540x960)
import sys,json;sys.path.insert(0,__file__.rsplit('/',1)[0]);import fit,cv2,numpy as np
def pnp(pts,W=540,H=960,init=None):
    X=np.array([p[0] for p in pts],float); u=np.array([p[1] for p in pts],float)
    f,c=fit.Kmat(W,H); K=np.array([[f,0,c[0]],[0,f,c[1]],[0,0,1]])
    if init is not None:
        pos,R=init; rv,_=cv2.Rodrigues(R.T); tv=-R.T@pos
        ok,rv,tv=cv2.solvePnP(X,u,K,None,rv,tv.reshape(3,1),True,cv2.SOLVEPNP_ITERATIVE)
    else:
        ok,rv,tv=cv2.solvePnP(X,u,K,None,flags=cv2.SOLVEPNP_SQPNP)
    Rw2c,_=cv2.Rodrigues(rv); R=Rw2c.T; pos=-R@tv[:,0]
    pr,_=cv2.projectPoints(X,rv,tv,K,None); err=np.linalg.norm(pr[:,0]-u,axis=1)
    return pos,R,err
if __name__=='__main__':
    kf=json.load(open(sys.argv[1]))
    out={}
    for fr,pts in kf.items():
        pos,R,err=pnp(pts); print(fr,np.round(pos,3),np.round(err,1))
        out[fr]=fit.pose_vec(pos,R).tolist()
        im=cv2.imread('work/frames/f_%03d.jpg'%int(fr)); fit.overlay(im,pos,R,'work/kf_%s.jpg'%fr)
    json.dump(out,open(sys.argv[2],'w'))
