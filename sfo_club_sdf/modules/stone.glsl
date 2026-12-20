// ============================================================================
// S3 STONE: the carved limestone walls, as true SDF relief.     ids 200..299
//   Desk wall  : face y = 6.64 (room side y < 6.64), x -0.1 .. 6.25
//   Lattice wall: face x = -0.1 (room side x > -0.1), y 0 .. 6.64
//   Both from the top of a black base (z = STONE_BASE_H) up behind the soffit.
// Tiles: 11.5 x 4.8 cm landscape strips in straight vertical columns, each
// column shifted up by a random fraction of a tile (photos 4966/4967). Each tile
// carries one carved cut (arc scoop or flat facet) that folds down from a crisp
// crease and runs out over the tile edge; 35 % get a second cut from the
// opposite side. Joints are real grooves with chipped, eased arrises.
//
// Reusable entry point (wall-local frame):
//   float stone_wall(vec3 q, float seed, out vec4 info)
//     q.x = along the wall (m), q.y = up (m), q.z = height above the face plane
//     (room side > 0, the face plane is z = 0, carvings go below it).
//     returns a distance bound (never overestimates); info = (carve depth m,
//     tile hash, groove 0..1, tile tone).
// The room placement lives in map_stone; mat_stone() shades ids 200..202.
// @replaces RB_NO_DESK_WALL RB_NO_LATTICE_WALL
// ============================================================================
#define STONE_FACE   200
#define STONE_GROUT  201
#define STONE_BASE   202

const float STONE_TW = 0.115;     // tile width  (along the wall)
const float STONE_TH = 0.048;     // tile height
const float STONE_JW = 0.0009;    // joint half-width
const float STONE_JD = 0.0035;    // joint depth below the face
const float STONE_MAXD = 0.0058;  // deepest carving
const float STONE_BASE_H = 0.10;  // black base height
const float STONE_BASE_OUT = 0.006; // base stands proud of the stone face by this much
const float STONE_TOP = 3.12;     // up to the ceiling field, hidden by the soffit
const float STONE_DESK_Y = 6.64;
const float STONE_LAT_X = -0.1;

// --- cell lookup: column offset, tile-local coords, cell distance to its edge
struct StoneCell { vec2 q; ivec2 id; float h; float dEdge; float dJoint; };
StoneCell stone_cell(vec2 uv, float seed){
  StoneCell c;
  float ci = floor(uv.x/STONE_TW);
  float off = ihash2(ivec2(int(ci), int(seed*977.0)+11))*STONE_TH;
  float ri = floor((uv.y-off)/STONE_TH);
  c.id = ivec2(int(ci), int(ri));
  c.q = vec2(uv.x-(ci+0.5)*STONE_TW, uv.y-off-(ri+0.5)*STONE_TH);
  c.h = ihash2(c.id*ivec2(1,1)+ivec2(int(seed*131.0), 7));
  vec2 e = vec2(0.5*STONE_TW, 0.5*STONE_TH)-abs(c.q);
  c.dEdge = min(e.x, e.y);          // distance to own cell boundary (where a neighbour starts)
  c.dJoint = c.dEdge;               // distance to the joint centre line (same thing)
  return c;
}

float stone_lodN(){ return smoothstep(0.004, 0.010, gFoot); }
float stone_jointDist(vec2 uv, float seed){ StoneCell c = stone_cell(uv, seed); return c.dJoint; }

