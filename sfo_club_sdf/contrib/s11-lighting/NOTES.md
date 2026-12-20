# S11 lighting + look (scenes/lighting.json, modules/lighting.glsl, ids 900-999)

## What is lit, and by what (read off the photos)
* **LED cove (main light).** A continuous warm strip on top of the dropped soffit (underside z 3.00), at the
  soffit's inner edge, aimed up and inward at the raised 2x4 acoustic field (z 3.12). It runs round the whole field:
  along the desk wall, the lattice wall, across the end wall above the shelves (corner at x ~5.35, 4964 + video),
  and along the curved soffit over the slat partition. 4968 shows the hot line on the field just past the lip, a
  ~1 m gradient inward, the vertical soffit fascia lit only by bounce, and the LED itself hidden.
* **Two downlights** at plan.json `downlight_a/b` (3.65, 5.36) and (5.67, 5.36): bright annular LED ring, dim
  centre (4968, video). Neutral-warm (~3000 K) next to the amber cove (~2500 K).
* **The "wall wash" on the carved stone has no dedicated fixture.** There is no grazer or reveal at the
  wall/soffit junction (4964/4968 crops: the wall right under the soffit is the darkest band). The relief is drawn
  by the cove-lit ceiling field (a big bright source above and in front of the wall, so every carved facet reads
  top-lit) plus the two downlights 1.28 m off the desk wall, which hit it at a steep grazing angle. So the wall
  wash comes from the cove and the downlights as built, with no extra light.
* **The lounge through the glass**: env radiance (missed rays through the storefront) at ~25 nits, 3000 K.

## Units and look
* Light colours are blackbody (CIE 1931 fit) normalised to luminance 1. `power = 2^unitsEV * lumens / 683`, so
  scene radiance 1 = 683/32 = 21.3 nits (`unitsEV` 5). That keeps radiances ~1, so the tracer's firefly clamp (64)
  works. Emissive materials in lighting.glsl use the same scale (`lighting_UNITS`).
* Lumens: cove 300 lm/m, downlights 2500 lm each (6" commercial class). The ratio was solved from cove-only and
  downlight-only passes so that the ceiling-field to wall ratio matches 4964 (~0.7). Cove alone gives ~0.95, which
  is the flat, ceiling-heavy look. The downlights also bring the carpet up.
* **Exposure +1.0 EV, WB gains [0.870, 0.976, 1.620]** (about a 4500 K correction on a 2500/3000 K scene, so warm
  stays warm, like the iPhone night look). Solved by `tools/calib.py` so the display of the blockout desk wall
  matches the photo's wall (sRGB 170/137/107) on IMG_4964. The display is AgX (`look` 0). The Blender build landed
  on +1.3 to 1.4 EV and 3500-3800 K for the same room, which is consistent. **Recalibrate when S3's stone albedo
  lands** (the blockout stone is e4ddd0): `calib.py render.f32 IMG_4964 0.5 5 4.4 4.9  0.3 5 3.3 4.4`.
* maxBounce 5.

## Files
* `tools/make_lighting.py OUT.json [--cove-lm-per-m --cove-k --cove-z --cove-setback --cove-tilt --down-lm
  --down-k --down-angle --env-nits --ev --wb --lounge ...]` generates scenes/lighting.json. Edit numbers there,
  not in the JSON. `--lounge` adds lights beyond the glass for S10's backdrop (off by default, see below).
* `tools/look.py`: numpy copy of the engine's display transform (EV, WB, AgX) + .f32 loader.
* `tools/calib.py`: solve EV + WB for a render region against a photo region.
* `tools/hdrstat.py`: luminance stats of an .f32.
* `modules/lighting.glsl`: cove channel (aluminium housing + opal diffuser, tilted 50 deg, follows
  `lighting_COVE[]` = the same path as the JSON) and downlight lenses (ring profile). Reusable:
  `lighting_channel2(q, tilt, w, h)`, the 2D LED channel profile.

## Cove geometry I assume (S2 please match, or tell me yours and I'll move the lights)
Cove path (inner soffit edge, z 3.00 underside), clockwise from the lattice/desk corner:
(0.40,6.24) (5.35,6.24) (5.35,4.686) then the slat partition polyline offset 0.45 m toward the desks:
(5.186,4.596) (4.289,4.118) (3.345,3.620) (2.419,3.157) (1.873,2.838), then across the entry (0.40,2.838) and back
up the lattice wall. The strip sits 2 cm inside that edge at z 3.035, facing 50 deg up toward the field, and
cuts off light below the horizontal (rect `coneDir`/`coneAngle`), as the lip would. The pocket needs a clear path
from there to the field: the blockout soffit is a solid box up to z 3.12, so in the blockout the strip hangs just
in front of it.

## Known gaps / why previews are noisy
The room is lit almost entirely by **indirect light off a narrow, very bright ceiling band**. With uniform light
picking and no MIS, that is heavy-tailed: 64 spp still shows salt-and-pepper noise, and only region means are
reliable. A clamp on indirect NEE at 4 (radiance units) removes 25% of the energy, so it is not a fix. This needs
S1's work (below). Calibration used region means of 128-256 spp renders, which are unbiased.

## Requests
* **S1 (renderer)**
  1. MIS for emissive SDF surfaces, then `#define PT_MIS` in the assembled shader. lighting.glsl switches the cove
     diffuser and downlight lenses to physical radiance under `PT_MIS`. Without it they would double-count the
     matching analytic lights, so they are dimmed now.
  2. Power-weighted (or better, irradiance-estimate weighted) light selection. 9 cove rects + 2 spots, picked
     uniformly now.
  3. Denoiser for the headless path. Path guiding or a light cache would help more here: everything is bounce
     light off the cove band.
  4. Rect light `coneAngle`: engine.js writes D.w = -2, so the shader's soft edge always runs from cos(angle/2) to
     1.0, a broad falloff rather than a cut-off. Please add a `coneBlend` (I'd use cut-off at 80 deg from coneDir,
     blend 0.15).
  5. Per-camera look: honour `exposure` (EV offset) and `wb` on a camera entry, and merge `cameras` and
     `photoLook` from included JSONs (loadScene only merges lights/modules/env/exposure/wb/look/maxBounce).
     Then I can put refined close-up cameras + per-photo EV in lighting.json.
  6. When spot `"profile"` lands, I'll switch the downlights to the `downlight_wide` IES shape.
* **S2 (arch)**: the cove pocket (above). Bound the ceiling field to the room (don't use a half-space over y < 0),
  so lounge lights can light S10's backdrop.
* **S8 (fixtures)**: the downlight trims go round my lenses: lens disks radius 0.048 at z 3.111-3.117, centres
  (3.65,5.36) and (5.67,5.36). Leave the inside of the trim open, or tell me your aperture radius.
* **S10 (backdrop)**: `make_lighting.py --lounge` adds a 16 x 12 m warm ceiling panel at z 4.2 and a cove line
  over y < -1. They are off by default because the glass blocks their shadow rays into the room (wasted light
  samples). When your geometry lands, tell me which lights you need and I'll add them.
