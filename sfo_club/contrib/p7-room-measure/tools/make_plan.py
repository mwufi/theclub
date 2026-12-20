"""Build plan.json + plan_topview.png for P7 (room measure). Pure python + PIL."""
import json, math, sys
from PIL import Image, ImageDraw, ImageFont
OUT = sys.argv[1] if len(sys.argv) > 1 else "."

D, E = 6.64, 6.20            # desk wall y, end wall x
SLAT_P_END, SLAT_P_FREE, SAG = (E, 4.64), (2.10, 2.45), 0.10

def arc(p0, p1, sag, n=24, bulge_left=True):
    (x0, y0), (x1, y1) = p0, p1
    mx, my = (x0+x1)/2, (y0+y1)/2; dx, dy = x1-x0, y1-y0; c = math.hypot(dx, dy)
    nx, ny = (-dy/c, dx/c) if bulge_left else (dy/c, -dx/c)
    if abs(sag) < 1e-6: return [(x0+dx*t/n, y0+dy*t/n) for t in range(n+1)]
    R = (c*c/4 + sag*sag)/(2*sag); cx, cy = mx + nx*(sag-R), my + ny*(sag-R)
    a0, a1 = math.atan2(y0-cy, x0-cx), math.atan2(y1-cy, x1-cx)
    da = (a1-a0+math.pi) % (2*math.pi) - math.pi
    return [(cx+R*math.cos(a0+da*t/n), cy+R*math.sin(a0+da*t/n)) for t in range(n+1)]

# going from end-wall corner to free end, the room (desks) is on the RIGHT (+y/-x side is toward desks?)
# chord direction (-4.1,-2.19); left normal = (2.19,-4.1)/|| -> toward +x,-y (away from desks).
# bulge toward desks => bulge_left=False
# measured: bench front edge offset 0.45 m toward the wall, joined to the free end and the end-wall corner
slat = [SLAT_P_END, (5.40, 4.20), (4.50, 3.72), (3.55, 3.22), (2.63, 2.76), SLAT_P_FREE]

plan = {
  "frame": "SPEC frame: metres, x along desk wall from the lattice-wall base line (x=0), y from storefront glass line (y=0) to desk wall, z up from floor",
  "confidence_scale": "high = +-3%/+-0.10 m, medium = +-0.25 m, low = shape/topology only",
  "room": {
    "desk_wall": {"y": D, "x": [0.0, E], "conf": "medium (+-0.3 m in y; x-extent +-0.15)"},
    "lattice_wall": {"x": 0.0, "y": [0.0, D], "note": "x=0 is the black base / lattice front line seen on the floor; stone face ~0.1 m behind", "conf": "high"},
    "end_wall": {"x": E, "y": [round(D-2.0, 2), D], "finish": "slat panels (NOT stone); credenza + 2 floating shelves on it", "conf": "medium"},
    "slat_wall": {"from": SLAT_P_END, "to": SLAT_P_FREE, "bow_toward_desks_max": SAG, "mean_angle_deg_from_x": 28,
                   "points": [[round(x, 3), round(y, 3)] for x, y in slat],
                   "free_end": "flat slat-clad end ~0.15-0.25 thick, small white-topped waste counter at its tip",
                   "conf": "medium for ends (+-0.2), low for curvature"},
    "storefront": {"y": 0.0, "door_opening_x": [0.09, 0.96], "fixed_panel_x": [1.00, 1.92], "corner_x": 1.97,
                    "return": {"start": [1.97, 0.0], "direction_deg": 45, "visible_length_m": 0.8, "note": "runs off behind the slat wall"},
                    "head_z": 2.95, "glass_door_top_z": 2.85, "frosted_band": "unchanged (not measured)",
                    "conf": "high for widths, medium for corner/return"},
  },
  "heights": {"camera_hc_photos": [1.60, 1.62], "desk_top": 0.74, "soffit_underside_z": 3.00, "acoustic_field_z": 3.12,
               "print_center_z": 1.59, "outlet_center_z": 0.95, "credenza_top_z": 0.87, "bench_top_z": 0.45,
               "conf": "field z high (+-0.08, from 2x4 ft tiles); soffit medium (+-0.1)"},
  "furniture": {
    "desks": {"count": 3, "x": [0.18, 4.84], "each_w": 1.55, "depth": 0.66, "y": [round(D-0.66, 2), D], "conf": "high in x (+-0.08), medium depth"},
    "prints": {"centers_x": [0.89, 2.49, 4.02], "center_z": 1.59, "outer_size": 0.77, "conf": "high"},
    "outlet_plates": "midway duplex + data plate pairs (79x124 mm measured), centre z 0.95, under/between prints",
    "credenza": {"against": "end wall", "x": [round(E-0.55, 2), E], "y": [4.70, D], "length": 1.95, "depth": 0.55, "height": 0.87, "conf": "medium"},
    "bench": {"follows": "slat wall, room side", "front_edge_pts": [[1.59, 2.50], [1.72, 2.66], [2.05, 2.92], [2.42, 3.16], [2.93, 3.39], [3.36, 3.60], [3.54, 3.68]],
               "depth": 0.42, "height": 0.45, "rounded_end": "toward storefront, at x~1.55", "far_end_x": 3.6, "conf": "high (two photos agree to +-0.05)"},
    "carpet_edge": {"pts": [[0.0, 3.13], [1.98, 4.02], [3.06, 4.50], [3.96, 4.91], [4.78, 5.28], [5.17, 5.66], [5.30, 6.10], [5.30, D]],
                     "note": "carpet on the desk side; LVP between carpet and slat wall/storefront", "conf": "medium"},
  },
  "ceiling": {"tiles": "2x4 ft (0.61 x 1.22), long side along x",
               "grid_lines_x": [1.70, 2.92, 4.13, 5.35], "grid_lines_y": [3.74, 4.35, 4.97, 5.59],
               "fixtures_xy": {"square_supply_diffuser_2x2": [2.19, 5.90], "smoke_detector_a": [2.02, 5.39], "small_sensor": [2.84, 5.39],
                                "downlight_a": [3.65, 5.36], "speaker_round_a": [4.76, 6.00], "smoke_detector_b": [5.22, 5.39],
                                "downlight_b": [5.67, 5.36], "speaker_round_b": [1.78, 4.71], "fire_strobe": [1.59, 4.02],
                                "return_grille_rect": [[1.11, 4.45], [1.56, 5.01]]},
               "soffit_width_desk_wall": "0.35-0.45", "conf": "medium (+-0.15)"},
  "cameras": {"IMG_4964": [0.68, 1.71, 1.62], "IMG_4965": [1.38, 1.68, 1.60], "IMG_4963": [0.40, 2.43, 1.60],
               "IMG_4974": [3.35, 4.85, 1.62], "video_t3": [2.25, 4.60, 1.70], "video_t7": [0.45, 4.30, 1.70]},
}
json.dump(plan, open(f"{OUT}/plan.json", "w"), indent=1)

