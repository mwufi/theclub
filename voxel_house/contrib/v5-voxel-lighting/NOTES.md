# V5 voxel-lighting — physically lit block interior

`voxel_lighting.py` lights a block-built interior with three presets, built on the SFO `lighting.py` conventions
(lumens to watts at 683/4 lm per W, AgX tone, `measure_log_luminance` for auto exposure). It reads the SPEC
layout to find windows and fixtures.

```python
import sys; sys.path.insert(0, "/mnt/project-files/voxel_house/contrib/v5-voxel-lighting")
import voxel_lighting as VL          # imports lib/lighting.py from $SFO_LIB (default /home/claude/lib)
VL.render_config(scene, "preview", (960, 640))       # or "final"
rig = VL.preset_voxel_day(scene, "house.json")       # set scene.camera first: auto exposure needs it
rig = VL.preset_voxel_evening(scene, "house.json")
rig = VL.preset_voxel_golden(scene, "house.json")
```
Each preset clears the previous voxel or SFO rig first (`replace=True`), so they can be swapped on one scene.

## What each preset does
| preset | sky / sun | interior | tone |
|---|---|---|---|
| `preset_voxel_day` | Blender 5.3 MULTIPLE_SCATTERING sky (disc off) plus a Sun lamp at 42° elevation. Its azimuth is set 35° off the main window wall so sun patches land on the floor. | fixtures off (`interior_lights=0..1` to dim them in) | AgX Base Contrast, white balance 6200 K, auto key 0.2, highlight cap (99th percentile ≤ 16× white) |
| `preset_voxel_evening` | blue-hour sky (same model, sun at -4°, x0.006) seen through the windows | hearth fire 1900 K / 1800 lm, lanterns (LED candle, 2100 K, 110 lm), table lamps and sconces 2700 K | white balance 3400 K, tint -10, auto key 0.05 (reads as night). For a close-up on the fire use `ev_bias=-2.5` |
| `preset_voxel_golden` | sun at 5°, 20° off the window normal, so long warm shafts reach the back wall | fixtures at 30 % | white balance 5600 K (keeps it warm), key 0.3 |

All presets take `sun_elevation`, `sun_azimuth` (compass, +Y = north, +X = east), `key`, `ev_bias`,
`white_balance_k`, `look`, `windows=` (to override the layout) and `auto_exposure=False` (to keep your own EV).

### Physical pieces (usable on their own)
- **`sky_sun(elevation, azimuth)`**: the Sun lamp's strength and colour were measured from the sky model's own
  sun disc (`SKY_TABLE`, regenerate with `tools/calib_sky.py`, 12 s). That makes the sun to sky ratio
  physical: about 7:1 at 45°, and the sun goes deep orange by itself under 6°. Angular size is 0.53°.
- **`thin_glass_material()` / `glassify()`**: dust-free float glass modelled as a thin sheet (Fresnel at
  IOR 1.52 on each face, faint green tint, roughness 0). Sun shadow rays and diffuse sky light pass
  through it, so no caustics and no fake window lights are needed. `glassify()` swaps `glass*` materials on
  objects 0.4 m or larger. Small props such as tumblers keep the library glass.
- **`sky_portals(windows)`**: one Cycles portal per window rectangle, built from the layout.
- **`analyse_layout(layout)`** returns the window rectangles (glass cells between outside and inside air,
  grouped per wall plane), the interior bounding box and the main window normal.
