// S6 test studio: grey floor + cyclorama, one chair at the origin facing -Y (posed via chair_sdf).
void map_studio_chair(vec3 p, inout vec2 res){
  addObj(res, p.z, float(M_PLASTIC_W+0)*0.0+float(7001));
  addObj(res, 4.0-length(p.xy-vec2(0.0,0.6)), float(7001));
  if(sdBox(p-vec3(0,0,0.5),vec3(0.4,0.4,0.55))<res.x){ float m; float d=chair_sdf_pose(p, 3.0, 0.0, 0.0, m); addObj(res,d,m); }
}
bool mat_studio_chair(int id, vec3 p, inout Mat m){
  if(id==7001){ m.albedo=vec3(0.45); m.rough=0.8; return true; } return false; }
