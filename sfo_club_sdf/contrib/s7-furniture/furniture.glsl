// ============================================================================
// S7 furniture: desks, credenza, floating shelves, waste counter.  ids 600..649.
//   Reusable parametric pieces (local frames, origin on the floor):
//     float fur_desk(vec3 q, float w, float d, float h, out float id)       desk; +y = back (toward the wall)
//     float fur_credenza(vec3 q, out float id)                               q.x along the run from the
//                                                                           left (closed) end, q.y = 0 at the
//                                                                           top's front edge, +y to the wall
//     float fur_shelf(vec3 q, float len, float depth, float t)              floating shelf, q.y=0 at wall
//     float fur_wasteCounter(vec3 q, out float id)                           q.x along its long side
//   Room placement lives in map_furniture.
//   Materials: walnut/oak/black base use the shared ids of core/ids.glsl (S5); quartz, black metal,
//   grommet plastic, waste flap, lock, stainless, solid surface are this module's (600..612).
// ============================================================================
// @replaces RB_NO_DESKS RB_NO_CREDENZA

#define FUR_QUARTZ      600   // white quartz top, soft grey veins (credenza)
#define FUR_METAL_K     601   // black powder-coated steel (floating shelves, flap frame, pull)
#define FUR_GROMMET     602   // black plastic grommet frame + lid
#define FUR_FLAP        603   // dark glossy waste flap behind the frame
#define FUR_CHROME      604   // lock cylinder
#define FUR_STEEL       605   // brushed stainless (waste ring)
#define FUR_HOLE        606   // dark bin interior
#define FUR_SOLID_W     607   // white solid-surface top (waste counter)
#define FUR_GLIDE       608   // black nylon levelling glides
#define FUR_BAY_BACK    609   // shaded inner back of the open shelf bay (oak, darker)

// ---------------- room numbers (SPEC frame, metres) ----------------
const float FUR_WALL_Y   = 6.64;   // desk wall (stone face)
// desk edges along x (S13 plan_v2 final: -0.01 / 1.56 / 3.18 / 4.81); 2 mm gap each side of a joint
const vec4  FUR_DESK_E   = vec4(-0.01, 1.56, 3.18, 4.81);
const float FUR_DESK_D   = 0.60;
const float FUR_DESK_H   = 0.74;
const float FUR_END_X    = 6.306;  // slat face of the end wall (S13 final / S19 arch v2)
const float FUR_CR_D     = 0.665;   // credenza depth from the end-wall face incl. 2 cm top overhang (S13 plan_v2)
const float FUR_CR_L     = 1.34;   // length at the wall = end-wall width (S7 4973 fit 1.36, S13 plan_v2: 1.34)
                                   // the right end follows the slat partition (25 deg at the junction, S13)
const vec2  FUR_SKEW_N   = vec2(0.9077,0.4196);   // right-end plane normal in the credenza's (x,y) frame
const float FUR_CR_H     = 0.86;
const float FUR_SH_Z0    = 1.78;   // lower floating shelf, top surface (S13 plan_v2; S7 video estimate 1.82)
const float FUR_SH_Z1    = 2.28;   // upper floating shelf, top surface (S7 video estimate 2.34)
const float FUR_SH_L     = 1.33;   // shelf length at the wall (from the stone wall); right end skewed like the credenza
const float FUR_SH_D     = 0.17;   // S13 plan_v2 (front edge from the wall)

void fur_add(inout float d, inout float id, float dd, float mid){ if(dd<d){ d=dd; id=mid; } }
// box from min/max corners
float fur_box(vec3 q, vec3 lo, vec3 hi){ return sdBox(q-(lo+hi)*0.5, (hi-lo)*0.5); }
float fur_rbox(vec3 q, vec3 lo, vec3 hi, float r){ return sdRoundBox(q-(lo+hi)*0.5, (hi-lo)*0.5, r); }
// 2D rounded box with per-corner radii r=(+x+y, +x-y, -x+y, -x-y)  (iq)
float fur_rbox2(vec2 p, vec2 b, vec4 r){ r.xy=(p.x>0.0)?r.xy:r.zw; r.x=(p.y>0.0)?r.x:r.y;
  vec2 q=abs(p)-b+r.x; return min(max(q.x,q.y),0.0)+length(max(q,0.0))-r.x; }

