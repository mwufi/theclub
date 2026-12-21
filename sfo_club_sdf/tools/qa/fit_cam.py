#!/usr/bin/env python3
"""Fit a photo camera (pose only, f fixed) to hand-picked 2D-3D correspondences.
usage: fit_cam.py points.json   {"cam":"IMG_4967","init":{pos,R_cv2world},"w":1200,"h":900,"pts":[[u,v,x,y,z],...]}
prints the camera JSON (cams.json schema) and per-point residuals in px."""
import json, sys, numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Rot
J = json.load(open(sys.argv[1])); W, H = J["w"], J["h"]; f = 1787 * max(W, H) / 2576
P = np.array(J["pts"], float); uv, X = P[:, :2], P[:, 2:]
R0 = np.array(J["init"]["R_cv2world"]); t0 = np.array(J["init"]["pos"])
def proj(q):
    R = Rot.from_rotvec(q[:3]).as_matrix() @ R0; c = t0 + q[3:]
    Xc = (X - c) @ R            # world -> cv: R^T (X-c)
    return np.stack([f * Xc[:, 0] / Xc[:, 2] + W / 2, f * Xc[:, 1] / Xc[:, 2] + H / 2], 1), R, c
r = least_squares(lambda q: (proj(q)[0] - uv).ravel(), np.zeros(6), loss="soft_l1", f_scale=3)
p, R, c = proj(r.x)
res = np.linalg.norm(p - uv, axis=1)
cam = {"pos": [round(v, 4) for v in c], "R_cv2world": [[round(v, 6) for v in row] for row in R], "f_px_long": 1787,
       "long_px": 2576, "portrait": H > W, "aspect": round(W / H, 4),
       "note": f"S16 fit on {len(uv)} lattice points, RMS {np.sqrt((res**2).mean()):.1f} px (1200 px image)"}
print(json.dumps(cam)); print("residuals px:", np.round(res, 1), file=sys.stderr)
