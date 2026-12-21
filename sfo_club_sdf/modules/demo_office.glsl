// ============================================================================
// DEMO (S18): a small focus room in an airport lounge, built ONLY from the library's reusable functions.
// Proves the SFO modules work outside the SFO room: none of the geometry below comes from a room map.
// Owner S18.  ids 1120..1139 (library range 1100..1199).  Scene: scenes/demo_office.json.
//
// Room: 4.2 (x) x 3.6 (y) x 2.8 (z) m, floor z = 0, door side y = 0, stone feature wall at y = 3.6.
//   stone feature wall   stone_wall() + stone_shade() in the wall's own frame                (stone)
//   oak slat wall x = 0  arch_slats()               + WOODS_SLAT_ID per slat  (arch, woods)
//   round-ended bench    arch_bench2()              on the slat wall          (arch, woods)
//   lay-in ceiling       arch_tbarGrid()            + arch_tileShade() on this room's own grid   (arch)
//   ceiling devices      fixtures_downlight/smoke/diffuser                    (fixtures)
//   desk + 2 chairs      fur_desk(), chair_sdf_pose() + chair_shadeLocal/chair_upperFrame (furniture, chair)
//   credenza             fur_credenzaP() with a square end (the SFO one is skewed)          (furniture)
//   prints, plates, sign fixtures_print + fixtures_printShade (seeded styles 5, 9), duplex, dataplate,
//                        fixtures_sign + fixtures_signShade
//   floating shelf       fur_shelf()                                          (furniture)
//   lattice + moss       lib_latticeStrip (lattice_tri/lattice_triCell) + lattice_extrude, lattice_shade,
//                        moss_panel/moss_shade, on the drywall x = 4.2   (lattice)
//   lounge corner        backdrop_tubChair(), backdrop_suitcase(), backdrop_chandelier()   (backdrop)
//   floors               W_LVP_FLOOR, W_CARPET_GREY, W_EDGE_STRIP  (woods; world-position materials)
// ============================================================================
#define DEMO_STONE   1120
#define DEMO_GROUT   1121
#define DEMO_LEATHER 1122
#define DEMO_PRINT   1123
#define DEMO_MOSS    1124
#define DEMO_SIGN    1125
#define DEMO_TILE    1126
#define DEMO_TEAK    1127

const vec3  DEMO_ROOM = vec3(4.2, 3.6, 2.8);
const vec2  DEMO_GRID_O = vec2(0.0, 0.0), DEMO_GRID_P = vec2(0.6, 1.2);
const float DEMO_DESK_X = 1.5, DEMO_DESK_W = 1.6, DEMO_DESK_D = 0.7;
const float DEMO_CR_X = 2.5, DEMO_CR_L = 1.62, DEMO_CR_D = 0.55;   // credenza left end, length, depth
const vec2  DEMO_PRINTS = vec2(0.98, 2.03);      // print centres along x, on the stone wall, z 1.55
const vec2  DEMO_RUG0 = vec2(0.9, 1.0), DEMO_RUG1 = vec2(3.3, 3.6);   // carpet zone (to the stone wall)
const vec3  DEMO_LAT = vec3(4.2, 1.75, 1.05);     // lattice panel: wall x, centre y, bottom z
const float DEMO_LAT_S = 0.56, DEMO_LAT_W = 0.06;

// stone wall frame: q.x along the wall (offset only so the carving doesn't start on a tile edge)
vec3 demo_stoneQ(vec3 p){ return vec3(p.x + 0.5, p.z - STONE_BASE_H, DEMO_ROOM.y - p.y); }

// chairs: (x, y, yaw); the chair faces -Y in its frame, rotate by yaw
vec4 demo_chair(int i){ return i==0 ? vec4(1.12, 2.62, PI+0.25, 0.35) : vec4(1.95, 2.55, PI-0.18, -0.5); }   // x, y, yaw, swivel
const float DEMO_CHAIR_TILT = 0.04;

