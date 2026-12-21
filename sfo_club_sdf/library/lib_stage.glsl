// ============================================================================
// Library turntable stage (owned by S18, ids 1100..1109).
// A neutral photo cyclorama: floor z = 0 that sweeps up (fillet radius LIB_STAGE_R) into a back wall at
// y = LIB_STAGE_Y.  Mid-grey (albedo ~0.4), matte, with a faint 10 cm / 1 m grid on the floor for scale.
// Scene switch: LIB_STAGE_NOGRID.
// ============================================================================
#define LIB_STAGE_ID 1100
#ifndef LIB_STAGE_Y
#define LIB_STAGE_Y 2.2
#endif
const float LIB_STAGE_R = 1.2;

float lib_stage_sdf(vec3 p){
  float a = p.z, b = LIB_STAGE_Y - p.y, r = LIB_STAGE_R;
  if(a > 0.0 && b > 0.0 && a < r && b < r) return r - length(vec2(r - a, r - b));
  return min(a, b);
}
void map_lib_stage(vec3 p, inout vec2 res){ addObj(res, lib_stage_sdf(p), float(LIB_STAGE_ID)); }
bool mat_lib_stage(int id, vec3 p, inout Mat m){
  if(id != LIB_STAGE_ID) return false;
  m.albedo = srgbHex(0xa9a8a4) * (0.97 + 0.06*vnoise(p*7.0)); m.rough = 0.85; m.spec = 0.03; m.metal = 0.0;
#ifndef LIB_STAGE_NOGRID
  if(p.z < 0.01){
    float fw = max(gFoot, 2e-4);
    vec2 g1 = abs(fract(p.xy*10.0 + 0.5) - 0.5)/10.0, g2 = abs(fract(p.xy + 0.5) - 0.5);
    float l1 = 1.0 - smoothstep(0.0008, 0.0008 + fw, min(g1.x, g1.y));
    float l2 = 1.0 - smoothstep(0.0018, 0.0018 + fw, min(g2.x, g2.y));
    m.albedo *= 1.0 - 0.10*l1 - 0.25*l2;
  }
#endif
  return true;
}
