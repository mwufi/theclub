# S1 renderer: core v1

Full change list: `core/CHANGELOG.md`. This file has the measurements, how to use the new things, and known gaps.

## Measurements (4-core container, SwiftShader)
Equal-time on the v0 blockout room (`scenes/room.json` as of 21:35, IMG_4964, 200x267), error vs. a 1024 spp v1
reference (`previews/room_v0_vs_v1_equal_time.png`):

| render | wall time (excl. compile) | RMSE | relMSE |
|---|---|---|---|
| v0, 64 spp | 58 s | 0.518 | 0.175 |
| v1, 64 spp, no denoise | 18 s | 0.135 | 0.0188 |
| v1, 208 spp, no denoise | 59 s | 0.072 | 0.0054 |
| v1, 16 spp + OIDN | 5 s | 0.061 | 0.0037 |
| v1, 64 spp + OIDN | 18 s | 0.046 | 0.0023 |

- At the same spp, v1 has 9x lower relMSE (light selection + MIS + Sobol); at the same time 32x lower; with OIDN,
  5 s of v1 beats 58 s of v0 by 48x. Mean brightness matches the reference within 0.1 %.
- Per-sample cost: about +20 % over v0 (MIS and lobe work), more than paid back by using all 4 cores (v0 used one).
- White furnace (`tests/furnace.json`, `previews/furnace_v0_v1.png`): Lambert 1.000, white metal r 0.2/0.6/1.0 =
  0.997/0.996/0.987, white dielectric 0.999, coated white 1.001. v0: rough metal 0.296 and 0.828 (lost energy).
- Full room on the share at 22:20 (all modules): compile ~45 s per process, 14-15 s per spp per process at 200x267,
  peak memory 11.8 GB with 4 processes (compiles are staggered by free memory). `previews/full_room_share_8spp_oidn.png`.
  Before the restructure the full room lost the WebGL context (v0 core too).

## Using it
- `node core/render.mjs scene.json --cam X --w 450 --spp 32 --out x.png` now uses 4 processes and OIDN. Add
  `--raw noisy.png`, `--aov prefix`, `--denoise atrous|0`, `--procs 1` (low memory).
- Materials: `m.coat`, `m.coatRough`, `m.sheen` (vec3), `m.sheenRough`, `m.difTrans`. Core palette updated:
  felt has sheen, quartz a clear coat, leaf uses difTrans.
- Lights: `"profile"` (IES name in core/ies or a path) + `"azimuth"` on spots; `"coneBlend"` on rects.
- Scene: `"camera": {preset, ev100, exposureComp, kelvin, vignette, bloom, bloomRadius}`, per photo camera
  `exposure`/`wb`/`kelvin`/`ev100` on the camera entry or in `photoLook[<camera>]`; `"emissiveGI"`,
  `"clampIndirect"` (default 8), `"omega"` (over-relaxation, default 1), `"shadowTransparent": [ids]`, `"shadowT"`.
- Writing modules: start constant-bound loops at `ZERO` (from lib.glsl) so they aren't unrolled; never call map()
  from a material (each call site inlines the whole scene).

## Known gaps / next
- No adaptive sampling, path guiding or light cache yet (S11 asks; the cove-bounce lighting would benefit most).
- Blue-noise screen-space distribution not done (Owen-scrambled Sobol per pixel only); OIDN hides it anyway.
- Rect lights are sampled by area, not solid angle (fine for strips, noisier for big panels close to a surface).
- Solid (non-thin) glass blocks shadow rays; caustics only through BSDF paths (regularised).
- Bloom is headless-only; the viewer has vignette and WB but no bloom.
- Compile time is the main cost on the full room (~45 s per process). A precompiled-shader cache isn't possible in
  SwiftShader across processes; keeping modules' unrolled loops down is the lever.
