"""Build plan.json, plan_topview.png and cams/*.npy for M0 (SFO Club main room). Pure python + numpy + PIL."""
import json, math, sys, os, numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(__file__)); from geo import Cam
OUT = sys.argv[1]

H = 'high = +-0.15 m; medium = +-0.5 m; low = +-1.5 m or shape/topology only'
plan = {
 "frame": "metres, z up. Origin = centre of the work-room glass door threshold (main-room side). +y = straight out of the door (toward the bar's back wall / phone rooms); +x = to your right as you step out. Window wall is on the -x side, stair/fireplace on the +x side.",
 "confidence_scale": H,
 "scale_note": "Scale comes from the work-room storefront (P7: door 0.87 m clear, fixed panel 0.92 m) seen in IMG_4975 plus a 1.6 m standing camera height elsewhere. Global positions far from the door (bar, 2nd oval, back wall) are triangulated through the chandelier, exit signs, kitchen door and a back-bar TV across 6 photos; expect +-1.5 m there. Local dimensions (bar length, coffer module, heights) are +-10%.",
 "lens": "all photos: iPhone 1x lens, f = 1787 px on the 2576 px side, principal point at image centre (verified by vanishing points, the 45 deg storefront return and horizon/head-height checks). Video stills: f ~ 1750 px on the 2134 px side.",
 "work_room": {"x": [-5.70, 0.50], "y": [-6.64, 0.0], "door_opening_x": [-0.435, 0.435], "storefront_corner_x": -1.445,
               "storefront_return": "45 deg toward -x,-y from x=-1.445", "source": "P7 (sfo_club/contrib/p7-room-measure), mirrored into this frame: x_main = -(x_p7 - 0.525), y_main = -y_p7", "conf": "high"},
 "entry_path": {"material": "white marble elongated-hex tile", "from_door": "strip y 0 -> ~1.5 in front of the door, running +x toward the stair top / checkout, and branching north along the buffet front (IMG_4986)",
                "conf": "medium near the door (IMG_4975 floor), low beyond"},
 "big_star_oval": {"centre": [-1.8, 5.6], "semi_axes": [4.2, 5.3], "major_axis_deg_from_x": 0, "field_z": 3.45, "soffit_band_underside_z": 3.24,
                   "edge_points_xy": [[1.07, 1.71], [1.65, 3.69], [-1.08, 10.49], [-3.88, 11.78], [-3.25, 9.79], [-6.72, 6.31], [-0.5, 0.2]],
                   "rim": "perforated field turns down into a white drywall band with an LED cove at the field edge; a second cove at the band's outer edge (IMG_4976)",
                   "note": "near (south) edge reaches the work-room storefront line; field visible directly above the door from IMG_4975",
                   "fit": "axis-aligned ellipse through rim points from IMG_4975 (fixed camera) and IMG_4985, constrained to stay clear of the work room; rim points scatter +-0.8 m", "conf": "centre/axes low-medium (+-1 m); field z medium (+-0.15, assumed 0.2 above the measured band)"},
 "second_star_oval": {"centre": [-3.8, 19.5], "semi_axes": [5.0, 3.8], "major_axis_deg_from_x": 0, "near_rim_y": 15.6,
                      "chandelier_centre": [-4.65, 20.2, 2.4], "chandelier_diameter": 1.0, "inner_drum": "round drum ~3 m dia over the chandelier",
                      "conf": "low (+-1.5 m); chandelier xy medium-low (seen from 4 photos)"},
 "back_wall_phone_rooms": {"y": 23.5, "x": [-7.0, 3.0], "items": "dark-framed phone rooms with tree-ring etched glass, louvered wood panels, white columns, exit sign at (-0.06, 17.3?)", "conf": "low"},
 "bar_zone": {"x": [-21.0, -9.0], "y": [6.0, 22.5], "ceiling": "coffered wood field",
              "coffers": {"pattern": "running bond: rows of coffers along x, each row offset by half a coffer", "module_x": 2.15, "module_y": 1.15,
                          "beam_bottom_z": 2.9, "lid_z": 3.2, "conf": "module +-10%, z +-0.15"},
              "columns": {"size": 0.8, "finish": "dark ribbed glazed tile", "known": [[-8.2, 13.7], [-9.0, 19.5]], "window_row_x": -18.5, "grid": "~5.5-6 m",
                          "conf": "low; two columns stand near the window (IMG_4987), two at the east edge facing the star room (IMG_4985)"},
              "conf": "extent low (+-1.5 m)"},
 "bar": {"back_bar_wall_y": 22.0, "bar_front_y": 21.0, "bar_x": [-19.6, -10.2], "length": 9.4, "top_z": 1.07, "depth": 0.75,
         "west_end_to_window": 1.4, "east_end": "curved return by the kitchen swing doors (door pair at x ~ -10.3 .. -9.3, top z ~2.15)",
         "neon_soffit": {"bottom_z": 2.6, "front_y": 20.3, "east_end": "rounded corner over the kitchen doors"},
         "back_bar_tvs_centre_x": [-16.0, -11.5], "stools": "~12 tan stools along the bar front",
         "floor_strip": "white penny/hex mosaic with black dots + black border, ~1.2 m wide along the bar front (IMG_4991/4992)",
         "conf": "length medium (+-0.8); position low (+-1.5)"},
 "window_wall": {"x": -21.0, "y": [6.0, 22.0], "head_z": 2.75, "note": "floor-to-ceiling glazing over the concourse walkway; ledge/rail line ~1.1 m (IMG_4987/4992)", "conf": "low (+-1.5)"},
 "mural_wall": {"y": 6.0, "x": [-21.0, -5.6], "faces": "+y (into the bar zone)", "soffit": "dark venetian-plaster curved soffit above, bottom ~2.4, with a wood fascia and amber cove on its north edge",
                "banquette": "dark green channel-tufted along its foot", "east_end": "white block end face at x ~ -5.6 (in line with the work room west wall) carrying a TV (centre ~ (-5.6, 4.6, 1.7)) facing +x into the star room",
                "behind": "unknown (south side, between the bar zone and the work room)", "conf": "low"},
 "cube_bookcase": {"line": [[-9.0, 9.0], [-9.0, 13.2]], "faces": "-x (bar zone)", "height_with_planter": 1.85, "next_to_column": [-8.2, 13.7], "conf": "low"},
 "buffet": {"front_line": [[4.0, 8.6], [5.0, 9.5], [5.5, 12.0], [5.5, 18.0]], "counter_z": 0.9, "back_wall_x": 7.5,
            "items": "wood-wrapped curved bulkhead with cove over it; menu totems; kitchen/back-of-house doors; shimmer wallcovering",
            "conf": "south end medium-low (IMG_4986); run length low"},
 "fireplace_nook": {"x": [7.0, 12.0], "y": [-0.8, 5.0], "cove_oval": {"centre": [9.3, 2.2], "semi_axes": [2.0, 1.25], "z": 3.0},
                    "fireplace": "hanging cone fireplace at ~ (9.0, 2.0)", "banquette": "curved grey banquette backing onto a fern trough on a white marble ledge, glass rail beyond (overlooks the stair void)",
                    "diamond_wood_wall": "along the nook's south side (y ~ -0.8), continuing down the stair (IMG_5038)",
                    "conf": "topology high (Zen + stair photos); position low"},
 "stair_void": {"x": [12.0, 16.0], "y": [-5.0, 5.0], "note": "double height, stairs down to the ground-floor reception; stone spiral mobile hangs in it (IMG_5039)", "conf": "low"},
 "curved_shelf_wall": {"approx_centre": [8.0, -3.0], "note": "IMG_4980-4982: curved backlit shelves over a curved white quartz counter on oak cabinets, 'next to the checkout' at the stair top", "conf": "low (placement from Zen's description only)"},
 "heights": {"soffit_band_z": 3.24, "star_field_z": 3.45, "lower_flat_ceiling_z": 3.0, "coffer_beam_bottom_z": 2.9, "coffer_lid_z": 3.2,
             "neon_soffit_bottom_z": 2.6, "window_head_z": 2.75, "kitchen_door_top_z": 2.15, "storefront_head_z": 2.95, "bar_top_z": 1.07,
             "buffet_counter_z": 0.9, "table_z": 0.75, "conf": "+-0.15 unless noted"},
}
cams = {
 "4975": ([-0.70, -3.02, 1.55], 7.6, "high"), "4985": ([-0.50, 1.34, 1.62], -17.6, "medium"), "4986": ([-0.14, 2.23, 1.61], 4.7, "medium"),
 "4989": ([-10.1, 12.6, 1.6], -24.7, "low"), "4991": ([-10.9, 16.2, 1.6], 30.2, "low"), "4976": ([0.5, 4.0, 1.6], 102.1, "low (guess)"),
 "4978": ([5.5, 3.0, 1.4], 107.2, "low (guess)"), "4979": ([1.0, 3.5, 1.6], 50.9, "low (guess)"), "4983": ([1.0, 4.0, 1.6], 47.8, "low (guess)"),
 "4987": ([-8.0, 9.0, 1.45], -72.5, "low (guess)"), "4992": ([-10.7, 19.8, 1.6], -80.3, "low (guess)"), "4990": ([-12.0, 12.5, 1.6], 66.0, "low (guess)"),
 "4996": ([-14.0, 9.5, 1.3], 147.5, "low (guess)"), "4988": ([-13.0, 15.0, 1.4], -37.2, "low (guess)"), "4980": ([8.0, -1.5, 1.6], 39.3, "unplaced"),
}
plan["cameras"] = {}
os.makedirs(os.path.join(OUT, 'cams'), exist_ok=True)
for k, (C, yaw, conf) in cams.items():
    c = Cam(k, yaw, C)
    R = c.A  # rows: world x,y,z axes in OpenCV camera coords
    np.save(os.path.join(OUT, 'cams', f'IMG_{k}_R.npy'), R)
    np.save(os.path.join(OUT, 'cams', f'IMG_{k}_C.npy'), np.array(C))
    plan["cameras"][f"IMG_{k}"] = {"C": C, "yaw_deg_cw_from_+y": yaw, "f_px": 1787, "image_size": [c.W, c.H],
                                   "R_file": f"cams/IMG_{k}_R.npy", "position_conf": conf, "rotation_conf": "high (+-0.5 deg)"}
