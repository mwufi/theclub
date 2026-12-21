# S15 scene performance — findings, tools, what changed

Measured on the 4-core container (SwiftShader, one core per Chrome process), `scenes/room.json` with every module
on the share at 23:10, IMG_4964 unless noted. Timings vary by ±10 % run to run (more when runs overlap).

## The short version
1. **Compile is ~45-55 s per process; rendering is 5-10 s per spp per process at 160x213.** Rendering itself is not
   slow because of geometry: the march is ~150 map() calls per path sample in every build below.
2. **The material code is what makes the path tracer slow, by being in the same shader, not by running.**
   - Stub getMaterial() out (patch `patches/no_materials.json`): compile 50 → 24 s, render **8.8 → 2.2 s/spp (4x)**.
   - Keep the material code but never call it (`if(uFrame<-5) getMaterial(...)`): still slow (16.5 s/spp then).
   - Map calls per sample are identical in fast and slow builds (148 vs 146 per sample, counted in-shader).
   - Each material is cheap alone: `woods_figure` costs ~100 ns per call in isolation, any id's full getMaterial()
     0.1-0.3 µs; in the room shader the shading block costs ~15 µs more per hit.
   - The cliff moves as modules grow: at 22:40 removing only the wood ring block (or arch's nested `mat_woods` call,
     or stubbing `woods_figure`) gave the same 4.7x; at 23:10, with the newer modules, none of those is enough.
   Conclusion: SwiftShader/LLVM falls off a code-generation cliff once the path-trace function (march + shading +
   all materials, all inlined into one function) passes some size/complexity budget. Fast builds compiled *slower*
   (more optimisation done), slow builds compile faster. This is the biggest lever left: ~4x on every render.
3. **Fix, done behind a flag: the split ("wavefront") tracer, `core/pt_wave.glsl`.** Turn it on with env
   `SDF_WAVE=1`, scene key `"wavefront": true`, or `buildShader(scene,{wave:true})`; `SDF_WAVE=0` forces the old one.
   **Default since 23:59** (S1 + integrator signed off); `SDF_WAVE=0` / `"wavefront": false` = old tracer. See below.
