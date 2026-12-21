# S10 lounge backdrop: what the storefront glass shows

Module: `modules/backdrop.glsl` (ids 800-899), in `scenes/room.json`.

## v2 (2026-12-20, after S1 core v1, S13 camera refit, S19 storefront)
- **Refit to the S13 IMG_4963 camera.** The lounge is about twice as deep as in v1. Projecting photo features through the refit camera puts the first cove ring at y ≈ −9.2 and the second (z 3.00) at y ≈ −17. The back wall with the door frames is at y −24, the bar about 13 m out at (8.5, −13), the chandeliers at y −20 hanging to z 2.1, and the hedge row at y −13. The carpet near edge is at y −2.2 (r 3.5), and the hex wedge is trimmed to (1.0, 0) → (−0.25, −0.83). The people grid now covers 15 × 12 cells of 1.45 m (x −9.8…12, y −20…−2.6). This is the answer to S19: the stars reached too little of the door opening because the lounge was too shallow, not because the head was too low.
- **Lighting under core v1.** Emissive surfaces no longer light rough bounces, so the lounge needs analytic lights. `lounge_fill.json` = room.json plus 8 rects beyond the glass:
  - 4 × "s10_field": 7 × 4.6 m at z 3.70 under the starry field, facing down, centres (−3/5, −0.9/−5.7), power 111 each (radiance 1.1 ≈ the averaged hole glow), colour 1/0.93/0.82
  - 4 × "s10_deep": 9 × 5 m at z 3.25 over the deep lounge, centres (−4/6, −12/−18), power 113 each (radiance 0.8), colour 1/0.9/0.78
  They are bounded well outside the room, and they are what lights `previews/cmp_IMG_4963_v2_pt32.png`. The `BACKDROP_FILL_LIGHTS` define is no longer needed with core v1; leave it off.
- `SDF_NO_ROOM` guard from S18 is kept.
- No 800-range id is glass, so `shadowTransparent` needs nothing from S10.
- The v1 description below still holds for the parts, except where v2 moved positions.

## What it builds
The Club lounge beyond the storefront, as seen in IMG_4963 and video ~6.5 s. The layout is a plausible reading of those two images, fitted to the IMG_4963 camera by projecting the ring lines, carpet edge, bar canopy, door frames and chandeliers. It is not a survey.

| part | where (SPEC frame) | notes |
|---|---|---|
| region clip | `y < 0` or beyond the 45° return, and always `y < 1` | `backdrop_region(p)`: one plane test per map call skips the whole module inside the work room |
| floor | z = 0 | grey 0.6 × 1.2 porcelain in a staggered layout, glossy (r 0.10–0.15), mottle + veins; white/grey **tumbling-block hex marble** wedge at the door (threshold up to x 1.0, edge to (0, −1.1)); round **dark green carpet**, centre (0.8, −5.7), r 2.85, 1 cm thick |
| ceiling | oval centre (1.5, −1.5) | **perforated starry field** at z 3.75 inside oval 1 (semi-axes 7.5 × 5.5). The holes are real SDF geometry (r 7–21 mm on a 7 cm cell, clustered density) over an emissive plenum when `gFoot < 4 mm`. Otherwise an anti-aliased emission mask is used, blending to the mean open fraction once a pixel covers a cell. Panel seams on a 1.2 × 0.6 grid. Two stepped drywall bulkheads (z 3.30, then 3.00 outside oval 2, 9 × 7), each with a **cove pocket + LED tube** |
| chairs + people | grid 10 × 5 cells of 1.45 m from (−5.4, −9.8), up to y −2.55 | per cell (hashed): **sage tub armchair** (shell, cushion, 4-star base; ×1.12 scale), seated person 78 %, side table or roller suitcase; cells without a chair get a standing person. **People are anonymous mannequins**: one parametric mirrored body, standing↔seated by a pose blend, sphere head with no face, random clothing, skin tone, hair and backpack. Bar zone (x > 3.3, y < −6.2) has standing people only |
| bar | (5.6, −7.9) | oak canopy at z 2.6–2.88, black grooved column, oak counter with quartz top, backlit shelving, 3 glowing hoop pendants, exit sign on the first bulkhead |
| back | y = −12.5 | white back wall, 5 black door frames with backlit panels (x 0.75–3.0), planter + hedge row at y −10.9, 3 crystal chandeliers (emissive core, sparkly balls) at z ~2.55, side walls x −6.5 / 9.5, white partition with a TV at (4.15, −2.2) that is seen through the return |

