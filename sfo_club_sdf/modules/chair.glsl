// ============================================================================
// S6  chair — aluminium-group-style management chairs (ids 500..599)
// ----------------------------------------------------------------------------
// Reusable:   float chair_sdf(vec3 pLocal, float seed, out float matId)
//             float chair_sdf_pose(vec3 pLocal, float seed, float swivel, float tiltRad, out float matId)
//             bool  chair_shadeLocal(int id, vec3 pWorld, vec3 qUpper, inout Mat m)   shading for a chair anywhere;
//             vec3  chair_upperFrame(vec3 pLocal, float swivel, float tiltRad)       -> qUpper (S18)
//             #define SDF_NO_ROOM in a scene to get the functions without the six SFO chairs
// Chair-local frame (same as the Blender asset sfo_club/lib/chair.py): metres, Z up, origin on the floor
// under the column, the chair FACES -Y.  Seat top 0.46 at front-centre, back roll top 0.93.
// Parts: welted padded leather sling swept along a line-arc-line side profile (sag across the width,
// cushions puffing between fused welts), I-beam polished side rails in the same sweep, padded top and front
// rolls, chrome back bow, closed loop arms with pads and yokes, under-seat spider, black mechanism + knob,
// gas lift, cast hub, 5 tapered legs (polar repetition), twin-wheel casters with per-caster swivel.
// Room placement (6 chairs, as in IMG_4964/4965) lives in map_chair().
// ============================================================================
#define CHAIR_LEATHER   500   // stitched sling (welts + stitch rows in the material)
#define CHAIR_HIDE      501   // rolls + arm pads (plain leather)
#define CHAIR_ALU       502   // polished cast aluminium (rails, arms, bow, legs, hub, hoods)
#define CHAIR_PLASTIC   503   // black mechanism, caster bodies
#define CHAIR_CHROME    504   // gas-lift piston
#define CHAIR_TREAD     505   // caster wheel tread

// ---- side profile of the sling (y,z), from chair.py's control points, as line + fillet arc + line
const vec2  CHAIR_A   = vec2(-0.236, 0.466);              // seat front (s = 0)
const vec2  CHAIR_T1  = vec2(0.99903158, -0.04399880);    // seat tangent (towards the back)
const float CHAIR_L1  = 0.38276767;
const vec2  CHAIR_C   = vec2(0.14881692, 0.50410542);     // crease arc centre (sitter side)
const float CHAIR_R   = 0.055;
const float CHAIR_A0  = -1.61480934, CHAIR_A1 = -0.18444664;
const float CHAIR_LA  = 0.07866995;
const vec2  CHAIR_P2  = vec2(0.20288401, 0.49401828);     // back start
const vec2  CHAIR_T2  = vec2(0.18340259, 0.98303789);     // back tangent (up)
const float CHAIR_L2  = 0.41502136;
const float CHAIR_LS  = 0.87645898;                       // total sling length
const float CHAIR_HW  = 0.228;                            // sling half width
const float CHAIR_RX  = 0.2335;                           // rail centre x
const float CHAIR_PITCH = 0.05, CHAIR_S0 = 0.03;          // welt pitch / first welt
const vec3  CHAIR_PIVOT = vec3(0.0, 0.03, 0.395);         // tilt pivot (mechanism)

// N = away from the sitter (down on the seat, backwards on the back)
vec2 chair_nrm(vec2 t){ return vec2(t.y, -t.x); }

