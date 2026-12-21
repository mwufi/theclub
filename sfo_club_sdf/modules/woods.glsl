// ============================================================================
// S5 woods, floors, textiles: the shared procedural materials (ids 400..499).
// Material-only module: map_woods stays empty; the geometry belongs to S2/S4/S7.
//
// Shared ids (core/ids.glsl) work from the world position alone, so any module can
// just  addObj(res, d, float(W_OAK_SLAT))  and get a plausible material.
// For per-instance variation (one tone per slat / lattice member), use the
// variant ids below, or call the reusable functions from your own mat_<module>
// with board-local coordinates (best quality: you know your own frame).
//
//   Variant ids (owned here, defined in this file because core/ids.glsl is read-only):
//     WOODS_SLAT_ID(k)   = 420 + (k & 31)   oak slat number k (k = slat index along the wall;
//                                           consecutive k share "batch" tones like the photos)
//     WOODS_TEAK_ID(a)   = 460 + a, a 0..15 teak lattice member whose grain runs at angle
//                                           a*11.25 deg in the y-z plane (lattice wall at x = const):
//                                           axis = (0, cos, sin). Use WOODS_TEAK_ANGLE(rad) to pick a.
//
//   Reusable functions (all take board-local q: q.x along the grain, q.y across the face,
//   q.z out of the face (0 on the face, negative inside the board)):
//     float woods_figure(vec3 q, WoodSpec w, float seed, out float h)  -> 0..1 darkness, h = height (m)
//     vec3  woods_grain(vec3 p, vec3 axis, float seed, WoodSpec w)    -> linear albedo, any point
//     void  woods_shadeBoard(vec3 q, vec3 tx, vec3 ty, WoodSpec w, float seed, float bump, inout Mat m)
//     void  woods_oakSlat(vec3 q, vec3 tx, vec3 ty, float slatIndex, inout Mat m)  q in slat frame, tx/ty its world axes
//     void  woods_lvp(vec3 p, inout Mat m)  /  woods_carpet(vec3 p, inout Mat m)  /  woods_felt(vec3 p, inout Mat m)  (world point)
//     WoodSpec woods_spec_oakSlat() / _teak() / _walnut() / _oakCabinet() / _lvp()
// Everything fades sub-pixel detail with gFoot (pixel footprint), so far surfaces stay calm.
// ============================================================================

#ifndef WOODS_SLAT_ID
#define WOODS_SLAT_ID(k)    (420 + ((k) & 31))
#endif
#ifndef WOODS_TEAK_ID
#define WOODS_TEAK_ID(a)    (460 + ((a) & 15))
#endif
#ifndef WOODS_TEAK_ANGLE
#define WOODS_TEAK_ANGLE(r) (int(floor(mod((r) / 3.14159265 * 16.0 + 0.5, 16.0))))
#endif

void map_woods(vec3 p, inout vec2 res){ }

struct WoodSpec {
  vec3  light;      // earlywood colour (linear)
  vec3  dark;       // latewood colour (linear)
  float rings;      // growth rings per metre of radius
  float cathedral;  // 0 = quarter/rift (straight stripes), 1 = flat-sawn arches
  float pith;       // pith depth behind the face for flat-sawn boards (m)
  float contrast;   // latewood contrast 0..1
  float pores;      // open pores (oak: ~1, walnut ~0.4, laminate print ~0.2)
  float flecks;     // medullary ray flecks (quarter-sawn oak)
  float streak;     // dark distressed dashes (LVP print)
  float knots;      // knot density
  float leaf;       // veneer leaf / board width across the grain (m); 0 = one board
  float leafLen;    // board length along the grain (m); 0 = endless
  float toneVar;    // per-board value spread
  float hueVar;     // per-board warmth spread
};

// ---------------------------------------------------------------- specs
// Colours are albedo estimates (linear) from the photos' wood under their warm light,
// corrected toward typical measured wood albedos (light oak ~0.35-0.45 earlywood).
WoodSpec woods_spec_oakSlat(){ WoodSpec w;   // paler honey white oak, rift-sawn slats (4972/4974)
  w.light=srgbHex(0xc9a074); w.dark=srgbHex(0x86592f); w.rings=230.0; w.cathedral=0.25; w.pith=0.03;
  w.contrast=0.8; w.pores=1.0; w.flecks=0.6; w.streak=0.15; w.knots=0.05; w.leaf=0.0; w.leafLen=0.0;
  w.toneVar=0.12; w.hueVar=0.03; return w; }
