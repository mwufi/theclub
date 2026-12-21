// ============================================================================
// S12 realtime shading (bake/rt.glsl).  Appended after the scene + core/pt.glsl (main renamed), so it uses the
// path tracer's own BSDF lobes (buildLobes/evalLobes: GGX + multiscatter, coat, sheen, diffuse transmission),
// light sampling (sampleLight: rects, spheres, spots, IES profiles), glass-in-shadow rule and DFG table.
// Per pixel, per frame: 1 jittered primary ray -> live direct light with SDF soft shadows (every light when there
// are few, else RIS-picked) + baked L1-SH irradiance probes (with DDGI-style visibility) x short-range SDF AO for
// diffuse indirect + one traced reflection for glossy surfaces + thin glass pass-through.
// Temporal accumulation: depth-validated reprojection (static scene => no ghosting), Catmull-Rom history
// resampling while moving, exact running average while still (converges like the path tracer).
// map() is inlined at one call site per loop (trace, normal, shadow, AO, exit): see core/pt.glsl "tracing".
// ============================================================================
uniform vec2  uJitter;        // subpixel offset in [0,1)^2
uniform vec3  uPrevCamPos;
uniform mat3  uPrevCamR;
uniform float uPrevFpx;
uniform int   uStatic;        // camera unchanged since last frame
uniform float uMaxHist;       // cap of the running-average sample count
uniform sampler2D uHistC, uHistD;
uniform highp sampler3D uProbes;
uniform vec3  uGridMin;
uniform ivec3 uGridN;
uniform float uSpacing;
uniform int   uHasProbes;
uniform int   uShadowAll;     // shadow every light if count <= this, else RIS
uniform int   uPicks;         // RIS: shadowed light picks per pixel per frame (1..2)
uniform float uAO;            // AO strength on indirect (0..1)
uniform float uGI;            // indirect multiplier (1 = physically matched to the bake)
uniform int   uView;          // 0 full, 1 direct only, 2 indirect only, 3 AO, 4 albedo, 5 normal, 6 probe irradiance
uniform int   uReflect;       // trace reflections for glossy surfaces
uniform int   uSteps;         // primary ray step budget

uint rt_seed;
float rt_rnd(){ rt_seed=pcg(rt_seed); return float(rt_seed)/4294967295.0; }

// ---------------- tracing (realtime LOD: hit tolerance = a fraction of the pixel footprint) ----------------
float rt_trace(vec3 ro, vec3 rd, float tmax, int steps, float footBase, out vec2 hit){
  float t=0.0; hit=vec2(0.0,-1.0); vec2 r=vec2(1e9,0.0);
  for(int i=ZERO;i<512;i++){ if(i>=steps) break;
    vec3 p=ro+rd*t; gFoot=max(footBase+t*gPixAngle,2e-4); r=map(p);
    if(r.x<1.5e-4+gFoot*0.35){ hit=r; return t; }
    t+=r.x; if(t>tmax) return -1.0;
  }
  if(r.x<0.03){ hit=r; return t; } // step budget ran out right at a surface: accept (avoids holes)
  return -1.0;
}
vec3 rt_normal(vec3 p, float e){ vec3 n=vec3(0);
  for(int i=ZERO;i<4;i++){ vec3 k=0.5773*(2.0*vec3(float(((i+3)>>1)&1),float((i>>1)&1),float(i&1))-1.0); n+=k*map(p+k*e).x; }
  return normalize(n); }
float rt_exitSolid(vec3 ro, vec3 rd){ float t=0.0;
  for(int i=ZERO;i<64;i++){ float d=-map(ro+rd*t).x; if(d<1e-4) return t; t+=max(d,2e-4); if(t>2.0) break; } return t; }
