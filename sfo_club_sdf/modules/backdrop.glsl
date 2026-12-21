// ============================================================================
// S10 LOUNGE BACKDROP: what the storefront glass shows (IMG_4963, video ~6.5 s).
// Owner: S10.  ids 800..899.  SPEC frame (metres, z up, storefront glass at y = 0,
// 45 deg glass return from (1.97, 0) toward +x +y).
//
// Everything lives in the region R = { y < 0 } U { beyond the 45 deg return },
// clipped to y < 1 so nothing can reach into the work room.  One cheap plane
// test (backdrop_region) skips the whole module for rays inside the room.
//
// Parts (layout read from IMG_4963 + video 6.5 s; a plausible reading, not a survey):
//   floor        grey 0.6 x 1.2 porcelain (glossy), white/grey "tumbling block" hex marble
//                wedge at the door, round dark-green carpet under the chairs
//   ceiling      oval perforated "starry" field at z 3.75 with REAL holes over an emissive
//                plenum (holes are geometry when a pixel is smaller than ~4 mm, an
//                anti-aliased emission mask otherwise), two stepped bulkhead rings with
//                LED cove pockets (z 3.30 and 3.00)
//   furniture    sage tub armchairs on 4-star bases, walnut side tables, roller suitcases
//   people       anonymous low-detail mannequins (seated / standing), random clothing
//   bar          oak canopy, black slatted column, quartz counter, backlit shelving,
//                glowing hoop pendants, exit sign
//   back         back wall with black door frames + backlit panels, planter hedge row,
//                three crystal chandeliers, a white partition with a TV (seen through the return)
// Reusable functions:  backdrop_tubChair(q,mat)  backdrop_person(q,seated,scale,mat)
//   backdrop_chandelier(q,r,mat)  backdrop_hexTumble(xy,size)  backdrop_perfCeiling(p,...)
// ============================================================================

#define BD_FLOOR      800   // grey porcelain 0.6 x 1.2
#define BD_HEX        801   // tumbling-block hex marble
#define BD_CARPET     802   // dark green round carpet
#define BD_PERF       803   // perforated ceiling panel (emission mask when holes are sub-pixel)
#define BD_PLENUM     804   // backlit plenum above the perforations
#define BD_COVE       805   // LED cove strip
#define BD_DRYWALL    806   // bulkheads, walls
#define BD_BLACK      807   // black metal: door frames, chair bases, column slats
#define BD_OAK        808   // bar canopy / bar front
#define BD_WALNUT     809   // side tables
#define BD_SAGE       810   // chair fabric
#define BD_BACKLIT    811   // backlit door panels / bar shelving
#define BD_EXIT       812   // exit sign
#define BD_CRYSTAL    813   // chandelier crystals
#define BD_HEDGE      814   // planter foliage
#define BD_PLANTER    815   // planter box
#define BD_TV         816   // TV screen
#define BD_QUARTZ     817   // bar counter top
#define BD_SKIN       818
#define BD_CLOTH_UP   819
#define BD_CLOTH_LO   820
#define BD_HAIR       821
#define BD_BAG        822   // suitcases / backpacks
#define BD_HOOP       823   // glowing hoop pendants
#define BD_CEIL_LOW   824   // lower ceiling (plain drywall, slightly darker)

// ---------------- layout constants ----------------
const float BD_FIELD_Z = 3.75;          // perforated field (underside)
const float BD_RING1_Z = 3.30;          // first bulkhead underside
const float BD_RING2_Z = 3.00;          // outer ceiling underside
const vec2  BD_OVAL_C  = vec2(1.0, -2.6);
const vec2  BD_OVAL1   = vec2(8.0, 6.6); // semi-axes, field edge (far edge y -9.2)
const vec2  BD_OVAL2   = vec2(13.5, 14.4); // second ring (far edge y -17)
const float BD_BACK_Y  = -24.0;          // back wall
const float BD_XMIN    = -14.0, BD_XMAX = 16.0;
const float BD_HOLE_EMIT = 22.0;         // plenum radiance seen through a hole
// people / chair grid
const vec2  BD_GRID_O  = vec2(-9.8, -20.0);
const float BD_GRID_S  = 1.45;
const ivec2 BD_GRID_N  = ivec2(15, 12);  // x cells, y cells  -> x up to 11.95, y up to -2.6

// ---------------- helpers ----------------
// signed distance to the region the backdrop may occupy (negative inside)
float backdrop_region(vec3 p){
  float a = min(p.y, (p.y - p.x + 1.97)*0.70710678);
  return max(a, p.y - 1.0);
}
// approximate ellipse distance (Lipschitz <= 1, a lower bound outside)
float backdrop_oval(vec2 q, vec2 ab){ return (length(q/ab)-1.0)*min(ab.x,ab.y); }

