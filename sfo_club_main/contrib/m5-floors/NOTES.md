# M5 floors: every floor finish and transition in the main room

Module: `main_floors.py` (bpy 5.3 + **shapely**, no library edits, no external files). Materials live in the module (`M5_*`).

```bash
/opt/bvenv/bin/pip install shapely      # once per venv (the module raises a clear ImportError otherwise)
```
```python
import sys; sys.path.insert(0, "/mnt/project-files/sfo_club_main/contrib/m5-floors")
import main_floors as FL
root = FL.build_floors(collection=coll, seed=5)               # the whole room, M0 frame, finished floor z = 0
root = FL.build_floors(layout=dict(bar_x=(-19.6, -10.2), mosaic_width=1.2), bar_zone_color="4a4744")
FL.regions()        # shapely geometry of every zone (floor, hex, mosaic, porcelain_star, porcelain_bar, ...)
FL.LAYOUT, FL.DEFAULTS
```
Every builder takes `(location, rotation_z, collection, seed, **params)` and returns its root:
`build_porcelain(region, angle=, origin=)`, `build_hex_marble(region)`, `build_mosaic_strip(layout=)`,
`build_rug(location, rotation_z, ..., shape="ellipse"|"roundrect", size=(semi_a, semi_b), band=, corner=)`,
`build_rug_pile(rug_obj, shape, size, band, focus=(x, y) rug-local, radius=)` (real yarn, close-ups only),
`build_transition_strip(points, width=, closed=)`. Children keep identity transforms, so object-space materials stay at real scale.

## What it builds (whole room: about 340k faces, built in 2 s)
| part | detail | source |
|---|---|---|
| Porcelain | 600 × 1200 mm stone-look porcelain. Every tile is its own slab with a 1.2 mm eased edge and ±0.3 mm lippage. Joints are 2 mm over a grout bed 1.8 mm down. Each tile shows its own patch of the vein field (a per-tile print face), with ±3 % batch shade. Running bond at half a tile. Warm grey `#5c5955` (≈0.10 albedo) with soft pale clouds and fine veins, satin (roughness ≈0.3). | Joints measured in IMG_4975 at x = −0.08 + k·0.6, long side along +y. Albedo from the floor/marble ratio in 4975 and 4976. |
| Two lay zones | Star room: long side along +y. Bar zone (x −21..−9): long side along x. It is the same tile; `bar_zone_color` can darken it. | 4992 aisle joints run toward the window |
| Hex marble path | Regular hexagons 200 mm point to point, with pointy ends along +x and 2.5 mm grey joints. Each top is **faceted**: two long facets meet on a ridge, and steeper end facets (7.5 mm rise) give the grey triangles seen in 4975 and 4986. White marble with soft grey veins, light SSS and a bevel-shader arris. Tiles are cut cleanly against the porcelain. | Hex vertices back-projected in 4975: edge ≈0.10 m, 0.20 m point to point. The "elongated" look in the photos is foreshortening. |
| Path shape | The west edge leaves the door's west jamb heading NE, then turns north along the buffet. Measured points: (−0.29, 0), (0.92, 1.28), (3.34, 6.58), (3.88, 8.64), (4.44, 10.75). The path runs under the counter toe (x 5.6) to y 18. A 1.5 m corridor (y 0..1.5) runs east to x 7 toward the stair top. | 4975 and 4986 floor back-projection. 4976 shows porcelain between the two branches. |
| Bar mosaic | About 19.6k glazed 1" hex chips (23.5 mm across, 2 mm joints, cushion edge). Black 6-petal flowers around a white centre sit on a staggered 0.19 m lattice (≈150 flowers). The border is an outer white row of 1×2" liners plus a ½" black liner line. The strip is 1.1 m wide; it follows the bar's curved return (r 0.7 m) up to the back wall and squares off at the window end. | 4991 and 4992 |
| Rugs | Four rugs: a big ellipse under the star oval (measured from its edge in 4975), the nook oval, and two rounded rectangles in the bar zone. Each has a rolled binding, a heathered greige loop border (0.30–0.42 m) and a dark green cut-pile field carved 2.5 mm higher. Shader pile everywhere; `build_rug_pile` adds real yarn curves near a focus point (≈170k strands for r = 0.75 m). | 4975, 4976, 4989 |
| Strips | Brushed stainless low-profile strips (2.5 mm, eased edges) at the work-room door threshold and the kitchen swing doors, plus any polyline. `hex_edge_strip=True` adds one along the hex/porcelain line. The photos show plain grout there, so it is off by default. | 4975 sill |