WoodSpec woods_spec_teak(){ WoodSpec w;      // muted orange-brown satin veneer (4965)
  w.light=srgbHex(0xc58a55); w.dark=srgbHex(0x93582c); w.rings=180.0; w.cathedral=0.35; w.pith=0.05;
  w.contrast=0.35; w.pores=0.45; w.flecks=0.0; w.streak=0.0; w.knots=0.0; w.leaf=0.085; w.leafLen=1.1;
  w.toneVar=0.07; w.hueVar=0.02; return w; }
WoodSpec woods_spec_walnut(){ WoodSpec w;    // taupe medium-brown, low contrast (4969 desks)
  w.light=srgbHex(0x765640); w.dark=srgbHex(0x4e3627); w.rings=150.0; w.cathedral=0.75; w.pith=0.06;
  w.contrast=0.45; w.pores=0.4; w.flecks=0.0; w.streak=0.05; w.knots=0.0; w.leaf=0.16; w.leafLen=2.4;
  w.toneVar=0.05; w.hueVar=0.015; return w; }
WoodSpec woods_spec_oakCabinet(){ WoodSpec w; // warm orange rift oak, vertical grain (4973 credenza)
  w.light=srgbHex(0xbd7a44); w.dark=srgbHex(0x8c5028); w.rings=220.0; w.cathedral=0.2; w.pith=0.04;
  w.contrast=0.4; w.pores=0.7; w.flecks=0.2; w.streak=0.0; w.knots=0.0; w.leaf=0.12; w.leafLen=2.4;
  w.toneVar=0.05; w.hueVar=0.02; return w; }
WoodSpec woods_spec_lvp(){ WoodSpec w;       // printed light-mid oak, flat-sawn, distressed (4964/4973/4974)
  w.light=srgbHex(0xd0a47c); w.dark=srgbHex(0x8e6244); w.rings=190.0; w.cathedral=0.85; w.pith=0.035;
  w.contrast=0.42; w.pores=0.35; w.flecks=0.0; w.streak=1.0; w.knots=0.3; w.leaf=0.0; w.leafLen=0.0;
  w.toneVar=0.16; w.hueVar=0.03; return w; }

