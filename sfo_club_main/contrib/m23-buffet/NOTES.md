# M23 buffet — the buffet counter run (IMG_4979, IMG_4986)

Module: `main_buffet.py` (one file, about 2,300 lines, Blender 5.3 / bpy). It imports `materials`, `woodcraft` and
`architecture` from `sfo_club/lib`. `lighting` and `plants_real` are optional. Everything is procedural real geometry in
metres, with no image textures and no UVs.

## Quick use
```python
import sys; sys.path[:0] = ["<contrib>/m23-buffet", "/mnt/project-files/sfo_club/lib"]
import main_buffet as B
root = B.buffet_run()                 # whole dressed run on B.default_path() = M0 plan.json buffet.front_line, smoothed
root = B.buffet_run(path=my_path)     # any 2D polyline: the FRONT line of the carcass, customer on the LEFT
```
- `B.place(path, s, o, z)` gives `(location, rotation_z)` for anything placed at arc length `s` and offset `o`
  (positive is toward the customer). Use it to add or move items.
- `B.FOOD_LINE` and `B.COFFEE_LINE` are editable lists of `(builder, width, offset, kwargs, sign?)`.
- The `buffet_run` flags `herbs`, `decor`, `ferns` (uses `plants_real.potted_fern`; off by default, it is heavy) and
  `lights` switch parts on and off.

## What it builds
| builder | what it is |
|---|---|
| `buffet_counter(path, height=.91, depth=.76, ...)` | Recessed black toe kick (100 mm, inset 75 mm). Front of veneered vertical oak slats built as real joinery through `woodcraft.slat_wall` (34 mm slats, 4 mm gaps, warm rift oak `wc_cabinet_oak`, eased arrises, black felt behind, per-panel joints). White laminate carcass with oak end panels. A 30 mm quartz top (`bf_quartz`, the library quartz with quieter veins) with a 3 mm eased arris and a 35 mm overhang. A black LED channel with an opal diffuser under the lip; its light grazes the slats, which gives the orange glow in the photos. A dim LED under-glow sits in the toe kick. The lights are AREA strips, hidden from the camera. |
| `sneeze_guard(path, ...)` | Black 25 mm square posts on screwed flange plates. Flat-bar cantilever arms, a horizontal one under the shelf and a sloped one under the shield. A 10 mm glass top shelf (z 1.40) and a sloped front shield. Clamp blocks, and trapezoid glass end panels on standoffs. The glass is made of straight per-bay panels (chords of the curve), as on the real guard. |
| `chafing_dish(food=eggs/potatoes/sausages/oatmeal, open_deg=88)` | GN 1/1 roll-top on an open wire stand with two fuel cups. The water pan has a curved back that the lid rolls around, and the food pan has a rolled rim. The lid is a half cylinder with end caps, hub bosses and a front handle, opened about its own axis. Each has a serving spoon. The food is real geometry: scrambled eggs are a lumpy base with about 260 folded curds and chive flecks, potatoes are about 110 rounded, browned cubes settled by a sim, and sausages lie in rows with slight bends. |
| `fruit_bowl(kinds=..., bananas=False)` | A turned wooden bowl with radial grain. The fruit is settled by a small drop-and-pack sim. Apples are lathed with a stem cavity, a calyx basin and 5 lobes, and have stems, blush streaks, lenticels and a waxy coat. There are also oranges and lemons (oil-gland dimples) and an optional hand of ridged bananas. |
| `salad_bowl()` | A porcelain bowl of about 110 torn mixed leaves (green, pale-ribbed, red-leaf and dark, translucent and two-sided). Cherry tomatoes and cucumber coins (skin rim, seed ring) are settled on top, with steel tongs on the rim. |
| `fruit_salad_bowl()` | A glass bowl of about 230 pieces: melon and honeydew cubes, pineapple, grapes, crowned blueberries and strawberries. The pieces show through the glass. |
| `pastry_tray()` | A porcelain platter on an oak riser, with tongs. Croissants are swept crescents with rolled segments, spiral ridges and an egg-washed top. Muffins sit in pleated paper liners and have lumpy domes. |
| `plate_stack`, `cup_stack`, `glass_stack` | Dinner plates (foot, well, rim) nested at a 7 mm pitch. Stackable cups with handles, plus a saucer stack. Inverted tumblers two high on a bar mat. |
| `coffee_machine()` | An original bean-to-cup machine. Black satin body with brushed steel side cheeks. Touch screen with a blank tile UI (emissive under glass). Lit dispensing bay with a twin spout and a milk spout. Slotted drip tray, a cup of coffee with crema, and a smoked hopper lid with about 140 beans. |
| `espresso_machine(groups=2)` | Polished steel 2-group machine with a black front band, group heads, portafilters with black handles, gauges, steam wands with knobs, and a slotted drip tray with cups. The cup-warmer tray has a gallery rail and inverted cups. |
| `juice_dispenser(drinks=("orange","lemon_water"))` | Black plinth, steel drip trays, glass cylinders with 4 mm walls, ice cores, domed lids, chrome taps with black levers. The liquids are volumes: orange juice absorbs and scatters, and the water has floating lemon slices. |
| `sign_holder(style="tent"/"upright")` | Black steel base with a framed card tilted back. The card has a heading bar and grey "text" lines only, with no words or logos. |
| `herb_trough()` | Planter on the guard's top shelf, with soil and live herbs: decussate leaf pairs on arching stems. |
| `pinecone()`, `cone_tree()` | Holiday decor from the photos. The pine cone has about 90 scales in a golden-angle spiral. The cone tree is brushed gold, with a spiral wire and bead lights. |

