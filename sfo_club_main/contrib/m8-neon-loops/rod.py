"""Pure-numpy hanging flexible tube solver (position-based dynamics), used by main_neon_loops."""
import numpy as np


def solve_rod(p0, p1, d0, d1, length, n=72, steps=2200, passes=4, bend=0.25, damping=0.94):
    """Static shape of a heavy, slightly stiff tube of `length` hung from two clamped ends.
    p0/p1: clamp points (m); d0/d1: unit directions the tube leaves each clamp (≈ straight down).
    bend: 0..1 stiffness of the second-neighbour (bending) constraint per pass.
    Returns (n,3) array of centre-line points from p0 to p1."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    d0, d1 = np.asarray(d0, float), np.asarray(d1, float)
    ds = length / (n - 1)
    t = np.linspace(0.0, 1.0, n)[:, None]
    span = np.linalg.norm(p1 - p0)
    sag = max(0.05, 0.5 * np.sqrt(max(length ** 2 - span ** 2, 1e-4)))
    x = p0 + (p1 - p0) * t
    x[:, 2] -= sag * 4 * t[:, 0] * (1 - t[:, 0])
    w = np.ones(n)
    w[[0, 1, n - 2, n - 1]] = 0.0
    x[0], x[1] = p0, p0 + d0 * ds
    x[-1], x[-2] = p1, p1 + d1 * ds
    xp = x.copy()
    g = np.array([0.0, 0.0, -ds * 0.02])
    free = w > 0
    # constraint index sets, coloured so each set is independent (Jacobi == Gauss-Seidel within a set)
    e = np.arange(n - 1)
    dist_sets = [e[e % 2 == 0], e[e % 2 == 1]]
    b = np.arange(n - 2)
    bend_sets = [b[(b % 4) < 2], b[(b % 4) >= 2]]

    def project(i, j, rest, k):
        d = x[j] - x[i]
        L = np.linalg.norm(d, axis=1)
        wi, wj = w[i], w[j]
        ws = wi + wj
        ok = ws > 0
        c = np.zeros_like(d)
        c[ok] = ((L[ok] - rest) / np.maximum(L[ok], 1e-9) / ws[ok])[:, None] * d[ok] * k
        x[i] += wi[:, None] * c
        x[j] -= wj[:, None] * c

    for s in range(steps):
        v = (x - xp) * damping
        xp[:] = x
        x[free] += v[free] + g
        for _ in range(passes):
            for S in dist_sets:
                project(S, S + 1, ds, 1.0)
            for S in bend_sets:
                project(S, S + 2, 2 * ds, bend)
            for S in dist_sets:
                project(S, S + 1, ds, 1.0)
    return x


def resample(pts, spacing):
    """Centripetal Catmull-Rom resample of a polyline to ~`spacing`."""
    P = np.asarray(pts, float)
    P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        seg = np.linalg.norm(p2 - p1)
        m = max(1, int(np.ceil(seg / spacing)))
        for k in range(m):
            u = k / m
            u2, u3 = u * u, u * u * u
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u2
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * u3))
    out.append(P[-2])
    return np.array(out)


def min_distance(a, b):
    """Smallest distance between two point clouds (brute force, chunked)."""
    best = 1e9
    for k in range(0, len(a), 256):
        d = np.linalg.norm(a[k:k + 256, None, :] - b[None, :, :], axis=2)
        best = min(best, float(d.min()))
    return best