// --- one carved cut. s>0 on the carved side; returns depth (>=0)
float stone_cutDepth(float s, float slope, float scoop){
  if(s<=0.0) return 0.0;
  // facet: linear; scoop: a concave curve that starts steeper and flattens (runs out)
  float lin = slope*s;
  float sc  = slope*1.6*s/(1.0+s*28.0);
  float d = mix(lin, sc*1.7, scoop);
  return STONE_MAXD*(1.0-exp(-d/STONE_MAXD));   // soft clamp at the max depth
}
float stone_cutS(vec2 q, vec4 r, vec4 r2, out float scoop, out float slope){
  // r: random numbers for this cut
  float arc = step(r.x, 0.7);                    // 70 % arcs
  float ang;
  if(r.y < 0.72) ang = (r.z-0.5)*2.2 + (r2.x<0.5?0.0:PI);      // crease runs roughly up/down (normal ~ +-x)
  else           ang = PI*0.5 + (r.z-0.5)*1.2 + (r2.x<0.5?0.0:PI); // crease runs along the tile
  vec2 n = vec2(cos(ang), sin(ang));
  // crease passes through a point on the "uncarved" half so the cut spans the tile
  vec2 P0 = vec2((r2.y-0.5)*STONE_TW*0.55, (r2.z-0.5)*STONE_TH*0.5);
  float s = dot(q-P0, n);
  if(arc>0.5){
    float R = mix(1.5, 4.0, r.w)*(abs(n.x)>0.5?STONE_TH:STONE_TW*0.6);
    float cvx = r2.w<0.5?1.0:-1.0;
    vec2 cc = P0 - n*R*cvx;
    s = cvx*(length(q-cc)-R);
  }
  scoop = arc*mix(0.6,1.0,r2.w);
  slope = mix(0.10, 0.21, fract(r.w*7.13+r.z));
  return s;
}
float stone_carve(vec2 q, ivec2 id, float seed){
  vec4 a = vec4(ihash2(id+ivec2(101,3)), ihash2(id+ivec2(5,203)), ihash2(id+ivec2(307,9)), ihash2(id+ivec2(11,401)));
  vec4 b = vec4(ihash2(id+ivec2(503,13)), ihash2(id+ivec2(17,601)), ihash2(id+ivec2(701,19)), ihash2(id+ivec2(23,809)));
  if(a.x > 0.92) return 0.0;                     // ~8 % plain tiles
  float sc, sl;
  float s1 = stone_cutS(q, vec4(fract(a.x*13.7), a.y, a.z, a.w), b, sc, sl);
  float d = stone_cutDepth(s1, sl, sc);
  if(b.x*0.7+fract(a.y*9.1)*0.3 < 0.35*0.7+0.1){  // ~35 % second cut from the opposite side
    vec4 c = vec4(ihash2(id+ivec2(29,907)), ihash2(id+ivec2(911,31)), ihash2(id+ivec2(37,1009)), ihash2(id+ivec2(1013,41)));
    float sc2, sl2;
    vec4 bb = vec4(1.0-b.x, 1.0-b.y, c.w, 1.0-b.w);   // opposite side
    float s2 = stone_cutS(q, vec4(c.x, a.y, c.y, c.z), bb, sc2, sl2);
    d = max(d, stone_cutDepth(s2, sl2, sc2));
  }
  return d;
}

// --- tile surface height (<= ~0, below the face plane), cheap
float stone_tileH(vec2 q, ivec2 id, float th, float seed){
  float carve = stone_carve(q, id, seed);
  vec2 tilt = (vec2(ihash2(id+ivec2(43,1103)), ihash2(id+ivec2(1109,47)))-0.5)*0.008;
  float h = -carve + dot(q, tilt) - 0.0004 - 0.0006*th;
  return h;
}

