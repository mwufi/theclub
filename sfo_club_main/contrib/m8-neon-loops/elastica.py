"""Planar heavy elastica (inextensible tube with bending stiffness, under gravity) between two clamps.
Pure numpy; used by main_neon_loops.  Solved exactly (to tolerance) by damped Newton on the KKT system."""
import numpy as np


def solve_elastica(span, dz, length, ell=0.2, m=96, a0=-90.0, a1=90.0, iters=200, tol=1e-10):
    """Shape in the (x, z) plane of a tube of `length` clamped at (0,0) leaving at angle a0 (deg, from +x;
    -90 = straight down) and arriving at (span, dz) with angle a1 (+90 = going straight up into the clamp).
    ell = (B/q)^(1/3): the bending length (stiffness vs weight per metre). Returns (m+1, 2) points."""
    ds = length / m
    q = 1.0
    B = ell ** 3 * q
    t0, t1 = np.radians(a0), np.radians(a1)
    # initial guess: angle ramp (a U) then scale-free Newton fixes the closure
    th = np.linspace(t0, t1, m + 2)[1:-1].copy()
    lam = np.zeros(2)
    wk = ds * (m - np.arange(m) - 0.5)          # each segment raises all nodes after it

    def resid(th, lam):
        full = np.concatenate([[t0], th, [t1]])
        bend = (B / ds) * (2 * full[1:-1] - full[:-2] - full[2:])
        c, s = np.cos(th), np.sin(th)
        gth = bend + q * wk * ds * c - lam[0] * ds * s + lam[1] * ds * c
        g1 = ds * c.sum() - span
        g2 = ds * s.sum() - dz
        return np.concatenate([gth, [g1, g2]])

    def jac(th, lam):
        c, s = np.cos(th), np.sin(th)
        J = np.zeros((m + 2, m + 2))
        k = B / ds
        idx = np.arange(m)
        J[idx, idx] = 2 * k - q * wk * ds * s - lam[0] * ds * c - lam[1] * ds * s
        J[idx[:-1], idx[:-1] + 1] = -k
        J[idx[1:], idx[1:] - 1] = -k
        J[idx, m] = -ds * s
        J[idx, m + 1] = ds * c
        J[m, idx] = -ds * s
        J[m + 1, idx] = ds * c
        return J

    # continuation: first solve weightless-ish (stiff) then ramp gravity in -> stays on the hanging branch
    for qq in (0.0, 0.25, 0.5, 0.75, 1.0):
        q = qq
        for it in range(iters):
            r = resid(th, lam)
            nr = np.linalg.norm(r)
            if nr < tol:
                break
            d = np.linalg.solve(jac(th, lam), -r)
            step = 1.0
            mx = np.abs(d[:m]).max()
            if mx > 0.3:
                step = 0.3 / mx
            th += step * d[:m]
            lam += step * d[m:]
    full = np.concatenate([[t0], th, [t1]])
    pts = np.zeros((m + 1, 2))
    pts[1:, 0] = np.cumsum(ds * np.cos(th))
    pts[1:, 1] = np.cumsum(ds * np.sin(th))
    return pts, float(np.linalg.norm(resid(th, lam)))


def length_for_drop(span, drop, dz=0.0, ell=0.2, lo=None, hi=None):
    """Tube length whose lowest point hangs `drop` below the higher... below the first clamp."""
    lo = lo or max(span, abs(dz)) * 1.05 + 0.02
    hi = hi or (2 * drop + span) * 1.6 + 0.2
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        p, _ = solve_elastica(span, dz, mid, ell=ell, m=48)
        if -p[:, 1].min() < drop:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)
