// ============================================================================
// SFO SDF core library: primitives, operators, noise.  Units: metres, Z up.
// All primitives are centred at the origin; move the POINT, not the shape:
//     d = sdBox(p - vec3(1,2,0.5), vec3(0.5,0.3,0.5));
// Keep functions exact (true Euclidean distance) where you can.  If a function
// is only a bound (displacement, twist, noise), scale it down (e.g. *0.7) so
// the tracer never oversteps.
// ============================================================================
#define PI 3.14159265359
// Level-of-detail hint: approximate pixel footprint (metres) at the point being evaluated.
// The tracer updates it as rays march; use it to fade sub-pixel detail, e.g.
//   float k = smoothstep(0.004, 0.0005, gFoot);  d -= k * microRelief(p);
float gFoot = 0.001;
// ZERO is always 0 but the compiler can't know it: start loops at ZERO (for(int i=ZERO;i<8;i++)) so ANGLE/spirv-opt
// don't unroll them.  Every unrolled loop that contains map() or noise multiplies shader size and compile time.
uniform int uZero;
#define ZERO uZero
float gPixAngle = 0.0006;   // radians per pixel of the current camera (set by the tracer)
#define TAU 6.28318530718

// ---------- hashing / noise ----------
uint pcg(uint v){ uint s=v*747796405u+2891336453u; uint w=((s>>((s>>28u)+4u))^s)*277803737u; return (w>>22u)^w; }
float hash11(float p){ return float(pcg(floatBitsToUint(p)))/4294967295.0; }
float hash21(vec2 p){ return float(pcg(floatBitsToUint(p.x)^pcg(floatBitsToUint(p.y))))/4294967295.0; }
float hash31(vec3 p){ return float(pcg(floatBitsToUint(p.x)^pcg(floatBitsToUint(p.y)^pcg(floatBitsToUint(p.z)))))/4294967295.0; }
vec2  hash22(vec2 p){ uint a=pcg(floatBitsToUint(p.x)^pcg(floatBitsToUint(p.y))); return vec2(a, pcg(a))/4294967295.0; }
vec3  hash33(vec3 p){ uint a=pcg(floatBitsToUint(p.x)^pcg(floatBitsToUint(p.y)^pcg(floatBitsToUint(p.z)))); uint b=pcg(a); return vec3(a,b,pcg(b))/4294967295.0; }
// integer-lattice hashes (stable for cell ids)
float ihash2(ivec2 c){ return float(pcg(uint(c.x)*1597334677u ^ pcg(uint(c.y))))/4294967295.0; }
float ihash3(ivec3 c){ return float(pcg(uint(c.x)*1597334677u ^ pcg(uint(c.y)*3812015801u ^ pcg(uint(c.z)))))/4294967295.0; }

float vnoise(vec3 p){ // value noise, smooth, [0,1]
  vec3 i=floor(p), f=fract(p); f=f*f*(3.0-2.0*f);
  ivec3 c=ivec3(i);
  return mix(mix(mix(ihash3(c),ihash3(c+ivec3(1,0,0)),f.x),mix(ihash3(c+ivec3(0,1,0)),ihash3(c+ivec3(1,1,0)),f.x),f.y),
             mix(mix(ihash3(c+ivec3(0,0,1)),ihash3(c+ivec3(1,0,1)),f.x),mix(ihash3(c+ivec3(0,1,1)),ihash3(c+ivec3(1,1,1)),f.x),f.y),f.z);
}
float vnoise2(vec2 p){ vec2 i=floor(p), f=fract(p); f=f*f*(3.0-2.0*f); ivec2 c=ivec2(i);
  return mix(mix(ihash2(c),ihash2(c+ivec2(1,0)),f.x),mix(ihash2(c+ivec2(0,1)),ihash2(c+ivec2(1,1)),f.x),f.y); }
float fbm(vec3 p, int oct){ float a=0.5, s=0.0; for(int i=ZERO;i<8;i++){ if(i>=oct) break; s+=a*vnoise(p); p=p*2.03+vec3(1.7,9.2,3.1); a*=0.5; } return s; }
float fbm2(vec2 p, int oct){ float a=0.5, s=0.0; for(int i=ZERO;i<8;i++){ if(i>=oct) break; s+=a*vnoise2(p); p=p*2.03+vec2(1.7,9.2); a*=0.5; } return s; }
// Worley/voronoi: returns (F1, F2, cell id hash)
vec3 voronoi3(vec3 p){ vec3 i=floor(p), f=fract(p); float d1=8.0,d2=8.0,id=0.0;
  for(int z=ZERO-1;z<=1;z++)for(int y=ZERO-1;y<=1;y++)for(int x=ZERO-1;x<=1;x++){ vec3 g=vec3(x,y,z); vec3 o=hash33(i+g); vec3 r=g+o-f; float d=dot(r,r);
    if(d<d1){d2=d1;d1=d;id=hash31(i+g+17.0);} else if(d<d2) d2=d; }
  return vec3(sqrt(d1),sqrt(d2),id); }
