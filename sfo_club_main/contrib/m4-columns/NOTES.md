# M4 columns: the ribbed-tile columns, plaster columns/pilasters, base trims and corner guards

Module: `main_columns.py` (bpy 5.3, no library edits, no external files). The materials live in the module (`M4_*`).

```python
import sys; sys.path.insert(0, "/mnt/project-files/sfo_club_main/contrib/m4-columns")
import main_columns as MC
MC.build_tile_column(location=(-8.2, 13.7, 0), rotation_z=0, collection=coll, seed=1)        # dark ribbed tile, 0.8 m sq
MC.build_plaster_column(location=(x, y, 0), seed=2, size_x=0.7, size_y=0.9)                    # white pier
MC.build_plaster_column(location=(x, y, 0), rotation_z=a, kind="pilaster", chamfer=0.10)       # against a wall
MC.build_base_trim(points=[(x0, y0), (x1, y1), ...], side="right")                             # black wall base, swept
MC.build_corner_guard(location=(x, y, 0), rotation_z=a, kind="clear" | "stainless")
MC.place_in_room(collection=coll, seed=1)   # all 8 columns at their M0 plan positions (ROOM_COLUMNS)
```
Every root is an Empty on the floor, and the column is centred on it. A pilaster's root sits at the centre of the wall
face, and its body projects toward local -Y. Parts are children with identity transforms, so the object-space
materials stay at real scale.

## What I read from the photos
I worked from full-resolution crops of IMG_4990 and 4991 (`compare_4991_macro.jpg` shows the crop).
- **Each tile carries two convex ribs.** The brief says "4 × 30 cm"; what the photo shows is ~7.5 × 30 cm tiles,
  each with two ~3.7 cm barrel ribs. That is why a brighter joint line appears every second flute. My brightness
  profile across the face gives a joint pitch of ~33 px against ~16.5 px for the flutes, about 9.5–10 tiles per
  0.8 m face.
- **The bond is stacked**, with about 9½ courses from the floor to the coffer beams at 2.9 m.
- **The glaze is a near-black navy gloss.** Its highlights are blue-grey under daylight (4991) and warm-grey under
  the coffers (4990).
- **The corners show only a thin dark line**, so I modelled a slim square-edge metal trim rather than mitred tiles.
- **The white piers have a fine sand-textured plaster and a black base about 10 cm tall** (the pier at the bar's
  kitchen end in 4991). The buffet columns in 4979 show a narrow lit face down their full height, which I read as a
  large chamfer: `chamfer=0.10` on the buffet pilasters. The column could also be tapered (low confidence).

## Tile column (`TILE_DEFAULTS`)
| part | detail |
|---|---|
| `_tiles` | One mesh, and every tile in it is real geometry. Each tile has a sawn/rolled edge ring, a 2 mm side wall, a 2.2 mm rolled shoulder on each long side (the bright joint line), and two barrel ribs 5.5 mm proud that meet in a sharp valley and roll down over 10 mm at the tile ends. Cut tiles at the corners are re-centred so no cut is under 35 % of a tile, and they show a sawn edge. Each tile gets its own jitter: depth ±0.35 mm, a nod of ±0.22°, a turn of ±0.15° and a bow of ±0.3 mm. That gives the course-by-course shimmer in the photos. The tiles carry mesh attributes `m4_tone`, `m4_rand` and `m4_crown`. |
| glaze | A blue-black gloss with a kiln tone that varies from tile to tile. The glaze breaks lighter on the rib crowns and is darker where it pools in the valleys. On top of that: a faint cloud in the glaze, a coat layer, orange-peel ripple (wavy reflections) and rare pinholes. Roughness runs from 0.045 to 0.13. |
| `_grout` | A dark charcoal cement bed 1 mm below the tile edges, with mottling. |
| `_trims`, `_sealant` | A square-edge dark-bronze trim on all 4 vertical corners, a bottom edge angle and the top sealant joint. |

