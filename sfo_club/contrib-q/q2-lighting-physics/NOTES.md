# Q2 lighting-physics: physically calibrated lighting + render settings

Deliverables in this folder:

- `lighting_physical.py` is the module. It's a drop-in next to `lib/lighting.py` and reuses its lm↔W convention (`EFFICACY`, `IES_K`).
- `build_scene_q2.py` is `scene/build_scene.py` plus the physical rig, the fit and calibration, and the lux plan (`--lighting legacy` gives the old look back).
- `sfo_downlight_reflector_1100lm.ies` is the simulated downlight photometry as a standard LM-63 file.
- `renders/` holds the after renders (800 px). `sheets/` holds photo | before | after sheets, the lux plan and the candela polar.
- `fit/` holds the light-balance fit data and results (JSON).
- `tests/` holds the small verification scripts (emission calibration, single-downlight lux test, ceiling cut-out check).

## How to use

```python
import sys; sys.path[:0] = ["/path/to/lib", "/path/to/contrib-q/q2-lighting-physics"]
import architecture as ARCH, lighting_physical as LP
room = ARCH.build_room_measured()
rig  = LP.install(room)                    # removes presets/grazers/fills; cove + downlights + ceiling cut-outs
LP.setup_render_physical(scene, "final")   # "preview" | "final" | "hero"
LP.physical_camera(cam)                    # 24 mm eq, phone-equivalent f/6.3, ray-cast autofocus
LP.apply_photo_calibration(scene)          # EV 1.2, WB 3410 K, tint +2.25 (solved, see below)
lux, ext = LP.illuminance_map(scene)       # optional photometric plan (lux)
```

Scene build: `/opt/bvenv/bin/python build_scene_q2.py --lib <lib> --render 4964,4969 --res 800 --quality final --samples 256`
(`--fit 4964,4969` re-runs the inverse fit, `--lux out/lux` writes the plan, `--grazers 1` adds the optional slots).
Needs `pip install OpenEXR` in the venv (it reads the multi-part pass EXRs; OpenImageIO is used instead if present).

## What's physical

1. **LED cove as geometry.** An aluminium U-channel lies on the soffit top inside the real cove pocket (soffit 2.98–3.02 m, field 3.14 m). It's tilted 30° toward the room. A 12 mm opal lens is the only emitter. The lens radiance comes from the tape's lm/m: Cycles mesh strength = lm/m ÷ 171 ÷ width ÷ π. I measured that a mesh of strength S emits π·S·A W, while an area light of power P emits P (`tests/emit_cal.py`). Light leaves only through the 12 cm slot and off the ceiling, as in IMG_4968.
2. **Downlights with simulated photometry.** A Monte-Carlo run (400k rays, numpy) sends light from a Lambertian COB through a semi-specular aluminium reflector (R 0.86, 6° scatter) and out of a 90 mm aperture, 60 mm deep. The binned exit directions give an absolute IES file with 90 % efficiency, a 47° beam and a 45° geometric cut-off.
   - The visible trim is real: a white flange, the reflector, and a regressed lens. The lens luminance is peak cd ÷ lens area, and it's visible only to camera and glossy rays, so no light is counted twice.
   - Verified with one fixture: 211 lx measured under it at 3 m, against 220 lx predicted.
3. **Fixed a real bug in the shared scene.** The ceiling is a single opaque plane, so any light placed in a recessed trim was sitting above it, with zero light below (it measured 0 lx). `install()` now gives the acoustic field its 16 mm thickness (Solidify) and cuts real round openings with an exact Boolean.
4. **The wall-wash, found.** In the photos the stone is lit mostly by the cove: about 1370 lm/m bounced off a ceiling that begins only 0.2 to 0.4 m from the wall, so every wall point sees a large bright source at 55 to 80 deg elevation. That is raking top light, and it is what makes each upward carved facet light up. The two rows of perimeter downlights add scallops below 1.9 m. Their positions match the P7 plan: I ray-cast their pixels in IMG_4964 through the solved camera and got (3.48, 5.33) and (5.49, 5.29), against the planned (3.65, 5.36) and (5.67, 5.36).
   - The downlights sit 1.1–1.3 m off the stone walls. With a 45° cut-off, the beam edge reaches the wall at about 1.9 m, and below that the light rakes down at 35–45° from vertical. That's what lifts every upward carved facet and shadows the lips (IMG_4969).
   - The photo colours back this up: under the soffit the wall is warmer (cove), and below the prints it's cooler and brighter (downlights).
   - `grazer_slot()` (a concealed LED slot at the soffit/wall junction, `--grazers 1`) is available. The photo fit sets it to zero, so it's off by default. For a "better than reality" look with deeper relief, add it at 150 to 300 lm/m.
