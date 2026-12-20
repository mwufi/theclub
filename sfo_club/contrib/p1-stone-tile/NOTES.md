# P1 — stone_tile_sculpted v2

Drop-in replacement for `lib/materials.py` (only `_group_stone`, `m_stone_tile_sculpted`, the description string
and a new helper changed; every other material is byte-identical). `build_all()` checked: 24 materials build.

Preview: `previews/stone_v1_v2_compare.png` (rows: v1 / v2 / photos IMG_4966, IMG_4967, IMG_4964; last column =
true-displacement close-up). Renders: `stone_compare_render.py <materials.py> <outprefix> [res] [macro,close,front,room] [disp]`
(Cycles CPU, 32 spp + denoise, ~45 s per 520 px view).

## What changed (node group `SFO_StoneTile`)
- **Layout**: stacked columns of 11.5 x 4.8 cm landscape strips (vertical joints run straight; each column shifted up
  by a random fraction of a tile, `Column Offset`). The v1 5-row "sheet" stagger is still there with `Layout = 1`.
- **Carving spans the whole tile**: one primary cut per tile (92 %), either
  - an arc crease (60 %, `Arc Ratio`): large radius 1.5–4x the tile's cross-extent, so the arc runs edge to edge;
    concave or convex crease; carved side is a smooth scoop that runs out to the tile edge, or
  - a straight steep diagonal crease: the carved side is a single flat plane (crisp facet).
  35 % of tiles (`Second Cut`) get a second cut from the opposite side (wedge/bow-tie looks as in IMG_4966).
  Depth is limited by a max facet slope (~7–14°), so short runs stay shallow and planes read cleanly.
  Removed v1's small chisel step at each crease and the small half-moon scoops.
- **Stone**: greyer base `#d8d4cc` (was `#e8e2d6`), grey cloudy mottling broken up by sand grain (`Mottle`, `Grey Color`),
  limestone pores (pits in colour and height, `Pores`), elongated fossil/calcite specks (`Fossils`), fine dark grains,
  per-tile tone. Sandy micro relief stronger (`Roughness Depth` 0.6 → 1.4 mm in v2 default). Joint recess shallower and greyer.
- New output **`Carved`** (0 face → 1 deepest), handy for AO/dirt masks.

## API
- Unchanged: `get("stone_tile_sculpted")`, group name, all v1 inputs (same names, order kept; new inputs appended):
  `Layout` 0, `Column Offset` 0.5, `Arc Ratio` 0.6, `Second Cut` 0.35, `Mottle` 1, `Pores` 1, `Fossils` 1, `Grey Color`.
  Changed defaults: `Facet Amount` 0.95→0.92, `Roughness Depth` 0.0018→0.0014, `Color` → `#d8d4cc`.
- New helper `stone_tile_true_displacement(obj, mat_name="stone_tile_sculpted", edge_length=0.002, pixel_size=None,
  make_copy=True, depth_scale=0.7)`: adds an adaptive Simple Subdivision modifier and assigns a copy
  `stone_tile_sculpted_disp` with displacement method BOTH (true relief + bump). For hero close-ups only (~15 % slower
  at 520 px with `pixel_size=1`); keep the bump material for room shots.

## Known gaps
- Room-scale test wall (flat light test rig) still picks up warm floor bounce; judge final look in the room scene.
- The real tiles repeat a small set of carved designs; v2 is fully random per tile (no repeat), which is fine at room scale.