// Soft shadow toward a jittered light point: hard occlusion test over the whole segment (as pt.glsl, thin glass
// lets light through at uShadowT per pane), plus IQ's penumbra estimate with a sharp cone (the jitter already
// integrates the light's area; this only smooths motion). The last 8 cm before the light (its own housing /
// ceiling) are left out of the penumbra term.
float rt_shadow(vec3 ro, vec3 rd, float tmax, float k){
  float res=1.0, t=0.004, ph=1e9, tr=1.0; bool inGlass=false;
  for(int i=ZERO;i<256;i++){
    gFoot=0.006+t*0.004;                 // shadow rays need no sub-centimetre detail: modules take their cheap LOD
    vec2 m=map(ro+rd*t); float h=m.x;
    if(inGlass){ if(h>1e-4){ inGlass=false; ph=1e9; } else { t+=max(-h,0.002); if(t>=tmax) break; continue; } }
    if(h<1e-4+t*5e-5){ if(shadowPass(m.y)){ tr*=uShadowT; inGlass=true; t+=0.002; continue; } return 0.0; }
    if(t<tmax-0.08){ float y=h*h/(2.0*ph), d=sqrt(max(h*h-y*y,0.0)); res=min(res,k*d/max(t-y,1e-4)); }
    ph=h; t+=min(h,0.4); if(t>=tmax) break;     // exact sphere-tracing steps (a minimum step skips thin housings)
  }
  res=clamp(res,0.0,1.0); return tr*res*res*(3.0-2.0*res);
}
float rt_ao(vec3 p, vec3 n){ // short-range occlusion only (< ~12 cm): the probes already carry the large-scale part
  float occ=0.0, sca=1.0; gFoot=0.006;
  for(int i=ZERO;i<4;i++){ float h=0.01+0.035*float(i); float d=map(p+n*h).x; occ+=max(h-d,0.0)*sca; sca*=0.75; }
  return clamp(1.0-3.0*occ,0.0,1.0);
}

// ---------------- direct light ----------------
float rt_lightSize(int i){ vec4 A=uL[i*LV], B=uL[i*LV+1], D=uL[i*LV+3], E=uL[i*LV+4];
  return A.w<0.5? B.w : 0.5*min(length(D.xyz),length(E.xyz)); }
vec2 rt_lightU(int i, uint base){ uint s=pcg(base^(uint(i)*2654435761u)); uint s2=pcg(s); return vec2(float(s),float(s2))/4294967295.0; }
// one-sample NEE estimate of light i (unshadowed), same sampler as the path tracer
vec3 rt_lightC(int i, Lobes Lb, Mat m, vec3 p, vec3 gn, vec3 v, uint base, out vec3 wl, out float dist){
  float pdfW; vec3 Le=sampleLight(i,p,rt_lightU(i,base),wl,dist,pdfW);
  if(dot(Le,Le)==0.0 || dist<=0.0) return vec3(0);
  if(dot(wl,gn)<=0.0 && Lb.pT<=0.0) return vec3(0);
  float bp; vec3 f=evalLobes(Lb,m,v,wl,bp);
  return pdfW>0.0? f*Le/pdfW : f*Le;
}
// Few lights: exact sum, each shadowed.  Many: RIS, nPick lights picked with p_i ~ unshadowed contribution,
// estimator W*V_i.  Written with ONE rt_shadow call site (code size).
vec3 rt_direct(Lobes Lb, Mat m, vec3 p, vec3 v, vec3 gn, int nPick){
  if(uNumLights==0) return vec3(0);
  uint base=pcg(rt_seed+777u); rt_rnd();
  vec3 sum=vec3(0); float W=0.0;
  bool all=uNumLights<=uShadowAll;
  if(!all){ for(int i=ZERO;i<MAXL;i++){ if(i>=uNumLights) break;
      vec3 wl; float dist; W+=lum(rt_lightC(i,Lb,m,p,gn,v,base,wl,dist)); }
    if(W<=0.0) return vec3(0); }
  int rounds=all?1:nPick;
  for(int s=ZERO;s<2;s++){ if(s>=rounds) break;
    float x=rt_rnd()*W, acc=0.0;
    for(int i=ZERO;i<MAXL;i++){ if(i>=uNumLights) break;
      vec3 wl; float dist; vec3 c=rt_lightC(i,Lb,m,p,gn,v,base,wl,dist); float w=lum(c); if(w<=0.0) continue;
      acc+=w; if(!all && acc<x) continue;
      float side=dot(wl,gn)>0.0?1.0:-1.0;
      float k=clamp(dist/max(rt_lightSize(i)*2.0,1e-3),16.0,64.0);
      sum+=c*(all?1.0:W/(w*float(nPick)))*rt_shadow(p+gn*side*2e-3,wl,dist-0.01,k);
      if(!all) break;
    }
  }
  return sum;
}

