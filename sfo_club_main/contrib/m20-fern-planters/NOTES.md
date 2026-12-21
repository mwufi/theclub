# M20 fern-planters

Every planted trough and pot in the main room: the long fern trough on the white marble ledge behind the fireplace
banquette (IMG_4978/4976), the fern crown on the cube bookcase (IMG_4990), the tall dark planter boxes in the
dining room (IMG_4979) and the small potted plants on the buffet (IMG_4979).

**Module:** `main_fern_planters.py`. It imports, and does not edit, `sfo_club/lib/`: `assets`, `decor`, `plants_real`.

```python
import sys
sys.path.insert(0, "/mnt/project-files/sfo_club/lib")
sys.path.insert(0, "/mnt/project-files/sfo_club_main/contrib/m20-fern-planters")
import main_fern_planters as FP
FP.install()      # plants_real.install() + registers M20 materials and builders (assets.build("m20_ledge_trough", ...))

FP.ledge_trough((7.3, 4.6, 0), rotation_z, coll, seed=20, length=4.4, back_d=0.45)      # or path=[(x, y), ...]
FP.bookcase_crown((-9.0, 9.0, 0), rotation_z, coll, seed=21, **FP.crown_params_from_m21(bookcase_root))
FP.tall_planter_box((x, y, 0), rotation_z, coll, seed=22)
FP.buffet_palm((x, y, 0.9), 0, coll); FP.buffet_fern(...); FP.succulent_bowl(...)   # or FP.buffet_greens(...)
```
Every builder has the contract signature `(location, rotation_z, collection, seed, **params)` and returns its root
Empty; all parts are parented to it. `location` is the floor point under the origin (the counter point for the
buffet pots). Seeds change everything (crown placement, species picks, every frond).

## Frames
- Troughs run along local **+x** from the origin, or along `path` (local (x, y) points; `smooth=True` makes a
  Catmull-Rom curve, for the curved banquette). The **front** (viewer / banquette side) is local **-y**, the same
  convention as M21's `trough_json`.
- `tall_planter_box` is centred on its origin, long axis local x.

## Builders and parameters
**`ledge_trough`** (`LEDGE_DEFAULTS`): `length` 6.8, `path`, `smooth`, `width` 0.44 (outer, marble to marble),
`top_z` 1.22 (marble rim above the floor), `body_bottom` 0.92 (the banquette back hides the rest), `marble_t` 0.02,
`soil_drop` 0.035, `back_d` (lateral distance to the glass rail behind; fronds stay in front of it), `spacing` 0.24
(crown pitch), `fronds_per_crown` 38, `frond_len` (0.48, 0.82), `cascade` 0.12 (share of long front drapers),
`drape` (gravity scale), `aged` 0.06 (yellowing/brown fronds), `detail` 0..2 (pinna resolution), `moss`, `marble`
(False = liner + plants only, if the banquette piece builds the ledge).
Builds: a marble-clad U box (2 cm slabs, 4 mm eased lip, honed Carrara-like marble with soft veining and calcite
sparkle), a black liner, soil, a sheet-moss strip with fibrous sprigs, and Boston-fern crowns.

**`bookcase_crown`** (`CROWN_DEFAULTS`): `length` 4.16, `width` 0.36, `rim_z` 1.72, `soil_z` (default rim - 0.035),
`liner` (False when M21 supplies its black steel liner + soil), `box` (True = stand-in veneer box for stand-alone
renders), `mix` "crown" = Boston 62 %, chartreuse cultivar 14 %, asparagus fern 10 %, maidenhair 8 %, upright
sword 6 % (or pass a dict), `cascade` 0.22. `crown_params_from_m21(root)` reads M21's `root["trough_json"]`
(length/width/rim_z/soil_z, liner off). Place the crown with the bookcase root's location/rotation.

**`tall_planter_box`** (`BOX_DEFAULTS`): 2.4 x 0.56 x 1.06 m folded powder-coated steel (3 mm sheet, 4 mm fold
radius), a 12 mm shadow reveal at 0.62 m, a recessed black kick plinth (60 mm, 25 mm inset), deep slate-blue
fine-texture coat (`color`, orange-peel bump, satin), liner, soil, moss; mix "box" = Boston 84 %, asparagus fern
10 %, chartreuse 6 %. Size and position are low confidence (one photo, far away).

