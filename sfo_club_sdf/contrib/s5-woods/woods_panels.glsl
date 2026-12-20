// S5 look-dev panel scene: every shared woods/floor/textile id on plausible geometry.
void map_woods_panels(vec3 p, inout vec2 res){
  // floor: LVP (x<0) | carpet (x>0), black transition strip on the seam
  addObj(res, p.z, float(p.x < 0.0 ? W_LVP_FLOOR : W_CARPET_GREY));
  addObj(res, sdRoundBox(p - vec3(0.0, 0.0, 0.0), vec3(0.022, 3.0, 0.006), 0.004), float(W_EDGE_STRIP));
  // back wall: felt + oak slats (left), black base along it
  if(sdBox(p - vec3(-0.9, 1.25, 1.0), vec3(0.8, 0.1, 1.05)) < res.x){
    addObj(res, sdBox(p - vec3(-0.9, 1.28, 1.0), vec3(0.75, 0.02, 1.0)), float(W_FELT_BACK));
    float k; float lx = opRepLim(p.x + 0.9, 0.06, -12.0, 12.0, k);
    addObj(res, sdRoundBox(vec3(lx, p.y - 1.245, p.z - 1.0), vec3(0.02, 0.0125, 1.0), 0.0015), float(WOODS_SLAT_ID(int(k) + 12)));
  }
  addObj(res, sdBox(p - vec3(0.0, 1.33, 0.05), vec3(1.7, 0.02, 0.05)), float(W_BASE_BLACK));
  // teak lattice on the right wall (x = 1.0, members in the y-z plane)
  if(sdBox(p - vec3(1.0, 0.6, 1.0), vec3(0.1, 0.8, 1.1)) < res.x){
    vec2 q = p.yz - vec2(0.6, 1.0);
    float dv = sdBox2(q - vec2(-0.3, 0.0), vec2(0.04, 1.0));
    float a1 = radians(60.0); vec2 d1 = vec2(cos(a1), sin(a1));
    float dd1 = abs(dot(q, vec2(-d1.y, d1.x))) - 0.04;
    float a2 = radians(-60.0); vec2 d2 = vec2(cos(a2), sin(a2));
    float dd2 = abs(dot(q - vec2(0.2, 0.0), vec2(-d2.y, d2.x))) - 0.04;
    float clip = sdBox2(q, vec2(0.6, 1.0));
    float dz = p.x - 0.94;
    addObj(res, opExtrude(max(dv, clip), dz, 0.06), float(WOODS_TEAK_ID(WOODS_TEAK_ANGLE(PI*0.5))));
    addObj(res, opExtrude(max(dd1, clip), dz, 0.059), float(WOODS_TEAK_ID(WOODS_TEAK_ANGLE(a1))));
    addObj(res, opExtrude(max(dd2, clip), dz, 0.058), float(WOODS_TEAK_ID(WOODS_TEAK_ANGLE(a2 + PI))));
  }
  // walnut desk top + modesty panel
  addObj(res, sdRoundBox(p - vec3(0.35, 0.45, 0.735), vec3(0.45, 0.3, 0.0125), 0.002), float(W_WALNUT_DESK));
  addObj(res, sdBox(p - vec3(0.35, 0.72, 0.4), vec3(0.42, 0.01, 0.32)), float(W_WALNUT_DESK));
  // oak cabinet (vertical grain) with black toe kick; curved-ish bench block with black top
  addObj(res, sdRoundBox(p - vec3(-0.75, 0.75, 0.47), vec3(0.32, 0.22, 0.38), 0.002), float(W_OAK_CABINET));
  addObj(res, sdBox(p - vec3(-0.75, 0.77, 0.045), vec3(0.3, 0.19, 0.045)), float(W_BASE_BLACK));
  addObj(res, sdRoundBox(p - vec3(-0.6, -0.1, 0.2), vec3(0.28, 0.16, 0.2), 0.002), float(W_OAK_CABINET));
  addObj(res, sdRoundBox(p - vec3(-0.6, -0.1, 0.415), vec3(0.3, 0.18, 0.018), 0.006), float(W_BENCH_TOP));
}