// ---------------------------------------------------------------- figure
// q: x along grain, y across face, z out of face. Returns darkness 0..1; h = surface height (m, <= 0).
float woods_figure(vec3 q, WoodSpec w, float seed, out float h){
  float fp = gFoot;
  vec3 s3 = hash33(vec3(seed*1.31+0.17, seed*0.73+5.3, 2.9));
  // pith line: flat-sawn boards have it a few cm behind the face, wandering along the board
  float wob = fbm2(vec2(q.x*0.7 + s3.x*40.0, seed*2.7), 3) - 0.5;
  float yo  = mix(-0.40, 0.0, w.cathedral) + (s3.y-0.5)*0.10 + wob*0.08*w.cathedral;
  float dz  = w.pith*(0.5+s3.z) + wob*0.025 + 0.004 + (s3.x-0.5)*0.06*q.x;   // logs taper: the face cuts the rings at a slant -> arches
  dz = max(dz, 0.002);
  float r, drdy;
  if(w.leaf > 0.0 || w.leafLen > 0.0){
    vec2 cs = vec2(q.y - yo, q.z + dz*w.cathedral + 0.25*(1.0-w.cathedral));
    r = length(cs); drdy = abs(cs.x)/max(r, 1e-4);
  } else { r = q.y*(0.92 + 0.16*s3.y) + 0.02*wob + 0.3*w.cathedral*q.z; drdy = 1.0; }  // unbounded board: rift stripes, translation invariant

  // slight cross-grain wiggle of the rings (fibre waviness), coarse along the grain
  r += 0.0025*(vnoise(vec3(q.x*3.0, q.y*40.0, seed)) - 0.5);
  r += 0.007*(fbm(vec3(q.x*2.5, q.y*9.0, seed*0.37), 3) - 0.5);   // slow bends: growth wasn't uniform
  // knots: sparse elliptical knots that bend the rings and have a dark core
  float knot = 0.0;
  if(w.knots > 0.0){
    float cx = floor(q.x/0.45); float kh = hash21(vec2(cx, seed+11.0));
    if(kh < w.knots*0.6){
      vec2 kc = vec2((cx + 0.2 + 0.6*hash21(vec2(cx, seed+3.0)))*0.45, (hash21(vec2(cx, seed+7.0))-0.5)*0.12);
      vec2 dk = (q.xy - kc)*vec2(0.22, 1.0);
      float dd = length(dk);
      float kr = 0.0025 + 0.004*hash21(vec2(cx, seed+5.0));
      r += 0.006*exp(-dd/(kr*2.5));                 // rings swirl round the knot
      knot = 1.0 - smoothstep(kr*0.6, kr + fp, dd);  // dark core
    }
  }
  float rr = r*w.rings;
  rr += 2.2*fbm(vec3(rr*0.12, seed*3.1, 1.0), 2);   // ring widths vary from ring to ring
  float f = fract(rr); float ringId = floor(rr);
  // earlywood -> latewood gradually, abrupt return at the ring boundary; each ring its own strength/width
  float rh = hash11(ringId*0.618 + seed);
  float lw0 = 0.35 + 0.35*rh;
  float lw = smoothstep(lw0, 0.93, f) * (1.0 - smoothstep(0.96, 1.0, f)) * (0.45 + 0.75*hash11(ringId*1.37 + seed*0.5));
  // LOD: rings on the face are spaced ~ 1/(rings * |dr/dy|); fade once they reach ~2 px
  // (on a flat-sawn face the arches are wide where the face is tangent to the rings)
  float ringPix = (1.0/(w.rings*max(drdy, 0.05))) / max(fp, 1e-5);
  float ringFade = smoothstep(0.6, 1.8, ringPix);   // the tracer jitters + accumulates: ~1 px is safe
  float v = mix(0.32, lw, ringFade) * w.contrast;
  // board-scale figure that survives any distance: darker/lighter bands running with the grain
  v += 0.22*w.contrast*(fbm2(vec2(q.x*0.6, q.y*22.0) + seed*1.7, 3) - 0.5);
  // fibre streaks: elongated low-amplitude tone variation along the grain
  float fib = 0.6*(vnoise(vec3(q.x*6.0, q.y*350.0, seed*7.0)) - 0.5) + 0.6*w.streak*(vnoise(vec3(q.x*14.0, q.y*900.0, seed*9.0)) - 0.5);
  float fibFade = smoothstep(0.006, 0.002, fp);
  v += 0.18*fib*fibFade;
  // open pores: fine dark dashes, mostly in earlywood (ring porous oak)
  float pore = 0.0;
  if(w.pores > 0.0){
    float pn = vnoise(vec3(q.x*28.0, q.y*1400.0, seed*13.0 + q.z*1400.0));
    pore = smoothstep(0.72, 0.9, pn) * (1.0 - 0.6*lw);
    float pf = smoothstep(0.0016, 0.0005, fp);
    v += w.pores*mix(0.04, 0.35*pore, pf);         // sub-pixel pores still darken a little
    pore *= pf;
  }
  // medullary ray flecks (silver grain): short pale lenses across the grain on quarter-ish faces
  if(w.flecks > 0.0){
    float fl = vnoise(vec3(q.x*45.0, q.y*9.0, seed*5.0 + 3.0));
    float fk = smoothstep(0.78, 0.9, fl) * (1.0 - w.cathedral) * smoothstep(0.003, 0.001, fp);
    v -= 0.25*w.flecks*fk;
  }
  // distressed dark dashes (LVP print), clustered
  float st = 0.0;
  if(w.streak > 0.0){
    float cl = smoothstep(0.45, 0.75, vnoise(vec3(q.x*1.3, q.y*9.0, seed + 40.0)));
    float da = vnoise(vec3(q.x*5.0, q.y*180.0, seed + 41.0));
    st = smoothstep(0.80, 0.93, da) * cl * w.streak;
    v += 0.55*st;
    v += 0.35*w.streak*(smoothstep(0.55, 0.85, fbm2(vec2(q.x*2.0, q.y*14.0) + seed*0.31, 3)) - 0.15);   // cloudy darker smudges
  }
  v = mix(v, 1.15, knot);
  // height: latewood stands proud a hair (brushed/embossed), pores, dashes and knots are recessed
  h = 0.00006*lw*ringFade - 0.00012*pore - 0.00010*st - 0.0002*knot;
  return clamp(v, -0.3, 1.4);
}

