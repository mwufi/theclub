# SFO Club work room — SDF edition

The same room as `/mnt/project-files/sfo_club/` (the Blender build), modelled entirely as **signed distance
functions** and rendered by our own **WebGL2 path tracer**. The scene is GLSL code, there are no meshes and no
image textures, and the whole room ships as **one self-contained HTML file** you can fly around in.
Inspired by Tykra's SDF scenes (single-HTML, SDF raymarching, baked GI): see "Prior art" below.

Deliverables: a reusable SDF library (`core/` + `modules/`), the room scene (`scenes/room.json`), the single-file
viewer (`out/sfo_sdf.html`) and photo-matched renders next to the photos (`renders/`).

## Layout
```
core/                   engine — owned by S1 (renderer); everyone else only reads it
  lib.glsl              primitives, operators, noise (hash, value noise, fbm, voronoi)
  materials.glsl        Mat struct, perturbN() bump helper, core palette ids 1..99
  pt.glsl               path tracer + preview modes
  engine.js             browser runtime (accumulation, tone mapping, lights packing)
  assemble.mjs          scene JSON -> one fragment shader
  render.mjs            headless renderer (Chrome + SwiftShader, CPU)  -> PNG (+ raw float HDR)
  build_html.mjs        scene JSON -> single self-contained HTML viewer
  cams.json             photo cameras (solved from the photos, see sfo_club/contrib/p7-room-measure)
modules/<name>.glsl     scene parts; one file per piece, see the contract below
scenes/*.json           which modules + lights + exposure make a scene
tools/                  compare sheets etc.
contrib/<piece>/        each thread's delivery (copy of its module(s), previews, NOTES.md)
```

## Run
```bash
cd /home/claude/sfo_sdf            # work on local disk; copy from /mnt/project-files/sfo_club_sdf first
npm i                               # puppeteer-core + pngjs (Chrome is /usr/bin/google-chrome)
node core/render.mjs scenes/blockout.json --cam IMG_4964 --w 300 --mode 1 --out out/prev.png   # 10 s preview
node core/render.mjs scenes/blockout.json --cam IMG_4964 --w 450 --spp 32 --batch 4 --out out/pt.png   # path traced
node core/build_html.mjs scenes/blockout.json out/viewer.html
python3 tools/compare.py out/pt.png IMG_4964 out/cmp.png          # photo | render side by side
```
`--mode` 0 path trace, 1 fast preview (albedo x AO), 2 normals, 3 albedo, 4 material ids.
`--cam` any key of `core/cams.json` (IMG_4963/4964/4965/4973/4974 are solved from the photos; the close-up
cameras are hand-placed look-ats) or of the scene's `"cameras"`. `--hdr out/x.f32` also writes linear float RGB.
Rendering is CPU-only (SwiftShader, 4 cores, shared): keep test renders <= 450 px wide and <= 64 spp unless you
need more. Use `--mode 1` for layout work; it is ~50x faster.

## Module contract (every piece follows this)
A module is one GLSL file `modules/<name>.glsl` that defines
```glsl
void map_<name>(vec3 p, inout vec2 res)          // required: addObj(res, distance, float(matId)) for each part
bool mat_<name>(int id, vec3 p, inout Mat m)     // optional: fill m for the ids you own, return true
```
- Units metres, Z up, floor z = 0, SPEC frame (x along the desk wall from the lattice wall, y from the storefront
  glass at y = 0 to the desk wall at y = 6.64). Room numbers: `sfo_club/contrib/p7-room-measure/PLAN.md` + `plan.json`.
- **Bound your work**: wrap expensive parts in a cheap box test, e.g.
  `if(sdBox(p-c, h) < res.x) { ...detailed parts... }`. Every module runs for every ray step, so a module that
  doesn't bound itself slows the whole room.
- Distances must not overestimate. Displacement/noise/twist: multiply by a safety factor (0.5..0.8).
- Prefix every global name (functions, consts, #defines) with your module name to avoid clashes.
- **Material id ranges** (use only yours; core ids 1..99 are shared and read-only):
  100-199 architecture · 200-299 stone · 300-399 lattice+moss · 400-499 woods/floors/textiles ·
  500-599 chair · 600-699 furniture+fixtures · 700-799 plants+decor · 800-899 lounge backdrop+glass ·
  900-999 lighting fixtures/emitters · 1000-1099 people/props/misc · 1100-1199 library + demo scenes (S18).
- A material is procedural: albedo/roughness/metal/spec/emit/trans/ior/thin + a bent normal via `perturbN()`.
  Colours are linear (`srgbHex(0xRRGGBB)`). No image files.
- Reusable outside this room: expose parametric functions (`float sfo_chair(vec3 p, ...)`) and keep the
  room placement in `map_<name>`.
- Lights are not geometry: they live in the scene JSON (`"lights"`, schema below). Emissive materials are for
  visible glowing surfaces (LED strips, lamp diffusers), and should sit at the same place as a matching light.

### Light schema (scene JSON)
```json
{"type":"spot","pos":[x,y,z],"dir":[0,0,-1],"angle":70,"blend":0.4,"radius":0.03,"color":[1,0.8,0.6],"power":900}
{"type":"sphere","pos":[x,y,z],"radius":0.05,"color":[1,1,1],"power":100}
{"type":"rect","pos":[cx,cy,cz],"size":[su,sv],"u":[..],"v":[..],"color":[..],"power":W,"twoSided":false}
```
Power is watts-ish like Blender (point/spot intensity = P/4pi W/sr; rect radiance = P/(area*pi)). A rect emits
along cross(u, v). Max 48 lights per scene.

### Engine v1 (S1, 2026-12-20) — see core/CHANGELOG.md
- render.mjs runs 4 Chrome processes and denoises with OIDN by default (`--procs 1`, `--denoise 0`, `--raw x.png`).
- Extra light keys: `"profile": "downlight_wide"` (IES, core/ies/ or a path) and `"azimuth"` on spots, `"coneBlend"` on rects.
- Extra Mat fields: `coat`, `coatRough`, `sheen` (vec3), `sheenRough`, `difTrans` (all default 0).
- Scene keys: `"camera": {"preset":"iphone","kelvin":3500,"ev100":..,"vignette":..,"bloom":..}`, per-camera
  `exposure`/`wb`/`kelvin` (camera entry or `photoLook[name]`), `"emissiveGI"`, `"clampIndirect"`, `"shadowTransparent": [ids]`.
- Analytic lights are invisible to the camera; emissive surfaces at the same place show to the camera and in glass/mirror
  paths, and the light carries them after rough bounces (so emitters can use physical radiance).
- Every map() call site inlines the whole scene: start constant-bound loops at `ZERO` and never call map() from materials.

## Prior art
- Tykra (@ty_kra_lab) posts on SDF scenes built with Claude: single-HTML, live raymarched SDF scenes with GI,
  procedural materials, scenes as "a json with coordinates"; and SDF light baking (lighting gathered over many
  samples, then baked into textures for real-time playback). Write-up: https://mjrfx.com/field-notes/sdf-light-baking
- Inigo Quilez's distance functions and articles (iquilezles.org/articles) are the standard reference for the
  primitives and operators used here.