## Parameters (`FL.DEFAULTS`)
- Porcelain: `tile_w`, `tile_l`, `tile_gap`, `tile_stagger`, `tile_bevel`, `tile_lippage`, `star_origin`, `bar_origin`, `porcelain_color`, `porcelain_vein_color`, `porcelain_vein`, `bar_zone_color`, `porcelain_grout`, `porcelain_rough`.
- Hex: `hex_R` (0.10), `hex_gap`, `hex_rise`, `hex_end_slope`, `hex_angle`, `hex_origin`, `marble_*`, `hex_edge_strip`.
- Mosaic: `chip_across`, `chip_gap`, `chip_bevel`, `chip_drop`, `flower_spacing`, `liner_w`, `liner_black_w`, `liner_len`, `chip_white`, `chip_black`, `mosaic_grout`.
- Rugs: `rug_field`, `rug_border`, `rug_binding`, `rug_h`, `rug_carve`.
- Parts: `porcelain`, `hex_marble`, `mosaic`, `rugs`, `strips`, `grout` (each True/False).
- Layout (`layout=dict(...)` or edit `FL.LAYOUT`): `floor_outline`, `bar_zone`, `columns`, `hex_west_edge`, `hex_corridor`, `hex_branch_width`, `buffet_toe_x`, `buffet_y`, `bar_front_y`, `bar_x`, `bar_return_r`, `bar_wall_y`, `mosaic_width`, `rugs`, `strips`.

## For M28 (integration)
- Floor top is z = 0. Rugs sit on it (top at 13 mm), and the mosaic, marble and porcelain are flush. Put furniture feet on z = 0 (or 0.013 on rugs).
- The mosaic follows `LAYOUT` bar numbers (front y 21.0, x −19.6..−10.2, return r 0.7 = M7's `radius_a`). If M7 is placed elsewhere, pass the same numbers via `layout=`.
- Columns are cut out of the floor at `LAYOUT["columns"]`.
- Known conflict: in 4976 (camera placed by eye) the render shows the hex branch crossing the lower right, while the photo shows porcelain and the big rug there. Either that camera sits further north-east than M0 guessed, or the branch is narrower or further east. 4975 and 4986, the solved cameras, agree with the path as built.
- Low-confidence calls to revisit with better measurements: the floor outline beyond the star room; where the hex corridor ends past x 7 (the checkout/stair top); whether the bar zone tile is really darker (4991/4992 read darker, but they are backlit by the window); the rug sizes in the bar zone and nook (placed by eye); the flower spacing (0.15–0.30 m in the photos).

## Previews (`previews/`)
- `m5_sheet.jpg`: every close-up next to its photo crop. `m5_cams_sheet.jpg`: the floor band of every matched camera. `plan_regions.png`: top view of the zones (grey porcelain, dark grey bar-zone lay, tan hex, blue mosaic, green rug outlines).
- `final_*.png`: hex_close (path leaving the door), hex_macro (facets), mosaic_end (curved return), mosaic_macro (chips and flowers), porcelain (star-room tile and big rug), rug_edge and rug_macro (real yarn pile).
- `cmp_*.jpg`: each photo next to the same camera (M0 cams) with M5 floors in a neutral grey shell. The shell, the lights and the people are not M5's. Compare the floor only. Cameras 4976, 4991 and 4992 are M0 "low/guess" positions, so the strip and rug can sit a little off there.
- To re-render, run `tools/render_m5.py <view> <out.png> [res] [spp] [param=value ...]` (views: hex_close, hex_macro, mosaic_end, mosaic_macro, porcelain, rug_edge, rug_macro, overview, 4975, 4976, 4986, 4991, 4992). The env var `M0_DIR` points at the M0 plan.

## Render cost (4 CPU cores, Cycles, denoise on)
- Building the whole floor takes 2 s.
- Close-ups at 1000 px and 64 spp take about 1–2 min each (the macros with depth of field are the slowest). Rug pile adds about 10 s.
- Matched cameras at 1000 px and 48 spp take about 1.5 min.
