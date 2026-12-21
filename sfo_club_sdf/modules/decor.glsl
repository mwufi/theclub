// ============================================================================
// S9 decor: plants, shelf dressing and props.   ids 700..799 (plants + decor), 1000..1099 (props)
//
// Reusable parametric pieces (all take a LOCAL point, z up, origin at the object's base centre):
//   vec2  decor_fern(vec3 q, float seed, float habit, int n, float faceAz, float best)  q rel. to crown
//   float decor_frond(...)        one arching frond: alternate pinnae repeated along a circular rachis
//   float decor_strands(vec3 q, float seed, float rimR, int n)   string-of-pearls strands over a rim
//   float decor_vase(vec3 q, float seed)         two-piece lobed tulip bowl on a pedestal (0.237 tall)
//   float decor_stones(vec3 q, float seed, int n)  stack of flat pebbles
//   float decor_tumbler(vec3 q, float r, float h, float wall)   hollow glass (votive / water glass)
//   float decor_glassbowl(vec3 q)                thick low bowl with a rolled rim
//   vec2  decor_book(vec3 q, vec3 hs, float coverId)   hardback lying flat, spine at -y
//   vec2  decor_mapframe(vec3 q, vec2 sz, float fw, float dep)   carved relief map in a box frame
//   vec2  decor_laptop(vec3 q, float openDeg)    open laptop, hinge at +y
//   vec2  decor_suitcase(vec3 q, float handleExt)  ribbed hard-shell spinner
//   vec2  decor_backpack(vec3 q)                 soft daypack standing on its base
// Room placement lives in map_decor(); materials in mat_decor().
// ============================================================================

// ---------------- placement (SPEC frame, metres) ----------------
// end-wall shelves: taken from S7's modules/furniture.glsl constants (it must be loaded before this module, as in
// scenes/room.json), so the dressing follows the shelves when the plan is refit. Item centres sit mid-depth.
const float DECOR_SLAT_X = FUR_END_X;                    // end-wall slat face
const float DECOR_TOP_Z  = FUR_SH_Z1;                    // upper shelf top surface
const float DECOR_LOW_Z  = FUR_SH_Z0;                    // lower shelf top surface
const float DECOR_IX     = FUR_END_X-FUR_SH_D*0.5;       // item centre line
const float DECOR_VS = 1.18;                             // vase scale (0.28 m tall, measured in 4972)
const vec3  DECOR_VASE_T = vec3(DECOR_IX, 5.67, DECOR_TOP_Z);   // top shelf vase + upright fern
const vec3  DECOR_VASE_L = vec3(DECOR_IX, 6.30, DECOR_LOW_Z);   // lower shelf vase + boston fern
const vec3  DECOR_STONES = vec3(DECOR_IX, 5.39, DECOR_TOP_Z);
const vec3  DECOR_VOT_A  = vec3(DECOR_SLAT_X-0.05, 6.11, DECOR_TOP_Z);
const vec3  DECOR_VOT_B  = vec3(DECOR_SLAT_X-0.115, 6.03, DECOR_TOP_Z);
const vec3  DECOR_ART    = vec3(DECOR_SLAT_X-0.043, 6.22, DECOR_TOP_Z);   // back-bottom edge of the leaning map frame
const float DECOR_ART_LEAN = 0.085;                      // radians
const vec2  DECOR_ART_SZ = vec2(0.36,0.44);
const vec3  DECOR_BOOKS  = vec3(DECOR_SLAT_X-0.10, 5.88, DECOR_LOW_Z);   // spines overhang the front edge a little
const vec3  DECOR_BOWL   = vec3(DECOR_IX, 5.44, DECOR_LOW_Z);
// props: positions back-projected from IMG_4964 through its solved camera: laptop, water glass and a small
// white dish on the middle desk; suitcase (handle up, top at 0.95) and backpack on the carpet in front of it
const vec3  DECOR_LAP    = vec3(2.08, 6.27, 0.74);
const float DECOR_LAP_R  = 0.05;
const vec3  DECOR_GLASS  = vec3(1.90, 6.15, 0.74);
const vec3  DECOR_DISH   = vec3(2.67, 6.26, 0.74);
const vec3  DECOR_CASE   = vec3(2.92, 5.40, 0.0);
const float DECOR_CASE_R = 0.12;
const vec3  DECOR_PACK   = vec3(2.66, 5.28, 0.0);
const float DECOR_PACK_R = -0.35;

// ---------------- helpers ----------------
#define DECOR_DYN0 int(min(gPixAngle,0.0))   // 0 the compiler can't see: stops unrolling (compile time)
float decor_sdEllipsoid(vec3 p, vec3 r){ float k0=length(p/r); float k1=length(p/(r*r)); return k0*(k0-1.0)/max(k1,1e-6); }
float decor_h(float s, float i){ return hash11(s*13.17+i*1.618+0.37); }
// clockwise rotation of a 2D vector by a
vec2 decor_cw(vec2 v, float a){ float c=cos(a), s=sin(a); return vec2(c*v.x+s*v.y, -s*v.x+c*v.y); }