# ---------------- sketch ----------------
S, M = 110, 70
W, H = int(8.6*S + 2*M), int(7.4*S + 2*M) + 120
im = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(im)
try:
    F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)
    FB = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 16)
except Exception:
    F = FB = ImageFont.load_default()
def P(x, y): return (M + (x+0.4)*S, M + (7.0-y)*S)
def line(pts, fill, w=3, dash=None):
    pts = [P(*p) for p in pts]
    if not dash: d.line(pts, fill=fill, width=w); return
    for (a, b) in zip(pts, pts[1:]):
        L = math.dist(a, b); n = max(1, int(L/dash))
        for k in range(0, n, 2):
            t0, t1 = k/n, min(1, (k+1)/n)
            d.line([(a[0]+(b[0]-a[0])*t0, a[1]+(b[1]-a[1])*t0), (a[0]+(b[0]-a[0])*t1, a[1]+(b[1]-a[1])*t1)], fill=fill, width=w)
# 1 m grid
for gx in range(0, 7):
    d.line([P(gx, -0.2), P(gx, 7.0)], fill=(235, 235, 235)); d.text(P(gx-0.04, -0.3), f"{gx}", fill="grey", font=F)
for gy in range(0, 8):
    d.line([P(-0.3, gy), P(6.8, gy)], fill=(235, 235, 235)); d.text(P(-0.38, gy+0.06), f"{gy}", fill="grey", font=F)
