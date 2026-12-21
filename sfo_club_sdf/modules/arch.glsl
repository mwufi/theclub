// ============================================================================
// S2 ARCHITECTURE — the room shell of the SFO Club work room.   ids 100..199
// Floor zones (LVP / carpet tile / black transition strip), slat partition with
// slat-clad free end, slat end wall, curved black-top bench, drywall soffit with
// LED cove pocket, 2x4 ft lay-in ceiling with real T-bar, storefront (door,
// mullions, fixed panel, 45 deg glass return, threshold).
// Units m, Z up, SPEC frame (sfo_club/contrib/p7-room-measure/plan.json).
//
// Reusable parametric pieces (no room numbers inside):
//   float arch_slats(s, w, z, s0, s1, z0, z1, jointZ, out cell)   slat cladding on a face
//   float arch_tbarGrid(xy, z, fieldZ, origin, pitch)              lay-in ceiling T-bar
//   float arch_bench2(q, depth, u0, u1)                            plan shape of a round-ended bench
//
// Reuse notes: mat_arch calls mat_woods, so modules/woods.glsl must come before this file in a scene.
// ARCH_SLAT (110) takes its per-slat tone from arch_slatSeed(), which is in THIS room's partition frame; on
// slats elsewhere use mat id WOODS_SLAT_ID(int(cell)) with the cell from arch_slats() instead.
// ARCH_TILE uses this room's grid: elsewhere call arch_tileShade(gridUV, pitch, m) from your own material id.
//
// Scene switches (add to the scene's "defines"):
//   SDF_NO_ROOM         map_arch adds nothing (use the functions + materials in another scene)
//   ARCH_DOOR_OPEN      door swung ~75 deg into the room, as in IMG_4963
//   ARCH_NO_BACK_SLATS  plain black back face on the partition (cheaper)
// Always on (@replaces ARCH_CEILING_CUT_FIXTURES): when modules/fixtures.glsl is in the scene, its
// fixtures_ceiling_cut(p) holes are cut out of the tiles and S8 builds the devices recessed.
// v2 (S19): T-bar collapses to a painted line past ~3 mm/pixel (its 1.5 mm side faces made black specks in
// preview AO), gradient frost film on the storefront glass (P6 values), storefront head raised to 2.95.
// ============================================================================
// @replaces RB_NO_FLOOR RB_NO_CEILING RB_NO_SOFFIT RB_NO_END_WALL RB_NO_SLAT_WALL RB_NO_BENCH RB_NO_STOREFRONT
// @replaces ARCH_CEILING_CUT_FIXTURES

#define ARCH_DRYWALL    101   // painted drywall (soffit, cove pocket, storefront head bulkhead)
#define ARCH_TILE       102   // 2x4 mineral-fibre lay-in tile
#define ARCH_TBAR       103   // white enamel T-bar grid
#define ARCH_ALU_BLACK  104   // black anodised storefront frame
#define ARCH_GLASS      105   // storefront glass: gradient frost film below ARCH_FROST_Z1
#define ARCH_HANDLE     106   // door lever + rose
#define ARCH_THRESHOLD  107   // mill-finish aluminium threshold
#define ARCH_SLAT       110   // oak slat (wraps W_OAK_SLAT, adds per-slat variation)

