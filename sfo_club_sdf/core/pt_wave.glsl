// ============================================================================
// Split ("wavefront") path tracer, S15.  Same integrator as pt.glsl's radiance(), cut at its march() call:
//   pass 1  SDF_WAVE_PASS 1  init     camera ray + empty path state (one sample per pixel)
//   pass 2  SDF_WAVE_PASS 2  march    the pending segment (camera/bounce, shadow or exit-solid) + normal at a hit
//   pass 3  SDF_WAVE_PASS 3  shade    everything radiance() does after its march: materials, NEE, BSDF sampling
//   pass 4  SDF_WAVE_PASS 4  accum    add the finished sample (+ AOVs) to the accumulation targets
// engine.js runs init, then (march, shade) up to 64 times (radiance()'s iteration cap), then accum.
// Why: on SwiftShader the single-shader tracer (march + every material in one function) runs ~4x slower than the
// same work split in two programs (contrib/s15-perf/NOTES.md).  The march program holds no material code and the
// shade program no map() code (unused functions are dropped by the compiler).
// Path state lives in 8 RGBA32UI targets (32 words, ping-ponged); the march result in 2 RGBA32F targets.
// Sampling (Sobol dims, pcg stream), footprints and every formula follow radiance() step for step; the only
// differences are direction/normal storage in octahedral f32 (~1e-7) and AOVs in half floats.
// ============================================================================
#ifdef SDF_WAVE_PASS
uniform highp usampler2D uS0, uS1, uS2, uS3, uS4, uS5, uS6, uS7;   // path state (previous)
uniform sampler2D uH0, uH1;                                        // march result: (t, id, gn.xy), (gn.z, -, -, -)
uniform int uWaveSample;                                           // index of the sample inside this pass

#define ST_TRACE 0
#define ST_SHADOW 1
#define ST_SHEXIT 2
#define ST_EXIT 3
// ---- state ----
vec3 wO; float wSLeft;              // pending segment origin; shadow distance left
vec3 wD; float wFootLast;           // pending segment direction; footprint at the last camera/bounce hit
vec3 wL; float wPdfPrev;
vec3 wThr;                          // throughput
vec3 wPP; vec3 wGN; vec3 wPN;       // previous vertex: position, geometric normal (flipped to the ray side), shading normal
vec3 wShC; vec3 wNrd;               // pending NEE contribution; continuation direction
vec3 wAovA; vec3 wAovN; float wAovZ;// AOVs (wAovZ holds the running depth tAcc until the AOV is set)
int wB, wNDelta, wSt, wLayers; bool wDeltaPrev, wPts, wFrosted, wEndAfter, wAovSet, wDone, wMinR, wSideB;

vec2 octEnc(vec3 n){ n/=(abs(n.x)+abs(n.y)+abs(n.z)); vec2 o=n.xy; if(n.z<0.0) o=(1.0-abs(n.yx))*vec2(n.x>=0.0?1.0:-1.0, n.y>=0.0?1.0:-1.0); return o; }
vec3 octDec(vec2 o){ vec3 n=vec3(o, 1.0-abs(o.x)-abs(o.y)); if(n.z<0.0) n.xy=(1.0-abs(n.yx))*vec2(n.x>=0.0?1.0:-1.0, n.y>=0.0?1.0:-1.0); return normalize(n); }
uint fb(float x){ return floatBitsToUint(x); }
float bf(uint x){ return uintBitsToFloat(x); }

