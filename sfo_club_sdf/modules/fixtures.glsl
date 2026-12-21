// ============================================================================
// S8 fixtures: framed tree-ring prints, outlet + data plates, thermostat, the
// "Stay Connected" table sign, and the ceiling devices (2x2 supply diffuser,
// return grille, smoke detectors, sensor, speakers, fire strobe, downlight trims).
// ids 650..699.  Everything is procedural: the prints are a GLSL dry-brush
// tree-ring painter, the sign text is a small stroke font.
//
// Reusable parametric pieces (local frames documented at each):
//   float fixtures_print(vec3 q, out float id)            framed 0.77 m print
//   vec2  fixtures_ring_ink(vec2 uv, int style, float fw)  tree-ring stamp, (coverage, darkness)
//   float fixtures_duplex(vec3 q, out float id)            US duplex receptacle + plate
//   float fixtures_dataplate(vec3 q, out float id)         2-port keystone data plate
//   float fixtures_sign(vec3 q, out float id)              table-tent sign in a block holder
//   float fixtures_smoke/sensor/strobe/speaker/downlight/diffuser/grille(vec3 c, out float id)
//   float fixtures_ceiling_cut(vec3 p)                     holes for recessed devices (see below)
//
// Hooks (global #defines, which come from any module's "// @replaces NAME" line):
//   STONE_FACE_Y               if S3 defines it (a macro), wall devices sit on that plane, else y = 6.64.
//   ARCH_CEILING_CUT_FIXTURES  if S2 cuts fixtures_ceiling_cut(p) out of the ceiling tiles, the devices
//                              are built recessed (downlight reflectors, diffuser throat, grille plenum).
//   FIX_NO_GLAZING             removes the 2 mm picture glass (core M_GLASS, which shadow rays pass).
// ============================================================================
// @replaces RB_NO_PRINTS

#define FX_FRAME       650
#define FX_MAT         651
#define FX_PRINT       652
#define FX_GLAZE       653
#define FX_PLATE       654   // white wall plates + receptacle bodies (nylon)
#define FX_SLOT        655   // dark openings (receptacle slots, jack mouths)
#define FX_JACK        656   // blue keystone jacks
#define FX_LABEL       657   // paper label under the clear cover of the data plate
#define FX_SIGN_CARD   658
#define FX_SIGN_BASE   659
#define FX_DEV_WHITE   660   // ceiling device plastic (smoke, sensor, strobe, speaker trim)
#define FX_METAL_W     661   // white powder-coated steel (diffuser, grille, downlight trim)
#define FX_PLENUM      662   // black interior behind slots
#define FX_STROBE_LENS 663
#define FX_REFLECTOR   664   // downlight reflector (semi-specular aluminium)
#define FX_DL_LENS     665   // downlight lens (S11 can put its emitter exactly here)
#define FX_SPK_GRILLE  666
#define FX_SCREW       667
#define FX_THERMO      668
#define FX_THERMO_LCD  669
#define FX_RED         670   // red label / LED on fire devices

#ifdef STONE_FACE_Y
#define FX_WALL_Y (STONE_FACE_Y)
#else
#define FX_WALL_Y 6.64
#endif
const float FX_CEIL_Z = 3.12;
const float FX_PRINT_Z = 1.59;
const vec3  FX_PRINT_X = vec3(0.715, 2.296, 3.852);   // S13 plan_v2 refit (P7 had 0.89 / 2.49 / 4.02)
const vec3  FX_PRINT_ZS = vec3(1.592, 1.605, 1.611);
const float FX_PLATE_Z = 0.96;
const float FX_THERMO_X = 0.09;   // just right of the lattice edge (4965); was 0.24 with P7's print 1 at 0.89
const vec2  FX_SIGN_XY = vec2(3.732, 6.585);           // print 3 centre - 0.12
const float FX_DESK_TOP = 0.74;

// ---------------------------------------------------------------- framed print
// q: x right, y up (wall vertical), z out of the wall toward the viewer; back of the frame at z = 0,
// centre of the art at q.xy = 0.  Outer 0.77 x 0.77, 22 mm members, 32 mm deep, 8-ply mat, bevel cut window.
const float FXP_H = 0.3925, FXP_M = 0.022, FXP_D = 0.032, FXP_W = 0.300, FXP_T = 0.0035;
const float FXP_ZF = FXP_D - 0.006;           // mat front
const float FXP_ZB = FXP_ZF - FXP_T;          // mat back = paper front
float fixtures_print(vec3 q, out float id){
  id = float(FX_FRAME);
  // frame: rounded box minus the through opening; tiny ease on the outer arrises
  float fb = sdRoundBox(q - vec3(0, 0, FXP_D*0.5), vec3(FXP_H, FXP_H, FXP_D*0.5), 0.0015);
  float fr = max(fb, -sdBox2(q.xy, vec2(FXP_H - FXP_M)));
  // inner lip (rabbet) a few mm behind the front face so the frame reads as a profile, not a slab
  fr = min(fr, max(sdBox(q - vec3(0, 0, FXP_ZF - 0.006), vec3(FXP_H - FXP_M + 0.004, FXP_H - FXP_M + 0.004, 0.006)),
                   -sdBox2(q.xy, vec2(FXP_H - FXP_M - 0.001))));
  float d = fr;
  // mat with a 45 deg bevel: the window opens wider toward the front
  float slab = sdBox(q - vec3(0, 0, FXP_ZF - FXP_T*0.5), vec3(FXP_H - FXP_M + 0.003, FXP_H - FXP_M + 0.003, FXP_T*0.5));
  float hole = (max(abs(q.x), abs(q.y)) - (FXP_W + (q.z - FXP_ZB))) * 0.7071;
  float mt = max(slab, -hole);
  if(mt < d){ d = mt; id = float(FX_MAT); }
  // art paper behind the mat (backing board folded into the same box)
  float pp = sdBox(q - vec3(0, 0, (FXP_ZB + 0.003)*0.5), vec3(FXP_H - FXP_M + 0.002, FXP_H - FXP_M + 0.002, (FXP_ZB - 0.003)*0.5));
  if(pp < d){ d = pp; id = float(FX_PRINT); }
#ifndef FIX_NO_GLAZING
  float gl = sdBox(q - vec3(0, 0, FXP_D - 0.004), vec3(FXP_H - FXP_M + 0.003, FXP_H - FXP_M + 0.003, 0.001));
  if(gl < d){ d = gl; id = float(M_GLASS); }   // core glass: shadow rays pass it (core v1)
#endif
  return d;
}