// ---------- room numbers (plan.json) ----------
const float ARCH_FIELD_Z  = 3.12;   // acoustic field
const float ARCH_SOFFIT_Z = 3.00;   // soffit underside
const float ARCH_SOFFIT_W = 0.40;   // soffit width from wall faces
const float ARCH_ENTRY_Y  = 2.838;  // field ends here toward the storefront (agreed with S11's cove rig)
const float ARCH_COVE_W   = 0.10;   // cove pocket width behind the fascia
const float ARCH_FASCIA_T = 0.016;  // fascia lip thickness
const float ARCH_FASCIA_TOP = 3.07; // top of the fascia lip (light slot 3.07..3.12)
const float ARCH_POCKET_FLOOR = 3.03; // LED sits on this ledge
const float ARCH_END_Y0 = 5.10;            // end-wall slats start behind the partition (junction y 5.309)
const float ARCH_W = 6.306, ARCH_D = 6.64;    // end-wall slat face x (S13 plan_v2; P7/S2 had 6.20), desk wall y
const vec2  ARCH_PW_A = vec2(1.601, 2.356); // partition free end (room-side slat face)       S13 plan_v2 joint solve
const vec2  ARCH_PW_B = vec2(6.306, 5.309); // partition room face meets the end wall          (S2: (2.10,2.45)->(6.20,5.28))
const float ARCH_PW_T = 0.20;               // partition thickness (slat face to slat face)
const float ARCH_SLAT_PITCH = 0.060, ARCH_SLAT_W = 0.040, ARCH_SLAT_D = 0.021;
const float ARCH_SLAT_JOINT = 1.10;         // horizontal panel joint height
// gradient frost film: full below Z0, clear above Z1 (world z, P6). Override with scene defines, e.g. "ARCH_FROST_Z0 0.6"
#ifndef ARCH_FROST_Z0
#define ARCH_FROST_Z0 0.85
#endif
#ifndef ARCH_FROST_Z1
#define ARCH_FROST_Z1 1.40
#endif
const float ARCH_FROST_ROUGH = 0.42, ARCH_FROST_MILK = 0.18;
const float ARCH_SF_HEAD = 2.785;           // storefront head bottom = door top (S13 + S19 refit on IMG_4963, +-0.05)
const float ARCH_SF_HEAD_H = 0.10;          // black head frame; painted drywall bulkhead above it up to the soffit
const float ARCH_RET_X1 = 5.60;             // 45 deg return runs from (1.97,0) to x = 5.6
// ceiling grid (measured lines x 1.70 2.92 4.13 5.35, y 3.74 4.35 4.97 5.59)
const vec2  ARCH_GRID_O = vec2(1.70, 3.74);
const vec2  ARCH_GRID_P = vec2(1.2167, 0.6167);
// bench (in partition frame: u along the slat face from the free end, v out into the room)
const float ARCH_BENCH_D = 0.46, ARCH_BENCH_U0 = -0.06, ARCH_BENCH_U1 = 2.90, ARCH_BENCH_H = 0.45;  // (S2 shape, kept for arch_bench2 users)
// S13 bench: a crescent. Front edge = circle through the 9 measured front points (+-4 cm), tip on the partition
// at (3.196, 3.533) (u ~1.98); a round end of radius ARCH_BENCH_CAP about the partition's centre line wraps the free end.
const vec2  ARCH_BENCH_C = vec2(3.6807, 0.2992);
const float ARCH_BENCH_R = 3.2925, ARCH_BENCH_CAP = 0.48, ARCH_BENCH_TIP_U = 1.98;

// ---------- frames ----------
// The partition is a shallow circular arc from the free end A to the end wall B. ARCH_PW_SAG > 0 bows it away
// from the room, < 0 toward the room. S13's room-face polyline (plan_v2) fits sagitta -0.17 to 8 mm:
// 39 deg at the free end, 25 deg at the end wall, 32 deg mean.
const float ARCH_PW_SAG = -0.17;
vec2 arch_pwC(){ vec2 d=ARCH_PW_B-ARCH_PW_A; float c=length(d); vec2 t=d/c, n=vec2(-t.y,t.x);
  float s=abs(ARCH_PW_SAG), R=(c*c*0.25+s*s)/(2.0*s); return (ARCH_PW_A+ARCH_PW_B)*0.5+n*sign(ARCH_PW_SAG)*(R-s); }
float arch_pwR(){ return length(ARCH_PW_A-arch_pwC()); }
float arch_pwAng(vec2 a, vec2 b){ return atan(a.x*b.y-a.y*b.x, dot(a,b)); }   // signed angle a -> b
float arch_pwLen(){ vec2 C=arch_pwC(); return abs(arch_pwAng(ARCH_PW_A-C, ARCH_PW_B-C))*arch_pwR(); }
// partition frame: x = u (arc length along the room-side slat face, 0 at the free end, + toward the end wall),
// y = v (out of the room-side slat face, + into the room)
vec2 arch_pwFrame(vec2 xy){ vec2 C=arch_pwC(); float R=arch_pwR(); vec2 a=ARCH_PW_A-C, b=ARCH_PW_B-C, d=xy-C;
  float sg=sign(arch_pwAng(a,b)); return vec2(sg*arch_pwAng(a,d)*R, sign(ARCH_PW_SAG)*(R-length(d))); }
