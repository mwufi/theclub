# V4 voxel furniture + decor (`furniture.py`)

Ten original block-style pieces on a 1/16 m sub-grid (U = 0.0625 m). Each one is built from real boards
with 1.5 mm gaps, per-board grain and tone, end grain on cut ends, 3 mm bevels and ≤0.15° board jitter.
Pieces add pegs, wedges and blackened iron where it fits. Nothing is copied from any game: the blocky look
comes only from the grid.

```python
import sys; sys.path.insert(0, "/mnt/project-files/voxel_house/contrib/v4-voxel-furniture")
import furniture as F            # finds the library at /home/claude/lib, else sfo_club/lib (or env SFO_LIB)
F.build("block_table", location=(3, 4, 1.0), rotation_z=0.0, w=2.0, d=1.0)
F.NAMES, F.INFO, F.MOUNT         # build() goes through assets.build: cached, shared meshes
```
Conventions are the same as assets.py. The origin is the bottom-centre of the footprint, on the floor
surface (z = 1.0 for the ground storey). The front faces −Y. A piece that stands against a wall on +Y needs
`rotation_z=0`.

| name | default size w×d×h (m) | params | tris / objects |
|---|---|---|---|
| block_table | 2.0×1.0×0.75 | w, d, h, top_t, post, wood, seed | 3.4k / 1 |
| block_bench | 2.0×0.375×0.44 | w, d, h, wood | 1.5k / 1 |
| block_stool | 0.375×0.375×0.5 | w, h, wood | 1.2k / 1 |
| block_chair | 0.5×0.5×0.94 (seat 0.44) | w, d, seat_h, back_h, wood, cushion | 9.9k / 2 |
| block_bed | 1.0×2.0×1.0 (w=2.0 double) | w, l, wood, quilt_color (hex), pillows, throw | 170k / 6 |
| block_bookshelf | 1.0×0.375×2.0 | w, h, d, rows, fill, seed, top_decor, covers | 144k / ~120 (shared meshes) |
| block_chest | 0.875×0.5625×0.5625 | w, d, h, wood, lid_deg (open lid) | 9k / 5 |
| block_workbench | 2.0×0.75×0.875 | w, d, h, wood, tools | 5k / 3 |
| block_rug | 2.0×3.0×0.01 | w, l, field, border, accent (hex), fringe | 17k / 2 |
| block_planter | 0.5 cube (size=1.0 → 4 ferns) | size, plants, habit, wood | 125k / 6 |

`wood` can be "oak", "dark" or "pine", or any material name. Build times are 0.01–1.2 s. Cost is dominated
by the library ferns (about 40k tris each) and the bed cloth (subsurf).

## How it's built
- **VB builder** (subclass of `assets.MB`): every board writes face attributes `vx_rand` (board id) and
  `vx_grain` (0 = grain along box-u, 1 = along box-v, 2 = end grain). One mesh can then hold many distinct
  boards whose grain follows each board, with rings on the ends.
