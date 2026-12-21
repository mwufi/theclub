// ============================================================================
// SFO SDF path tracer v1 (S1).  Unidirectional path tracer over map(p) -> vec2(dist, matId).
//  * Lights are analytic (scene JSON) and are NOT geometry: they never occlude anything and the camera
//    never sees them directly.  Visible glowing surfaces are emissive SDF materials placed at the light.
//  * Next-event estimation with per-point importance light selection (power / distance / orientation),
//    combined with BSDF sampling by multiple importance sampling (power heuristic) for every light that
//    has an area (rects, spheres with radius > 0).  Points / zero-radius spots are NEE only.
//  * Emissive SDF surfaces count for camera rays and after delta (glass / mirror) events; after a rough
//    bounce they count only if the scene sets "emissiveGI": true (otherwise the matching analytic light
//    already carries that energy and counting both would double the light).
//  * BSDF: Lambert diffuse + GGX specular (VNDF sampling, height-correlated Smith, multiple-scattering
//    energy compensation from a DFG table), optional clear coat, Charlie sheen, thin diffuse transmission,
//    thin / solid dielectric transmission.  One-sample lobe selection with the full mixture pdf.
//  * Owen-scrambled Sobol (Burley 2020) for the first bounces, pcg after.
//  * Firefly control: path regularisation (roughness floor after rough bounces) and clamping of indirect
//    contributions only, in display units; direct light and visible emitters are never clamped.
//  * Optional AOVs (first non-delta hit albedo, normal, depth) and luminance second moment for denoising.
// ============================================================================
uniform vec3  uCamPos;
uniform mat3  uCamR;        // world_dir = uCamR * cv_dir   (cv: x right, y down, z forward)
uniform float uFpx;         // focal length in pixels at the current resolution
uniform vec2  uRes;
uniform int   uFrame;
uniform int   uSampleBase;  // global index of the first sample of this pass (Sobol index)
uniform int   uSpp;
uniform int   uMaxBounce;
uniform int   uMode;        // 0 path trace, 1 fast preview, 2 normals, 3 albedo, 4 material id, 5 light-count heat map
uniform vec3  uEnv;
uniform float uClampInd;    // max radiance of an indirect contribution (linear, already / exposure)
uniform float uOmega;       // sphere-tracing over-relaxation (1 = off)
uniform int   uEmisGI;      // 1: emissive SDF surfaces also light the scene after rough bounces
uniform sampler2D uAccum;
uniform sampler2D uAux1;    // albedo.rgb sum, luminance^2 sum
uniform sampler2D uAux2;    // normal.xyz sum, depth sum
uniform sampler2D uProf;    // light profiles: 128 (theta 0..180) x 16 (phi 0..360) per profile, R channel
uniform sampler2D uDFG;     // 32x32 GGX table: r = A, g = B (split-sum, F = F0*A + B), x = n.v, y = roughness
#define MAXL 48
#define LV 6
uniform int  uNumLights;
uniform vec4 uL[MAXL*LV];

#ifndef SDF_WAVE_PASS   // the split (wavefront) tracer, core/pt_wave.glsl, has its own outputs and main()
layout(location=0) out vec4 outColor;
layout(location=1) out vec4 outAux1;
layout(location=2) out vec4 outAux2;
#endif

// ---------------- random numbers ----------------
uint gSeed;
uint gPix;          // per-pixel hash
uint gSample;       // global sample index
float gFootBase=0.0; // footprint already accumulated along the path (grows after bounces)
float rnd(){ gSeed=pcg(gSeed); return float(gSeed)/4294967295.0; }
uint revBits(uint x){ x=((x>>1u)&0x55555555u)|((x&0x55555555u)<<1u); x=((x>>2u)&0x33333333u)|((x&0x33333333u)<<2u);
  x=((x>>4u)&0x0F0F0F0Fu)|((x&0x0F0F0F0Fu)<<4u); x=((x>>8u)&0x00FF00FFu)|((x&0x00FF00FFu)<<8u); return (x>>16u)|(x<<16u); }