// ============================================================================
// FERN
// One frond: the rachis is a circular arc in the vertical plane through the crown at azimuth az, leaving
// the crown at elevation elev and bending down over 'bend' radians. Arc length s and the offsets u (radial,
// + = convex/upper side) and w (sideways) form a frond frame in which the pinnae are repeated with cheap
// domain repetition: alternate sides, swept toward the tip, drooping, lanceolate, tapering to base and tip.
// ============================================================================
float decor_frond(vec3 q, float az, float elev, float L, float bend, float pl, float seed, float best, out float part){
  part=0.0;
  vec2 dir=vec2(cos(az),sin(az));
  float a=dot(q.xy,dir), w=dot(q.xy,vec2(-dir.y,dir.x));
  vec2 P=vec2(a,q.z);
  float R=L/bend;
  vec2 t0=vec2(cos(elev),sin(elev)); vec2 nr=vec2(t0.y,-t0.x);
  vec2 C=nr*R; vec2 s0=-nr;
  // bound: sphere round the arc midpoint
  vec2 M=C+R*decor_cw(s0,bend*0.5);
  float bR=2.0*R*sin(bend*0.25)+1.2*pl+0.006;
  float db=length(vec3(P-M,w))-bR;
  if(db>best) return db;
  vec2 v=P-C; float rho=length(v);
  float th=-atan(s0.x*v.y-s0.y*v.x, dot(s0,v));     // clockwise angle from the crown
  float s=th*R, u=rho-R;
  // rachis
  float sc=clamp(s,0.0,L);
  float rr=mix(0.0017,0.0006,sc/L);
  float dr;
  if(s>=0.0 && s<=L) dr=length(vec2(u,w))-rr;
  else { vec2 e=C+R*decor_cw(s0,sc/R); dr=length(vec3(P-e,w))-rr; }
  // pinnae (alternate). cells of SP along s; each pinna sweeps forward so check 4 cells, same side only
  const float SP=0.0078;
  float th_=max(0.00035, 0.2*gFoot);           // leaf half thickness grows with footprint (helps marching)
  float k0=floor(s/SP);
  float dl=1e9;
  float ser=smoothstep(0.003,0.0008,gFoot);   // crenate edge only when it can show
  for(int j=-2;j<=1+DECOR_DYN0;j++){
    float k=k0+float(j);
    float sk=(k+0.5)*SP;
    if(sk<L*0.10 || sk>L*0.985) continue;
    float side=(mod(k,2.0)<0.5)?1.0:-1.0;
    if(side*w<-0.004) continue;
    float tt=sk/L;
    float hk=hash11(seed*3.7+k*0.731);
    float Lp=pl*max(sin(PI*pow(tt,0.72)),0.10)*(0.85+0.3*hk);
    float x=s-sk, y=w*side;
    float xs=x-0.38*y;                                 // sweep toward the tip
    float uu=u+(0.30+0.25*hk)*y*y/Lp + 0.10*abs(xs);   // droop + slight V fold along the midrib
    float Wd=max(0.21*Lp,0.0018);
    float yy=y-Lp*0.5;
    float W2=Wd*(1.0-0.10*ser*abs(sin(y*PI*7.0/Lp)))*(1.0+0.25*smoothstep(Lp*0.3,0.0,y)*step(0.0,xs)); // crenate + auricle
    float d2=(length(vec2(xs/W2,yy/(Lp*0.5)))-1.0)*min(W2,Lp*0.5);
    float dz=abs(uu)-th_;
    float d3=length(max(vec2(d2,dz),0.0))+min(max(d2,dz),0.0);
    dl=min(dl,d3);
  }
  dl*=0.62;
  if(dr<dl){ part=1.0; return dr*0.8; }
  return dl;
}

// Fern: n fronds from a crown of radius ~0.045. habit 0 = boston (arching, spreading),
// 1 = upright (taller, stiffer). faceAz = azimuth the plant faces (fronds avoid the opposite side, i.e. a
// wall behind it). best = current nearest distance (for bounding). Returns (distance, matId).
vec2 decor_fern(vec3 q, float seed, float habit, int n, float faceAz, float best){
  vec2 r=vec2(best,0.0);
  for(int i=DECOR_DYN0;i<n;i++){
    float fi=float(i);
    float h1=decor_h(seed,fi), h2=decor_h(seed+1.0,fi), h3=decor_h(seed+2.0,fi), h4=decor_h(seed+3.0,fi);
    // spread azimuths over the front 290 deg
    float az=faceAz+(fract(fi*0.618034+h1*0.08)-0.5)*5.06;
    float elev=mix(mix(0.30,1.05,h2), mix(0.75,1.38,h2), habit);
    float L=mix(mix(0.18,0.32,h3), mix(0.20,0.37,h3), habit);
    float bend=mix(mix(1.4,2.5,h4), mix(0.8,1.7,h4), habit)*mix(1.0,0.75,1.0-h2);
    float pl=mix(0.029,0.024,habit)*(0.85+0.3*h1);
    float r0=0.010+0.040*h3;
    vec2 ad=vec2(cos(az),sin(az));
    if(abs(dot(q.xy,vec2(-ad.y,ad.x)))-0.085>r.x) continue;     // far to the side of this frond's plane
    vec3 qo=q-vec3(ad,0.0)*r0;
    float part;
    float d=decor_frond(qo, az+(h4-0.5)*0.25, elev, L, bend, pl, seed+fi, r.x, part);
    if(d<r.x) r=vec2(d, part>0.5?710.0:700.0+mod(fi,8.0));
  }
  return r;
}