// ---------------------------------------------------------------- tree-ring stamp (dry ink brush)
// uv: metres from the art centre (x right, y up).  style 0,1,2 = the three prints on the desk wall
// (0.89 lobed + cracked, 2.49 broken bark ring top-left, 4.02 dark with a missing chunk), or any other int
// for a seeded variant.  fw = filter width in metres (pass gFoot): detail finer than the pixel averages out.
// Returns (ink coverage 0..1, darkness 0 = grey-blue wash .. 1 = full blue-black).
float fx_adiff(float a, float b){ float d = a - b; return abs(atan(sin(d), cos(d))); }
vec2 fixtures_ring_ink(vec2 uv, int style, float fw){
  // ---- per-print style
  float seed = float(style)*17.31 + 3.7;
  vec2  c = vec2(0.0, 0.01);
  float R0 = 0.19, lobe = 0.10, N = 38.0, dens = 0.5, wash = 0.10, drag = 0.35;
  float barkA = 0.0, barkW = -1.0, barkT = 0.10, barkKeys = 0.0;    // bark band: centre angle, half width, thickness
  float chunkA = 0.0, chunkW = -1.0;                                // missing chunk at the rim
  float crackN = 0.0, crackW = 0.03, rot = 0.0;
  if(style == 0){ c = vec2(-0.005, 0.0); R0 = 0.245; lobe = 0.20; N = 50.0; dens = 0.40; wash = 0.18; drag = 0.35;
                  crackN = 4.0; crackW = 0.045; rot = 1.2; }
  else if(style == 1){ c = vec2(0.005, 0.005); R0 = 0.235; lobe = 0.08; N = 56.0; dens = 0.25; wash = 0.10; drag = 0.40;
                  barkA = 1.75; barkW = 1.9; barkT = 0.16; barkKeys = 1.0; crackN = 1.0; crackW = 0.05; rot = 3.0; }
  else if(style == 2){ c = vec2(0.0, 0.005); R0 = 0.235; lobe = 0.09; N = 46.0; dens = 0.75; wash = 0.25; drag = 0.75;
                  barkA = 4.05; barkW = 0.8; barkT = 0.08; chunkA = -0.6; chunkW = 0.5; crackN = 2.0; crackW = 0.03; rot = 4.4; }
  else { R0 = 0.17 + 0.04*hash11(seed); lobe = 0.05 + 0.12*hash11(seed + 1.0); dens = hash11(seed + 2.0);
         crackN = floor(4.0*hash11(seed + 3.0)); rot = TAU*hash11(seed + 4.0); }

  vec2 q = uv - c;
  float r = length(q);
  float th = atan(q.y, q.x);
  vec2 dir = r > 1e-6 ? q / r : vec2(1, 0);
  // ---- outline: low-order lobes + ragged noise (periodic: noise sampled on the unit circle)
  float w = 0.0;
  for(int i = 2; i < 7; i++){ float fi = float(i);
    w += (hash11(seed + fi*3.1) - 0.5) * 2.0 * lobe / fi * cos(fi*th + TAU*hash11(seed + fi*7.7)); }
  w += 0.06 * (vnoise2(dir*2.5 + seed*11.0) - 0.5);
  float R = R0 * (1.0 + w);
  float s = r / R;
  if(s > 1.15) return vec2(0.0);
  // ---- ring coordinate: eccentric growth, strong wobble (rings follow the lobes), denser toward the bark
  float sw = s * (1.0 + 0.05*sin(2.0*th + seed) + 0.04*sin(3.0*th + 2.0*seed) + 0.03*(vnoise2(dir*3.1 + seed*3.0) - 0.5)) + 0.05*(fbm2(q*12.0 + seed, 3) - 0.5)
           + 0.012*(vnoise(vec3(q*70.0, seed)) - 0.5);
  float x = N * (0.55*sw + 0.45*sw*sw) + 0.45*(vnoise(vec3(q*55.0, seed + 9.0)) - 0.5) + 0.25*(vnoise(vec3(q*140.0, seed + 4.0)) - 0.5);
  float fr = fw / R * N * (0.55 + 0.9*sw);               // filter width in ring periods
  float ri = floor(x), f = fract(x);
  float hr = ihash2(ivec2(int(ri), style*977 + 13));
  float gapw = mix(0.02, 0.32, hr*hr*hr) * smoothstep(0.25, 0.65, vnoise(vec3(dir*3.0, ri*1.37 + seed))) * 1.4;                  // paper gap share of this ring period
  float band = smoothstep(gapw - 0.06 - fr, gapw + 0.06 + fr, abs(f - 0.5)*2.0);
  band = mix(band, 1.0 - gapw, smoothstep(0.3, 0.9, fr));
  // ---- dry brush: per-stroke ink load along the ring, bristle lines parallel to it, paper tooth skips
  float load = vnoise(vec3(dir*2.2, ri*0.71 + seed*1.3));
  float bris = vnoise(vec3(dir*4.0, x*9.0 + seed*2.0));
  bris = mix(bris, 0.5, smoothstep(0.06, 0.15, fr));
  float tooth = vnoise(vec3(uv*2500.0, seed));
  tooth = mix(tooth, 0.5, smoothstep(0.0002, 0.0008, fw));
  float bris2 = mix(vnoise(vec3(dir*9.0, x*23.0 + seed*5.0)), 0.5, smoothstep(0.02, 0.06, fr));
  float dry = smoothstep(0.02, 0.3, 0.45*load + 0.35*bris + 0.35*bris2 + 0.2*dens - 0.1 + 0.15*(tooth - 0.5));
  // ---- radial drag streaks (the stamp smeared outward): thin white streaks, long along the radius
  float ns = 150.0;
  float th2 = th + 0.12*(vnoise2(vec2(s*5.0, seed)) - 0.5) + 0.04*(vnoise2(vec2(s*20.0, seed + 3.0)) - 0.5);
  vec2 dir2 = vec2(cos(th2), sin(th2));
  float rad = vnoise(vec3(dir2*(ns/TAU), s*1.6 + seed)) * 0.7 + 0.3*vnoise(vec3(dir2*(ns/TAU*2.3), s*4.0 + seed));
  rad = mix(rad, 0.5, smoothstep(0.4, 1.0, fw / max(r*TAU/ns, 1e-5)));
  float streak = 1.0 - 0.65*drag * (1.0 - smoothstep(0.31, 0.4, rad)) * smoothstep(0.1, 0.5, s);
  float zone = fbm2(q*8.0 + seed*7.0, 3);   // pressure zones: hard-pressed areas fill in solid
  float cov = band * dry;
  // dry blotches spanning several rings (the stamp didn't take ink there)
  float blot = 0.6*vnoise(vec3(dir*3.5, sw*9.0 + seed)) + 0.4*vnoise(vec3(dir*10.0, sw*26.0 + seed*1.7)) + 0.2*(zone - 0.5);
  cov *= mix(1.0, smoothstep(0.28, 0.42, blot), 0.4 - 0.3*dens);
  cov = mix(cov, 1.0, dens * smoothstep(0.45, 0.68, zone) * 0.85);
  cov *= streak;
  cov = max(cov, wash * (0.4 + 0.6*zone));
  float tone = ihash2(ivec2(int(ri), style*131 + 7));
  float dark = clamp(0.9 + 0.25*dens + 0.45*(tone - 0.5) + 0.6*(zone - 0.5) + 0.5*(fbm2(q*18.0 + seed, 2) - 0.5) + 0.15*(load - 0.5) - 0.25*(1.0 - smoothstep(0.1, 0.5, s))*(1.0 - dens), 0.0, 1.0);
  // pith: a small pale knot near the centre
  cov *= mix(0.35, 1.0, smoothstep(0.012, 0.03, length(q - 0.01*vec2(cos(rot), sin(rot)))));
  // ---- bark band (style 1: broken "piano keys"; style 2: a heavy crescent)
  if(barkW > 0.0){
    float da = fx_adiff(th, barkA);
    float gate = 1.0 - smoothstep(barkW*0.7, barkW, da);
    float rb = smoothstep(1.0 - barkT - 0.02, 1.0 - barkT + 0.01, s) * (1.0 - smoothstep(0.99, 1.04, s));
    float keys = barkKeys > 0.5 ? smoothstep(0.36, 0.5, vnoise2(dir*4.5 + seed) + 0.25*(vnoise(vec3(dir*20.0, s*8.0)) - 0.5)) : 1.0;
    float bark = gate * rb * keys * smoothstep(0.15, 0.4, vnoise(vec3(uv*400.0, seed)) + 0.35);
    cov = max(cov, bark);
    dark = max(dark, bark);
  }
  // ---- radial cracks / checks: wedge gaps that widen outward
  for(int i = 0; i < 5; i++){ if(float(i) >= crackN) break;
    float a = rot + TAU*float(i)/max(crackN, 1.0) + 0.6*(hash11(seed + float(i)*5.3) - 0.5);
    float s0 = 0.08 + 0.35*hash11(seed + float(i)*9.1);
    float wv = crackW * (0.25 + s) * (0.7 + 0.6*vnoise2(vec2(s*12.0, float(i)*3.0 + seed)));
    float gap = 1.0 - smoothstep(wv*0.4, wv, fx_adiff(th, a) + 0.05*(fbm2(vec2(s*25.0, seed + float(i)*3.0), 2) - 0.5));
    cov *= 1.0 - gap * smoothstep(s0, s0 + 0.05, s);
  }
  // ---- missing chunk at the rim
  if(chunkW > 0.0){
    float da = fx_adiff(th, chunkA);
    float inner = 0.55 + 0.25*smoothstep(chunkW*0.3, chunkW, da) + 0.08*(vnoise2(dir*9.0 + seed) - 0.5);
    cov *= 1.0 - (1.0 - smoothstep(chunkW*0.8, chunkW, da)) * smoothstep(inner, inner + 0.03, s);
  }
  // ---- ragged outer edge: the brush runs out at the rim
  float en = 0.6*vnoise2(dir*30.0 + seed) + 0.4*vnoise(vec3(q*220.0, seed));
  cov *= 1.0 - smoothstep(0.96, 1.02, s + 0.08*(en - 0.5));
  return vec2(clamp(cov, 0.0, 1.0), dark);
}