// Nearest point on the profile for 2D point q=(y,z): returns (s, h, ov, dist)
//   s  arc length of the clamped nearest point, h signed offset along N, ov overshoot past the ends
vec4 chair_prof(vec2 q){
  // seat line
  vec2 d=q-CHAIR_A; float t=dot(d,CHAIR_T1); float tc=clamp(t,0.0,CHAIR_L1);
  float h=dot(d,chair_nrm(CHAIR_T1)); vec4 best=vec4(tc, h, t-tc, length(vec2(t-tc,h)));
  // back line
  d=q-CHAIR_P2; t=dot(d,CHAIR_T2); tc=clamp(t,0.0,CHAIR_L2); h=dot(d,chair_nrm(CHAIR_T2));
  float dd=length(vec2(t-tc,h)); if(dd<best.w) best=vec4(CHAIR_L1+CHAIR_LA+tc, h, t-tc, dd);
  // crease arc
  vec2 c=q-CHAIR_C; float a=clamp(atan(c.y,c.x), CHAIR_A0, CHAIR_A1);
  vec2 pa=CHAIR_C+CHAIR_R*vec2(cos(a),sin(a)); dd=length(q-pa);
  if(dd<best.w) best=vec4(CHAIR_L1+CHAIR_R*(a-CHAIR_A0), length(c)-CHAIR_R, 0.0, dd);
  return best;
}
// point + tangent of the profile at arc length s
void chair_frame(float s, out vec2 P, out vec2 T){
  if(s<CHAIR_L1){ P=CHAIR_A+CHAIR_T1*s; T=CHAIR_T1; }
  else if(s<CHAIR_L1+CHAIR_LA){ float a=CHAIR_A0+(s-CHAIR_L1)/CHAIR_R; P=CHAIR_C+CHAIR_R*vec2(cos(a),sin(a)); T=vec2(-sin(a),cos(a)); }
  else { P=CHAIR_P2+CHAIR_T2*(s-CHAIR_L1-CHAIR_LA); T=CHAIR_T2; }
}
// local coords (along T, along N) of q in the frame at s
vec2 chair_tn(vec2 q, float s){ vec2 P,T; chair_frame(s,P,T); vec2 d=q-P; return vec2(dot(d,T), dot(d,chair_nrm(T))); }
// same, specialised for a constant s on the back line / at the seat front (no branches)
vec2 chair_tnBack(vec2 q, float s){ vec2 d=q-CHAIR_P2-CHAIR_T2*(s-CHAIR_L1-CHAIR_LA); return vec2(dot(d,CHAIR_T2), dot(d,chair_nrm(CHAIR_T2))); }
vec2 chair_tnFront(vec2 q){ vec2 d=q-CHAIR_A; return vec2(dot(d,CHAIR_T1), dot(d,chair_nrm(CHAIR_T1))); }

// welt field: distance (m, along the sling) to the nearest welt seam
float chair_weltDist(float s){ float f=(s-CHAIR_S0)/CHAIR_PITCH; return abs(fract(f+0.5)-0.5)*CHAIR_PITCH; }

float chair_ext(float d2, float dx){ vec2 w=vec2(d2,dx); return min(max(w.x,w.y),0.0)+length(max(w,0.0)); }
float chair_rbox2(vec2 p, vec2 b, float r){ return sdBox2(p, b-r)-r; }

