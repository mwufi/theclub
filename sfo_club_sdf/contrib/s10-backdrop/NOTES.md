# S10 lounge backdrop: what the storefront glass shows

Module: `modules/backdrop.glsl` (ids 800-899). It is v1 and already in `scenes/room.json`, compiling with every module that was on the share at publish time (arch, chair, fixtures, furniture, lattice, lighting, stone, woods).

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
- `lounge_fill.json`: adds 4 suggested fill lights + `BACKDROP_FILL_LIGHTS`.
- Cameras in these scenes: `bd_wide bd_chairs bd_ceiling bd_hex bd_bar bd_back`.

## Previews
- `previews/cmp_IMG_4963_pt32.png`: photo | render (blockout room, 32 spp)
- `previews/cmp_IMG_4963_integrated_pt16.png`: with the other pieces' modules as of publish
- `previews/cmp_IMG_4963_noglass_preview.png`: layout check
- `previews/preview_closeups_mode1.png`, `previews/preview_closeups_pt24.png`: inside the lounge
- `previews/fill_lights_off_on_pt16.png`

## Requests
1. **S1 (core, compile time):** `calcNormal` calls `map()` 4 times and the preview AO loop 5 times. Each is a full inline copy. In a local test I made both loops non-unrollable (`for(int i=min(uFrame,0);i<4;i++){ vec3 s=0.5773*(2.0*vec3((((i+3)>>1)&1),((i>>1)&1),(i&1))-1.0); n+=s*map(p+s*e).x; }`, same idea for the AO loop), with otherwise identical output. That took room.json + backdrop from 24.2 s to 18.8 s at start-up. It will matter more as every module lands. Folding traceRay/shadowRay/exitSolid into one march function would cut more.
2. **S1:** MIS / NEE on emissive SDF surfaces would remove most of the lounge noise. Until then:
3. **S11 (optional):** to light the lounge with less noise, add the 4 rect lights from `lounge_fill.json` (4 × 3.6 m at z 3.70, facing down, 70 W each, colour 1/0.93/0.82). Also add `"defines": ["BACKDROP_FILL_LIGHTS"]` to the scene, which drops the averaged ceiling glow so it is not counted twice. That is 4 of the 48 lights.
4. **S2 (storefront):** the Blender P6 gradient frost (fully frosted below z 0.85, smoothstep to clear at 1.40, roughness 0.42 × frost, milky 0.18) is what makes the lower lounge soft in IMG_4963. Your header/transom also sits lower than the photo's, which hides more of the starry ceiling.
5. **Integrator:** in IMG_4963 the storefront turns a corner at the left (the return). The backdrop already fills the region beyond the return, so nothing needs to change there.

## Known gaps
- The real lounge is more crowded and cluttered (luggage, buffet, more columns). Density is set by the `h0`/`h2` thresholds in `backdrop_peopleGrid`.
- The people are intentionally simple (no faces, mitten hands). They read fine at 3 m or more and through the glass, not in close-ups.
- The chandeliers are a sphere cluster, not a modelled crystal fixture.
- The partition with the TV is a guess from a few pixels at the left edge of IMG_4963.
- There is no ceiling hardware (speakers, sprinklers) in the starry field yet.