float stone_Hof(vec2 q, ivec2 id, float th, float seed, float cs){
  float carve = stone_carve(q, id, seed)*cs;
  vec2 tilt = (vec2(ihash2(id+ivec2(43,1103)), ihash2(id+ivec2(1109,47)))-0.5)*0.008;
  return -carve + dot(q, tilt) - 0.0004 - 0.0006*th;
}
float stone_wall(vec3 q, float seed, out vec4 info){
  info = vec4(0);
  if(q.z > 0.012) return q.z-0.0003;             // far from the relief: the face plane bounds it
  StoneCell c = stone_cell(q.xy, seed);
  // LOD: past ~5 mm per pixel the carving moves from geometry into the shading normal (see mat_stone)
  float cs = 1.0-stone_lodN();
  float carve = stone_carve(c.q, c.id, seed)*cs;
  vec2 tilt = (vec2(ihash2(c.id+ivec2(43,1103)), ihash2(c.id+ivec2(1109,47)))-0.5)*0.008;
  float H = -carve + dot(c.q, tilt) - 0.0004 - 0.0006*c.h;
  // gentle hand-made undulation + sandy micro relief (geometry only when it is bigger than a pixel)
  float k = smoothstep(0.0025, 0.0006, gFoot);
  float micro = 0.0;
  if(k>0.0){ micro = k*0.00045*(vnoise(vec3(q.xy*900.0, seed))-0.5) + k*0.0002*(vnoise(vec3(q.xy*2600.0, 3.0))-0.5); }
  H += micro;
  // own tile: heightfield bound (slopes <= ~0.3)
  float d = (q.z - H)*0.88;
  // neighbour across the nearest edge: its own heightfield, clipped to its cell (a real step where it is higher)
  vec2 e = vec2(0.5*STONE_TW, 0.5*STONE_TH)-abs(c.q);
  bool ex = e.x < e.y;
  vec2 sh = ex ? vec2(sign(c.q.x)*(2.0*e.x+1e-4), 0.0) : vec2(0.0, sign(c.q.y)*(2.0*e.y+1e-4));
  StoneCell nb = stone_cell(q.xy+sh, seed);
  float Hn = stone_Hof(nb.q-sh, nb.id, nb.h, seed, cs) + micro;
  d = min(d, max((q.z-Hn)*0.88, ex?e.x:e.y));
  // any other tile (corners): at least the way to the other edge
  d = min(d, max(q.z-0.0003, ex?e.y:e.x));
  // joint groove with chipped, eased arrises
  float chip = vnoise(vec3(q.xy*vec2(180.0,180.0), seed+5.0));
  float jw = STONE_JW*(1.0 + 1.2*smoothstep(0.62, 0.9, chip));
  float rr = 0.0006 + 0.0009*chip;                // arris radius
  // LOD: the 2 mm joints become a shaded line in the material once they are sub-pixel
  float gk = smoothstep(0.006, 0.0025, gFoot);
  if(gk > 0.0){
    float slot = sdBox2(vec2(c.dJoint, q.z-(0.05-STONE_JD*gk)), vec2(jw*gk, 0.05));
    d = smax(d, -slot, rr*gk+1e-5);
  }
  float groove = 1.0-smoothstep(0.0, 0.0015, c.dJoint-jw);
  info = vec4(carve/max(cs,1e-3)*step(1e-3,cs) + (1.0-step(1e-3,cs))*stone_carve(c.q,c.id,seed), c.h, groove, ihash2(c.id+ivec2(1201,53)));
  return d;
}

