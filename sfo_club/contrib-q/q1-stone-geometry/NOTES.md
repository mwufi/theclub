# Q1: carved limestone tile as real geometry

New module `stone_wall.py` (drop into `lib/`). Every tile is a real carved mesh: no bump or displacement on a flat wall.
Comparison sheet: `q1_before_after_vs_ref.jpg` shows photo | before (bump + true displacement) | after, for views
4964, 4965, 4966, 4967 and a new 0.5 m close-up cam. `previews/rig_closeup_vs_IMG_4966.jpg` is the close-up test
rig next to the photo. `previews/variant_heightfields_hillshade.png` shows 12 of the variants as heightfields.

## API
```python
import stone_wall as SW
r = SW.build_stone_wall(p0, p1, height, z0=0, base_height=0.10, tile_w=0.115, tile_h=0.048,
                        joint=0.0025, course_joint=0.0008, thickness=0.016, grout_depth=0.012,
                        n_variants=32, variant_seed=1, seed=0, column_offset=1.0, offset_steps=8,
                        tilt_deg=0.18, lippage=0.0003, flips=True, res=0.0007,
                        clip_top=True, clip_bottom=None, clip_ends=True, cut_pool=6, name=..., collection=...)
# -> dict(body, tiles, n_tiles, n_meshes, collection)
SW.build_room_stone_walls(ROOM_MEASURED)   # swaps arch.wall_back / arch.wall_left from build_room_measured()
SW.replace_tiled_walls(names)              # generic: swap any architecture.tiled_wall objects (reads their extent)
```
It uses the same conventions as `architecture.tiled_wall`: the finished tile face lies on p0->p1, the room is on
the LEFT, the body is behind, and the black base stays 12 mm proud. The body keeps the wall's old name; the tiles
are `<name>.tiles`.

## How it's built
- **Layout** (checked against full-res IMG_4964 and the existing camera-matched render): 11.5 x 4.8 cm strips in
  stacked columns. Vertical joints are 2.5 mm, open and continuous. Horizontal joints are 0.8 mm, near-butt (in the
  photo the vertical joints dominate and the courses read only through the carving). Each column is shifted by a
  random 1/8 step of a course.
- **Variants**: 32 carved heightfield meshes, about 13k verts each at a 0.7 mm grid. The grid is refined at the
  edges so the eased arrises are real geometry. Each tile is also used turned 180° and mirrored, which gives
  128 looks. Per tile: lippage ±0.3 mm, tilt ±0.18°, spin ±0.12°.
- **Carving** (from IMG_4966/4967): one crease per tile (93 % of tiles). 50 % of creases run along the strip
  (the wavy horizontal creases of 4964), 22 % are steep diagonals and the rest are corner cuts. Creases are
  arcs (60 %) or straight lines. The carved side is a facet or scoop that starts flush at the crease (a crisp
  fold) and goes down to at most 6.5 mm at the far side (5–11° slope). 55 % of creases get a 0.8–2.2 mm chisel
  lip, 35 % of tiles get a second cut from the other side, and a few get a V-fold.
- **Edges**: 0.6–1.1 mm eased arrises with irregular nicks, plus about 2 conchoidal chips per tile on factory
  edges. Cut tiles at the wall ends and top are real cut pieces: a sawn crisp edge with no chips, cached per cut
  size. The bottom isn't cut when the base hides it.
- **Instancing**: Geometry Nodes `Instance on Points` reads the point attributes `variant`, `rot` and `scl` and
  picks from a Collection Info with separate children (sorted by name). The tile library isn't linked to the scene.
- **Grout**: the wall body's face, 12 mm behind the tile face and below the deepest carving, with the
  `grout_sanded` material.
- **Material `stone_limestone_carved`**:
  - Grey cloudy mottling broken up by sand.
  - Sandy grain and pores as bump (the geometry carries all the carving).
  - Elongated fossil/calcite specks and dark grains.
  - Per-tile tone, plus a per-instance texture offset (Object Info Random) so repeats don't share texture.
  - Subsurface 0.12 at a 2.5 mm scale.
  - Faint dust in the carved hollows (the `carve` attribute × local AO, 12 mm).
  - Lighter fresh stone in chips (the `chip` attribute).

## Cost (4-core CPU, bpy 5.3.1)
- Build: about 3 s for both room walls (6,820 tiles from 32 carved variants plus about 80 cut pieces, 0.8 M verts in the library).
- Render time at 800 px, 40 spp, is **faster** than before, because adaptive true displacement goes away:

  | View | Before (displacement) | After (geometry) |
  |---|---|---|
  | 4964 | 125 s | 108 s |
  | 4966 | 167 s | 122 s |
  | 4967 | 165 s | 126 s |
  | 4965 | 139 s | 113 s |

- Recommended final settings: the default `res=0.0007` is fine down to about 0.3 m. For hero macro shots use
  `res=0.0005` and `n_variants=48` (about 2x memory). Keep path guiding on: the deep 2.5 mm joints and the hollows
  benefit from it.

## Known gaps / notes for merge
- The `build_scene.py` patch is in `build_scene_patch.md`. Apply it by hand: the shared file changed (inkprint)
  while I worked. `--stone-geo 0` gives the old displacement path back.
- The carving now reads clearly at 6 m and at 0.5 m. Next to IMG_4966 the real scoops are a little bolder and
  the grit is more contrasty. Raise the `slope` range in `variant_params` to go bolder.
- Not mine, but seen while testing:
  - The cam_4967 look-at doesn't match the photo framing.
  - The whole scene's white balance is pinker than the photos (Q2).
