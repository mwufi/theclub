"""Partition arc frame (same math as arch.glsl) + fit checks against S13 plan_v2."""
import numpy as np, json, sys
def frame(A,B,sag):
    A=np.array(A); B=np.array(B); d=B-A; c=np.linalg.norm(d); t=d/c; n=np.array([-t[1],t[0]])
    R=(c*c/4+sag*sag)/(2*sag); C=(A+B)/2+n*(R-sag); return A,B,C,R
def ang(a,b): return np.arctan2(a[0]*b[1]-a[1]*b[0], a@b)
def uv(xy,A,B,C,R):
    a=A-C; b=B-C; d=np.array(xy)-C; sg=np.sign(ang(a,b)); return np.array([sg*ang(a,d)*R, R-np.linalg.norm(d)])
if __name__=="__main__":
    P=json.load(open(sys.argv[1]))
    pl=P['partition_room_face']['polyline']; A,B=pl[0],pl[-1]
    for sag in (0.10,0.15,0.196,0.25):
        F=frame(A,B,sag); res=[uv(p,*F)[1] for p in pl]; print('sag',sag,'max |v| on polyline %.3f'%max(map(abs,res)))
    F=frame(A,B,0.196); L=abs(ang(F[0]-F[2],F[1]-F[2]))*F[3]; print('L',L,'C',F[2],'R',F[3])
    for p in P['bench']['front_edge_z045']+[P['bench']['tip_on_partition']]: print(p, np.round(uv(p,*F),3))
    # tangent angle at the junction
    tb=np.array([F[1][1]-F[2][1], -(F[1][0]-F[2][0])]); print('angle at B', np.degrees(np.arctan2(abs(tb[1]),abs(tb[0]))))

def uv2(xy,A,B,sag):
    """signed-sag frame: sag>0 bows away from the room (S2), sag<0 toward it. v>0 = room side."""
    A_,B_,C,R=frame(A,B,abs(sag)) if sag>0 else frame_neg(A,B,-sag)
    a=A_-C; b=B_-C; d=np.array(xy)-C; sg=np.sign(ang(a,b))
    v=(R-np.linalg.norm(d)) if sag>0 else (np.linalg.norm(d)-R)
    return np.array([sg*ang(a,d)*R, v])
def frame_neg(A,B,s):
    A=np.array(A); B=np.array(B); d=B-A; c=np.linalg.norm(d); t=d/c; n=np.array([-t[1],t[0]])
    R=(c*c/4+s*s)/(2*s); C=(A+B)/2-n*(R-s); return A,B,C,R
