// ============================================================================
// Library helpers (owned by S18; no geometry of its own, no ids).  Put it after the modules it uses.
// (It began as adapters for room-bound materials; every owner has since exported local-frame shading.)
//
//   lib_latticeStrip(...)         a panel of the SFO triangle lattice: rows x cols equilateral triangles of
//                                 side S, members W wide, from lattice_tri/lattice_triCell; returns the member
//                                 distance, the nearest moss cell (from a bit mask) and the nearest member's
//                                 centre line for lattice_shade().
// Owner APIs that replaced the adapters this file used to hold: stone_shade (stone), chair_shadeLocal + chair_upperFrame (chair),
// fixtures_printShade / fixtures_signShade (fixtures), lattice_shade / lattice_triCell (lattice),
// arch_tileShade (arch), fur_credenzaP (furniture).
// ============================================================================
void map_lib_adapt(vec3 p, inout vec2 res){ }


#ifdef LATTICE_WOOD
// q2: panel-plane point, origin at the bottom centre of the strip, x across, y up.
// out: dm = 2D member distance (clipped mid-triangle at the ends), cellD/cell = nearest masked cell,
//      ea/edir = a point on / the direction of the nearest member centre line.
void lib_latticeStrip(vec2 q2, float S, float W, int rows, int cols, uint mossMask,
                      out float dm, out float cellD, out float cell, out vec2 ea, out vec2 edir){
  float Hh = S*0.8660254; dm = 1e9; cellD = 1e9; cell = -1.0; float be = 1e9; ea = vec2(0); edir = vec2(1,0);
  int z0 = min(int(gFoot), 0);
  for(int r=z0;r<rows;r++) for(int k=z0;k<cols;k++){
    float cx = (float(k) - float(cols-1)*0.5)*S*0.5; bool up = ((k+r)%2==0); float y0 = float(r)*Hh, y1 = y0+Hh;
    vec2 a = up?vec2(cx-S*0.5,y0):vec2(cx-S*0.5,y1), b = up?vec2(cx+S*0.5,y0):vec2(cx+S*0.5,y1), c = up?vec2(cx,y1):vec2(cx,y0);
    dm = min(dm, lattice_tri(q2, a, b, c, W));
    int t = r*cols+k;
    if(((mossMask >> uint(t)) & 1u) == 1u){ float dc = lattice_triCell(q2, a, b, c, W); if(dc < cellD){ cellD = dc; cell = float(t); } }
    for(int e=0;e<3;e++){ vec2 p0 = e==0?a:(e==1?b:c), p1 = e==0?b:(e==1?c:a);
      float de = sdSeg2(q2, p0, p1); if(de < be){ be = de; ea = p0; edir = normalize(p1-p0); } }
  }
  dm = max(dm, abs(q2.x) - float(cols-1)*S*0.25 - W*0.5);
  dm = max(dm, abs(q2.y - float(rows)*Hh*0.5) - float(rows)*Hh*0.5 - W*0.5);
}
#endif
