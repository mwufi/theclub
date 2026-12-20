# V2 block-materials: block-scale physical materials

`block_materials.py`: one Cycles material per SPEC block id, tuned for a 1 m axis-aligned block, checked at
~0.5 m (close-ups) and ~8 m (block room). They are built on the SFO library (`materials.py` node DSL,
`SFO_WoodGrain`, `SFO_StoneTile`, `quartz_white`, `moss_preserved`, `plant_leaf`) wherever it fit.

## Use
```python
import sys; sys.path[:0] = ["/path/to/sfo_club/lib", "/path/to/contrib/v2-block-materials"]
import block_materials as BM
BM.get("oak_planks")                 # bpy material "vx_oak_planks", created once then reused
BM.get("oak_log", axis="x")          # horizontal beam variant (also "oak_log_x" / "oak_log_y")
BM.BLOCK_MATERIALS                   # id -> material name (air -> None)
BM.BLOCKS                            # id -> one-line description
BM.set_param("hearth", "soot", 0.3)  # every tweakable is a node named param:<name>
BM.true_displacement(obj, "brick")   # hero close-up: real mortar/rubble relief (adaptive subdiv)
```
The library path comes from `$SFO_LIB`, `/home/claude/lib` or `/mnt/project-files/sfo_club/lib`, in that order.

## Mapping contract (for V1 / V4)
* **World space, no UVs.** The node group `VX_BlockCoords` works out the cell as `floor(P - N_true*2 mm)`, so every face,
  including faces merged across many blocks, knows which block it belongs to. Face-plane coordinates: walls
  facing ±X → (y, z), ±Y → (x, z), floors/ceilings → (x, y). Brick courses, plank boards, ashlar courses and tile
  grids divide 1 m exactly, so **block edges always fall on a joint**.
* Per-block randoms: a hash of the cell, plus the `block_rand` attribute that V1 writes (it is added in if present).
  Neighbouring blocks get different board figure, slab veins, dye lot and tone, so an 8 m wall doesn't tile.
* Block-edge arris: a 3–12 mm fake bevel (bump) at every 1 m joint, so merged faces still read as separate blocks.
  It works alongside V1's geometry bevels. It is left off for continuous masonry (rubble, brick) and soft blocks (moss).
* Because the mapping is world-locked, the texture stays fixed if a block object is moved after it is built.
  That's fine for a static house. For a movable prop, build it in place, or apply the transform before you move it.
* `oak_log` defaults to axis Z (posts). Use axis x/y for beams. Ends show end grain, sides show hewn long grain.
* `glass` already lets shadow rays through (`param:shadow_transparent`). V1's `window_glass()` wrapper on top of it is harmless.
* `leaves` is a cut-out material for plain leaf **cubes** (it has transparent holes). For V1's real leaf cards, use **`leaf`**
  (the library leaf in world space, no cut-out).

