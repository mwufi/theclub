"""Camera rotation solve with fixed focal length (M0).

1. Vertical vanishing point from long near-vertical segments (RANSAC) -> world up in camera coords.
2. Yaw search: maximise length of horizontal segments that agree (within th deg) with one of two orthogonal
   horizontal directions.
3. Joint least-squares refine of all three axes on inliers (f fixed).
Usage: python3 solve_cam.py IMG OUTPREFIX F
Writes OUTPREFIX_cam.json (R rows = world x,y,z axes in OpenCV cam coords) and OUTPREFIX_lines.jpg.
"""
import sys, json
import numpy as np, cv2
from PIL import Image
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Rot

src, out, f = sys.argv[1], sys.argv[2], float(sys.argv[3])
img = np.array(Image.open(src).convert('RGB')); H, W = img.shape[:2]; cx, cy = W/2, H/2
g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
L = cv2.createLineSegmentDetector().detect(g)[0].reshape(-1, 4)
ln = np.hypot(L[:, 2]-L[:, 0], L[:, 3]-L[:, 1]); k = ln > 35; L, ln = L[k], ln[k]
mid = (L[:, :2]+L[:, 2:])/2; sv = L[:, 2:]-L[:, :2]
K = np.array([[f, 0, cx], [0, f, cy], [0, 0, 1.]])

def err(d):
    v = K@d
    dd = v[:2][None, :]-mid*v[2]
    c = np.abs((dd*sv).sum(1))/(np.linalg.norm(dd, axis=1)+1e-12)/np.linalg.norm(sv, axis=1)
    return np.degrees(np.arccos(np.clip(c, 0, 1)))

# 1. vertical
ang = np.degrees(np.arctan2(sv[:, 1], sv[:, 0])) % 180
cand = np.where((np.abs(ang-90) < 15) & (ln > 80))[0]
rng = np.random.default_rng(0); best = None
P1 = np.c_[(L[:, 0]-cx)/f, (L[:, 1]-cy)/f, np.ones(len(L))]; P2 = np.c_[(L[:, 2]-cx)/f, (L[:, 3]-cy)/f, np.ones(len(L))]
N = np.cross(P1, P2); N /= np.linalg.norm(N, axis=1)[:, None]
for _ in range(3000):
    i, j = rng.choice(cand, 2, replace=False); d = np.cross(N[i], N[j])
    if np.linalg.norm(d) < 1e-9: continue
    d /= np.linalg.norm(d)
    e = err(d); inl = cand[e[cand] < 0.6]; s = ln[inl].sum()
    if best is None or s > best[0]: best = (s, d, inl)
_, up, vin = best
up = np.linalg.svd(N[vin]*ln[vin][:, None])[2][-1]
if up[1] > 0: up = -up
# 2. yaw search
a0 = np.cross(up, [0, 0, 1.]); a0 /= np.linalg.norm(a0); b0 = np.cross(up, a0)
bestY = None
for yaw in np.arange(0, 90, 0.5):
    t = np.radians(yaw); xa = np.cos(t)*a0+np.sin(t)*b0; ya = np.cross(up, xa)
    ex, ey = err(xa), err(ya)
    hor = np.abs(ang-90) > 3
    s = ln[(np.minimum(ex, ey) < 1.0) & hor].sum()
    if bestY is None or s > bestY[0]: bestY = (s, xa, ya)
_, xa, ya = bestY
R0 = np.array([xa, ya, up])
def labels(R, th):
    E = np.stack([err(R[i]) for i in range(3)], 1); lab = E.argmin(1); e = E.min(1)
    return [np.where((lab == i) & (e < th))[0] for i in range(3)]
inl = labels(R0, 1.2)
def res(q):
    R = (Rot.from_rotvec(q).as_matrix()@R0.T).T
    return np.concatenate([np.sqrt(ln[inl[i]])*np.radians(np.minimum(err(R[i])[inl[i]], 5)) for i in range(3) if len(inl[i])])
for _ in range(2):
    q = least_squares(res, np.zeros(3)).x; R0 = (Rot.from_rotvec(q).as_matrix()@R0.T).T; inl = labels(R0, 1.0)
R = R0
rms = float(np.sqrt(np.mean(np.concatenate([err(R[i])[inl[i]] for i in range(3)])**2)))
pitch = float(np.degrees(np.arcsin(R[2][2])))  # + = camera looks up
roll = float(np.degrees(np.arctan2(R[2][0], -R[2][1])))
horizon_v = cy + f*np.tan(np.radians(pitch))
json.dump({'img': src, 'W': W, 'H': H, 'f': f, 'R_rows_world_axes_in_cam': R.tolist(), 'pitch_up_deg': pitch,
           'roll_deg': roll, 'horizon_v_at_cx': float(horizon_v), 'n_inl': [int(len(i)) for i in inl], 'rms_deg': rms},
          open(out+'_cam.json', 'w'), indent=1)
vis = (img//2).copy(); cols = [(255, 60, 60), (60, 255, 60), (80, 120, 255)]
for i in range(3):
    for j in inl[i]:
        x0, y0, x1, y1 = L[j]; cv2.line(vis, (int(x0), int(y0)), (int(x1), int(y1)), cols[i], 4)
hv = int(horizon_v); cv2.line(vis, (0, hv), (W, hv), (255, 255, 0), 2)
Image.fromarray(cv2.resize(vis, None, fx=0.4, fy=0.4)).save(out+'_lines.jpg', quality=80)
print(src, 'pitch %.2f roll %.2f horizon %.0f inl %s rms %.2f' % (pitch, roll, horizon_v, [len(i) for i in inl], rms))