4. Geometry: modules already bound themselves well. Automatic bounds dispatch (below) made things slightly *slower*
   (steps 19.5 → 22.5 per primary ray; the box distance under-estimates, and the extra branch costs), so it ships
   opt-in. Per-module share of march time (each module's map call removed in turn, primary + shadow rays):
   stone 38 %, arch 30 %, furniture 26 %, fixtures 25 %, lighting 8 %, chair 8 %, decor 6 %, lattice 3 %, backdrop 1 %.
   Hot spot in the heat map (`before_IMG_4964_steps.png`): the slat partition's free end at grazing angles, 100-154
   steps per ray (domain-repeated slats give short steps along the slat faces).

## SwiftShader facts measured here (for module authors)
- A branch is skipped only when all 4 pixels of a SIMD group skip it: a branch taken by 1 pixel in 4 costs the same
  as always taken; 8-pixel stripes cost half. So bounds tests do work, at that granularity (`tools/branch_probe.mjs`:
  never taken 99 ms, always 3826 ms, 1 pixel in 4 3826 ms, 8-pixel stripes 1987 ms).
- Code present but never executed is not free: in the probe, a never-taken heavy branch made a loop 9x slower than no
  branch at all (11 → 99 ms), and in the room the never-called material code costs 4x (above).
- Compile time is superlinear in the size of one function: geometry alone (3 map sites) 10 s + materials alone 14 s
  compiled together = 45 s. Removing a map() call site can even make it slower; there is no reliable per-line rule.
- No compiled-shader cache across processes (a persistent `--user-data-dir` didn't help). Within one process a
  program compiles once: render many cameras per compile (`library/tools/render_many.mjs`, S18).

## What changed (S15 owns core/assemble.mjs buildCore/buildShader, tools/profile.mjs, tools/bounds.mjs)
- **Forward declarations** of every `map_<name>` / `mat_<name>`: module order no longer matters (S18's request:
  arch calls mat_woods). Scene `"defines"` are still emitted before the modules.
- **One shared material dispatch.** getMaterial() is a 2-pass loop; a module may hand a point to any other id with
  `matUse(id, p); return true;` instead of calling another module's `mat_*` (which inlined a second copy of that whole
  material). assemble rewrites `mat_other(ID, P, m); return true;` (also inside `#ifdef ... #else ... #endif`) into
  `matUse` automatically; anything else is left alone and listed by `buildCore(scene,{report:[]})`. Today that is
  arch's oak slats → woods. Output is **bit-identical** (IMG_4964 and IMG_4965 HDR, max abs diff 0.0); compile
  46 → 35 s on the 22:40 modules, 50/56 → 47/44 s on the 23:10 modules.
- **`// @bounds x0 y0 z0 x1 y1 z1`** module lines (several = union) and `scenes/bounds.json` from `tools/bounds.mjs`
  (keyed by a hash of the module's code; an edited module's entry is ignored until the tool runs again). Used only
  when the scene sets `"dispatch": true` (or `buildShader(scene,{dispatch:true})`): the module runs within
  `S15_SKIN` (5 cm) of its boxes, farther out the box distance is the step. Off by default (see 4. above).
- `buildCore(scene, opts)` = everything but the tracer, for tools. opts: `preview`, `plain` (pre-S15 map/getMaterial),
  `exclude`/`only` (drop map calls), `matOnly`, `dispatch`, `nestedMats` (no matUse rewrite), `report`.
- `SDF_SHADER_PATCH=patch.json` (list of `[find, replace]`, each must match) patches every shader built, so perf
  experiments run through the normal `render.mjs` without touching modules. Examples in `patches/`.

## Split tracer (core/pt_wave.glsl, engine.js `wavePass`)
Same integrator, cut at the march: four small programs, all compiled from the same source with `#define SDF_WAVE_PASS k`
(1 init, 2 march, 3 shade, 4 accumulate). pt.glsl's own `main` and outputs sit under `#ifndef SDF_WAVE_PASS`, so the
default build is byte-identical to before.
- Path state lives in 8 RGBA32UI textures (32 words per pixel, ping-ponged): origin, direction, L, throughput, seed,
  pdf, footprint, last hit point/normal (octahedral), bounce counters and flags, AOVs. March writes (t, id, normal,
  footprint) to 2 RGBA32F targets; shade is a line-by-line port of `radiance()`'s loop body.
- Per sample: init, then march+shade until every path is done (done bits read back every 4th iteration from
  iteration 5, inside the tile's scissor box; cap `waveMaxIt` 64), then accumulate into the same uAccum/uAux1/uAux2
  as before. Preview (`--mode 1`) and the HTML viewer are untouched.
- The march program has no materials and the shade program has no march, so neither falls off the cliff.

Matches the old tracer (linear HDR, no denoise; "noise" = old tracer vs itself with another seed, same spp):
| scene | spp | mean | old vs split, 16 px blocks: median / max | old vs old (other seed): median / max |
|---|---|---|---|---|
| room IMG_4964 160 px | 4 | +0.03 % | 0.31 % / 5.7 % | 3.1 % / 25.6 % |
| room IMG_4965 160 px | 4 | -0.003 % | (px >1e-2: 1.1 %) | |
| S1 stress 200 px (10 px blocks) | 32 | +0.02 % | 0.20 % / 1.4 % | 0.92 % / 12.6 % |
| S1 furnace | 16 | 0 | bit-identical | |
| blockout 120 px | 4 | -0.04 % | scattered single pixels | |
| IMG_4963 door open (qa/room_4963) 160 px | 8 | +0.01 % | 0.40 % / 17.6 % | 2.8 % / 23.2 % |
| IMG_4967 moss 160 px | 8 | -0.10 % | 0.81 % / 4.6 % | 3.4 % / 28.9 % |
| IMG_4972 shelf/ferns 160 px | 8 | +0.01 % | 0.67 % / 3.9 % | 2.7 % / 11.8 % |
Differences are isolated pixels where a path diverges after float rounding (directions/normals are octahedral-packed
between passes), an order of magnitude below the noise.

Speed (room.json, 23:10 modules):
| run | old | split |
|---|---|---|
| IMG_4964 160 px, 1 process, s/spp | 9.65 | **2.19** (4.4x) |
| IMG_4965 160 px, 1 process, s/spp | 4.93 | **1.17** (4.2x) |
| IMG_4964 300 px 16 spp, 4 processes + OIDN, wall | 180 s | **79 s** |
| IMG_4963 / 4967 / 4972 160 px, 1 process, s/spp | 11.9 / 4.8 / 6.7 | **2.4 / 1.1 / 1.9** |
| compile, 1 process | 42-48 s | 32-37 s |
Compile with 4 processes is unchanged (~47 s): render.mjs staggers compiles by free memory.

## Tools
- `node tools/profile.mjs scenes/room.json --cams IMG_4964,IMG_4965 --w 240 [--pt] [--ablate] [--ablateSteps]
  [--compile] [--micro] [--mats] [--plain] --out contrib/s15-perf/x` → `x.json` + `x_<cam>_steps.png` /
  `_shadow.png` heat maps (steps per primary ray, steps per shadow ray to a ceiling point).
  `--compile` compiles each module's geometry and material alone (seconds); `--ablateSteps` = march time with each
  module's map call removed; `--mats` = cost of one getMaterial(id) for every id (all lanes same id); `--pt` adds the
  path-trace compile and a 1-spp pass (no lights: geometry + materials only).
- `node tools/bounds.mjs scenes/room.json [--cell 0.1]` → `scenes/bounds.json` (each module sampled alone on a
  10 cm grid; a cell farther than its half-diagonal from the module's surface holds none of it, because module
  distances never overestimate; clusters are split where that saves ≥ 25 % volume). ~50 s for the room.
- Reproduce the 4x: `SDF_SHADER_PATCH=contrib/s15-perf/patches/no_materials.json node core/render.mjs
  scenes/room.json --cam IMG_4964 --w 160 --spp 2 --procs 1 --denoise 0 --out /tmp/x.png` vs the same without the
  variable.

## Numbers (single process, 160x213, 2 spp, no denoise)
| build | compile | render |
|---|---|---|
| 22:40 modules, before (S1 assemble) | 46-54 s | 9.4-9.9 s/spp |
| 22:40, matUse dispatch | 35 s | 9.1 s/spp (bit-identical) |
| 22:40, arch's nested mat_woods call removed | 60 s | 1.9 s/spp |
| 22:40, wood ring block stubbed | — | 2.0 s/spp |
| 23:10 modules, before | 50 s (4964) / 56 s (4965) | 10.3 / 5.0 s/spp |
| 23:10 modules, after | 47 s / 44 s | 9.1 / 5.0 s/spp (bit-identical) |
| 23:10, ring block stubbed / woods_figure stubbed | 38 / 33 s | 8.8 / 8.7 s/spp |
| 23:10, no materials at all | 24 s | 2.2 s/spp |

`before.json`, `before_modules.json`: profiler output (240 px). Heat maps: `before_IMG_4964_steps.png`, `_shadow.png`.

## Requests / handed over
- Split tracer is the default. pt.glsl radiance() and pt_wave.glsl's shade pass must be edited together (S1 mirrors).
- arch: grazing slat steps at the partition's free end; `matUse` is now how the slats reach woods (auto-rewritten).
- Module authors: keep material code compact (one call site per heavy helper; S5's woods inlines `woods_figure` 15x:
  3 per `woods_shadeBoard` x 4 board ids + LVP), skip fine detail with an `if` on `gFoot` rather than computing and
  fading it, and never call another module's `mat_*` except as `matUse`.