// ---------------------------------------------------------------- wall plates
// q: x right, y up, z out of the wall (wall surface z = 0), centre of the plate at q.xy = 0.
// Standard single-gang plate 70 x 115 mm, 6 mm proud, softly pillowed.
float fx_plate(vec3 q){
  float pillow = 0.0015 * (1.0 - smoothstep(0.0, 0.06, length(q.xy*vec2(1.0, 0.6))));
  return sdRoundBox(q - vec3(0, 0, 0.0025), vec3(0.035, 0.0575, 0.0025 + pillow), 0.0022) * 0.9;
}
float fixtures_duplex(vec3 q, out float id){
  id = float(FX_PLATE);
  float d = fx_plate(q);
  if(sdBox(q - vec3(0, 0, 0.006), vec3(0.02, 0.036, 0.006)) > 0.004) return d;
  // two "D" faces 34 x 28 mm (circle r 18.5 clipped flat at the sides), 3.5 mm proud of the plate
  vec3 fq = q; fq.y = abs(fq.y) - 0.0195;
  float face2 = max(length(fq.xy) - 0.0185, abs(fq.x) - 0.0165);
  float face = opExtrude(face2, fq.z - 0.0065, 0.0025) - 0.0006;
  // slots: hot 7 mm, neutral 9 mm (left), ground D-hole below
  float sl = sdBox(fq - vec3(0.0063, 0.0025, 0.009), vec3(0.0010, 0.0035, 0.004));
  sl = min(sl, sdBox(fq - vec3(-0.0063, 0.0025, 0.009), vec3(0.0010, 0.0045, 0.004)));
  float gh = max(length(fq.xy - vec2(0.0, -0.0075)) - 0.0026, fq.y - (-0.0075 + 0.0012));
  sl = min(sl, opExtrude(gh, fq.z - 0.009, 0.004));
  float rf = max(face, -sl);
  if(rf < d){ d = rf; id = (-sl > face - 0.0002) ? float(FX_SLOT) : float(FX_PLATE); }
  // centre screw
  float sc = sdRoundCylZ(q - vec3(0, 0, 0.0055), 0.0034, 0.0012, 0.0008);
  if(sc < d){ d = sc; id = float(FX_SCREW); }
  return d;
}
float fixtures_dataplate(vec3 q, out float id){
  id = float(FX_PLATE);
  float d = fx_plate(q);
  if(sdBox(q - vec3(0, 0, 0.006), vec3(0.03, 0.05, 0.006)) > 0.004) return d;
  // label window (recessed, paper label under a clear cover) at the top, blank strip at the bottom
  float lw = sdBox(q - vec3(0, 0.040, 0.0055), vec3(0.020, 0.0045, 0.0012));
  float lb = sdBox(q - vec3(0, -0.040, 0.0055), vec3(0.020, 0.0045, 0.0012));
  d = max(d, -min(lw, lb));
  float lab = sdBox(q - vec3(0, 0.040, 0.0042), vec3(0.020, 0.0045, 0.0002));
  if(lab < d){ d = lab; id = float(FX_LABEL); }
  // two blue keystone jacks, 15 x 17 mm faces, with dark RJ45 mouths
  vec3 jq = q; jq.x = abs(jq.x) - 0.0098; jq.y -= 0.006;
  float jk = sdRoundBox(jq - vec3(0, 0, 0.0055), vec3(0.0075, 0.0085, 0.0018), 0.0008);
  float mouth = sdBox(jq - vec3(0, -0.001, 0.0075), vec3(0.0058, 0.0042, 0.003));
  float j2 = max(jk, -mouth);
  if(j2 < d){ d = j2; id = (-mouth > jk - 0.0002) ? float(FX_SLOT) : float(FX_JACK); }
  return d;
}
// thermostat (desk wall near the lattice): 76 x 118 mm, 24 mm deep, rounded, grey LCD near the top
float fixtures_thermostat(vec3 q, out float id){
  id = float(FX_THERMO);
  float d = sdRoundBox(q - vec3(0, 0, 0.012), vec3(0.038, 0.059, 0.012), 0.008);
  float lcd = sdRoundBox(q - vec3(0, 0.022, 0.0245), vec3(0.020, 0.0135, 0.0008), 0.0015);
  d = max(d, -(lcd - 0.0002));
  float l2 = sdBox(q - vec3(0, 0.022, 0.0232), vec3(0.020, 0.0135, 0.0006));
  if(l2 < d){ d = l2; id = float(FX_THERMO_LCD); }
  return d;
}

