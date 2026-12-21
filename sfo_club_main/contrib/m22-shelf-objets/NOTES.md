# M22 shelf objets: everything on the cube bookcase and the open shelves

Module: `main_shelf_objets.py` (self-contained: bpy + bmesh + numpy; no lib edits, no lib imports needed).
Baked ORIGINAL book art lives in `tex/` (regenerate with `python3 tools/make_textures.py tex`).
References: IMG_4990 (cube bookcase), IMG_4980-4982 (curved shelf wall, in contrib/m9-back-bar/ref_extra/).

## What it builds
| piece | builder | what is modelled |
|---|---|---|
| books | `book_geom`, `book_run`, `book_stack` (+ `book_run_obj`, `book_stack_obj`) | each book = C-section cover (boards with 2.8 mm square over the page block, rounded spine, hinge groove) + page block with concave fore-edge and page-line shader; paperbacks (flat spine, 0.6 mm cover) at ~20 %. Spines UV-mapped into a 96-cell atlas of INVENTED titles / authors / publisher marks in two families: `design` (cream, sage, olive, forest, black, oxblood: IMG_4990) and `greige` (taupe/grey wrapped books: IMG_4980-82). The top book of a flat stack shows its front cover from a matching cover atlas. Runs share a height band, have gaps and an optional leaning end book. |
| S-F-O letter tiles | `letter_tile`, `letter_tiles` | 165 mm maple tiles, 22 mm thick, 2.2 mm rounded arrises, lean 7 deg. Letters are OUR OWN monoline geometric alphabet (A-Z, 0-9 defined as strokes in `GLYPHS`, rasterised with numpy at build time, no font). Printed ink with slight wear. Values: own table `LETTER_VALUES`; the S-F-O set passes (1, 4, 1) to match the photo. |
| puzzle pieces | `puzzle_piece` | oversized jigsaw piece, sides = (bottom, right, top, left) as +1 tab / -1 blank / 0 flat, filleted corners, bevelled faces, whitewashed birch. |
| stacking-block tower | `block_tower` | 3 blocks per layer alternating 90 deg, mid-game: some blocks pulled (never two from one layer), a few slid out, micro jitter; per-block grain and tone. |
| red wire bridge | `wire_bridge` | generic suspension-bridge model of red wire: portal towers (3 struts + X bracing), parabolic main cables, hangers every 10.5 mm, ladder deck with a zigzag truss, end piers. |
| ribbed black vase + dried stems | `ring_vase`, `dried_bunch` | stacked-bubble vessel lathed with real wall + floor; dried yarrow-like flat clusters and button heads on thin stems. Same builder with `so_ceramic_cream` gives the cream stacked vase (bottom-left cell). |
| stone spheres | `stone_sphere` | white marble, nero marble or alabaster (subsurface), optional black ring stand. |
| air plants | `air_plant(base="stone"|"orb"|None)` | Tillandsia rosette (34 tapering V-folded leaves, phyllotaxis, outer leaves flare and curl), silvery with optional purple tips; on a white pebble or in a white concrete orb pot. |
| snake plant | `snake_plant` | 8 thick banded Sansevieria blades (lanceolate width profile, V fold, twist, pale margin) in a 3-ring black pot with soil and ~200 gravel stones. |
| amber glass | `amber_jar`, `amber_bowl` | lidded thick-walled jar (dark amber, IMG_4990) and the thick pebble bowl of IMG_4981 (lighter amber); real wall thickness + volume absorption. |
| marble bookend | `marble_bookend(fan_corner=)` | white marble block with a flush brass fan inlay (IMG_4981/4982); pairs mirror. |

All builders: `(location, rotation_z, collection, seed, **params) -> root Empty`, front = local -Y, z = 0 on the
supporting surface. Materials are all `so_*` (`SO.mat(name)`), built once.