// ---------------- baked irradiance probes ----------------
#define RT_TX 6   // texels per probe (bake.mjs layout v2)
vec4 rt_probe(ivec3 c, int k){ return texelFetch(uProbes,ivec3(c.x*RT_TX+k,c.y,c.z),0); }
vec3 rt_irradiance(vec3 p, vec3 n, vec3 gn){
  if(uHasProbes==0) return vec3(0);
  vec3 q=p+gn*(0.2*uSpacing)+n*(0.05*uSpacing);          // normal offset against self-shadowing / leaks
  vec3 g=clamp((q-uGridMin)/uSpacing, vec3(0), vec3(uGridN-1)-1e-3);
  ivec3 b=ivec3(floor(g)); vec3 f=g-vec3(b);
  vec3 s0=vec3(0), sx=vec3(0), sy=vec3(0), sz=vec3(0); float wsum=0.0;
  vec3 a0=vec3(0), ax=vec3(0), ay=vec3(0), az=vec3(0); float asum=0.0;   // fallback without the visibility term
  for(int k=ZERO;k<8;k++){ ivec3 o=ivec3(k&1,(k>>1)&1,(k>>2)&1); ivec3 c=min(b+o,uGridN-1);
    vec3 tri=mix(1.0-f,f,vec3(o)); float w=tri.x*tri.y*tri.z;
    vec4 t0=rt_probe(c,0), t1=rt_probe(c,1), t2=rt_probe(c,2), t3=rt_probe(c,3), t4=rt_probe(c,4), t5=rt_probe(c,5);
    vec3 pp=uGridMin+vec3(c)*uSpacing+vec3(t1.a,t2.a,t3.a);   // relocated probe position
    vec3 dv=q-pp; float r=length(dv); vec3 dir=dv/max(r,1e-4);
    float bf=(dot(-dir,n)+1.0)*0.5; w*=bf*bf+0.05;              // DDGI-style backface weight
    w*=t0.a>0.5?1.0:0.02;                                        // probes stuck inside geometry (filled by the bake)
    a0+=w*t0.rgb; ax+=w*t1.rgb; ay+=w*t2.rgb; az+=w*t3.rgb; asum+=w;
    // visibility: the probe's mean first-hit distance toward q (6 axis bins); q beyond it = behind a surface
    vec3 pd=max(dir,0.0), nd=max(-dir,0.0); pd*=pd; nd*=nd;
    float D=dot(pd,vec3(t4.x,t4.z,t5.x))+dot(nd,vec3(t4.y,t4.w,t5.y));
    float vis=clamp((D*1.15+0.03-r)/(0.25*D+0.03),0.0,1.0); w*=vis*vis+0.002;
    s0+=w*t0.rgb; sx+=w*t1.rgb; sy+=w*t2.rgb; sz+=w*t3.rgb; wsum+=w; }
  if(wsum<0.02*asum){ s0=a0; sx=ax; sy=ay; sz=az; wsum=asum; }
  s0/=wsum; sx/=wsum; sy/=wsum; sz/=wsum;
  // irradiance from L1 radiance SH: E(n) = pi*Y0*c0 + (2pi/3)*Y1*(c1.n), L1 damped so E stays >= 0 (no ringing)
  vec3 e0=PI*0.282095*s0; vec3 E;
  for(int c=0;c<3;c++){ vec3 e1=(2.0*PI/3.0)*0.488603*vec3(sx[c],sy[c],sz[c]); float l=length(e1);
    float s=l>1e-6?min(1.0,0.97*e0[c]/l):0.0; E[c]=e0[c]+s*dot(e1,n); }
  return max(E,vec3(0));
}

