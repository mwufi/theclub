# rotation chain from vo.json homographies: R_k for all frames given an anchor (frame a, R_a)
import json,numpy as np
vo=json.load(open('work/vo.json'))['pairs']
def _ang(A,B): return np.degrees(np.arccos(np.clip((np.trace(A.T@B)-1)/2,-1,1)))
Rh={p['i']:(np.array(p['R']) if _ang(np.array(p['R']),np.array(p['Rh']))<3 else np.array(p['Rh'])) for p in vo}
N=86
def chain(a,Ra):
    R={a:Ra}
    for k in range(a+1,N+1): R[k]=R[k-1]@Rh[k-1].T
    for k in range(a-1,0,-1): R[k]=R[k+1]@Rh[k]
    return R
def angle(A,B): return np.degrees(np.arccos(np.clip((np.trace(A.T@B)-1)/2,-1,1)))
