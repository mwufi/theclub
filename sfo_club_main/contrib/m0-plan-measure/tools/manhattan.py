"""Manhattan-frame camera solve for one photo (M0).

Usage: python3 manhattan.py IMG.jpg OUTPREFIX [--f F] [--minlen 40]
- Detects LSD segments on the EXIF-upright image.
- Finds the vertical direction, then the horizontal Manhattan pair, jointly with the focal length (grid search + LSQ).
- Saves OUTPREFIX_cam.json: f, R (rows = world x,y,z axes in OpenCV camera coords), per-axis inlier counts, rms deg,
  and OUTPREFIX_lines.jpg showing the classified lines (x red, y green, z blue).
World x/y here are the Manhattan axes of the photo (yaw ambiguity of 90 deg is resolved later by hand in cams.json).
"""
import sys, json, argparse
import numpy as np, cv2
from PIL import Image, ImageOps
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Rot

ap = argparse.ArgumentParser()
ap.add_argument('img'); ap.add_argument('out')
ap.add_argument('--f', type=float, default=None)
ap.add_argument('--minlen', type=float, default=40)
ap.add_argument('--th', type=float, default=1.5, help='inlier threshold deg')
a = ap.parse_args()

img = np.array(ImageOps.exif_transpose(Image.open(a.img)).convert('RGB'))
H, W = img.shape[:2]
g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
L = cv2.createLineSegmentDetector().detect(g)[0].reshape(-1, 4)
ln = np.hypot(L[:, 2]-L[:, 0], L[:, 3]-L[:, 1]); keep = ln > a.minlen; L, ln = L[keep], ln[keep]
cx, cy = W/2, H/2

def normals(f):
    p1 = np.c_[(L[:, 0]-cx)/f, (L[:, 1]-cy)/f, np.ones(len(L))]
    p2 = np.c_[(L[:, 2]-cx)/f, (L[:, 3]-cy)/f, np.ones(len(L))]
    n = np.cross(p1, p2); return n/np.linalg.norm(n, axis=1)[:, None], p1, p2

def seg_err(f, d):
    """angle (deg) between each segment and the direction to the VP of 3D direction d (cam coords)."""
    v = np.array([f*d[0]+cx*d[2], f*d[1]+cy*d[2], d[2]])
    m = (L[:, :2]+L[:, 2:])/2; s = L[:, 2:]-L[:, :2]
    if abs(v[2]) < 1e-9: dd = np.tile(v[:2], (len(L), 1))
    else: dd = v[:2]/v[2]-m
    c = np.abs((dd*s).sum(1))/np.linalg.norm(dd, axis=1)/np.linalg.norm(s, axis=1)
    return np.degrees(np.arccos(np.clip(c, 0, 1)))

def score(f, R, th):
    tot = 0; inl = []
    errs = np.stack([seg_err(f, R[k]) for k in range(3)], 1)
    lab = errs.argmin(1); e = errs.min(1)
    for k in range(3):
        m = (lab == k) & (e < th); inl.append(np.where(m)[0]); tot += ln[m].sum()
    return tot, inl

def R_from(f, pitch, roll, yaw):
    # camera looks along +z (OpenCV). world z up. Build world axes in cam coords.
    Rc = Rot.from_euler('zxy', [roll, pitch, yaw], degrees=True).as_matrix()
    # base: world x = cam x, world y = cam z (forward), world z = -cam y (up)
    B = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)  # rows: world axes in cam coords
    return (Rc @ B.T).T

Lfull, lnfull = L, ln
idx = np.argsort(-ln)[:350]; L, ln = Lfull[idx], lnfull[idx]
best = (0, None)
fs = [a.f] if a.f else [900, 1000, 1150, 1300, 1450, 1600, 1700, 1787, 1900, 2050, 2250]
for f in fs:
    for pitch in range(-60, 61, 4):
        for roll in range(-9, 10, 3):
            for yaw in range(0, 90, 3):
                R = R_from(f, pitch, roll, yaw)
                s, _ = score(f, R, 3.0)
                if s > best[0]: best = (s, (f, pitch, roll, yaw))
f0, p0, r0, y0 = best[1]
L, ln = Lfull, lnfull
R0 = R_from(f0, p0, r0, y0)
_, inl = score(f0, R0, a.th*2)

def resid(q):
    f = a.f if a.f else q[3]
    R = Rot.from_rotvec(q[:3]).as_matrix() @ R0.T
    R = R.T  # rows world axes
    out = []
    for k in range(3):
        if len(inl[k]) == 0: continue
        e = seg_err(f, R[k])[inl[k]]
        out.append(np.sqrt(ln[inl[k]])*np.radians(np.minimum(e, 10)))
    return np.concatenate(out)

q0 = np.r_[0, 0, 0, f0]
for it in range(3):
    r = least_squares(resid, q0 if a.f is None else q0[:3])
    q = np.r_[r.x, a.f] if a.f else r.x
    f = q[3]; R = (Rot.from_rotvec(q[:3]).as_matrix() @ R0.T).T
    R0 = R; q0 = np.r_[0, 0, 0, f]
    _, inl = score(f, R, a.th)
errs = [seg_err(f, R[k])[inl[k]] for k in range(3)]
rms = float(np.sqrt(np.mean(np.concatenate(errs)**2)))
# ensure world z points up (cam -y)
if R[2][1] > 0: R[2] = -R[2]
if np.linalg.det(R) < 0: R[0] = -R[0]
res = {'img': a.img, 'W': W, 'H': H, 'f': float(f), 'R_rows_world_axes_in_cam': R.tolist(),
       'n_inliers': [int(len(i)) for i in inl], 'rms_deg': rms,
       'pitch_deg': float(np.degrees(np.arcsin(np.clip(-R[2][2], -1, 1))))}
json.dump(res, open(a.out+'_cam.json', 'w'), indent=1)
vis = (img//2).copy()
cols = [(255, 60, 60), (60, 255, 60), (80, 120, 255)]
for k in range(3):
    for i in inl[k]:
        x0, y0, x1, y1 = L[i]; cv2.line(vis, (int(x0), int(y0)), (int(x1), int(y1)), cols[k], 3)
Image.fromarray(cv2.resize(vis, None, fx=0.4, fy=0.4)).save(a.out+'_lines.jpg', quality=80)
tot,_=score(f,R,a.th); res['score']=float(tot); json.dump(res, open(a.out+'_cam.json', 'w'), indent=1)
print(a.img, 'score %.0f' % tot, 'f=%.0f' % f, 'pitch=%.1f' % res['pitch_deg'], 'inl', res['n_inliers'], 'rms %.2f' % rms)
