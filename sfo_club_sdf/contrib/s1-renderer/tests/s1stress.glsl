// S1 stress scene: every BSDF lobe and every light type in a 5 x 4 x 3 m room.
void map_s1stress(vec3 p, inout vec2 res){
  addObj(res, -sdBox(p-vec3(2.5,2.0,1.5), vec3(2.5,2.0,1.5)), p.z<0.01?float(M_LVP_OAK):float(M_DRYWALL));
  addObj(res, sdSphere(p-vec3(1.0,2.4,0.3),0.3), float(M_CHROME));
  addObj(res, sdSphere(p-vec3(2.0,1.8,0.25),0.25), 1101.0);                         // solid glass
  addObj(res, sdBox(p-vec3(3.3,1.6,0.45),vec3(0.35,0.004,0.45)), float(M_GLASS));   // thin glass pane
  addObj(res, sdRoundBox(p-vec3(3.6,2.8,0.25),vec3(0.4,0.3,0.25),0.01), float(M_QUARTZ)); // coated
  addObj(res, sdRoundBox(p-vec3(1.6,3.2,0.2),vec3(0.35,0.35,0.2),0.03), float(M_FELT_BLACK)); // sheen
  addObj(res, sdRoundBox(p-vec3(4.4,1.4,0.2),vec3(0.2,0.2,0.2),0.02), 1102.0);       // grey felt, sheen
  addObj(res, sdBox(p-vec3(2.6,3.5,1.0),vec3(0.3,0.002,0.4)), float(M_LEAF));       // translucent sheet, lit from behind
  addObj(res, sdBox(p-vec3(2.5,3.96,2.9),vec3(2.0,0.02,0.01)), float(M_LED_WARM));   // LED strip (matches rect light)
}
bool mat_s1stress(int id, vec3 p, inout Mat m){
  if(id==1101){ m.albedo=vec3(0.98); m.rough=0.0; m.trans=1.0; m.ior=1.5; m.thin=0.0; return true; }
  if(id==1102){ m.albedo=srgbHex(0x6a6e74); m.rough=1.0; m.spec=0.0; m.sheen=vec3(0.5); m.sheenRough=0.4; return true; }
  return false;
}
