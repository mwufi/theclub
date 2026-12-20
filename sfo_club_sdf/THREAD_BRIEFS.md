# SFO Club room as SDFs — thread briefs

Zen's ask: recreate the SFO Club work room (12 photos + 1 video) **modelled entirely as signed distance functions**,
photorealistically, "better than reality", sparing no expense on physically simulating and rendering it, and
build a reusable library along the way. This is a parallel take on the Blender build in
`/mnt/project-files/sfo_club/`, which has already measured the room and solved the photo cameras: reuse that.

Inspiration (from Zen's link): Tykra's SDF scenes built with Claude: whole scenes as SDF code in one HTML file,
raymarched live, with GI, procedural materials, and lighting baked from many samples. https://mjrfx.com/field-notes/sdf-light-baking

## Shared setup (every thread)
1. Read `/mnt/project-files/sfo_club_sdf/README.md` (engine, run commands, **module contract**, id ranges, light schema).
2. Copy the project to local disk and work there (the shared mount is slow):
   `cp -r /mnt/project-files/sfo_club_sdf /home/claude/sfo_sdf && cd /home/claude/sfo_sdf && npm i`
   Chrome is `/usr/bin/google-chrome`; rendering is CPU (SwiftShader). Re-copy `core/` from the share now and then:
   the renderer thread (S1) improves it while you work.
3. References: photos `/mnt/project-files/sfo_club/ref/IMG_49xx.jpeg` (1200 px) and `ref/full/` (2576 px);
   video stills `ref/video_*.jpg`; the video itself `/mnt/project-files/uploads/hearth/45646d00-8cc3-4aaa-9fdd-da60ce0f0df2`
   (QuickTime; pull stills with ffmpeg). Photo map: 4963 glass door + lounge · 4964 whole room · 4965 lattice + desks ·
   4966 stone close-up · 4967 moss triangle · 4968 ceiling cove corner · 4969 desk wall, 3 prints · 4970 desk close-up,
   "Stay Connected" sign + outlets · 4971 one tree-ring print · 4972 floating shelves corner · 4973 credenza ·
   4974 slat partition + black bench.
4. Measurements: `/mnt/project-files/sfo_club/contrib/p7-room-measure/PLAN.md` + `plan.json` (SPEC frame, metres).
   What the Blender threads learned about each part is in `/mnt/project-files/sfo_club/contrib/*/NOTES.md`,
   `lib/README_*.md` and `QUALITY_BRIEFS.md`: read the notes for your part before you start.
5. **Where you write:** only your own module file(s) in `/mnt/project-files/sfo_club_sdf/modules/` (replace the stub)
   and `/mnt/project-files/sfo_club_sdf/contrib/<piece-id>/` (NOTES.md, previews, tools). Never edit another
   piece's module, `scenes/room.json` or `modules/room_blockout.glsl`. S1 alone edits `core/`, S11 alone edits
   `scenes/lighting.json`. Need something from another piece? Write it in your NOTES.md under "Requests".
6. Before you publish your module to the share: `node core/render.mjs scenes/room.json --cam IMG_4964 --w 300 --mode 1`
   must still compile and render with every other module present. Publish early (a first working version within
   your first hour or two), then keep improving: other threads render against the shared folder.
7. Deliver in `contrib/<piece-id>/`: `NOTES.md` (what you built, parameters, cost per ray if you measured it,
   known gaps), `preview_*.png` close-ups, and **photo | render** comparisons (`python3 tools/compare.py`) from the
   matching photo camera. Path-traced previews <= 450 px wide and <= 64 spp unless you need more (the CPU is shared).
8. Quality bar: real geometry wherever the photo shows relief (that is the point of SDFs), physically plausible
   materials, nothing that reads as CG at the photo distances. Use `gFoot` (pixel footprint) to fade sub-pixel
   detail instead of letting it alias, and bound everything with a cheap box test so the room stays fast.

## S1 renderer — the path tracer, physically based and fast  (owns core/)
Make `core/pt.glsl` + `engine.js` + `render.mjs` production grade, keeping the module contract and light schema
backward compatible (log changes in `core/CHANGELOG.md`). In order of value:
multiple importance sampling (BSDF + light) incl. emissive SDF surfaces, power-weighted light selection, proper
spot/IES-style profiles (`"profile"` on spot lights; reuse the .ies shapes in `sfo_club/lib/blend/*.ies`),
energy-conserving GGX (multiscatter), dielectric coat lobe and sheen (felt, fabric), thin-sheet diffuse transmission
(leaves, frosted glass), a denoiser for the headless path (albedo/normal AOVs + edge-avoiding a-trous or a
better one), blue-noise / Sobol sampling, firefly control that doesn't darken highlights, physical camera
(exposure in EV, white balance in Kelvin, AgX, mild bloom/glare and vignette matching an iPhone 24 mm photo),
and speed: relaxed sphere tracing, adaptive sampling, splitting a render across several Chrome processes if that
helps on 4 cores. Measure before/after on `scenes/room.json` and on a stress scene. Output: `core/` + contrib/s1-renderer/.

## S2 architecture — the room shell  (module `arch`, ids 100-199)
Floor slab and zone geometry (LVP vs carpet boundary from plan.json `carpet_edge`, real black transition strip
with height), the **slat partition** (individual ~4 cm oak slats on black felt via domain repetition along the
28 deg polyline, the slat-clad free end, the soffit wrapping round it as in 4964/4974), the slat-clad **end wall**
(x = 6.2), the curved **black bench** with oak body along the partition (plan.json `bench`), drywall **soffit**
(z ~3.0, ~0.4 m wide, with the cove pocket that S11 lights), **ceiling** 2x4 ft lay-in grid at z 3.12 with real
T-bar profile and tile texture (grid lines from plan.json), the **storefront** (black mullions, full-height glass
door with handle, fixed panel, 45 deg glass return, threshold). The stone walls are S3's and the lattice is S4's:
leave those surfaces out. Use the shared wood ids from `core/ids.glsl` (S5 implements them).
Replaces RB_NO_FLOOR RB_NO_CEILING RB_NO_SOFFIT RB_NO_END_WALL RB_NO_SLAT_WALL RB_NO_BENCH RB_NO_STOREFRONT.
Photos 4964, 4968, 4972, 4974, 4963. Output: modules/arch.glsl + contrib/s2-arch/.

## S3 stone — the carved limestone walls as true SDF relief  (module `stone`, ids 200-299)
The dominant surface. Desk wall (y = 6.64, x 0..6.2) and the stone face behind the lattice (x = -0.1, y 0..6.64),
floor to soffit, with the black base. Each tile ~11.5 x 4.8 cm landscape strips in stacked columns (verify in
4966/4967), each carved with smooth scoops/arcs and crisp facet planes that span whole tiles, joints, chipped
arrises, per-tile tilt; limestone shading (greyer mottling, pores, fossil specks, dust in hollows, a little
subsurface-ish softness). It must read at 0.5 m (4966) and at 6 m under grazing light (4964). Use `gFoot` LOD so far
tiles collapse to a cheap plane + normal detail. Expose `float stone_wall(vec3 pLocal, ...)` for reuse.
Replaces RB_NO_DESK_WALL RB_NO_LATTICE_WALL. Notes from the Blender thread: sfo_club/contrib/p1-stone-tile/NOTES.md.
Output: modules/stone.glsl + contrib/s3-stone/.

## S4 lattice + moss  (module `lattice`, ids 300-399)
The triangle lattice on the left wall (x ~ 0, in front of S3's stone; members ~8x8 cm, ~12 cm deep, floor to
soffit) with proper joints where members cross, eased edges, teak satin veneer (`W_TEAK_LATTICE` or your own), and
the **preserved moss** panels recessed in some triangles as real SDF clumps (cushion/reindeer moss: domain-repeated
lumps with noise, 2-3 clump types, colour variation; holds up at 0.6 m, 4967). Work out which triangles hold moss
from 4964/4965/4967 and the video. Expose `float lattice_tri(...)`, `float moss_panel(...)`. Photos 4965, 4967, 4964.
Output: modules/lattice.glsl + contrib/s4-lattice-moss/.

## S5 woods, floors, textiles — the shared materials  (module `woods`, ids 400-499, names in core/ids.glsl)
Implement every id in `core/ids.glsl` as a physically grounded procedural material: oak slats (per-slat colour
variation, quarter/rift figure), felt backing (fibre sheen), teak lattice veneer, walnut desk veneer, oak cabinet
veneer, LVP planks (plank-to-plank contrast, end joints, embossed grain, dark streaks), grey loop carpet tile
(cloudy pattern, tile seams, loop micro-relief through normals), black edge strip, black bench top, black base.
Also export reusable functions (`vec3 woods_grain(vec3 p, vec3 axis, float seed, ...)`). The woods module is
material-only (map_woods stays empty); the geometry belongs to S2/S4/S7. Make a material-ball/panel test scene of
your own under contrib/. Notes: sfo_club/contrib/p2-woods/NOTES.md. Output: modules/woods.glsl + contrib/s5-woods/.

## S6 chair — the aluminum-group-style management chairs  (module `chair`, ids 500-599)
Six chairs at the desks (count and placement from 4964/4965/4969 and the video): true I-beam side rails, padded
stitched black leather sling with horizontal welts and sag, armrests, 5-star polished cast aluminium base, casters,
gas lift, per-chair swivel/tilt variation. Polished aluminium (anisotropic-looking) and leather with pores/creases.
Expose `float chair_sdf(vec3 pLocal, float seed, out float matId)`; bound each chair. Notes:
sfo_club/contrib/p4-chair/NOTES.md. Output: modules/chair.glsl + contrib/s6-chair/.

## S7 furniture — desks, credenza, shelves  (module `furniture`, ids 600-649)
Three desks (1.55 x 0.66, top 0.74; walnut tops, legs/modesty panels as in 4969/4970, flush power grommets),
the credenza on the end wall (plan.json; quartz top with soft grey veins, oak cabinet with open shelves, door,
waste flap, black toe kick; 4973), the two black floating shelves above it (4972), and the small white-topped waste
counter at the slat wall's free end (video). Quartz material is yours. Replaces RB_NO_DESKS RB_NO_CREDENZA.
Output: modules/furniture.glsl + contrib/s7-furniture/.

## S8 fixtures — prints, wall devices, ceiling devices  (module `fixtures`, ids 650-699)
The three framed tree-ring prints (black frames, white mat, procedural black-ink tree-ring stamp with cracks;
4969/4971; centres x 0.89/2.49/4.02, z 1.59), outlet + data plates, the "Stay Connected" sign (4970), and the
ceiling devices at their measured spots (plan.json `ceiling.fixtures_xy`): 2x2 supply diffuser, return grille,
smoke detectors, sensor, round speakers, fire strobe, downlight trims/reflectors (S11 adds the light). Replaces
RB_NO_PRINTS. Notes: sfo_club/lib/inkprint.py (the Blender print). Output: modules/fixtures.glsl + contrib/s8-fixtures/.

## S9 plants, decor, props  (module `decor`, ids 700-799 + 1000-1099)
Shelf and credenza dressing from 4972/4973 and the video: ferns (pinnae as SDF leaflets with domain repetition
along curved rachises, translucency), vases, stacked stones, books, bowl, small frame; plus the props in 4964:
laptop on a desk, rolling suitcase, backpack. Expose each as a reusable function. Notes:
sfo_club/contrib/p5-plants-decor/NOTES.md. Output: modules/decor.glsl + contrib/s9-decor/.

## S10 lounge backdrop — what the glass shows  (module `backdrop`, ids 800-899)
Everything beyond the storefront (y < 0 and behind the 45 deg return): the big lounge in 4963 and video ~6.5 s:
perforated starry ceiling (real holes, backlit), cove ring, chandeliers, green armchairs, plants, hex tile floor at
the door, and people as tasteful anonymous low-detail figures (never copy real people). It is seen through glass,
mostly out of focus: spend detail where 4963 shows it. Keep it cheap: bound it to y < 0. Notes:
sfo_club/contrib/p6-lounge-backdrop/NOTES.md. Output: modules/backdrop.glsl + contrib/s10-backdrop/.

## S11 lighting + look — light it like the photos, then better  (module `lighting`, ids 900-999; owns scenes/lighting.json)
The LED cove (continuous warm strip in the soffit pocket: emissive geometry in your module + matching rect lights),
the downlights (plan.json positions; IES-like spread once S1 lands profiles), the wall wash that makes the carved
stone read in 4964 (find its source in the photos), light from the lounge through the glass, environment. Calibrate
exposure and white balance per photo camera against the prints' paper white and the wall; keep a `cameras`
block for any refined close-up cameras (4966-4972 are rough look-ats in core/cams.json: solve better ones if you
can). Max 48 lights. Notes: sfo_club/contrib/p8-lighting-presets/NOTES.md and the memory note that the Blender build
needed exposure 1.4, 3500 K, wall grazers. Output: scenes/lighting.json + modules/lighting.glsl + contrib/s11-lighting/.

## S12 realtime viewer — baked GI for the single HTML file
Make `out/sfo_sdf.html` look close to the path-traced renders while flying around at interactive rates on a
laptop GPU: bake indirect light from the path tracer into an irradiance volume / probe grid (or surface-cached
lightmaps), stored compactly in the HTML (it must stay one self-contained file), plus live direct light with SDF
soft shadows, SDF AO, and temporal accumulation without ghosting. Add an export step (`node bake/bake.mjs ...`)
and coordinate with S1 through NOTES "Requests" (S1 owns core/; put your new files in `bake/` and
`contrib/s12-realtime/`, and S1 or the integrator wires them in). Test on the blockout first.

---------------------------------------------------------------------------------------------------------------
# Wave 2 (S13-S18): follow-ups after the first modules landed (22:20)
State at 22:20: every S1-S11 module except decor is on the share and the full room renders (preview ~55 s at
360x480). `renders/` has the latest integration preview. Same shared setup and rules as above.

## S13 room plan + camera refit — one consistent geometry for every photo  (owns scenes/cameras.json)
S7 found the P7 camera for IMG_4973 ~0.8 m too close (refit on the credenza corners: contrib/s7-furniture/s7.json
`s7_4973`), and that the slat partition's room face meets the end wall near y 5.28 rather than 4.64, so the end wall
is ~1.36 m wide, not 2.0 (IMG_4964 agrees: the end wall renders ~40% too wide). Do a joint refit: click/detect
corresponding features (print corners, desk corners, credenza, bench edge, partition ends, ceiling grid, door jambs)
across 4963/4964/4965/4973/4974 + video frames, then solve all camera poses and the uncertain plan numbers together
(bundle adjustment with numpy/scipy). Also solve real cameras for the close-ups 4966-4972 (they are rough look-ats).
Deliver: `scenes/cameras.json` (camera keys `IMG_49xx`, same schema as core/cams.json; they override it),
`contrib/s13-plan/plan_v2.json` + PLAN.md with what moved and confidence, and an overlay image per photo (projected
plan lines on the photo). Then message the architecture thread and the furniture thread with the final partition /
end-wall numbers (they own those modules).

## S14 stone tile designs — the repeating carved tile set  (takes over modules/stone.glsl from S3, which is done)
The real wall repeats a small set of carved tile designs (S3 notes, "Known gaps"); S3's tiles are fully random.
From ref/full/IMG_4966 + 4967 + 4964 (2576 px) identify the design set (how many designs, their carve shapes,
rotations/mirrors, how they are laid out: rows, columns, any pattern repeat), model each design as an exact carved
tile SDF, and lay them out as the wall does. Keep S3's API (`stone_wall`, `stone_carve`), LOD scheme, joints and
material, and keep or improve its speed. Read contrib/s3-stone/NOTES.md first. Output: modules/stone.glsl +
contrib/s14-stone-designs/ (a design atlas image, photo | render macro comparisons at 4966/4967).

## S15 scene performance — keep the full room fast  (owns core/assemble.mjs and tools/profile.mjs; S1 keeps pt.glsl, engine.js, render.mjs)
The assembled room is now ~170 KB of module GLSL and SwiftShader is CPU: every map() call costs all modules.
Build a profiler (per-module cost per map() call, steps per ray heat map, compile time), then make the scene
cheaper without touching what it looks like: automatic module bounds (each module declares
`// @bounds x0 y0 z0 x1 y1 z1`, assemble wraps it in a box test), a small BVH or spatial dispatch over module
bounds in the generated map(), a cheap `mapShadow` variant (skip sub-mm detail for shadow/AO rays via a global
flag modules can read), and compile-size limits. Post per-module findings to the owning threads (only edit others'
modules if their thread is done). Measure before/after on the photo cameras. Output: core/assemble.mjs, tools/,
contrib/s15-perf/NOTES.md.

## S16 photo-match QA — the critic  (owns tools/qa/ and contrib/s16-qa/)
Render every photo camera (4963-4974; better cameras from scenes/cameras.json as S13 lands them) from the share
every ~45-60 min, build photo | render | difference sheets, and keep `contrib/s16-qa/ISSUES.md`: a ranked list of
the biggest visible mismatches, each with the owning piece, a crop, and a concrete fix. Message the owning thread
for the top issues. Use cheap settings (preview mode for layout, 16-32 spp path traced for light/material) and
publish a dated `renders/qa_<time>/` each round. Stop after ~6 rounds or when the issue list is cosmetic.

## S17 video recreation — the walk-through, re-rendered  (owns tools/video/, scenes/video.json, renders/video/)
The phone video (/mnt/project-files/uploads/hearth/45646d00-8cc3-4aaa-9fdd-da60ce0f0df2) walks through the room.
Solve its camera per frame (track features with OpenCV if installed in a venv, or vanishing points + the plan;
P7 solved t=3 s and 7 s: core/cams.json lv3/lv7 rotations in sfo_club/lib/cams), smooth the path, render the
same path from the SDF room (preview mode first, then path traced at low res, accumulate), and produce a
side-by-side MP4 (video | render) with ffmpeg. Keep frame counts modest (the CPU is shared): e.g. 12 fps, 360 px.
Also export the path as a camera track the single-HTML viewer can play (`"cameraPath"` in scenes/video.json).

## S18 the library, proved reusable  (owns library/ and scenes/demo_*.json)
Zen wants a library that works in other scenes. Make `library/README.md` (catalogue of every reusable function
across modules: signature, params, ids, a thumbnail), a gallery generator (renders each asset/material on a neutral
turntable stage into `library/gallery/` + `library/index.html`), and build one or two **new** scenes purely from
the library (e.g. a different airport lounge corner, or a small office) in `scenes/demo_*.json` with a demo module
`modules/demo_*.glsl` that calls the reusable functions. Note every place reuse was awkward (hard-coded room
coordinates, id clashes) and send the fix requests to the owning threads.

## S19 architecture v2  (takes over modules/arch.glsl from S2, which is done)
Read contrib/s2-arch/NOTES.md first, keep its API, hooks (`ARCH_CEILING_CUT_FIXTURES` etc.) and ids. Fix, in order:
1. **Slat partition + bench + end-wall junction** to the joint solve from S13 (camera/plan refit thread, owns
   scenes/cameras.json; contrib/s13-plan/plan_v2.json). Expected: partition meets the end wall near y 5.28 at
   ~29-30 deg (S7's IMG_4973 fit; a bow of ~0.1 toward the room fits both), end wall ~1.36 m wide at counter
   height. Ask S13 for the room-side slat-face polyline if plan_v2 isn't there yet; until then keep the geometry.
   furniture.glsl (S7) assumes end-wall slat fronts at x 6.20 stopping at y 5.28: tell S7 if that moves.
2. **Storefront glass gradient frost** (S10 request, Blender P6 values): fully frosted below z 0.85, smoothstep to
   clear at 1.40, roughness 0.42 x frost, milky 0.18 (S2 used a 1.25 m hard band; check against IMG_4963).
3. **Storefront header/transom height**: it sits lower than in IMG_4963 and hides too much of the lounge's starry
   ceiling; refit it on 4963 (with S13's camera).
4. Small black specks on the ceiling field in preview renders from IMG_4964 (renders/int_2220_preview_4964.png):
   find out whether they're arch's ceiling/grid or a fixture cut, and fix.
Output: modules/arch.glsl + contrib/s19-arch-v2/ (NOTES.md, photo | render for 4963, 4964, 4973, 4974).