// Hanging bead strands (string-of-pearls) draped over a pot rim. q relative to rim-top centre.
float decor_strands(vec3 q, float seed, float rimR, int n, float faceAz){
  float d=1e9;
  for(int i=DECOR_DYN0;i<n;i++){
    float fi=float(i);
    float a=faceAz+(fract(fi*0.38197+decor_h(seed,fi)*0.2)-0.5)*4.2;
    vec2 o=vec2(cos(a),sin(a));
    float len=0.10+0.20*decor_h(seed+5.0,fi);
    vec3 A=vec3(o*(rimR+0.003),0.003);
    vec3 B=A+vec3(o*(0.012+0.012*decor_h(seed+7.0,fi)),-len)+vec3(-o.y,o.x,0.0)*(decor_h(seed+9.0,fi)-0.5)*0.03;
    vec3 pa=q-A, ba=B-A; float bl=length(ba);
    float t=clamp(dot(pa,ba)/(bl*bl),0.0,1.0);
    float dc=length(pa-ba*t);
    if(dc>0.012){ d=min(d,dc-0.004); continue; }
    // over-the-rim arc for the top 1.5 cm
    const float SPB=0.0075;
    float sl=t*bl; float cid=floor(sl/SPB);
    vec3 side=normalize(cross(ba,vec3(0,0,1))+vec3(0,0,1e-4));
    vec3 fw=normalize(cross(side,ba));
    for(int j=DECOR_DYN0;j<=1;j++){
      float c=cid+float(j);
      float tc=clamp((c+0.5)*SPB/bl,0.0,1.0);
      float ang=c*2.4+fi;                                          // leaves spiral round the stem
      vec3 off=(side*cos(ang)+fw*sin(ang))*0.0032;
      vec3 bc=A+ba*tc+off;
      vec3 lq=q-bc; vec3 ax=normalize(off);                        // flattened round leaf, edge-on to the stem
      float e=decor_sdEllipsoid(vec3(dot(lq,ax),dot(lq,cross(ax,normalize(ba))),dot(lq,normalize(ba))),vec3(0.0045,0.0016,0.0045)*(1.0-0.3*tc));
      d=min(d,e*0.8);
    }
    d=min(d,dc-0.0005);
  }
  return d;
}

// ============================================================================
// VASE: two-piece ceramic, lobed tulip bowl (9 lobes + finer crinkles) on a rounded pedestal.
// ============================================================================
float decor_vase(vec3 q, float seed){
  float ped=sdCappedConeZ(q-vec3(0.0,0.0,0.0585),0.0465,0.033,0.035)-0.012;
  float neck=sdCylZ(q-vec3(0.0,0.0,0.122),0.021,0.014);
  float th=atan(q.y,q.x);
  float lob=smoothstep(0.13,0.235,q.z);
  float f=1.0+lob*(0.035*cos(9.0*th+seed)+0.012*sin(23.0*th+2.0*seed+q.z*60.0));
  vec3 b=q-vec3(0.0,0.0,0.236); b.xy/=f;
  float outer=decor_sdEllipsoid(b,vec3(0.063,0.063,0.112));
  float inner=decor_sdEllipsoid(b,vec3(0.058,0.058,0.106));
  float bowl=max(max(outer,-inner),b.z);
  return smin(min(ped,neck),bowl,0.008)*0.75;
}

// ============================================================================
// STONES: flattened pebbles with soft contact faces and lateral jitter. base at z = 0.
// ============================================================================
float decor_stones(vec3 q, float seed, int n){
  float d=1e9; float z=0.0;
  for(int i=DECOR_DYN0;i<n;i++){
    float fi=float(i);
    float h=decor_h(seed,fi);
    float rx=0.056*(1.0-0.085*fi)*(0.93+0.1*h), ry=rx*(0.82+0.12*decor_h(seed+1.0,fi)), rz=0.0098*(0.92+0.2*decor_h(seed+2.0,fi));
    float cz=z+rz*0.93;
    vec3 c=vec3((decor_h(seed+3.0,fi)-0.5)*0.009,(decor_h(seed+4.0,fi)-0.5)*0.007,cz);
    vec3 s=rotZ(q-c, h*3.0);
    s.z-=0.0025*(s.x/rx)*(decor_h(seed+5.0,fi)-0.5);       // slight wedge so the stack isn't perfectly level
    float e=decor_sdEllipsoid(s,vec3(rx,ry,rz));
    e+=0.0006*(vnoise(q*90.0+fi*7.0)-0.5);                 // lumpy
    d=smin(d,e,0.0025);
    z=cz+rz*0.93;
  }
  return d*0.85;
}

