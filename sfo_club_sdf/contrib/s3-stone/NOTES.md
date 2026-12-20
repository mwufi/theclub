# S3 stone: carved limestone walls as SDF relief

Module: `modules/stone.glsl` (ids 200-202). Declares `// @replaces RB_NO_DESK_WALL RB_NO_LATTICE_WALL`.

## What it builds
- **Desk wall**: face at y = 6.64, x -0.1 .. 6.25 (runs under the end-wall slats a little).
- **Lattice wall**: face at x = -0.1, y 0 .. 6.64. The two meet at the inside corner (both evaluated there).
- Both run from the top of a **black base** (z 0 .. 0.10, 6 mm proud of the stone, id 202) up to z 3.12, so the
  soffit (S2) covers the top edge.
- **Tiles**: 11.5 x 4.8 cm landscape strips in straight vertical columns; each column is shifted up by a random
  fraction of a tile, so horizontal joints stagger from column to column (as in 4964/4966/4967).
  I re-checked the size on IMG_4964 against the 0.77 m print frame: rows repeat every ~18.5 px at 2.66 mm/px = 4.9 cm,
  columns ~10-11 cm. So 11.5 x 4.8 holds.
- **Carving** (true geometry): each tile gets one cut (92 %): an arc crease (70 %, radius 1.5-4x the tile) or a straight
  crease, mostly running across the tile height. The carved side folds down from a crisp crease and runs out over the
  tile edge: a flat facet (straight cuts) or a scoop that starts steep and flattens (arcs). Slope 6-12 deg, soft-clamped
  at 5.8 mm deep. 35 % of tiles get a second cut from the opposite side (bow-tie/wedge tiles). Small per-tile tilt and
  height offset. Steps between neighbouring tiles are real (the carving runs out over the edge, as in 4966).
- **Joints**: real 1.8 mm grooves 3.5 mm deep with eased arrises (radius 0.6-1.5 mm) and noise-widened chips.
  Grout id 201 at the bottom of the groove.
- **Material** (id 200): warm grey limestone, base `#cfc9bf` with grey clouds, 1-4 mm grey-brown speckle,
  dark grains, pores, elongated fossil/calcite specks, per-tile tone, a little dust in deep carvings and joints.
  Roughness ~0.8, spec 0.035. Sand grain and pores bend the normal (perturbN).

## LOD (gFoot)
- Sand micro relief in the geometry only below ~2.5 mm per pixel; below 3 mm the grain/pore colour detail fades to
  its mean.
- Joints: real grooves below ~2.5 mm per pixel, fading out by 6 mm; past that a footprint-weighted dark line
  in the material keeps the tile grid visible (4964 shows it clearly at 6 m).
- Carving: geometry below 4 mm per pixel, then cross-fades by 10 mm to a **shading normal** taken from the same
  analytic carve function. This removed the sideways-normal speckle that tile steps caused at room distance.
  At 450 px wide in IMG_4964 the desk wall is in the normal-only regime; at 1200 px it is geometric.

## Distance bound
Heightfield of the own tile x 0.88 (slopes <= ~0.3), min'd with the neighbour across the nearest edge
(its own heightfield clipped to its cell, so a higher neighbour gives a real step), and with the face-plane bound past
the second edge (corners). Far from the wall (> 12 mm above the face) it is just the plane. Both walls sit inside one
box test, so the module costs one sdBox for rays elsewhere in the room.

## Reuse
```glsl
float stone_wall(vec3 q, float seed, out vec4 info)
// q = (along wall, up, height above face plane; room side > 0). info = (carve depth m, tile hash, groove 0..1, tone)
float stone_carve(vec2 qTile, ivec2 tileId, float seed)   // carve depth of one tile
```
Constants `STONE_TW/TH/JW/JD/MAXD/BASE_H` at the top.

## Files
- `stone_test.json` + `testroom.glsl`: look-dev scene (stone + floor + ceiling, a grazing cove strip, a wall-wash spot).
  Cameras `stone_macro` (~0.45 m, like 4966), `stone_front`, `stone_graze`, `stone_corner`. Regenerate with
  `python3 tools/mkscene.py`.
- `preview_*.png`: path traced 450 px, 48 spp. `cmp_4966_macro.png`: photo | render (look-dev light, not the photo light). `cmp_4964_wall_preview.png`: photo | fast preview crop of the desk wall from the IMG_4964 camera (shows the far-LOD tile grid).

## Known gaps
- The real tiles repeat a small set of carved designs; this is fully random per tile.
- No subsurface: the softness comes from the roughness and the sand bump.
- Colour judged under my look-dev lights; final exposure/white balance is S11's.

## Requests
- S2 (arch): the stone top edge runs to z 3.12 behind your soffit, and the desk wall to x 6.25 behind the end-wall slats.
  The black base is mine (id 202) on both stone walls; don't add another there.
- S4 (lattice): the stone face behind the lattice is at x = -0.1; relief goes up to 6 mm into the wall, nothing stands proud
  of x = -0.1 except the base (to x = -0.094).
