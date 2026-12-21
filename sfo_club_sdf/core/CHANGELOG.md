# core/ changelog (S1 renderer)

## v1 — 2026-12-20

Backward compatible: module contract, `map_<name>` / `mat_<name>`, material ids, light schema and scene keys all
work as before. New things are opt-in, except the five behaviour changes marked **(changed)**.

### Path tracer (`pt.glsl`)
- **Light sampling.** Per-shading-point importance selection over all lights (power x orientation / distance²,
  exact zero only where a light cannot reach the point) instead of uniform random choice. A room with 40 downlights
  now spends its shadow rays on the lights that matter.
- **MIS.** Next-event estimation and BSDF sampling are combined with the power heuristic for every light with an
  area (rect lights, sphere/spot lights with `radius > 0`). Sphere lights are sampled by solid angle (cone), rects by
  area. Zero-radius points/spots stay NEE-only (delta).
- **(changed) Analytic lights are invisible to camera rays** (they were before too) **and emissive SDF surfaces no
  longer add their emission after rough bounces**, because the matching analytic light already carries that energy
  (v0 counted both). Emissive surfaces still show to the camera and in mirror/glass paths. If you have an emissive
  surface with no matching light, set `"emissiveGI": true` in the scene.
- **Light profiles (IES).** `"profile": "downlight_wide"` on a spot/point light uses a measured candela
  distribution (LM-63 `.ies`; 2D with horizontal angles, e.g. the asymmetric wall washer). Shipped in `core/ies/`:
  `downlight_medium`, `downlight_scallop`, `downlight_wide`, `spot_narrow`, `wallwash` (same files as the Blender
  build). A path to any `.ies` file also works. The profile replaces `angle`/`blend`; the peak is normalised to 1, so
  `power` keeps Blender's meaning (peak intensity = power / 4π W/sr). `"azimuth": [x,y,z]` sets the direction of
  horizontal angle 0 for asymmetric profiles (the wall washer throws toward its azimuth).
- **GGX done properly.** Visible-normal sampling (Dupuy & Benyoub 2023), height-correlated Smith G2, and
  multiple-scattering energy compensation (Turquin 2019) from a split-sum table built at start-up. White furnace:
  rough white metal (roughness 1) returns 0.987 of the light (v0: 0.296); Lambert, glossy metal, white
  dielectric and coated white all within 0.4 %.