All item builders take `(location, rotation_z, collection, seed, **params)` and return a root Empty. In item-local
coordinates, local -Y faces the customer and z = 0 is the surface the item stands on.

## Materials (`bf_*`, built on first use by `B.get_mat(name)`)
- Glass and liquids. `bf_glass` and its variants send shadow rays straight through, so food under the guard or inside
  a glass stays lit without caustics. Camera and reflection rays still refract. The liquids use volume absorption and
  scatter.
- Food. The shaders use two mesh attributes: `bf_rand` (one random value per item) and `bf_loc` (item-local
  coordinates). With these they do apple blush on one side, cucumber and lemon radial cuts, card text lines, the
  screen UI and pastry browning.
- Other names fall through to `woodcraft.material` (wc_slat_oak) and then to `materials.get` (quartz_white,
  wood_cabinet_oak).

## Cost (4-core CPU)
- Build of the whole run: about 7 s, about 0.66 M triangles (without the stand-in context room).
- Render at 640 px and 24 spp: about 20 to 27 s per view. At 1200 x 900 px and 64 spp: 3 to 4.3 min per view.
- Single items render in about 35 to 45 s at 900 x 640 and 48 spp.
- Look in the previews: AgX, exposure 1.1, view white balance 4600 K (warm, close to the amber of the photos), lip
  LED 2400 K at 1400 lm/m. The context room's world is dark on purpose. M25 owns the real calibration.

## Previews (`previews/`)
- `m23_compare_4986.jpg` and `m23_compare_4979.jpg`: the same crop of the photo and of the render from M0's solved
  camera. The `*_full.jpg` versions show the whole frames.
- `m23_compare_hero.jpg`: photo crop of the chafer end beside the hero close-up.
- `run_4986.png`, `run_4979.png` (matched cameras), `run_front.png` (the whole run), `run_hero.png` (chafers under
  the guard), `run_salads.png`, `run_coffee.png`.
- `items_sheet.jpg`: look-dev of every item on its own.
- Tools: `tools/render_run.py -- ctx,hero,salads,coffee,front <res> <spp> [out.blend]`, which builds the run in
  a minimal context room and renders the cameras; `tools/t_one.py -- <builder[:kw=v]> <out.png>` (single items);
  `tools/compare.py <outdir>` (sheets). These tools hard-code /home/claude/m23 paths, so edit them for your machine.
- `m23_buffet_preview.blend` is the assembled run in the context room, with the cameras. It was saved just before the
  potato pan got its second layer (110 pieces, not 230), so rebuild with `buffet_run()` for the current state.

## Notes and known gaps
- Plan: `default_path()` is M0's measured `buffet.front_line` (from (4.0, 8.6) curving to x = 5.5, then north to
  y = 18; 9.8 m), smoothed with Chaikin. M0 rates its south end medium-low and the run length low. `readme_path()`
  keeps the older README v0 guess. Pass any other polyline as `path`.
- Photo-matched previews use M0's solved cameras (plan.json + cams/IMG_4986_R.npy, IMG_4979_R.npy; 1x lens, f = 1787
  px). In 4986 the counter lands where the photo has it. 4979's camera position is only a guess in M0, so it is
  looser. The coffee station sits at the far end without a guard, because the machines (0.62 m) are
  taller than the guard shelf clearance (0.49 m).
- The context room in the previews (back wall at x = 7.5, wood soffit band, downlights, grey floor) is a stand-in;
  the star ceiling, people and furniture are not in these renders, so the matched frames are mostly empty. The real soffit, cove, menu
  totems and kitchen doors belong to other briefs.
- The photos are too far away to read the exact items. The menu (eggs, potatoes, sausages, pastries, salads, fruit,
  juice) is a plausible lounge breakfast-to-lunch spread. Swap items through `FOOD_LINE`.
- The salad tongs and pastry tongs are simple flattened tubes, not pressed sheet metal.