// ---------------- the upper part (sling, rails, rolls, bow, arms, spider, mechanism) ----------------
// q: upper-part frame (after swivel and tilt are undone)
void chair_upper(vec3 q, inout float d, inout float mid){
  vec4 pr=chair_prof(q.yz); float s=pr.x, h=pr.y, ov=pr.z;
  float ax=abs(q.x);
  // gate for sling + rails: everything lies within 0.035 of the profile (yz) and |x| < 0.245
  float gsr=max(pr.w-0.035, ax-0.245);
  if(gsr>0.01) d=min(d,gsr);
  else {
  // --- sling: thin padded shell with sag + cushions between welts
  {
    float e=max(1.0-(ax/CHAIR_HW)*(ax/CHAIR_HW),0.0);
    float ends=clamp(min(s/0.04,(CHAIR_LS-s)/0.05),0.0,1.0);
    float wd=chair_weltDist(s);
    float ph=min(1.0, wd/(CHAIR_PITCH*0.5));
    float cushion=1.0-(1.0-ph)*(1.0-ph)*(1.0-ph);
    float bead=exp(-(wd/0.0016)*(wd/0.0016));
    float ee=pow(e,0.35)*ends;
    float sag=0.012*e*ends + 0.006*sin(PI*clamp(s/CHAIR_L1,0.0,1.0))*e;   // across the width + along the seat
    float puff=0.0055*cushion*ee - 0.0012*bead*ee;
    float hF=sag-0.0028-puff;              // sitter-side face
    float hB=sag+0.0028+0.35*puff;          // rear face
    float sh=sdBox2(vec2(ov, h-0.5*(hF+hB)), vec2(0.0, 0.5*(hB-hF)));
    float ds=chair_ext(sh, ax-CHAIR_HW)*0.75;
    if(ds<d){ d=ds; mid=float(CHAIR_LEATHER); }
  }
  // --- I-beam rails (19 x 34 mm, 5 mm flanges, 6.5 mm web), trimmed to s in [0.012, LS-0.035]
  float xr=ax-CHAIR_RX;
  {
    float fl=sdBox2(vec2(xr, abs(h)-0.0145), vec2(0.0095-0.0008, 0.0025-0.0008))-0.0008;
    float web=sdBox2(vec2(xr, h), vec2(0.00325, 0.0165));
    float sec=min(fl, web);
    float sr=s+ov; float lim=abs(sr-0.5*(0.012+CHAIR_LS-0.035))-0.5*(CHAIR_LS-0.035-0.012);
    float dr=chair_ext(sec, lim);
    if(dr<d){ d=dr; mid=float(CHAIR_ALU); }
  }
  }
  // --- top roll (covers the rail ends) and front roll
  { vec2 tn=chair_tnBack(q.yz, CHAIR_LS);
    float dr=sdRoundBox(vec3(q.x, tn.x+0.022, tn.y-0.004), vec3(0.2475, 0.030, 0.022), 0.016);
    if(dr<d){ d=dr; mid=float(CHAIR_HIDE); }
    tn=chair_tnFront(q.yz);
    dr=sdRoundBox(vec3(q.x, tn.x-0.006, tn.y-0.006), vec3(0.2475, 0.017, 0.015), 0.0145);
    if(dr<d){ d=dr; mid=float(CHAIR_HIDE); }
  }
  // --- chrome back bow 105 mm below the top: flat across, sweeping up into clamp blocks on the rails
  { const float bs=CHAIR_LS-0.105; vec2 tn=chair_tnBack(q.yz, bs);
    float xb=CHAIR_RX+0.002; float u=clamp(ax/xb,0.0,1.0);
    float tc=-0.034*(1.0-u*u*u*u), nc=0.017+0.004+0.012*(1.0-u*u);
    float db=chair_ext(chair_rbox2(vec2(tn.x-tc, tn.y-nc), vec2(0.010,0.00325), 0.003), ax-xb)*0.6;
    float blk=sdRoundBox(vec3(ax-CHAIR_RX, tn.x, tn.y-0.020), vec3(0.0105,0.016,0.004), 0.002);
    db=min(db,blk);
    if(db<d){ d=db; mid=float(CHAIR_ALU); }
  }
  // --- loop arms + pads + yokes
  { const float axm=0.2775; float xa=ax-axm;
    float ga=sdBox(vec3(xa, q.y-0.0, q.z-0.565), vec3(0.03,0.215,0.125));
    if(ga>0.01) d=min(d,ga);
    else {
      vec2 c=q.yz-vec2(0.0265,0.5505);
      float loop2=abs(chair_rbox2(c, vec2(0.1785,0.0955), 0.05))-0.012;
      float da=chair_ext(loop2+0.004, abs(xa)-0.0065+0.004)-0.004;
      if(da<d){ d=da; mid=float(CHAIR_ALU); }
      float dp=sdRoundBox(vec3(xa, q.y+0.05, q.z-0.669), vec3(0.024,0.125,0.011), 0.009);
      if(dp<d){ d=dp; mid=float(CHAIR_HIDE); }
      // yokes from the rail flange out to the loop
      float x0=CHAIR_RX+0.0095-0.002, x1=axm-0.004; float xm=0.5*(x0+x1), xh=0.5*(x1-x0);
      float dy=min(sdRoundBox(vec3(ax-xm, q.y-0.213, q.z-0.56), vec3(xh,0.013,0.011), 0.003),
                   sdRoundBox(vec3(ax-xm, q.y-0.172, q.z-0.467), vec3(xh,0.013,0.011), 0.003));
      if(dy<d){ d=dy; mid=float(CHAIR_ALU); }
    }
  }
  // --- under-seat spider, drop links, mechanism, knob, lever
  float gs=sdBox(vec3(q.x, q.y-0.015, q.z-0.41), vec3(0.25,0.17,0.06));
  if(gs>0.01) d=min(d,gs);
  else {
    float ds=1e9;
    for(int i=0;i<2;i++){ float yb=i==0?-0.10:0.13;
      ds=min(ds, sdRoundBox(vec3(q.x, q.y-yb, q.z-0.419), vec3(CHAIR_RX+0.004,0.015,0.011), 0.003));
      ds=min(ds, sdRoundBox(vec3(ax-CHAIR_RX, q.y-yb, q.z-0.432), vec3(0.006,0.012,0.014), 0.002)); }
    ds=min(ds, sdRoundBox(vec3(q.x, q.y-0.015, q.z-0.411), vec3(0.028,0.13,0.011), 0.003));
    if(ds<d){ d=ds; mid=float(CHAIR_ALU); }
    float dm=sdRoundBox(vec3(q.x, q.y-0.025, q.z-0.387), vec3(0.062,0.095,0.015), 0.004);
    dm=min(dm, sdRoundCylZ(vec3(q.y, q.z-0.384, q.x-0.09).xyz*vec3(1,1,1), 0.0135, 0.035, 0.003));
    dm=min(dm, sdRoundCylZ(vec3(q.y, q.z-0.384, q.x-0.13), 0.022, 0.009, 0.004));
    if(dm<d){ d=dm; mid=float(CHAIR_PLASTIC); }
    float dl=sdCapsule(q, vec3(-0.05,-0.02,0.388), vec3(-0.12,-0.02,0.388), 0.006);
    if(dl<d){ d=dl; mid=float(CHAIR_ALU); }
  }
}