// ============================================================================
// DESK: thick walnut top, full-depth panel legs nearly flush with the top's ends, modesty panel at
// the back, flush black power grommet, nylon glides.   q: origin floor centre, +y toward the wall.
// ============================================================================
float fur_desk(vec3 q, float w, float d, float h, out float id){
  float D=1e9; id=float(W_WALNUT_DESK);
  const float topT=0.05, legT=0.045, ins=0.003;
  float zt=h-topT;
  // top (eased 4 mm edges)
  float top=fur_rbox(q, vec3(-w*0.5,-d*0.5,zt), vec3(w*0.5,d*0.5,h), 0.004);
  // grommet 170 x 85 mm, a little behind mid-depth
  vec3 g=q-vec3(0.0,0.03,h);
  vec2 gb=vec2(0.085,0.0425);
  bool nearG = sdBox(g, vec3(gb+0.01,0.02)) < 0.02;
  if(nearG){
    top=max(top, -sdBox(g-vec3(0,0,-0.004), vec3(gb,0.0045)));                       // pocket
  }
  fur_add(D,id,top,float(W_WALNUT_DESK));
  if(nearG){
    float fw=0.008;
    float ring=max(sdBox(g-vec3(0,0,-0.0014),vec3(gb,0.0026)), -sdBox(g,vec3(gb-fw,0.01)));  // frame, 1.2 mm proud
    float lid=sdBox(g-vec3(0,0,-0.0018),vec3(gb-fw-0.0015,0.0022));                  // lid, 0.4 mm proud, 1.5 mm seam
    fur_add(D,id,min(ring,lid),float(FUR_GROMMET));
  }
  // panel legs (vertical grain), 6 mm glides under them
  float lx=w*0.5-ins-legT*0.5;
  vec3 ql=vec3(abs(q.x)-lx, q.y, q.z);
  float leg=fur_rbox(ql, vec3(-legT*0.5,-d*0.5+ins,0.006), vec3(legT*0.5,d*0.5-ins,zt+0.0005), 0.003);
  // modesty panel near the back
  float mod=fur_box(q, vec3(-lx+legT*0.5-0.001, d*0.5-0.06, zt-0.26), vec3(lx-legT*0.5+0.001, d*0.5-0.042, zt+0.0005));
  fur_add(D,id,min(leg,mod),float(W_WALNUT_DESK));
  if(q.z<0.03){
    vec3 qg=vec3(abs(q.x)-lx, abs(q.y)-(d*0.5-0.05), q.z-0.003);
    fur_add(D,id,sdRoundCylZ(qg,0.014,0.003,0.001),float(FUR_GLIDE));
  }
  return D;
}

// ============================================================================
// CREDENZA (IMG_4973, video 2.5-3 s). From the left (closed) end:
//   oak end panel to the floor | open knee space with back panel | open 3-compartment shelf bay |
//   door A with black-framed waste flap, bar pull + lock | door B | right end parallel to the slat partition.
//   Bay and doors stand on a recessed black toe kick. 30 mm quartz top with 20 mm front overhang.
// ============================================================================
const float FUR_CR_TOPT=0.03, FUR_CR_OVH=0.02, FUR_CR_PT=0.022, FUR_CR_KICK=0.09, FUR_CR_KREC=0.05;
const float FUR_CR_KNEE=0.484, FUR_CR_BAY=0.536, FUR_CR_DOORA=0.418;   // from the IMG_4973 refit