// hollow glass tumbler, base at z=0, open top
float decor_tumbler(vec3 q, float r, float h, float wall){
  float o=sdRoundCylZ(q-vec3(0.0,0.0,h*0.5),r,h*0.5,0.006);
  float i=sdRoundCylZ(q-vec3(0.0,0.0,h*0.5+0.008),r-wall,h*0.5,0.004);
  return max(o,-i);
}
// small white ceramic bowl, base at z=0
float decor_dish(vec3 q){
  float o=sdCappedConeZ(q-vec3(0.0,0.0,0.018),0.018,0.024,0.047)-0.003;      // small ceramic bowl
  return max(o,-sdCappedConeZ(q-vec3(0.0,0.0,0.024),0.018,0.02,0.044));
}
// thick low glass bowl with a rolled rim, base at z=0 (0.20 dia x 0.045)
float decor_glassbowl(vec3 q){
  float rim=sdTorusZ(q-vec3(0.0,0.0,0.027),0.108,0.022);
  float base=sdRoundCylZ(q-vec3(0.0,0.0,0.008),0.10,0.008,0.004);
  return smin(rim,base,0.02);
}

// ============================================================================
// BOOK: hardback lying flat. q local: x along the spine, y depth (spine at -y), z up; hs = half size.
// ============================================================================
vec2 decor_book(vec3 q, vec3 hs, float coverId){
  const float bt=0.0012;
  float boards=sdRoundBox(vec3(q.xy, abs(q.z)-(hs.z-bt)), vec3(hs.x,hs.y,bt), 0.0008);
  float sr=min(hs.z,0.005);
  float spine=sdRoundBox(q-vec3(0.0,-hs.y+sr,0.0), vec3(hs.x,sr,hs.z), sr*0.95);
  float pages=sdBox(q-vec3(0.0,0.0015,0.0), vec3(hs.x-0.003,hs.y-0.0045,hs.z-bt*1.4));
  float cov=min(boards,spine);
  return cov<pages ? vec2(cov,coverId) : vec2(pages,728.0);
}
// world -> book local for book i of the lower-shelf stack. spine faces the room (-x).
vec3 decor_bookLocal(int i, vec3 p, out vec3 hs, out float cid){
  vec3 H[4]=vec3[4](vec3(0.160,0.098,0.0125), vec3(0.168,0.104,0.0150), vec3(0.158,0.095,0.0130), vec3(0.150,0.09,0.011));
  float A[4]=float[4](0.012,-0.02,0.025,-0.035);
  float O[4]=float[4](0.004,-0.008,0.006,0.0);
  float z=0.0; for(int k=0;k<4;k++){ if(k==i) break; z+=2.0*H[k].z; }
  hs=H[i]; cid=724.0+float(i);
  vec3 d=p-(DECOR_BOOKS+vec3(-0.004*float(i),O[i],z+hs.z));
  d=rotZ(d,-A[i]);
  return vec3(d.y,d.x,d.z);     // local x = world y, local y = world x (toward the wall)
}

// ============================================================================
// MAP FRAME: carved bay map in a black box frame. q local: x across, y up the face, z out of the face;
// origin = bottom-centre of the back. Land is a terraced cork relief over flat dark water.
// ============================================================================
float decor_land(vec2 uv){   // uv in [-1,1]^2, >0 = land, larger = higher terrace. a bay: water channel
  vec2 w=uv*vec2(3.0,2.2)+7.3;                  // running top to bottom, widening north, with a peninsula
  float n=0.62*vnoise2(w)+0.38*vnoise2(w*2.3+1.7)-0.5;
  float c=-0.05+0.28*sin(1.4*uv.y+0.4);
  float wd=0.30+0.18*uv.y+0.08*sin(uv.y*7.0);
  float l=abs(uv.x-c)-wd;
  l=min(l, length((uv-vec2(0.45,0.55))*vec2(1.0,0.6))-0.22);    // north-east inlet
  return l+0.32*n;
}
float decor_terrace(float l){ return 0.0011*smoothstep(0.0,0.012,l)+0.0008*smoothstep(0.10,0.112,l)+0.0006*smoothstep(0.22,0.232,l); }
vec2 decor_mapframe(vec3 q, vec2 sz, float fw, float dep){
  vec3 c=q-vec3(0.0,sz.y*0.5,dep*0.5);
  float outer=sdRoundBox(c,vec3(sz*0.5,dep*0.5),0.0015);
  float panelZ=dep*0.35;
  vec2 win=sz*0.5-fw;
  float hole=max(sdBox2(c.xy,win), panelZ-q.z);
  float frame=max(outer,-hole);
  vec2 r=vec2(frame,730.0);
  // relief panel inside the window
  {
    vec2 uv=c.xy/win;
    float h=decor_terrace(decor_land(uv))*smoothstep(0.004,0.0012,gFoot);
    float pd=max(sdBox2(c.xy,win), max(q.z-(panelZ+h),-q.z))*0.6;
    if(pd<r.x) r=vec2(pd,731.0);
  }
  return r;
}
vec3 decor_artLocal(vec3 p){
  vec3 d=p-DECOR_ART;
  vec3 up=vec3(sin(DECOR_ART_LEAN),0.0,cos(DECOR_ART_LEAN)), nrm=vec3(-cos(DECOR_ART_LEAN),0.0,sin(DECOR_ART_LEAN));
  return vec3(d.y, dot(d,up), dot(d,nrm));
}