// signed distance to the room region (negative inside): behind the glass line y=0 and the 45 deg return
float arch_roomOut(vec2 xy){ return max(-(xy.y+0.06), -((xy.y-xy.x+1.97)*0.70710678+0.06)); }

// ---------- reusable pieces ----------
// Slat cladding on one face.  s along the face, w = distance out of the face (slat fronts at w = 0, slats
// occupy -ARCH_SLAT_D..0), z up.  Slats centred at s0 + pitch*(i+0.5) inside [s0, s1], z in [z0, z1], with a
// 2 mm horizontal joint near jointZ (staggered per 10-slat panel).  cell = slat index.
float arch_slats(float s, float w, float z, float s0, float s1, float z0, float z1, float jointZ, out float cell){
  float n=max(floor((s1-s0)/ARCH_SLAT_PITCH),1.0);
  cell=clamp(floor((s-s0)/ARCH_SLAT_PITCH),0.0,n-1.0);
  float ls=s-(s0+ARCH_SLAT_PITCH*(cell+0.5));
  float d2=sdBox2(vec2(ls, w+ARCH_SLAT_D*0.5), vec2(ARCH_SLAT_W*0.5, ARCH_SLAT_D*0.5)-0.0015)-0.0015;
  float jz=jointZ+0.06*(ihash2(ivec2(int(floor(cell/10.0)),int(s0*100.0)))-0.5);
  float zlo=z<jz ? z0 : jz+0.001, zhi=z<jz ? jz-0.001 : z1;
  return opExtrude(d2, z-(zlo+zhi)*0.5, (zhi-zlo)*0.5);
}
// T-bar lay-in grid: distance to the exposed 24 mm tee faces hanging 1.5 mm below the tile face at fieldZ
// drop = how far the tee face hangs below the tile face (1.5 mm real; 0 when it is sub-pixel)
float arch_tbarGrid(vec2 xy, float z, float fieldZ, vec2 o, vec2 pitch, float drop){
  vec2 g=xy-o; g=abs(g-pitch*round(g/pitch));
  float d2=min(g.x,g.y)-0.012;
  float h=0.0075+drop*0.5;
  return opExtrude(d2, z-(fieldZ+0.0165-h), h)-0.0005;
}
float arch_tbarGrid(vec2 xy, float z, float fieldZ, vec2 o, vec2 pitch){ return arch_tbarGrid(xy, z, fieldZ, o, pitch, 0.0015); }
// distance (m) from a point on the tile face to the nearest grid line, for the painted tee
float arch_tbarLine(vec2 xy, vec2 o, vec2 pitch){ vec2 g=xy-o; g=abs(g-pitch*round(g/pitch)); return min(g.x,g.y); }
// tee relief fades out between these pixel footprints (m); the tile material paints the tee past it
const float ARCH_TBAR_LOD0 = 0.0015, ARCH_TBAR_LOD1 = 0.003;
// plan shape of the bench: rectangle u in [u0,u1], v in [0,depth], quarter-round end of radius depth at u0
float arch_bench2(vec2 q, float depth, float u0, float u1){
  float box=sdBox2(q-vec2((u0+u1)*0.5, depth*0.5), vec2((u1-u0)*0.5, depth*0.5)-0.01)-0.01;
  float cap=max(length(q-vec2(u0,0.0))-depth, -q.y);
  return min(box,cap);
}

// plan shape of the crescent bench (negative inside), q = arch_pwFrame(xy)
float arch_benchPlan(vec2 xy, vec2 q){
  float body=max(max(length(xy-ARCH_BENCH_C)-ARCH_BENCH_R, -q.y), -q.x);
  float cap=length(q-vec2(0.0,-ARCH_PW_T*0.5))-ARCH_BENCH_CAP;
  return min(body, cap);
}