// board layout across/along the grain -> local coords inside the board + board seed
vec3 woods_board(vec3 q, WoodSpec w, float seed, out float bseed){
  float bi = 0.0, bj = 0.0;
  if(w.leaf > 0.0){ bi = floor(q.y / w.leaf); q.y -= (bi + 0.5)*w.leaf; }
  if(w.leafLen > 0.0){ float off = hash21(vec2(bi, seed+21.0))*w.leafLen; bj = floor((q.x + off)/w.leafLen); q.x += off - (bj+0.5)*w.leafLen; }
  bseed = seed + 17.0*bi + 131.0*bj + 0.5;
  return q;
}

vec3 woods_tone(WoodSpec w, float v, float bseed){
  vec3 c = mix(w.light, w.dark, clamp(v, 0.0, 1.0));
  if(v < 0.0) c = mix(w.light, w.light*1.12, -v);
  if(v > 1.0) c = mix(w.dark, w.dark*0.45, v - 1.0);
  float t = (hash11(bseed*1.7+0.3) - 0.5)*2.0, hu = (hash11(bseed*2.3+0.9) - 0.5)*2.0;
  c *= 1.0 + w.toneVar*t;
  c *= vec3(1.0 + w.hueVar*hu, 1.0, 1.0 - 1.5*w.hueVar*hu);
  return c;
}

// albedo only, any point, grain along 'axis' (handy for small props)
vec3 woods_grain(vec3 p, vec3 axis, float seed, WoodSpec w){
  axis = normalize(axis); vec3 t, b; vec3 a2 = abs(axis.z) < 0.9 ? vec3(0,0,1) : vec3(1,0,0);
  t = normalize(cross(axis, a2)); b = cross(axis, t);
  vec3 q = vec3(dot(p, axis), dot(p, t), dot(p, b)*0.0);
  float bs; q = woods_board(q, w, seed, bs); float h; float v = woods_figure(q, w, bs, h);
  return woods_tone(w, v, bs);
}

// full board shading: q board-local, tx/ty world directions of q.x/q.y on the surface
void woods_shadeBoard(vec3 q, vec3 tx, vec3 ty, WoodSpec w, float seed, float bump, inout Mat m){
  float bs; vec3 qb = woods_board(q, w, seed, bs);
  float h0; float v = woods_figure(qb, w, bs, h0);
  m.albedo = woods_tone(w, v, bs);
  if(bump > 0.0 && gFoot < 0.002){
    float e = max(gFoot*0.75, 1.5e-4), h1, h2;
    woods_figure(qb + vec3(e,0,0), w, bs, h1);
    woods_figure(qb + vec3(0,e,0), w, bs, h2);
    vec3 g = (tx*(h1-h0) + ty*(h2-h0)) / e;
    m.n = perturbN(m.n, g*bump);
  }
}

// frame on a surface: grain along 'axis' projected into the tangent plane; falls back to 'alt'
void woods_frame(vec3 n, vec3 axis, vec3 alt, out vec3 tx, out vec3 ty){
  vec3 a = axis - n*dot(axis, n);
  if(dot(a,a) < 0.08){ a = alt - n*dot(alt, n); }
  if(dot(a,a) < 1e-4){ a = abs(n.z) < 0.9 ? cross(n, vec3(0,0,1)) : cross(n, vec3(1,0,0)); }
  tx = normalize(a); ty = cross(n, tx);
}

// ---------------------------------------------------------------- satin finish helper
void woods_finish(inout Mat m, float rough, vec3 p, float seed){
  // lacquer/satin: rough varies a little (wiping marks, wear), F0 of a clear coat
  // satin lacquer = a thin clear coat over a duller wood base (base rough higher: open grain under the film)
  float wv = 0.9 + 0.2*vnoise(p*7.0 + seed);
  m.rough = min(1.0, rough*1.3 + 0.1); m.spec = 0.04; m.metal = 0.0;
  m.coat = 1.0; m.coatRough = rough * wv;
}