uint lkPerm(uint x, uint s){ x+=s; x^=x*0x6c50b47cu; x^=x*0xb82f1e52u; x^=x*0xc7afe638u; x^=x*0x8d22f6e6u; return x; }
uint owen(uint x, uint s){ return revBits(lkPerm(revBits(x), s)); }
uint sobol1(uint i){ uint r=0u, v=0x80000000u; for(int k=ZERO;k<32;k++){ if(i==0u) break; if((i&1u)!=0u) r^=v; i>>=1u; v^=v>>1u; } return r; }
// 2D Owen-scrambled Sobol point for dimension pair `dim` (shuffled per pixel and per pair); pcg beyond 15
vec2 rnd2(int dim){
#ifdef SDF_NO_SOBOL
  return vec2(rnd(),rnd());
#endif
  if(dim>15) return vec2(rnd(),rnd());
  uint s=pcg(gPix^uint(dim)*0x9E3779B9u);
  uint i=owen(gSample, s);
  uint x=owen(revBits(i), pcg(s^0xA511E9B3u)), y=owen(sobol1(i), pcg(s^0x63D83595u));
  return vec2(float(x>>8u), float(y>>8u))*(1.0/16777216.0);
}

// ---------------- tracing ----------------
// Every map() call site is inlined with the whole scene by the GLSL compiler.  The path tracer therefore has
// exactly TWO map() sites: one march() call per loop iteration in radiance() (camera, bounce, shadow and
// exit-solid segments are states of one loop) and one calcNormal() loop.  Never add map() calls elsewhere,
// and start constant-bound loops at ZERO so they aren't unrolled.
const float TMAX=60.0;
// kind 0: closest hit (relaxed if uOmega>1; returns t or -1, hit=(d,id));  kind 1: shadow (returns t of the
// blocking hit or -1 if clear up to tmax);  kind 2: exit a solid from inside (returns distance to the exit)
float march(vec3 ro, vec3 rd, float tmax, int kind, out vec2 hit){
  float t=0.0, prevR=0.0, stepL=0.0, om=kind==0?uOmega:1.0; hit=vec2(0.0,-1.0);
  float sgn=kind==2?-1.0:1.0, ke=kind==0?1.5e-4:5e-5, k0=kind==0?1.5e-4:1e-4;
  int nmax=kind==2?96:(kind==1?256:384);
  for(int i=ZERO;i<384;i++){
    if(i>=nmax) break;
    vec3 p=ro+rd*t; if(kind==0) gFoot=max(gFootBase+t*gPixAngle,2e-4);
    vec2 r=map(p); float d=sgn*r.x; float rad=abs(d);
    bool fail = om>1.0 && (rad+prevR)<stepL;   // over-relaxed step overshot: go back, continue unrelaxed
    if(fail){ stepL-=om*stepL; om=1.0; }
    else {
      if(d<k0+(kind==2?0.0:t*ke)){ hit=r; return t; }
      stepL=(kind==2?max(d,2e-4):d)*om;
    }
    prevR=rad; t+=stepL;
    if(t>tmax) break;
  }
  return kind==2? t : -1.0;
}
vec3 calcNormal(vec3 p, float t){ // tetrahedron gradient, written as a loop so map() is inlined once
  float e=max(2e-4, t*2e-4); vec3 n=vec3(0);
  for(int i=ZERO;i<4;i++){ vec3 k=0.5773*(2.0*vec3(float(((i+3)>>1)&1),float((i>>1)&1),float(i&1))-1.0); n+=k*map(p+k*e).x; }
  return normalize(n);
}
float fresnelDiel(float ci, float eta){ float s2=(1.0-ci*ci)/(eta*eta); if(s2>1.0) return 1.0; float ct=sqrt(1.0-s2);
  float rs=(ci-eta*ct)/(ci+eta*ct), rp=(eta*ci-ct)/(eta*ci+ct); return 0.5*(rs*rs+rp*rp); }
// shadow rays pass through thin glass: ids listed in scene "shadowTransparent" (core M_GLASS 4 and M_GLASS_FROST 5
// always); each pane transmits uShadowT (two Fresnel interfaces of clear glass ~0.9)
uniform int uShadowIds[16];
uniform int uNumShadowIds;
uniform float uShadowT;
bool shadowPass(float id){ int i0=int(id+0.5); if(i0==4||i0==5) return true;
  for(int i=ZERO;i<16;i++){ if(i>=uNumShadowIds) break; if(uShadowIds[i]==i0) return true; } return false; }

