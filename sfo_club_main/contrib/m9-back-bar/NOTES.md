# M9 back bar — the shelving wall behind the bar

Module: `main_back_bar.py` (drop next to the library modules; it imports `materials` and, if present,
`woodcraft` for the oak joinery). Baked ORIGINAL artwork lives in `tex/` (regenerate with
`tools/make_textures.py`). References: IMG_4989 (whole bar), 4991 (kitchen end, shelf detail), 4992 (window
end), 4988.

## What it builds
Seen from the bar, LEFT (window end) to RIGHT (kitchen end), as in IMG_4989:

| part | what is modelled |
|---|---|
| green tile wall (window end, 1.10 m) | glazed 75 x 300 mm vertical stack-bond tiles: bevelled pillow edges, slightly crowned faces, per-tile glaze tone (`bb_rand`), glaze thinning on the edges (pointiness), orange-peel clear coat, ±0.4 mm lippage and micro tilt, recessed grout |
| bays A–F (7.20 m) | 50 mm black steel uprights on every bay line, a black header fascia, 40 mm oak shelves (woodcraft `wc_cabinet_oak`, grain per board, eased arrises, banded nose) with a black aluminium LED channel + opal diffuser 30 mm back from the nose of every shelf and of the header (2700 K) |
| backsplash | antiqued green mirror in 3 lites per bay (2 mm black joints): silvered glass with a smoky green-bronze tint and foxing, dark verde stone with pale veins and gold flecks where the silver has lifted; matte black panels behind the TVs |
| back counter | 30 mm honed black granite (feldspar glints, wipe marks) on oak-door cabinets (3 mm reveals, black bar pulls on standoffs, black divider reveals) and glass-door under-counter fridges (stainless frame, smoked glass, cool interior light, wire shelves, rows of long-neck beers); recessed black toe kick; ribbed rubber bar mat |
| bottles (≈260) | 13 spirit + 5 wine + 2 beer recipes, lathed with real wall thickness, punts, lips and shoulders (square whisky shoulders via superellipse sections); a separate liquid volume with physical absorption (whisky, bourbon, rum, gin, amaro, cherry, aperitivo, vermouth, red / white / rosé wine, beer); front + neck labels from an atlas of 24 INVENTED brands; foil capsules, screw caps, wood/copper corks, crowns, and chrome pourers on the speed bottles. Prototype meshes are shared (linked duplicates). |
| books (12 runs) | each book = 2 boards + page block + rounded spine (atlas of 48 invented titles/authors, foil picks up a metallic sheen), upright sets of similar heights, gaps, flat stacks, leaning end books |
| glassware | 29 wine glasses hanging upside down in an inverted-T black steel stemware rack; rocks glasses upside down on a shelf and on the counter |
| beer taps | wall-mounted 40 mm stainless manifold on flanged standoffs, 6 chrome faucets, original handle shapes (walnut, cream ceramic, black, teal, brass), grated drip tray |
| wine dispensers (3) | brushed steel shell, black-framed glass door, lit interior, 4 bottles on pour heads with tubes to chrome spouts, a lit control strip |
| TVs (2 x 55") | thin bezel, back box, invented sports graphics (a standings table + score bug for an invented league; a "tonight's matchups" board of invented team wordmarks) |
| POS + jars | tablet on a swivel stand with an order screen, receipt printer with paper; glass jars of pimento olives in brine and stemmed cocktail cherries in syrup (packed by a sphere drop) |
| pilaster | matte black, 0.45 m, at the kitchen end |

Bay recipe (default `DEFAULT_BAYS`, left to right): A liquor (2 shelves, two rows) + books; B TV (scores) +
liquor riser; C stemware rack + taps + dispenser over fridges; D books + dispenser over fridges; E TV (board)
+ dispenser + riser; F rocks glasses, wine, coloured books, POS + jars. Shelf tops at 1.36 / 1.76 / 2.16 /
2.52 m (2.20 / 2.52 in the TV bays); counter 0.915 m; header 2.84–2.98 m.

## How to call it
```python
import sys; sys.path[:0] = ["/path/to/sfo_club/lib", "/path/to/contrib/m9-back-bar"]
import main_back_bar as BB
root = BB.back_bar(location=(x, y, 0), rotation_z=rz, collection=coll, seed=9,
                   tex_dir="/path/to/contrib/m9-back-bar/tex")
print(root["bb_length"], list(root["bb_bays_x"]))      # 8.75 m by default
```
Frame: the wall face is local y = 0 and the shelving faces local +y; local x runs from the KITCHEN end (x = 0)
to the WINDOW end (x = length). Place `location` at the kitchen-end corner on the wall line, with rotation_z
turning local +y toward the bar. The bar die (M7) stands about 1.0 m in front (y ≈ 1.6 to 2.1); the neon
soffit (M8) sits above at about 2.98 m.

Parameters: `bays` (list of dicts, see `DEFAULT_BAYS`: `w`, `shelves=[(z_top, content)]` with content in
books / books_color / liquor / liquor2 / wine / rocks / stem_rack, `counter=[riser, rocks, taps, dispenser,
pos, jars, bar_mat]`, `base=doors|fridge`, `back=mirror|black`, `tv=dict(image=scores|board, zc, diag)`),
`counter_h`, `counter_d`, `shelf_d`, `shelf_t`, `header_z`, `left_tile_w`, `right_tile_w` (adds a 150 x 600
tile return at the kitchen end), `pilaster_w`, `tile_color`, `led_kelvin`, `led_strength` (emission strength
of the 12 mm diffusers, default 40), `tv_strength`, `books` / `bottles` / `glassware` (toggle the dressing).

Single pieces (each `(location, rotation_z, collection, seed, **params)` → root object): `tile_wall`,
`bottle(cat, recipe, pourer)`, `wine_glass(upside_down)`, `rocks_glass(kind=rocks|coupe|highball)`,
`tap_manifold`, `wine_dispenser`, `tv(image)`, `pos_terminal`, `garnish_jar(fruit=olive|cherry)`;
plus `book_run(...)` and `bottle_row(...)` fillers and `bottle_mesh(...)` for custom bottles.
Materials are all `bb_*` (`BB.mat(name)`), built once.

## Cost
Build: ~3 s. 365 objects but only 77 unique meshes (bottles and glasses are linked duplicates); 2.4 M
render triangles. Render with `tools/render_m9.py`: 1280 x 960, 64 spp, Cycles CPU (4 cores), light tree +
path guiding + OIDN: context 148 s, hero 199 s, hero2 199 s, macro 175 s, books 203 s, right 177 s per view. Use ≥ 12 transmission bounces (glass bottle + liquid + glass), caustics
off.

## Previews (`previews/`)
`render_*.png` from `tools/render_m9.py`; `compare_*.jpg` = photo crop | render. The stage around the back
bar in these renders (floor, coffer glow, black soffit, the plain bar die, the glowing loops) is a placeholder
for framing only: M2 / M7 / M8 own those.

## Originality
Every label, brand, book title, author, team, league and screen is invented (see `tools/make_textures.py`);
no logos, broadcasts or real products. The wine dispensers, taps and POS are generic forms.

## Known gaps / next steps
* The real back-bar bay widths are read by eye from IMG_4989 (no M0 plan yet): update `DEFAULT_BAYS`
  once M0's plan.json exists.
* No dust, fingerprints or partial-label wear yet; labels are flat paper (no embossing).
* Differences against the photos: the real stemware rack has a decorative fret edge and runs wider; the real
  backsplash reads as a darker, more marbled green stone; the real dispensers have blue screens and squarer
  bodies; the real shelves carry more glassware. All are parameters or small edits, not structural.
* Fridge interiors are only seen through smoked glass; they are simple.
