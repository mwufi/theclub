"""M0 geometry helpers: per-photo cameras in the main-room frame.

Main frame: metres, z up; origin = centre of the work-room door threshold on the main-room side;
+y into the main room (toward the bar's back wall), +x to the right when looking +y.
cams.json holds, per photo: solver json path, yaw (deg, clockwise from +y, i.e. heading of the camera's view
direction), camera position C=[x,y,z].
"""
import json, os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
F = 1787.0

def load_solver(img):
    return json.load(open(os.path.join(ROOT, 'cams', 's', f'{img}_cam.json')))

def world_axes(img, yaw):
    """Rows: world x, y, z axes expressed in OpenCV camera coords, picked from the solver's Manhattan axes."""
    c = load_solver(img); R = np.array(c['R_rows_world_axes_in_cam']); up = R[2]
    want = -np.radians(yaw)  # heading (in cam) of world +y
    best = None
    for k in (0, 1):
        for s in (1, -1):
            d = s*R[k]; h = np.arctan2(d[0], d[2])
            e = abs((h-want+np.pi) % (2*np.pi)-np.pi)
            if best is None or e < best[0]: best = (e, d)
    y = best[1]; x = np.cross(y, up)
    return np.array([x, y, up]), c

class Cam:
    def __init__(self, img, yaw, C=(0, 0, 1.6), f=F):
        self.img = img; self.A, c = world_axes(img, yaw); self.W, self.H = c['W'], c['H']; self.f = f
        self.C = np.array(C, float)
        self.K = np.array([[f, 0, self.W/2], [0, f, self.H/2], [0, 0, 1.]])
    def ray(self, u, v):
        d = np.linalg.solve(self.K, [u, v, 1.]); d /= np.linalg.norm(d)
        return self.A @ d  # world direction
    def hit_z(self, u, v, z):
        r = self.ray(u, v); t = (z-self.C[2])/r[2]; return self.C + t*r
    def hit_x(self, u, v, x):
        r = self.ray(u, v); t = (x-self.C[0])/r[0]; return self.C + t*r
    def hit_y(self, u, v, y):
        r = self.ray(u, v); t = (y-self.C[1])/r[1]; return self.C + t*r
    def project(self, P):
        d = self.A.T @ (np.asarray(P, float)-self.C)  # cam coords
        p = self.K @ d; return p[:2]/p[2], d[2] > 0
    def bearing(self, u, v):
        """horizontal heading (deg, clockwise from +y) and elevation of the ray."""
        r = self.ray(u, v); return np.degrees(np.arctan2(r[0], r[1])), np.degrees(np.arcsin(r[2]))
    def vertical_height(self, u, v_top, v_bot, z_bot=0.0):
        """height of the top of a vertical element whose foot (z_bot) is at (u, v_bot)."""
        P = self.hit_z(u, v_bot, z_bot); r = self.ray(u, v_top)
        # closest point on the vertical line through P to the ray
        hd = np.hypot(r[0], r[1]); dist = np.hypot(P[0]-self.C[0], P[1]-self.C[1])
        return self.C[2] + dist*r[2]/hd