// ---- lattice panel: 2 rows x 5 triangles in the plane of the drywall x = DEMO_LAT.x; q2 = (-y, z) from the
// panel's bottom centre.  Moss in cells 1, 4, 7, 8 (bit mask 0x192).
vec2 demo_latQ(vec3 p){ return vec2(DEMO_LAT.y - p.y, p.z - DEMO_LAT.z); }
void map_demo_office(vec3 p, inout vec2 res){
  vec3 R = DEMO_ROOM;
  // ---- floor (one slab; LVP / carpet decided in the material by zone), edge strip with real height
  addObj(res, p.z, float(W_LVP_FLOOR));
  vec2 rc = (DEMO_RUG0+DEMO_RUG1)*0.5, rh = (DEMO_RUG1-DEMO_RUG0)*0.5;
  float rug = sdBox2(p.xy - rc, rh);
  if(p.z < 0.02 + res.x) addObj(res, max(opExtrude(rug, p.z-0.004, 0.004), -p.z), float(W_CARPET_GREY));
  if(p.z < 0.02 + res.x) addObj(res, opExtrude(abs(rug)-0.012, p.z-0.003, 0.003)-0.001, float(W_EDGE_STRIP));
  // ---- drywall right wall (x = R.x) and front wall (y = 0)
  addObj(res, min(R.x - p.x, p.y + 0.0) + 0.0, float(ARCH_DRYWALL));
  // ---- stone feature wall (y = R.y), with black base
  if(R.y - p.y < 0.03 + res.x){
    vec4 info; vec3 q = demo_stoneQ(p);
    float d = max(stone_wall(q, 1.0, info), -(p.z - STONE_BASE_H));
    addObj(res, d, (info.z > 0.5 && q.z < -info.x - 0.0016) ? float(DEMO_GROUT) : float(DEMO_STONE));
    addObj(res, sdBox(p - vec3(R.x*0.5, R.y - 0.01, STONE_BASE_H*0.5), vec3(R.x*0.5, 0.01 + STONE_BASE_OUT, STONE_BASE_H*0.5)), float(STONE_BASE));
  }
  // ---- oak slat wall (x = 0) on black felt, slat fronts at x = 0.04
  if(p.x < 0.08 + res.x){
    float cell;
    float d = arch_slats(R.y - p.y, p.x - 0.04, p.z, 0.0, R.y, 0.0, R.z, 1.30, cell);
    addObj(res, d, float(WOODS_SLAT_ID(int(cell))));
    addObj(res, p.x - 0.0, float(W_FELT_BACK));
    // bench along it, round end toward the door
    vec2 b = vec2(p.y - 0.55, p.x - 0.04);
    float b2 = arch_bench2(b, 0.42, 0.0, 1.5);
    if(opExtrude(b2, p.z - 0.22, 0.23) < res.x){
      addObj(res, opExtrude(b2+0.05, p.z-0.035, 0.035), float(W_BASE_BLACK));
      addObj(res, opExtrude(b2+0.015, p.z-0.245, 0.175), float(W_OAK_CABINET));
      addObj(res, opExtrude(b2+0.004, p.z-0.425, 0.011)-0.004, float(W_BENCH_TOP)); }
  }
  // ---- ceiling: lay-in tiles + T-bar, devices
  if(R.z - p.z < 0.12 + res.x){
    addObj(res, R.z - p.z, float(DEMO_TILE));
    addObj(res, max(arch_tbarGrid(p.xy, p.z, R.z, DEMO_GRID_O, DEMO_GRID_P), p.z - R.z - 0.02), float(ARCH_TBAR));
    vec3 c = vec3(p.xy, p.z - R.z); float id, d;
    // tile centres: x = 0.3 + 0.6 i, y = 0.6 + 1.2 j (the lights in scenes/demo_office.json match)
    d = fixtures_downlight(c - vec3(1.5, 3.0, 0), id); addObj(res, d, id);
    d = fixtures_downlight(c - vec3(2.7, 3.0, 0), id); addObj(res, d, id);
    d = fixtures_downlight(c - vec3(3.3, 1.2, 0), id); addObj(res, d, id);
    d = fixtures_diffuser(c - vec3(0.9, 1.8, 0), id); addObj(res, d, id);
    d = fixtures_smoke(c - vec3(2.1, 1.8, 0), id); addObj(res, d, id);
  }
  // ---- desk against the stone wall
  vec3 qd = p - vec3(DEMO_DESK_X, R.y - 0.005 - DEMO_DESK_D*0.5, 0.0);
  if(sdBox(qd - vec3(0,0,0.39), vec3(DEMO_DESK_W*0.5+0.02, DEMO_DESK_D*0.5+0.02, 0.41)) < res.x){
    float id; float d = fur_desk(qd, DEMO_DESK_W, DEMO_DESK_D, 0.74, id); addObj(res, d, id);
    // table sign on the desk (card re-labelled for the adapter)
    vec3 qs = rotZ(qd - vec3(0.45, -0.05, 0.74), -0.35);
    d = fixtures_sign(qs, id); if(id == float(FX_SIGN_CARD)) id = float(DEMO_SIGN); addObj(res, d, id);
  }
  // ---- credenza with a square right end, against the stone wall
  vec3 qcr = vec3(p.x - DEMO_CR_X, p.y - (R.y - 0.005 - DEMO_CR_D), p.z);
  if(sdBox(qcr - vec3(DEMO_CR_L*0.5, DEMO_CR_D*0.5, 0.44), vec3(DEMO_CR_L*0.5+0.02, DEMO_CR_D*0.5+0.02, 0.45)) < res.x){
    float id; float d = fur_credenzaP(qcr, DEMO_CR_L, DEMO_CR_D, 0.0, id); addObj(res, d, id); }
  // ---- two chairs
  for(int i=0;i<2;i++){
    vec4 pl = demo_chair(i); vec3 q = rotZ(p - vec3(pl.xy, 0.0), -pl.z);
    float b = sdBox(q - vec3(0,0.02,0.49), vec3(0.37,0.38,0.50));
    if(b > res.x) continue;
    float m; float d = chair_sdf_pose(q, float(i)+1.0, pl.w, DEMO_CHAIR_TILT, m);
    if(m == float(CHAIR_LEATHER)) m = float(DEMO_LEATHER);
    addObj(res, d, m);
  }
  // ---- wall items on the stone: two prints, plates, a floating shelf
  if(R.y - p.y < 0.10 + res.x){
    float id, d;
    for(int k=0;k<2;k++){
      vec3 w = vec3(p.x - DEMO_PRINTS[k], p.z - 1.55, R.y - p.y);
      d = fixtures_print(w, id); if(id == float(FX_PRINT)) id = float(DEMO_PRINT); addObj(res, d, id); }
    vec3 w = vec3(p.x - 0.55, p.z - 0.32, R.y - p.y);
    d = fixtures_duplex(w, id); addObj(res, d, id);
    d = fixtures_dataplate(w - vec3(0.09, 0, 0), id); addObj(res, d, id);
    vec3 qs = vec3(p.x - 2.85, p.y - R.y, p.z - 1.45);
    addObj(res, fur_shelf(qs, 0.95, 0.24, 0.04), float(FUR_METAL_K));
  }
  // ---- lattice + moss on the right drywall
  if(R.x - p.x < 0.12 + res.x){
    vec2 q2 = demo_latQ(p); float xd = R.x - p.x;     // xd = distance out of the wall
    float dm, cellD, cell; vec2 ea, ed; lib_latticeStrip(q2, DEMO_LAT_S, DEMO_LAT_W, 2, 5, 0x192u, dm, cellD, cell, ea, ed);
    addObj(res, lattice_extrude(dm, xd, 0.09, -0.01, 0.003), float(DEMO_TEAK));
    if(cellD < res.x){ vec3 l = vec3(xd - 0.012, q2); addObj(res, max(cellD, moss_panel(l, cell*13.1)), float(DEMO_MOSS)); }
    float back = max(sdBox2(q2 - vec2(0.0, DEMO_LAT_S*0.866), vec2(DEMO_LAT_S*1.0+0.03, DEMO_LAT_S*0.866+0.03)), abs(xd - 0.006) - 0.006);
    addObj(res, back, float(W_FELT_BACK));
  }
  // ---- lounge corner by the door: tub chair, suitcase, chandelier over them
  vec3 qt = rotZ(p - vec3(3.35, 0.85, 0.0), -0.93);    // the tub chair opens toward +y: turn it to the room
  if(sdBox(qt - vec3(0,0,0.42), vec3(0.47,0.47,0.46)) < res.x){ float m; float d = backdrop_tubChair(qt, m); addObj(res, d, m); }
  vec3 qc = rotZ(p - vec3(2.55, 0.45, 0.0), -0.4);
  if(sdBox(qc - vec3(0,0,0.45), vec3(0.24,0.16,0.48)) < res.x){ float m; float d = backdrop_suitcase(qc, m); addObj(res, d, m); }
  vec3 qh = p - vec3(3.2, 0.95, 2.2);
  if(sdBox(qh - vec3(0,0,0.3), vec3(0.2,0.2,0.52)) < res.x){ float m; float d = backdrop_chandelier(qh, 0.17, m); addObj(res, d, m); }
}