// hex cell (pointy-top, flat-to-flat = 1): returns local xy (xy) and cell id (zw)
vec4 backdrop_hexCell(vec2 p){
  const vec2 s = vec2(1.0, 1.7320508);
  vec4 hc = floor(vec4(p, p - vec2(0.5, 0.8660254))/s.xyxy) + 0.5;
  vec4 h = vec4(p - hc.xy*s, p - (hc.zw + 0.5)*s);
  return dot(h.xy,h.xy) < dot(h.zw,h.zw) ? vec4(h.xy, hc.xy) : vec4(h.zw, hc.zw + 0.5);
}
// tumbling-block pattern: x = face (0 top,1 left,2 right), y = distance to the nearest grout line (hex units), z = cell hash
vec3 backdrop_hexTumble(vec2 xy, float size){
  vec4 h = backdrop_hexCell(xy/size);
  vec2 q = h.xy;
  float edge = 0.5 - max(dot(abs(q), vec2(0.5, 0.8660254)), abs(q.x));   // distance to hex border
  float a = atan(q.y, q.x);                                              // face split at 30, 150, 270 deg
  float deg = mod(degrees(a) + 360.0, 360.0);
  float face = (deg >= 30.0 && deg < 150.0) ? 0.0 : ((deg >= 150.0 && deg < 270.0) ? 1.0 : 2.0);
  // distance to the three inner rays (center -> vertex at 30, 150, 270 deg)
  float r1 = sdSeg2(q, vec2(0), 0.57735*vec2(0.8660254, 0.5));
  float r2 = sdSeg2(q, vec2(0), 0.57735*vec2(-0.8660254, 0.5));
  float r3 = sdSeg2(q, vec2(0), 0.57735*vec2(0.0, -1.0));
  float g = min(edge, min(r1, min(r2, r3)));
  return vec3(face, g, ihash2(ivec2(floor(h.zw*2.0)) + ivec2(int(face)*7, 3)));
}

// ---------------- perforated starry ceiling ----------------
const float BD_PERF_CELL = 0.07;
// clustered "star field" density of holes (two value-noise octaves; cheap on purpose: it runs inside map())
float backdrop_holeDensity(vec2 xy){
  float n = 0.65*vnoise2(xy*0.45 + 3.0) + 0.35*vnoise2(xy*1.3 + 7.0);
  return smoothstep(0.30, 0.72, n)*0.75 + 0.12;
}
// hole in the cell containing xy: returns (distance to hole edge in xy (neg inside), radius)
vec2 backdrop_hole(vec2 xy){
  vec2 c = floor(xy/BD_PERF_CELL); ivec2 ic = ivec2(c);
  float dens = backdrop_holeDensity(xy);
  float h = ihash2(ic);
  if(h > dens) return vec2(1e3, 0.0);
  vec2 o = hash22(c + 5.3);
  float r = mix(0.007, 0.021, pow(ihash2(ic + ivec2(17, 41)), 2.0));
  vec2 ctr = (c + 0.5 + (o - 0.5)*(1.0 - 2.0*(r + 0.004)/BD_PERF_CELL))*BD_PERF_CELL;
  return vec2(length(xy - ctr) - r, r);
}
// average open fraction around xy (for sub-pixel holes)
float backdrop_holeCoverage(vec2 xy){
  float dens = backdrop_holeDensity(xy);
  float meanA = PI*0.000165;        // E[pi r^2] for r = mix(7, 21 mm, u^2)
  return dens*meanA/(BD_PERF_CELL*BD_PERF_CELL);
}
// perforated slab between z0 and z0+th; holes are real geometry when gFoot is small
float backdrop_perfCeiling(vec3 p, float z0, float th){
  float d = abs(p.z - (z0 + th*0.5)) - th*0.5;
  if(gFoot < 0.004 && d < 0.03){
    vec2 hd = backdrop_hole(p.xy);
    // own-cell hole only: removing more material only increases the true distance, so this stays a bound
    d = max(d, -hd.x);
  }
  return d;
}

