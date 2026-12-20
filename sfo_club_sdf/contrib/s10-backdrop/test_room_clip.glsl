// S10 test helper only (NOT part of room.json): the room ceiling clipped to the work room,
// so the lounge's own ceiling shows through the glass.  Used with "defines": ["RB_NO_CEILING"].
// // @replaces is deliberately not used; the test scene sets the define.
void map_test_room_clip(vec3 p, inout vec2 res){
  float reg = backdrop_region(p);
  addObj(res, max(3.12 - p.z, -reg), float(M_ACOUSTIC));
  // header above the storefront head, 2.95..3.12, along the glass line and the return
  addObj(res, max(max(2.95 - p.z, p.z - 3.2), abs(reg + 0.05) - 0.05), float(M_DRYWALL));
}