- **Materials** (`vx_*`, from `vm(name)`):
  - `vx_oak`, `vx_oak_dark` and `vx_pine` wrap the library's `SFO_WoodGrain` group and read those
    attributes.
  - `vx_iron`: hammered, blackened wrought iron with rust in the pits.
  - `vx_linen_white`, `vx_quilt` (quilted channels on the cloth's own UV map, called `flat`),
    `vx_wool_knit`, `vx_wool_cushion`.
  - `vx_rug`: an original stepped-diamond pattern.
  - `vx_soil`, plus `vx_book_*` cloth covers made with decor's `_mat_cover_cloth`.
- **Bed cloth** is sculpted, not simulated. `_drape()` lays a grid over the mattress, wraps it around a
  rounded edge and drops it down the sides and foot. It adds pleats that grow with the drop, gathered
  corners and soft swells on top, and keeps the flat cloth coordinates as UVs so the quilting stays
  undistorted. Pillows and cushions come from `_pillow()`: a seam-pinched stuffed shape with corner ears
  and a dent. The turned-down sheet and the knit throw are separate layers.
- **Library reuse**:
  - bookshelf: `book_stack` (count=1, stood upright with a leaning end book, plus flat stacks),
    `vase_ceramic` and `stacked_stones_decor`, and `potted_fern` on top;
  - planter: `potted_fern`, with its pot sunk into the soil;
  - planter pebbles: `prop_stone_white`;
  - padlock shackle: `metal_chrome`;
  - geometry: the `MB` mesh builder, `_circle` and `catmull`.

## Previews (`previews/`)
- `v4_pieces_sheet.jpg`: every piece on a neutral studio set, 640 px, 48 spp + OIDN, 12–33 s each.
  Each piece is also saved alone as `block_*.png`. Stats are in `stats.json`.
- `vignette_wide.png`, `vignette_table.png`: the pieces in a stand-in block room (plank floor blocks,
  limestone stand-in walls, 2×2 window, sun + sky). 960 px, 64 spp, about 2.5 min each.
- Tools: `tools/render_pieces.py [names] [--res] [--spp] [--view az,el]` (env ZOOM=0.5 for close-ups),
  `tools/vignette.py [--cam wide|table]`, `tools/sheet.py`.
- Recommended final settings: 128–256 spp, adaptive 0.01, OIDN, light tree + path guiding. For hero
  close-ups of the bed, set cloth subsurf to 2.

## Known limits
- The quilt is sculpted, so it doesn't respond to the objects on it. The throw is a simple folded slab.
- Bookshelf books fill left to right with random runs. There are no bookends, and the titles are the
  library's dark strokes.
- The workbench has no dog holes (it would need booleans).
- The stand-in walls and lighting in the vignette are mine. Swap in V1, V2 and V5 when they land.

## Library gaps
1. **No way to vary a material per part or per instance.** The library's wood is one object-space pattern,
   so neighbouring boards in one mesh share continuous grain and look like one slab. *Did:* per-face
   `vx_rand`/`vx_grain` attributes plus my own wood shader around `SFO_WoodGrain`. *API should offer:*
   `materials.wood(name, light, dark, ...)` as public (now `_wood_material` is private) with
   an optional "board id" attribute input and end-grain handling. `MB.box(..., grain=axis)` should tag it.
2. **Grain direction is per object only** (`finish(vgrain=True)` rotates the whole mesh). Vertical posts
   and horizontal rails in one mesh can't both be right. Fixed by the per-face grain attribute above.
3. **No end-grain rendering.** The cut ends of boards show side grain. Fixed in my shader (rings on the end
   faces, darker and rougher).
4. **Fixed material names, no variants.** `M.get("carpet_grey")` returns one datablock. A second colour
   means copying it and poking `param:` nodes by hand. *Should offer:* `M.variant(base, new_name, **params)`.
5. **No textiles beyond carpet and leather.** There was no linen, quilt, knit or wool, so I built
   `_cloth()` and `_rug()`. Carpet has no pattern or edges, and rugs need border, motif and fringe.
6. **No cloth or soft-goods helpers.** `assets._soft_body` (backpack) only makes upright bags. *Did:*
   `_drape()` (cloth over a box with pleats and flat-UV) and `_pillow()`. These belong in the library.
7. **Books only lie flat.** `book_stack` has no upright or leaning mode and no shelf filler, and coloured
   covers need new materials. *Did:* stood `count=1` stacks up with matrices and measured each book's
   thickness from mesh verts (the builder doesn't return its size). *Should offer:*
   `book_row(width, height_range, lean=True)`, a returned size on every asset (`root["size"]`) and
   `fill_shelf(x0, x1, depth, height)`.
8. **Ferns always come with a pot,** and trailers hang below the rim, which pokes through soil. *Did:*
   sank a `cylinder` pot into the soil with trailers=0. *Should offer:* `potted_fern(pot=None)` for planting
   into other containers.
9. **No blackened or wrought iron** (`metal_black` is powder coat) **and no soil.** I built both.
10. **`assets.build` can't register external builders cleanly.** You have to mutate `A.BUILDERS`, `MOUNT`,
    `INFO` and `NAMES` (`F.install()` does it). *Should offer:* `assets.register(name, fn, mount, info)`.
11. **Removing a built asset leaves orphans** (children). The library has no `delete(root)`, so I wrote
    `_delete_tree`.
12. **Glass blocks sun** (refractive caustics are off) unless the pane is `visible_shadow=False`.
    `glass_clear` panes should set this by default, or the library should ship a "window pane" helper.
    V5 should own this.
13. Minor: `MB.finish(uv=...)` always adds a "UVMap" layer, and `bmesh.ops.recalc_face_normals` ran on
    every finish. Custom UVs (my `flat` map) have to be selected by name in shaders.