// ---------- soffit plan region (negative = under the soffit) ----------
float arch_soffit2(vec2 xy){
  float W=ARCH_SOFFIT_W;
  float walls=min(min(xy.x-W, (ARCH_D-W)-xy.y), min((ARCH_W-W)-xy.x, xy.y-ARCH_ENTRY_Y)); // entry zone (y < 2.84) is a drywall ceiling at soffit height
  walls=min(walls, (xy.y-xy.x+1.97)*0.70710678-W);                 // along the 45 deg return
  vec2 q=arch_pwFrame(xy); float L=arch_pwLen();
  float cap=length(vec2(q.x-clamp(q.x,0.0,L), q.y+ARCH_PW_T*0.5))-(W+ARCH_PW_T*0.5); // wraps the free end
  float behind=max(q.y+ARCH_PW_T*0.5, -q.x);                          // the passage behind the partition
  return smin(walls, min(cap,behind), 0.25);
}

// ---------- floor ----------
float arch_carpet2(vec2 q){ // signed distance to the carpet region (negative on carpet)
  vec2 v[16];
  v[0]=vec2(-0.5,2.905); v[1]=vec2(0.0,3.13); v[2]=vec2(1.98,4.02); v[3]=vec2(3.06,4.50); v[4]=vec2(3.96,4.91);
  v[5]=vec2(4.78,5.28); v[6]=vec2(5.00,5.44); v[7]=vec2(5.15,5.64); v[8]=vec2(5.25,5.87); v[9]=vec2(5.30,6.10);
  v[10]=vec2(5.30,7.2); v[11]=vec2(-0.5,7.2);
  for(int i=12;i<16;i++) v[i]=v[11];
  return sdPolygon(q,v,12);
}
void arch_floor(vec3 p, inout vec2 res){
  float room=arch_roomOut(p.xy);
  addObj(res, max(p.z, room), float(W_LVP_FLOOR));                    // LVP, top at z = 0
  if(p.z-0.01 > res.x) return;
  float s=arch_carpet2(p.xy);
  addObj(res, max(max(p.z-0.005, -p.z), max(s, room)), float(W_CARPET_GREY));  // 5 mm carpet tile
  const float b=0.24;                                                 // sloped rubber reducer strip
  float dz=(p.z-0.0085+b*max(s-0.004,0.0))*0.97;
  addObj(res, max(max(-s-0.006, s-0.035), max(dz, -p.z)), float(W_EDGE_STRIP));
}

// ---------- ceiling: field, T-bar, soffit with cove pocket ----------
#if defined(ARCH_CEILING_CUT_FIXTURES) && defined(RB_NO_PRINTS)
float fixtures_ceiling_cut(vec3 p);   // defined in modules/fixtures.glsl (comes later in the scene)
#endif
void arch_ceiling(vec3 p, inout vec2 res){
  float room=arch_roomOut(p.xy);
  if(max(ARCH_SOFFIT_Z-0.02-p.z, room) > res.x) return;
  float s2=arch_soffit2(p.xy);
  float tile=max(ARCH_FIELD_Z-p.z, room);
  #if defined(ARCH_CEILING_CUT_FIXTURES) && defined(RB_NO_PRINTS)   // RB_NO_PRINTS = modules/fixtures.glsl is in the scene
  tile=max(tile, -fixtures_ceiling_cut(p));
  #endif
  addObj(res, tile, float(ARCH_TILE));
  float body=max(max(s2, room), max(ARCH_SOFFIT_Z-p.z, p.z-3.30));
  // cove pocket behind the fascia lip, and the light slot above the lip
  float pocket=sdBox2(vec2(s2+(ARCH_FASCIA_T+ARCH_COVE_W)*0.5, p.z-(ARCH_POCKET_FLOOR+ARCH_FIELD_Z)*0.5),
                      vec2((ARCH_COVE_W-ARCH_FASCIA_T)*0.5, (ARCH_FIELD_Z-ARCH_POCKET_FLOOR)*0.5));
  float slot=sdBox2(vec2(s2+ARCH_FASCIA_T*0.5-0.005, p.z-(ARCH_FASCIA_TOP+ARCH_FIELD_Z)*0.5),
                    vec2(ARCH_FASCIA_T*0.5+0.005, (ARCH_FIELD_Z-ARCH_FASCIA_TOP)*0.5));
  body=max(body, -min(pocket, slot));
  addObj(res, body, float(ARCH_DRYWALL));
  if(p.z<ARCH_FIELD_Z-0.004-res.x) return;
  float drop=0.0015*(1.0-smoothstep(ARCH_TBAR_LOD0, ARCH_TBAR_LOD1, gFoot));
  if(drop<1e-4) return;                                   // far: flat field, the tee is painted by ARCH_TILE
  addObj(res, max(arch_tbarGrid(p.xy, p.z, ARCH_FIELD_Z, ARCH_GRID_O, ARCH_GRID_P, drop), max(-s2-0.002, room)), float(ARCH_TBAR));
}