json.dump(plan, open(os.path.join(OUT, 'plan.json'), 'w'), indent=1)

# ---------- top view ----------
S = 30; X0, Y0, X1, Y1 = -23, -8, 18, 26
W, Hh = int((X1-X0)*S), int((Y1-Y0)*S)+40
im = Image.new('RGB', (W, Hh), (250, 248, 242)); d = ImageDraw.Draw(im)
F = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 13); FB = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 15)
P = lambda x, y: ((x-X0)*S, (Y1-y)*S)
for gx in range(X0, X1+1):
    d.line([P(gx, Y0), P(gx, Y1)], fill=(232, 230, 222) if gx % 5 else (205, 202, 192))
for gy in range(Y0, Y1+1):
    d.line([P(X0, gy), P(X1, gy)], fill=(232, 230, 222) if gy % 5 else (205, 202, 192))
for gx in range(-20, X1, 5): d.text(P(gx+0.1, Y0+0.6), str(gx), font=F, fill=(150, 150, 150))
for gy in range(-5, Y1, 5): d.text(P(X0+0.1, gy+0.4), str(gy), font=F, fill=(150, 150, 150))
def rect(x0, y0, x1, y1, fill, out=(70, 70, 70), w=2): d.rectangle([P(x0, y1), P(x1, y0)], fill=fill, outline=out, width=w)
def t(x, y, s, f=F, c=(25, 25, 25)): d.multiline_text(P(x, y), s, font=f, fill=c, anchor='mm', align='center')
def ell(cx, cy, a, b, rot, col, w=3, dash=False):
    pts = []
    for i in range(121):
        th = 2*math.pi*i/120; X, Y = a*math.cos(th), b*math.sin(th); r = math.radians(rot)
        pts.append(P(cx+X*math.cos(r)-Y*math.sin(r), cy+X*math.sin(r)+Y*math.cos(r)))
    d.line(pts, fill=col, width=w)