// ---------------- the base (column, hub, legs, casters): stays on the floor ----------------
void chair_base(vec3 p, float seed, float baseRot, inout float d, inout float mid){
  float r=length(p.xy);
  // gas lift piston + cast hub housing
  float gc=max(r-0.05, abs(p.z-0.2)-0.18);
  if(gc>0.01) d=min(d,gc);
  else {
    float dc=sdCylZ(p-vec3(0,0,0.30), 0.0145, 0.075);
    if(dc<d){ d=dc; mid=float(CHAIR_CHROME); }
    float dh=sdCappedConeZ(p-vec3(0,0,0.1085), 0.0235, 0.045, 0.036)-0.003;
    dh=smin(dh, sdCappedConeZ(p-vec3(0,0,0.205), 0.07, 0.027, 0.023), 0.012);
    if(dh<d){ d=dh; mid=float(CHAIR_ALU); }
  }
  // legs by 5-fold polar repetition
  float ang=atan(p.y,p.x)-baseRot+PI*0.5; float sec=TAU/5.0;
  float k=round(ang/sec); float a=k*sec-PI*0.5+baseRot;
  vec3 l=vec3(rot2(-a)*p.xy, p.z);       // l.x along the leg, l.y across
  { const float R=0.33;
    float u=clamp((l.x-0.03)/(R-0.03),0.0,1.0);
    float zc=mix(0.124,0.09,u) - 0.01*u*(1.0-u);
    float hw=0.021*(1.0-0.38*u), hh=0.014*(1.0-0.30*u);
    float sec2=chair_rbox2(vec2(l.y, l.z-zc), vec2(hw,hh), min(hh,0.011)*0.95);
    float dl=chair_ext(sec2, abs(l.x-0.5*(0.03+R+0.004))-0.5*(R+0.004-0.03))*0.85;
    // boss at the tip
    dl=smin(dl, sdRoundCylZ(vec3(l.x-R, l.y, l.z-0.077), 0.0125, 0.013, 0.003), 0.006);
    if(dl<d){ d=dl; mid=float(CHAIR_ALU); }
    // caster: per-caster trailing direction
    float gk=sdBox(vec3(l.x-R, l.y, l.z-0.05), vec3(0.055,0.055,0.05));
    if(gk>0.01) d=min(d,gk);
    else {
      vec3 cp=vec3(l.x-R, l.y, l.z);
      float phi=TAU*ihash2(ivec2(int(seed*977.0), int(k)+11));
      cp.xy=rot2(phi)*cp.xy;                      // x: trailing direction, y: axle direction
      float hood=sdRoundBox(cp-vec3(0.014,0.0,0.049), vec3(0.028,0.0065,0.015), 0.005);
      hood=min(hood, sdRoundCylZ(cp-vec3(0,0,0.064), 0.009, 0.011, 0.002));
      if(hood<d){ d=hood; mid=float(CHAIR_ALU); }
      vec3 w=cp-vec3(0.02,0.0,0.025); w.y=abs(w.y)-0.0125;
      float dw=chair_ext(length(w.xz)-0.025+0.004, abs(w.y)-0.006+0.004)-0.004;
      if(dw<d){ d=dw; mid=float(CHAIR_TREAD); }
      float hubw=chair_ext(length(w.xz)-0.012, abs(cp.y)-0.019);
      if(hubw<d){ d=hubw; mid=float(CHAIR_PLASTIC); }
    }
  }
}