// ---------------- BSDF ----------------
void onb(vec3 n, out vec3 t, out vec3 b){ float s=n.z>=0.0?1.0:-1.0; float a=-1.0/(s+n.z); float c=n.x*n.y*a; t=vec3(1.0+s*n.x*n.x*a, s*c, -s*n.x); b=vec3(c, s+n.y*n.y*a, -n.y); }
vec3 cosineDir(vec3 n, vec2 u){ float r=sqrt(u.x), ph=TAU*u.y; vec3 t,b; onb(n,t,b); return normalize(t*r*cos(ph)+b*r*sin(ph)+n*sqrt(max(0.0,1.0-u.x))); }
float lum(vec3 c){ return dot(c,vec3(0.2126,0.7152,0.0722)); }
float D_GGX(float nh, float a){ float a2=a*a; float d=nh*nh*(a2-1.0)+1.0; return a2/(PI*d*d); }
float lambdaG(float nx, float a){ float a2=a*a; return sqrt(a2+(1.0-a2)*nx*nx); }
float G1(float nx, float a){ return 2.0*nx/(nx+lambdaG(nx,a)); }
float G2(float nl, float nv, float a){ return 2.0*nl*nv/(nv*lambdaG(nl,a)+nl*lambdaG(nv,a)); }
// VNDF sampling (Dupuy & Benyoub 2023, spherical caps), local frame z = n
vec3 sampleVNDF(vec3 v, vec3 n, float a, vec2 u){
  vec3 t,b; onb(n,t,b); vec3 vl=vec3(dot(v,t),dot(v,b),dot(v,n));
  vec3 vs=normalize(vec3(vl.xy*a, vl.z));
  float ph=TAU*u.x; float z=(1.0-u.y)*(1.0+vs.z)-vs.z; float st=sqrt(clamp(1.0-z*z,0.0,1.0));
  vec3 h=vec3(st*cos(ph),st*sin(ph),z)+vs; h=normalize(vec3(h.xy*a, max(h.z,1e-6)));
  return normalize(t*h.x+b*h.y+n*h.z);
}
// split-sum GGX table (A,B) bilinear
vec2 dfg(float nv, float rough){
  vec2 c=vec2(clamp(nv,0.0,1.0), clamp(rough,0.0,1.0))*31.0; ivec2 i=ivec2(min(c,vec2(30.0))); vec2 f=c-vec2(i);
  vec2 a=texelFetch(uDFG,i,0).rg, b=texelFetch(uDFG,i+ivec2(1,0),0).rg, cc=texelFetch(uDFG,i+ivec2(0,1),0).rg, d=texelFetch(uDFG,i+ivec2(1,1),0).rg;
  return mix(mix(a,b,f.x),mix(cc,d,f.x),f.y);
}
float sheenD(float nh, float r){ float ir=1.0/max(r,0.07); float s2=max(1.0-nh*nh,0.0); return (2.0+ir)*pow(s2,0.5*ir)/TAU; }

// Per-vertex lobe set, built once per hit and used by sampling and evaluation (incl. MIS from NEE)
struct Lobes { vec3 f0; float a; vec3 msComp; vec3 kd; vec3 kt; float coat; float ac; float coatAtt; vec3 sheen; float sr;
  float pS, pD, pT, pC, pSh; };
