#!/usr/bin/env python3
"""S11: generates scenes/lighting.json (the room's light rig + look) from physical numbers.

Units: light colours are normalised to luminance Y=1, and power P = lumens/683, so that
radiance x 683 = luminance in nits (cd/m2). Exposure is then a real camera EV offset.
usage: make_lighting.py OUT.json [--cove-lm-per-m 450] [--down-lm 1100] ...
"""
import json, math, sys, argparse

# ---------- colour: blackbody -> linear sRGB with Y = 1 (CIE 1931, Wyman et al. 2013 fit) ----------
def _g(x, mu, s1, s2): return math.exp(-0.5 * ((x - mu) / (s1 if x < mu else s2)) ** 2)
def cmf(l):
    x = 1.056 * _g(l, 599.8, 37.9, 31.0) + 0.362 * _g(l, 442.0, 16.0, 26.7) - 0.065 * _g(l, 501.1, 20.4, 26.2)
    y = 0.821 * _g(l, 568.8, 46.9, 40.5) + 0.286 * _g(l, 530.9, 16.3, 31.1)
    z = 1.217 * _g(l, 437.0, 11.8, 36.0) + 0.681 * _g(l, 459.0, 26.0, 13.8)
    return x, y, z
def kelvin(T):
    X = Y = Z = 0.0
    for l in range(380, 781, 5):
        lm = l * 1e-9; B = 1.0 / (lm ** 5 * (math.exp(1.4388e-2 / (lm * T)) - 1.0))
        x, y, z = cmf(l); X += B * x; Y += B * y; Z += B * z
    X, Z = X / Y, Z / Y; Y = 1.0
    r = 3.2406 * X - 1.5372 * Y - 0.4986 * Z
    g = -0.9689 * X + 1.8758 * Y + 0.0415 * Z
    b = 0.0557 * X - 0.2040 * Y + 1.0570 * Z
    c = [max(r, 0.0), max(g, 0.0), max(b, 0.0)]
    yy = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    return [round(v / yy, 4) for v in c]
def wb_for(T):  # display multiplier that maps a T-kelvin white to neutral (keeps luminance)
    c = kelvin(T); w = [1.0 / v for v in c]; yy = 0.2126 * w[0] + 0.7152 * w[1] + 0.0722 * w[2]
    return [round(v / yy, 4) for v in w]

def norm(v): l = math.hypot(*v); return [x / l for x in v]
def cross(a, b): return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]
R = lambda v: [round(x, 4) for x in v]

# ---------- room geometry (SPEC frame; plan.json + photos) ----------
# Inner edge of the dropped soffit (z 3.00) around the raised acoustic field (z 3.12), walked clockwise
# seen from above, so the field (inside) is on the LEFT of each segment direction... computed below by
# testing toward the field centre instead, to be robust.
SLAT = [(6.2, 4.64), (5.4, 4.2), (4.5, 3.72), (3.55, 3.22), (2.63, 2.76), (2.1, 2.45)]
SOFFIT_W = 0.40          # soffit band width along walls (plan: 0.35-0.45)
SLAT_SOFFIT_W = 0.45     # band over the slat partition (wider, curved fascia in 4964)
END_EDGE_X = 6.2 - 0.85  # cove corner above the shelves (4964/video): field ends ~x 5.35
FIELD_C = (2.9, 5.0)

def offset_poly(pts, d, side):
    out = []
    for i, p in enumerate(pts):
        a = pts[max(i - 1, 0)]; b = pts[min(i + 1, len(pts) - 1)]
        t = norm([b[0] - a[0], b[1] - a[1]]); n = [-t[1] * side, t[0] * side]
        out.append((p[0] + n[0] * d, p[1] + n[1] * d))
    return out

# Inner soffit edge from S2 (modules/arch.glsl, contrib/s2-arch/tools/edge.py), field on the RIGHT of the walk.
# Entry edge y = 2.838 (agreed), soffit 0.40 wide on every wall, partition = arc (2.10,2.45)->(6.20,5.28).
S2_EDGE = [(0.4, 2.838), (0.4, 6.24), (5.906, 6.24), (5.905, 5.8), (5.857, 5.625), (5.587, 5.405), (4.946, 5.071),
           (4.316, 4.718), (3.698, 4.345), (3.091, 3.953), (2.497, 3.542), (1.916, 3.113), (1.33, 2.85), (0.4, 2.838)]
# S19 arch v2 (contrib/s19-arch-v2/tools/edge_v2.py): partition free end (1.601,2.356), junction (6.306,5.309), bow 0.17

def cove_path():
    return list(S2_EDGE)

