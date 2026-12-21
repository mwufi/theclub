// ===== S12 probe bake (bake/bake_probe.glsl) =====
// Appended after core/pt.glsl (main renamed by bake/shaders.mjs), so radiance() is exactly the path tracer the
// offline renders use, and core/engine.js's SDF.pass() drives it (all PT uniforms, ping-pong accumulation).
// The render target is one texel per probe (texW x texH >= probe count).
//  GI pass (default): each pass adds uSpp stratified rays per probe; radiance projected on L1 SH, raw sums packed
//    outColor = (s0.rgb, sx.r)  outAux1 = (sx.gb, sy.rg)  outAux2 = (sy.b, sz.rgb)      (s* = sum L*{1,dx,dy,dz})
//  BK_DEPTH pass: visibility, DDGI-style: mean first-hit distance per axis bin, plus relocation + validity
//    outColor = sum t*w (+x,-x,+y,-y)   outAux1 = (sum t*w (+z,-z), valid, 0)   outAux2 = (offset xyz, 0)
//    w = max(0, +-d.axis)^2 ; E[w] = 1/6 per bin.
// Probe rays do not count emission at their first hit unless the scene sets emissiveGI (BK_PROBE_FIRST patch in
// shaders.mjs): the viewer adds the matching analytic lights live, so counting the emitters too would double them.
uniform vec3  bk_gridMin;
uniform ivec3 bk_gridN;
uniform float bk_spacing;
uniform int   bk_texW;
uniform int   bk_total;   // total rays per probe over the whole pass sequence (Fibonacci stratification)
uniform float bk_foot;    // LOD: pixel-angle equivalent for GI rays
uniform float bk_clamp;   // per-ray radiance cap (linear)
bool BK_PROBE_FIRST=true;

mat3 bk_randRot(uint s){ // uniform random rotation from a unit quaternion
  s=pcg(s); float u1=float(s)/4294967295.0; s=pcg(s); float u2=float(s)/4294967295.0; s=pcg(s); float u3=float(s)/4294967295.0;
  vec4 q=vec4(sqrt(1.0-u1)*sin(TAU*u2), sqrt(1.0-u1)*cos(TAU*u2), sqrt(u1)*sin(TAU*u3), sqrt(u1)*cos(TAU*u3));
  float x=q.x,y=q.y,z=q.z,w=q.w;
  return mat3(1.0-2.0*(y*y+z*z), 2.0*(x*y+w*z), 2.0*(x*z-w*y),
              2.0*(x*y-w*z), 1.0-2.0*(x*x+z*z), 2.0*(y*z+w*x),
              2.0*(x*z+w*y), 2.0*(y*z-w*x), 1.0-2.0*(x*x+y*y));
}

void main(){
  ivec2 px=ivec2(gl_FragCoord.xy);
  vec4 a0=texelFetch(uAccum,px,0), a1=texelFetch(uAux1,px,0), a2=texelFetch(uAux2,px,0);
  int i=px.y*bk_texW+px.x; int N=bk_gridN.x*bk_gridN.y*bk_gridN.z;
  if(i>=N){ outColor=a0; outAux1=a1; outAux2=a2; return; }
  ivec3 g=ivec3(i%bk_gridN.x, (i/bk_gridN.x)%bk_gridN.y, i/(bk_gridN.x*bk_gridN.y));
  vec3 base=bk_gridMin+vec3(g)*bk_spacing, p=base;
  gPixAngle=bk_foot; gFoot=bk_foot; gFootBase=0.0;
  // relocate probes that sit in or right next to geometry (DDGI-style), staying inside their own cell
  float margin=0.3*bk_spacing;
  for(int k=ZERO;k<8;k++){ float d=map(p).x; if(d>=margin) break;
    vec3 n=calcNormal(p,0.0); p+=n*max(margin-d,0.005);
    p=clamp(p, base-vec3(0.45*bk_spacing), base+vec3(0.45*bk_spacing)); }
  float valid=map(p).x>0.25*margin?1.0:0.0;
  gPix=pcg(uint(i)*2654435761u+0x2545F491u);
  mat3 R=bk_randRot(pcg(uint(i)*2654435761u+3u)|1u);
#ifdef BK_DEPTH
  vec4 dA=vec4(0); vec2 dZ=vec2(0);
  for(int s=ZERO;s<64;s++){ if(s>=uSpp) break;
    int k=uFrame*uSpp+s; float z=1.0-(2.0*float(k)+1.0)/float(bk_total); float r=sqrt(max(0.0,1.0-z*z)); float ph=float(k)*2.39996323;
    vec3 d=R*vec3(r*cos(ph), r*sin(ph), z);
    vec2 hit; float t=valid>0.5?march(p,d,8.0,0,hit):0.0; if(t<0.0) t=8.0;
    vec3 pos=max(d,0.0), neg=max(-d,0.0); pos*=pos; neg*=neg;
    dA+=t*vec4(pos.x,neg.x,pos.y,neg.y); dZ+=t*vec2(pos.z,neg.z); }
  outColor=a0+dA; outAux1=vec4(a1.xy+dZ,valid,0.0); outAux2=vec4(p-base,0.0);
#else
  vec3 s0=vec3(0), s1=vec3(0), s2=vec3(0), s3=vec3(0);
  for(int s=ZERO;s<64;s++){ if(s>=uSpp) break;
    gSample=uint(uSampleBase+s);
    gSeed=pcg(gPix^pcg(gSample*26699u+uint(uFrame)))|1u;
    int k=uFrame*uSpp+s; float z=1.0-(2.0*float(k)+1.0)/float(bk_total); float r=sqrt(max(0.0,1.0-z*z)); float ph=float(k)*2.39996323;
    vec3 d=R*vec3(r*cos(ph), r*sin(ph), z);
    gFootBase=0.0;
    vec3 L=valid>0.5?radiance(p,d):vec3(0);
    if(!(L.r==L.r)||!(L.g==L.g)||!(L.b==L.b)||L.r>1e20||L.g>1e20||L.b>1e20) L=vec3(0);
    float mx=max(L.r,max(L.g,L.b)); if(mx>bk_clamp) L*=bk_clamp/mx;
    s0+=L; s1+=L*d.x; s2+=L*d.y; s3+=L*d.z;
  }
  outColor=a0+vec4(s0,s1.r); outAux1=a1+vec4(s1.gb,s2.rg); outAux2=a2+vec4(s2.b,s3);
#endif
}
