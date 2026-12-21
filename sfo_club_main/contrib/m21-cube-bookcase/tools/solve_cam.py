"""Solve the IMG_4990 camera position (rotation fixed from M0) from bookcase corners. system python3 + numpy."""
import numpy as np
R=np.load('/home/user/m21/ctx/IMG_4990_R.npy'); f=1787*1200/2576; cx,cy=600,450
obs=[((285,432),(0,1.72)),((288,532),(0,1.30)),((284,805),(0,0.05)),((503,535),(0.929,1.30)),((918,551),(2.529,1.30)),((1058,556),(2.989,1.30)),((1058,817),(2.989,0.50))]
def W(xl,z): return np.array([-9.0, 13.2-xl, z])
def res(C):
    r=[]
    for (u,v),(xl,z) in obs:
        d=(W(xl,z)-C)@R
        r+= [f*d[0]/d[2]+cx-u, f*d[1]/d[2]+cy-v]
    return np.array(r)
C=np.array([-12.,12.5,1.6])
for it in range(50):
    r=res(C); J=np.zeros((len(r),3))
    for k in range(3):
        e=np.zeros(3); e[k]=1e-4; J[:,k]=(res(C+e)-r)/1e-4
    C=C-np.linalg.lstsq(J,r,rcond=None)[0]
print(C, np.round(res(C),1), 'rms', np.sqrt(np.mean(res(C)**2)))
np.save('/home/user/m21/ctx/IMG_4990_C_m21.npy', C)