GLSL_BEGIN = "// <make_lighting.py>"; GLSL_END = "// </make_lighting.py>"
def glsl_block(a):
    p = cove_path()
    arr = ",".join("vec2(%.4f,%.4f)" % q for q in p)
    return "\n".join([GLSL_BEGIN + " generated: do not edit by hand",
        "const int   lighting_NCOVE = %d;" % len(p),
        "const vec2  lighting_COVE[%d] = vec2[%d](%s);" % (len(p), len(p), arr),
        "const float lighting_COVE_Z = %.4f, lighting_COVE_SETBACK = %.4f, lighting_COVE_TILT = %.4f;" % (a.cove_z, a.cove_setback, math.radians(a.cove_tilt)),
        "const float lighting_COVE_LM_PER_M = %.1f, lighting_COVE_W = %.4f;" % (a.cove_lm_per_m, a.cove_w),
        "const vec3  lighting_COVE_COL = vec3(%s);  // %d K, luminance 1" % (",".join("%.4f" % v for v in kelvin(a.cove_k)), a.cove_k),
        "const vec3  lighting_DL_COL   = vec3(%s);  // %d K" % (",".join("%.4f" % v for v in kelvin(a.down_k)), a.down_k),
        "const vec2  lighting_DL[2] = vec2[2](vec2(3.65,5.36), vec2(5.67,5.36));",
        "const float lighting_DL_LM = %.1f;" % a.down_lm,
        "const float lighting_UNITS = %.4f;  // 2^unitsEV: radiance 1 = 683/UNITS nits" % (2.0 ** a.units_ev),
        GLSL_END])

# Refined photo cameras (override core/cams.json keys). Needs loadScene to merge "cameras" from includes.
CAMERAS = {
    "IMG_4973": {"pos": [3.99, 5.324, 1.343],
                 "R_cv2world": [[0.2739771830054754, -0.3294592770586568, 0.9035447348927288], [-0.9617206044798228, -0.08850512219784315, 0.2593459509298515], [-0.00547559232854, -0.9400124616752334, -0.3410961591456572]],
                 "f_px_long": 1787, "long_px": 2576, "portrait": False, "aspect": 4 / 3,
                 "note": "S7 refit on credenza corners (9 px RMS); core/cams.json had it ~0.8 m too close"},
}