// ============================================================================
// LAPTOP: q local: x right, y toward the hinge, z up; origin = centre of the base footprint.
// ============================================================================
const vec3 DECOR_LB=vec3(0.156,0.1105,0.0078);
vec3 decor_lidLocal(vec3 q, float openDeg){
  float tb=radians(openDeg-90.0);
  vec3 d=q-vec3(0.0,DECOR_LB.y-0.004,2.0*DECOR_LB.z);
  vec3 up=vec3(0.0,sin(tb),cos(tb)), nrm=vec3(0.0,-cos(tb),sin(tb));
  return vec3(d.x,dot(d,up),dot(d,nrm));
}
vec2 decor_laptop(vec3 q, float openDeg){
  vec3 B=DECOR_LB;
  float base=sdRoundBox(q-vec3(0.0,0.0,B.z),B,0.004);
  float well=sdBox(q-vec3(0.0,0.036,2.0*B.z),vec3(0.128,0.054,0.0007));
  float tp=sdBox(q-vec3(0.0,-0.072,2.0*B.z),vec3(0.062,0.034,0.00025));
  base=max(base,-min(well,tp));
  vec2 r=vec2(base,1000.0);
  if(gFoot<0.004){
    vec3 k=q-vec3(0.0,0.036,2.0*B.z-0.0007);
    float kx=k.x-0.0192*clamp(round(k.x/0.0192),-6.0,6.0);
    float ky=k.y-0.0178*(clamp(round(k.y/0.0178-0.5),-3.0,2.0)+0.5);
    float key=sdRoundBox(vec3(kx,ky,k.z-0.00055),vec3(0.0080,0.0074,0.00045),0.001);
    if(key<r.x) r=vec2(key,1001.0);
  }
  vec3 l=decor_lidLocal(q,openDeg);
  float lid=sdRoundBox(l-vec3(0.0,0.1105,-0.0031),vec3(0.156,0.1105,0.0031),0.0025);
  if(lid<r.x) r=vec2(lid,1000.0);
  return r;
}

// ============================================================================
// SUITCASE: ribbed hard-shell carry-on on 4 spinner wheels; q local: x width, y depth, z up; origin floor.
// ============================================================================
vec2 decor_suitcase(vec3 q, float handleExt){
  const vec3 S=vec3(0.18,0.115,0.245); const float Z0=0.062;
  vec3 c=q-vec3(0.0,0.0,Z0+S.z);
  float sh=sdRoundBox(c,S,0.035);
  vec2 r=vec2(1e9,1020.0);
  if(sh<0.02){
    float face=smoothstep(S.y-0.03,S.y,abs(c.y))*(1.0-smoothstep(S.x-0.06,S.x-0.025,abs(c.x)))*(1.0-smoothstep(S.z-0.06,S.z-0.025,abs(c.z)));
    sh+=0.0022*face*(0.5-0.5*cos(TAU*c.x/0.068));
    sh=max(sh,-max(abs(c.y+0.012)-0.0025,-sh-0.004));     // zip seam all round
  }
  r=vec2(sh*0.85,1020.0);
  float top=Z0+2.0*S.z;
  // telescoping handle (back side) + grip + housing
  float tubes=sdBox(vec3(abs(q.x)-0.095,q.y-(S.y-0.03),q.z-(top+handleExt*0.5)),vec3(0.0075,0.011,handleExt*0.5));
  if(tubes<r.x) r=vec2(tubes,1023.0);
  float grip=sdRoundBox(q-vec3(0.0,S.y-0.03,top+handleExt+0.012),vec3(0.112,0.016,0.012),0.008);
  float hous=sdRoundBox(q-vec3(0.0,S.y-0.03,top-0.002),vec3(0.12,0.021,0.008),0.006);
  float carry=sdRoundBox(q-vec3(0.0,-0.02,top+0.012),vec3(0.07,0.012,0.006),0.005);
  carry=max(carry,-sdBox(q-vec3(0.0,-0.02,top+0.004),vec3(0.055,0.03,0.006)));
  float blk=min(min(grip,hous),carry);
  if(blk<r.x) r=vec2(blk,1021.0);
  // spinner wheels
  vec3 w=vec3(abs(q.x)-0.145,abs(q.y)-0.078,q.z);
  float hs=sdRoundBox(w-vec3(0.0,0.0,0.057),vec3(0.024,0.02,0.009),0.006);
  if(hs<r.x) r=vec2(hs,1021.0);
  float wh=opExtrude(length(w.yz-vec2(0.0,0.026))-0.026, abs(w.x)-0.0095, 0.0055);
  if(wh<r.x) r=vec2(wh,1022.0);
  return r;
}