pl = plan
bz = pl['bar_zone']; rect(bz['x'][0], bz['y'][0], bz['x'][1], bz['y'][1], (236, 218, 196))
# coffers (running bond) sketch
my = bz['coffers']['module_y']; mx = bz['coffers']['module_x']; row = 0; yy = 7.0
while yy < 20.2:
    off = (row % 2)*mx/2; xx = -20.8+off
    while xx+mx < -9.2: rect(xx+0.05, yy+0.05, xx+mx-0.05, yy+my-0.05, None, (205, 160, 120), 1); xx += mx
    yy += my; row += 1
wr = pl['work_room']; rect(wr['x'][0], wr['y'][0], wr['x'][1], wr['y'][1], (226, 226, 234)); t(-2.6, -3.3, 'WORK ROOM\n(built, P7)', FB)
d.line([P(-0.435, 0), P(0.435, 0)], fill=(0, 0, 0), width=6)
rect(-1, 0, 6.5, 1.5, (244, 244, 240), (170, 170, 170), 1); t(3.5, 0.75, 'hex marble entry path', F, (110, 110, 110))
o = pl['big_star_oval']; ell(*o['centre'], *o['semi_axes'], o['major_axis_deg_from_x'], (150, 150, 20), 4)
t(o['centre'][0], o['centre'][1]+0.6, 'BIG STAR OVAL', FB, (110, 110, 0)); t(o['centre'][0], o['centre'][1]-0.6, 'field z 3.45, band 3.24\ntub chairs, rug, club chairs,\ndining tables')
for x, y in o['edge_points_xy']: cx, cy = P(x, y); d.ellipse([cx-3, cy-3, cx+3, cy+3], fill=(150, 150, 20))
o2 = pl['second_star_oval']; ell(*o2['centre'], *o2['semi_axes'], 0, (150, 150, 20), 3)
t(o2['centre'][0], o2['centre'][1]+1.3, '2nd star oval', FB, (110, 110, 0))
cx, cy = P(*o2['chandelier_centre'][:2]); d.ellipse([cx-8, cy-8, cx+8, cy+8], outline=(220, 170, 40), width=3); t(o2['chandelier_centre'][0]+2.2, o2['chandelier_centre'][1]-0.6, 'chandelier')
bw = pl['back_wall_phone_rooms']; rect(bw['x'][0], bw['y']-0.3, bw['x'][1], bw['y']+0.3, (60, 60, 60)); t(-2, 24.4, 'phone rooms / louvers (back wall, y ~23.5)')
b = pl['bar']; rect(b['bar_x'][0], b['back_bar_wall_y'], b['bar_x'][1]+0.6, b['back_bar_wall_y']+0.5, (90, 60, 40)); rect(b['bar_x'][0], b['bar_front_y'], b['bar_x'][1], b['bar_front_y']+0.6, (40, 40, 40))
rect(b['bar_x'][0], b['bar_front_y']-1.4, b['bar_x'][1], b['bar_front_y']-0.2, (245, 245, 245), (120, 120, 120), 1)
t(-14.9, 23.2, 'back bar + neon loops; bar 9.4 m, top 1.07'); rect(-10.3, 22.0, -9.3, 22.2, (160, 160, 160)); t(-8.6, 22.9, 'kitchen\ndoors')
for c in bz['columns']['known']: rect(c[0]-0.4, c[1]-0.4, c[0]+0.4, c[1]+0.4, (30, 30, 40))
for yv in (11.0, 16.5): rect(-18.9, yv-0.4, -18.1, yv+0.4, (30, 30, 40), (140, 140, 140), 1)
t(-15, 14.5, 'BAR ZONE\ncoffered wood ceiling\n(running-bond coffers ~2.15 x 1.15)\nclub chairs', FB)
ww = pl['window_wall']; d.line([P(ww['x'], ww['y'][0]), P(ww['x'], ww['y'][1])], fill=(70, 140, 220), width=8); t(-22.2, 14, 'W\nI\nN\nD\nO\nW', FB, (40, 100, 200))
mw = pl['mural_wall']; rect(mw['x'][0], 5.6, -6.0, 6.0, (120, 90, 60)); t(-13, 6.7, 'mural + green banquette, dark plaster soffit'); t(-13, 4.6, '? (behind the mural wall)', F, (130, 130, 130))
rect(-6.0, 0.0, -5.6, 6.0, (240, 240, 240)); t(-4.9, 4.4, 'TV')
cb = pl['cube_bookcase']; rect(-9.3, 9.0, -8.9, 13.2, (170, 120, 70)); t(-7.6, 11.1, 'cube\nbookcase')
bf = pl['buffet']; d.line([P(*p) for p in bf['front_line']], fill=(200, 150, 70), width=10); t(7.3, 14, 'B\nU\nF\nF\nE\nT', FB)
d.line([P(bf['back_wall_x'], 8), P(bf['back_wall_x'], 19)], fill=(120, 120, 120), width=3)
fn = pl['fireplace_nook']; rect(fn['x'][0], fn['y'][0], fn['x'][1], fn['y'][1], (222, 230, 214)); t(9.5, 4.3, 'FIREPLACE NOOK', FB)
ell(*fn['cove_oval']['centre'], *fn['cove_oval']['semi_axes'], 0, (200, 150, 60), 2); cx, cy = P(9.0, 2.0); d.ellipse([cx-6, cy-6, cx+6, cy+6], fill=(20, 20, 20))
d.line([P(12, -0.8), P(12, 5)], fill=(120, 190, 230), width=5)
sv = pl['stair_void']; rect(sv['x'][0], sv['y'][0], sv['x'][1], sv['y'][1], (205, 215, 232)); t(14, 2, 'STAIR VOID\n(double height)\nstone mobile', FB, (40, 80, 140))
rect(7, -1.1, 16, -0.8, (120, 70, 40)); t(11.5, -1.7, 'diamond wood wall (continues down the stair)')
d.arc([P(5.5, -1.5), P(10.5, -4.5)], 180, 360, fill=(80, 80, 80), width=5); t(8, -5.2, 'curved shelf wall + counter (4980-82)\n"next to the checkout"', F, (90, 90, 90))
for k, v in plan['cameras'].items():
    if v['position_conf'] == 'unplaced': continue
    x, y, _ = v['C']; a = math.radians(v['yaw_deg_cw_from_+y']); col = (200, 30, 30) if 'guess' not in v['position_conf'] else (230, 120, 120)
    d.line([P(x, y), P(x+1.4*math.sin(a), y+1.4*math.cos(a))], fill=col, width=3); cx, cy = P(x, y); d.ellipse([cx-4, cy-4, cx+4, cy+4], fill=col); d.text((cx+5, cy+3), k[-2:], font=F, fill=col)
d.line([P(10, -7), P(15, -7)], fill=(0, 0, 0), width=3); t(12.5, -7.5, '5 m')
t(0, -7.6, 'M0 plan v1. Grid 1 m. Dark red = solved camera, pale red = placed by eye. See PLAN.md for confidences.', F, (60, 60, 60))
im.save(os.path.join(OUT, 'plan_topview.png'))
print('ok')
