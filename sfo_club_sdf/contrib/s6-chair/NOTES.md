# S6 — chairs (module `chair`, ids 500-505)

`modules/chair.glsl`: six aluminium-group-style management chairs at the desks, all SDF, no meshes.

## What's built
- **Sling**: a thin padded leather shell swept along the side profile from `sfo_club/lib/chair.py`, refitted as
  line + fillet arc + line (exact distance and arc length, no polyline facets). It sags 12 mm across the width
  and 6 mm along the seat. Cushions puff 5.5 mm toward the sitter between fused welts (50 mm pitch) and 35 % of
  that on the rear face. There's a slim groove on each welt.
- **I-beam side rails**: a 19 x 34 mm section with 5 mm flanges and a 6.5 mm web, swept in the same frame, so the
  sling sits in the inner channel. From behind you see the polished flange and from the side the dark groove.
- **Top roll** (60 mm, covers the rail ends), **front seat roll**, **chrome back bow** 105 mm below the top
  (flat across, sweeping up into clamp blocks on the rail flanges).
- **Loop arms**: a closed polished loop (13 x 24 mm section, 50 mm corners) with two yokes to the rail, plus a
  black leather pad on top. The pad top is at 0.68 m, so it clears the 0.74 desk.
- Under-seat spider with drop links, a black mechanism, a tilt knob and a height lever.
- **Base**: chrome gas-lift piston, cast hub, 5 tapered legs by polar repetition (one leg evaluated per point),
  tip bosses, and twin-wheel casters. Each caster has its own trailing angle from the chair seed.
- **Per chair**: base rotation, swivel (upper part only, ±0.12 rad alternating), tilt about the mechanism pivot
  (the pulled-out chair is tilted 4°, the others 0-2°).

## Materials
| id | name | look |
|---|---|---|
| 500 | CHAIR_LEATHER | near-black leather (#161515), roughness 0.36-0.5 from soft crease noise, voronoi pebble grain as bump (fades with `gFoot`), stitch rows 4.2 mm either side of each welt (dashed, a touch glossier), dark seam line |
| 501 | CHAIR_HIDE | the same leather without stitches (rolls, arm pads) |
| 502 | CHAIR_ALU | polished cast aluminium, roughness 0.07-0.12 with low-frequency casting waviness in the normal |
| 503 | CHAIR_PLASTIC | black mechanism, caster bodies |
| 504 | CHAIR_CHROME | gas-lift piston |
| 505 | CHAIR_TREAD | caster wheels |

## Reusable API
```glsl
float chair_sdf(vec3 pLocal, float seed, out float matId);       // swivel/tilt/casters from the seed
float chair_sdf_pose(vec3 pLocal, float seed, float swivel, float tiltRad, out float matId);
```
Chair-local frame as in the Blender asset: origin on the floor under the column, chair faces −Y, seat top
0.46, back top 0.93. Bound it yourself: everything fits in `sdBox(p-vec3(0,0.02,0.49), vec3(0.37,0.38,0.50))`.
`mat_chair` finds the nearest room chair to place the stitches, so a chair reused outside the room (like
`contrib/s6-chair/studio_chair.glsl`) gets its stitches only if it sits at a room chair spot. Everything else
in the materials works anywhere.

## Placement
In `chair_place(i)`: (x, distance from the desk front at y = 5.98, yaw). The values come from the Blender build
and were checked against IMG_4964/4965: (0.55, 0.14), (1.32, 0.22), **(2.25, 0.80) pulled out**, (2.95, 0.15),
(3.62, 0.16), (4.42, 0.20). The pulled-out chair moved from (2.05, 0.62) to match where its base sits in 4964.

## Cost
- Tracing is cheap. Each map() call does one 2.45 x 0.6 x 0.5 outer box test, then a box test per chair, and
  evaluates at most the chairs whose box is within 4 cm. Every sub-part (sling + rails, arms, spider, hub,
  casters) has its own gate, and each gate returns a lower bound when it skips (no overstepping).
- **Shader compile time is the real cost.** The room went from ~12 s to ~25 s per render start (SwiftShader)
  with the chairs. An opaque-zero loop start (`int z0=min(int(gFoot),0)`) stops the 6-chair loop from being
  unrolled, which brought it down from ~31 s.

## Requests
- **S1 (core/pt.glsl):** `calcNormal` inlines `map()` 4 times. Writing it as a loop with an opaque zero
  (`for(int i=min(uFrame,0);i<4;i++){ vec3 s=0.5773*(2.0*vec3((((i+3)>>1)&1),((i>>1)&1),(i&1))-1.0); n+=s*map(p+s*e).x; }`)
  cut the room's compile from ~28 s to ~21 s here, and the normals render was identical (mean pixel difference
  0.08/255). This helps every module. Untested on the other call sites (AO loop in previewShade).
- **S11:** the chair backs read slightly grey-brown under the v0 rig because they mirror the warm walls. Judge
  them again under the real lighting before changing the leather albedo.

## Files
- `preview_chair_studio.png`: path-traced studio sheet (front 3/4, rear 3/4, side, close-up, welts, back bow + rail).
- `cmp_IMG_4964_*.png`, `cmp_IMG_4965_*.png`: photo | render, fast preview and 32 spp path traced (v0 lighting).
- `chair_studio.json` + `studio_chair.glsl`: test scene (`node core/render.mjs contrib/s6-chair/chair_studio.json --cam front34|rear34|side|close|macro|backmacro|base`).
- `tools/mkcam.py`: look-at camera in the cams.json format.

## Known gaps
- No recline parameter (the back only tilts with the whole upper part).
- The stitches are material only (sub-millimetre). The welts are geometry.
- Leather creases are in roughness and albedo only, with no geometric wrinkles at the crease.

## Changed by S18 (library, 2026-12-20 22:40, with the integrator's go-ahead)
- map_chair starts with `#ifdef SDF_NO_ROOM return; #endif` (scenes that only want the functions).
- New `bool chair_shadeLocal(int id, vec3 pWorld, vec3 qUpper, inout Mat m)`: the old mat_chair body, with the stitch frame passed in instead of looked up from the six room chairs. mat_chair() now calls it with chair_upperLocal(p): same result in the room.
- New `vec3 chair_upperFrame(vec3 qLocal, float swivel, float tiltRad)`: qUpper for a chair posed anywhere with chair_sdf_pose.
Room check: scenes/room.json previews at IMG_4964 and IMG_4973 before/after differ by at most 1/255 in a few pixels (contrib/s18-library/room_check/).