float fur_credenza(vec3 q, out float id){
  float D=1e9; id=float(W_OAK_CABINET);
  const float L=FUR_CR_L, Dp=FUR_CR_D, ch=FUR_CR_H-FUR_CR_TOPT, cf=FUR_CR_OVH, pt=FUR_CR_PT, kick=FUR_CR_KICK;
  float chamT = dot(q.xy-vec2(L,Dp),FUR_SKEW_N)+0.003;   // >0 beyond the skewed right end (3 mm off the slats)
  float chamC = chamT+0.004;                              // carcass right end
  float Lf = L+Dp*FUR_SKEW_N.y/FUR_SKEW_N.x-0.007;        // carcass front length (cf plane, approx)
  // ---- quartz top
  float top=fur_rbox(q, vec3(0.003,0.0,ch), vec3(L+0.4,Dp,FUR_CR_H), 0.003);
  top=smax(top, chamT, 0.004);
  fur_add(D,id,top,float(FUR_QUARTZ));
  if(q.z>ch+0.001) return D;   // nothing else above the top's underside
  // ---- left end panel + knee back panel
  float x0=0.004;
  float endP=fur_rbox(q, vec3(x0,cf,0.0), vec3(x0+pt,Dp,ch), 0.0015);
  float xb0=x0+pt+FUR_CR_KNEE, xb1=xb0+FUR_CR_BAY;
  float kneeBack=fur_box(q, vec3(x0+pt,Dp-0.018,0.0), vec3(xb0,Dp,ch));
  fur_add(D,id,min(endP,kneeBack),float(W_OAK_CABINET));
  // ---- open shelf bay: box with the front open, two shelves at thirds
  float bayOuter=fur_rbox(q, vec3(xb0,cf,kick), vec3(xb1,Dp,ch), 0.0015);
  vec3 ci0=vec3(xb0+pt,cf-0.01,kick+pt), ci1=vec3(xb1-pt,Dp-0.012,ch-pt);
  float cav=fur_box(q, ci0, ci1);
  float bay=max(bayOuter,-cav);
  float inner=ci1.z-ci0.z;
  float sh=1e9;
  for(int k=1;k<=2;k++){ float zc=ci0.z+inner*float(k)/3.0;
    sh=min(sh, fur_rbox(q, vec3(ci0.x,cf+0.012,zc-0.009), vec3(ci1.x,ci1.y,zc+0.009), 0.0015)); }
  fur_add(D,id,min(bay,sh),float(W_OAK_CABINET));
  // ---- door section: one body; door gaps are 3 mm grooves (dropped when sub-pixel)
  float body=fur_box(q, vec3(xb1,cf,kick), vec3(Lf+0.05,Dp,ch));
  body=smax(body, chamC, 0.002);
  float xa1=xb1+FUR_CR_DOORA;
  float grooveOn = step(gFoot, 0.006);
  if(grooveOn>0.5){
    float gd=0.006, gw=0.0016;
    float gr=min(min(fur_box(q, vec3(xb1-gw,cf-0.01,kick), vec3(xb1+gw,cf+gd,ch)),       // bay | door A
                     fur_box(q, vec3(xa1-gw,cf-0.01,kick), vec3(xa1+gw,cf+gd,ch))),      // door A | door B
                     fur_box(q, vec3(xb1,cf-0.01,ch-0.004), vec3(Lf+0.05,cf+gd,ch+0.01)));  // under the top
    // door B's right edge, 1 cm short of the skewed end panel
    gr=min(gr, fur_box(q, vec3(Lf-0.012-gw,cf-0.01,kick), vec3(Lf-0.012+gw,cf+gd,ch)));
    body=max(body,-gr);
  }
  // waste flap opening in door A (black frame 340 x 190 mm, dark flap 35 mm behind)
  float fxc=xb1+FUR_CR_DOORA*0.5, fzc=ch-0.03-0.105;
  vec3 qf=q-vec3(fxc,cf,fzc);
  vec2 fo=vec2(0.165,0.105), fi=fo-0.014;
  bool nearF = sdBox(qf, vec3(fo+0.02,0.05)) < 0.02;
  if(nearF) body=max(body,-sdBox(qf-vec3(0,0.02,0), vec3(fi.x,0.03,fi.y)));
  fur_add(D,id,body,float(W_OAK_CABINET));
  if(nearF){
    float frame=max(sdBox(qf-vec3(0,0.0,0),vec3(fo.x,0.004,fo.y)), -sdBox(qf,vec3(fi.x,0.02,fi.y)));
    fur_add(D,id,frame,float(FUR_METAL_K));
    fur_add(D,id,sdBox(qf-vec3(0,0.038,0),vec3(fi.x,0.003,fi.y)),float(FUR_FLAP));
  }
  // bar pull + lock near door A's left edge
  float hx=xb1+0.04, zm=(kick+ch)*0.5;
  vec3 qh=q-vec3(hx,cf,0.0);
  if(sdBox(qh-vec3(0,-0.012,zm+0.04),vec3(0.02,0.03,0.12))<0.02){
    float bar=sdRoundBox(qh-vec3(0,-0.018,zm+0.07),vec3(0.006,0.004,0.07),0.002);
    vec3 qs=qh-vec3(0,-0.008,zm+0.07); qs.z=abs(qs.z)-0.058;
    bar=min(bar, sdBox(qs,vec3(0.004,0.008,0.004)));
    fur_add(D,id,bar,float(FUR_METAL_K));
    vec3 qk=(qh-vec3(0,-0.002,zm-0.045)).xzy;   // cylinder axis along y
    fur_add(D,id,sdRoundCylZ(qk,0.008,0.003,0.001),float(FUR_CHROME));
  }
  // ---- black toe kick, recessed 5 cm
  float k=fur_box(q, vec3(xb0+0.002,cf+FUR_CR_KREC,0.0), vec3(Lf+0.05,Dp-0.01,kick+0.001));
  k=max(k, chamC+FUR_CR_KREC);
  fur_add(D,id,k,float(W_BASE_BLACK));
  return D;
}