// ---------------- shading ----------------
// One loop, one call site each for trace / normal / material / direct / AO.  Segment 0 is the camera ray;
// glass is passed through (probe-lit reflection + straight transmission); a glossy opaque hit continues as one
// reflection segment whose hit gets direct light (1 pick) + probe diffuse.
vec3 rt_shade(vec3 ro, vec3 rd, out float tFirst){
  vec3 L=vec3(0), thr=vec3(1); tFirst=-1.0; float tAcc=0.0; bool refl=false;
  for(int seg=ZERO;seg<5;seg++){
    vec2 hit; float t=rt_trace(ro,rd,refl?25.0:TMAX,refl?128:(seg==0?uSteps:160),refl?gFoot+0.002:0.0,hit);
    if(t<0.0){ L+=thr*uEnv; break; }
    if(!refl){ tAcc+=t; if(tFirst<0.0) tFirst=tAcc; }
    vec3 p=ro+rd*t; vec3 gn=rt_normal(p,refl?max(2e-4,t*2e-3):max(2e-4,gFoot*0.5));
    Mat m=defaultMat(gn); getMaterial(int(hit.y+0.5),p,m);
    bool front=dot(rd,gn)<0.0; if(!front){ m.n=-m.n; gn=-gn; }
    if(dot(m.n,-rd)<0.0) m.n=normalize(m.n+gn*(0.01-dot(m.n,-rd)));
    if(!refl){ if(uView==4) return m.albedo; if(uView==5) return m.n*0.5+0.5; }
    L+=thr*m.emit;
    if(m.trans>=0.5 && !refl){ // glass: probe reflection + straight pass-through (thin sheet)
      float ci=max(dot(-rd,gn),0.0); float F=fresnelDiel(ci,m.ior); F=2.0*F/(1.0+F);
      L+=thr*F*rt_irradiance(p,reflect(rd,gn),gn)*uGI/PI;
      thr*=m.albedo*(1.0-F);
      float te=rt_exitSolid(p-gn*2e-4,rd); ro=p+rd*(te+2e-3); tAcc+=te+2e-3;
      continue;
    }
    vec3 v=-rd;
    Lobes Lb=buildLobes(m,v,refl?0.2:0.0);
    vec3 dir=rt_direct(Lb,m,p,v,gn,refl?1:uPicks);
    vec3 E=rt_irradiance(p,m.n,gn)*uGI;
    vec3 Et=Lb.pT>0.0? rt_irradiance(p,-m.n,-gn)*uGI : vec3(0);       // diffuse transmission (leaves, paper)
    vec3 difK=Lb.coatAtt*(Lb.kd+0.5*Lb.sheen)/PI;                     // sheen ~ half its colour as extra diffuse
    if(refl){ L+=thr*(dir+difK*E+Lb.coatAtt*Lb.kt/PI*Et); break; }
    float ao=mix(1.0,rt_ao(p,gn),uAO);
    if(uView==3) return vec3(ao);
    float nv=max(dot(m.n,v),1e-4);
    vec2 ab=dfg(nv,max(m.rough,0.0)); vec3 Fs=(Lb.f0*ab.x+ab.y)*Lb.msComp*Lb.coatAtt*(Lb.pS>0.0?1.0:0.0);
    vec2 abc=dfg(nv,m.coatRough); float Fc=m.coat*(0.04*abc.x+abc.y);
    vec3 diff=(difK*E+Lb.coatAtt*Lb.kt/PI*Et)*ao;
    if(uView==1){ L+=thr*dir; break; }
    if(uView==6){ L=E/PI; break; }
    if(uView==2) dir=vec3(0);
    L+=thr*(dir+diff);
    vec3 Fall=Fs+vec3(Fc); if(dot(Fall,Fall)==0.0) break;
    float gr=Fc>lum(Fs)?m.coatRough:m.rough;                         // the lobe that dominates the reflection
    vec3 R=reflect(rd,m.n);
    if(uReflect>0 && gr<0.35){ // glossy: trace it (jittered inside the lobe; accumulates to a blurred reflection)
      float a=gr*gr; vec3 j=normalize(vec3(rt_rnd()-0.5,rt_rnd()-0.5,rt_rnd()-0.5)); R=normalize(R+j*a*0.8);
      if(dot(R,gn)<0.0) R=reflect(R,gn);
      thr*=Fall*ao; ro=p+gn*3e-3; rd=R; refl=true; continue;
    }
    L+=thr*rt_irradiance(p,R,gn)*uGI/PI*Fall*ao; break;
  }
  return L;
}