// --- room placement --------------------------------------------------------
void map_stone(vec3 p, inout vec2 res){
  // one bound for both walls (thin L-shaped slabs) — skip everything when far
  float dDesk = sdBox(p-vec3(3.075, STONE_DESK_Y+0.05, STONE_TOP*0.5), vec3(3.175, 0.05, STONE_TOP*0.5));
  float dLat  = sdBox(p-vec3(STONE_LAT_X-0.05, 3.32, STONE_TOP*0.5), vec3(0.05, 3.32, STONE_TOP*0.5));
  float dAll = min(dDesk, dLat);
  if(dAll > res.x + 0.0) { return; }
  // black base (both walls): a plinth STONE_BASE_H tall, a few mm proud of the stone
  float base = min(sdBox(p-vec3(3.075, STONE_DESK_Y-STONE_BASE_OUT*0.5+0.02, STONE_BASE_H*0.5), vec3(3.175, 0.02+STONE_BASE_OUT*0.5, STONE_BASE_H*0.5)),
                   sdBox(p-vec3(STONE_LAT_X+STONE_BASE_OUT*0.5-0.02, 3.32, STONE_BASE_H*0.5), vec3(0.02+STONE_BASE_OUT*0.5, 3.32, STONE_BASE_H*0.5)));
  addObj(res, base, float(STONE_BASE));
  // which wall is nearer
  vec4 info;
  bool desk = (STONE_DESK_Y - p.y) < (p.x - STONE_LAT_X);
  vec3 q = desk ? vec3(p.x+0.1, p.z-STONE_BASE_H, STONE_DESK_Y-p.y)
                : vec3(STONE_DESK_Y-p.y, p.z-STONE_BASE_H, p.x-STONE_LAT_X);
  float seed = desk ? 1.0 : 2.0;
  float d = stone_wall(q, seed, info);
  // clip to the wall's extent (slab behind the face; bottom at the base, top at STONE_TOP)
  float ext = desk ? sdBox(p-vec3(3.075, STONE_DESK_Y+0.05, 1.6), vec3(3.175, 0.06, 1.52))
                   : sdBox(p-vec3(STONE_LAT_X-0.05, 3.32, 1.6), vec3(0.06, 3.32, 1.52));
  d = max(d, ext);
  // the other wall at the inside corner
  vec3 q2 = desk ? vec3(STONE_DESK_Y-p.y, p.z-STONE_BASE_H, p.x-STONE_LAT_X)
                 : vec3(p.x+0.1, p.z-STONE_BASE_H, STONE_DESK_Y-p.y);
  if(q2.z < 0.02){ vec4 i2; float d2 = max(stone_wall(q2, desk?2.0:1.0, i2), desk ? sdBox(p-vec3(STONE_LAT_X-0.05, 3.32, 1.6), vec3(0.06, 3.32, 1.52))
                                                                                     : sdBox(p-vec3(3.075, STONE_DESK_Y+0.05, 1.6), vec3(3.175, 0.06, 1.52)));
    d = min(d, d2); }
  float id = (info.z > 0.5 && q.z < -info.x - 0.0022) ? float(STONE_GROUT) : float(STONE_FACE);
  addObj(res, d, id);
}