// ============================================================================
// FLOATING SHELF: black powder-coated steel plate, eased edges. q.y = 0 at the wall, -y outward,
// q.z = 0 at the underside, q.x from 0 along the shelf.
// ============================================================================
float fur_shelf(vec3 q, float len, float depth, float t){
  return fur_rbox(q, vec3(0.0,-depth,0.0), vec3(len,0.0,t), 0.002);
}

// ============================================================================
// WASTE COUNTER at the slat partition's free end (video 5.8-7 s): oak body with rounded outer corners,
// white solid-surface top with a round waste opening and a stainless ring, recessed black kick.
// q: origin = centre of the footprint on the floor, x along the partition (+x toward its free end),
// y away from the partition.
// ============================================================================
const vec2  FUR_WC_HALF=vec2(0.30,0.24);
const float FUR_WC_H=0.92;
float fur_wasteCounter(vec3 q, out float id){
  float D=1e9; id=float(W_OAK_CABINET);
  vec4 rr=vec4(0.20,0.02,0.04,0.02);       // big radius on the free-end / room corner
  vec2 hole=vec2(0.12,0.0); const float hr=0.075;
  float dh=length(q.xy-hole)-hr;
  // top
  float t2=fur_rbox2(q.xy, FUR_WC_HALF+0.02, rr+vec4(0.02,0,0,0));
  float top=opExtrude(t2, q.z-(FUR_WC_H-0.015), 0.015)-0.002;
  top=max(top,-dh);
  fur_add(D,id,top,float(FUR_SOLID_W));
  // body (oak), hole carried down to the bin
  float b2=fur_rbox2(q.xy, FUR_WC_HALF, rr);
  float body=opExtrude(b2, q.z-(0.1+(FUR_WC_H-0.03-0.1)*0.5), (FUR_WC_H-0.03-0.1)*0.5);
  body=max(body,-dh);
  fur_add(D,id,body,float(W_OAK_CABINET));
  // stainless ring liner + dark bin
  float ring=opExtrude(abs(dh+0.003)-0.003, q.z-(FUR_WC_H-0.09), 0.09);
  fur_add(D,id,ring,float(FUR_STEEL));
  fur_add(D,id,opExtrude(dh+0.004, q.z-(FUR_WC_H-0.19), 0.01),float(FUR_HOLE));
  // kick
  float k2=fur_rbox2(q.xy, FUR_WC_HALF-0.04, max(rr-0.04,0.0));
  fur_add(D,id,opExtrude(k2, q.z-0.05, 0.05),float(W_BASE_BLACK));
  return D;
}