**Buffet pots**: `buffet_palm` (parlour palm, 5 canes, 2-4 fronds each, 9-14 leaflet pairs, white cylinder),
`buffet_fern` (plants_real.potted_fern at buffet scale, 40 fronds, a little maidenhair), `succulent_bowl` (low white
bowl, 3-5 echeveria rosettes on fine gravel), `buffet_greens` (all three in a row, 0.34 m apart).

## What is modelled (what is new beyond plants_real)
- **PathVessel**: a collision solid for a box trough swept along any polyline, so every frond rachis bends over
  the real lip and lies against the front face (plants_real.Vessel only knows round pots). An optional back plane
  keeps fronds in front of the glass rail.
- **Crown planting**: fronds grow from discrete crowns (the nursery pots set into a trough, staggered in two rows,
  pitch 0.24-0.26 m) with three frond classes: stiff upright inner fronds (they give the mass its 0.3-0.4 m
  height), arching outer fronds, and long front drapers hanging over the rim (`cascade`). The share aimed at the
  front, back and along the trough is set per builder. That gives the clumped-but-continuous hedge of IMG_4978
  instead of an even comb.
- **Leaf variants**: copies of plant_real_leaf, re-tinted: `m20_leaf_gold` (chartreuse cultivar, IMG_4990),
  `m20_leaf_fresh` (lighter new growth), `m20_leaf_aged` / `m20_leaf_brown` (yellowing and dry fronds on the
  outside, ~6 %). Veins, sori, translucency and dust come with them.
- **Asparagus fern** (`plumosa_spray`): wiry zig-zag elastica stems, dense alternate branchlets held flat,
  whorled clusters of 6-14 needle cladodes every ~3 mm, translucent fresh-green material.
- **Parlour palm** (`palm_frond`): elastica petiole/rachis, sub-opposite lanceolate leaflets with drooping tips
  (plants_real pinnae with teeth and auricles off), glossier leaf variant.
- **Echeveria** (`echeveria_rosette`): golden-angle phyllotaxis, fleshy spatulate leaves with real thickness (flat
  top, keeled underside, mucro), outer leaves flatter, inner cupped; glaucous waxy material with SSS and a tip
  blush.
- **Moss strip** for box troughs (noise-displaced cushion + fibrous sprigs, plants_real moss material).

## Cost
Build times (4 CPU cores): ledge trough ~1.1 M vertices per metre at `detail=2` (~0.6 M at `detail=1`), about
2.5 s per metre to build. Bookcase crown (4.16 m) ~4 M verts at detail 2; tall box ~2 M; buffet pots < 0.3 M each.
Use `detail=1` for anything more than ~3 m from the camera (the pinna silhouette is the same; only the crenate
teeth go). Preview renders (Cycles CPU, light tree + guiding, OIDN): see `previews/render_log.txt`.

## Previews
`previews/compare_*.jpg`: the reference crop (left) beside the render (right), for 4978 (trough), 4990 (crown),
4979 (box, buffet). `previews/ledge_hero.png` and `previews/macro.png` are the close-ups. The render scenes are
stand-ins (grey boxes for the banquette, a veneer block for the bookcase), not the room. `tools/render_m20.py`
renders any view, `tools/batch.sh` all of them, `tools/sheets.py` composes the comparisons.

## Known gaps / for M28
- Positions are M0's (low confidence): fireplace trough along the nook banquette (x 7..12, y ≈ -0.8..5), bookcase
  crown on M21's plinth, tall boxes near the buffet's south end. M28 should place them from the matched cameras.
- Fronds collide with the trough and an optional back plane, not with each other or with neighbouring furniture
  (the banquette cushions, M21's books). Pinnae are not collided, only rachises.
- The buffet plants in IMG_4979 are tiny and blurred; species are a plausible reading (palm, fern, succulents),
  not a match.