// ---------------------------------------------------------------- "Stay Connected" sign
// Stroke font, units: em; baseline y = 0, x-height 0.5, cap height 0.72.
float fx_arc(vec2 p, vec2 c, float r, float a0, float a1){ // arc CCW from a0 to a1 (radians)
  vec2 q = p - c; float a = atan(q.y, q.x); float am = a0 + mod(a - a0, TAU);
  if(am <= a1) return abs(length(q) - r);
  return min(length(p - c - r*vec2(cos(a0), sin(a0))), length(p - c - r*vec2(cos(a1), sin(a1))));
}
float fx_seg(vec2 p, vec2 a, vec2 b){ return sdSeg2(p, a, b); }
const float FX_D2R = 0.0174533;
float fx_glyph(vec2 p, int g){
  if(g == 0) return min(fx_arc(p, vec2(0.26, 0.545), 0.175, 20.0*FX_D2R, 270.0*FX_D2R),        // S
                        fx_arc(p, vec2(0.26, 0.185), 0.185, 200.0*FX_D2R, 450.0*FX_D2R));
  if(g == 1) return min(min(fx_seg(p, vec2(0.11, 0.66), vec2(0.11, 0.10)), fx_arc(p, vec2(0.21, 0.10), 0.10, 180.0*FX_D2R, 300.0*FX_D2R)),
                        fx_seg(p, vec2(0.0, 0.5), vec2(0.27, 0.5)));                                 // t
  if(g == 2) return min(abs(length(p - vec2(0.21, 0.24)) - 0.21),
                        fx_seg(p, vec2(0.43, 0.5), vec2(0.43, 0.0)));                                 // a
  if(g == 3) return min(fx_seg(p, vec2(0.0, 0.5), vec2(0.22, 0.0)), fx_seg(p, vec2(0.44, 0.5), vec2(0.12, -0.24))); // y
  if(g == 4) return fx_arc(p, vec2(0.36, 0.36), 0.36, 45.0*FX_D2R, 315.0*FX_D2R);                 // C
  if(g == 5) return abs(length(p - vec2(0.25, 0.25)) - 0.25);                                       // o
  if(g == 6) return min(min(fx_seg(p, vec2(0.0, 0.0), vec2(0.0, 0.5)), fx_arc(p, vec2(0.2, 0.29), 0.2, 0.0, PI)),
                        fx_seg(p, vec2(0.4, 0.29), vec2(0.4, 0.0)));                                 // n
  if(g == 7) return min(fx_arc(p, vec2(0.25, 0.25), 0.25, 0.0, 320.0*FX_D2R), fx_seg(p, vec2(0.0, 0.25), vec2(0.5, 0.25))); // e
  if(g == 8) return fx_arc(p, vec2(0.24, 0.25), 0.25, 45.0*FX_D2R, 315.0*FX_D2R);                 // c
  if(g == 9) return min(abs(length(p - vec2(0.23, 0.25)) - 0.23), fx_seg(p, vec2(0.46, 0.0), vec2(0.46, 0.76))); // d
  return 1e3;
}
float fx_gw(int g){ return g==0?0.52:g==1?0.27:g==2?0.43:g==3?0.44:g==4?0.66:g==5?0.5:g==6?0.4:g==7?0.5:g==8?0.46:0.46; }
// distance (em) to the strokes of "Stay" (line 0) or "Connected" (line 1), centred on x = 0
float fx_text(vec2 p, int line){
  int n = line == 0 ? 4 : 9;
  int gl[9] = int[9](4,5,6,6,7,8,1,7,9);
  if(line == 0){ gl[0]=0; gl[1]=1; gl[2]=2; gl[3]=3; }
  float tot = 0.0; for(int i = 0; i < 9; i++){ if(i >= n) break; tot += fx_gw(gl[i]) + 0.17; } tot -= 0.17;
  float x = -tot*0.5, d = 1e3;
  for(int i = 0; i < 9; i++){ if(i >= n) break; d = min(d, fx_glyph(p - vec2(x, 0.0), gl[i])); x += fx_gw(gl[i]) + 0.17; }
  return d;
}
// card ink (0..1) at card coordinates u (m, from the card centre line), v (m, from the card bottom)
float fx_card_ink(vec2 uv, float fw){
  const float em = 0.0105;
  float d1 = fx_text((uv - vec2(0.0, 0.094)) / em, 0) * em;
  float d2 = fx_text((uv - vec2(0.0, 0.078)) / em, 1) * em;
  float sw = 0.00062 + 0.5*fw;                                   // stroke half-width, widened (and faded) when sub-pixel
  float ink = (1.0 - smoothstep(sw - 0.5*fw - 1e-5, sw + 0.5*fw, min(d1, d2))) * min(1.0, 0.00124 / (2.0*sw));
  // the small Wi-Fi lines: 2 mm high words, drawn as word blobs with letter gaps
  for(int i = 0; i < 4; i++){
    float vy = 0.052 - float(i)*0.0085 + (i > 1 ? -0.002 : 0.0);
    float hwid = i == 0 ? 0.0105 : i == 1 ? 0.0125 : i == 2 ? 0.0105 : 0.0125;
    float hh = (i == 0 || i == 2) ? 0.0008 : 0.0011;
    float b = sdBox2(uv - vec2(0.0, vy), vec2(hwid, hh));
    float letters = smoothstep(0.3, 0.6, vnoise2(vec2(uv.x*2600.0, float(i)*7.0)));
    letters = mix(letters, 0.55, smoothstep(0.0002, 0.0006, fw));
    ink = max(ink, (1.0 - smoothstep(-fw, fw, b)) * letters * ((i == 0 || i == 2) ? 0.55 : 0.85));
  }
  return ink;
}
// q: origin at the centre of the base's footprint on the desk, x right, y toward the wall, z up.
float fixtures_sign(vec3 q, out float id){
  id = float(FX_SIGN_BASE);
  float d = sdRoundBox(q - vec3(0, 0, 0.0065), vec3(0.054, 0.016, 0.0065), 0.0015);     // black acrylic block
  vec3 pq = q; pq.x = abs(pq.x) - 0.050;
  d = min(d, sdRoundBox(pq - vec3(0, 0, 0.036), vec3(0.0038, 0.0085, 0.033), 0.0012));  // side posts
  float card = sdBox(q - vec3(0, 0, 0.0045 + 0.0625), vec3(0.0425, 0.0009, 0.0625));
  if(card < d){ d = card; id = float(FX_SIGN_CARD); }
  return d;
}

