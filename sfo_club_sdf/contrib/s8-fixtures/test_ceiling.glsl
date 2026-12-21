// Test-only stand-in for S2's ceiling: the blockout ceiling plane with fixtures_ceiling_cut() removed.
// Used by test_fixtures_cut.json to check the recessed build of the S8 ceiling devices.
// @replaces RB_NO_CEILING ARCH_CEILING_CUT_FIXTURES
float fixtures_ceiling_cut(vec3 p);
void map_test_ceiling(vec3 p, inout vec2 res){
  float d = max(3.12 - p.z, -fixtures_ceiling_cut(p));
  d = max(d, p.z - 3.6);
  addObj(res, d, float(M_ACOUSTIC));
}