// ---------------- reusable pieces ----------------
// tub armchair, local frame: origin on the floor under the seat centre, front = +y
float backdrop_tubChair(vec3 q, out float mat){
  mat = float(BD_SAGE);
  if(sdBox(q - vec3(0, 0, 0.42), vec3(0.45, 0.45, 0.44)) > 0.05) { return sdBox(q - vec3(0, 0, 0.42), vec3(0.45, 0.45, 0.44)); }
  // shell: rounded cylinder minus inner cavity, front cut by a tilted plane
  vec3 s = q - vec3(0, -0.03, 0.60);
  float outer = sdRoundCylZ(s, 0.40, 0.20, 0.06);
  float inner = sdRoundCylZ(s - vec3(0, 0.07, 0.10), 0.31, 0.24, 0.05);
  float shell = smax(outer, -inner, 0.03);
  float cut = dot(q - vec3(0, 0.06, 0.66), normalize(vec3(0, 0.75, 0.66)));
  shell = smax(shell, cut, 0.04);
  // seat cushion
  float seat = sdRoundBox(q - vec3(0, 0.05, 0.46), vec3(0.29, 0.28, 0.055), 0.05);
  float up = smin(shell, seat, 0.02);
  // base: column + 4 spokes
  float base = sdCylZ(q - vec3(0, 0, 0.24), 0.028, 0.15);
  vec2 a = abs(rot2(PI*0.25)*q.xy);
  vec2 sp = a.x > a.y ? vec2(a.x, a.y) : vec2(a.y, a.x);
  base = min(base, sdCapsule(vec3(sp, q.z), vec3(0.0, 0.0, 0.10), vec3(0.30, 0.0, 0.025), 0.017));
  if(base < up){ mat = float(BD_BLACK); return base; }
  return up;
}

// anonymous mannequin, local frame: origin on the floor, faces +y.  One parametric body (mirrored in x)
// so the shader stays small: pose 0 = standing, 1 = seated (hips at 0.56 on a seat).  hs: hair/backpack hash.
float backdrop_person(vec3 q, float pose, float sc, float hs, out float mat){
  q /= sc;
  vec3 m = vec3(abs(q.x), q.yz);
  float s = pose;
  float thigh = sdCapsule(m, mix(vec3(0.10, 0.0, 0.90), vec3(0.10, -0.05, 0.56), s), mix(vec3(0.10, 0.0, 0.48), vec3(0.11, 0.33, 0.56), s), mix(0.072, 0.075, s));
  float shin  = sdCapsule(m, mix(vec3(0.10, 0.0, 0.48), vec3(0.11, 0.35, 0.53), s), mix(vec3(0.10, 0.02, 0.07), vec3(0.12, 0.40, 0.06), s), 0.055);
  float lo = min(thigh, shin);
  vec3 tA = mix(vec3(0, 0.0, 1.00), vec3(0, -0.10, 0.62), s), tB = mix(vec3(0, 0.0, 1.33), vec3(0, -0.13, 0.95), s);
  float torso = sdCapsule(q, tA, tB, 0.155);
  float arm = sdCapsule(m, mix(vec3(0.21, 0.0, 1.38), vec3(0.19, -0.10, 0.93), s), mix(vec3(0.24, 0.04, 0.84), vec3(0.20, 0.18, 0.66), s), 0.045);
  float up = smin(torso, arm, 0.03);
  vec3 hc = mix(vec3(0, 0.0, 1.62), vec3(0, -0.10, 1.13), s);
  float head = sdSphere(q - hc, 0.097);
  float neck = sdCapsule(q, tB + vec3(0, 0, 0.04), hc - vec3(0, 0, 0.07), 0.047);
  float d = up; mat = float(BD_CLOTH_UP);
  if(lo < d){ d = lo; mat = float(BD_CLOTH_LO); }
  float sk = min(head, neck);
  if(sk < d){ d = sk; mat = float(BD_SKIN); }
  float hair = sdSphere(q - hc - vec3(0, -0.025, 0.025), 0.095);
  if(hs > 0.25 && q.z > hc.z - 0.01 && hair < d + 0.004){ d = min(d, hair); mat = float(BD_HAIR); }
  if(hs > 0.72 && s < 0.5){ // backpack
    float bp = sdRoundBox(q - vec3(0, -0.17, 1.18), vec3(0.14, 0.07, 0.2), 0.05);
    if(bp < d){ d = bp; mat = float(BD_BAG); }
  }
  return d*sc;
}

// roller suitcase, origin on floor
float backdrop_suitcase(vec3 q, out float mat){
  mat = float(BD_BAG);
  float b = sdRoundBox(q - vec3(0, 0, 0.36), vec3(0.20, 0.12, 0.30), 0.03);
  float h = sdBox(q - vec3(0, -0.05, 0.78), vec3(0.11, 0.008, 0.12));
  h = max(h, -sdBox(q - vec3(0, -0.05, 0.76), vec3(0.09, 0.02, 0.12)));
  if(h < b){ mat = float(BD_BLACK); return h; }
  return b;
}