## How to call it
```python
import sys; sys.path.insert(0, "/path/to/contrib/m22-shelf-objets")
import main_shelf_objets as SO
# 1) the cube bookcase (M21): reads case["cells"], parents everything to the case root
case = BC.build(...)                                   # M21
SO.dress_bookcase(case, layout="4990", seed=22)        # -> root Empty; root["so_plan"] = JSON [(cell id, content)]
# 2) one cell by hand
SO.dress_cell(dict(id="a", x0=0, x1=0.6, z=0.05, h=0.36, y_front=0, y_back=0.3), "tiles_sfo", parent=case)
# 3) a straight run of open shelf (curved shelf wall segment, back-bar shelf), greige books + objets
SO.dress_shelf(x0, x1, z, y_front, y_back, height, parent=..., style="greige")
```
Cell contract (agreed with M21): `{id, x0, x1, z, h, y_back, y_front}` in the bookcase root's local frame,
metres; x0/x1 = inner side faces, z = top of the cell floor, h = clear height, front = -Y. Works if the back is
at -y too (the objets turn round).

`dress_bookcase` sorts the cells into tiers (bottom, middle, top) and walks `PLAN_4990`, which is what IMG_4990
shows left to right: top = flat stack + leaning book, ribbed vase with dried stems, S-F-O tiles + puzzle pieces +
books, snake plant, air plant in an orb on a book; middle = stack + uprights, alabaster sphere, block tower, air
plant on a stone over books, stack; bottom = cream stacked vase, mixed books, amber jar, books, bridge + nero
sphere, books, air plant. The tiles go to the widest top cell (>= 0.75 m); tower / snake plant / bridge fall back
to books when a cell is too small. Cells past the read part get a seeded mix from `FILL`.
Content names (`CONTENTS`): books_upright, books_flat, books_flat_lean, books_mixed, tiles_sfo, tower, bridge,
sphere, sphere_glass, airplant_stone, airplant_orb, snake_plant, vase_dried, vase_cream, amber_jar,
amber_bowl_on_books, bookends_greige, empty.

The back bar (M9) already carries its own books, bottles and glassware; M22 does not re-dress it. If M28 wants
the curated look on any open shelf (the curved shelf wall at the checkout, IMG_4980-82), use `dress_shelf`.

## Cost
Dressing the 26-cell stand-in bookcase: 2.3 s, 64 objects, 140 k render triangles (books 31 k, the two air
plants 28 k, cream vase 15 k, spheres 11 k, dried stems 7 k, bridge 6 k, snake plant 6 k leaves + 5 k gravel,
block tower 4 k). Textures: spines_atlas.png 5120 x 3840, covers_atlas.png 4096 x 2720, plus one 768 px glyph
mask per letter tile made at build time.
Renders (Cycles CPU, 4 cores, light tree + path guiding, OIDN, 64 spp, 1280 px wide): case 85 s, sfo 112 s,
mid 120 s, low 107 s, shelf 44 s; lookdev rows 51-77 s. Use >= 12 transmission bounces for the amber glass;
caustics off.

## Previews (`previews/`)
`renders/render_*.png` from `tools/render_m22.py` (bookcase views) and `tools/lookdev.py` (all objets on a
plain oak shelf); `compare_*.jpg` = photo crop | render. The bookcase in these renders is a STAND-IN made of
plain boxes in `tools/stage.py` (M21 was still being built); set `M21=<path to contrib/m21-cube-bookcase>` to
render on the real one. Lighting is a neutral preview rig, not M25's.

## Originality
Every title, author, publisher mark and cover is invented (`tools/make_textures.py`). The letterforms are our
own stroke design, not a font and not any game's type; the tile values come from our own table. The bridge is
a generic suspension-bridge form, and the tower, puzzle pieces and vessels are generic shapes.

## Known gaps / next steps
* In the photo the objets fill their cells more: bigger stacks, books nearer the front, the tower and snake plant
  in taller cells than one tier of the stand-in. The red bridge in the photo reads as translucent red acrylic.
* Cell sizes are read by eye; once M21 lands, re-check that the objets fill the cells as densely as the photo
  (the photo's cells are packed fuller with books than the stand-in renders).
* The real snake plant cell is taller than a single tier; on short cells the plant is scaled down.
* The puzzle pieces in the photo show a faint grain and a slight blue-white cast; ours are whitewashed birch.
* No dust or sun fading on the books yet; books are clean.