5. **Colour.** CCT is converted to Rec.709 through Planck × CIE 1931 (Wyman fit) and normalised to luminance 1, so lumens never change with CCT. The old helper normalised max = 1, which quietly cut 2700 K output by about 40 %.

## Calibration: inverse lighting, not eyeballing

`fit_light_balance()` renders one probe per photo camera with **light-group passes** (cove / down / graze / other) plus object-index, diffuse-colour and **position** passes.

- RGB rendering is linear per emitter and per channel, so changing a group's flux or CCT is an exact per-channel rescale of its pass. That means any rig can be re-evaluated without re-rendering.
- Probes are chosen by object and by world height, so they survive the small camera mismatches:
  - paper white = print pixels with albedo > 0.7
  - wall under the soffit (z 2.2–2.9)
  - wall under the prints (z 0.95–1.15)
  - central ceiling field (the plan box from ray-casting the photo region)
- Fitted: flux ratios, CCTs, one shared phone white balance, and one exposure per shot, all through the actual AgX transform (`image.save_render`).

Probes: paper white, the wall under the soffit and under the prints (4964 and 4969), the central ceiling, and LVP and carpet floor patches (photo boxes ray-cast to z = 0). The floor probes decided it. With wall probes alone, a downlight-dominated mix fits just as well, but it puts a bright hot floor under every fixture (first final render, `sheets/rejected_downlight_dominant_4964.jpg`). The photos' floor-to-wall ratio is only reproduced when most of the light is the cove's indirect light.

Result. Downlights are fixed at a realistic 1100 lm; CCTs are fixed at product values because colour temperature and the phone's white balance are degenerate:

| | value |
|---|---|
| cove | high-output 2700 K tape, 14.4 W/m (4.4 W/ft) x 112 lm/W x 0.85 opal lens = **1370 lm/m** (21.7 m, 29,800 lm) |
| downlights | 5 x **1100 lm, 3500 K**, simulated reflector (47 deg beam, 45 deg cut-off) |
| phone WB / tint | 3410 K / +2.25 |
| exposure | +1.05 EV (4964), +1.34 EV (4969); default 1.2 |

| probe (sRGB) | render | photo |
|---|---|---|
| 4964 paper white | 194 172 154 | 194 177 167 |
| 4964 wall, under soffit | 186 162 141 | 178 147 119 |
| 4964 wall, under prints | 175 150 130 | 189 171 156 |
| 4964 carpet | 155 141 128 | 158 149 147 |
| 4964 LVP | 195 163 144 | 184 132 104 (the LVP material is lighter and less saturated than the real floor; for Q5) |
| 4969 paper white | 201 181 165 | 205 186 172 |
| 4969 wall, under soffit | 192 169 150 | 187 156 128 |
| 4969 wall, under prints | 179 155 135 | 183 162 143 |
| 4964 central ceiling | 203 186 170 | **154 122 99** |

**Known gap: the ceiling.** In the photo, the mid-ceiling reads about 0.8 EV darker than paper white. No physical mix of these sources can do that.

- Even with downlights only, the ceiling (lit by floor bounce) comes out about equal to the paper. With the cove it comes out brighter.
- So I put a low weight (0.15) on the ceiling and didn't distort the lights to match it.
- Likely causes:
  - the iPhone's local HDR tone mapping
  - fissured tiles darkening under grazing light, which a Lambertian 0.83-albedo tile doesn't model (a natural follow-up for Q8 ceiling-detail)
- The light-group data is saved, so a refit after Q8 takes seconds: `tests/refit.py fit/fit_data.json`.