Lobes buildLobes(Mat m, vec3 v, float minRough){
  Lobes L; float nv=max(dot(m.n,v),1e-4);
  float r=max(m.rough, minRough); L.a=max(r*r, 0.0015);
  bool hasSpec=(m.spec>0.0||m.metal>0.0);
  L.f0=hasSpec? mix(vec3(m.spec), m.albedo, m.metal) : vec3(0);
  vec2 ab=dfg(nv, r); float E=max(ab.x+ab.y,1e-3);
  L.msComp=vec3(1.0)+L.f0*(1.0-E)/E;                        // Turquin 2019 multiple-scattering compensation
  vec3 Es=hasSpec?(L.f0*ab.x+ab.y)*L.msComp:vec3(0);       // directional albedo of the specular lobe
  vec3 base=(1.0-m.metal)*m.albedo*(vec3(1.0)-min(Es,vec3(1.0)));
  L.kd=base*(1.0-m.difTrans); L.kt=base*m.difTrans;
  L.coat=m.coat; float rc=max(m.coatRough, minRough); L.ac=max(rc*rc,0.0015);
  vec2 abc=dfg(nv, rc); float Ec=0.04*abc.x+abc.y; L.coatAtt=1.0-m.coat*Ec;
  L.sheen=m.sheen; L.sr=m.sheenRough; float shAtt=1.0-0.25*max(m.sheen.r,max(m.sheen.g,m.sheen.b));
  L.kd*=shAtt; L.kt*=shAtt;
  float ws=lum(Es)*L.coatAtt, wd=lum(L.kd)*L.coatAtt, wt=lum(L.kt)*L.coatAtt, wc=m.coat*Ec, wsh=lum(m.sheen)*0.25*L.coatAtt;
  float sum=ws+wd+wt+wc+wsh; if(sum<=0.0){ sum=1.0; wd=1.0; }
  L.pS=ws/sum; L.pD=wd/sum; L.pT=wt/sum; L.pC=wc/sum; L.pSh=wsh/sum;
  return L;
}
// f*|cos| and mixture pdf (solid angle) for direction l
vec3 evalLobes(Lobes L, Mat m, vec3 v, vec3 l, out float pdf){
  vec3 n=m.n; float nl=dot(n,l), nv=max(dot(n,v),1e-4); pdf=0.0;
  if(nl<0.0){ // back side: diffuse transmission only
    if(L.pT<=0.0) return vec3(0);
    pdf=L.pT*(-nl)/PI; return L.coatAtt*L.kt/PI*(-nl);
  }
  if(nl==0.0) return vec3(0);
  vec3 h=normalize(v+l); float nh=max(dot(n,h),0.0), vh=max(dot(v,h),1e-4);
  vec3 f=vec3(0);
  if(L.pS>0.0){
    float D=D_GGX(nh,L.a); vec3 F=L.f0+(1.0-L.f0)*pow(1.0-vh,5.0);
    f+=L.coatAtt*D*G2(nl,nv,L.a)*F*L.msComp/(4.0*nv);
    pdf+=L.pS*G1(nv,L.a)*D/(4.0*nv);
  }
  if(L.pC>0.0){
    float D=D_GGX(nh,L.ac); float F=0.04+0.96*pow(1.0-vh,5.0);
    f+=vec3(L.coat*D*G2(nl,nv,L.ac)*F/(4.0*nv));
    pdf+=L.pC*G1(nv,L.ac)*D/(4.0*nv);
  }
  if(L.pSh>0.0){
    f+=L.coatAtt*L.sheen*sheenD(nh,L.sr)/(4.0*(nl+nv-nl*nv))*nl;
    pdf+=L.pSh*nl/PI;
  }
  f+=L.coatAtt*L.kd/PI*nl; pdf+=L.pD*nl/PI;
  return f;
}
vec3 sampleLobes(Lobes L, Mat m, vec3 v, vec2 u, float ul){
  if(ul<L.pS) return reflect(-v, sampleVNDF(v,m.n,L.a,u));
  ul-=L.pS; if(ul<L.pC) return reflect(-v, sampleVNDF(v,m.n,L.ac,u));
  ul-=L.pC; if(ul<L.pT) return cosineDir(-m.n,u);
  return cosineDir(m.n,u); // diffuse and sheen
}

