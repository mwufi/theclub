# Q5 floors: carpet tile + LVP as real geometry

`floors.py` replaces `architecture.floor_zones` and keeps the same signature and return dict (`floor`, `carpet`,
`strip`). It adds two keys: `pile` (the loop curves object) and `subfloor`. `floor_patterns.py` is pure numpy
(no bpy) and holds the carpet design synthesis, so it can be previewed outside Blender.

## What it builds
**LVP (`arch.floor`)**
- Every plank is its own mesh island: 0.178 x 1.22 m x 5 mm (7" x 48"), with a 4-sided 45° micro-bevel
  (0.8 mm) and a 0.1 mm joint.
- Per-plank lippage (σ 0.15 mm) plus a small cross-tilt (σ 0.1 mm), so the floor picks up grazing light
  plank by plank.
- Running-bond layout like a real install: each row starts with the previous row's offcut, and end joints
  are at least 15 cm from the row before.
- An EXACT boolean clips the planks to the room outline grown by `margin` and cuts out the carpet. Face
  attributes `plank_o` (origin x, y, length) and `plank_r` (3 randoms) survive the boolean.
- Material `lvp_floor_oak_planks`:
  - The printed oak decor (SFO_WoodGrain, about 8 repeating designs like real LVP) is addressed in each
    plank's own frame, so the grain starts and stops with the geometry.
  - Per-plank tone and hue, with a darker painted bevel (detected from the bevel normal).
  - Embossed in register: the printed grain/pores drive the bump on both the base and the clear coat.
  - Urethane wear layer as a satin coat (coat 0.85, roughness 0.24). Traffic dulling, three sets of
    micro-scratches and rare rubber heel marks raise the coat roughness and lighten it slightly.
  - Knobs are `param:*` nodes: `scuffs`, `emboss`, `bevel_paint`, `coat_roughness`, `plank_contrast`,
    `light_color` / `dark_color`.

**Carpet (`arch.floor.carpet` backing + `arch.floor.carpet_pile` curves)**
- Loop pile is real yarn: about 1.76 M loops for this room (~150k/m²). Each loop is one 5-point Catmull-Rom
  curve at 1/10" gauge x 2.7 mm stitch, yarn radius 0.62 mm and pile height 3.2 mm.
- Multi-level loop heights follow the design (±30%), with a 14° pile lean along the tufting direction,
  needle wander, and splayed crowns.
- The design is a baked "concrete cloud" master: periodic spectral synthesis, with warped dark blotches,
  dark crack-veins and whitish streak flecks.
- 50 x 50 cm tiles laid from the wall corner, each one its own crop of the master. There is a small dye-lot
  shift per tile and a seam mask. Install methods: `monolithic` (default, matches the photos),
  `quarter_turn`, `ashlar` and `random`. Quarter-turn also turns the loop rows, so the sheen changes per tile.
- Colour: each loop picks one of four cool grey yarns, with the design as the probability (heather), plus
  whitish flecks. The yarn crowns are a touch lighter than the roots.
  - Material `carpet_grey_yarn`: knobs `heather`, `brightness`, `sheen`, `translucency` (a small SSS),
    `roughness`.
  - The backing material `carpet_grey_tile` uses the same baked image, so the shadowed roots match.
- The carpet's free edge is resampled with centripetal Catmull-Rom: a smooth curve like IMG_4964, not 8
  straight segments.

**Transition strip (`arch.floor.carpet_edge`)**
- A swept rubber reducer profile follows the smoothed edge: a feather edge on the LVP side, a concave ramp,
  a rounded crown 1.5 mm above the pile and a lip onto the carpet.
- Material `carpet_edge_rubber` is near-black satin rubber with a light dust/scuff layer.

## How to call it
```python
import floors; floors.install()               # before ARCH.build_room_measured() / build_room()
floors.FLOOR_DEFAULTS.update(pile_density=0.5) # optional knobs, see FLOOR_DEFAULTS in floors.py
```
`scene/build_scene.py` (included):
- It has `--floors 1` (the default; 0 = v1 floors) and reads env `SFO_FLOOR_OVERRIDES` (JSON into
  FLOOR_DEFAULTS).
- It adds two cameras, `floor_edge` and `floor_macro`.

Useful overrides:
- `{"pile":"shader"}`: no curves. The backing becomes a bump-mapped carpet with the same design (cheap).
- `{"pile_density":0.5}`: half the loops, fatter yarn.
- `{"pile_region":[x0,y0,x1,y1]}`: grow loops only near a hero close-up.
- `{"lvp":"slab"}`: the legacy slab.
- `{"install":"quarter_turn"}`, `{"tile":[0.25,1.0]}` for plank carpet tiles, and `{"plank_angle":90}` (the
  material is built with the same angle).

## Cost (4 CPU cores, bpy 5.3.1)
- Build: the whole room shell, floors included, builds in about 13 s.
- Render at 1024 px, 40 spp:
  - Room views take ~230–265 s each, against ~210 s before, so about +10–20%.
  - Floor close-ups take ~240–270 s, against ~150 s for v1.
- Curves are set to `THICK` with 2 subdivisions (the module sets `scene.cycles_curves`).
- Recommended final settings: ≥128 spp with adaptive sampling. At 40 spp the denoiser smooths the yarn
  speckle at room distance. OIDN with albedo/normal passes (Q2) helps keep it. Keep `pile="loops"` for
  every view: it is what makes the carpet read as carpet at 0.3–1 m.

## Calibration notes
I compared against IMG_4964/4965, normalised by the stone wall in the same frame.
- Carpet: the photos' carpet is cool grey and almost as bright as the cream wall. The v1 carpet came out
  brown and about 35% too dark. The yarns are now blue-grey (#67768a → #e6ecf3).
- LVP: the v1 tone was close at room distance. v2 keeps it and adds crisper grain, plank contrast and coat
  sheen.

Open:
- The photo's carpet tile size is not certain: 50 cm squares fit the visible rectangles. Plank tiles
  (25 x 100) would be a one-line override.
- The LVP figure is somewhat more "pine-like" in close-up than the photo's softer oak print.

## Files
- `floors.py`, `floor_patterns.py`: new modules (drop into lib/).
- `build_scene.py`: scene builder with `--floors` and the floor cameras.
- `tools/q5_compare.py`: makes the comparison sheets.
- `previews/`:
  - `q5_compare_4964.jpg` and `q5_compare_4965.jpg`: before | after | photo.
  - `q5_compare_floor_edge.jpg` and `q5_compare_floor_macro.jpg`: before | after.
  - The raw renders.
