# M14 banquettes — the three upholstered runs

Original pieces in the spirit of the room (no product copied), built as parametric builders along a plan curve.

| builder | what | photos |
|---|---|---|
| `channel_banquette()` | dark green leather channel-tufted banquette under the mural | IMG_4996 |
| `fireplace_banquette()` | charcoal-grey wool banquette ringing the fireplace, with velvet and chunky-knit throw pillows | IMG_4976, IMG_4978 |
| `modular_sofa()` / `sofa_island()` | low charcoal-brown modular sofas by the window (back-to-back islands) | IMG_4992 |
| `throw_pillow()` | a single pillow (velvet with piping, or chunky knit) in its own frame | IMG_4978 |
| `mural_banquette_world()`, `fireplace_banquette_world()`, `window_sofas_world()` | the three runs placed in the README / M0 world frame | |

## Files
- `main_banquettes.py`: the module (builders, the `RunPath` plan curve, the sweep engine, the materials).
- `tools/render_m14.py`: studio, macro and context renders.
  Usage: `/opt/bvenv/bin/python tools/render_m14.py LIBDIR MODULEDIR OUTDIR views res spp`, with views
  `green_hero,green_macro,green_ctx,grey_hero,grey_ctx,pillow_macro,pillow_studio,sofa_hero,sofa_ctx`.
  `M14_SUBDIV=1` renders faster drafts.
- `tools/compare_m14.py`: the photo crop | render sheets.
- `previews/`: `m14_*.png` renders and `compare_*.jpg` sheets.

## How to call it
```python
import sys; sys.path[:0] = ["/path/to/sfo_club/lib", "/path/to/sfo_club_main/contrib/m14-banquettes"]
import main_banquettes as BQ
# local plan polyline; the SEAT IS ON THE LEFT of the direction of travel, the wall on the right
BQ.channel_banquette(location=(0, 0, 0), rotation_z=0.0, collection=c, seed=3,
                     path=[(0, 0), (6, 0), (6, 1.4)], fillet=0.7)
BQ.fireplace_banquette(location=(0, 0, 0), rotation_z=0.0, collection=c, seed=4,
                       path=[(0, 0), (3.2, 0), (3.2, 4.4)], fillet=1.4, pillows="auto")
BQ.modular_sofa(location=(0, 0, 0), rotation_z=0.0, collection=c, seed=5, modules="A S S S A")  # faces local +y
BQ.sofa_island(location=(x, y, 0), rotation_z=a, collection=c, seed=6)
# or the M0 placements:
BQ.mural_banquette_world(c); BQ.fireplace_banquette_world(c); BQ.window_sofas_world(c)
```
Every builder takes `(location, rotation_z, collection, seed, **params)` and returns the root Empty. Its children sit
at identity, so object-space and UV mappings stay at real scale. Real metres, z up, the floor at z = 0.

Children:
- banquettes: `.body` (the fixed back + platform, closed with upholstered end panels), `.seat` (the cushions),
  `.kick` (black toe kick) and `.pillowN`.
- sofas: `.frame` (base slabs, back frames, arms), `.cushions` (seat + back cushions with welts), `.plinth`.

## How it is built
- **`RunPath`**: a plan polyline with circular fillets at its corners. It returns a frame (point, tangent, left
  normal) at any arc length. Offset curves are measured exactly, so channels keep their true width on the inside and
  outside of a curve. A fillet must be bigger than the seat depth (about 0.6 m) when the seat is on the inside of the
  bend.
- **The sweep**: a (d, z) profile, where d is the distance from the wall line toward the room, is swept along the path
  at chosen stations. A displacement callback moves each vertex along the profile normal (real geometry).
  - UV u is the true arc length along each offset ring, and v is the profile arc length, both in metres, so the weave
    and grain never stretch round curves.
  - Rounded ends pull the profile in along its normals and cap it.
  - Vertex attributes `wear` (where people sit, lean and kick), `seamd` (distance to the nearest channel seam) and
    `pnl` (per-panel id) drive the shaders.
- **Channels**: stations are placed so every seam falls exactly on a ring, with rings packed within 3 cm of each seam.
  - Each channel is a puff of `puff` metres with a `puff_exp` shape. The sewn groove is a Gaussian of `groove` depth
    and `groove_w` width.
  - Channels pinch in where they are sewn to the deck, just below the cushion line. On the green banquette they run on
    over the rolled top (`channel_roll`); on the grey one they stop under a smooth top roll.
  - Where people lean, the puff compresses and the leather creases across the channel. Each channel is a differently
    toned hide (`pnl`).
- **Seat cushions**: sections about `cushion_len` long with 6 to 8 mm breaks. Each one has:
  - a rounded-rect section with a bullnose front, swept with rounded ends;
  - a crowned top and seated dishes at seeded seat positions, one about every 0.6 m with a "how used" weight;
  - slack ripples along the front roll and pull wrinkles where each cushion ends.
- **Pillows**: concave sides between the corners (dog ears) and a lens body whose fill has settled to the bottom.
  - The top folds back over the lean, the middle sags forward, and there is one leaned-in dent.
  - Creases radiate from each corner.
  - The velvet pillow has a 3.5 mm piping cord. The knit pillow's stitches are TRUE displacement (the material's
    displacement method is BOTH, at subdivision 3).
  - `place_pillow()` leans each pillow against the back and sinks it into the seat cushion.