float chair_sdf_pose(vec3 p, float seed, float swivel, float tiltRad, out float matId){
  float d=1e9; matId=float(CHAIR_ALU);
  float baseRot=TAU*0.2*ihash2(ivec2(int(seed*977.0),3));
  if(p.z<0.30) chair_base(p, seed, baseRot, d, matId);
  else { d=min(d, p.z-0.285); float dc=sdCylZ(p-vec3(0,0,0.30), 0.0145, 0.075); if(dc<d){ d=dc; matId=float(CHAIR_CHROME); } }
  // upper: undo swivel, then tilt about the mechanism pivot
  vec3 q=rotZ(p, -swivel);
  if(sdBox(q-vec3(0,0.03,0.67), vec3(0.32,0.30,0.33))<d){
    q-=CHAIR_PIVOT; float c=cos(tiltRad), s=sin(tiltRad);
    q=vec3(q.x, q.y*c-q.z*s, q.y*s+q.z*c)+CHAIR_PIVOT;
    chair_upper(q, d, matId);
  }
  return d;
}
float chair_sdf(vec3 p, float seed, out float matId){
  float sw=(ihash2(ivec2(int(seed*977.0),5))-0.5)*0.3;
  float tl=ihash2(ivec2(int(seed*977.0),7))*0.07;
  return chair_sdf_pose(p, seed, sw, tl, matId);
}

// ---------------- room placement ----------------
// (x, distance from the desk front y=5.98, yaw) as measured for the Blender build from IMG_4964/4965
const int CHAIR_N=6;
vec4 chair_place(int i){ // x, y, rotation (chair -Y faces +Y world), swivel
  vec3 c = i==0?vec3(0.55,0.14,-0.05): i==1?vec3(1.32,0.22,0.10): i==2?vec3(2.25,0.80,-0.20):
           i==3?vec3(2.95,0.15,0.06): i==4?vec3(3.62,0.16,-0.04): vec3(4.42,0.20,0.09);
  return vec4(c.x, 5.98-c.y, PI+c.z, 0.12*((i%2==0)?1.0:-1.0));
}
float chair_tilt(int i){ return i==2?0.07:0.015*float(i%3); }

void map_chair(vec3 p, inout vec2 res){
#ifdef SDF_NO_ROOM
  return;                                // library use: functions only, no SFO placement (S18)
#endif
  if(sdBox(p-vec3(2.5,5.55,0.5), vec3(2.45,0.6,0.5))>res.x) return;
  int z0=min(int(gFoot),0);              // opaque zero: keeps the compiler from unrolling 6 chair copies
  for(int i=z0;i<CHAIR_N;i++){
    vec4 pl=chair_place(i);
    vec3 q=rotZ(p-vec3(pl.xy,0.0), -pl.z);
    float b=sdBox(q-vec3(0,0.02,0.49), vec3(0.37,0.38,0.50));
    if(b>res.x) continue;
    if(b>0.04){ addObj(res, b, float(CHAIR_ALU)); continue; }   // conservative bound, never a hit
    float m; float d=chair_sdf_pose(q, float(i)+1.0, pl.w, chair_tilt(i), m);
    addObj(res, d, m);
  }
}