// ---------- slat partition, end wall, bench ----------
void arch_partition(vec3 p, inout vec2 res){
  vec2 q=arch_pwFrame(p.xy); float L=arch_pwLen(); float T=ARCH_PW_T;
  // bound: partition slab + bench, z 0..soffit
  float bnd=opExtrude(sdBox2(q-vec2((L-0.6)*0.5, 0.25-T*0.5), vec2((L+0.6)*0.5, 0.25+T*0.5+0.02)), p.z-1.5, 1.52);
  float bndB=opExtrude(sdBox2(q-vec2(0.75, -0.05), vec2(1.35, 0.55)), p.z-0.25, 0.25);   // bench incl. the round end
  if(min(bnd,bndB) > res.x) return;
  float cell;
  if(bnd < res.x){
  // black felt core
  addObj(res, opExtrude(sdBox2(q-vec2((L+ARCH_SLAT_D)*0.5, -T*0.5), vec2((L-ARCH_SLAT_D)*0.5, T*0.5-ARCH_SLAT_D)), p.z-1.5, 1.5), float(W_FELT_BACK));
  // room face slats (v = 0), back face (v = -T), slat-clad free end (u = 0)
  addObj(res, arch_slats(q.x, q.y, p.z, 0.0, L, 0.0, ARCH_SOFFIT_Z, ARCH_SLAT_JOINT, cell), float(ARCH_SLAT));
  #ifndef ARCH_NO_BACK_SLATS
  addObj(res, arch_slats(L-q.x, -T-q.y, p.z, 0.0, L, 0.0, ARCH_SOFFIT_Z, ARCH_SLAT_JOINT, cell), float(ARCH_SLAT));
  #endif
  addObj(res, arch_slats(-q.y, -q.x, p.z, 0.0, T, 0.0, ARCH_SOFFIT_Z, ARCH_SLAT_JOINT, cell), float(ARCH_SLAT));
  }
  // bench: black toe kick, oak body, 30 mm black top with eased edge
  if(p.z-ARCH_BENCH_H > res.x) return;
  float b2=arch_benchPlan(p.xy, q);
  addObj(res, opExtrude(b2+0.05, p.z-0.035, 0.035), float(W_BASE_BLACK));
  addObj(res, opExtrude(b2+0.015, p.z-0.245, 0.175), float(W_OAK_CABINET));
  addObj(res, opExtrude(b2+0.004, p.z-(ARCH_BENCH_H-0.015), 0.011)-0.004, float(W_BENCH_TOP));
  // black base strip along the room face past the bench (video 2-3 s)
  addObj(res, opExtrude(sdBox2(q-vec2((ARCH_BENCH_TIP_U+L)*0.5, 0.006), vec2((L-ARCH_BENCH_TIP_U)*0.5, 0.006)), p.z-0.04, 0.04), float(W_BASE_BLACK));
}
void arch_endWall(vec3 p, inout vec2 res){
  if(sdBox(p-vec3(ARCH_W+0.05, 5.90, 1.5), vec3(0.06, 0.86, 1.52)) > res.x) return;
  float cell;
  // felt backing runs a little past the desk wall so the corner reads as a dark reveal (stone stops at x 6.25)
  addObj(res, sdBox(p-vec3(ARCH_W+ARCH_SLAT_D+0.05, 5.90, 1.5), vec3(0.05, 0.85, 1.5)), float(W_FELT_BACK));
  addObj(res, arch_slats(p.y, ARCH_W-p.x, p.z, ARCH_END_Y0, ARCH_D, 0.0, ARCH_SOFFIT_Z, ARCH_SLAT_JOINT, cell), float(ARCH_SLAT));
}