void loadState(ivec2 px){
  uvec4 a=texelFetch(uS0,px,0), b=texelFetch(uS1,px,0), c=texelFetch(uS2,px,0), d=texelFetch(uS3,px,0),
        e=texelFetch(uS4,px,0), f=texelFetch(uS5,px,0), g=texelFetch(uS6,px,0), h=texelFetch(uS7,px,0);
  wO=vec3(bf(a.x),bf(a.y),bf(a.z)); wSLeft=bf(a.w);
  wD=vec3(bf(b.x),bf(b.y),bf(b.z)); wFootLast=bf(b.w);
  wL=vec3(bf(c.x),bf(c.y),bf(c.z)); wPdfPrev=bf(c.w);
  wThr=vec3(bf(d.x),bf(d.y),bf(d.z)); gSeed=d.w;
  wPP=vec3(bf(e.x),bf(e.y),bf(e.z)); uint I=e.w;
  wShC=vec3(bf(f.x),bf(f.y),bf(f.z));
  wGN=octDec(vec2(bf(g.x),bf(g.y))); wNrd=octDec(vec2(bf(g.z),bf(g.w)));
  wPN=octDec(vec2(bf(h.x),bf(h.y)));
  vec2 a0=unpackHalf2x16(f.w), a1=unpackHalf2x16(h.z), a2=unpackHalf2x16(h.w);
  wAovA=vec3(a0, a1.x); wAovZ=a1.y; wAovN=octDec(a2);   // meaningful only once wAovSet
  wB=int(I&31u); wNDelta=int((I>>5u)&63u); wSt=int((I>>11u)&3u); wLayers=int((I>>13u)&3u);
  wDeltaPrev=(I&(1u<<15u))!=0u; wPts=(I&(1u<<16u))!=0u; wFrosted=(I&(1u<<17u))!=0u; wEndAfter=(I&(1u<<18u))!=0u;
  wAovSet=(I&(1u<<19u))!=0u; wDone=(I&(1u<<20u))!=0u; wMinR=(I&(1u<<21u))!=0u; wSideB=(I&(1u<<22u))!=0u;
}
uint packInts(){
  return uint(wB&31) | (uint(min(wNDelta,63))<<5u) | (uint(wSt)<<11u) | (uint(wLayers)<<13u)
    | (wDeltaPrev?1u<<15u:0u) | (wPts?1u<<16u:0u) | (wFrosted?1u<<17u:0u) | (wEndAfter?1u<<18u:0u)
    | (wAovSet?1u<<19u:0u) | (wDone?1u<<20u:0u) | (wMinR?1u<<21u:0u) | (wSideB?1u<<22u:0u);
}

#if SDF_WAVE_PASS==1 || SDF_WAVE_PASS==3
layout(location=0) out uvec4 oS0; layout(location=1) out uvec4 oS1; layout(location=2) out uvec4 oS2; layout(location=3) out uvec4 oS3;
layout(location=4) out uvec4 oS4; layout(location=5) out uvec4 oS5; layout(location=6) out uvec4 oS6; layout(location=7) out uvec4 oS7;
void storeState(){
  vec2 g=octEnc(wGN), r=octEnc(wNrd), n=octEnc(wPN);
  oS0=uvec4(fb(wO.x),fb(wO.y),fb(wO.z),fb(wSLeft));
  oS1=uvec4(fb(wD.x),fb(wD.y),fb(wD.z),fb(wFootLast));
  oS2=uvec4(fb(wL.x),fb(wL.y),fb(wL.z),fb(wPdfPrev));
  oS3=uvec4(fb(wThr.x),fb(wThr.y),fb(wThr.z),gSeed);
  oS4=uvec4(fb(wPP.x),fb(wPP.y),fb(wPP.z),packInts());
  oS5=uvec4(fb(wShC.x),fb(wShC.y),fb(wShC.z),packHalf2x16(wAovA.xy));
  oS6=uvec4(fb(g.x),fb(g.y),fb(r.x),fb(r.y));
  oS7=uvec4(fb(n.x),fb(n.y),packHalf2x16(vec2(wAovA.z,wAovZ)),packHalf2x16(dot(wAovN,wAovN)>0.0?octEnc(wAovN):vec2(0)));
}
vec3 clampC(vec3 c){ float mx=max(c.r,max(c.g,c.b)); return mx>uClampInd? c*(uClampInd/mx) : c; }
// radiance()'s "break" and "continue ... st=ST_TRACE": the next camera/bounce segment, or the end of the path
void wNextTrace(vec3 ro, vec3 rd){ wSt=ST_TRACE; wO=ro; wD=rd; if(wB>uMaxBounce+wNDelta || wB>=16) wDone=true; }
#endif

// ---------------------------------------------------------------- pass 1: init (camera ray, empty path)
#if SDF_WAVE_PASS==1
void main(){
  ivec2 px=ivec2(gl_FragCoord.xy);
  gPix=pcg(uint(px.x)*1973u+uint(px.y)*9277u+0x2545F491u);
  gSample=uint(uSampleBase+uWaveSample);
  gSeed=pcg(gPix^pcg(gSample*26699u+uint(uFrame)))|1u;
  vec2 j=rnd2(0);
  vec2 pc=vec2(gl_FragCoord.x-0.5+j.x, uRes.y-(gl_FragCoord.y-0.5+j.y));
  vec3 rd=normalize(uCamR*vec3(pc.x-uRes.x*0.5, pc.y-uRes.y*0.5, uFpx));
  wO=uCamPos; wD=rd; wSLeft=0.0; wFootLast=0.001;
  wL=vec3(0); wPdfPrev=1.0; wThr=vec3(1); wPP=uCamPos; wGN=vec3(0,0,1); wPN=vec3(0,0,1);
  wShC=vec3(0); wNrd=rd; wAovA=vec3(0); wAovN=vec3(0); wAovZ=0.0;
  wB=0; wNDelta=0; wSt=ST_TRACE; wLayers=0; wDeltaPrev=true; wPts=false; wFrosted=false; wEndAfter=false;
  wAovSet=false; wDone=false; wMinR=false; wSideB=false;
  storeState();
}
#endif