// ---------------- lights ----------------
// A pos,type  B rgb(I or Le),radius  C dir,cosOuter  D (rect hu | sphere azimuth ref),cosInner  E hv,twoSided  F power,profile,_,_
float profileAt(int prof, vec3 wOut, vec3 axis, vec3 ref){ // wOut: direction from light to the receiver
  float ct=clamp(dot(wOut,axis),-1.0,1.0); float th=acos(ct)/PI*127.0;
  vec3 x=normalize(ref-axis*dot(ref,axis)+1e-6), y=cross(axis,x);
  float ph=atan(dot(wOut,y),dot(wOut,x)); ph=(ph<0.0?ph+TAU:ph)/TAU*16.0;
  int i0=int(min(th,126.0)); float ft=th-float(i0);
  int j0=int(floor(ph))%16, j1=(j0+1)%16; float fp=fract(ph);
  float a=mix(texelFetch(uProf,ivec2(i0,prof*16+j0),0).r, texelFetch(uProf,ivec2(i0+1,prof*16+j0),0).r, ft);
  float b=mix(texelFetch(uProf,ivec2(i0,prof*16+j1),0).r, texelFetch(uProf,ivec2(i0+1,prof*16+j1),0).r, ft);
  return mix(a,b,fp);
}
// directional factor of a point/sphere/spot light toward receiver p (uses the light centre: a function of p only)
float lightDirFactor(int i, vec3 p){
  vec4 A=uL[i*LV], C=uL[i*LV+2], D=uL[i*LV+3], F=uL[i*LV+5];
  vec3 w=normalize(p-A.xyz); float att=1.0;
  if(F.y>-0.5) att=profileAt(int(F.y+0.5), w, C.xyz, D.xyz);
  else if(C.w>-1.5) att=smoothstep(C.w, D.w, dot(w, C.xyz));
  return att;
}
// unnormalised selection weight of light i for receiver (p, n); exact zeros only where the light cannot contribute
float lightWeight(int i, vec3 p, vec3 n, bool twoSidedRecv){
  vec4 A=uL[i*LV], B=uL[i*LV+1], C=uL[i*LV+2], D=uL[i*LV+3], E=uL[i*LV+4], F=uL[i*LV+5];
  vec3 d=A.xyz-p; float d2=dot(d,d);
  if(A.w<0.5){
    float r=B.w; float dist=sqrt(d2);
    if(!twoSidedRecv && dot(d,n) < -r) return 0.0;
    float att=lightDirFactor(i,p); if(att<=0.0) return 0.0;
    return F.x*att/max(d2, r*r+1e-4);
  } else {
    vec3 nrm=cross(D.xyz,E.xyz); float ar=4.0*length(nrm); nrm=normalize(nrm);
    float side=dot(p-A.xyz,nrm);
    if(E.w<0.5 && side<=0.0) return 0.0;
    float ext=length(D.xyz)+length(E.xyz);
    if(!twoSidedRecv && dot(d,n) < -ext) return 0.0;
    float cl=abs(side)/sqrt(d2+1e-8);
    return F.x*(0.15+0.85*cl)/max(d2, 0.25*ar+1e-4);
  }
}
// pick a light proportional to lightWeight; returns -1 if none; selPdf = probability of the pick
int pickLight(vec3 p, vec3 n, bool ts, float u, out float selPdf){
  float tot=0.0; for(int i=ZERO;i<MAXL;i++){ if(i>=uNumLights) break; tot+=lightWeight(i,p,n,ts); }
  selPdf=0.0; if(tot<=0.0) return -1;
  float x=u*tot, acc=0.0; int last=-1;
  for(int i=ZERO;i<MAXL;i++){ if(i>=uNumLights) break; float w=lightWeight(i,p,n,ts); if(w<=0.0) continue; acc+=w; last=i;
    if(x<acc){ selPdf=w/tot; return i; } }
  if(last>=0) selPdf=lightWeight(last,p,n,ts)/tot;
  return last;
}
float lightSelPdf(int i, vec3 p, vec3 n, bool ts){
  float tot=0.0; for(int k=ZERO;k<MAXL;k++){ if(k>=uNumLights) break; tot+=lightWeight(k,p,n,ts); }
  return tot>0.0? lightWeight(i,p,n,ts)/tot : 0.0;
}
// sample a point on light i: returns radiance-ish Le toward p, direction, distance, solid-angle pdf (0 = delta: Le is irradiance)
vec3 sampleLight(int i, vec3 p, vec2 u, out vec3 wl, out float dist, out float pdfW){
  vec4 A=uL[i*LV], B=uL[i*LV+1], C=uL[i*LV+2], D=uL[i*LV+3], E=uL[i*LV+4];
  pdfW=0.0;
  if(A.w<0.5){
    vec3 c=A.xyz; float r=B.w; vec3 d=c-p; float dc=length(d); float att=lightDirFactor(i,p);
    if(r<=0.0 || dc<=r*1.001){ wl=d/dc; dist=dc; return B.rgb*att/(dc*dc); } // point: irradiance, delta
    float sin2=r*r/(dc*dc); float cmax=sqrt(max(0.0,1.0-sin2));
    float ct=1.0-u.x*(1.0-cmax); float st=sqrt(max(0.0,1.0-ct*ct)); float ph=TAU*u.y;
    vec3 w=d/dc, t,b; onb(w,t,b); wl=normalize(t*st*cos(ph)+b*st*sin(ph)+w*ct);
    // distance to the sphere surface along wl
    float bq=dot(wl,d); float disc=bq*bq-dc*dc+r*r; dist=bq-sqrt(max(disc,0.0));
    pdfW=1.0/(TAU*(1.0-cmax));
    return B.rgb*att/(PI*r*r);   // sphere radiance that reproduces intensity I
  } else {
    vec3 q=A.xyz+D.xyz*(u.x*2.0-1.0)+E.xyz*(u.y*2.0-1.0);
    vec3 nrm=cross(D.xyz,E.xyz); float area=4.0*length(nrm); nrm=normalize(nrm);
    vec3 d=q-p; dist=length(d); wl=d/dist;
    float cl=dot(-wl,nrm); if(E.w>0.5) cl=abs(cl); if(cl<=1e-6){ dist=0.0; return vec3(0); }
    float att=1.0; if(C.w>-1.5){ att=smoothstep(C.w, D.w>-1.5?D.w:1.0, dot(-wl,C.xyz)); }
    pdfW=dist*dist/(area*cl);
    return B.rgb*att;
  }
}
// does the ray (ro,rd) hit light i before tmax? returns radiance and the solid-angle pdf the light sampler would have used
vec3 hitLight(int i, vec3 ro, vec3 rd, float tmax, out float pdfW){
  vec4 A=uL[i*LV], B=uL[i*LV+1], C=uL[i*LV+2], D=uL[i*LV+3], E=uL[i*LV+4];
  pdfW=0.0;
  if(A.w<0.5){
    float r=B.w; if(r<=0.0) return vec3(0);
    vec3 oc=ro-A.xyz; float b=dot(oc,rd), c=dot(oc,oc)-r*r; float h=b*b-c; if(h<0.0||c<=0.0) return vec3(0);
    float t=-b-sqrt(h); if(t<=0.0||t>tmax) return vec3(0);
    float dc2=dot(oc,oc); float cmax=sqrt(max(0.0,1.0-r*r/dc2)); pdfW=1.0/(TAU*(1.0-cmax));
    return B.rgb*lightDirFactor(i,ro)/(PI*r*r);
  } else {
    vec3 nrm=cross(D.xyz,E.xyz); float area=4.0*length(nrm); nrm=normalize(nrm);
    float dn=dot(rd,nrm); if(abs(dn)<1e-6) return vec3(0);
    float t=dot(A.xyz-ro,nrm)/dn; if(t<=0.0||t>tmax) return vec3(0);
    vec3 q=ro+rd*t-A.xyz; float su=dot(q,D.xyz)/dot(D.xyz,D.xyz), sv=dot(q,E.xyz)/dot(E.xyz,E.xyz);
    if(abs(su)>1.0||abs(sv)>1.0) return vec3(0);
    float cl=-dn; if(E.w>0.5) cl=abs(cl); if(cl<=1e-6) return vec3(0);
    float att=1.0; if(C.w>-1.5){ att=smoothstep(C.w, D.w>-1.5?D.w:1.0, dot(-rd,C.xyz)); }
    pdfW=t*t/(area*cl);
    return B.rgb*att;
  }
}
// NEE with MIS: returns the unshadowed contribution and the shadow segment; the caller traces the shadow ray
vec3 prepareNEE(Lobes Lb, Mat m, vec3 p, vec3 gn, vec3 v, bool ts, vec2 uL, float uPick, out vec3 sro, out vec3 srd, out float sdist){
  sdist=0.0; sro=p; srd=vec3(0,0,1);
  if(uNumLights==0) return vec3(0);
  float sel; int i=pickLight(p, m.n, ts, uPick, sel); if(i<0) return vec3(0);
  vec3 wl; float dist, pdfW;
  vec3 Le=sampleLight(i,p,uL,wl,dist,pdfW);
  if(dot(Le,Le)==0.0) return vec3(0);
  float bp; vec3 f=evalLobes(Lb,m,v,wl,bp);
  if(dot(f,f)==0.0) return vec3(0);
  float side=dot(wl,gn)>0.0?1.0:-1.0;
  sro=p+gn*side*2e-3; srd=wl; sdist=dist-0.01;
  if(pdfW==0.0) return f*Le/sel;                       // delta light
  float pl=sel*pdfW; float w=pl*pl/(pl*pl+bp*bp);
  return f*Le*w/pl;
}
// BSDF-sampled ray hitting analytic lights (MIS counterpart of directLight)
vec3 lightHitsMIS(vec3 ro, vec3 rd, float tmax, vec3 pp, vec3 pn, bool ts, float bsdfPdf){
  vec3 L=vec3(0);
  for(int i=ZERO;i<MAXL;i++){ if(i>=uNumLights) break;
    float pdfW; vec3 Le=hitLight(i,ro,rd,tmax,pdfW); if(pdfW<=0.0||dot(Le,Le)==0.0) continue;
    float pl=lightSelPdf(i,pp,pn,ts)*pdfW; float w=bsdfPdf*bsdfPdf/(bsdfPdf*bsdfPdf+pl*pl);
    L+=Le*w; }
  return L;
}