// ============================================================================
// BACKPACK: soft daypack standing on its base, back panel at -y; q local, origin floor centre.
// ============================================================================
vec2 decor_backpack(vec3 q){
  float tz=clamp(q.z/0.46,0.0,1.0);
  float sx=1.0-0.24*tz, sy=1.0-0.18*tz;                 // tapers toward the top
  vec3 b=vec3(q.x/sx,q.y/sy,q.z);
  float body=sdRoundBox(b-vec3(0.0,0.0,0.225),vec3(0.095,0.03,0.17),0.055);
  float bulge=decor_sdEllipsoid(b-vec3(0.0,0.014,0.215),vec3(0.135,0.078,0.235))*0.8;
  body=smin(body,bulge,0.03);
  float pocket=sdRoundBox(b-vec3(0.0,0.07,0.135),vec3(0.08,0.014,0.08),0.025);
  body=smin(body,pocket,0.008)*0.74;
  body=max(body,-max(abs(b.y-0.03)-0.0015,-body-0.003));   // main zip seam
  body+=0.0015*(vnoise(q*28.0)-0.5);                       // soft fabric wrinkles
  body=max(body,-q.z);
  vec2 r=vec2(body,1030.0);
  // shoulder straps slumped down the back panel, grab handle loop on top
  float zc=clamp(q.z,0.06,0.38);
  float yc=-0.075-0.02*sin(PI*(zc-0.06)/0.32);
  float strap=sdBox(vec3(abs(q.x)-0.055-0.012*(q.z-0.06)/0.32,q.y-yc,q.z-0.22),vec3(0.024,0.005,0.16))*0.8;
  vec2 hp=vec2(length(vec2(q.x,q.z-0.43))-0.03,q.y+0.01);
  float handle=max(length(hp)-0.006,0.435-q.z);
  float st=min(strap,handle);
  if(st<r.x) r=vec2(st,1031.0);
  return r;
}

// ============================================================================
// room placement
// ============================================================================
void map_decor(vec3 p, inout vec2 res){
  // ---- end-wall shelves ----
  if(sdBox(p-vec3(DECOR_SLAT_X-0.33,5.88,0.5*(DECOR_LOW_Z+DECOR_TOP_Z)+0.2),vec3(0.33,0.80,0.5*(DECOR_TOP_Z-DECOR_LOW_Z)+0.66))<res.x){
    // the two stacked vases with ferns (one loop body so the fern code is compiled once)
    for(int k=DECOR_DYN0;k<2;k++){
      bool top=k==0;
      vec3 q=p-(top?DECOR_VASE_T:DECOR_VASE_L);
      if(sdBox(q-vec3(0.0,0.0,top?0.33:0.235),vec3(0.42,0.46,top?0.33:0.235))<res.x){
        addObj(res,decor_vase(q/DECOR_VS,top?1.3:4.1)*DECOR_VS,720.0);
        addObj(res,sdCylZ(q-vec3(0.0,0.0,0.222*DECOR_VS),0.05*DECOR_VS,0.004),713.0);
        float clip=max(p.x-(DECOR_SLAT_X-0.004), top?-1.0:p.z-(DECOR_TOP_Z-0.045));
        vec2 f=decor_fern(q-vec3(0.0,0.0,0.226*DECOR_VS),top?4.0:11.0,top?1.0:0.0,top?44:50,PI,res.x);
        f.x=max(f.x,clip);
        if(f.x<res.x) res=f;
        addObj(res,max(decor_strands(q-vec3(0.0,0.0,0.236*DECOR_VS),top?4.0:9.0,0.062*DECOR_VS,top?9:10,PI),clip),711.0);
      }
    }
    // top shelf: stones, votives, map frame
    if(sdBox(p-vec3(DECOR_SLAT_X-0.16,5.96,DECOR_TOP_Z+0.24),vec3(0.16,0.66,0.24))<res.x){
      if(sdBox(p-DECOR_STONES-vec3(0.0,0.0,0.05),vec3(0.07,0.07,0.06))<res.x) addObj(res,decor_stones(p-DECOR_STONES,2.0,5),721.0);
      if(sdBox(p-vec3(DECOR_SLAT_X-0.085,6.07,DECOR_TOP_Z+0.065),vec3(0.08,0.09,0.07))<res.x){
        addObj(res,decor_tumbler(p-DECOR_VOT_A,0.036,0.125,0.003),722.0);
        addObj(res,decor_tumbler(p-DECOR_VOT_B,0.035,0.105,0.003),722.0);
      }
      if(sdBox(p-vec3(DECOR_SLAT_X-0.05,DECOR_ART.y,DECOR_TOP_Z+0.22),vec3(0.06,0.19,0.235))<res.x){
        vec2 a=decor_mapframe(decor_artLocal(p),DECOR_ART_SZ,0.024,0.036);
        if(a.x<res.x) res=a;
      }
    }
    // lower shelf: books, amber bowl
    if(sdBox(p-vec3(DECOR_SLAT_X-0.17,5.62,DECOR_LOW_Z+0.05),vec3(0.17,0.46,0.05))<res.x){
      if(sdBox(p-DECOR_BOOKS-vec3(0.0,0.0,0.025),vec3(0.14,0.19,0.03))<res.x){
        for(int i=DECOR_DYN0;i<3;i++){ vec3 hs; float cid; vec3 bq=decor_bookLocal(i,p,hs,cid);
          vec2 b=decor_book(bq,hs,cid); if(b.x<res.x) res=b; }
      }
      if(sdBox(p-DECOR_BOWL-vec3(0.0,0.0,0.026),vec3(0.135,0.135,0.03))<res.x) addObj(res,decor_glassbowl((p-DECOR_BOWL)*vec3(1.55,1.0,1.0))/1.55,723.0);   // oval 0.17 x 0.26
    }
  }
  // ---- left desk: laptop + water glass ----
  if(sdBox(p-vec3(2.28,6.24,0.83),vec3(0.44,0.16,0.10))<res.x){
    vec3 q=rotZ(p-DECOR_LAP,-DECOR_LAP_R);
    vec2 l=decor_laptop(q,112.0); if(l.x<res.x) res=l;
    addObj(res,decor_tumbler(p-DECOR_GLASS,0.034,0.105,0.0022),1010.0);
    addObj(res,decor_dish(p-DECOR_DISH),1011.0);
  }
  // ---- carpet: suitcase + backpack ----
  if(sdBox(p-vec3(2.80,5.38,0.48),vec3(0.38,0.34,0.48))<res.x){
    vec3 q=rotZ(p-DECOR_CASE,-DECOR_CASE_R);
    vec2 s=decor_suitcase(q,0.34); if(s.x<res.x) res=s;
    vec3 b=rotZ(p-DECOR_PACK,-DECOR_PACK_R);
    b.xz=rot2(0.22)*b.xz; b.yz=rot2(-0.08)*b.yz;   // slumps against the suitcase
    vec2 k=decor_backpack(b); if(k.x<res.x) res=k;
  }
}

