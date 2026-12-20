# Q8 ceiling-detail: the ceiling as built

`ceiling.py` replaces the flat 2x2 ft textured plane (`architecture.acoustic_ceiling`) and the v1 ceiling props
with real geometry, built to the measured plan (contrib/p7-room-measure/plan.json).

## What is in it
| Part | How it is built | Measured from |
|---|---|---|
| **2x4 ft lay-in tiles** (1219.2 x 609.6 mm, long side along x) | Each tile is a closed solid: 19 mm fibre body, a beveled **tegular** edge (the face hangs 6.5 mm below the grid with a 3 mm, 45 deg arris), ±0.4 mm random seating tilt. Cut to the field outline and drilled for every recessed device with an exact boolean, so cut faces show the grey mineral-fibre core. | Grid lines in plan.json: x 1.70/2.92/4.13/5.35, y 3.74/4.35/4.97/5.59 (one grid node at 1.70, 3.74) |
| **Tile face** | Factory-painted fine-texture mineral fibre, as **true micro-displacement** (adaptive subdivision, 1.5 px): pin-holes (~3 mm cells, 0.5–1 mm holes, 0.55 mm deep), sand grain, a 0.6 mm humidity sag per tile, ±1.5 % tone per tile. `texture="fissured"` adds 1.4 mm worm fissures. The photos show the fine (non-fissured) texture, so that is the default. | IMG_4964 / 4968 close crops |
| **Exposed T-bar grid** | 9/16 in (14.3 mm) painted flange. Main runners along y every 4 ft (38 mm web + bulb), 4 ft cross tees along x, 2 ft cross tees where a 2x2 device splits a module. 0.4 mm butt gaps at every joint, galvanised webs above. | Thin seams in the full-res photos |
| **Supply diffuser** 2x2 | Plaque type: stepped frame resting on the grid, recessed back pan, 400 mm plaque hung 16 mm below with a dark perimeter slot, round neck + galvanised duct. | IMG_4964, snapped to the 2x2 half at (2.005, 5.874) |
| **Return grille** 2x2 | Perforated face with real holes (3/16 in holes, 1/4 in stagger, ~51 % open), rolled border, black plenum + duct collar. | IMG_4964 top-left, snapped to (1.395, 4.654) |
| **Speaker-strobe** | Round body, perforated speaker grille, red **FIRE** text, prismatic polycarbonate lens (real ribs) with xenon tube + reflectors. | plan.json `fire_strobe` (1.59, 4.02) |
| **Smoke detectors** (2) | Low profile: base, chamber cap on 12 posts with a dark vent gap, red status LED. | (2.02, 5.39), (5.22, 5.39) |
| **Ceiling speakers** (2) | 8 in: thin rolled flange, domed micro-perforated grille (real holes), black cone + dust cap behind. | (4.76, 6.00), (1.78 → 1.846, 4.71), nudged 6 cm so it no longer straddles a main runner |
| **Sprinkler** | Concealed cover plate floating 3 mm under the tile on a cup (this is the "small_sensor" in plan.json; it reads as a sprinkler plate in the photos) | (2.84, 5.39) |
| **Downlights** (5) | 4 in ring-lens trims: thin flange, near-flush opal **ring** lens with a dim centre disc, which is the bright ring in IMG_4968. The lens is the visible source only (hidden from diffuse rays). The IES light already in the scene does the lighting and is moved up into the lens plane (`seat_lights=True`). | `DOWNLIGHTS_MEASURED` |
| **Soffit** | Eggshell latex finish: roller orange-peel, taped butt joints every 8 ft that show as a faint 0.45 mm crown with a slight sheen change, a few screw-pop dimples on 16 in framing, and a 3 mm rounded corner bead on the free edge (Bevel modifier). | IMG_4968 |