#ifndef SDF_WAVE_PASS
// ---------------- integrator ----------------
vec3 clampC(vec3 c){ float mx=max(c.r,max(c.g,c.b)); return mx>uClampInd? c*(uClampInd/mx) : c; }
vec3 gAovA; vec3 gAovN; float gAovZ; bool gAovSet;
// states of the single tracing loop
#define ST_TRACE 0
#define ST_SHADOW 1
#define ST_SHEXIT 2
#define ST_EXIT 3
vec3 radiance(vec3 ro, vec3 rd){
  vec3 L=vec3(0), thr=vec3(1);
  bool deltaPrev=true; vec3 pp=ro, pn=vec3(0,0,1); bool pts=false; float pdfPrev=1.0; float minRough=0.0; int nDelta=0;
  gAovSet=false; gAovA=vec3(0); gAovN=vec3(0); gAovZ=0.0; float tAcc=0.0;
  int b=0; int st=ST_TRACE;
  // pending shadow segment
  vec3 shC=vec3(0), sro=vec3(0), srd=vec3(0,0,1); float sLeft=0.0; int layers=0; bool endAfter=false;
  // pending continuation after the shadow test / exit
  vec3 nro=ro, nrd=rd; bool frosted=false; vec3 exitN=vec3(0);
  for(int it=ZERO;it<64;it++){
    vec3 o, d; float tm; int kind;
    if(st==ST_TRACE){ if(b>uMaxBounce+nDelta || b>=16) break; o=ro; d=rd; tm=TMAX; kind=0; }
    else if(st==ST_SHADOW){ o=sro; d=srd; tm=sLeft; kind=1; }
    else { o=sro; d=srd; tm=2.0; kind=2; }   // ST_SHEXIT / ST_EXIT: sro = point just inside the solid
    vec2 hit; float t=march(o,d,tm,kind,hit);
    if(st==ST_SHADOW){
      bool done=true;
      if(t<0.0){ L+= b<=1 ? shC : clampC(shC); }                        // visible (b counts the vertex already)
      else if(layers<3 && shadowPass(hit.y)){ shC*=uShadowT; layers++; sro=sro+srd*(t+2e-4); sLeft-=t; st=ST_SHEXIT; done=false; }
      if(done){ if(endAfter) break; st=ST_TRACE; ro=nro; rd=nrd; }
      continue;
    }
    if(st==ST_SHEXIT){ sro=sro+srd*(t+2e-3); sLeft-=t+2e-3; st= sLeft>0.0 ? ST_SHADOW : ST_TRACE;
      if(st==ST_SHADOW) continue;
      L+= b<=1 ? shC : clampC(shC); if(endAfter) break; ro=nro; rd=nrd; continue; }
    if(st==ST_EXIT){ // left a thin transmissive sheet
      if(frosted){ vec3 nd=cosineDir(exitN,vec2(rnd(),rnd())); ro=sro+srd*t+nd*2e-3; rd=nd; deltaPrev=false; pts=true; pdfPrev=max(dot(nd,exitN),1e-4)/PI; }
      else ro=sro+srd*(t+2e-3);
      st=ST_TRACE; continue; }
    // ---- ST_TRACE: a surface (or the sky) ----
    if(!deltaPrev) L+=clampC(thr*lightHitsMIS(ro,rd,t<0.0?1e9:t,pp,pn,pts,pdfPrev));
    if(t<0.0){ vec3 c=thr*uEnv; L+= b==0?c:clampC(c); if(!gAovSet){ gAovSet=true; gAovA=clamp(uEnv,0.0,1.0); gAovN=-rd; gAovZ=TMAX; } break; }
    gFootBase=gFoot+0.002*float(b); // after a bounce, coarser detail is fine
    vec3 p=ro+rd*t; vec3 gn=calcNormal(p,t); tAcc+=t;
    Mat m=defaultMat(gn); getMaterial(int(hit.y+0.5), p, m);
    bool front=dot(rd,gn)<0.0; if(!front){ m.n=-m.n; gn=-gn; }
    if(dot(m.n,-rd)<0.0) m.n=normalize(m.n+gn*(0.01-dot(m.n,-rd)));   // keep shading normal on the visible side
    if(deltaPrev || uEmisGI==1){ vec3 c=thr*m.emit; L+= (b==0||deltaPrev)?c:clampC(c); }
    b++;
    if(m.trans>0.0 && (m.trans>=1.0 || rnd()<m.trans)){
      float ci=max(dot(-rd,gn),0.0); nDelta++; deltaPrev=true;
      if(m.thin>0.5){
        float F=fresnelDiel(ci,m.ior); F=2.0*F/(1.0+F);
        if(rnd()<F){ rd=reflect(rd,gn); ro=p+gn*2e-3; }
        else { thr*=m.albedo; sro=p-gn*2e-4; srd=rd; frosted=m.rough>0.25; exitN=-gn; pp=p; pn=-gn; st=ST_EXIT; }
      } else {
        float eta=front?1.0/m.ior:m.ior; float F=fresnelDiel(ci,1.0/eta);
        vec3 tdir=refract(rd,gn,eta);
        if(rnd()<F || dot(tdir,tdir)==0.0){ rd=reflect(rd,gn); ro=p+gn*2e-3; }
        else { rd=normalize(tdir); ro=p-gn*2e-3; thr*=m.albedo; }
      }
      continue;
    }
    if(!gAovSet){ gAovSet=true; gAovA=dot(m.emit,m.emit)>0.0? vec3(1) : clamp(m.albedo,0.0,1.0); gAovN=m.n; gAovZ=tAcc; }
    vec3 v=-rd; bool ts=m.difTrans>0.0;
    Lobes Lb=buildLobes(m, v, minRough);
    int dimB=3*b-2; vec2 uPick=rnd2(dimB+2);
    float sd; shC=thr*prepareNEE(Lb,m,p,gn,v,ts,rnd2(dimB),uPick.x,sro,srd,sd); sLeft=sd; layers=0;
    // sample the BSDF (the continuation runs after the shadow segment)
    vec3 l=sampleLobes(Lb,m,v,rnd2(dimB+1),uPick.y);
    float pdf; vec3 f=evalLobes(Lb,m,v,l,pdf);
    endAfter=false;
    if(pdf<=1e-7 || dot(f,f)==0.0) endAfter=true;
    else {
      thr*=f/pdf;
      if(b>=3){ float q=clamp(max(thr.r,max(thr.g,thr.b)),0.05,0.95); if(rnd()>q) endAfter=true; else thr/=q; }
    }
    float side=dot(l,gn)>0.0?1.0:-1.0;
    pp=p; pn=m.n; pts=ts; pdfPrev=pdf; deltaPrev=false; minRough=max(minRough,0.2);
    nro=p+gn*side*2e-3; nrd=l;
    if(sd>0.0 && dot(shC,shC)>0.0) st=ST_SHADOW;
    else { if(endAfter) break; ro=nro; rd=nrd; }
  }
  return L;
}