## Block ids (SPEC + V2 additions marked *)
| id | what | built from |
|---|---|---|
| oak_planks | oiled oak, 5 boards per face (20 cm), V-groove seams, random butt joints, per-board tone | SFO_WoodGrain |
| dark_planks | smoked/dark oak, same layout, light coat | SFO_WoodGrain |
| oak_log (+ *oak_log_x, *oak_log_y) | hewn oak: long grain, adze scallops, checks, bark wane on sides; rings, rays, radial checks, saw marks on ends | SFO_WoodGrain + new end grain |
| stone_rough | random rubble limestone, domed stones in recessed lime mortar | new layout + SFO_StoneTile surface |
| stone_smooth | dressed ashlar, 3 courses/m, 0.5 m stones, 3 mm joints, pillowed arris, claw tooling | new layout + SFO_StoneTile surface |
| stone_carved | SFO carved strip tile, regridded to 12.5 × 5 cm (8 × 20 per block) | library stone_tile_sculpted (rebased) |
| brick | red clay, running bond 4 × 15 per block, 10 mm recessed mortar, flashing, pits | new |
| clay_tile | handmade terracotta 25 cm, wobbly grout, burn spots, patchy wax | new |
| quartz | polished white quartz, a different slab per block, eased arris | library quartz_white (rebased) |
| wool_white / wool_grey | chunky knit (4 × 3 cm stitches), fuzz, sheen, dye lot per block | new |
| glass | clear float glass, faint green, slight waviness, shadow-transparent | new |
| moss_block | living cushion moss | library moss_preserved (rebased, re-tinted) |
| leaves | 3 layers of leaf cut-outs with holes, translucent | library plant_leaf (rebased + cut-out) |
| packed_earth | rammed earth: wavy strata, compaction lines, pebbles; tamped floor on top faces | new |
| iron | blackened wrought iron: hammer dimples, mill scale, polished arrises, rare rust | new |
| lantern | glowing cube lantern: iron frame + cross bars, warm frosted panes (2100 K, `param:strength`) | new |
| hearth | buff firebrick, running bond, soot clouds (`param:soot`) | new |
| *plaster | warm trowelled lime plaster | new |
| *embers | ember bed: char/ash crust, glowing cracks, blackbody 850–1300 K | new |
| *window_frame | oiled dark-oak window timber (what V1's windows ask for) | library `_wood_material` |
| *window_frame_steel | blackened steel frame alternative | new |
| *leaf | single-leaf material for leaf cards/meshes | library plant_leaf (rebased) |
| *soot, *wax, *candle_flame | firebox char, candle wax (SSS), flame emission 1850 K | new |

## Previews (one rig: sun at 40° + blue-sky world, AgX)
* `previews/swatch_sheet.png`: every block as a 5 mm-bevelled cube (1800 px, 64 spp, 209 s)
* `previews/close_sheet.jpg` + `previews/close/<id>.png`: ~0.6 m views on a corner where 4 blocks meet (480 px, 32–48 spp)
* `previews/wall_8m.png`: an 8 m block room corner (plank floor, brick + rubble plinth, ashlar wall, log posts and beams,
  quartz counter, window, wool, moss, leaves, lantern). 1200 px, 48 spp, 201 s.
* `previews/v1_vignette.png`: V1's 6×6×4 vignette built by `blocks.py`, which picked these materials up automatically (960 px, 48 spp, 120 s). This is the integration check.
* Tools: `tools/swatches.py sheet|close|wall [res] [spp] [ids]`, `tools/label_sheet.py` (system python3 + PIL).

## Cost
Each material builds in under 0.4 s (oak_log has ~170 nodes, leaves ~210, most others 30–100). Render cost on 4-core CPU at
480 px / 48 spp, from the close-ups: plaster, iron, hearth, wool and earth are about 4–5 s at 16 spp. Logs, rubble,
carved stone and lantern are the heaviest, at about 2–3× that (more noise octaves, or emission). The leaves cut-out is
transparency-bound: keep `transparent_max_bounces` ≥ 16. Final settings I recommend: 1920 px, 256–512 spp adaptive
(threshold 0.01), OIDN, light tree, path guiding, indirect clamp 10, AgX. Use true displacement only on hero walls
within ~2 m of the camera.

## Known limits
* Wool reads as knit up close, but past ~3 m it is plain fuzzy fabric (that's what real knit looks like at that distance).
* stone_rough close-ups show hard dark rims where each stone dome meets the mortar. They read as shadowed joints at 2 m and more, but at 0.5 m they look graphic. The next step is a rounder stone profile, or true displacement there.
* stone_rough is a 2D Voronoi layout, so stones don't wrap around block corners. The stones on the two faces of a corner are unrelated.
* The `leaves` cut-out on a cube is a stand-in. V1's real leaf cards with `leaf` look better and should be the default in the house.
* Emissive strengths (lantern 1.5, embers 3, flame 30) are set for the swatch rig. V5 should set them against its exposure.

## Library gaps
1. **Library materials have their coordinates hard-wired.** quartz, moss, plant_leaf and stone_tile_sculpted each read
   `TexCoord.Object` or `SFO_BoxCoords` inside the material, with no Vector input. To re-seed per block or use world space,
   I had to copy the material and **re-link node links** (`_relink`). *API should offer:* every material as a node group with
   `Vector`, `Seed` and main colour inputs, or `M.get(name, coords=socket_fn, seed=…)`.
2. **No world-space, grid-aware or per-instance mapping.** `SFO_BoxCoords` is object-space only, with no cell index, no
   per-block or per-instance random, and no edge distance. *Built:* `VX_BlockCoords`. *Should offer:* a coords group with a
   space switch (object/world), a grid size and an instance random.
3. **Missing material families:** brick + mortar (and a generic running-bond / grid layout helper), terracotta tile, rammed earth,
   wrought/blackened iron (metal_black is powder coat), knit wool, firebrick + soot, lime plaster (drywall_white is paint
   only), embers/fire, candle wax/flame, a glowing lantern glass. The only emissive in the library is `led_warm_emission`.
4. **Carpet, quartz and moss are monolithic functions, not groups,** so their looks can't be reused as building blocks.
   Wool couldn't reuse the carpet fibre/sheen, so I rebuilt it.
5. **SFO_StoneTile mixes layout and surface.** To get only the (very good) limestone surface for rubble and ashlar I had to use
   20 m tiles, offset the input by 1000 m so no joint lands at the origin, and set Facet Amount 0. *Should offer:* split it into
   `SFO_Limestone` (surface) and `SFO_StoneTile` (layout + carving).
6. **Stone tile size doesn't divide 1 m** (11.5 × 4.8 cm), and `Column Offset` defaults to random, so joints don't meet the block
   grid. Regridded to 12.5 × 5 cm with Column Offset 0. The library could expose "snap to module" presets.
7. **SFO_WoodGrain:** there is no end-grain mode (I built rings, rays and checks myself). Board Length > 0 always adds a random row
   stagger, so it can't be grid-aligned (I used Board Length 0 plus my own butt joints). The default Board Hue Variation of 0.02
   turns oak boards pink at block scale, so I use 0.004–0.006.
8. **`T.voronoi` has no dimensions argument** (2D Voronoi is needed for face layouts). I set it on the returned node.
9. **True displacement is stone-specific** (`stone_tile_true_displacement`). I wrote a generic `true_displacement(obj, id)`.
   The library should have one for any material with a Displacement output.
10. **glass_clear blocks sunlight** (no shadow-ray transparency), so any daylit interior behind it goes dark or noisy. I added
    `param:shadow_transparent`. V1 also wraps it (`window_glass`), and the library should own this.
11. **`M.get(name)` returns one shared datablock with no creation-time params or variants** (e.g. a second quartz with another
    seed, or an axis variant of a wood). V2 copies and renames instead.