// ---------- storefront ----------
float arch_frame(vec3 p, vec3 c, vec3 h){ return sdRoundBox(p-c, h, 0.0015); }
void arch_door(vec3 p, inout vec2 res){
  // leaf in the opening x 0.09..0.96, hinge on the lattice side, opens into the room (+y)
  vec3 hinge=vec3(0.095, 0.0, 0.0);
  vec3 q=p-hinge;
  #ifdef ARCH_DOOR_OPEN
  q.xy=rot2(radians(-75.0))*q.xy;  // rotate the point back by the swing
  #endif
  float W=0.86, H=ARCH_SF_HEAD-0.012;
  if(sdBox(q-vec3(W*0.5, 0.0, H*0.5), vec3(W*0.5+0.02, 0.10, H*0.5+0.02)) > res.x) return;
  // black stiles 45 mm, top rail 60, bottom rail 100, glass 10 mm
  float fr=min(min(arch_frame(q, vec3(0.0225,0,H*0.5), vec3(0.0225,0.0225,H*0.5)),
                   arch_frame(q, vec3(W-0.0225,0,H*0.5), vec3(0.0225,0.0225,H*0.5))),
               min(arch_frame(q, vec3(W*0.5,0,H-0.03), vec3(W*0.5,0.0225,0.03)),
                   arch_frame(q, vec3(W*0.5,0,0.06), vec3(W*0.5,0.0225,0.05))));
  addObj(res, fr, float(ARCH_ALU_BLACK));
  addObj(res, sdBox(q-vec3(W*0.5,0,H*0.5), vec3(W*0.5-0.03,0.005,H*0.5-0.05)), float(ARCH_GLASS));
  // lever handles on both faces at z 1.0, lever pointing back toward the hinge
  for(int sd=-1; sd<=1; sd+=2){
    float sy=float(sd);
    vec3 r=q-vec3(W-0.0225, sy*0.0225, 1.0);
    float rose=sdRoundCylZ(vec3(r.x, r.z, r.y-sy*0.006), 0.026, 0.006, 0.002);
    float neck=sdCapsule(r, vec3(0), vec3(0, sy*0.055, 0), 0.0095);
    float lever=sdCapsule(r, vec3(0, sy*0.055, 0), vec3(-0.135, sy*0.06, -0.004), 0.0085);
    addObj(res, min(rose, smin(neck, lever, 0.012)), float(ARCH_HANDLE));
  }
}
void arch_storefront(vec3 p, inout vec2 res){
  // front run along y = 0, x 0..1.97
  if(sdBox(p-vec3(1.0, 0.25, 1.5), vec3(1.05, 0.40, 1.52)) < res.x){
    float H=ARCH_SF_HEAD;
    float fr=arch_frame(p, vec3(0.055,0,H*0.5), vec3(0.035,0.05,H*0.5));                    // hinge jamb
    fr=min(fr, arch_frame(p, vec3(0.98,0,H*0.5), vec3(0.025,0.05,H*0.5)));                  // mullion
    fr=min(fr, arch_frame(p, vec3(1.945,0,H*0.5), vec3(0.03,0.05,H*0.5)));                  // corner post
    fr=min(fr, arch_frame(p, vec3(0.985,0,H+ARCH_SF_HEAD_H*0.5), vec3(0.985,0.05,ARCH_SF_HEAD_H*0.5)));     // head
    addObj(res, sdBox(p-vec3(0.985,0,(H+ARCH_SF_HEAD_H+ARCH_SOFFIT_Z)*0.5+0.01), vec3(0.985,0.06,(ARCH_SOFFIT_Z-H-ARCH_SF_HEAD_H)*0.5+0.01)), float(ARCH_DRYWALL));
    fr=min(fr, arch_frame(p, vec3(1.46,0,0.025), vec3(0.465,0.05,0.025)));                  // sill under fixed panel
    addObj(res, fr, float(ARCH_ALU_BLACK));
    addObj(res, sdBox(p-vec3(1.46,0,(H+0.05)*0.5), vec3(0.46,0.006,(H-0.05)*0.5)), float(ARCH_GLASS));
    // threshold: 12 mm saddle with bevelled edges
    float th=max(sdBox2(p.xz-vec2(0.525,0.006), vec2(0.43,0.006)), (abs(p.y)*0.45+p.z-0.012)*0.91);
    addObj(res, max(th, abs(p.y)-0.07), float(ARCH_THRESHOLD));
  }
  arch_door(p, res);
  // 45 deg return: local s along the glass from the corner, w toward the room
  vec2 o=vec2(1.97,0.0), t=vec2(0.70710678), n=vec2(-0.70710678,0.70710678);
  float Ls=(ARCH_RET_X1-1.97)*1.41421356;
  vec3 r=vec3(dot(p.xy-o,t), dot(p.xy-o,n), p.z);
  if(sdBox(r-vec3(Ls*0.5,0,1.5), vec3(Ls*0.5+0.05,0.08,1.52)) < res.x){
    float H=ARCH_SF_HEAD;
    float fr=arch_frame(r, vec3(Ls*0.5,0,H+ARCH_SF_HEAD_H*0.5), vec3(Ls*0.5,0.05,ARCH_SF_HEAD_H*0.5));
    addObj(res, sdBox(r-vec3(Ls*0.5,0,(H+ARCH_SF_HEAD_H+ARCH_SOFFIT_Z)*0.5+0.01), vec3(Ls*0.5,0.06,(ARCH_SOFFIT_Z-H-ARCH_SF_HEAD_H)*0.5+0.01)), float(ARCH_DRYWALL));
    fr=min(fr, arch_frame(r, vec3(Ls*0.5,0,0.025), vec3(Ls*0.5,0.05,0.025)));
    float id; float ls=opRepLim(r.x-0.02, 1.20, 1.0, floor((Ls-0.1)/1.2), id);
    fr=min(fr, arch_frame(vec3(ls,r.y,r.z), vec3(0,0,H*0.5), vec3(0.025,0.05,H*0.5)));
    fr=min(fr, arch_frame(r, vec3(Ls-0.025,0,H*0.5), vec3(0.025,0.05,H*0.5)));
    addObj(res, fr, float(ARCH_ALU_BLACK));
    addObj(res, sdBox(r-vec3(Ls*0.5,0,(H+0.05)*0.5), vec3(Ls*0.5,0.006,(H-0.05)*0.5)), float(ARCH_GLASS));
  }
}