#ifdef SDF_PREVIEW
vec3 previewShade(vec3 ro, vec3 rd){ // fast: albedo * (ambient + key) * AO-ish, for the interactive viewer and blockout checks
  vec2 hit; float t=march(ro,rd,TMAX,0,hit); if(t<0.0) return uEnv;
  vec3 p=ro+rd*t; vec3 n=calcNormal(p,t); Mat m=defaultMat(n); getMaterial(int(hit.y+0.5),p,m);
  if(dot(n,rd)>0.0) n=-n;
  if(uMode==2) return m.n*0.5+0.5;
  if(uMode==3) return m.albedo;
  if(uMode==4) return vec3(fract(hit.y*0.137),fract(hit.y*0.371),fract(hit.y*0.713));
  if(uMode==5){ float s=0.0; for(int i=ZERO;i<MAXL;i++){ if(i>=uNumLights) break; if(lightWeight(i,p,n,false)>0.0) s+=1.0; } return vec3(s/max(float(uNumLights),1.0)); }
  float ao=0.0; for(int i=ZERO+1;i<=5;i++){ float h=0.03*float(i*i); ao+=(h-map(p+n*h).x)/h; } ao=clamp(1.0-ao*0.2,0.0,1.0);
  float key=max(dot(m.n,normalize(vec3(0.3,-0.5,0.8))),0.0);
  return m.albedo*ao*(0.35+0.65*key)+m.emit*0.05;
}
#endif