// crystal chandelier: cluster of small crystal balls in a sphere of radius r around an emissive core
float backdrop_chandelier(vec3 q, float r, out float mat){
  mat = float(BD_CRYSTAL);
  float bound = sdSphere(q, r);
  float rod = sdCapsule(q, vec3(0, 0, 0), vec3(0, 0, 2.0), 0.008);
  if(bound > 0.05){ if(rod < bound){ mat = float(BD_BLACK); } return min(bound, rod); }
  const float cs = 0.085;
  vec3 c = floor(q/cs); vec3 l = q - (c + 0.5)*cs;
  vec3 jo = (hash33(c) - 0.5)*0.025;
  float ball = length(l - jo) - 0.024;
  vec3 bnd = cs*0.5 - abs(l);
  ball = min(ball, min(bnd.x, min(bnd.y, bnd.z)) + 0.0);
  float d = max(ball, bound);
  float core = sdSphere(q, r*0.35);
  d = min(d, core);
  if(rod < d){ mat = float(BD_BLACK); return rod; }
  return d;
}

// ---------------- groups ----------------
void backdrop_ceiling(vec3 p, inout vec2 res){
  if(p.z < 2.95){ addObj(res, 2.98 - p.z, float(BD_DRYWALL)); return; }  // lower bound only (never the closest when it matters)
  vec2 q = p.xy - BD_OVAL_C;
  float e1 = backdrop_oval(q, BD_OVAL1);
  float e2 = backdrop_oval(q, BD_OVAL2);
  // perforated field inside oval 1 + plenum above
  float slab = max(backdrop_perfCeiling(p, BD_FIELD_Z, 0.018), e1);
  addObj(res, slab, float(BD_PERF));
  addObj(res, 3.92 - p.z < 0.0 ? 3.92 - p.z : 3.92 - p.z, float(BD_PLENUM));
  // bulkhead 1 (outside oval 1, underside 3.30) with a cove pocket at its inner lip
  float b1 = max(BD_RING1_Z - p.z, -e1);
  float pocket1 = max(max(-e1, e1 - 0.30), max(3.42 - p.z, p.z - 3.80));
  b1 = max(b1, -pocket1);
  addObj(res, b1, float(BD_DRYWALL));
  addObj(res, length(vec2(e1 - 0.22, p.z - 3.45)) - 0.018, float(BD_COVE));
  // bulkhead 2 (outside oval 2, underside 3.00) with its pocket
  float b2 = max(BD_RING2_Z - p.z, -e2);
  float pocket2 = max(max(-e2, e2 - 0.28), max(3.10 - p.z, p.z - 3.35));
  b2 = max(b2, -pocket2);
  addObj(res, b2, float(BD_CEIL_LOW));
  addObj(res, length(vec2(e2 - 0.20, p.z - 3.13)) - 0.016, float(BD_COVE));
}

void backdrop_peopleGrid(vec3 p, inout vec2 res){
  vec2 lo = BD_GRID_O, hi = BD_GRID_O + vec2(BD_GRID_N)*BD_GRID_S;
  vec3 bc = vec3((lo + hi)*0.5, 0.95), bh = vec3((hi - lo)*0.5, 0.95);
  float bb = sdBox(p - bc, bh);
  if(bb > res.x) return;
  if(bb > 0.02){ addObj(res, bb + 0.01, float(BD_DRYWALL)); return; } // still outside: cheap bound
  vec2 g = (p.xy - BD_GRID_O)/BD_GRID_S;
  ivec2 ci = clamp(ivec2(floor(g)), ivec2(0), BD_GRID_N - 1);
  vec2 cc = BD_GRID_O + (vec2(ci) + 0.5)*BD_GRID_S;
  vec2 lq = p.xy - cc;
  // distance to the cell border (content keeps a 0.08 m margin)
  vec2 bd = BD_GRID_S*0.5 - abs(lq);
  float cellB = min(bd.x, bd.y) + 0.08;
  float h0 = ihash2(ci + ivec2(11, 3)), h1 = ihash2(ci + ivec2(5, 29)), h2 = ihash2(ci + ivec2(71, 13)), h3 = ihash2(ci + ivec2(2, 97));
  bool barZone = cc.x > 5.5 && cc.y < -10.5 && cc.y > -16.5;
  bool hedgeZone = abs(cc.y + 13.0) < 1.0 && abs(cc.x - 1.0) < 5.0;
  if(hedgeZone){ addObj(res, cellB, float(BD_DRYWALL)); return; }
  float best = 1e9, mid = 0.0, m;
  bool chair = !barZone && h0 < 0.82;
  bool person = chair ? h2 < 0.78 : h0 < 0.97;
  float yaw = chair ? floor(h1*8.0)*PI*0.25 + (h2 - 0.5)*0.5 : h1*TAU;
  vec2 off = (hash22(vec2(ci) + (chair ? 0.37 : 0.91)) - 0.5)*(chair ? 0.38 : 0.5);
  vec3 q = vec3(rot2(yaw)*(lq - off), p.z);           // world-scale local frame
  const float CS = 1.12;                              // lounge chairs are big (~0.9 m wide)
  if(chair){ float d = backdrop_tubChair(q/CS, m)*CS; if(d < best){ best = d; mid = m; } }
  if(person){
    float d = backdrop_person(chair ? q - vec3(0, 0.02, 0.03)*CS : q, chair ? 1.0 : 0.0, (0.93 + 0.14*h3)*(chair ? CS*0.92 : 1.0), h1*0.8 + h3*0.2, m);
    if(d < best){ best = d; mid = m; }
  }
  if(chair && h3 > 0.62){ // walnut side table or a suitcase beside the chair
    vec3 tq = q - vec3(0.65, 0.05, 0.0);
    if(h1 > 0.5){
      float t = min(sdCylZ(tq - vec3(0, 0, 0.52), 0.24, 0.015), sdCylZ(tq - vec3(0, 0, 0.26), 0.03, 0.25));
      t = min(t, sdCylZ(tq - vec3(0, 0, 0.012), 0.17, 0.012));
      if(t < best){ best = t; mid = float(BD_WALNUT); }
    } else {
      float d = backdrop_suitcase(tq, m); if(d < best){ best = d; mid = m; }
    }
  }
  addObj(res, min(best, cellB), best < cellB ? mid : float(BD_DRYWALL));
}

