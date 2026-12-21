# S11 lighting + look (scenes/lighting.json, modules/lighting.glsl, ids 900-999)

State at 23:45. Rig v4 against S1 core v1, S19 arch v2, S8 fixtures, S10 backdrop. Previews in `previews/`.

## What lights the room (read off the photos)
* **LED cove (main light).** A continuous warm strip in the soffit pocket, washing the raised 2x4 field (z 3.12)
  from the soffit's inner edge (underside z 3.00) all the way round: desk wall, lattice wall, end wall above the
  shelves, and the curved soffit over the slat partition. 4968: hot line just past the lip, ~1 m gradient inward,
  fascia lit only by bounce, LED hidden.
* **Two downlights** at (3.65,5.36) and (5.67,5.36): annular LED ring with a dim centre, ~3000 K next to the
  ~2500 K cove.
* **The "wall wash" on the stone has no dedicated fixture.** There is no grazer or reveal at the wall/soffit
  junction, and the band right under the soffit is the darkest part of the wall (4964/4968 crops). The relief is
  drawn by the cove-lit ceiling field above and in front of the wall, plus the downlights 1.3 m off it.
* **Lounge through the glass**: S10's 8 lounge rects (core v1 emitters no longer light bounces, so the lounge
  needs analytic lights) + `BACKDROP_FILL_LIGHTS`. The storefront
  glass (id 105) is in `shadowTransparent`, so lounge light reaches the room. env = 25 nits, 3000 K, for any
  escaping rays.

## Rig (tools/make_lighting.py defaults; edit there, not in the JSON)
| what | value |
|---|---|
| cove | 300 lm/m, 2300 K, 13 rect strips 12 mm wide along S19's v2 soffit edge, LED at z 3.078, 2.5 cm behind the edge (inside the pocket, just above the 3.07 lip), facing 10 deg up toward the field; cut-off cone 35 deg up, +-45 deg, blend 0.3 (the lip's job) |
| downlights | 2 x 2500 lm, 3000 K, IES `downlight_wide`, sphere r 0.03 at z 3.075 (clear of S8's lens) |
| lounge | S10's 8 rects (4 `s10_field` 7 x 4.6 m at z 3.70, 111 W; 4 `s10_deep` 9 x 5 m at z 3.25, 113 W; `--lounge-scale`), `BACKDROP_FILL_LIGHTS`; env 25 nits |
| units | colours blackbody (CIE 1931) with luminance 1; power = 2^unitsEV * lm / 683, unitsEV 5, so radiance 1 = 21.3 nits |
| look | `exposure` +3.1 stops, `camera` {preset iphone, kelvin 3400, bloom 0.004}, AgX, maxBounce 5 |

**Calibration (IMG_4964, full room, 64 spp).** Solved EV + kelvin together (`tools/calib.py`, the engine's Bradford
WB ported to numpy in `look.py`) on three surfaces:

| surface | photo sRGB | render sRGB |
|---|---|---|
| desk-wall stone | 170 137 107 | 162 129 104 |
| left print mat | 188 171 162 | 204 191 178 |
| open carpet | 158 150 147 | 159 148 141 |

The Blender build landed on +1.4 EV / 3500 K for this room. Ours differs in EV only because of the unit scale.
The 4968 close-up showed the v3 cove (400 lm/m, 2500 K) clipping to near-white where the photo is amber, so v4
uses 300 lm/m at 2300 K, re-solved. `previews/cmp_IMG_4965.png` (v3) and `cmp_IMG_4968.png` (v3, rough hand-placed
camera) match in level, and `cmp_IMG_4964.png` is v4.

## How the cove got there (in case someone moves the soffit again)
`previews/cove_pocket_vs_open_vs_final.png` shows cove-only passes, left to right: (a) LED at the pocket floor
aimed 30 deg up: most of the light dies in the pocket. (b) LED hanging in front of the lip: bright, but it leaks
straight down onto the far walls (the desk wall got 10x the carpet's light). (c) Final: LED just above lip height,
aimed nearly flat across the field, with a cut-off at the lip line. Rule of thumb: in a 5 cm slot, only near-horizontal
light reaches the middle of the field, so aim flat and cut everything below the lip.

## Module (modules/lighting.glsl)
* Cove channel: aluminium housing + opal diffuser (`lighting_channel2(q, tilt, w, h)`, reusable 2D profile),
  following `lighting_COVE[]`. The constants block between `// <make_lighting.py>` markers is generated:
  `make_lighting.py scenes/lighting.json --glsl modules/lighting.glsl`.
* Downlight lenses: a glowing skin 0.5 mm proud of S8's `FX_DL_LENS`, ring profile. Both the flush and the
  `ARCH_CEILING_CUT_FIXTURES` (recessed, now active) positions are handled.
* Emitters are physical radiance (`PT_MIS` is always defined by core v1), so they don't double count.

## Tools
`make_lighting.py` (rig + GLSL constants), `look.py` (engine display + WB in numpy), `calib.py` (solve EV + kelvin on
regions), `passes.py` (per-light-group region medians, for balancing cove/downlight), `hdrstat.py`.
To rebalance: render `--hdr` passes with one light group each (`name` = cove / downlight / lounge_fill), then run
`passes.py cove downlight lounge_fill`.

## Known gaps
* The ceiling field still reads a little brighter and less amber than the photo away from the cove edge.
* Noise: the room is lit mostly by bounce off a narrow, very bright cove band, so raw 64 spp is still grainy, and OIDN
  can leave soft blotches along the curved soffit at 240 px. Final frames want 256+ spp.
* No per-photo EV. The phone metered each shot differently (QA's medians), but one EV fits 4964 and 4965. If a
  close-up needs one, add `"exposure": dEV` to its entry in S13's cameras.json, or a `photoLook` entry here.
* Stone/carpet albedo changes (S14/S5) move the calibration: re-run `calib.py` with the three regions above.

## Requests
All earlier requests (MIS, light selection, denoiser, rect cone blend, per-camera look, IES, include merging,
the cove pocket, lens positions, lounge lights) are done by S1/S2/S8/S10/S19. None open.