**Photometric sanity check** (`sheets/lux_plan.png`): horizontal illuminance over the room has a mean of 256 lx and a median of 200 lx. That's a normal hospitality lounge level (work surfaces are usually 200 to 500 lx), reached with real product values: a high-output cove plus five 1100 lm downlights. The phone then needed only about +1.2 EV, which is plausible for a night-mode shot. Desk 1 has no downlight overhead in the P7 plan, so it's the dimmest spot.

## Render config (`setup_render_physical`)

- Path guiding: surface, parallax-aware VMM, guided direct light, MIS weights; 128 training samples. This room is lit by light that went through a cove slot and bounced, which is exactly what guiding is for.
- Light tree on; light threshold 0, so the dim cove isn't culled.
- Clamping: direct off, indirect 10. Reflective caustics on (quartz and chrome bounce), refractive off. Filter glossy 0.5.
- Bounces: diffuse 6, glossy 4, transmission 8, transparent 16, total 16.
- OIDN with albedo and normal passes, ACCURATE prefilter, HIGH quality.
- Adaptive sampling. Blackman-Harris 1.5 px. AgX Base Contrast. Black world.
- Camera: iPhone main camera equivalent, 24 mm with the DOF of f/1.78 on a 9.8 mm sensor → **f/6.3** on the 34.6 mm frame, ray-cast autofocus. This means DOF only shows where the phone would show it (close-ups at 0.5 m), and the room views stay sharp.

## Recommended final settings and cost (4-core CPU)

| preset | spp / threshold | cost at 800 px |
|---|---|---|
| preview | 128 / 0.03 | ~2–3 min/view at 640 px |
| **final (recommended)** | 256–1024 / 0.008 | ~15 min/view at 256 spp; ~45–60 min at 1024 |
| hero | 4096 / 0.004 | hours; only for a single still |

Probe and fit: about 1 min per camera. Lux plan: about 1 min.

## Merging

- New module only. `lib/lighting.py` is untouched.
- In `scene/build_scene.py`, replace the `preset_lounge_night_warm(...)` and `wall_grazer(...)` block with `LP.install(room)`, and replace `L.setup_render` / `preset_photo_match_iphone` with `setup_render_physical` + `physical_camera` + `apply_photo_calibration` (see `build_scene_q2.py`, `--lighting physical`).
- `install()` changes the shared ceiling object: it adds the Solidify and Boolean modifiers. Q8 (ceiling) should keep the openings at `ARCH.DOWNLIGHTS_MEASURED`, or call `LP.cut_ceiling_holes()` on its own ceiling.
- `apply_photo_calibration` values depend on materials. If Q1/Q5/Q8 change the albedos, re-run `--fit`.

## Stone relief: what lighting can and can't do

The after renders match the photos' colour and levels, but the carved relief reads weaker than in IMG_4969. I tested whether light direction explains this. I re-rendered 4969 with the optional grazing slot at 350 lm/m (`sheets/compare_4969_grazer_option.jpg`), and it barely changes the relief.

So the gap isn't the lighting. The current shader-displacement stone simply has too little real depth or facet definition at that distance. Q1 (carved-tile geometry) should fix it, and the cove's 55–80° top light will pick it up. The old "before" look got its relief from 1500 lm/m fake grazers plus a fill light, which also flattened the floor and soffit.

IMG_4968 uses a hand-placed camera, so it doesn't frame the downlight or the cove line the way the photo does. Its soffit underside now reads grey like the photo, not white.

## Renders in this folder

All renders are 800 px, 256 spp, with path guiding and OIDN. Each takes about 14–19 min on 4 cores.

- `renders/render_4964.png`, `render_4969.png`, `render_4968.png`: default physical rig, calibrated.
- `renders/render_4969_grazers.png`: the same with the optional grazing slot.
- `sheets/q2_before_after_vs_photo.jpg`: photo | before | after for 4964, 4969 and 4968.
- `sheets/rejected_downlight_dominant_4964.jpg`: the first fit (walls only), kept to show why the floor probes matter.
- `sheets/lux_plan.png`: horizontal illuminance plan.
- `sheets/downlight_candela_polar.png`: simulated candela curve of the downlight.