void main(){
  ivec2 px=ivec2(gl_FragCoord.xy);
  vec4 acc=texelFetch(uAccum,px,0), a1=texelFetch(uAux1,px,0), a2=texelFetch(uAux2,px,0);
  gPix=pcg(uint(px.x)*1973u+uint(px.y)*9277u+0x2545F491u);
  gPixAngle=1.0/uFpx;
  vec3 sum=vec3(0), sa=vec3(0), sn=vec3(0); float sm=0.0, sz=0.0;
  for(int s=ZERO;s<64;s++){ if(s>=uSpp) break;
    gSample=uint(uSampleBase+s);
    gSeed=pcg(gPix^pcg(gSample*26699u+uint(uFrame)))|1u;
    vec2 j=(uMode==0)?rnd2(0):vec2(0.5);
    vec2 pc=vec2(gl_FragCoord.x-0.5+j.x, uRes.y-(gl_FragCoord.y-0.5+j.y)); // top-left origin
    vec3 cv=vec3(pc.x-uRes.x*0.5, pc.y-uRes.y*0.5, uFpx);
    vec3 rd=normalize(uCamR*cv);
    gFootBase=0.0;
    vec3 c;
#ifdef SDF_PREVIEW
    c=previewShade(uCamPos,rd);
#else
    c=radiance(uCamPos,rd); sa+=gAovA; sn+=gAovN; sz+=gAovZ;
#endif
    if(!(c.r==c.r)||!(c.g==c.g)||!(c.b==c.b)||c.r>1e20||c.g>1e20||c.b>1e20) c=vec3(0); // NaN / inf guard
    sum+=c; float l=lum(c); sm+=l*l;
  }
  outColor=acc+vec4(sum,float(uSpp));
  outAux1=a1+vec4(sa,sm);
  outAux2=a2+vec4(sn,sz);
}
#endif // SDF_WAVE_PASS