// ---------------------------------------------------------------- ceiling devices
// c: device-local, origin at the device centre on the ceiling plane, x,y along the room axes,
// c.z = height ABOVE the ceiling plane (negative = hanging below it).
// thin flanges seen edge-on: past ~3 mm/pixel let them sink flush (preview AO specks); the ring stays in the shading
float fx_drop(float h){ return mix(h, 0.0002, smoothstep(0.002, 0.004, gFoot)); }
float fixtures_smoke(vec3 c, out float id){                       // round detector, ~136 mm
  id = float(FX_DEV_WHITE);
  float hb = fx_drop(0.005); float d = sdRoundCylZ(c - vec3(0, 0, -hb), 0.068, hb, min(0.002, hb*0.9));
  d = min(d, sdRoundCylZ(c - vec3(0, 0, -0.022), 0.056, 0.014, 0.008));
  d = smin(d, sdRoundCylZ(c - vec3(0, 0, -0.038), 0.030, 0.004, 0.003), 0.006);
  // vent ring: shallow radial grooves in the skirt
  float a = atan(c.y, c.x); float g = abs(fract(a*24.0/TAU) - 0.5);
  float rr = length(c.xy);
  if(rr > 0.035 && rr < 0.058 && c.z < -0.012) d = max(d, -(sdBox2(vec2(g*0.012, c.z + 0.024), vec2(0.0015, 0.006))));
  float led = length(c - vec3(0.022, 0.0, -0.0335)) - 0.0018;
  if(led < d){ d = led; id = float(FX_RED); }
  return d;
}
float fixtures_sensor(vec3 c, out float id){                      // small occupancy sensor, ~60 mm
  id = float(FX_DEV_WHITE);
  float d = sdRoundCylZ(c - vec3(0, 0, -0.005), 0.032, 0.005, 0.002);
  d = smin(d, length(c - vec3(0, 0, -0.006)) - 0.016, 0.004);
  return d;
}
float fixtures_strobe(vec3 c, out float id){                      // ceiling horn/strobe: round body, clear lens
  id = float(FX_DEV_WHITE);
  float d = sdRoundCylZ(c - vec3(0, 0, -0.022), 0.086, 0.022, 0.010);
  float lens = sdRoundCylZ(c - vec3(0.0, -0.035, -0.052), 0.026, 0.012, 0.008);
  if(lens < d){ d = lens; id = float(FX_STROBE_LENS); }
  // red "FIRE" lettering as a raised film on the underside (albedo split by position in the material)
  return d;
}
float fixtures_speaker(vec3 c, out float id){                     // flush round speaker, 210 mm trim
  id = float(FX_DEV_WHITE);
  float rr = length(c.xy);
  float ht = fx_drop(0.0025); float trim = opExtrude(abs(rr - 0.096) - 0.009, c.z + ht, ht) - min(0.0008, ht*0.3);
  float d = trim;
  float gr = opExtrude(rr - 0.088, c.z + 0.0012, 0.0012);
  if(gr < d){ d = gr; id = float(FX_SPK_GRILLE); }
  return d;
}
float fixtures_downlight(vec3 c, out float id){                   // 4" downlight: trim ring + reflector + lens
  id = float(FX_METAL_W);
  float rr = length(c.xy);
  float hf = fx_drop(0.002); float d = opExtrude(abs(rr - 0.064) - 0.011, c.z + hf, hf) - min(0.0006, hf*0.3);     // trim flange
#ifdef ARCH_CEILING_CUT_FIXTURES
  // semi-specular cone reflector from r 53 mm at the ceiling up to r 36 mm, lens 70 mm up
  float cone = abs(sdCappedConeZ(c - vec3(0, 0, 0.035), 0.035, 0.054, 0.038)) - 0.0008;
  cone = max(cone, abs(c.z - 0.035) - 0.035);
  if(cone < d){ d = cone; id = float(FX_REFLECTOR); }
  float lens = opExtrude(rr - 0.038, c.z - 0.069, 0.001);
#else
  float lens = opExtrude(rr - 0.053, c.z + 0.0012, 0.0012);
#endif
  if(lens < d){ d = lens; id = float(FX_DL_LENS); }
  return d;
}
float fixtures_diffuser(vec3 c, out float id){                    // 2x2 ft square plaque supply diffuser
  id = float(FX_METAL_W);
  vec2 a = abs(c.xy); float cheb = max(a.x, a.y);
  float hf = fx_drop(0.0025); float flange = opExtrude(abs(cheb - 0.283) - 0.019, c.z + hf, hf) - min(0.0005, hf*0.2);
  float d = flange;
#ifdef ARCH_CEILING_CUT_FIXTURES
  // stepped throat: a 45 deg sloped skirt from the flange up into the neck, round duct above
  float skirt = max(abs((cheb - 0.264) + (c.z - 0.0)) * 0.7071 - 0.001, max(-c.z, c.z - 0.05));
  if(skirt < d){ d = skirt; }
  float neck = max(abs(length(c.xy) - 0.15) - 0.002, max(-(c.z - 0.05), c.z - 0.3));
  if(neck < d){ d = neck; id = float(FX_PLENUM); }
  float back = opExtrude(cheb - 0.22, c.z - 0.055, 0.003);
  if(back < d){ d = back; id = float(FX_PLENUM); }
#else
  // flush build: the sloped throat reads as a lighter metal ring, with a thin dark slot round the plaque
  float gap = opExtrude(cheb - 0.264, c.z + 0.0006, 0.0006);
  if(gap < d){ d = gap; id = cheb < 0.217 ? float(FX_PLENUM) : float(FX_METAL_W); }
#endif
  // centre plaque hangs ~12 mm below the ceiling, softly rounded
  float pl = sdRoundBox(c - vec3(0, 0, -0.012), vec3(0.205, 0.205, 0.004), 0.003);
  if(pl < d){ d = pl; id = float(FX_METAL_W); }
  return d;
}
// return grille: perforated/egg-crate face in a flanged frame. hs = half size of the face (x, y)
float fixtures_grille(vec3 c, vec2 hs, out float id){
  id = float(FX_METAL_W);
  float outer = sdBox2(c.xy, hs + 0.022);
  float inner = sdBox2(c.xy, hs);
  float hf = fx_drop(0.003); float d = opExtrude(max(outer, -inner), c.z + hf, hf) - min(0.0005, hf*0.2);
  // egg-crate: 13 mm square cells, 0.8 mm walls, 12 mm deep
  vec2 cell = c.xy - 0.013*round(c.xy/0.013);
  float web = min(abs(cell.x), abs(cell.y)) - 0.0004;
#ifdef ARCH_CEILING_CUT_FIXTURES
  float ez0 = 0.006, ezh = 0.006, pz = 0.05;
#else
  float ez0 = -0.0065, ezh = 0.006, pz = 0.0004;
#endif
  float crate = max(opExtrude(web, c.z - ez0, ezh), inner);
  // far away the webs are sub-pixel: let them merge into a solid perforated plate (stable, no moire)
  float k = smoothstep(0.002, 0.006, gFoot);
  crate = mix(crate, opExtrude(inner, c.z - (ez0 - ezh + 0.0004), 0.0004), k);
  if(crate < d){ d = crate; id = float(FX_METAL_W); }
  float pl = opExtrude(inner, c.z - pz, 0.0004);
  if(pl < d){ d = pl; id = float(FX_PLENUM); }
  return d;
}

