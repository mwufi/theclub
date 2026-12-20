# SFO Club material library (`lib/materials.py`)

```python
import sys; sys.path.insert(0, "/home/claude/sfo_club/lib")
import materials as M
M.get("stone_tile_sculpted")   # create once / reuse existing datablock by name
M.build_all(); M.NAMES
```
Library file: `blend/sfo_materials.blend` (24 asset-marked materials + 3 asset-marked node groups, thumbnails
from `previews/mat_*.png`). Contact sheet: `previews/materials_sheet.png`; stone look-dev vs photos:
`previews/stone_tile_compare.png`.

## Mapping conventions (no UVs needed)
* All textures use **object-space** coordinates in meters → apply object scale (real-world scale).
* Planar materials go through node group **`SFO_BoxCoords`**: dominant object-space normal picks the projection
  (wall facing ±X → (y, z); wall facing ±Y → (x, z); floor/ceiling → (x, y)). "u" = horizontal along a wall, "v" = up.
* Wood grain runs along **u** (horizontal) for teak/walnut/cabinet/LVP and along **v** (vertical) for `wood_slat_oak`.
  For a diagonal lattice member, build it with its long axis along local X/Y (or accept cross-grain; the veneers are low-contrast).
* `print_tree_ring` uses **Generated** coords (0..1 over the bounding box) on whichever plane the object lies in (XY, XZ or YZ);
  set `param:use_uv = 1` to use the mesh UV map instead.
* Tweakables: Value/RGB nodes named **`param:<name>`** inside each material, or the inputs of the group node
  (stone tile, wood grain). Change with e.g. `mat.node_tree.nodes["param:seed"].outputs[0].default_value = 3`.

## Shared node groups
| group | inputs | outputs |
|---|---|---|
| `SFO_BoxCoords` | – | UVW, Is Floor |
| `SFO_StoneTile` | Vector, Tile Width (0.115), Tile Height (0.048), Joint Width (0.0018), Rows Per Sheet (5), Facet Depth (0.008 m), Facet Amount (0.95), Roughness Depth (0.0018), Seed, Color (#e8e2d6), Color Variation (0.07) | Color, Height (m, 0 = tile face, negative = carved), Roughness, Joint |
| `SFO_WoodGrain` | Vector (grain along X, meters), Light Color, Dark Color, Ring Density (rings/m), Ring Contrast, Figure Contrast, Pore Strength, Waviness, Seed | Color, Height (pores, ~0..-1), Figure |

## Materials
| name | what it is | tweakable params |
|---|---|---|
| stone_tile_sculpted | Cream carved-limestone 3D strip tile. Stacked strips, every 5-row "sheet" shifted sideways; each tile gets a straight chisel facet (with a small step at the crease), often a concave arc scoop, sometimes a second facet; sandy pitted surface, grey clouding + dark speckles, darker grey joints. Height → **Displacement** output; material is `displacement_method='BUMP'` (fast). For true relief on close-ups set material Displacement → *Displacement and Bump* and give the wall adaptive/≥3 mm subdivision. **Tile size measured from photos** (outlet plate / "Stay Connected" card scale in IMG_4970): ~11–12 cm wide × ~4–5 cm tall landscape strips, ~2.5:1 — *not* the 10×20 cm vertical in SPEC; change via group inputs if needed. | group node "Stone Tile (params)": all `SFO_StoneTile` inputs; `param:displacement_scale` (Displacement node Scale) |
| wood_slat_oak | Honey oak slat, vertical grain, strong per-slat and per-segment (2.4 m finger-joint lengths) tone variation, occasional dark mineral streaks. With **geometry slats** leave `stripe_mask=0`; for a flat panel set `stripe_mask=1` → black felt gaps. | `param:slat_period` 0.06, `slat_width` 0.04, `stripe_mask` 0/1, `seed`, `light_color`, `dark_color` |
| wood_lattice_teak | Orange-brown satin teak veneer, light coat. | `light_color`, `dark_color`, `roughness`, `seed` |
| wood_desk_walnut | Medium-brown fine straight-grain desk veneer, satin coat. | same as above |
| wood_cabinet_oak | Warm honey oak/cherry cabinet veneer. | same as above |
| lvp_floor_oak | Vinyl plank: 0.18 × 1.22 m planks, random row stagger, 8 repeating printed designs, per-plank tone, occasional knots, micro-bevel grooves, embossed texture, low sheen. Planks run along floor X (object). | `plank_width`, `plank_length`, `roughness`, `seed`, `light_color`, `dark_color` |
| carpet_grey | Loop-pile carpet tile: cloudy light/dark grey mottling (stretched 1:1.8), per-loop yarn variation, loop bump, sheen. | `light_color`, `dark_color`, `cloud_scale`, `seed` |
| carpet_edge_black | Black rubber transition strip, slightly rough. | – |
| quartz_white | Polished white quartz, thin grey veins + soft haze + speckle, light coat & SSS. | `base_color`, `vein_scale`, `vein_strength`, `seed` |
| acoustic_ceiling | White acoustic tile, fine speckle/fissure bump, 2×2 ft (0.6096 m) seams. | `tile_size`, `base_color` |
| drywall_white | Matte white paint, faint orange-peel. | `base_color` |
| metal_black | Black powder coat (dielectric + thin coat), micro orange-peel. | `base_color` |
| metal_chrome | Polished chrome / bright aluminium. | – |
| leather_black | Black leather/vinyl with cell grain bump & sheen. | – |
| glass_clear | Clear float glass, IOR 1.52, faint green tint. | – |
| glass_frosted | Acid-etched frosted glass (rough transmission). | `frost_roughness` |
| moss_preserved | Reindeer moss: packed puffy clumps (~2.5 cm) with sub-balls and frizzy tips, near-black crevices, green sheen; strong bump. | `clump_scale`, `depth_m` (bump height 0.02 m), `dark_color`, `tip_color`, `seed` |
| print_tree_ring | Black/navy ink tree-ring stamp on off-white paper: irregular outline, warped rings, pale washed zones, dry-brush speckle, wedge radial cracks, bark band with breaks, pith. Ring diameter ~0.66 of the square. | `ring_radius`, `ring_count`, `crack_amount`, `ink_color`, `paper_color`, `seed`, `use_uv` |
| ceramic_white | Matte white ceramic glaze. | `base_color` |
| plastic_white | White plastic (outlet plates, detectors). | `base_color` |
| plastic_black | Black plastic. | `base_color` |
| fabric_black | Black nylon with fine weave bump + sheen. | – |
| plant_leaf | Fern green: Principled mixed 30 % with Translucent. | `base_color` |
| led_warm_emission | Blackbody emission. | `temperature_K` 2700, `strength` 25 |

## Tools
* `tools/render_material_previews.py [names] [--res N] [--samples N]` → `previews/mat_<name>.png` + `render_times.json`
* `tools/contact_sheet.py` (system python3 + PIL) → `previews/materials_sheet.png`
* `tools/stone_test.py [material] [res] [macro,close,room]` → stone look-dev renders on a 6.4 × 2.6 m wall with cove light
* `tools/save_material_library.py` → rebuilds `blend/sfo_materials.blend`
