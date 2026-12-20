// S5 test copy of the v0 blockout with the shared woods ids (and simple per-slat slats). Not for the room build.
// ============================================================================
// v0 BLOCKOUT  (each part is switched off by a module that declares  // @replaces RB_NO_<PART>)
// Parts: RB_NO_FLOOR RB_NO_CEILING RB_NO_SOFFIT RB_NO_LATTICE_WALL RB_NO_DESK_WALL RB_NO_END_WALL RB_NO_SLAT_WALL
//        RB_NO_BENCH RB_NO_STOREFRONT RB_NO_DESKS RB_NO_PRINTS RB_NO_CREDENZA
// of the measured room (contrib/p7-room-measure/plan.json).
// Simple boxes only: a placeholder that every piece can render against until
// the real modules replace it.  ids 100..199 are reserved for architecture.
// SPEC frame: x along desk wall from lattice wall, y from storefront glass (0)
// to desk wall (6.64), z up.
// ============================================================================
#define RS5_FLOOR 199
const float RS5_D=6.64, RS5_W=6.2, RS5_FIELD=3.12, RS5_SOFFIT=3.0;

float rs5_slatWall2(vec2 q){ // 2D distance to the slat partition centre line
  vec2 P[6]=vec2[6](vec2(6.2,4.64),vec2(5.4,4.2),vec2(4.5,3.72),vec2(3.55,3.22),vec2(2.63,2.76),vec2(2.1,2.45));
  float d=1e9; for(int i=0;i<5;i++) d=min(d,sdSeg2(q,P[i],P[i+1])); return d; }
float rs5_bench2(vec2 q){
  vec2 P[7]=vec2[7](vec2(1.59,2.5),vec2(1.72,2.66),vec2(2.05,2.92),vec2(2.42,3.16),vec2(2.93,3.39),vec2(3.36,3.6),vec2(3.54,3.68));
  vec2 off=vec2(0.47,-0.88)*0.21; float d=1e9; for(int i=0;i<6;i++) d=min(d,sdSeg2(q,P[i]+off,P[i+1]+off)); return d-0.21; }
bool rs5_carpet(vec2 q){ // desk side of the carpet edge polyline
  vec2 P[8]=vec2[8](vec2(0.0,3.13),vec2(1.98,4.02),vec2(3.06,4.5),vec2(3.96,4.91),vec2(4.78,5.28),vec2(5.17,5.66),vec2(5.3,6.1),vec2(5.3,6.64));
  for(int i=0;i<7;i++){ if(q.x>=P[i].x && q.x<=P[i+1].x+1e-3){ if(P[i+1].x-P[i].x<1e-3) return q.x<P[i].x; float t=(q.x-P[i].x)/(P[i+1].x-P[i].x); return q.y>mix(P[i].y,P[i+1].y,t); } }
  return false; }