- **New lobes** (fields on `Mat`, all default off, set them in `mat_<module>`):
  `coat`, `coatRough` (clear coat, F0 0.04, base attenuated by the coat's reflectance), `sheen` (vec3) +
  `sheenRough` (Charlie sheen for felt/fabric/moss), `difTrans` (thin-sheet diffuse transmission: leaves, paper,
  shades; light from behind is sampled directly). One-sample lobe selection with the full mixture pdf.
- **Thin glass in shadow rays.** Light passes through thin transmissive surfaces (storefront glass, frosted panes)
  tinted by their albedo and Fresnel, instead of being blocked. Solid glass still blocks shadow rays (caustics come
  from BSDF paths).
- **Sampling.** Owen-scrambled Sobol (Burley 2020), per-pixel shuffled, for pixel jitter and the first five bounces'
  light/BSDF/lobe choices; pcg after. Sample index runs across passes and processes. `SDF_NO_SOBOL` define turns it off.
- **(changed) Firefly control.** v0 clamped every camera sample at 64 (darkened highlights and emitters). v1 never
  clamps direct light or visible emitters; only indirect contributions are clamped, at `clampIndirect` (default 8)
  x display white. Plus path regularisation: after the first rough bounce, specular roughness is floored at 0.2.
- **Speed.** One sphere tracer shared by camera, bounce and shadow rays, normal estimation written as a loop: every
  `map()` call site gets inlined by the compiler, so fewer sites = smaller shader (compile 21 s -> 12 s on the room).
  Optional over-relaxed sphere tracing (`"omega"`, default 1 = off; 1.2-1.4 is ~5 % faster on the blockout, more on
  open scenes; it falls back automatically when it overshoots).
- **AOVs.** The tracer writes 3 render targets: colour, first non-glass hit albedo + luminance² (for variance), and
  normal + depth. Used by the denoisers.
- **Preview modes** (1-4, new 5 = light-selection heat map) compile as a separate small program on first use.
- Bounce count no longer spends `maxBounce` on glass events (delta events extend it).

### Engine (`engine.js`)
- Lights packed as 6 vec4 (adds power for selection and profile index). Profiles and the GGX table are textures.
- **Physical camera** in the scene: `"camera": {"preset": "iphone", "ev100": 7, "exposureComp": 0, "kelvin": 3500,
  "vignette": 0.35, "bloom": 0.02, "bloomRadius": 0.012}`, all optional.
  - `kelvin`: white balance; Bradford adaptation from a Planckian white at that temperature to D65 (what a camera's
    WB setting does). `wb` gains still apply on top.
  - `ev100`: photographic exposure, assuming radiance in W/m²/sr x 683 lm/W. `exposure` (stops) still multiplies.
  - `vignette`: natural cos⁴ falloff strength (display shader, so the viewer has it too).
  - `bloom`: energy-preserving veiling glare (headless only, applied to linear HDR after denoising).
  - `preset: "iphone"` = vignette 0.35, bloom 0.02 (rough match to the iPhone 24 mm main camera).
- (changed) Display adds ±0.5 LSB dither (no banding in dark gradients).
- `SDF.warmup()` compiles before timing; `readAux()`, `loadHDR()` for post-processing.

### Headless renderer (`render.mjs`)
- **(changed) Uses 4 Chrome processes by default** (`--procs`). SwiftShader runs each process's GPU work on one core,
  so v0 used 1 of the 4 cores. The processes render disjoint ranges of the sample sequence and are summed.
- **(changed) Denoises by default**: Intel Open Image Denoise 2.3 with albedo + normal AOVs when
  `tools/oidn/` exists (it does in the shared folder; slim CPU-only copy, Apache-2.0), else an edge-avoiding
  a-trous filter (SVGF-style: demodulated by albedo, normal/depth/variance edge stops). `--denoise 0` turns it off,
  `--raw x.png` also writes the noisy image, `--aov prefix` writes albedo/normal PNGs.
- Prints compile time, render time, s/spp/process and samples/s.

### Tests and measurements
`contrib/s1-renderer/` (NOTES.md has the numbers): white furnace (`tests/furnace.json`), stress scene with every
lobe and light type (`tests/stress.json`), equal-time comparisons against v0.

## 2026-12-20 22:15 (integrator, urgent fix: full room lost the WebGL context in SwiftShader)
- pt.glsl: map() call sites collapsed. One generic `march(ro, rd, tmax, kind, hit)` (kind 0 hit, 1 shadow,
  2 exit solid) replaces traceRay/shadowRay/exitSolid bodies; calcNormal and preview AO loop with `ZERO`
  (= min(uFrame,0)) bounds so the compiler can't unroll them. Rule: never add map() calls in constant-bound loops.
- Preview (`--mode 1..4`) is now a separate shader build (`#define SDF_PREVIEW`); path-trace builds no longer
  contain the preview code.  assemble.buildShader(scene, {preview}) ; engine.setProgram(frag).
- build_html: compiles the path-trace program only when P is pressed.
Result: scenes/room.json with all modules renders again (preview 360x480 in ~55 s incl. compile).
- assemble.loadScene: included scenes now also merge their "cameras". scenes/room.json includes scenes/cameras.json
  (owned by S13; its keys override core/cams.json and lighting.json cameras... later includes win).
  (S1 v1 keeps all of this: buildShader(scene,{preview}), engine.setProgram, include camera precedence. v1 goes further:
  the path tracer has exactly two map() sites, one march() per loop iteration for camera/bounce/shadow/exit segments
  plus the calcNormal loop.)

## v1.0.1 (S1, 23:10)
- a-trous denoiser: the centre tap always has weight 1 and a pixel with zero total weight keeps its value (zero-normal AOVs on through-glass paths turned blocks of the image black; reported by S10).

## 2026-12-20 23:30 (S15 scene performance: assemble.mjs only; output bit-identical)
- Forward declarations for every map_/mat_ function: module order in a scene no longer matters.
- getMaterial() is one shared dispatch (2-pass loop). `matUse(id, p); return true;` hands a point to another
  material id; assemble rewrites `mat_other(ID, P, m); return true;` (arch's slats -> woods) into it, so no material
  is inlined twice. Compile ~10-25 % faster on the room, HDR bit-identical on IMG_4964/4965.
- `buildCore(scene, opts)` (shader without tracer, for tools), `// @bounds` lines + `scenes/bounds.json`
  (tools/bounds.mjs) with opt-in `"dispatch": true`, `SDF_SHADER_PATCH=patch.json` for perf experiments.
- Finding: with all module materials in the path-trace program SwiftShader generates ~4x slower code (2.2 vs 8.8 s/spp
  at 160 px with getMaterial stubbed, same map() call counts). Fix proposed: separate march and shade programs
  (wavefront). Details: contrib/s15-perf/NOTES.md.

## S15 split tracer (2026-12-20, behind a flag, default unchanged)
- New `core/pt_wave.glsl`: march and shade run as separate programs (init / march / shade / accumulate passes, path
  state in 8 RGBA32UI textures). Opt in with `SDF_WAVE=1`, scene `"wavefront": true` or `buildShader(s,{wave:true})`.
  ~4.3x faster per sample on the room (IMG_4964 160 px: 9.65 -> 2.19 s/spp), single-process compile 45 -> 33 s.
  Matches the old tracer far below noise (contrib/s15-perf/NOTES.md, "Split tracer").
- pt.glsl: its outputs and integrator/main are wrapped in `#ifndef SDF_WAVE_PASS` (no change to the default build).
- engine.js: uniforms set by `_uniforms()`; `pass()` runs `wavePass()` when the shader has `#define SDF_WAVE`.
- assemble.mjs: `waveOn(scene,opts)`, `buildShader` appends pt_wave.glsl when on (never for preview).

## S15: split tracer is the default (2026-12-20 23:59)
- `waveOn()` now defaults to true: path-traced renders (render.mjs, tools) use core/pt_wave.glsl. Signed off by S1 and
  the integrator after extra checks on IMG_4963 (door open: thin/frosted glass, lounge through glass), IMG_4967 and
  IMG_4972 (moss/ferns, difTrans), all below noise. Old tracer: `SDF_WAVE=0`, scene `"wavefront": false`, or
  `buildShader(s,{wave:false})`. Expect QA timings ~4x lower and a slightly different noise pattern (not a regression).
- Anyone editing radiance() in pt.glsl: mirror the change in pt_wave.glsl's shade pass (the viewer still uses pt.glsl).
- 00:02 integrator: build_html camera down vector no longer negated (image flipped after first drag; reported by S12).

## S15 follow-ups (2026-12-21 00:10)
- Preview and debug modes (`--mode 1..5`, viewer preview) display with neutral white balance, no physical-camera
  exposure (scene/photoLook/ev100) and no vignette: they are lit by the unitless preview key light, so the rig's
  camera kelvin turned them blue and +3.1 stops blew them out. The interactive exposure knob still applies. The
  old workaround `--mode 1 --exposure -1.5` is no longer needed (and is now ignored in preview). engine.js display().
- bake/shaders.mjs asks for `buildShader(scene,{wave:false})` (it splices core/pt.glsl). Any tool that needs the
  classic pt.glsl ending should do the same. Short bake of room.json checked (256 probes, 74 s).
- core/build_html.mjs: the viewer's path-trace program stays the single-shader tracer (`{wave:false}`).