void map_arch(vec3 p, inout vec2 res){
  #ifdef SDF_NO_ROOM
  return;            // other scenes can include this file for its functions/materials without the SFO shell
  #endif
  arch_floor(p, res);
  arch_ceiling(p, res);
  arch_partition(p, res);
  arch_endWall(p, res);
  arch_storefront(p, res);
}

// ---------- materials ----------
// Reusable lay-in tile shading. g = position in grid cells (xy - origin)/pitch, pitch = grid pitch in m.
// Per-tile shade, shadow line at the tile edge, the 24 mm tee painted in where the relief has been LOD'd away,
// fissured + pin-perforated mineral-fibre normals near the camera.
void arch_tileShade(vec2 g, vec2 pitch, inout Mat m){
  vec2 xy=g*pitch; vec2 c=floor(g);
  float tv=ihash2(ivec2(c)+ivec2(31,7));
  vec2 eg=abs(fract(g)-0.5)*pitch; float edge=min(pitch.x*0.5-eg.x, pitch.y*0.5-eg.y);   // m to the grid line
  m.albedo=srgbHex(0xeeece6)*(0.975+0.04*tv)*mix(0.78,1.0,smoothstep(0.0,0.006,edge-0.012));
  m.rough=0.95; m.spec=0.02;
  float fw=max(gFoot,1e-4);
  float tee=clamp((0.012-edge)/fw+0.5, 0.0, 1.0)*smoothstep(ARCH_TBAR_LOD0, ARCH_TBAR_LOD1, gFoot);
  m.albedo=mix(m.albedo, srgbHex(0xf1f0ec), tee); m.rough=mix(m.rough, 0.32, tee); m.spec=mix(m.spec, 0.045, tee);
  float k=smoothstep(0.004,0.0006,gFoot)*(1.0-tee);
  if(k>0.0){
    vec2 uv=xy*140.0;
    float h0=fbm2(uv,3); vec2 e=vec2(0.02,0.0);
    vec2 gr=vec2(fbm2(uv+e.xy,3)-h0, fbm2(uv+e.yx,3)-h0)/e.x;
    vec3 pin=voronoi3(vec3(xy*420.0, 0.5)); float hole=smoothstep(0.16,0.10,pin.x);
    m.albedo*=1.0-0.25*hole*k;
    m.n=perturbN(m.n, vec3(gr*0.35*k, 0.0));
  }
}
float arch_slatSeed(vec3 p){ // per-slat random number, recomputed from the position
  float cell;
  if(p.x > ARCH_W-0.06 && p.y > ARCH_END_Y0-0.04) return ihash2(ivec2(int(floor((p.y-ARCH_END_Y0)/ARCH_SLAT_PITCH)), 7));
  vec2 q=arch_pwFrame(p.xy);
  if(q.x < 0.004) return ihash2(ivec2(int(floor(-q.y/ARCH_SLAT_PITCH)), 11));
  int face = q.y < -ARCH_PW_T*0.5 ? 13 : 17;
  float s = face==13 ? arch_pwLen()-q.x : q.x;
  return ihash2(ivec2(int(floor(s/ARCH_SLAT_PITCH)), face));
}
bool mat_arch(int id, vec3 p, inout Mat m){
  if(id==ARCH_SLAT){
    float h=arch_slatSeed(p);
    #ifdef WOODS_SLAT_ID
    mat_woods(WOODS_SLAT_ID(int(h*997.0)), p, m);                   // S5's per-slat tone variants
    #else
    mat_woods(W_OAK_SLAT, p+vec3(0.0,0.0,h*3.7), m);
    m.albedo*=mix(vec3(0.86,0.88,0.92), vec3(1.10,1.05,0.98), h);  // some slats paler/yellower, some greyer
    #endif
    return true;
  }
  if(id==ARCH_DRYWALL){
    m.albedo=srgbHex(0xe8e6e0); m.rough=0.75; m.spec=0.035;
    float k=smoothstep(0.003,0.0005,gFoot);                    // orange-peel paint texture, fades with distance
    if(k>0.0){ vec3 e=vec3(4e-4,0,0); float h0=vnoise(p*900.0);
      vec3 g=vec3(vnoise((p+e.xyy)*900.0)-h0, vnoise((p+e.yxy)*900.0)-h0, vnoise((p+e.yyx)*900.0)-h0)/e.x;
      m.n=perturbN(m.n, g*0.00006*k); }
    return true;
  }
  if(id==ARCH_TILE){ arch_tileShade((p.xy-ARCH_GRID_O)/ARCH_GRID_P, ARCH_GRID_P, m); return true; }
  if(id==ARCH_TBAR){ m.albedo=srgbHex(0xf1f0ec); m.rough=0.32; m.spec=0.045; return true; }
  if(id==ARCH_ALU_BLACK){
    m.albedo=srgbHex(0x1b1b1c); m.rough=0.38; m.spec=0.05;
    float k=smoothstep(0.003,0.0005,gFoot); m.albedo*=1.0+0.08*k*(vnoise(vec3(p.x*40.0,p.y*40.0,p.z*3000.0))-0.5);
    return true;
  }
  if(id==ARCH_GLASS){
    // Gradient frost film (dot-screen style): a 1 mm cell is frosted with probability f, so the film averages to
    // P6's frost f (roughness 0.42 f, milky white layer 0.18 f) while every hit stays a valid clear-or-frosted
    // lobe (the path tracer's thin glass is either straight-through or diffuse-transmitting, switching at 0.25).
    float f=1.0-smoothstep(ARCH_FROST_Z0, ARCH_FROST_Z1, p.z);
    ivec3 c=ivec3(floor(p*1000.0));
    float h=ihash2(ivec2(c.x*73856093 ^ c.y*19349663, c.z));
    mat_core(M_GLASS, p, m);
    if(h < f){ m.rough=ARCH_FROST_ROUGH; m.trans=1.0-ARCH_FROST_MILK; m.albedo=vec3(0.92,0.94,0.94); }
    return true;
  }
  if(id==ARCH_HANDLE){ m.albedo=srgbHex(0x2a2a2b); m.metal=1.0; m.rough=0.32; return true; }
  if(id==ARCH_THRESHOLD){
    m.albedo=vec3(0.80,0.80,0.79); m.metal=1.0; m.rough=0.35;
    m.n=perturbN(m.n, vec3(0.0, (vnoise(vec3(p.x*3.0, p.y*900.0, 0.0))-0.5)*0.4, 0.0)); // fluted top
    return true;
  }
  return false;
}