All devices are also registered with `assets.build()` by `ceiling.install()`. That adds v2 of `smoke_detector`,
`ceiling_speaker_round` and `recessed_downlight`, plus the new `ceiling_diffuser_plaque`, `return_grille_perforated`,
`fire_speaker_strobe` and `sprinkler_concealed`. `ceiling_diffuser_square` is an alias of the plaque diffuser.

## How to call it
```python
import ceiling as C
# in scene/build_scene.py, after the room, lighting preset and ceiling fixtures are built:
C.install_measured(bpy.data.collections["SFO_Room_Shell"])         # replaces arch.ceiling + SFO_Ceiling_Fixtures
# generic, any room:
C.build_ceiling(field_poly, z=3.14, grid_origin=(1.70, 3.74), module=(1.2192, 0.6096),
                layins=[("supply", x, y), ("return", x, y)],
                devices=[("downlight", x, y, 0), ("smoke", x, y, 0), ("speaker", x, y, 0),
                         ("sprinkler", x, y, 0), ("fire_strobe", x, y, rot)],
                texture="fine" | "fissured", true_disp=True, pixel_size=1.5)
```
Merge into build_scene.py (one line, after the `SFO_Ceiling_Fixtures` loop):
`import ceiling; ceiling.install_measured(room)`. Nothing else in the library changes. The `--disp` stone flag is independent.

## Cost
* Build: about 0.6 s (exact boolean on about 40 tiles).
* Render (CPU, 4 cores, guiding on): the ceiling adds little in the room views. The tile micro-displacement is
  diced in camera space (1.5 px), so distant tiles cost almost nothing. Close-ups at 1024 px / 40 spp took about
  4–5 min each, like the other room views. For a cheaper preview, use `true_disp=False` (bump only, same look
  beyond about 1 m).
* Recommended final: `true_disp=True, pixel_size=1.0` for hero ceiling close-ups and 1.5 for room views.

## Notes for the merge (Q2 lighting)
* `seat_lights=True` moves any SPOT/POINT light within 12 cm of a downlight trim up to 3.5 mm under the lens, so the
  trim's baffle physically cuts it off. If Q2 builds its own downlight trims, pass `seat_lights=False` and drop
  "downlight" from `DEVICES_MEASURED` (or keep these trims and let Q2 place only lights).
* The downlight lens luminance comes from lumens over lens area in the lighting module's photometric convention
  (`lighting.EFFICACY`), so it stays consistent if Q2 recalibrates exposure.
* The renders use the current look (exposure 1.4, WB 3500 K, tint -12). The ceiling still reads hotter than in
  the photos. That is exposure and cove intensity, which belong to Q2, not to ceiling albedo: the tile albedo is
  set to a real-world LRV of about 0.88.

## What the comparisons show (honest read)
* IMG_4964 view (`previews/compare_4964.jpg`): the field now reads as 2x4 tegular tiles on a thin white grid. The
  speaker-strobe, speaker, perforated return, smoke detector, plaque diffuser and ring downlights sit where the
  photo has them. Before, there were 2x2 seams in a texture, and the speaker, smoke detector, strobe and downlights
  were missing or invisible.
* IMG_4968 view: little changes there. Only the 2x4 seams change, because the solved camera for this close-up
  doesn't include the ring downlight that the photo shows near the cove corner. That is a camera/plan offset
  (the photo's light is about 0.5 m from DOWNLIGHTS_MEASURED (1.05, 3.20)), not something missing in the ceiling.
* Pin-holes show as fine dark specks at 0.5 m, as on real fine-texture tile. If they should be quieter, lower
  the -0.00055 pit depth in `mat_tile_face`.

## Files
* `ceiling.py` (new module; drop into lib/)
* `tools/render_ceiling.py`: builds the current room with build_scene.py, swaps the ceiling in, and renders the photo
  cameras plus ceiling close-up cameras (`ceil_up`, `ceil_diffuser`, `strobe`, `spk`, `dl`).
* `previews/`: before/after against the photos.