- **Fixtures** (from `lights[]`, or called directly):
  - `hearth_fire()`: soot-black firebrick liner, two fire dogs, 3 logs plus a 70-piece charcoal bed. Glowing
    cracks use a blackbody at 1000–1450 K. Seven flame tongues, each a pair of crossed, optically thin cards
    with noise-wavy edges (2050 K at the base to 1450 K at the tips), are seen by the camera, reflections and
    glass, but not by diffuse rays. The light is 25 % from a soft point in the flames and 75 % from a hidden
    area light in the opening facing the room. That stands for the light
    leaving a real firebox, and stops the liner from blowing out. The fire is static (no flicker) and the same
    for a given seed. The opening is found from the layout: the side with the longest run of air.
  - `lantern()`: blackened iron frame, four thin-glass panes, wax candle with subsurface scattering, small
    blackbody flame and a 6 mm point light. Layout `at` is the light centre (V3's convention).
    `hang_from_z` adds a chain up to that height.
  - `candle()` gives 12 lm, like a real candle. `table_lamp()` has a translucent linen drum shade.
    `sconce()` is an open shade that lights up and down.
  - Unknown `kind` values get a bare 400 lm bulb at 2700 K.
- **`render_config()`** and **`expose()`**: see the render settings below.

## Render settings (recommended)
- Cycles CPU, **light tree on** (many small lights plus emissive fire), **surface path guiding on** with 128
  training samples (it helps daylight bouncing through windows), adaptive sampling.
- **OIDN** with albedo and normal passes, ACCURATE prefilter. Filter: Blackman-Harris, 1.5 px.
- Bounces: diffuse 6 (interiors depend on bounce light), glossy 4, transmission 8, transparent 32 (glass
  panes, flame cards). Caustics off, Filter Glossy 0.5.
- **Clamp**: direct 0. Indirect is set to `12 / 2^EV` by `tone()` / `expose()`, so it is always about 3 stops
  over display white. A fixed clamp would either eat real sun bounce in daylight or let fireflies through at
  night.
- **AgX Base Contrast**. Exposure comes from `expose()`: a denoised 128 px / 32 spp probe (about 5 s), with
  the log-average set to the preset key, capped so the 99th-percentile pixel stays under 16× display white.
- Preview: 960 px, 64 spp (the `preview` quality). Final: 1920 px, `quality="final"` (768 spp max, adaptive
  0.006).
- Cost: test room or V3 house, 480 px / 32 spp ≈ 20–30 s; 960 px / 64 spp ≈ 3–3.5 min per view on 4 CPU
  cores (`previews/render_log.txt`).

## Files
- `voxel_lighting.py`: the module.
- `tools/calib_sky.py`: measures the sky and sun-disc irradiance, producing `SKY_TABLE`.
- `tools/testroom.py`: a 10x8x6 test room (6x3 window wall, side window, stone hearth with a 2x1 firebox,
  lanterns, hanging lantern, lamp, sconces, candle) and a **stand-in block builder** (exposed faces only,
  rough sub-blocks). Set `LAYOUT=<house.json>` to build V3's house with it. It uses V2's `block_materials.get()`
  when that folder exists, otherwise library or flat stand-in materials.
  Usage: `python tools/testroom.py -- day|evening|golden <camera> out.png [res] [spp]`
- `tools/house_v1.py`: V3's house built with V1's builder plus a V5 preset (the real integration path).
- `tools/render_all.sh`: the preview set (`previews/render_log.txt` has exposures and timings).
- `previews/`: `house_*` = V3's layout built by V1 with V2 materials, 960 px / 64 spp (no props, and a flat
  stand-in ground instead of V6's exterior). `fire_closeup.png` uses the apron-less test layout.
  `t_*` = 480 px test-room iterations on the stand-in builder.

## Using it with V1's block builder (tested)
`tools/house_v1.py` builds V3's house with `blocks.build_layout(house, lights=True)` and applies a preset. The
presets call `adopt_v1()`, which takes over what V1 built so nothing is lit twice:
- V1 lantern lights (`VOX_lantern_light*`) are re-powered to this module's photometry: 110 lm × the preset
  scale, 2100 K. At scale 0 they are hidden. If V1 ran with `lights=False`, point lights are added at the
  layout light centres.
- V1's hearth glow light is hidden. Its cavity gets this module's fire: flames, ember chunks, and the
  point plus opening light, sized to V1's 0.72 × 0.62 m opening. V1's soot, ember and log slots are swapped
  to `soot_material()` / `ember_material()` (charred logs with glowing cracks).
- V1 window panes (`glass_clear_pane`) are swapped by `glassify()` to thin glass. V1's pane only lets
  *shadow* rays through. Diffuse rays (sky light and ground bounce coming in through the window) still
  stop at it, so the room is darker than it should be.
- Integration issue (V3 + V1): the raised stone apron in front of the hearth (slabs at x=2, top z=1.5)
  covers the lower 0.5 m of V1's floor-level 0.62 m firebox opening, so the fire is mostly hidden from
  standing height. Either raise the firebox floor to the apron top or drop the apron to floor level.
  `previews/fire_closeup.png` uses a test copy of the layout with the apron and mantel removed.

## Notes for V1 / the integrator
- Without V1, `hearth_fire()` builds its own soot liner in the `hearth` cell (`shell_size`, default 1x1x1 m).
  With V1, `adopt_v1()` puts the fire into V1's cavity (see above).
- Build window glass as a pane about 12 mm thick, centred in the glass cell, with a material named `glass*`.
  `glassify()` then turns it into thin glass. Do not use the library `glass_clear` (a solid Glass BSDF) on
  windows: it blocks the sun.
- The exterior from V6 should be lit by this sun and sky. `sky_sun()` only replaces `scene.world` and adds a
  Sun lamp. A dark-ish ground (albedo about 0.1–0.2) outside the window wall matters: it is what you see
  through the lower panes, and it bounces warm light up into the room.

## Library gaps
1. **Window glass blocks daylight.** Library `glass_clear` is a solid Glass BSDF: sun shadow rays and diffuse
   sky light can't pass it without caustics. That is why `lighting.window_fill()` fakes daylight with hidden
   area lights. Done instead: `thin_glass_material()` / `glassify()`. Library should offer a thin-glass
   variant (`glass_clear_thin`) and use it in `architecture.storefront`.
   - A trap found on the way: the Fresnel node flips IOR on back faces and reflects everything above 41°
     (total internal reflection). For a pane modelled as a box that makes the sun's shadow rays fully opaque
     at most sun angles. The fix is to feed it 1/IOR on back faces.
2. **No sun and no physical sky.** `lighting.py` only has `sky_world()` (an overcast gradient) and a constant
   `world_fill()`. Done instead: `sky_sun()` on the 5.3 MULTIPLE_SCATTERING sky, with a sun lamp calibrated to
   the sky's own disc (`SKY_TABLE`). Library should offer `sun_sky(elevation, azimuth)` with this
   calibration and a compass convention.
3. **Presets are SFO-shaped.** `_rig_context()` without a room assumes an LED cove around the scene bounds,
   a downlight grid on the ceiling and one window on the -Y face. None of that fits a house with a hearth and
   lanterns. Library should offer presets that take a list of windows plus a list of fixtures, and treat
   cove/downlights as optional fixture types.
4. **No light fixtures except the recessed downlight.** No lantern, candle, fire, table lamp, sconce,
   pendant, or translucent shade material. Built here, but they belong in `assets.py` (with lights inside,
   following the `recessed_downlight` lumen convention) and `materials.py` (`linen_shade`, `wax`, `soot`,
   `ember`).
5. **No fire or emissive effects.** No blackbody ember material, no flame. Done instead: `ember_material()`
   and `flame_material()` (optically thin Transparent + Emission cards), plus the point-plus-opening-light
   split.
6. **Colour from kelvin uses an sRGB curve fit (`kelvin_to_rgb`).** Blender 5 lights have a native blackbody
   temperature (`use_temperature`), and shaders have a Blackbody node. Used natively here. Library should
   switch, so lights and emitters agree.
7. **Fixed indirect clamp** (`setup_render`: 8.0) does not follow exposure. In daylight (EV ≈ 0) it is fine,
   but at night (EV +4 to +6) a clamp of 8 lets bright fireflies through. Library should scale the clamp with
   exposure, as `_scale_clamp()` does here.
8. **`setup_render` doesn't turn on path guiding** (Blender's default is off) and uses 4 diffuse bounces. The
   light tree is on only because that is Blender's default. Interiors lit through windows need guiding plus
   6 or more bounces. The library should set both explicitly.
9. **Auto exposure has one key** (`PHONE_KEY` 0.14). Day, golden and night need different keys (0.2 / 0.3 /
   0.05), or night turns into day. Library should make `auto_exposure()` take a per-preset key. Done here
   through `expose(key=...)`.
10. **`clear_lighting()` only knows SFO collections** (`sfo_preset` tag) and drops the world only if its name
    starts with `SFO_`. Fine to call, but other modules need their own tag. The library should use one
    generic preset tag.
11. **The `lumens_to_watts` point convention** (W = lm / 171, no 4π) gives correct candela only under the
    library's own assumption. Kept for consistency, but it should be documented with a worked example. A
    100 W-equivalent bulb is 1600 lm, i.e. 9.4 W in Blender.
12. **`lighting.auto_exposure` is biased by noise.** `measure_log_luminance` probes at 16 spp *without*
    denoising. In a dim interior the near-black noise pixels pull the log-average down 1–3 stops, depending
    on the materials, so the same key gave +3.8 EV on one view and +0.1 EV on the same view after a material
    change. Done instead: `measure_luminance()` (denoised probe, also returns the 99th percentile) plus a
    highlight cap in `expose()`. The library should use the denoised probe.