// ============================================================================
// room placement
// ============================================================================
void map_furniture(vec3 p, inout vec2 res){
  float id;
  // ---- three desks against the desk wall
  vec3 dc=vec3((FUR_DESK_E.x+FUR_DESK_E.w)*0.5, FUR_WALL_Y-FUR_DESK_D*0.5, FUR_DESK_H*0.5);
  if(sdBox(p-dc, vec3((FUR_DESK_E.w-FUR_DESK_E.x)*0.5+0.01, FUR_DESK_D*0.5+0.01, FUR_DESK_H*0.5+0.01)) < res.x){
    for(int i=0;i<3;i++){
      float e0=FUR_DESK_E[i]+0.002, e1=FUR_DESK_E[i+1]-0.002;
      vec3 q=p-vec3((e0+e1)*0.5, FUR_WALL_Y-0.003-FUR_DESK_D*0.5, 0.0);
      if(sdBox(q-vec3(0,0,FUR_DESK_H*0.5), vec3((e1-e0)*0.5,FUR_DESK_D*0.5,FUR_DESK_H*0.5)+0.01) > res.x) continue;
      float d=fur_desk(q, e1-e0, FUR_DESK_D, FUR_DESK_H, id);
      addObj(res,d,id); }
  }
  // ---- credenza on the end wall: local x runs from the desk wall (y 6.64) toward -y, local y toward the wall
  vec3 qc=vec3(FUR_WALL_Y-p.y, p.x-(FUR_END_X-FUR_CR_D), p.z);
  if(fur_box(qc, vec3(-0.01,-0.03,-0.01), vec3(FUR_CR_L+0.35,FUR_CR_D+0.01,FUR_CR_H+0.01)) < res.x){
    float d=fur_credenza(qc,id); addObj(res,d,id); }
  // ---- two floating shelves above it
  vec3 qs=vec3(FUR_WALL_Y-0.005-p.y, p.x-FUR_END_X, p.z);
  if(fur_box(qs, vec3(-0.01,-FUR_SH_D-0.01,FUR_SH_Z0-0.05), vec3(FUR_SH_L+0.16,0.01,FUR_SH_Z1+0.01)) < res.x){
    float d=min(fur_shelf(qs-vec3(0,0,FUR_SH_Z0-0.04),FUR_SH_L+0.2,FUR_SH_D,0.04),
                fur_shelf(qs-vec3(0,0,FUR_SH_Z1-0.04),FUR_SH_L+0.2,FUR_SH_D,0.04));
    d=smax(d, dot(qs.xy-vec2(FUR_SH_L,0.0),FUR_SKEW_N)+0.01, 0.003);   // right end follows the partition
    addObj(res,d,float(FUR_METAL_K)); }
  // ---- waste counter behind the slat partition's free end (storefront side)
  // S19: free end of the room-side slat face (1.601,2.356), partition 0.20 thick; axis = arc tangent there (39 deg)
  const vec2 fe=vec2(1.601,2.356), ua=vec2(-0.7771,-0.6293), va=vec2(0.6293,-0.7771);
  vec2 rel=p.xy-fe;
  vec3 qw=vec3(dot(rel,ua)+0.50, dot(rel,va)-0.45, p.z);   // 0.5 m back from the free end: clear of the bench's round end
  if(sdBox(qw-vec3(0,0,0.47), vec3(FUR_WC_HALF+0.04,0.48)) < res.x){
    float d=fur_wasteCounter(qw,id); addObj(res,d,id); }
}