// ---------------- materials ----------------
// local upper-frame coords of a world point on chair i (for stitch placement)
vec3 chair_upperLocal(vec3 p){
  int bi=0; float bd=1e9;
  for(int i=0;i<CHAIR_N;i++){ vec4 pl=chair_place(i); float dd=length(p.xy-pl.xy); if(dd<bd){bd=dd;bi=i;} }
  vec4 pl=chair_place(bi);
  vec3 q=rotZ(p-vec3(pl.xy,0.0), -pl.z); q=rotZ(q,-pl.w);
  float t=chair_tilt(bi); q-=CHAIR_PIVOT; float c=cos(t), s=sin(t);
  return vec3(q.x, q.y*c-q.z*s, q.y*s+q.z*c)+CHAIR_PIVOT;
}
float chair_leatherH(vec3 p){ // pebble grain height (m)
  vec3 v=voronoi3(p*900.0); return 0.00004*smoothstep(0.0,0.6,v.y-v.x) + 0.00002*vnoise(p*2500.0);
}
// Upper-frame point (the frame chair_upper() and the stitches use) of a point q in chair_sdf_pose's frame,
// for a chair posed with (swivel, tiltRad).  Use it to shade a chair placed anywhere (S18).
vec3 chair_upperFrame(vec3 q, float swivel, float tiltRad){
  q=rotZ(q,-swivel); q-=CHAIR_PIVOT; float c=cos(tiltRad), s=sin(tiltRad);
  return vec3(q.x, q.y*c-q.z*s, q.y*s+q.z*c)+CHAIR_PIVOT;
}
// Reusable shading: p = world point (grain, creases), qUpper = chair_upperFrame(...) of the same point
// (only CHAIR_LEATHER uses it, for the welt stitches).  mat_chair() calls this with the SFO room chair.
bool chair_shadeLocal(int id, vec3 p, vec3 qUpper, inout Mat m){
  if(id<500 || id>599) return false;
  if(id==CHAIR_LEATHER || id==CHAIR_HIDE){
    m.albedo=srgbHex(0x161515); m.rough=0.42; m.spec=0.045;
    float lod=smoothstep(0.004,0.0008,gFoot);
    // soft creases (large scale) + pebble grain (fades with footprint)
    float cr=fbm(p*vec3(18.0,18.0,60.0),3);
    m.rough=mix(0.36,0.5,cr);
    m.albedo*=0.9+0.2*vnoise(p*40.0);
    if(lod>0.0){
      vec2 e=vec2(0.0003,0.0);
      float h0=chair_leatherH(p);
      vec3 g=vec3(chair_leatherH(p+e.xyy)-h0, chair_leatherH(p+e.yxy)-h0, chair_leatherH(p+e.yyx)-h0)/e.x;
      m.n=perturbN(m.n, g*lod);
    }
    if(id==CHAIR_LEATHER){
      vec3 q=qUpper; vec4 pr=chair_prof(q.yz);
      float wd=chair_weltDist(pr.x);
      float st=smoothstep(0.0005,0.0002,abs(wd-0.0042));
      float dash=smoothstep(-0.2,0.4,sin(q.x*TAU/0.0042));
      float k=st*dash*smoothstep(0.003,0.001,gFoot);
      m.albedo=mix(m.albedo, srgbHex(0x1e1d1c), k); m.rough=mix(m.rough,0.3,k);
      // the welt seam itself reads as a fine dark crease
      m.albedo*=1.0-0.5*smoothstep(0.0012,0.0,wd)*smoothstep(0.004,0.001,gFoot);
    }
    if(id==CHAIR_HIDE) m.rough=mix(0.32,0.45,cr);
  }
  else if(id==CHAIR_ALU){
    // polished cast aluminium: slight casting waviness, tiny polishing streaks
    m.albedo=vec3(0.913,0.921,0.924); m.metal=1.0;
    float w=vnoise(p*120.0);
    m.rough=0.07+0.05*w;
    vec2 e=vec2(0.002,0.0); float h0=vnoise(p*60.0);
    vec3 g=vec3(vnoise((p+e.xyy)*60.0)-h0, vnoise((p+e.yxy)*60.0)-h0, vnoise((p+e.yyx)*60.0)-h0)/e.x;
    m.n=perturbN(m.n, g*0.00025);
  }
  else if(id==CHAIR_PLASTIC){ m.albedo=srgbHex(0x141414); m.rough=0.5; m.spec=0.04; }
  else if(id==CHAIR_CHROME){ m.albedo=vec3(0.95,0.95,0.96); m.metal=1.0; m.rough=0.04; }
  else if(id==CHAIR_TREAD){ m.albedo=srgbHex(0x101010); m.rough=0.65; m.spec=0.035; }
  else return false;
  return true;
}
bool mat_chair(int id, vec3 p, inout Mat m){
  if(id<500 || id>599) return false;
  return chair_shadeLocal(id, p, id==CHAIR_LEATHER ? chair_upperLocal(p) : p, m);
}
