// ============================================================================
// Material model + core palette (ids 1..99).  Modules own their id range and
// implement  bool mat_<module>(int id, vec3 p, inout Mat m)  (return true if handled).
// m.n arrives as the geometric normal; a material may bend it for bump detail
// with perturbN().  All colours are LINEAR (convert sRGB picks with srgb()).
// ============================================================================
struct Mat {
  vec3  albedo;   // base colour (diffuse, or F0 tint for metals)
  float rough;    // GGX roughness (perceptual, 0..1)
  float metal;    // 0 dielectric, 1 metal
  float spec;     // dielectric F0 (0.04 default; 0.0 = no specular lobe e.g. felt)
  vec3  emit;     // emitted radiance (W/m2/sr, before exposure)
  float trans;    // 0..1 chance of specular transmission (glass)
  float ior;      // index of refraction for transmission/fresnel
  float thin;     // 1 = thin-walled transmission (no refraction offset, e.g. sheet glass, leaves)
  vec3  n;        // shading normal (world)
  // ---- v1 lobes (S1); all default to 0 = off ----
  float coat;     // clear-coat weight 0..1 (lacquer, varnish, polished stone sealer); F0 0.04 on top of the base
  float coatRough;// clear-coat roughness
  vec3  sheen;    // sheen colour/weight (felt, velvet, fabric, moss fuzz), Charlie distribution
  float sheenRough; // sheen roughness 0..1 (0.3 satin .. 1 fuzzy)
  float difTrans; // fraction of the diffuse lobe transmitted through a thin sheet (leaves, paper, lampshades)
};
Mat defaultMat(vec3 n){ Mat m; m.albedo=vec3(0.7); m.rough=0.6; m.metal=0.0; m.spec=0.04; m.emit=vec3(0); m.trans=0.0; m.ior=1.5; m.thin=0.0; m.n=n;
  m.coat=0.0; m.coatRough=0.05; m.sheen=vec3(0); m.sheenRough=0.5; m.difTrans=0.0; return m; }
vec3 srgb(vec3 c){ return pow(c, vec3(2.2)); }
vec3 srgbHex(int h){ return srgb(vec3(float((h>>16)&255),float((h>>8)&255),float(h&255))/255.0); }
// bump: grad = world-space gradient of a height field (metres/metre)
vec3 perturbN(vec3 n, vec3 grad){ return normalize(n - (grad - dot(grad,n)*n)); }
// helper: numeric gradient of a scalar field expression, use as a macro-like pattern in modules:
//   float h0=H(p); vec3 g=vec3(H(p+e.xyy)-h0, H(p+e.yxy)-h0, H(p+e.yyx)-h0)/e.x;

// ---------- core palette ids ----------
#define M_DRYWALL      1
#define M_METAL_BLACK  2
#define M_CHROME       3
#define M_GLASS        4
#define M_GLASS_FROST  5
#define M_LVP_OAK      6
#define M_CARPET_GREY  7
#define M_STONE_FLAT   8
#define M_OAK          9
#define M_WALNUT       10
#define M_TEAK         11
#define M_FELT_BLACK   12
#define M_QUARTZ       13
#define M_CERAMIC      14
#define M_PLASTIC_W    15
#define M_PLASTIC_K    16
#define M_LEATHER_K    17
#define M_MOSS         18
#define M_LEAF         19
#define M_ACOUSTIC     20
#define M_LED_WARM     21
#define M_PAPER        22
#define M_RUBBER_K     23
#define M_EMIT_WHITE   24

float woodGrain(vec3 p, vec3 axis, float scale){ // simple ring grain along axis
  vec3 q=p*scale; float r=length(q-axis*dot(q,axis)); r+=0.6*fbm(q*vec3(0.6,0.6,0.6)*4.0,3);
  return smoothstep(0.2,0.9,fract(r*6.0)); }

