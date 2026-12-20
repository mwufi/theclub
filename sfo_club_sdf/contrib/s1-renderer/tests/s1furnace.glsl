// White furnace: spheres in a uniform white environment. An energy-conserving, non-absorbing BSDF renders as env.
void map_s1furnace(vec3 p, inout vec2 res){
  for(int i=0;i<6;i++){ float d=sdSphere(p-vec3(float(i)*1.2-3.0,0.0,0.0),0.5); addObj(res,d,float(1001+i)); }
}
bool mat_s1furnace(int id, vec3 p, inout Mat m){
  if(id<1001||id>1006) return false;
  m.albedo=vec3(1.0); m.spec=0.04; m.metal=0.0;
  if(id==1001){ m.spec=0.0; m.rough=1.0; }                 // pure Lambert
  else if(id==1002){ m.metal=1.0; m.rough=0.2; }           // white metal, glossy
  else if(id==1003){ m.metal=1.0; m.rough=0.6; }
  else if(id==1004){ m.metal=1.0; m.rough=1.0; }           // rough metal: needs multiple-scattering compensation
  else if(id==1005){ m.rough=0.5; }                        // white dielectric with spec
  else if(id==1006){ m.rough=0.5; m.coat=1.0; m.coatRough=0.1; } // coated white
  return true;
}