// ---------------------------------------------------------------- oak slats
// slatIndex: integer slat number along the wall. q: x up the slat (grain), y across its face, z out.
void woods_oakSlat(vec3 q, vec3 tx, vec3 ty, float slatIndex, inout Mat m){
  WoodSpec w = woods_spec_oakSlat();
  // each slat is its own stick of wood; panel batches of ~8 slats share a tone; some pale blonde ones
  float batch = floor(slatIndex/8.0);
  float hb = hash11(batch*3.7 + 1.1), hs = hash11(slatIndex*1.93 + 0.4);
  float seg = floor(q.x/2.4);                        // joint every 2.4 m: a new piece above it
  float seed = slatIndex*7.0 + seg*53.0;
  float tone = 0.84 + 0.22*hb + 0.2*(hash11(slatIndex*5.31 + seg*2.0) - 0.5);
  w.light *= tone; w.dark *= tone;
  w.light *= vec3(1.0 + 0.06*(hb-0.5), 1.0, 1.0 - 0.1*(hb-0.5)); w.dark *= vec3(1.0 + 0.06*(hb-0.5), 1.0, 1.0 - 0.1*(hb-0.5));
  if(hs < 0.14){ w.light = mix(w.light, srgbHex(0xd8b88e), 0.7); w.dark = mix(w.dark, srgbHex(0xa98058), 0.6); }
  else if(hs > 0.9){ w.light *= vec3(0.92, 0.86, 0.80); w.dark *= vec3(0.9, 0.82, 0.74); }   // a few darker, redder sticks
  w.cathedral = 0.1 + 0.5*hash11(seed + 0.7);        // rift to flat-ish, per stick
  woods_shadeBoard(q, tx, ty, w, seed, 1.0, m);
  woods_finish(m, 0.55, q*vec3(1.0,1.0,1.0), seed);  // matte lacquer: slats read soft in the photos
}

// ---------------------------------------------------------------- LVP floor
// world xy on the floor; planks run along x (parallel to the desk wall), 0.18 x 1.22 m, staggered rows.
#define WOODS_LVP_W 0.18
#define WOODS_LVP_L 1.22
void woods_lvp(vec3 p, inout Mat m){
  WoodSpec w = woods_spec_lvp();
  w.leaf = WOODS_LVP_W;            // q is plank-local: use the bounded (cathedral) figure
  float row = floor(p.y / WOODS_LVP_W);
  float off = (0.25 + 0.5*hash11(row*1.37 + 2.0)) * WOODS_LVP_L + row*0.37;
  float xx = p.x + off;
  float col = floor(xx / WOODS_LVP_L);
  vec3 q = vec3(xx - (col+0.5)*WOODS_LVP_L, p.y - (row+0.5)*WOODS_LVP_W, 0.0);
  // LVP is a printed film: 8 designs repeat over the floor (seed = design), plus per-plank print offset
  float plank = hash21(vec2(row, col));
  float design = floor(plank*8.0);
  float h0; float v = woods_figure(q + vec3(design*3.1, 0.0, 0.0), w, design*11.0 + 3.0, h0);
  // within-plank gentle tone gradient, plank-to-plank contrast
  v += 0.12*(q.x / WOODS_LVP_L)*(hash11(plank*9.1) - 0.5)*2.0;
  m.albedo = woods_tone(w, v, plank*97.0 + 1.0);
  // micro-bevel seams (1.5 mm), long sides and end joints
  float fp = gFoot;
  float dy = 0.5*WOODS_LVP_W - abs(q.y), dx = 0.5*WOODS_LVP_L - abs(q.x);
  float de = min(dy, dx);
  float bev = 0.0015;
  float seam = 1.0 - smoothstep(bev*0.35, bev*0.35 + fp, de);
  m.albedo *= 1.0 - 0.55*seam*clamp(bev/(fp*1.5), 0.12, 1.0);
  vec3 g = vec3(0);
  if(fp < 0.002){
    float e = max(fp*0.75, 1.5e-4), h1, h2;
    woods_figure(q + vec3(design*3.1 + e, 0.0, 0.0), w, design*11.0 + 3.0, h1);
    woods_figure(q + vec3(design*3.1, e, 0.0), w, design*11.0 + 3.0, h2);
    g = vec3(h1 - h0, h2 - h0, 0.0) / e * 1.5;     // embossed-in-register grain
    if(de < bev){                                   // bevel slopes down toward the joint
      float s = 0.35*(1.0 - de/bev);
      if(dy < dx) g.y += -sign(q.y)*s; else g.x += -sign(q.x)*s;
    }
  }
  m.n = perturbN(m.n, g);
  m.rough = 0.6; m.spec = 0.04; m.metal = 0.0;
  m.coat = 0.8; m.coatRough = 0.32 + 0.12*vnoise(p*3.0) + 0.15*seam;   // urethane wear layer, scuffs
}