// ---------------------------------------------------------------- pass 2: march (the only map() code)
#if SDF_WAVE_PASS==2
layout(location=0) out vec4 oH0; layout(location=1) out vec4 oH1;
void main(){
  ivec2 px=ivec2(gl_FragCoord.xy);
  loadState(px);
  gPixAngle=1.0/uFpx;
  if(wDone){ oH0=vec4(-1.0,-1.0,0,0); oH1=vec4(0); return; }
  float tm; int kind;
  if(wSt==ST_TRACE){ tm=TMAX; kind=0; gFootBase= wB==0 ? 0.0 : wFootLast+0.002*float(wB-1); }
  else if(wSt==ST_SHADOW){ tm=wSLeft; kind=1; }
  else { tm=2.0; kind=2; }
  gFoot=wFootLast;                                   // shadow / exit segments see the last hit's footprint, as in radiance()
  vec2 hit; float t=march(wO,wD,tm,kind,hit);
  vec3 gn=vec3(0);
  if(kind==0 && t>=0.0) gn=calcNormal(wO+wD*t,t);
  oH0=vec4(t, hit.y, gn.x, gn.y); oH1=vec4(gn.z, gFoot, 0, 0);
}
#endif

// ---------------------------------------------------------------- pass 3: shade (the only material code)
#if SDF_WAVE_PASS==3
void main(){
  ivec2 px=ivec2(gl_FragCoord.xy);
  loadState(px);
  if(wDone){ storeState(); return; }
  gPix=pcg(uint(px.x)*1973u+uint(px.y)*9277u+0x2545F491u);
  gSample=uint(uSampleBase+uWaveSample);
  gPixAngle=1.0/uFpx;
  vec4 H0=texelFetch(uH0,px,0), H1=texelFetch(uH1,px,0);
  float t=H0.x; vec2 hit=vec2(0.0,H0.y);
  int b=wB;
  vec3 L=wL, thr=wThr;
  if(wSt==ST_SHADOW){
    bool done=true;
    if(t<0.0){ L+= b<=1 ? wShC : clampC(wShC); }
    else if(wLayers<3 && shadowPass(hit.y)){ wShC*=uShadowT; wLayers++; wO=wO+wD*(t+2e-4); wSLeft-=t; wSt=ST_SHEXIT; done=false; }
    wL=L;
    if(done){ if(wEndAfter) wDone=true; else wNextTrace(wPP+wGN*(wSideB?1.0:-1.0)*2e-3, wNrd); }
    storeState(); return;
  }
  if(wSt==ST_SHEXIT){
    wO=wO+wD*(t+2e-3); wSLeft-=t+2e-3; wSt= wSLeft>0.0 ? ST_SHADOW : ST_TRACE;
    if(wSt==ST_TRACE){ L+= b<=1 ? wShC : clampC(wShC); wL=L;
      if(wEndAfter) wDone=true; else wNextTrace(wPP+wGN*(wSideB?1.0:-1.0)*2e-3, wNrd); }
    storeState(); return;
  }
  if(wSt==ST_EXIT){ // left a thin transmissive sheet (wGN = -exit normal, as stored by the thin branch below)
    vec3 exitN=-wGN, ro, rd=wD;
    if(wFrosted){ vec3 nd=cosineDir(exitN,vec2(rnd(),rnd())); ro=wO+wD*t+nd*2e-3; rd=nd; wDeltaPrev=false; wPts=true; wPdfPrev=max(dot(nd,exitN),1e-4)/PI; }
    else ro=wO+wD*(t+2e-3);
    wNextTrace(ro, rd); storeState(); return;
  }
  // ---- ST_TRACE: a surface (or the sky) ----
  vec3 ro=wO, rd=wD;
  if(!wDeltaPrev) L+=clampC(thr*lightHitsMIS(ro,rd,t<0.0?1e9:t,wPP,wPN,wPts,wPdfPrev));
  if(t<0.0){ vec3 c=thr*uEnv; L+= b==0?c:clampC(c); if(!wAovSet){ wAovSet=true; wAovA=clamp(uEnv,0.0,1.0); wAovN=-rd; wAovZ=TMAX; }
    wL=L; wDone=true; storeState(); return; }
  float gFootBase0= b==0 ? 0.0 : wFootLast+0.002*float(b-1);
  gFoot=max(gFootBase0+t*gPixAngle,2e-4);               // what march() left in gFoot at this hit
  wFootLast=gFoot;
  vec3 p=ro+rd*t; vec3 gn=vec3(H0.zw,H1.x);
  if(!wAovSet) wAovZ+=t;                                // tAcc
  Mat m=defaultMat(gn); getMaterial(int(hit.y+0.5), p, m);
  bool front=dot(rd,gn)<0.0; if(!front){ m.n=-m.n; gn=-gn; }
  if(dot(m.n,-rd)<0.0) m.n=normalize(m.n+gn*(0.01-dot(m.n,-rd)));
  if(wDeltaPrev || uEmisGI==1){ vec3 c=thr*m.emit; L+= (b==0||wDeltaPrev)?c:clampC(c); }
  b++; wB=b;
  if(m.trans>0.0 && (m.trans>=1.0 || rnd()<m.trans)){
    float ci=max(dot(-rd,gn),0.0); wNDelta++; wDeltaPrev=true;
    if(m.thin>0.5){
      float F=fresnelDiel(ci,m.ior); F=2.0*F/(1.0+F);
      if(rnd()<F){ rd=reflect(rd,gn); ro=p+gn*2e-3; wL=L; wThr=thr; wNextTrace(ro,rd); }
      else { thr*=m.albedo; wO=p-gn*2e-4; wD=rd; wFrosted=m.rough>0.25; wGN=gn; wPP=p; wPN=-gn; wSt=ST_EXIT; wL=L; wThr=thr; }
    } else {
      float eta=front?1.0/m.ior:m.ior; float F=fresnelDiel(ci,1.0/eta);
      vec3 tdir=refract(rd,gn,eta);
      if(rnd()<F || dot(tdir,tdir)==0.0){ rd=reflect(rd,gn); ro=p+gn*2e-3; }
      else { rd=normalize(tdir); ro=p-gn*2e-3; thr*=m.albedo; }
      wL=L; wThr=thr; wNextTrace(ro,rd);
    }
    storeState(); return;
  }
  if(!wAovSet){ wAovSet=true; wAovA=dot(m.emit,m.emit)>0.0? vec3(1) : clamp(m.albedo,0.0,1.0); wAovN=m.n; }  // wAovZ = tAcc
  vec3 v=-rd; bool ts=m.difTrans>0.0;
  Lobes Lb=buildLobes(m, v, wMinR?0.2:0.0);
  int dimB=3*b-2; vec2 uPick=rnd2(dimB+2);
  float sd; vec3 sro, srd; vec3 shC=thr*prepareNEE(Lb,m,p,gn,v,ts,rnd2(dimB),uPick.x,sro,srd,sd);
  vec3 l=sampleLobes(Lb,m,v,rnd2(dimB+1),uPick.y);
  float pdf; vec3 f=evalLobes(Lb,m,v,l,pdf);
  bool endAfter=false;
  if(pdf<=1e-7 || dot(f,f)==0.0) endAfter=true;
  else {
    thr*=f/pdf;
    if(b>=3){ float q=clamp(max(thr.r,max(thr.g,thr.b)),0.05,0.95); if(rnd()>q) endAfter=true; else thr/=q; }
  }
  float side=dot(l,gn)>0.0?1.0:-1.0;
  wPP=p; wPN=m.n; wGN=gn; wPts=ts; wPdfPrev=pdf; wDeltaPrev=false; wMinR=true; wSideB=side>0.0;
  wNrd=l; wEndAfter=endAfter; wL=L; wThr=thr; wShC=shC; wLayers=0;
  if(sd>0.0 && dot(shC,shC)>0.0){ wSt=ST_SHADOW; wO=sro; wD=srd; wSLeft=sd; }
  else { if(endAfter) wDone=true; else wNextTrace(p+gn*side*2e-3, l); }
  storeState();
}
#endif

// ---------------------------------------------------------------- pass 4: accumulate the finished sample
#if SDF_WAVE_PASS==4
layout(location=0) out vec4 outColor;
layout(location=1) out vec4 outAux1;
layout(location=2) out vec4 outAux2;
void main(){
  ivec2 px=ivec2(gl_FragCoord.xy);
  loadState(px);
  vec4 acc=texelFetch(uAccum,px,0), a1=texelFetch(uAux1,px,0), a2=texelFetch(uAux2,px,0);
  vec3 c=wL;
  if(!(c.r==c.r)||!(c.g==c.g)||!(c.b==c.b)||c.r>1e20||c.g>1e20||c.b>1e20) c=vec3(0);
  float l=lum(c);
  vec3 sa=wAovSet?wAovA:vec3(0), sn=wAovSet?wAovN:vec3(0); float sz=wAovSet?wAovZ:0.0;
  outColor=acc+vec4(c,1.0);
  outAux1=a1+vec4(sa,l*l);
  outAux2=a2+vec4(sn,sz);
}
#endif
#endif // SDF_WAVE_PASS