void main(){
  ivec2 px=ivec2(gl_FragCoord.xy);
  rt_seed=pcg(uint(px.x)*1973u+uint(px.y)*9277u+uint(uFrame)*26699u)|1u;
  gSeed=rt_seed; gPix=rt_seed; gSample=uint(uFrame);
  gPixAngle=1.0/uFpx; gFootBase=0.0;
  vec2 pc=vec2(gl_FragCoord.x-0.5+uJitter.x, uRes.y-(gl_FragCoord.y-0.5+uJitter.y));   // same convention as pt.glsl
  vec3 rd=normalize(uCamR*vec3(pc.x-uRes.x*0.5, pc.y-uRes.y*0.5, uFpx));
  float t; vec3 c=rt_shade(uCamPos,rd,t);
  if(!(c.r==c.r)||!(c.g==c.g)||!(c.b==c.b)||c.r>1e20||c.g>1e20||c.b>1e20) c=vec3(0);
  // ---- temporal accumulation ----
  vec3 hist=vec3(0); float hc=0.0;
  if(uStatic==1){ vec4 d=texelFetch(uHistD,px,0); if((d.x<0.0)==(t<0.0)){ hist=texelFetch(uHistC,px,0).rgb; hc=d.y; } }
  else if(t>0.0){
    vec3 P=uCamPos+rd*t; vec3 q=transpose(uPrevCamR)*(P-uPrevCamPos);
    if(q.z>1e-3){
      vec2 pp=q.xy/q.z*uPrevFpx+uRes*0.5;                  // previous frame, top-left pixel coords
      vec2 f=vec2(pp.x-0.5, uRes.y-pp.y-0.5); ivec2 b=ivec2(floor(f)); vec2 w=f-vec2(b);
      float dPrev=length(P-uPrevCamPos); float ws=0.0; bool allIn=true; vec3 lo=vec3(1e9), hi=vec3(-1e9);
      for(int k=0;k<4;k++){ ivec2 o=ivec2(k&1,k>>1); ivec2 s=b+o;
        if(any(lessThan(s,ivec2(0)))||any(greaterThanEqual(s,ivec2(uRes)))){ allIn=false; continue; }
        vec4 d=texelFetch(uHistD,s,0);
        if(d.x<0.0 || abs(d.x-dPrev)>0.01+0.03*dPrev){ allIn=false; continue; }
        float bw=(o.x==1?w.x:1.0-w.x)*(o.y==1?w.y:1.0-w.y); vec3 hcol=texelFetch(uHistC,s,0).rgb;
        hist+=bw*hcol; hc+=bw*d.y; ws+=bw; lo=min(lo,hcol); hi=max(hi,hcol); }
      if(ws>0.05){ hist/=ws; hc/=ws; hc*=min(1.0,ws*1.5); } else { hist=vec3(0); hc=0.0; }
      // all 4 inner taps agree: sharper Catmull-Rom resample (bilinear history blurs a little more every frame)
      if(allIn && b.x>=1 && b.y>=1 && b.x+2<int(uRes.x) && b.y+2<int(uRes.y)){
        vec2 t1=w, t2=t1*t1, t3=t2*t1;
        vec2 w0=-0.5*t3+t2-0.5*t1, w1=1.5*t3-2.5*t2+1.0, w2=-1.5*t3+2.0*t2+0.5*t1, w3=0.5*t3-0.5*t2;
        vec3 cr=vec3(0); float cw=0.0;
        for(int j=0;j<4;j++){ float wy=j==0?w0.y:j==1?w1.y:j==2?w2.y:w3.y;
          for(int i=0;i<4;i++){ float wx=i==0?w0.x:i==1?w1.x:i==2?w2.x:w3.x;
            cr+=wx*wy*texelFetch(uHistC,b+ivec2(i-1,j-1),0).rgb; cw+=wx*wy; } }
        hist=clamp(cr/cw,lo,hi);
      }
    }
  }
  float n=min(hc+1.0,uMaxHist);
  vec3 o=hc>0.0?mix(hist,c,1.0/n):c;
  outColor=vec4(o,1.0); outAux1=vec4(t,hc>0.0?n:1.0,0.0,0.0); outAux2=vec4(0.0);
}
