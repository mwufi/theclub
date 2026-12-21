"""M0 known-rotation bundle adjustment.

Cameras: rotation from solve_cam (cams/s/*_cam.json) + a yaw label that picks the Manhattan axes; f = 1787.
Unknowns: camera centres (IMG_4975 fixed from the storefront fit), feature points (3D, or floor/known-z points).
Residuals: reprojection (px), camera height prior (z = 1.6 +- sigma), optional feature priors.
Observations live in obs.json: {feature: {"z": null|value, "obs": {img: [u, v], ...}}}.
"""
import json, sys, os, numpy as np
from scipy.optimize import least_squares
sys.path.insert(0, os.path.dirname(__file__)); from geo import Cam

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAMS = json.load(open(os.path.join(ROOT, 'cams.json')))
OBS = json.load(open(os.path.join(ROOT, sys.argv[1] if len(sys.argv) > 1 else 'obs.json')))
fixed = {k: v['C'] for k, v in CAMS.items() if v.get('fixed')}
cams = {k: Cam(k, v['yaw'], v.get('C', [0, 0, 1.6])) for k, v in CAMS.items()}
used = sorted({i for f in OBS.values() for i in f['obs']} | set(fixed))
free_c = [k for k in used if k not in fixed]
feats = sorted(OBS)

def unpack(p):
    C = {k: np.array(v, float) for k, v in fixed.items()}
    for n, k in enumerate(free_c): C[k] = p[3*n:3*n+3]
    o = 3*len(free_c); X = {}
    for f in feats:
        if OBS[f].get('z') is None: X[f] = p[o:o+3]; o += 3
        else: X[f] = np.r_[p[o:o+2], OBS[f]['z']]; o += 2
    return C, X

def resid(p, sig_h=0.12, verbose=False):
    C, X = unpack(p); r = []
    for k in free_c:
        h = CAMS[k].get('h', 1.6); r.append((C[k][2]-h)/CAMS[k].get('sig_h', sig_h)*3)
    for f in feats:
        if 'zp' in OBS[f]: r.append((X[f][2]-OBS[f]['zp'][0])/OBS[f]['zp'][1])
        if 'xyp' in OBS[f]: r += list((X[f][:2]-np.array(OBS[f]['xyp'][:2]))/OBS[f]['xyp'][2])
        for k, (u, v) in OBS[f]['obs'].items():
            cam = cams[k]; cam.C = C[k]
            if OBS[f].get('vline'):
                # vertical line through X[f] xy: residual on u at the observed row v
                a = cam.A.T@(np.r_[X[f][:2], 0.]-C[k]); b = cam.A.T@(np.r_[X[f][:2], 3.]-C[k])
                if a[2] < 0.1 or b[2] < 0.1: r.append(50); continue
                pa = (cam.K@a); pa = pa[:2]/pa[2]; pb = (cam.K@b); pb = pb[:2]/pb[2]
                t = (v-pa[1])/(pb[1]-pa[1]); uu = pa[0]+t*(pb[0]-pa[0])
                r.append((uu-u)/OBS[f].get('sig', 6.0))
                if verbose: print('%-10s %s  err px %6.1f (vline)' % (f, k, uu-u))
                continue
            d = cam.A.T@(X[f]-C[k])
            if d[2] < 0.1: r += [50, 50]; continue
            pu = cam.K@d; pu = pu[:2]/pu[2]; e = (pu-[u, v])/OBS[f].get('sig', 6.0)
            r += list(e)
            if verbose: print('%-10s %s  err px %6.1f %6.1f' % (f, k, *(pu-[u, v])))
    return np.array(r)

def init():
    p = []
    for k in free_c: p += list(CAMS[k].get('C0', [0, 5, 1.6]))
    for f in feats:
        x0 = OBS[f].get('x0', [0, 8, 2.5])
        p += list(x0) if OBS[f].get('z') is None else list(x0[:2])
    return np.array(p, float)

if __name__ == '__main__':
    p0 = init()
    r = least_squares(resid, p0, loss='soft_l1', f_scale=2.0, max_nfev=20000)
    C, X = unpack(r.x)
    resid(r.x, verbose=True)
    print('\ncameras:')
    for k in used: print(' ', k, np.round(C[k], 2), '(fixed)' if k in fixed else '')
    print('features:')
    for f in feats: print('  %-12s' % f, np.round(X[f], 2))
    json.dump({'cams': {k: C[k].tolist() for k in used}, 'feats': {f: X[f].tolist() for f in feats}},
              open(os.path.join(ROOT, 'bundle_out.json'), 'w'), indent=1)