// ============================================================================
// materials
// ============================================================================
// quartz veining: warped ridged noise, two scales (soft clouds + crisp hairlines). Returns (soft, fine).
vec2 fur_quartzVeins(vec3 p){
  vec3 w=p*vec3(1.6,1.6,1.6);
  w+=0.55*vec3(fbm(w*1.3+3.1,4), fbm(w*1.3+7.7,4), fbm(w*1.3+1.3,4));
  float r1=1.0-abs(2.0*fbm(w*0.9+vec3(0.0,0.0,5.0),5)-1.0);         // large flowing veins
  float soft=smoothstep(0.80,0.97,r1);
  float fine=pow(clamp(r1,0.0,1.0),70.0);
  vec3 w2=p*5.0+0.35*vec3(fbm(p*9.0,3),fbm(p*9.0+4.0,3),0.0);
  float r2=1.0-abs(2.0*fbm(w2,4)-1.0);
  fine=max(fine, 0.6*pow(clamp(r2,0.0,1.0),120.0)*smoothstep(0.4,0.7,fbm(p*2.0+9.0,2)));
  return vec2(soft,fine);
}

bool mat_furniture(int id, vec3 p, inout Mat m){
  if(id<600 || id>649) return false;
  if(id==FUR_QUARTZ){
    vec2 v=fur_quartzVeins(p);
    vec3 base=srgbHex(0xf1f0ec)*(0.985+0.03*vnoise(p*300.0));      // engineered grains
    base=mix(base, srgbHex(0xc9c7c2), 0.55*v.x);
    base=mix(base, srgbHex(0x8d8b87), 0.85*v.y);
    m.albedo=base; m.rough=0.07+0.04*fbm(p*20.0,2); m.spec=0.047; m.metal=0.0;
  } else if(id==FUR_METAL_K){
    // fine powder-coat orange peel through the normal
    float k=smoothstep(0.002,0.0004,gFoot);
    vec3 e=vec3(0.0015,0,0); float h0=vnoise(p*600.0);
    vec3 gr=vec3(vnoise(p*600.0+e.xyy*600.0)-h0, vnoise(p*600.0+e.yxy*600.0)-h0, vnoise(p*600.0+e.yyx*600.0)-h0)/0.9;
    m.n=perturbN(m.n, gr*0.03*k);
    m.albedo=srgbHex(0x1b1b1c); m.rough=0.48; m.spec=0.045;
  } else if(id==FUR_GROMMET){ m.albedo=srgbHex(0x141414); m.rough=0.55; m.spec=0.04; }
  else if(id==FUR_FLAP){ m.albedo=srgbHex(0x0e0f10); m.rough=0.12; m.spec=0.05; }
  else if(id==FUR_CHROME){ m.albedo=vec3(0.9,0.9,0.91); m.metal=1.0; m.rough=0.12; }
  else if(id==FUR_STEEL){ m.albedo=vec3(0.72,0.72,0.73); m.metal=1.0; m.rough=0.28+0.1*vnoise(p*vec3(800.0,800.0,6.0)); }
  else if(id==FUR_HOLE){ m.albedo=srgbHex(0x0b0b0b); m.rough=0.8; }
  else if(id==FUR_SOLID_W){ m.albedo=srgbHex(0xeeede8)*(0.985+0.02*vnoise(p*200.0)); m.rough=0.32; m.spec=0.045; }
  else if(id==FUR_GLIDE){ m.albedo=srgbHex(0x111111); m.rough=0.6; }
  else if(id==FUR_BAY_BACK){ return mat_core(M_OAK,p,m); }
  else return false;
  return true;
}