// ---------------------------------------------------------------- loop carpet tile
// 0.5 m tiles, quarter-turned, cloudy grey pattern with a directional "strié" in each tile.
float woods_carpetPattern(vec2 w, vec2 u, float fp){
  // w world xy (continuous clouds), u tile coords (directional strie, turns with the tile)
  float c  = fbm2(w*vec2(9.0, 9.0) + 7.0, 4);        // mottled blotches ~ 3-10 cm
  float c2 = fbm2(w*vec2(1.2, 1.2) + 2.0, 2);        // big soft drift
  float sd = fbm2(u*vec2(4.0, 30.0) + 3.0, 3);       // short streaks along the tile's x
  float hm = vnoise2(u*vec2(160.0, 120.0));          // yarn heather ~ 7 mm
  float hf = smoothstep(0.01, 0.003, fp);
  return 0.5*smoothstep(0.28, 0.75, c) + 0.3*(c2 - 0.5) + 0.25*(sd - 0.5) + hf*0.25*(hm - 0.5) + 0.12;
}
void woods_carpet(vec3 p, inout Mat m){
  float fp = gFoot;
  vec2 ti = floor(p.xy / 0.5); vec2 u = p.xy - (ti + 0.5)*0.5;
  int quarter = int(mod(ti.x + ti.y, 2.0));           // quarter-turn installation
  vec2 uu = quarter == 1 ? vec2(-u.y, u.x) : u;
  // the pattern is continuous over the floor but each tile shows its own patch (random offset)
  vec2 off = hash22(ti + 13.0)*8.0;
  float k = woods_carpetPattern(p.xy, uu + off, fp);
  vec3 dark = srgbHex(0x77777a), mid = srgbHex(0x9d9c9b), lite = srgbHex(0xbcbab7);
  vec3 c = mix(dark, mid, smoothstep(0.0, 0.45, k));
  c = mix(c, lite, smoothstep(0.45, 0.85, k));
  // loops: rows of yarn loops ~ 2.5 mm pitch; in shadowed pits the yarn is darker
  vec2 lp = uu*vec2(1.0/0.0025, 1.0/0.0032);
  float loop = 0.5 + 0.5*sin(lp.x*TAU)*sin(lp.y*TAU*0.5 + 0.5*sin(lp.x*PI));
  float lf = smoothstep(0.0015, 0.0005, fp);
  c *= mix(0.93, 0.78 + 0.3*loop, lf);               // sub-pixel loops still self-shadow (darker on average)
  // tile seams: the pile parts slightly, a faint darker line
  vec2 dt = 0.25 - abs(u); float de = min(dt.x, dt.y);
  float seam = 1.0 - smoothstep(0.0005, 0.0005 + fp, de);
  c *= 1.0 - 0.3*seam*clamp(0.001/(fp*1.5), 0.15, 1.0);
  m.albedo = c;
  if(lf > 0.0){
    vec2 gl = vec2(cos(lp.x*TAU)*sin(lp.y*TAU*0.5)*TAU/0.0025, sin(lp.x*TAU)*cos(lp.y*TAU*0.5)*PI/0.0032)*0.0004*lf;
    if(quarter == 1) gl = vec2(gl.y, -gl.x);
    m.n = perturbN(m.n, vec3(gl, 0.0));
  }
  m.rough = 1.0; m.spec = 0.02; m.metal = 0.0;       // nylon loops: almost no gloss
  m.sheen = c*0.35; m.sheenRough = 0.8;              // fibre tips catch grazing light
}

