# S12 realtime viewer with baked GI

`out/sfo_sdf.html` is one self-contained file (~0.9 MB) that renders the room in **realtime** (default) and keeps
the progressive **path tracer** one key away (R). Realtime = the same scene code (map/getMaterial), the path
tracer's own BSDF lobes and light sampler (incl. IES profiles, glass-in-shadow rule), live direct light with
SDF soft shadows, and indirect light from an irradiance probe grid that the path tracer bakes.

## Build
```bash
node bake/bake.mjs scenes/room.json --spp 512 --out out/room.bake.json          # ~14 min on the shared 4 cores
# (contrib/s12-realtime/room.bake.json is the 23:24 bake)
node bake/build_viewer.mjs scenes/room.json --bake out/room.bake.json --path scenes/video.json --out out/sfo_sdf.html
node bake/rt_render.mjs out/sfo_sdf.html --cam IMG_4964 --w 300 --frames 24 --out x.png --hdr x.f32   # headless test
python3 bake/hdrdiff.py pt.f32 x.f32 sheet.png pt.png x.png                     # realtime vs path traced, numbers + sheet
```
Re-bake whenever geometry, materials or lights change (the bake is a snapshot). The blockout bakes in 78 s.

## Files (all in `bake/`, nothing in core/ changed)
- `shaders.mjs` - shader variants from `core/assemble.mjs`: base (scene) + `core/pt.glsl` with main renamed.
  Checks that pt.glsl still has radiance/buildLobes/evalLobes/sampleLight/shadowPass/dfg and fails loudly if not.
- `bake_probe.glsl` + `bake.mjs` - the bake. One texel per probe, driven by `SDF.pass()` (so every path tracer
  uniform/table is set by engine.js). Two passes: visibility (128 rays: mean first-hit distance in 6 axis bins,
  probe relocation out of geometry, validity) and GI (512 rays: `radiance()` projected on L1 SH, Fibonacci-
  stratified per probe). Then invalid probes are filled from neighbours and a light edge-aware smoothing is
  applied. Split over 4 Chrome processes (SwiftShader = 1 core each); compiles are staggered (4 parallel compiles
  of the room ran out of memory).  Output: gzip+float16, 6 RGBA texels/probe, ~420 KB.
- `rt.glsl` + `rt_engine.js` - realtime shading and runtime (shares engine.js's GL context, lights, camera
  settings and its display pass, so exposure/WB/AgX/vignette are identical to the path tracer).
- `build_viewer.mjs` - the single HTML. `rt_render.mjs` headless test, `hdrdiff.py` comparisons.

## What the realtime frame does
- 1 jittered primary ray (Halton), pixel-footprint hit tolerance (gFoot LOD as the tracer).
- Direct: every light shadowed when <= 6 lights, else RIS (1 pick/pixel/frame, proportional to the unshadowed
  NEE estimate). Light point jittered per frame (area integrates over frames); IQ penumbra term for motion.
  Shadow rays use a coarse gFoot so modules take their cheap LOD; thin glass transmits like in pt.glsl.
- Indirect diffuse: 8 probes, trilinear x backface weight x **visibility** (probe's mean hit distance toward the
  point; stops light leaking through the slat partition / walls) x validity; L1 SH irradiance with ringing
  damped; x short-range SDF AO (< 12 cm, probes carry the rest). Diffuse transmission reads the back side.
- Indirect specular: glossy (rough < 0.35) traces one reflection ray, its hit lit by direct (1 pick) + probes;
  rough uses probe radiance in the reflection direction x the DFG table (same split-sum table as pt.glsl).
- Glass: probe reflection + straight pass-through (thin sheet) -> you see the lounge through the storefront.
- Temporal: depth-validated reprojection (static scene, so no ghosting), Catmull-Rom history while moving
  (bilinear blurs a bit more every frame), exact running average when still (converges: noise goes away).
- Dynamic resolution while moving (20-45 ms target); still frames stop rendering after 2048 samples.
- Map() is inlined once per loop (trace, normal, shadow, AO, exit), loops start at ZERO: the first version
  unrolled AO/normal loops and the room shader silently failed in SwiftShader.

## Accuracy (realtime vs path tracer, IMG_4964, 300x400, linear HDR)
- Blockout, v1 tracer: mean ratio 1.04-1.05 per channel; median local ratio 1.00; mean abs error 6.9 %
  (includes the 64 spp reference's own noise). Direct light alone: ratio 1.04, visually identical.
- Room (modules as of 23:10, bake 512 rays): mean ratio 1.06 / 1.04 / 0.98 (RGB), median local ratio 1.00, mean
  abs error 8.6 % against a 48 spp reference (`previews/room_cmp_4964.png`). Direct only: 0.97; indirect only
  within ~10 % per region (ceiling 0.072 vs 0.067, wall 0.066 vs 0.057, floor 0.037 vs 0.037).
- Fixed on the way: a minimum shadow-ray step (4 mm) let light through the thin cove housings and made the
  ceiling 2.5x too bright; shadow rays now sphere-trace exactly like pt.glsl.

## Speed
SwiftShader (CPU) only here, so no GPU timings: blockout 0.86 s/frame, full room 16 s/frame at 300x400 on CPU.
The room shader is heavy (modules); on a laptop GPU expect it to need the dynamic resolution (starts at 0.6 x
window, drops to 0.25 if slow). Knobs in `SDFRT`: `shadowAll`, `picks`, `steps`, `reflect`, `ao`.

## Controls
WASD/QE move (shift fast), drag look, 1-9/0 photo cameras, R realtime <-> path trace, G GI on/off,
B buffers (full/direct/indirect/AO/albedo/normals/probes), [ ] exposure, - = resolution, H hud,
V play/pause the phone-video walk-through (S17's cameraPath), , . step frames, F start.

## Known gaps
- Probe spacing 0.25 m: indirect light is soft at that scale (AO covers contact shadows only).
- Probes see the scene at bake time only; moving lights/objects needs a re-bake (~14 min room).
- Reflections are one bounce and only for glossy surfaces; refraction is a straight pass-through.
- 1-pick RIS with 12+ lights is visibly noisy in motion; converges when still.
- The video player interpolates between the 12 fps solved frames (lerp + normalised quaternion).

## Requests
- **S1:** (1) please make the probe hook official: the bake string-patches pt.glsl's first-hit emission line
  (`if(deltaPrev || uEmisGI==1)` -> skip at b==0 for probe rays, because the viewer adds the matching analytic
  lights live). A `#ifdef PT_PROBE` there would be robust. (2) `SDF.bindCommon(program)` that sets the tracer's
  uniforms/textures (uProf, uDFG, uShadowIds, uShadowT, uOmega, uClampInd, lights) so rt_engine.js doesn't copy the list.
  (3) `core/build_html.mjs` builds the camera's down vector negated (`.map(x=>-x)`): after the first mouse drag the
  image is upside down. bake/build_viewer.mjs has the fix.
- **Integrator:** wire `bake/build_viewer.mjs` (or merge it into core/build_html.mjs) as the producer of
  `out/sfo_sdf.html`, after a fresh `bake/bake.mjs scenes/room.json`.