void map_room_s5(vec3 p, inout vec2 res){
  // floor + ceiling field
  #ifndef RB_NO_FLOOR
  addObj(res, p.z+0.1, float(RS5_FLOOR));            // floor slab top at z=0 (half-space below)
  #endif
  #ifndef RB_NO_CEILING
  addObj(res, RS5_FIELD-p.z, float(M_ACOUSTIC));     // ceiling field (half-space above)
  #endif
  // soffit band along the desk wall and lattice wall
  #ifndef RB_NO_SOFFIT
  float sof=min(sdBox(p-vec3(RS5_W*0.5,RS5_D-0.2,3.06),vec3(RS5_W*0.5+0.1,0.2,0.06)), sdBox(p-vec3(0.2,RS5_D*0.5,3.06),vec3(0.2,RS5_D*0.5,0.06)));
  addObj(res, sof, float(M_DRYWALL));
  #endif
  // lattice wall (stone face 0.1 behind the x=0 base line), desk wall, end wall
  #ifndef RB_NO_LATTICE_WALL
  addObj(res, sdBox(p-vec3(-0.2,RS5_D*0.5,1.6),vec3(0.1,RS5_D*0.5+0.2,1.7)), float(M_STONE_FLAT));
  #endif
  #ifndef RB_NO_DESK_WALL
  addObj(res, sdBox(p-vec3(RS5_W*0.5,RS5_D+0.1,1.6),vec3(RS5_W*0.5+0.3,0.1,1.7)), float(M_STONE_FLAT));
  #endif
  #ifndef RB_NO_END_WALL
  addObj(res, sdBox(p-vec3(RS5_W+0.1,5.64,1.6),vec3(0.1,1.1,1.7)), float(W_OAK_SLAT));
  #endif
  // slat partition, 0.2 thick, floor to soffit
  #ifndef RB_NO_SLAT_WALL
  if(opExtrude(rs5_slatWall2(p.xy)-0.12, p.z-1.55, 1.6) < res.x){
    vec2 P[6]=vec2[6](vec2(6.2,4.64),vec2(5.4,4.2),vec2(4.5,3.72),vec2(3.55,3.22),vec2(2.63,2.76),vec2(2.1,2.45));
    float d=1e9, sAcc=0.0, sBest=0.0, side=1.0;
    for(int i=0;i<5;i++){ vec2 a=P[i], b=P[i+1], ba=b-a; float L=length(ba); float h=clamp(dot(p.xy-a,ba)/(L*L),0.0,1.0);
      float di=length(p.xy-a-ba*h); if(di<d){ d=di; sBest=sAcc+h*L; side=sign(ba.x*(p.y-a.y)-ba.y*(p.x-a.x)); } sAcc+=L; }
    float o=d*side;   // signed offset from centre line
    addObj(res, opExtrude(abs(o)-0.06, p.z-1.5, 1.5), float(W_FELT_BACK));
    float k; float ls=opRepLim(sBest, 0.06, 0.0, 120.0, k);
    float slat=sdBox(vec3(ls, abs(o)-0.0725, p.z-1.5), vec3(0.02, 0.0125, 1.5));
    addObj(res, slat*0.9, float(WOODS_SLAT_ID(int(k))));
  }
  #endif
  // bench (black top, oak body)
  #ifndef RB_NO_BENCH
  float bb=rs5_bench2(p.xy);
  addObj(res, opExtrude(bb, p.z-0.21, 0.21), float(W_OAK_CABINET));
  addObj(res, opExtrude(bb+0.01, p.z-0.435, 0.015), float(W_BENCH_TOP));
  #endif
  // storefront: glass y=0 from x=0..1.97, mullions, 45deg return
  #ifndef RB_NO_STOREFRONT
  addObj(res, sdBox(p-vec3(1.0,0.0,1.5),vec3(0.985,0.006,1.45)), float(M_GLASS));
  addObj(res, sdBox(p-vec3(0.98,0.0,1.5),vec3(0.025,0.05,1.5)), float(M_METAL_BLACK));
  addObj(res, sdBox(p-vec3(1.0,0.0,2.97),vec3(1.0,0.05,0.03)), float(M_METAL_BLACK));
  { vec3 q=p-vec3(1.97,0.0,1.5); q.xy=rot2(-PI*0.25)*q.xy; addObj(res, sdBox(q-vec3(1.4,0,0),vec3(1.4,0.006,1.45)), float(M_GLASS)); }
  #endif
  // desks
  #ifndef RB_NO_DESKS
  for(int i=0;i<3;i++){ float cx=0.18+0.775+1.55*float(i);
    addObj(res, sdBox(p-vec3(cx,6.31,0.725),vec3(0.77,0.33,0.015)), float(W_WALNUT_DESK));
    addObj(res, sdBox(p-vec3(cx,6.31,0.36),vec3(0.75,0.31,0.35))+0.0, float(W_WALNUT_DESK)); }
  #endif
  // prints
  #ifndef RB_NO_PRINTS
  for(int i=0;i<3;i++){ float cx=i==0?0.89:(i==1?2.49:4.02);
    addObj(res, sdBox(p-vec3(cx,6.62,1.59),vec3(0.385,0.02,0.385)), float(M_METAL_BLACK));
    addObj(res, sdBox(p-vec3(cx,6.60,1.59),vec3(0.36,0.01,0.36)), float(M_PAPER)); }
  #endif
  // credenza on the end wall
  #ifndef RB_NO_CREDENZA
  addObj(res, sdBox(p-vec3(5.925,5.67,0.47),vec3(0.275,0.97,0.37)), float(W_OAK_CABINET));
  addObj(res, sdBox(p-vec3(5.95,5.67,0.05),vec3(0.24,0.95,0.05)), float(W_BASE_BLACK));
  addObj(res, sdBox(p-vec3(5.92,5.67,0.855),vec3(0.285,0.975,0.015)), float(M_QUARTZ));
  #endif
}

bool mat_room_s5(int id, vec3 p, inout Mat m){
  if(id==RS5_FLOOR){ return mat_woods(rs5_carpet(p.xy)?W_CARPET_GREY:W_LVP_FLOOR, p, m); }
  return false;
}
