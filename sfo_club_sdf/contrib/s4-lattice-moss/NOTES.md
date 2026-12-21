# S4 lattice + moss (module `lattice`, ids 300-301)

`modules/lattice.glsl`: the teak triangle lattice on the x = 0 wall and the preserved-moss panels in six of its cells.

## Layout (traced, not random)
- I rectified IMG_4965 onto the member front plane (x = 0) with the solved camera (`tools/` in this folder: see the
  overlay workflow below) and ran a line detector on it. **Every diagonal is at exactly +-60 deg**, so the lattice is
  equilateral-triangle geometry with horizontal rails at irregular heights (z 0.14 bottom, 0.53, 0.87, 1.33, 1.89, 2.96 top).
- Members: 75 mm face, front plane x = 0, back x = -0.11 (runs 1 cm into S3's stone face at -0.10). End posts at
  y = 0.04 (door jamb) and y = 6.60 (desk-wall corner). The top rail sits under the soffit (z 3.0).
- `tools/layout.json` is the source of truth: 27 members, each a centre line (`+ c`: z = sqrt3 (y - c), `- d`:
  z = sqrt3 (d - y), `h z`, `v y`) with two end references (the centre lines it butts into) and a rank.
  `tools/gen_layout.py layout.json ../../modules/lattice.glsl` rewrites the GENERATED block (arrays + spatial bins).
- y 2.6 .. 6.64 matches IMG_4965 to roughly a member width. **y < 2.6 is not visible in any photo** (IMG_4963 only
  shows a sliver at the door) and is a plausible continuation of the same +-60 grid at 1.0 m pitch.
- Moss cells (from IMG_4965/4967/4963): the upright triangle above the 1.89 rail at y 4.0-5.0 (this is IMG_4967),
  the lower-left parallelogram (y 3.2-3.9, z < 0.87), the lower-middle trapezoid between rails 0.53 and 0.87, the
  right trapezoid between rails 1.33 and 1.89 at the corner, the small inverted triangle at the top right, and one
  floor triangle near the door (IMG_4963 shows moss at floor level there).

## Geometry
- 2D: each member = |distance to centre line| - w/2, clipped by its two cut half-planes; members are unioned, then
  extruded with 3 mm eased edges (`lattice_extrude`).
- Joints: members are ranked (full rails/posts 3, "/" diagonals 2, "\" diagonals 1, short rails 0). A lower member
  butts into a higher one; the joint shows as a 1.4 mm wide, 1.2 mm deep V-groove along the through member's edge
  (only while gFoot < 3 mm), and as a darkened line in the material at any distance.
- Moss (`moss_panel`): mat plane at x = -0.082 + cushion clumps on a 3 cm jittered grid (3x3 neighbourhood, smooth
  union) + 1.2 cm sub-clumps (2x2) + frizzy fbm tips faded by gFoot; clump tops at about x = -0.06 .. -0.045, so
  the moss sits 4.5-6 cm behind the member faces as in IMG_4967. Distances are scaled by 0.7.
- Speed: a 17 x 6 grid of (y, z) bins lists which members and moss cells can be within 10 cm; only those are
  evaluated, and the whole module returns after one box test away from the wall.

## Materials
- 300 teak veneer: straight grain along each member (the owning member is found per point), veneer leaves 1.1 m
  long with a small tone step, per-member tone, fine pores, satin (rough ~0.4). Colour picks match S5's
  `woods_spec_teak()` so the lattice and any other teak agree. I kept my own shader rather than calling woods
  functions so a woods API change cannot break this module.
- 301 moss: near-black crevices -> dark forest green -> yellow-green tips by height in the clump, dye-batch patches,
  sparse pale fibres.

## Reusable API
- `lattice_member2(q, ln, ca, cb, w)` one member; `lattice_sdTri(q,a,b,c)` exact triangle sdf (<0 inside);
  `lattice_tri(q,a,b,c,w)` a closed triangle frame on centre lines a-b-c; `lattice_triCell(q,a,b,c,w[,tuck])` the
  open cell inside it, inset to the member edges and tucked 6 mm under them (for moss / backer);
  `lattice_extrude(d2,x,front,back,ease)`.
- `moss_panel(l,seed)` / `moss_shade(l,seed,m)`: l.x = height above the moss mat, l.yz in-plane.
- `lattice_shade(q2, dir, [depth,] seed, [seam,] m)`: the teak veneer for any member (q2 relative to a point on the
  centre line, dir along the member). Set the global `lattice_shadeAxis` to the panel normal axis if it is not x.
- Ids 300/301 look up this room's layout. Other scenes use their own ids (or `W_TEAK_LATTICE`) and call
  `lattice_shade` / `moss_shade`. `#define SDF_NO_ROOM` turns `map_lattice` off.

## Look-dev
`lookdev.json` = blockout + lattice under a studio rect light (fast, clean); previews `preview_*.png`.
`lattice_test.json` = room modules + cameras `S4_4967` (the moss triangle), `S4_moss_macro`, `S4_joint`, `S4_wall`,
`S4_door` (made by `tools/mkcam.py [module filters]`).

## Known gaps
- The layout left of y = 2.6 is invented.
- The lattice's back is open (no side reveals at the ends beyond the posts).
- No denoiser yet, so path-traced previews are grainy; the wood grain only reads at 64+ spp.
- Layout tools: `rect2.py` (rectify a photo onto the wall plane with a metre grid), `lsd.py` (line segments on the
  rectified photo), `overlay.py layout.json IMG_4965 out.jpg` (member outlines drawn over the photo).

## Requests
- S1: this module adds ~15-20 s of SwiftShader compile time per render, almost none of tracing time (a 40 px and a
  300 px preview take the same time). `map()` is inlined at every call site in pt.glsl; calling it from one loop
  (e.g. the normal as `for(int i=ZERO;i<4;i++)` the iq way, and AO/shadow through a single non-unrolled loop) would
  cut compile time for every module.
- (Resolved) the shared room.json lost its WebGL context around 22:15; with the current shared core it renders fine.