# ceiling grid (faint)
for gx in plan["ceiling"]["grid_lines_x"]: line([(gx, 3.5), (gx, 6.2)], (200, 215, 240), 1)
for gy in plan["ceiling"]["grid_lines_y"]: line([(0.4, gy), (5.9, gy)], (200, 215, 240), 1)
# old SPEC plan (dashed grey)
spec_arc = arc((6.4, 0.6), (6.4, 4.2), 0.55, bulge_left=False)
line([(0, 0), (0, 4.8), (6.4, 4.8), (6.4, 4.2)], (170, 170, 170), 2, dash=8)
line(spec_arc, (170, 170, 170), 2, dash=8); line([(6.4, 0.6), (6.4, 0), (0, 0)], (170, 170, 170), 2, dash=8)
# carpet
cp = plan["furniture"]["carpet_edge"]["pts"]
d.polygon([P(*p) for p in [(0, D)] + cp[::-1][:0] + cp + [(5.30, D)]], fill=(225, 225, 228))
line(cp, (40, 40, 40), 2)
# walls
line([(0, 0), (0, D)], (150, 90, 40), 6)                       # lattice wall
line([(0, D), (E, D)], (120, 120, 110), 6)                     # desk wall stone
line([(E, D), (E, D-2.0)], (190, 130, 60), 6)                  # end wall slats
line(slat, (190, 130, 60), 7)                                  # curved slat wall
# bench
bp = plan["furniture"]["bench"]["front_edge_pts"]; line(bp, (20, 20, 20), 4)
# storefront
line([(0.0, 0), (0.09, 0)], "black", 5); line([(0.96, 0), (1.97, 0)], (60, 140, 200), 5)
line([(0.09, 0), (0.96, 0)], (60, 140, 200), 1, dash=4)
d.arc([P(0.09-0.87, 0.87)[0], P(0, 0.87)[1], P(0.09+0.87, 0)[0], P(0, -0.87)[1]], 270, 360, fill=(60, 140, 200))
line([(1.97, 0), (1.97+0.85*math.cos(math.radians(45)), 0.85*math.sin(math.radians(45)))], (60, 140, 200), 5)
line([(1.97+0.6, 0.6), (1.97+1.5, 1.5)], (60, 140, 200), 2, dash=5)
# desks, credenza, waste counter
for i in range(3):
    x0 = 0.18 + i*1.553; d.rectangle([P(x0, D), P(x0+1.55, D-0.66)], outline=(90, 60, 40), width=2, fill=(200, 175, 150))
d.rectangle([P(E-0.55, D), P(E, 4.70)], outline=(140, 90, 40), width=2, fill=(225, 195, 150))
# prints
for px in plan["furniture"]["prints"]["centers_x"]: line([(px-0.385, D+0.06), (px+0.385, D+0.06)], "black", 4)
# fixtures
for k, (fx, fy) in plan["ceiling"]["fixtures_xy"].items():
    if isinstance(fx, list):
        a, b = P(*fx), P(*fy); d.rectangle([min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])], outline=(80, 120, 200)); continue
    d.ellipse([P(fx, fy)[0]-4, P(fx, fy)[1]-4, P(fx, fy)[0]+4, P(fx, fy)[1]+4], outline=(80, 120, 200), width=2)
# cameras
for k, (cx, cy, _) in plan["cameras"].items():
    q = P(cx, cy); d.ellipse([q[0]-5, q[1]-5, q[0]+5, q[1]+5], fill=(220, 40, 40)); d.text((q[0]+7, q[1]-7), k.replace("IMG_", ""), fill=(200, 30, 30), font=F)
# dims
def dim(a, b, off, txt):
    (x0, y0), (x1, y1) = P(*a), P(*b); d.line([(x0, y0+off), (x1, y1+off)], fill=(0, 110, 0), width=1)
    d.text(((x0+x1)/2-20, (y0+y1)/2+off-16), txt, fill=(0, 110, 0), font=F)
dim((0, D), (E, D), -40, f"desk wall {E:.2f} m (+-0.15)")
d.line([P(-0.25, 0), P(-0.25, D)], fill=(0, 110, 0)); d.text(P(-0.37, D/2+0.9), "depth", fill=(0, 110, 0), font=F); d.text(P(-0.37, D/2+0.7), f"{D:.2f}", fill=(0, 110, 0), font=F); d.text(P(-0.37, D/2+0.5), "+-0.3", fill=(0, 110, 0), font=F)
dim((0, 0), (1.97, 0), 22, "door 0.87 + panel 0.92")
d.text(P(E+0.08, D-0.9), "end wall\n2.0 m\n(slats,\ncredenza\n1.95 m)", fill=(140, 90, 40), font=F)
d.text(P(3.4, 2.75), "slat wall, ~28 deg, slight bow\n(free end ~2.1, 2.45)", fill=(140, 90, 40), font=F)
d.text(P(2.4, 0.7), "glass return 45 deg\n(continues behind\nslat wall, unseen)", fill=(60, 140, 200), font=F)
d.text(P(1.2, 3.75), "carpet", fill=(60, 60, 60), font=F)
d.text((M, 12), "SFO Club work room: measured plan (top view, SPEC frame, metres). Grey dashed = old SPEC 6.4 x 4.8 plan", fill="black", font=FB)
ly = H - 105
for col, txt in [((150, 90, 40), "lattice wall"), ((120, 120, 110), "stone desk wall"), ((190, 130, 60), "slat walls"),
                 ((60, 140, 200), "storefront glass / door swing"), ((20, 20, 20), "bench front edge (h 0.45)"),
                 ((80, 120, 200), "ceiling fixtures / 2x4 ft grid"), ((220, 40, 40), "camera positions (photos, video)")]:
    d.line([(M, ly+7), (M+30, ly+7)], fill=col, width=5); d.text((M+38, ly), txt, fill="black", font=F); ly += 15
im.save(f"{OUT}/plan_topview.png")
print("ok", W, H)