void backdrop_bar(vec3 p, inout vec2 res){
  if(sdBox(p - vec3(8.5, -13.0, 1.5), vec3(3.0, 2.3, 1.6)) > res.x) return;
  // oak canopy
  addObj(res, sdRoundBox(p - vec3(8.5, -13.0, 2.54), vec3(2.7, 2.0, 0.14), 0.01), float(BD_OAK));
  // black slatted column (grooves every 4 cm on both faces)
  { vec3 c = p - vec3(6.8, -11.6, 1.2);
    float col = sdBox(c, vec3(0.26, 0.26, 1.2));
    if(col < 0.06){ float sx = mod(c.x + 0.02, 0.04) - 0.02, sy = mod(c.y + 0.02, 0.04) - 0.02;
      col = max(col, -max(sdBox(vec3(sx, c.y, c.z), vec3(0.006, 0.4, 1.15)), -(abs(c.y) - 0.24)));
      col = max(col, -max(sdBox(vec3(c.x, sy, c.z), vec3(0.4, 0.006, 1.15)), -(abs(c.x) - 0.24))); }
    addObj(res, col, float(BD_BLACK)); }
  // counter: oak front, quartz top
  addObj(res, sdBox(p - vec3(8.6, -14.0, 0.52), vec3(2.2, 0.32, 0.52)), float(BD_OAK));
  addObj(res, sdRoundBox(p - vec3(8.6, -14.0, 1.06), vec3(2.25, 0.36, 0.02), 0.006), float(BD_QUARTZ));
  // backlit shelving behind the counter
  addObj(res, sdBox(p - vec3(8.6, -14.8, 1.45), vec3(2.3, 0.06, 0.7)), float(BD_BACKLIT));
  { vec3 s = p - vec3(8.6, -14.65, 1.05); s.z = mod(s.z + 0.2, 0.4) - 0.2;
    addObj(res, max(sdBox(s, vec3(2.3, 0.12, 0.012)), abs(p.z - 1.45) - 0.75), float(BD_BLACK)); }
  // hoop pendants under the canopy (3, by limited repetition)
  { float k; float hx = opRepLim(p.x - 7.4, 0.9, 0.0, 2.0, k);
    vec3 h = vec3(hx, p.y + 12.6, p.z - 1.95); h.yz = rot2(1.2)*h.yz;
    addObj(res, sdTorusZ(h, 0.22, 0.012), float(BD_HOOP));
    addObj(res, sdCapsule(vec3(hx, p.y + 12.6, p.z), vec3(0, 0, 2.15), vec3(0, 0, 2.42), 0.004), float(BD_BLACK)); }
  // exit sign hanging from the first bulkhead
  addObj(res, sdBox(p - vec3(7.0, -10.95, 2.92), vec3(0.16, 0.02, 0.08)), float(BD_EXIT));
}