def build(a):
    K = 2.0 ** a.units_ev   # scene radiance unit = 683/K nits (keeps values ~1 so the tracer's firefly clamp is meaningful)
    cove_col = kelvin(a.cove_k); down_col = kelvin(a.down_k); lounge_col = kelvin(a.lounge_k)
    lights = []
    path = cove_path()
    for p, q in zip(path, path[1:]):
        s = [q[0] - p[0], q[1] - p[1], 0.0]; L = math.hypot(s[0], s[1])
        if L < 0.05: continue
        s = norm(s); nin = [-s[1], s[0], 0.0]
        mid = [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2]
        if (FIELD_C[0] - mid[0]) * nin[0] + (FIELD_C[1] - mid[1]) * nin[1] < 0: nin = [-x for x in nin]
        tilt = math.radians(a.cove_tilt)
        e = norm([nin[0] * math.cos(tilt), nin[1] * math.cos(tilt), math.sin(tilt)])
        u = cross(s, e)                                   # cross(u, s) = e : emits along e
        ce = math.radians(a.cove_cone_el)   # cut-off cone: the fascia lip stops light going down into the room
        cdir = norm([nin[0] * math.cos(ce), nin[1] * math.cos(ce), math.sin(ce)])
        pos = [mid[0] + nin[0] * a.cove_setback, mid[1] + nin[1] * a.cove_setback, a.cove_z]
        Lr = L - 0.04  # strips stop short of the corners
        lights.append({"type": "rect", "name": "cove", "pos": R(pos), "size": [a.cove_w, round(Lr, 3)], "u": R(u), "v": R(s),
                       "color": cove_col, "power": round(K * a.cove_lm_per_m * Lr / 683.0, 4),
                       "coneDir": R(cdir), "coneAngle": a.cove_cone, "coneBlend": 0.3})
    for xy in [(3.65, 5.36), (5.67, 5.36)]:
        lights.append({"type": "spot", "name": "downlight", "pos": [xy[0], xy[1], 3.075], "dir": [0, 0, -1],
                       "profile": a.down_profile, "angle": a.down_angle, "blend": 0.55, "radius": 0.03, "color": down_col,
                       "power": round(K * a.down_lm / 683.0, 4)})
    # lounge beyond the glass (y < 0): only reaches the room through BSDF paths (glass blocks shadow rays);
    # these light the S10 backdrop geometry. Bounded well outside the room.
    lounge = [
        {"type": "rect", "name": "lounge_ceiling", "pos": [2.0, -8.0, 4.2], "size": [16.0, 12.0], "u": [1, 0, 0], "v": [0, -1, 0],
         "color": lounge_col, "power": round(K * a.lounge_lm / 683.0, 3)},
        {"type": "rect", "name": "lounge_cove", "pos": [2.0, -2.6, 3.9], "size": [10.0, 0.05], "u": [1, 0, 0], "v": [0, 0.5, 0.866],
         "color": kelvin(2700), "power": round(K * a.lounge_cove_lm / 683.0, 3)},
    ]
    if a.lounge: lights += lounge
    if a.lounge_fill:   # S10's lounge lights (contrib/s10-backdrop/lounge_fill.json, 23:14): face down, under their ceilings
        for x, y in [(-3.0, -0.9), (-3.0, -5.7), (5.0, -0.9), (5.0, -5.7)]:
            lights.append({"type": "rect", "name": "s10_field", "pos": [x, y, 3.7], "size": [7.0, 4.6], "u": [1, 0, 0],
                           "v": [0, -1, 0], "color": [1.0, 0.93, 0.82], "power": round(111.3 * a.lounge_scale, 2)})
        for x, y in [(-4.0, -12.0), (-4.0, -18.0), (6.0, -12.0), (6.0, -18.0)]:
            lights.append({"type": "rect", "name": "s10_deep", "pos": [x, y, 3.25], "size": [9.0, 5.0], "u": [1, 0, 0],
                           "v": [0, -1, 0], "color": [1.0, 0.9, 0.78], "power": round(113.1 * a.lounge_scale, 2)})
    return {
        "title": "S11 lighting rig: LED cove + downlights + lounge (scenes/lighting.json, generated by contrib/s11-lighting/tools/make_lighting.py)",
        "units": "colour has luminance 1; power = 2^unitsEV * lumens/683 W, so radiance 1 = 683/2^unitsEV nits (21.3 nits at unitsEV 5); env in the same units",
        "env": R([K * v * a.env_nits / 683.0 for v in lounge_col]),
        "exposure": a.ev, "unitsEV": a.units_ev, "look": 0, "maxBounce": a.bounces,
        "camera": {"preset": "iphone", "kelvin": a.wb_k, "bloom": 0.004},
        "defines": ["BACKDROP_FILL_LIGHTS"] if a.lounge_fill else [],
        "shadowTransparent": [105],   # S2 storefront glass (ARCH_GLASS): lounge light reaches the room
        "lights": lights,
        "cameras": CAMERAS,
    }

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--cove-lm-per-m", type=float, default=300); ap.add_argument("--cove-k", type=float, default=2300)
    ap.add_argument("--cove-z", type=float, default=3.078); ap.add_argument("--cove-setback", type=float, default=-0.025)
    ap.add_argument("--cove-w", type=float, default=0.012); ap.add_argument("--cove-tilt", type=float, default=10)
    ap.add_argument("--down-lm", type=float, default=2500); ap.add_argument("--down-k", type=float, default=3000)
    ap.add_argument("--down-angle", type=float, default=100)
    ap.add_argument("--lounge-k", type=float, default=3000); ap.add_argument("--lounge-lm", type=float, default=20000)
    ap.add_argument("--lounge-cove-lm", type=float, default=4000); ap.add_argument("--env-nits", type=float, default=25)
    ap.add_argument("--ev", type=float, default=3.1); ap.add_argument("--wb-k", type=float, default=3400)
    ap.add_argument("--lounge", action="store_true", help="add lounge lights beyond the glass (for S10 backdrop)")
    ap.add_argument("--wb", type=float, nargs=3, default=[0.8698, 0.9761, 1.6203], help="display WB gains (solved by calib.py on the 4964 wall); overrides --wb-k")
    ap.add_argument("--glsl", default=None, help="also rewrite the generated constants in modules/lighting.glsl")
    ap.add_argument("--down-profile", default="downlight_wide")
    ap.add_argument("--cove-cone", type=float, default=90)
    ap.add_argument("--cove-cone-el", type=float, default=35)
    ap.add_argument("--lounge-fill", type=int, default=1); ap.add_argument("--lounge-scale", type=float, default=1.0)
    ap.add_argument("--bounces", type=int, default=5)
    ap.add_argument("--units-ev", type=float, default=5.0)
    a = ap.parse_args()
    js = build(a)
    json.dump(js, open(a.out, "w"), indent=1)
    if a.glsl:
        g = open(a.glsl).read(); i = g.index(GLSL_BEGIN); j = g.index(GLSL_END) + len(GLSL_END)
        open(a.glsl, "w").write(g[:i] + glsl_block(a) + g[j:]); print("updated", a.glsl)
    print("lights:", len(js["lights"]), "cove", kelvin(a.cove_k), "down", kelvin(a.down_k), "camera", js["camera"])