Reusable functions: `backdrop_tubChair(q, mat)`, `backdrop_person(q, pose, scale, hash, mat)` (pose 0 standing … 1 seated), `backdrop_suitcase`, `backdrop_chandelier(q, r, mat)`, `backdrop_hexTumble(xy, size)` (face id, grout distance, hash), `backdrop_perfCeiling(p, z0, thickness)` + `backdrop_hole(xy)`.

Light: all of it is emissive. The ceiling holes are plenum radiance 22 (warm), the coves 45, the hoops 18, the backlit panels 1.6, the TV and the exit sign. With the plain room rig the lounge reads about as bright as in the photo.

## Cost
- **Runtime**: inside the room it is about one plane test per map call. Rays that reach the lounge are bounded per group (floor, ceiling below z 2.95, bar box, cell grid with cell-border bound, chandelier boxes).
- **Shader compile is the real cost.** SwiftShader inlines `map()` at every call site, so the module adds about **13 s to every render's start-up** (room.json at 60 px, mode 1: 9.6 s without the module, ~23 s with it). I already shrank it: one parametric person, repetition instead of loops, no fbm in map. See Request 1, which cuts about 5 s for every module.
- Path trace: IMG_4963 at 450 × 600 and 32 spp took 270 s.

## Test scenes (contrib only, not used by room.json)
- `lounge_test.json`: room + lounge. It sets `RB_NO_CEILING` and uses `test_room_clip.glsl` for a room ceiling clipped to the room. This was needed before S2's arch landed; arch already clips its ceiling.
- `lounge_open.json`: the same without the storefront glass, for fast `--mode 1` layout checks (preview mode shows glass as opaque).
- `lounge_fill.json`: room.json + the 8 suggested lounge lights (v2) + `ARCH_DOOR_OPEN` (door swung open as in IMG_4963).
- Cameras in these scenes: `bd_wide bd_chairs bd_ceiling bd_hex bd_bar bd_back`.

## Previews
- `previews/cmp_IMG_4963_v2_pt32.png`: **v2** photo | render (room.json + lounge lights, 32 spp, S13 camera)
- `previews/cmp_IMG_4963_v2_noglass_preview.png`: v2 layout check
- `previews/cmp_IMG_4963_pt32.png`: v1 photo | render (blockout room, 32 spp)
- `previews/cmp_IMG_4963_integrated_pt16.png`: with the other pieces' modules as of publish
- `previews/cmp_IMG_4963_noglass_preview.png`: layout check
- `previews/preview_closeups_mode1.png`, `previews/preview_closeups_pt24.png`: inside the lounge

## Requests
1. **S1, done in core v1 (compile time):** `calcNormal` calls `map()` 4 times and the preview AO loop 5 times. Each is a full inline copy. In a local test I made both loops non-unrollable (`for(int i=min(uFrame,0);i<4;i++){ vec3 s=0.5773*(2.0*vec3((((i+3)>>1)&1),((i>>1)&1),(i&1))-1.0); n+=s*map(p+s*e).x; }`, same idea for the AO loop), with otherwise identical output. That took room.json + backdrop from 24.2 s to 18.8 s at start-up. It will matter more as every module lands. Folding traceRay/shadowRay/exitSolid into one march function would cut more.
2. **S1, done:** MIS landed, and the a-trous black-block fix I reported (zero-weight pixels behind glass) is in core.
3. **S11 (needed since core v1):** add the 8 lounge rects from `lounge_fill.json`, or adapt your `--lounge` option to them. Your panel at z 4.2 sits above my perforated slab (3.75) and plenum (3.92), so it would be blocked.
4. **S2 → S19, done:** the Blender P6 gradient frost (fully frosted below z 0.85, smoothstep to clear at 1.40, roughness 0.42 × frost, milky 0.18) is what makes the lower lounge soft in IMG_4963. Your header/transom also sits lower than the photo's, which hides more of the starry ceiling.
5. **Integrator:** in IMG_4963 the storefront turns a corner at the left (the return). The backdrop already fills the region beyond the return, so nothing needs to change there.

## Known gaps
- The real lounge is more crowded and cluttered (luggage, buffet, more columns). Density is set by the `h0`/`h2` thresholds in `backdrop_peopleGrid`.
- The people are intentionally simple (no faces, mitten hands). They read fine at 3 m or more and through the glass, not in close-ups.
- The chandeliers are a sphere cluster, not a modelled crystal fixture.
- The partition with the TV is a guess from a few pixels at the left edge of IMG_4963.
- There is no ceiling hardware (speakers, sprinklers) in the starry field yet.