vec3 voronoi2(vec2 p){ vec2 i=floor(p), f=fract(p); float d1=8.0,d2=8.0,id=0.0;
  for(int y=ZERO-1;y<=1;y++)for(int x=ZERO-1;x<=1;x++){ vec2 g=vec2(x,y); vec2 o=hash22(i+g); vec2 r=g+o-f; float d=dot(r,r);
    if(d<d1){d2=d1;d1=d;id=hash21(i+g+17.0);} else if(d<d2) d2=d; }
  return vec3(sqrt(d1),sqrt(d2),id); }

// ---------- primitives (exact unless noted) ----------
float sdSphere(vec3 p, float r){ return length(p)-r; }
float sdBox(vec3 p, vec3 b){ vec3 q=abs(p)-b; return length(max(q,0.0))+min(max(q.x,max(q.y,q.z)),0.0); }
float sdRoundBox(vec3 p, vec3 b, float r){ vec3 q=abs(p)-b+r; return length(max(q,0.0))+min(max(q.x,max(q.y,q.z)),0.0)-r; }
float sdBox2(vec2 p, vec2 b){ vec2 d=abs(p)-b; return length(max(d,0.0))+min(max(d.x,d.y),0.0); }
float sdCylZ(vec3 p, float r, float h){ vec2 d=abs(vec2(length(p.xy),p.z))-vec2(r,h); return min(max(d.x,d.y),0.0)+length(max(d,0.0)); } // axis Z, half-height h
float sdRoundCylZ(vec3 p, float r, float h, float rr){ vec2 d=vec2(length(p.xy)-r+rr, abs(p.z)-h+rr); return min(max(d.x,d.y),0.0)+length(max(d,0.0))-rr; }
float sdCapsule(vec3 p, vec3 a, vec3 b, float r){ vec3 pa=p-a, ba=b-a; float h=clamp(dot(pa,ba)/dot(ba,ba),0.0,1.0); return length(pa-ba*h)-r; }
float sdTorusZ(vec3 p, float R, float r){ return length(vec2(length(p.xy)-R,p.z))-r; }
float sdPlaneZ(vec3 p){ return p.z; }
float sdSeg2(vec2 p, vec2 a, vec2 b){ vec2 pa=p-a, ba=b-a; float h=clamp(dot(pa,ba)/dot(ba,ba),0.0,1.0); return length(pa-ba*h); }
// cone frustum along Z from z=-h (radius r1) to z=+h (radius r2)
float sdCappedConeZ(vec3 p, float h, float r1, float r2){
  vec2 q=vec2(length(p.xy),p.z); vec2 k1=vec2(r2,h), k2=vec2(r2-r1,2.0*h);
  vec2 ca=vec2(q.x-min(q.x,(q.y<0.0)?r1:r2), abs(q.y)-h); vec2 cb=q-k1+k2*clamp(dot(k1-q,k2)/dot(k2,k2),0.0,1.0);
  float s=(cb.x<0.0&&ca.y<0.0)?-1.0:1.0; return s*sqrt(min(dot(ca,ca),dot(cb,cb))); }
// extrude a 2D distance d2 (in xy) along z with half-height h
float opExtrude(float d2, float pz, float h){ vec2 w=vec2(d2,abs(pz)-h); return min(max(w.x,w.y),0.0)+length(max(w,0.0)); }
// revolve: use vec2(length(p.xy)-o, p.z) as the 2D point

// 2D polygon (up to 16 pts) signed distance — caller passes array + count
float sdPolygon(vec2 p, vec2 v[16], int n){
  float d=dot(p-v[0],p-v[0]); float s=1.0;
  for(int i=ZERO,j=n-1;i<16;j=i,i++){ if(i>=n) break; vec2 e=v[j]-v[i]; vec2 w=p-v[i];
    vec2 b=w-e*clamp(dot(w,e)/dot(e,e),0.0,1.0); d=min(d,dot(b,b));
    bvec3 c=bvec3(p.y>=v[i].y,p.y<v[j].y,e.x*w.y>e.y*w.x); if(all(c)||all(not(c))) s*=-1.0; }
  return s*sqrt(d); }

// ---------- operators ----------
float opU(float a, float b){ return min(a,b); }
float opS(float a, float b){ return max(a,-b); }        // a minus b
float opI(float a, float b){ return max(a,b); }
float smin(float a, float b, float k){ float h=max(k-abs(a-b),0.0)/k; return min(a,b)-h*h*k*0.25; }
float smax(float a, float b, float k){ return -smin(-a,-b,k); }
// result vec2(dist, materialId): keep nearest
vec2 U(vec2 a, vec2 b){ return a.x<b.x?a:b; }
void  addObj(inout vec2 res, float d, float mat){ if(d<res.x) res=vec2(d,mat); }
// rotations
mat2 rot2(float a){ float c=cos(a), s=sin(a); return mat2(c,s,-s,c); }
vec3 rotZ(vec3 p, float a){ p.xy=rot2(a)*p.xy; return p; }   // rotate POINT by +a (use -a to rotate shape by a)
// limited repetition along one axis: cell index returned in id
float opRepLim(float x, float s, float lo, float hi, out float id){ id=clamp(round(x/s),lo,hi); return x-s*id; }
// cheap bounding test: skip expensive sub-scenes when far
#define BOUND(p, c, h, res) (sdBox((p)-(c),(h)) < (res).x)