void backdrop_back(vec3 p, inout vec2 res){
  // back wall + side walls
  addObj(res, p.y - BD_BACK_Y, float(BD_DRYWALL));
  addObj(res, p.x - BD_XMIN, float(BD_DRYWALL));
  addObj(res, BD_XMAX - p.x, float(BD_DRYWALL));
  // black door frames with backlit panels on the back wall
  if(p.y < BD_BACK_Y + 0.3){
    float k; float fx = opRepLim(p.x + 1.2, 0.62, 0.0, 5.0, k);
    vec3 q = vec3(fx, p.y - BD_BACK_Y, p.z - 1.225);
    float fr = sdBox(q, vec3(0.26, 0.06, 1.225));
    fr = max(fr, -sdBox(q - vec3(0, 0.05, -0.05), vec3(0.21, 0.06, 1.125)));
    addObj(res, fr, float(BD_BLACK));
    addObj(res, sdBox(q - vec3(0, 0.0, -0.05), vec3(0.21, 0.02, 1.125)), float(BD_BACKLIT));
  }
  // planter hedge row in front of the back wall
  { vec3 q = p - vec3(1.0, -13.0, 0.0);
    if(sdBox(q - vec3(0, 0, 0.75), vec3(3.9, 0.4, 0.8)) < res.x){
      addObj(res, sdBox(q - vec3(0, 0, 0.42), vec3(3.7, 0.26, 0.42)), float(BD_PLANTER));
      float hed = sdRoundBox(q - vec3(0, 0, 1.08), vec3(3.65, 0.24, 0.25), 0.17);
      if(hed < 0.15) hed += 0.08*(vnoise(p*6.0) - 0.5) - 0.02;
      addObj(res, hed*0.6, float(BD_HEDGE));
    }
  }
  // chandeliers hanging from the outer ceiling
  { vec3 c = p.x < -5.5 ? vec3(-8.5, -21.0, 2.1) : (p.x < 0.0 ? vec3(-4.0, -20.0, 2.1) : vec3(4.0, -20.0, 2.1));
    vec3 q = p - c;
    if(sdBox(q - vec3(0, 0, 0.3), vec3(0.4, 0.4, 0.75)) < res.x){
      float m; float d = backdrop_chandelier(q, 0.32, m); addObj(res, d, m);
    } else addObj(res, max(sdBox(q - vec3(0, 0, 0.3), vec3(0.4, 0.4, 0.75)), 0.0) + 0.0*abs(p.x - 0.8), float(BD_DRYWALL));
  }
  // white partition with a TV, seen through the 45 deg return
  { vec3 q = p - vec3(5.0, -2.35, 1.6);
    if(sdBox(q, vec3(1.9, 0.25, 1.75)) < res.x){
      addObj(res, sdBox(q, vec3(1.8, 0.12, 1.7)), float(BD_DRYWALL));
      vec3 t = p - vec3(3.75, -2.21, 1.45);
      addObj(res, sdBox(t, vec3(0.42, 0.025, 0.25)), float(BD_BLACK));
      addObj(res, sdBox(t - vec3(0, 0.024, 0), vec3(0.40, 0.004, 0.23)), float(BD_TV));
    }
  }
}

void backdrop_floor(vec3 p, inout vec2 res){
  if(p.z > res.x) return;
  addObj(res, p.z, float(BD_FLOOR));       // tiles / hex share the slab; zone picked in the material
  // round carpet, 1 cm
  vec2 cq = p.xy - vec2(0.6, -5.7);
  float carpet = opExtrude(length(cq) - 3.5, p.z - 0.004, 0.006);
  addObj(res, carpet, float(BD_CARPET));
}

// ---------------- entry points ----------------
void map_backdrop(vec3 p, inout vec2 res){
#ifdef SDF_NO_ROOM
  return;                                // library use: functions only, no SFO lounge (S18)
#endif
  float reg = backdrop_region(p);
  if(reg > res.x) return;                   // inside the work room: one plane test and out
  vec2 r = vec2(1e9, 0.0);
  backdrop_floor(p, r);
  backdrop_ceiling(p, r);
  backdrop_back(p, r);
  backdrop_bar(p, r);
  backdrop_peopleGrid(p, r);
  r.x = max(r.x, reg);                      // clip everything to the region
  addObj(res, r.x, r.y);
}

bool backdrop_hexZone(vec2 xy){
    // wedge in front of the door: threshold y = 0 up to x = 1.0, diagonal edge (1.0, 0) -> (-0.25, -0.83) (IMG_4963, S13 camera)
  return xy.y < 0.0 && xy.y > -1.4 && xy.x > -0.9 && xy.y > -0.66*(1.0 - xy.x);
}

vec3 backdrop_clothColor(float h){
  vec3 c[8] = vec3[8](srgbHex(0x1b1c20), srgbHex(0x23262d), srgbHex(0x3a3f4a), srgbHex(0x5b4a3c),
                      srgbHex(0x7a2f2a), srgbHex(0xc9c2b4), srgbHex(0x2f4256), srgbHex(0xb8563a));
  return c[int(h*7.999)];
}

