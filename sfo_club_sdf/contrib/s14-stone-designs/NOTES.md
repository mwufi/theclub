# S14 stone tile designs: the repeating carved tile set

Module: `modules/stone.glsl` (taken over from S3, ids 200-202, same API, same LOD scheme, same material).

## What the wall is (from ref/full IMG_4966, 4967, 4964)
- Tiles 11.5 x 4.8 cm in straight vertical columns, horizontal joints staggered per column (S3's layout, re-checked).
- Each tile is one moulded face: one crisp crease (arc or straight), sometimes two, with a chisel scoop or a
  flat facet on one side that runs out over the tile edge. The scoop starts steep under the crease and
  flattens, so under the cove light each tile shows a dark band right under its crease that fades downwards,
  and the joint below shows a lit lip where the next tile stands proud (4966 shows this on almost every tile).
- I count 8 carved faces plus a plain one. Each is laid in 4 orientations (as cut, mirrored left/right,
  flipped, turned 180). Mirrored left/right is as common as as-cut; flips are rarer (most creases have the
  scoop below them).
- Layout: no period found by eye across 4964 (whole wall), 4967 and 4966. It reads as a random draw from
  the boxes with no face repeated directly above itself, so that is what `stone_pick` does.
- Possible product: Atlas Concorde "3D Wall Carve" is a carved-stone-look porcelain range (designs Chisel,
  Leaf, Whittle, ...). I couldn't download the product images (the CDN host is blocked here), so the faces
  are fitted to the photos, not to the catalogue.

## The design set (`design_atlas.png`: columns = designs, rows = orientations)
| # | name | crease | carved side | weight |
|---|---|---|---|---|
| 0 | LIP | sagging arc ~1/4 down from the top, full width | scoop below | 5/20 |
| 1 | SHELF | straight, slightly tilted, across the middle | facet below | 3/20 |
| 2 | LENS | big arc sweeping bottom-left to top-right | scoop lower right | 4/20 |
| 3 | WEDGE | slanted near-vertical line in the left third + vertical line at the right end | facet left + shallow facet right | 2/20 |
| 4 | CORNER | quarter arc round the top-right corner | shallow facet into the corner | 1/20 |
| 5 | NOTCH | small V hanging from the top edge | two facets inside the V | 1/20 |
| 6 | SAIL | tall arc in the right half bulging right | scoop right | 2/20 |
| 7 | DIAG | straight diagonal, bottom-left to the right edge | facet below right | 2/20 |
| 8 | PLAIN | none | none | ~5 % |

The deepest carving is now 6.8 mm (was 5.8 mm). The scoops in 4966 are visibly deeper than S3's.

## API (S3's API is unchanged; new functions are added)
```glsl
float stone_wall(vec3 q, float seed, out vec4 info)     // unchanged (q = along, up, out; info layout unchanged)
float stone_carve(vec2 qTile, ivec2 tileId, float seed)  // unchanged signature: the face laid at tileId
float stone_design(vec2 qTile, int design, int orient)   // NEW: carve depth of one face (0..8, orient bit0 mirror x, bit1 flip y)
ivec2 stone_pick(ivec2 tileId, float seed)               // NEW: (design, orient) the layout assigns to a tile
void  stone_shade(int id, vec3 q, float seed, vec3 T, vec3 B, inout Mat m)  // NEW: shading in the stone_wall frame
void  stone_shade(int id, vec3 q, float seed, inout Mat m)                  // same, T/B from m.n (vertical wall)
```
- `mat_stone` now just maps the room point into the wall frame and calls `stone_shade` (asked by S18 library).
- `#ifdef SDF_NO_ROOM` makes `map_stone` return at once, so other scenes can include the module without the
  SFO walls (S18).
- Defines: `STONE_ATLAS` (designs in a grid, no stagger, no grain: the atlas scene), `STONE_NOGRAIN`.
- The design constants are in metres for the 11.5 x 4.8 tile; `stone_design` rescales by STONE_TW/TH, so
  another tile size keeps the same faces.

## Speed
- The design parameters are select chains (`stone_sa(d)` ...), not const arrays: in SwiftShader a dynamically
  indexed const array cost ~40 % on the stone scene.
- New early-out in `stone_wall`: the neighbour-tile bound can only lower the distance when it is above the
  distance to the tile edge, so the second carve is skipped otherwise.
- Measured on the full room (IMG_4964, 300 px, 4 spp path traced): S3 106 s, S14 112 s (+6 %; the CPU is shared,
  so timings vary about 10 %). Stone-only macro scene: S3 22-24 s, S14 28 s at 8 spp. What's left is the cost of
  a per-tile design that can't be constant-folded.

## Other changes
- QA #3 (S16): joints are shallower (3.5 to 2.4 mm), the far-LOD joint line darkens 12 % instead of 45 %, the groove
  dust is lighter (12 to 4 %) and the grout is lighter (`#bcb6ac`). The wall no longer reads as a brick grid in preview.
  The rest of the missing relief at 3-6 m is lighting (S11): the carving normal is still in the shading past
  the geometry LOD.
- S19 (arch v2): the desk wall now runs x -0.1 .. 6.35, under the end-wall slats at x 6.306 (closes the 5 cm gap).
- The distance bound factor is 0.86 (was 0.88), because the steepest scoop (LIP) starts at a slope of about 0.54.

## Files
- `design_atlas.png`: hillshade from the engine's own normals (`--mode 2 --hdr`), every design x orientation.
  `design_atlas_pt.png`: the same grid path traced under a grazing strip.
- `cmp_4966_macro.png`, `cmp_4967_mid.png`: photo | render. The cameras are my look-dev cameras `s14_macro`/`s14_mid`
  framed like the photos (core/cams.json 4966/4967 are rough look-ats, and 4967 is unusable), under look-dev light.
- `preview_macro.png`, `preview_mid.png`: path traced, 450 px, 32 spp.
- `stone_test.json`, `atlas.json`: look-dev scenes; regenerate with `python3 tools/mkscene.py`.
  `tools/atlas.py normals.f32 out.png` builds the atlas.

## Known gaps
- The faces are fitted by eye from photos at an angle, not measured; crease positions are good to within about 1 cm.
- No exact catalogue match (see above), and no measured weights per design: they are judged from about 60 tiles in 4966/4967.
- At mid distance under low light (`cmp_4967_mid`) the LIP and LENS arcs read a bit as "half-moons"; the photo has more
  straight facets. If QA finds it too regular, lower LIP/LENS weights in `stone_rawDesign`.