bool mat_demo_office(int id, vec3 p, inout Mat m){
  if(id < 1120 || id > 1139) return false;
  if(id == DEMO_STONE || id == DEMO_GROUT){ stone_shade(id == DEMO_STONE ? STONE_FACE : STONE_GROUT, demo_stoneQ(p), 1.0, vec3(1,0,0), vec3(0,0,1), m); return true; }
  if(id == DEMO_LEATHER){
    int i = length(p.xy - demo_chair(0).xy) < length(p.xy - demo_chair(1).xy) ? 0 : 1; vec4 pl = demo_chair(i);
    vec3 q = rotZ(p - vec3(pl.xy, 0.0), -pl.z);
    return chair_shadeLocal(CHAIR_LEATHER, p, chair_upperFrame(q, pl.w, DEMO_CHAIR_TILT), m); }
  if(id == DEMO_PRINT){
    int k = p.x < 0.5*(DEMO_PRINTS.x + DEMO_PRINTS.y) ? 0 : 1;
    fixtures_printShade(vec2(p.x - DEMO_PRINTS[k], p.z - 1.55), k == 0 ? 5 : 9, m); return true; }
  if(id == DEMO_MOSS){
    float dm, cellD, cell; vec2 ea, ed; lib_latticeStrip(demo_latQ(p), DEMO_LAT_S, DEMO_LAT_W, 2, 5, 0x192u, dm, cellD, cell, ea, ed);
    moss_shade(vec3(DEMO_ROOM.x - p.x - 0.012, demo_latQ(p)), cell*13.1, m); return true; }
  if(id == DEMO_TEAK){
    vec2 q2 = demo_latQ(p); float dm, cellD, cell; vec2 ea, ed; lib_latticeStrip(q2, DEMO_LAT_S, DEMO_LAT_W, 2, 5, 0u, dm, cellD, cell, ea, ed);
    lattice_shade(q2 - ea, ed, DEMO_ROOM.x - p.x, dot(ea, vec2(7.1, 3.3)), 1e9, m); return true; }
  if(id == DEMO_TILE){ arch_tileShade((p.xy - DEMO_GRID_O)/DEMO_GRID_P, DEMO_GRID_P, m); return true; }
  if(id == DEMO_SIGN){
    vec3 qd = p - vec3(DEMO_DESK_X, DEMO_ROOM.y - 0.005 - DEMO_DESK_D*0.5, 0.0);
    fixtures_signShade(rotZ(qd - vec3(0.45, -0.05, 0.74), -0.35), m); return true; }
  return false;
}