// Volume to cut out of the ceiling tiles for the recessed devices (S2 uses it when it defines
// ARCH_CEILING_CUT_FIXTURES via "// @replaces ARCH_CEILING_CUT_FIXTURES" and does d = max(d, -fixtures_ceiling_cut(p))).
const vec2 FX_DL_A = vec2(3.65, 5.36), FX_DL_B = vec2(5.582, 5.371);   // b from S13 plan_v2
const vec2 FX_DIFF = vec2(2.178, 5.983);
const vec2 FX_GRILLE_C = vec2(1.335, 4.73), FX_GRILLE_H = vec2(0.225, 0.28);
float fixtures_ceiling_cut(vec3 p){
  float zc = p.z - FX_CEIL_Z;
  float d = opExtrude(length(p.xy - FX_DL_A) - 0.054, zc - 0.1, 0.1);
  d = min(d, opExtrude(length(p.xy - FX_DL_B) - 0.054, zc - 0.1, 0.1));
  d = min(d, opExtrude(sdBox2(p.xy - FX_DIFF, vec2(0.265)), zc - 0.1, 0.1));
  d = min(d, opExtrude(sdBox2(p.xy - FX_GRILLE_C, FX_GRILLE_H), zc - 0.1, 0.1));
  return d;
}

// ---------------------------------------------------------------- room placement
#ifdef ARCH_CEILING_CUT_FIXTURES
const float FX_CEIL_TOP = 0.32;     // recessed build reaches up into the plenum
#else
const float FX_CEIL_TOP = 0.004;
#endif
void map_fixtures(vec3 p, inout vec2 res){
#ifdef SDF_NO_ROOM
  return;
#endif
  // ---- desk wall: one thin slab bound, then rows (prints / plates / thermostat)
  float dw = FX_WALL_Y - p.y;
  if(dw < 0.04 + res.x && dw > -0.01 - res.x){
    float k = p.x < 1.505 ? 0.0 : (p.x < 3.074 ? 1.0 : 2.0);
    float cx = k < 0.5 ? FX_PRINT_X.x : (k < 1.5 ? FX_PRINT_X.y : FX_PRINT_X.z);
    float cz = k < 0.5 ? FX_PRINT_ZS.x : (k < 1.5 ? FX_PRINT_ZS.y : FX_PRINT_ZS.z);
    vec3 q = vec3(p.x - cx, p.z - cz, dw);
    if(sdBox(q - vec3(0, 0, 0.016), vec3(0.394, 0.394, 0.017)) < res.x){
      float id; float d = fixtures_print(q, id); addObj(res, d, id);
    }
    // data plate + duplex under each print
    float dx = k < 0.5 ? -0.115 : -0.035;
    vec3 qa = vec3(p.x - (cx + dx + 0.0775), p.z - FX_PLATE_Z, dw);
    if(sdBox(qa - vec3(0, 0, 0.006), vec3(0.115, 0.058, 0.007)) < res.x){
      float id; float d;
      qa.x += 0.0775; d = fixtures_dataplate(qa, id); addObj(res, d, id);
      qa.x -= 0.155;  d = fixtures_duplex(qa, id); addObj(res, d, id);
    }
    // thermostat left of the first print
    vec3 qt = vec3(p.x - FX_THERMO_X, p.z - 1.245, dw);
    if(sdBox(qt - vec3(0, 0, 0.012), vec3(0.039, 0.06, 0.013)) < res.x){ float id; float d = fixtures_thermostat(qt, id); addObj(res, d, id); }
  }
  // ---- table sign on the third desk
  {
    vec3 q = vec3(p.x - FX_SIGN_XY.x, p.y - FX_SIGN_XY.y, p.z - FX_DESK_TOP);
    if(sdBox(q - vec3(0, 0, 0.068), vec3(0.056, 0.018, 0.068)) < res.x){ float id; float d = fixtures_sign(q, id); addObj(res, d, id); }
  }
  // ---- ceiling devices (plan.json ceiling.fixtures_xy), in two clusters.  (A table-driven loop with one call
  // site per device type was tried: dynamic array indexing made it 30% slower on SwiftShader.)
  float hz = p.z - FX_CEIL_Z;
  if(hz > -0.07 - res.x && hz < FX_CEIL_TOP + res.x){
    vec3 c; float id; float d;
    // cluster A: grille, strobe, speaker b, smoke a, diffuser  (x 1.08..2.5, y 3.93..6.2)
    if(sdBox(vec3(p.xy, hz) - vec3(1.79, 5.065, FX_CEIL_TOP*0.5 - 0.035), vec3(0.71, 1.135, FX_CEIL_TOP*0.5 + 0.035)) < res.x){
      c = vec3(p.xy - FX_DIFF, hz);
      if(sdBox(c - vec3(0, 0, FX_CEIL_TOP*0.5 - 0.008), vec3(0.303, 0.303, FX_CEIL_TOP*0.5 + 0.008)) < res.x){ d = fixtures_diffuser(c, id); addObj(res, d, id); }
      c = vec3(p.xy - FX_GRILLE_C, hz);
      if(sdBox(c - vec3(0, 0, FX_CEIL_TOP*0.5 - 0.007), vec3(FX_GRILLE_H + 0.023, FX_CEIL_TOP*0.5 + 0.007)) < res.x){ d = fixtures_grille(c, FX_GRILLE_H, id); addObj(res, d, id); }
      c = vec3(p.xy - vec2(2.153, 5.431), hz);
      if(sdBox(c - vec3(0, 0, -0.021), vec3(0.069, 0.069, 0.021)) < res.x){ d = fixtures_smoke(c, id); addObj(res, d, id); }
      c = vec3(p.xy - vec2(1.78, 4.71), hz);
      if(sdBox(c - vec3(0, 0, -0.003), vec3(0.106, 0.106, 0.0035)) < res.x){ d = fixtures_speaker(c, id); addObj(res, d, id); }
      c = vec3(p.xy - vec2(1.59, 4.02), hz);
      if(sdBox(c - vec3(0, 0, -0.032), vec3(0.087, 0.087, 0.033)) < res.x){ d = fixtures_strobe(c, id); addObj(res, d, id); }
    }
    // cluster B: sensor, downlights, speaker a, smoke b  (x 2.8..5.75, y 5.28..6.11)
    if(sdBox(vec3(p.xy, hz) - vec3(4.27, 5.69, FX_CEIL_TOP*0.5 - 0.025), vec3(1.48, 0.42, FX_CEIL_TOP*0.5 + 0.025)) < res.x){
      // the two downlights share one call site (the nearer one), as do the speaker/smoke pairs across clusters
      vec2 dl = p.x < 4.616 ? FX_DL_A : FX_DL_B;
      c = vec3(p.xy - dl, hz);
      if(sdBox(c - vec3(0, 0, FX_CEIL_TOP*0.5 - 0.002), vec3(0.076, 0.076, FX_CEIL_TOP*0.5 + 0.002)) < res.x){ d = fixtures_downlight(c, id); addObj(res, d, id); }
      c = vec3(p.xy - vec2(5.099, 5.382), hz);
      if(sdBox(c - vec3(0, 0, -0.021), vec3(0.069, 0.069, 0.021)) < res.x){ d = fixtures_smoke(c, id); addObj(res, d, id); }
      c = vec3(p.xy - vec2(2.84, 5.39), hz);
      if(sdBox(c - vec3(0, 0, -0.011), vec3(0.033, 0.033, 0.012)) < res.x){ d = fixtures_sensor(c, id); addObj(res, d, id); }
      c = vec3(p.xy - vec2(4.701, 5.965), hz);
      if(sdBox(c - vec3(0, 0, -0.003), vec3(0.106, 0.106, 0.0035)) < res.x){ d = fixtures_speaker(c, id); addObj(res, d, id); }
    }
  }
}