// --- material ------------------------------------------------------------------
// limestone/porcelain: warm grey base, grey clouds, sand grain, pores, fossil specks,
// a touch of dust in the hollows of the carving, per-tile tone.
float stone_grainH(vec2 uv){ // micro height (m) used for the bent normal
  return 0.00025*vnoise(vec3(uv*1400.0, 1.0)) + 0.00012*vnoise(vec3(uv*3600.0, 2.0));
}
bool mat_stone(int id, vec3 p, inout Mat m){
  if(id<200 || id>299) return false;
  if(id==STONE_BASE){ m.albedo=srgbHex(0x141414); m.rough=0.55; m.spec=0.04; return true; }
  bool desk = (STONE_DESK_Y - p.y) < (p.x - STONE_LAT_X);
  vec3 q = desk ? vec3(p.x+0.1, p.z-STONE_BASE_H, STONE_DESK_Y-p.y) : vec3(STONE_DESK_Y-p.y, p.z-STONE_BASE_H, p.x-STONE_LAT_X);
  vec3 T = desk ? vec3(1,0,0) : vec3(0,-1,0);   // wall-local x direction in world
  vec3 B = vec3(0,0,1);
  float seed = desk ? 1.0 : 2.0;
  vec4 info; stone_wall(q, seed, info);
  vec2 uv = q.xy;
  if(id==STONE_GROUT){
    m.albedo = srgbHex(0xa8a39b)*(0.85+0.15*vnoise(vec3(uv*300.0,4.0))); m.rough=0.95; m.spec=0.02; return true;
  }
  // colour
  vec3 base = srgbHex(0xcfc9bf);
  vec3 grey = srgbHex(0xa9a49b);
  vec3 warm = srgbHex(0xded5c5);
  float cloud = fbm(vec3(uv*vec2(14.0,14.0), seed*3.0), 4);
  float sand  = vnoise(vec3(uv*420.0, seed));
  float mott = smoothstep(0.40, 0.75, cloud + 0.22*(sand-0.5));
  vec3 col = mix(base, grey, mott*0.45);
  col = mix(col, warm, smoothstep(0.55,0.2,cloud)*0.35);
  // per-tile tone (the tiles vary a little)
  col *= 0.95 + 0.09*info.w;
  // fine dark and light grains (fade when sub-pixel, keep the mean)
  float fk = smoothstep(0.003, 0.0006, gFoot);
  float g1 = vnoise(vec3(uv*1600.0, seed+7.0));
  col *= mix(1.0, 0.94 + 0.12*g1, fk);
  // speckle: irregular 1-4 mm grey-brown blotches (the limestone 'freckles' in 4966)
  float spk = fbm(vec3(uv*320.0, seed+11.0), 3) + 0.25*vnoise(vec3(uv*900.0, seed));
  float spot = smoothstep(0.66, 0.74, spk);
  col = mix(col, col*vec3(0.78,0.76,0.74), spot*mix(0.45, 1.0, fk));
  // pores: small dark pits
  vec3 vp = voronoi2(uv*260.0 + seed*13.0);
  float pore = (1.0-smoothstep(0.05, 0.14, vp.x)) * step(0.8, vp.z);
  col = mix(col, col*0.7, pore*mix(0.3, 1.0, fk));
  // fossil / calcite specks: elongated, a little darker or lighter
  vec3 vf = voronoi2(uv*vec2(55.0, 140.0) + seed*7.0);
  float fos = (1.0-smoothstep(0.08, 0.2, vf.x)) * step(0.93, vf.z);
  col = mix(col, (vf.z>0.965? col*1.12 : col*0.72), fos*0.8);
  // dust settles in the deep part of the carving and in the joints
  float hollow = smoothstep(0.002, STONE_MAXD, info.x);
  col *= 1.0 - 0.06*hollow - 0.12*info.z;
  // far away: the joint is sub-pixel; darken by its pixel coverage instead
  float gk = smoothstep(0.006, 0.0025, gFoot);
  float cover = clamp(0.0045/max(gFoot,1e-4), 0.0, 1.0) * (1.0-smoothstep(0.0, max(gFoot,1e-4), info.y*0.0 + stone_jointDist(uv, seed)));
  col *= 1.0 - 0.45*cover*(1.0-gk);
  m.albedo = col;
  m.rough = 0.86 - 0.08*mott;
  m.spec = 0.035;
  // far LOD: the carving's slope as a shading normal (the geometry is flattened there)
  float L = stone_lodN();
  if(L > 0.0){
    StoneCell c = stone_cell(uv, seed); float e2 = 0.0015;
    float c0 = stone_carve(c.q, c.id, seed);
    float cx = stone_carve(c.q+vec2(e2,0.0), c.id, seed), cy = stone_carve(c.q+vec2(0.0,e2), c.id, seed);
    vec3 g = -(T*(cx-c0) + B*(cy-c0))/e2 * L;
    m.n = perturbN(m.n, g);
  }
  // bent normal: sand grain + pores (only when they are bigger than a pixel)
  if(fk > 0.0){
    float e = 0.0003;
    float h0 = stone_grainH(uv) - pore*0.0004;
    float hx = stone_grainH(uv+vec2(e,0.0)) - pore*0.0004;
    float hy = stone_grainH(uv+vec2(0.0,e)) - pore*0.0004;
    vec3 g = (T*(hx-h0) + B*(hy-h0))/e * fk;
    m.n = perturbN(m.n, g);
  }
  return true;
}