// ---------------------------------------------------------------- felt / black finishes
void woods_felt(vec3 p, inout Mat m){
  float fp = gFoot;
  float f = fbm(p*vec3(900.0, 900.0, 900.0), 2);                 // PET fibres
  float ff = smoothstep(0.002, 0.0006, fp);
  m.albedo = srgbHex(0x1c1c1d) * mix(1.0, 0.75 + 0.5*f, ff) * (0.92 + 0.16*fbm(p*12.0, 2));
  m.rough = 1.0; m.spec = 0.0; m.metal = 0.0;
  m.sheen = vec3(0.07); m.sheenRough = 0.55;          // PET felt: soft grey sheen at grazing angles
  if(ff > 0.0){ vec3 e = vec3(0.0006, 0, 0); float h0 = fbm(p*900.0, 2);
    vec3 g = vec3(fbm((p+e.xyy)*900.0, 2)-h0, fbm((p+e.yxy)*900.0, 2)-h0, fbm((p+e.yyx)*900.0, 2)-h0)/e.x*0.00015*ff;
    m.n = perturbN(m.n, g); }
}
void woods_blackSolid(vec3 p, inout Mat m, vec3 col, float rough){
  m.albedo = col * (0.94 + 0.12*vnoise(p*40.0));
  m.rough = rough * (0.85 + 0.3*fbm(p*4.0, 3));       // wipe marks / wear
  m.spec = 0.045; m.metal = 0.0;
  // orange-peel / fine speckle so the reflections break up a little
  if(gFoot < 0.002){ float s = 1.0/0.004; vec3 e = vec3(0.0005, 0, 0); float h0 = vnoise(p*s);
    vec3 g = vec3(vnoise((p+e.xyy)*s)-h0, vnoise((p+e.yxy)*s)-h0, vnoise((p+e.yyx)*s)-h0)/e.x*0.00002;
    m.n = perturbN(m.n, g); }
}

// ---------------------------------------------------------------- dispatcher
bool mat_woods(int id, vec3 p, inout Mat m){
  if(id < 400 || id > 499) return false;
  vec3 n = m.n; vec3 tx, ty;
  if(id == W_LVP_FLOOR){ woods_lvp(p, m); return true; }
  if(id == W_CARPET_GREY){ woods_carpet(p, m); return true; }
  if(id == W_FELT_BACK){ woods_felt(p, m); return true; }
  if(id == W_EDGE_STRIP){ woods_blackSolid(p, m, srgbHex(0x161616), 0.6); m.spec = 0.035; return true; }
  if(id == W_BENCH_TOP){ woods_blackSolid(p, m, srgbHex(0x1a1816), 0.38); return true; }
  if(id == W_BASE_BLACK){ woods_blackSolid(p, m, srgbHex(0x141414), 0.5); return true; }
  if(id == W_OAK_SLAT || (id >= 420 && id < 452)){
    woods_frame(n, vec3(0,0,1), vec3(1,0,0), tx, ty);
    vec3 q = vec3(dot(p, tx), dot(p, ty), 0.0);
    float k = id == W_OAK_SLAT ? 100.0 : float(id - 420);   // plain id: one shared figure, no per-slat tone
    woods_oakSlat(q, tx, ty, k, m);
    return true;
  }
  if(id == W_TEAK_LATTICE || (id >= 460 && id < 476)){
    vec3 ax = vec3(0,0,1);
    if(id >= 460){ float a = float(id - 460)*PI/16.0; ax = vec3(0.0, cos(a), sin(a)); }
    woods_frame(n, ax, vec3(0,1,0), tx, ty);
    vec3 q = vec3(dot(p, tx), dot(p, ty), 0.0);
    woods_shadeBoard(q, tx, ty, woods_spec_teak(), float(id)*3.0, 0.6, m);
    woods_finish(m, 0.42, p, 3.0);
    return true;
  }
  if(id == W_WALNUT_DESK){
    woods_frame(n, vec3(1,0,0), vec3(0,0,1), tx, ty);
    vec3 q = vec3(dot(p, tx), dot(p, ty), 0.0);
    woods_shadeBoard(q, tx, ty, woods_spec_walnut(), 4.0, 0.5, m);
    woods_finish(m, 0.36, p, 4.0);
    return true;
  }
  if(id == W_OAK_CABINET){
    woods_frame(n, vec3(0,0,1), vec3(0,1,0), tx, ty);
    vec3 q = vec3(dot(p, tx), dot(p, ty), 0.0);
    woods_shadeBoard(q, tx, ty, woods_spec_oakCabinet(), 5.0, 0.6, m);
    woods_finish(m, 0.4, p, 5.0);
    return true;
  }
  return false;
}