bool mat_backdrop(int id, vec3 p, inout Mat m){
  if(id < 800 || id > 899) return false;
  if(id == BD_FLOOR){
    if(backdrop_hexZone(p.xy)){
      float sz = 0.17;
      vec3 t = backdrop_hexTumble(p.xy, sz);
      vec3 shade = t.x < 0.5 ? srgbHex(0xf1f0ec) : (t.x < 1.5 ? srgbHex(0xbdbdba) : srgbHex(0x8d8e8c));
      float vein = smoothstep(0.62, 0.7, fbm(p*vec3(9.0, 9.0, 1.0) + t.z*10.0, 4));
      shade = mix(shade, shade*0.78, vein*0.6);
      float gw = 0.012;                                      // grout width in hex units
      float fw = max(gFoot/sz, 1e-4);
      float grout = 1.0 - smoothstep(gw - fw, gw + fw, t.y);
      m.albedo = mix(shade, srgbHex(0x8a8984), grout);
      m.rough = mix(0.14, 0.6, grout); m.spec = 0.045;
      return true;
    }
    // grey porcelain, 1.2 (x) x 0.6 (y), staggered by half a tile
    vec2 u = p.xy/vec2(1.2, 0.6); float row = floor(u.y); u.x += 0.5*mod(row, 2.0);
    vec2 cid = floor(u); vec2 f = fract(u);
    float th = ihash2(ivec2(cid) + ivec2(9, 4));
    float dist = min(min(f.x, 1.0 - f.x)*1.2, min(f.y, 1.0 - f.y)*0.6);
    float fw = max(gFoot, 1e-4);
    float grout = 1.0 - smoothstep(0.0015 - fw, 0.0015 + fw, dist);
    float mott = fbm(vec3(p.xy*3.0 + th*20.0, th), 4);
    float vein = smoothstep(0.55, 0.62, fbm(vec3(p.xy*vec2(5.0, 1.4) + th*7.0, 1.0), 4));
    vec3 base = mix(srgbHex(0x7d7f80), srgbHex(0xa2a4a3), mott);
    base = mix(base, srgbHex(0xc8c8c4), vein*0.45)*(0.92 + 0.16*th);
    m.albedo = mix(base, srgbHex(0x55575a), grout);
    m.rough = mix(0.10 + 0.05*th, 0.7, grout); m.spec = 0.045;
    return true;
  }
  if(id == BD_HEX){ m.albedo = srgbHex(0xe6e5e0); m.rough = 0.15; return true; }
  if(id == BD_CARPET){
    float n = fbm(p*vec3(14.0, 14.0, 1.0), 4);
    m.albedo = mix(srgbHex(0x21362b), srgbHex(0x37503f), n)*(0.9 + 0.2*vnoise(p*160.0));
    m.rough = 0.95; m.spec = 0.02; return true;
  }
  if(id == BD_PERF){
    // panel seams on a 1.2 x 0.6 grid + emission through sub-pixel holes
    vec2 u = p.xy/vec2(1.2, 0.6); vec2 f = fract(u);
    float dist = min(min(f.x, 1.0 - f.x)*1.2, min(f.y, 1.0 - f.y)*0.6);
    float fw = max(gFoot, 1e-4);
    float seam = 1.0 - smoothstep(0.002 - fw, 0.002 + fw, dist);
    m.albedo = mix(srgbHex(0xbdbcb7), srgbHex(0x5a5a58), seam*0.7); m.rough = 0.7; m.spec = 0.03;
    if(gFoot >= 0.004){
      // anti-aliased hole mask in the own cell blended to the average open fraction as the footprint grows
      vec2 hd = backdrop_hole(p.xy);
      float w = max(gFoot*0.7, 1e-4);
      float dot1 = 1.0 - smoothstep(-w, w, hd.x);
      float k = smoothstep(0.025, 0.09, gFoot);       // average only once a pixel covers ~a cell
      #ifdef BACKDROP_FILL_LIGHTS
      float open = dot1*(1.0 - k);   // the scene's fill rect lights carry the averaged glow (no double count)
      #else
      float open = mix(dot1, backdrop_holeCoverage(p.xy), k);
      #endif
      m.emit = vec3(1.0, 0.93, 0.82)*BD_HOLE_EMIT*open;
      m.albedo *= 1.0 - open;
    }
    return true;
  }
  if(id == BD_PLENUM){ m.albedo = vec3(1.0); m.emit = vec3(1.0, 0.93, 0.82)*BD_HOLE_EMIT; m.rough = 1.0; m.spec = 0.0; return true; }
  if(id == BD_COVE){ m.albedo = vec3(1.0); m.emit = vec3(1.0, 0.82, 0.6)*45.0; return true; }
  if(id == BD_DRYWALL){ m.albedo = srgbHex(0xe4e2dc); m.rough = 0.85; return true; }
  if(id == BD_CEIL_LOW){ m.albedo = srgbHex(0xd8d6d0); m.rough = 0.85; return true; }
  if(id == BD_BLACK){ m.albedo = srgbHex(0x141414); m.rough = 0.4; m.spec = 0.05; return true; }
  if(id == BD_OAK){ // rift-cut veneer: fine streaks along x, panel-to-panel tone shifts
    float pan = ihash2(ivec2(floor(p.x/0.6), 5));
    float g = vnoise(vec3(p.x*3.0, p.y*90.0, p.z*90.0))*0.6 + vnoise(vec3(p.x*0.8, p.y*14.0, p.z*14.0))*0.4;
    m.albedo = mix(srgbHex(0x8f5e34), srgbHex(0xb47d4a), g)*(0.9 + 0.2*pan); m.rough = 0.45; return true; }
  if(id == BD_WALNUT){ m.albedo = mix(srgbHex(0x4a3020), srgbHex(0x6e4a34), woodGrain(p, vec3(1, 0, 0), 7.0)); m.rough = 0.35; return true; }
  if(id == BD_SAGE){
    float n = vnoise(p*220.0)*0.5 + fbm(p*12.0, 2)*0.5;
    m.albedo = srgbHex(0x9a9c78)*(0.88 + 0.2*n); m.rough = 0.9; m.spec = 0.025; return true;
  }
  if(id == BD_BACKLIT){ m.albedo = vec3(0.9); m.emit = vec3(1.0, 0.9, 0.78)*1.6; m.rough = 0.4; return true; }
  if(id == BD_EXIT){ m.albedo = vec3(0.2, 0.9, 0.3); m.emit = vec3(0.15, 1.0, 0.3)*14.0; return true; }
  if(id == BD_CRYSTAL){
    m.albedo = vec3(0.95); m.rough = 0.05; m.spec = 0.08;
    float s = hash31(floor(p*90.0));
    m.emit = vec3(1.0, 0.86, 0.66)*(1.2 + 14.0*step(0.94, s)); return true;
  }
  if(id == BD_HEDGE){
    float n = fbm(p*25.0, 3);
    m.albedo = mix(srgbHex(0x1f3a18), srgbHex(0x4c6e2a), n); m.rough = 0.6; m.spec = 0.03; return true;
  }
  if(id == BD_PLANTER){ m.albedo = srgbHex(0x2a2a28); m.rough = 0.6; return true; }
  if(id == BD_TV){
    vec2 c = floor(vec2(p.x*9.0, p.z*7.0));
    vec3 col = mix(srgbHex(0x2a6fb0), srgbHex(0xd9c27a), ihash2(ivec2(c)));
    m.albedo = vec3(0.02); m.rough = 0.08; m.spec = 0.05; m.emit = col*2.2; return true;
  }
  if(id == BD_QUARTZ){ m.albedo = srgbHex(0xf0efeb); m.rough = 0.12; m.spec = 0.05; return true; }
  if(id == BD_HOOP){ m.albedo = vec3(1.0); m.emit = vec3(1.0, 0.85, 0.65)*18.0; return true; }
  // people: colours from the cell they stand in (same grid as the map)
  ivec2 ci = clamp(ivec2(floor((p.xy - BD_GRID_O)/BD_GRID_S)), ivec2(0), BD_GRID_N - 1);
  float hp = ihash2(ci + ivec2(43, 7)), hq = ihash2(ci + ivec2(3, 61));
  if(p.z > 1.0 && p.y < -10.5 && p.x > 5.5) hp = fract(hp + floor(p.x*2.0)*0.37); // bar pairs differ
  if(id == BD_SKIN){
    vec3 tones[5] = vec3[5](srgbHex(0xe7c3a3), srgbHex(0xc99a74), srgbHex(0xa8724c), srgbHex(0x7a4e33), srgbHex(0x5a3a28));
    m.albedo = tones[int(hq*4.999)]; m.rough = 0.55; m.spec = 0.03; return true;
  }
  if(id == BD_CLOTH_UP){ m.albedo = backdrop_clothColor(hp)*(0.9 + 0.15*vnoise(p*80.0)); m.rough = 0.85; m.spec = 0.025; return true; }
  if(id == BD_CLOTH_LO){ m.albedo = backdrop_clothColor(fract(hp*3.7 + 0.2) < 0.6 ? 0.0 : fract(hp*5.1))*0.85; m.rough = 0.8; m.spec = 0.025; return true; }
  if(id == BD_HAIR){ m.albedo = mix(srgbHex(0x0e0b09), srgbHex(0x4a3524), hq*hq); m.rough = 0.5; m.spec = 0.04; return true; }
  if(id == BD_BAG){ m.albedo = mix(srgbHex(0x1a1a1c), srgbHex(0xbfb6a4), step(0.6, hp)); m.rough = 0.35; m.spec = 0.05; return true; }
  return false;
}