// ---------------------------------------------------------------- materials
vec3 fx_paper(vec3 p){ return srgb(vec3(0.935, 0.93, 0.915)) * (0.985 + 0.03*vnoise(p*900.0)); }
// Local-frame shading, reusable outside the room (mat_fixtures calls these with the room placement).
// uv: metres from the art centre (x right, y up) in fixtures_print's frame; style as fixtures_ring_ink.
void fixtures_printShade(vec2 uv, int style, inout Mat m){
  vec3 pp = vec3(uv, 0.0);
  vec2 ink = fixtures_ring_ink(uv, style, gFoot);
  vec3 inkCol = mix(srgb(vec3(0.30, 0.31, 0.45)), srgb(vec3(0.04, 0.045, 0.11)), ink.y);
  m.albedo = mix(fx_paper(pp), inkCol, ink.x);
  m.rough = mix(0.9, 0.62, ink.x*ink.y); m.spec = mix(0.03, 0.045, ink.x);
  // cotton paper tooth (bump in the print plane, applied along the shading normal), faded with distance
  float bk = 1.0 - smoothstep(0.0004, 0.002, gFoot);
  if(bk > 0.0){ float e = 0.0004; float h0 = vnoise(pp*1800.0);
    vec2 g2 = vec2(vnoise((pp + vec3(e, 0, 0))*1800.0) - h0, vnoise((pp + vec3(0, e, 0))*1800.0) - h0) / e * 0.00012 * bk;
    vec3 t, b; t = normalize(abs(m.n.z) < 0.9 ? cross(m.n, vec3(0,0,1)) : cross(m.n, vec3(1,0,0))); b = cross(m.n, t); m.n = perturbN(m.n, t*g2.x + b*g2.y); }
}
// q: fixtures_sign's frame (origin at the base footprint centre on the desk, x right, y toward the wall, z up).
// Text is on the -y face of the card.
void fixtures_signShade(vec3 q, inout Mat m){
  vec3 base = srgbHex(0xd7a46c) * (0.97 + 0.06*vnoise(q*700.0));
  m.albedo = base; m.rough = 0.55; m.spec = 0.04;
  if(q.y < -0.0005){
    float ink = fx_card_ink(vec2(q.x, q.z - 0.0045), gFoot);
    m.albedo = mix(base, srgbHex(0x2e2620), ink*0.95);
  }
}
bool mat_fixtures(int id, vec3 p, inout Mat m){
  if(id < 650 || id > 699) return false;
  if(id == FX_FRAME){                     // black satin painted wood, faint brush texture along the members
    m.albedo = srgbHex(0x141414) * (0.9 + 0.2*vnoise(p*vec3(60.0, 600.0, 60.0)));
    m.rough = 0.38; m.spec = 0.045; }
  else if(id == FX_MAT){                  // white 8-ply museum board; the bevel core is the same white
    m.albedo = srgb(vec3(0.95, 0.945, 0.93)) * (0.99 + 0.02*vnoise(p*1500.0)); m.rough = 0.92; m.spec = 0.03; }
  else if(id == FX_PRINT){
    float k = p.x < 1.505 ? 0.0 : (p.x < 3.074 ? 1.0 : 2.0);
    float cx = k < 0.5 ? FX_PRINT_X.x : (k < 1.5 ? FX_PRINT_X.y : FX_PRINT_X.z);
    float cz = k < 0.5 ? FX_PRINT_ZS.x : (k < 1.5 ? FX_PRINT_ZS.y : FX_PRINT_ZS.z);
    fixtures_printShade(vec2(p.x - cx, p.z - cz), int(k + 0.5), m);
  }
  else if(id == FX_GLAZE){ m.albedo = vec3(0.97, 0.99, 0.98); m.rough = 0.0; m.trans = 1.0; m.ior = 1.52; m.thin = 1.0; }
  else if(id == FX_PLATE){ m.albedo = srgbHex(0xeeece6); m.rough = 0.28; m.spec = 0.045; }
  else if(id == FX_SLOT){ m.albedo = srgbHex(0x0b0b0b); m.rough = 0.6; }
  else if(id == FX_JACK){ m.albedo = srgbHex(0x1f6fc2); m.rough = 0.35; }
  else if(id == FX_LABEL){                 // small printed label: white with a grey text line
    float t = step(abs(p.z - (FX_PLATE_Z + 0.040)), 0.0011) * step(0.4, vnoise2(vec2(p.x*3000.0, 1.0)));
    t = mix(t, 0.2, smoothstep(0.0003, 0.001, gFoot));
    m.albedo = mix(srgbHex(0xf2f2ee), srgbHex(0x555555), t); m.rough = 0.15; m.spec = 0.05; }
  else if(id == FX_SCREW){ m.albedo = srgbHex(0xe8e6e0); m.rough = 0.3; m.spec = 0.045; }
  else if(id == FX_SIGN_CARD){
    fixtures_signShade(vec3(p.x - FX_SIGN_XY.x, p.y - FX_SIGN_XY.y, p.z - FX_DESK_TOP), m);
  }
  else if(id == FX_SIGN_BASE){ m.albedo = srgbHex(0x0d0d0d); m.rough = 0.12; m.spec = 0.05; }
  else if(id == FX_DEV_WHITE){
    m.albedo = srgbHex(0xeeede8); m.rough = 0.4; m.spec = 0.045;
    // fire strobe: red "FIRE" film on the underside, opposite the lens
    vec2 s = p.xy - vec2(1.59, 4.02);
    if(length(s) < 0.09 && p.z < FX_CEIL_Z - 0.035){
      vec2 l = s - vec2(0.0, 0.035);
      float txt = step(abs(l.y), 0.007) * step(abs(l.x), 0.026) * step(0.3, fract(l.x/0.013 + 0.5)*1.0);
      m.albedo = mix(m.albedo, srgbHex(0xc0141a), txt);
    }
  }
  else if(id == FX_METAL_W){ m.albedo = srgbHex(0xefeee9); m.rough = 0.35; m.spec = 0.045; }
  else if(id == FX_PLENUM){ m.albedo = srgbHex(0x101010); m.rough = 0.9; m.spec = 0.02; }
  else if(id == FX_STROBE_LENS){ m.albedo = srgbHex(0xe6e8ea); m.rough = 0.12; m.spec = 0.05; }
  else if(id == FX_REFLECTOR){ m.albedo = vec3(0.86, 0.86, 0.85); m.metal = 1.0; m.rough = 0.22; }
  else if(id == FX_DL_LENS){ m.albedo = srgbHex(0xf4f3ef); m.rough = 0.5; m.spec = 0.04; }
  else if(id == FX_SPK_GRILLE){
    // micro-perforated white grille: hole pattern in albedo + a faint bead ring, averaged when sub-pixel
    vec2 g = p.xy / 0.0035; vec2 f = fract(g) - 0.5;
    float hole = 1.0 - smoothstep(0.22, 0.3, length(f));
    hole = mix(hole, 0.19, smoothstep(0.0008, 0.003, gFoot));
    m.albedo = mix(srgbHex(0xecebe6), srgbHex(0x2a2a2a), hole); m.rough = 0.5; m.spec = 0.04; }
  else if(id == FX_THERMO){ m.albedo = srgbHex(0xf0efea); m.rough = 0.3; m.spec = 0.045; }
  else if(id == FX_THERMO_LCD){
    // grey LCD with dark segment digits
    vec2 l = vec2(p.x - FX_THERMO_X, p.z - 1.245 - 0.022);
    float dig = 0.0;
    for(int i = 0; i < 2; i++){ vec2 q = l - vec2(-0.006 + 0.012*float(i), 0.0);
      float seg = min(min(sdBox2(q - vec2(0, 0.007), vec2(0.004, 0.0007)), sdBox2(q, vec2(0.004, 0.0007))),
                      min(sdBox2(q - vec2(0, -0.007), vec2(0.004, 0.0007)), sdBox2(vec2(abs(q.x) - 0.004, abs(q.y) - 0.0035), vec2(0.0007, 0.003))));
      dig = max(dig, 1.0 - smoothstep(0.0, 0.0004 + gFoot, seg)); }
    m.albedo = mix(srgbHex(0x9a9d98), srgbHex(0x1a1c1a), dig*0.9); m.rough = 0.1; m.spec = 0.05; }
  else if(id == FX_RED){ m.albedo = srgbHex(0xd01818); m.rough = 0.3; m.emit = vec3(0.6, 0.02, 0.02); }
  else return false;
  return true;
}