Parameters: `size_x/size_y` 0.8, `height` 2.9, `tile_w` 0.075, `tile_h` 0.30, `ribs` 2, `gap` 2.5 mm,
`rib_bulge`, `edge_h`, `body`, `end_roll`, `jitter`, `min_cut`, `corner_trim`, `base_gap`/`top_gap`,
`glaze_color`/`glaze_alt`/`crown_color`/`grout_color`/`trim_color`, `rib_res` (12; drop it to 6 for distant columns).

## Plaster column / pilaster (`PLASTER_DEFAULTS`)
- **Body:** a warm-white (#d9d3c8) plaster box with eased 4 mm corners, or an optional 45° chamfer.
- **Plaster finish:** a fine sand stipple plus soft trowel clouding. The `sheen` parameter (0.35) sets how lightly
  burnished it looks.
- **Wear, set by `wear`:** streaky scuffs at hip height near the corners and at toe height, and grime at the base.
- **Base:** black, 100 mm tall and 6 mm proud.
- **Corner guards** (`guards`): "clear" (the default), "stainless" or None. Clear guards use a thin polycarbonate
  shader, so they read as a faint glint, not a dark refraction. Stainless guards get screws.
- **Pilaster:** `kind="pilaster"` puts the back face against a wall at local +Y, and the guards and base go on the
  free sides only.

## Placement (`ROOM_COLUMNS`)
- **Tile columns:** the two at the east edge are M0's (-8.2, 13.7) and (-9.0, 19.5). The two near the window are at
  x = -18.5; their y is my guess (same rows as the east pair).
- **Plaster pier:** (-8.75, 21.55), 0.7 × 0.9, right of the kitchen doors. My guess from 4991.
- **Buffet pilasters:** three on the shimmer wall at x 7.25, y 10.8 / 14.4 / 17.6, facing -X, with a 0.10 chamfer.
  A rough guess from 4979.

All positions are low confidence. M28 owns the final placement.

## Previews (`previews/`)
- **Comparison:** `m4_compare_sheet.jpg` puts each photo crop next to its render; each pair is also saved on its own
  as `compare_*.jpg`.
- **Renders:**
  - `r_hero.png`: the corner at 1.9 m.
  - `r_macro.png`: the ribs at 0.5 m, f/4.
  - `r_context.png`: under a coffer proxy with a bookcase proxy, like 4990.
  - `r_side.png`
  - `r_plaster.png`: the pier with the bar soffit and die proxies.
  - `r_plasterclose.png`: the base, guard and scuffs.
  - `r_pilaster.png`: a buffet pilaster with base trims.
- **Proxies:** the coffers, the bookcase, the chairs and the buffet are crude proxies that only give the gloss glaze
  something to reflect. M3, M12 and the others own those pieces.
- **To re-render:** `tools/render_m4.py <view> <out.png> [res] [spp] [param=value ...]`. Views: hero, macro, context,
  side, plaster, plasterclose, pilaster. `_wb`, `_exp`, `_lid`, `_room` and `_win` tweak the light.

## Cost
- **Build time:** one tile column takes 0.4 s; the whole room (4 tile columns, 1 pier, 3 pilasters) takes 1.9 s.
- **Faces:** 189k per tile column at `rib_res=12` (the default) and ~756k for the whole room. Use `rib_res=6` for
  columns that stay far away.
- **Render time:** 4 CPU cores, Cycles, 750 × 1000 px (portrait) or 1000 × 750 (macro), 64 spp with denoise:

| view | time |
|---|---|
| hero | 62 s |
| macro | 76 s |
| context | 48 s |
| side | 54 s |
| plaster views | 36–48 s |

## Open questions
- **Tile size:** this is an estimate from perspective. The 7.5 × 30 cm tile is consistent with the face count and the
  course count, but the true course height could be up to 33 cm.
- **Column feet:** the base is hidden in every photo, so I used a plain sealant joint with a thin edge angle.
- **Buffet column shape:** the chamfer is a reading; a taper would also fit 4979.