bool mat_core(int id, vec3 p, inout Mat m){
  if(id==M_DRYWALL){ m.albedo=srgbHex(0xe9e6df); m.rough=0.85; }
  else if(id==M_METAL_BLACK){ m.albedo=srgbHex(0x161616); m.rough=0.45; m.spec=0.05; }
  else if(id==M_CHROME){ m.albedo=vec3(0.92,0.92,0.93); m.metal=1.0; m.rough=0.08; }
  else if(id==M_GLASS){ m.albedo=vec3(0.96,0.99,0.98); m.rough=0.0; m.trans=1.0; m.ior=1.52; m.thin=1.0; }
  else if(id==M_GLASS_FROST){ m.albedo=vec3(0.92,0.95,0.95); m.rough=0.35; m.trans=0.9; m.ior=1.52; m.thin=1.0; }
  else if(id==M_LVP_OAK){ float plank=floor(p.x/0.18); float v=ihash2(ivec2(int(plank),3)); float g=woodGrain(vec3(p.x,p.y*0.05,0.0)+v*10.0,vec3(0,1,0),3.0);
    m.albedo=mix(srgbHex(0x7a5636),srgbHex(0x9c7149),0.4*v+0.3*g); m.rough=0.55; float seam=smoothstep(0.0,0.002,abs(p.x-plank*0.18-0.0)); m.albedo*=mix(0.6,1.0,seam); }
  else if(id==M_CARPET_GREY){ float n=fbm(p*vec3(40.0,40.0,1.0),4); m.albedo=mix(srgbHex(0x55575a),srgbHex(0x8a8c8e),smoothstep(0.35,0.65,n)); m.rough=0.95; m.spec=0.02; }
  else if(id==M_STONE_FLAT){ m.albedo=srgbHex(0xe4ddd0)*(0.92+0.08*fbm(p*30.0,3)); m.rough=0.8; }
  else if(id==M_OAK){ m.albedo=mix(srgbHex(0x9a6a3c),srgbHex(0xb88a55),woodGrain(p,vec3(0,0,1),8.0)); m.rough=0.45; }
  else if(id==M_WALNUT){ m.albedo=mix(srgbHex(0x5a3c2a),srgbHex(0x7a5540),woodGrain(p,vec3(1,0,0),6.0)); m.rough=0.4; }
  else if(id==M_TEAK){ m.albedo=mix(srgbHex(0x9a5a2e),srgbHex(0xbc7a44),woodGrain(p,vec3(0,0,1),6.0)); m.rough=0.42; }
  else if(id==M_FELT_BLACK){ m.albedo=srgbHex(0x101010); m.rough=1.0; m.spec=0.0; m.sheen=vec3(0.06); m.sheenRough=0.6; }
  else if(id==M_QUARTZ){ m.albedo=srgbHex(0xf0efec); m.rough=0.3; m.spec=0.04; m.coat=1.0; m.coatRough=0.06; }
  else if(id==M_CERAMIC){ m.albedo=srgbHex(0xeeebe4); m.rough=0.5; }
  else if(id==M_PLASTIC_W){ m.albedo=srgbHex(0xeeeeea); m.rough=0.35; }
  else if(id==M_PLASTIC_K){ m.albedo=srgbHex(0x111111); m.rough=0.35; }
  else if(id==M_LEATHER_K){ m.albedo=srgbHex(0x121212); m.rough=0.4; }
  else if(id==M_MOSS){ m.albedo=mix(srgbHex(0x3d5a1c),srgbHex(0x6f8a2a),fbm(p*60.0,3)); m.rough=0.95; m.spec=0.02; }
  else if(id==M_LEAF){ m.albedo=srgbHex(0x4f7a2a); m.rough=0.5; m.difTrans=0.35; }
  else if(id==M_ACOUSTIC){ m.albedo=srgbHex(0xe8e7e2)*(0.95+0.05*vnoise(p*400.0)); m.rough=0.95; m.spec=0.02; }
  else if(id==M_LED_WARM){ m.albedo=vec3(1.0); m.emit=vec3(1.0,0.72,0.42)*40.0; }
  else if(id==M_PAPER){ m.albedo=srgbHex(0xf3f1ea); m.rough=0.9; }
  else if(id==M_RUBBER_K){ m.albedo=srgbHex(0x0c0c0c); m.rough=0.7; }
  else if(id==M_EMIT_WHITE){ m.albedo=vec3(1.0); m.emit=vec3(30.0); }
  else return false;
  return true;
}