- **Sofa**: rounded boxes made by projecting a subdivided cube onto a rounded box, with grids denser near the
  edges.
  - The boxed seat cushions have a crown, a seated dish, bulging side boxing with slack, and 3.5 mm welt cords top
    and bottom.
  - The loose back cushions are pillowed and lean on the back frame (`back_lean`).
  - The track arms have a welted top. The black plinth is recessed 5 cm.

## Materials (prefix m14_, made once per colour)
- `m14_leather_<hex>`: semi-aniline leather.
  - Voronoi-crease pebble grain about 1.2 mm, plus flow lines.
  - Hide-to-hide tone per channel and large mottling.
  - A thin finish coat.
  - Burnished, paler and glossier wear where people sit and lean.
  - Double-needle topstitch 5 mm either side of each seam (dashed thread, with needle holes between the stitches),
    and a dark sewn groove.
- `m14_wool_<hex>`: 2/2 twill, two-ply heather, slubs, per-panel nap, darker seams, soil and crushed sheen where
  people sit.
- `m14_velvet_<hex>`: crushed velvet. Marbled patches flip the pile between dark and silvery (full sheen, tint varied
  by the crush).
- `m14_knit_<hex>`: chunky stockinette. Every V stitch is two tilted yarn lobes, as true displacement, with ply
  highlights and fuzz.
- `m14_tweed_<hex>`: basket-weave tweed with slubbed yarns and a rust fleck.
- `m14_plinth_black`: satin black toe kick and plinth.

Colours, read against the white or parchment references under the room's warm 3000 K light:

| piece | colour |
|---|---|
| green leather | `1a2a22` |
| grey back / seat | `3b3a37` / `33322f` |
| sofa | `46413e` |
| velvet | `4f5544` |
| knit | `2c2b29` |

## Parameters
Banquettes. Defaults are in `CHANNEL_DEFAULTS` / `FIREPLACE_DEFAULTS`, and any of them can be passed as a keyword.

| param | green / grey | what |
|---|---|---|
| `depth` | 0.56 / 0.58 | wall to the front of the platform |
| `deck_z`, `seat_h`, `back_h` | 0.34, 0.47, 1.00 / 0.33, 0.455, 0.86 | deck, seat-cushion top, top of the back |
| `back_d0`, `rake`, `roll_r` | 0.19, 0.13, 0.055 / 0.20, 0.10, 0.06 | foot of the back face, lean (m/m), top-roll radius |
| `pitch` | 0.135 / 0.40 | channel width (adjusted so a whole number of channels fits) |
| `puff`, `puff_exp`, `groove`, `groove_w` | 0.021, 0.6, 0.007, 0.0035 / 0.028, 0.7, 0.012, 0.006 | channel shape |
| `cushion_len`, `gap`, `end_r` | 1.9, 0.006, 0.028 / 1.6, 0.008, 0.035 | cushion breaks |
| `crown`, `dish`, `slack`, `wrinkle` | | cushion crown, seated dish depth, cover slack, leather creases |
| `kick_h`, `kick_d`, `overhang` | | toe kick, and the cushion bullnose past the platform |
| `subdiv` | 2 | render subdivision. Use 1 for runs in the background. |

`fireplace_banquette(pillows=...)`: `"auto"` gives a seeded mix of velvet and knit about every 1.1 m, sometimes in
pairs. Pass `None` for none, or a list of `(s, kind, width, height)`.

`modular_sofa(modules=...)`: a string of `A` (track arm, 0.20 m), `S` (seat, `seat_w` 0.82 m) and `C` (a corner seat
with a back on its left end too). Other params: `depth`, `arm_h`, `seat_h`, `back_h`, `back_cush_h`, `back_lean`,
`crown`, `dish`.

## World placement (README frame; low-medium confidence, M28 should check against the matched cameras)
- Mural: `[(-20.4, 6.0), (-6.4, 6.0), (-6.4, 7.4)]`, fillet 0.7. IMG_4996 looks south, so the curved return at the
  image's LEFT end is the east end, against the white end block.
- Fireplace: `[(7.9, -0.45), (11.45, -0.45), (11.45, 4.4)]`, fillet 1.5. It runs along the diamond wood wall, round a
  big corner, and north along the fern ledge at the stair-void glass. The fire is at (9, 2). The ledge and the fern
  trough are M20's.
- Window sofas: two back-to-back `A S S S A` islands at (-19.3, 10.2) and (-19.3, 14.6), rotated 90 degrees. The
  photo only shows them at a distance, so the module count is a guess.

## Render cost
(4-core CPU, Cycles, light tree + guiding, denoised; 900 px tall at 1.4 aspect, 64 spp, subdiv 2)
| view | time |
|---|---|
| green_macro | 184 s |
| grey_hero | 76 s |
| grey_ctx | 67 s |
| pillow_macro | 110 s |
| pillow_studio | 73 s |
| sofa_ctx | 72 s |
| sofa_hero | 46 s |
| green_ctx | 117 s |
| green_hero | 124 s |

Geometry (measured, render subdiv): the M0 mural run (14 m + return) at subdiv 1 is 1.5 M faces (about 0.38 M base
quads: the dense rings at every channel seam cost); the fireplace run with its pillows is 0.6 M at subdiv 1 (about 4x that at the default 2); each
window island at subdiv 1 is 0.16 M. All four world builders build in about 20 s. Viewport subdivision is 0.

## Known limits / next steps
- The throw pillows are sculpted procedurally, not cloth-simulated. They read right at seating distance; in a macro
  view they look a little regular.
- The placeholder props in the renders are not M14's. M19 does the mural, M13 the bistro tables, M20 the fern ledge and
  trough, and M2 the coffers.
- There is no throw blanket or coat drape on the runs. M27 (people/props) can add those.