// ============================================================================
// materials  (glass is thin-walled on purpose: a tumbler is 4 interfaces, which the bounce budget can't afford)
// ============================================================================
bool mat_decor(int id, vec3 p, inout Mat m){
  if(id<700 || (id>799 && id<1000) || id>1099) return false;
  float fine=smoothstep(0.003,0.0006,gFoot);
  if(id>=700 && id<=707){                    // fern pinnae, per-frond tint
    float f=float(id-700);
    vec3 a=srgbHex(0x4f7d27), b=srgbHex(0x7fa83c), c=srgbHex(0x3d6522);
    float t=fract(f*0.37+0.1);
    vec3 col=mix(mix(c,a,smoothstep(0.0,0.5,t)),b,smoothstep(0.5,1.0,t));
    col*=0.85+0.3*vnoise(p*45.0);
    m.albedo=col; m.rough=0.5; m.spec=0.035; m.trans=0.22; m.thin=1.0; m.ior=1.4;
  } else if(id==710){ m.albedo=srgbHex(0x4a6526); m.rough=0.55; }
  else if(id==711){ m.albedo=mix(srgbHex(0x6f8569),srgbHex(0x93a38a),vnoise(p*300.0)); m.rough=0.45; m.spec=0.04; m.trans=0.1; m.thin=1.0; }
  else if(id==713){ m.albedo=srgbHex(0x2b231b)*(0.7+0.6*vnoise(p*400.0)); m.rough=0.95; m.spec=0.02; }
  else if(id==720){                          // matte white glaze with soft grey vertical drips
    vec3 c=(distance(p.xy,DECOR_VASE_T.xy)<distance(p.xy,DECOR_VASE_L.xy))?DECOR_VASE_T:DECOR_VASE_L;
    vec3 d=(p-c)/DECOR_VS; float th=atan(d.y,d.x);
    float drip=smoothstep(0.55,0.85,vnoise2(vec2(th*9.0,d.z*4.0)))*smoothstep(0.24,0.13,d.z)*smoothstep(0.0,0.06,d.z);
    m.albedo=mix(srgbHex(0xefebe3),srgbHex(0xb8b4ab),0.55*drip)*(0.97+0.03*vnoise(p*200.0));
    m.rough=0.42-0.12*drip; m.spec=0.045;
  }
  else if(id==721){                          // honed white stone with pits
    float pit=smoothstep(0.82,0.9,vnoise(p*700.0))*fine;
    m.albedo=srgbHex(0xe6e2da)*(0.94+0.06*fbm(p*80.0,3))*(1.0-0.35*pit); m.rough=0.5+0.3*pit; m.spec=0.04;
  }
  else if(id==722){ m.albedo=vec3(0.80,0.68,0.54); m.rough=0.02; m.trans=1.0; m.ior=1.5; m.thin=1.0; m.spec=0.04; }
  else if(id==723){ m.albedo=vec3(0.90,0.55,0.30); m.rough=0.02; m.trans=1.0; m.ior=1.5; m.thin=1.0; m.spec=0.04; }
  else if(id>=724 && id<=727){               // cloth hardbacks with spine titles
    int i=id-724; vec3 hs; float cid; vec3 q=decor_bookLocal(i,p,hs,cid);
    vec3 C[4]=vec3[4](srgbHex(0xe7e2d6),srgbHex(0xd9ccb0),srgbHex(0xe9e5dc),srgbHex(0xbdb8ab));
    vec3 col=C[i];
    float weave=fine*(0.5+0.5*sin(q.x*9000.0)*sin((q.y+q.z)*9000.0));
    col*=0.95+0.05*weave;
    if(q.y<-hs.y+0.002){                     // spine: title + author blocks
      float x=q.x/hs.x;                       // -1..1
      float ch=floor(q.x/0.0034); float wd=floor(q.x/0.017+hash11(float(i))*3.0);
      float on=step(0.18,hash11(ch*1.7+float(i)*13.0))*step(0.22,hash11(wd*5.3+float(i)));   // letters, word gaps
      float inT=step(-0.80,x)*step(x,0.20)*step(abs(q.z),hs.z*0.22)*on;
      float inA=step(0.45,x)*step(x,0.80)*step(abs(q.z),hs.z*0.14)*on;
      float gap=step(0.3,fract(q.x/0.0034))*step(fract(q.x/0.0034),0.85);
      col=mix(col,srgbHex(0x3a332c),max(inT,inA*0.7)*gap*smoothstep(0.003,0.001,gFoot)*0.85);
    }
    m.albedo=col; m.rough=0.8; m.spec=0.03;
  }
  else if(id==728){ m.albedo=srgbHex(0xeee8da)*(0.9+0.1*mix(0.5,0.5+0.5*sin(p.z*5000.0),fine)); m.rough=0.85; m.spec=0.02; }
  else if(id==730){ m.albedo=srgbHex(0x171513); m.rough=0.55; m.spec=0.04; }
  else if(id==731){                          // relief map: cork land, dark slate water with contour lines
    vec3 q=decor_artLocal(p); vec2 win=DECOR_ART_SZ*0.5-0.024;
    vec2 uv=(q.xy-vec2(0.0,DECOR_ART_SZ.y*0.5))/win;
    float l=decor_land(uv);
    if(l>0.0){
      float fib=fbm(p*vec3(400.0,400.0,400.0),3);
      float edge=1.0-smoothstep(0.0,0.03,abs(fract(l/0.12)-0.0));
      m.albedo=mix(srgbHex(0xb58a5c),srgbHex(0xd2ab7c),fib)*(1.0-0.25*edge*fine); m.rough=0.85; m.spec=0.02;
    } else {
      float cl=smoothstep(0.02,0.0,abs(fract(-l/0.1)-0.5)-0.46)*fine;
      m.albedo=mix(srgbHex(0x24323a),srgbHex(0x3a4c52),0.4*cl+0.2*fbm(p*150.0,2)); m.rough=0.6; m.spec=0.035;
    }
  }
  // ---------- props ----------
  else if(id==1000){                         // laptop aluminium, lid front = black glass + screen
    vec3 q=rotZ(p-DECOR_LAP,-DECOR_LAP_R); vec3 l=decor_lidLocal(q,112.0);
    m.albedo=srgbHex(0x3a3b3f); m.metal=1.0; m.rough=0.3;        // space black
    if(l.z>-0.0012 && l.y>0.0 && l.y<0.221 && abs(l.x)<0.156){
      m.albedo=vec3(0.02); m.metal=0.0; m.rough=0.05; m.spec=0.04;
      if(abs(l.x)<0.143 && l.y>0.014 && l.y<0.207){
        vec2 s=vec2(l.x/0.143,(l.y-0.014)/0.193);   // -1..1, 0..1 (bottom..top)
        vec3 bg=vec3(0.93,0.95,1.0);
        if(s.y>0.93) bg=vec3(0.78,0.80,0.84);
        else if(s.x<-0.62) bg=vec3(0.86,0.89,0.95);
        float row=fract(s.y*22.0), rid=floor(s.y*22.0);
        float txt=step(0.35,row)*step(row,0.7)*step(0.25,hash11(rid+floor(s.x*14.0)*7.0))*step(s.x,0.55+0.4*hash11(rid*3.1))*step(-0.55,s.x)*step(s.y,0.86);
        bg=mix(bg,vec3(0.25,0.3,0.42),0.8*txt);
        if(s.x>-0.5 && s.x<0.1 && s.y>0.62 && s.y<0.82) bg=vec3(0.25,0.5,0.95);
        m.emit=bg*3.2; m.albedo=vec3(0.01);
      }
    }
  }
  else if(id==1001){ m.albedo=srgbHex(0x111113); m.rough=0.55; m.spec=0.035; }
  else if(id==1011){ m.albedo=srgbHex(0xf1efea); m.rough=0.25; m.spec=0.05; }
  else if(id==1010){ m.albedo=vec3(0.96,0.98,0.97); m.rough=0.01; m.trans=1.0; m.ior=1.5; m.thin=1.0; m.spec=0.04; }
  else if(id==1020){ m.albedo=srgbHex(0x111214); m.rough=0.22; m.spec=0.05; }
  else if(id==1021){ m.albedo=srgbHex(0x141414); m.rough=0.5; m.spec=0.04; }
  else if(id==1022){ m.albedo=srgbHex(0x0b0b0b); m.rough=0.75; m.spec=0.03; }
  else if(id==1023){ m.albedo=srgbHex(0xb9bbbf); m.metal=1.0; m.rough=0.28; }
  else if(id==1030){                         // ripstop nylon
    float rs=fine*max(step(0.93,fract(p.x*180.0+p.y*180.0)),step(0.93,fract(p.z*180.0)));
    m.albedo=srgbHex(0x1b1c1f)*(1.0+0.5*rs); m.rough=0.65; m.spec=0.035;
  }
  else if(id==1031){ m.albedo=srgbHex(0x121212); m.rough=0.85; m.spec=0.03; }
  else return false;
  return true;
}
