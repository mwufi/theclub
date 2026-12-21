# M21 cube-bookcase — the wood box-grid bookcase of the bar zone

Reference: IMG_4990. Module: `main_cube_bookcase.py`. It needs `sfo_club/lib/materials.py` and
`sfo_club/lib/woodcraft.py` on `sys.path` (it reuses woodcraft's joinery mesh builder and wood shader; it does not
fork or edit them). No lights of its own.

```python
import sys; sys.path[:0] = [".../sfo_club_main/contrib/m21-cube-bookcase", ".../sfo_club/lib"]
import main_cube_bookcase as CB
root = CB.build(**CB.plan_placement())                         # at M0's line: front at x = -9, y 9.0..13.2, facing -x
root = CB.build(location=(x, y, 0), rotation_z=a, seed=21)      # anywhere (local frame below)
root = CB.build(length=3.0, layout="packed", seed=5)            # another run: seeded box packing
CB.shelf_slots(root)   # world-space interior of every box (floor corners, floor_z, clear_h, width, depth)
CB.trough_info(root)   # world-space trough rim corners, rim_z, soil_z, liner floor (for M20's fern crown)
```
**Local frame:** x = 0..length along the run, the FRONT is at y = 0 and faces -y, the body runs back to y = depth,
z up from the floor. `plan_placement()` maps local x = 0 to world (-9, 13.2) (the column end, the left end in the
photo) and runs toward -y.

**Children of the root:** `.boxes` (all boxes, one mesh), `.carcass`, `.planter`, `.liner`, `.soil`, `.kick`.
**Root custom properties:**
- `cells`: the M22 contract, a JSON list of `{id, x0, x1, z, h, y_back, y_front}` in root-local metres. `x0..x1` are
  the inner faces of the side walls, `z` is the top of the box floor, `h` the clear height, `y_back` the face of the
  inset back, `y_front` the front edge (0 to 2.5 mm).
- `trough_json`: the trough opening (x0, x1, y0, y1), `rim_z`, `soil_z` and `liner_floor_z` (root-local).
- `boxes_json` (fuller per-box record), `n_boxes`, `length`, `height`, `depth`.

## What I read from IMG_4990
- A long low unit, about 4.2 × 1.72 m to the planter top, plus the fern crown. It faces the bar zone, beside the
  dark tile column.
- The face is a mosaic of open boxes, 0.3 to 1.5 m wide and 0.35 to 0.85 m tall. They are stacked like separate
  cubes: every box has its own ~25 mm walls, so a frame line between two boxes is doubled (~50 mm) with a hairline
  between them. The rows don't line up from one stack to the next.
- The box walls are a warm honey-orange satin veneer whose grain runs along each wall. The back inside each box is
  inset and is a different veneer: pale grey-beige rift with fine vertical stripes.
- Above the boxes there is a ~0.42 m plinth wall in the same pale rift veneer, with vertical grain. It is the front
  of the planter the ferns grow from.
- It stands on a dark recessed toe kick.

## How it is built
- **Layout:** by default `LAYOUT_4990`, read box by box off the photo. I fitted it together with the camera:
  M0's rotation for IMG_4990 was held fixed, and I solved the camera position and two box edges from 7 box corners,
  for a 3.5 px rms error at 1200 px. Left to right that gives:
  - a 1.08 m bay of three rows, each split differently;
  - a 1.51 m bay: the wide "SFO" box on top, the tall Jenga box, and two rows beside it;
  - the tall snake-plant box over a low box;
  - a 0.5 m column of three boxes;
  - a last 0.67 m bay that is out of frame, so I invented it.
  The layout stretches to any `length` and `box_top`.
  - `layout="packed"` uses a seeded guillotine packing instead: bays, then bands per bay so rows don't align, then
    1 to 3 boxes per band, with a chance of a tall box spanning two bands. `tools/layout_sheet.py` draws seeds.
  - You can also pass `layout=[(x0, x1, z0, z1), ...]` by hand.
- **Boxes (real joinery):**
  - Each box is 4 wall panels with 45° mitred corners: trapezoid prisms that run the full depth.
  - The back panel is 9 mm and is inset 12 mm into a rebate. Its face is the pale veneer.
  - All arrises are eased (1 mm round-over), so each mitre shows as a hairline on the front edge.
  - Neighbouring boxes have a 3 mm reveal between them, and each front is set back by a random 0 to 2.5 mm, so the
    grid reads as stacked cubes under grazing light.
  - Each box is cut from one flitch: one `wc_piece` per box, with the grain wrapping round its walls. The front
    faces are edge banding, with grain along the edge.
- **Carcass:** a 19 mm back panel over the full length. Its outside, toward the star room, is faced with pale
  slip-matched leaves; that side is a guess, because no photo shows it. There are 19 mm pale end panels
  (`end_panels`) and a recessed toe kick in a dark matte finish.
- **Plinth wall and planter:**
  - The plinth wall is a 19 mm core with 0.6 mm veneer leaves, `leaf_w` = 0.19 m.
  - The leaves are slip-matched: each leaf restarts the same figure, so the faint stripe pattern repeats leaf to
    leaf, as on real rift veneer.
  - It has an eased solid top lipping and a bottom plate.
  - Inside is a black steel liner, 1.5 mm thick and 0.24 m deep, with a lumpy soil surface 35 mm below the rim
    (dark mix with perlite flecks).
- **Materials:** `m21_box_veneer` (honey-orange satin, light coat) and `m21_pale_rift` (grey-beige rift, fine
  stripes) are presets of woodcraft's wood shader (wc_grain, wc_piece, wc_end and wc_dir feed SFO_WoodGrain). Each
  is registered into `woodcraft.WOOD_PRESETS` at import, at runtime. There are also `m21_soil`, `m21_liner` and
  `m21_kick`. `CB.material(name)` returns any of them.

## Parameters (build)
| name | default | notes |
|---|---|---|
| length, depth, height | 4.2, 0.40, 1.72 | the run, front to back, and the planter top |
| box_top, kick_h, kick_recess | 1.30, 0.05, 0.045 | the box grid is kick_h..box_top; the plinth wall is box_top..height |
| wall_t, reveal, proud_jitter, ease | 0.025, 0.003, 0.0025, 0.001 | the box joinery |
| back_inset, back_t, carcass_t | 0.012, 0.009, 0.019 | |
| layout, layout_seed, pack | "4990", None, None | "4990", "packed" or an explicit list; `pack` = extra `layout_boxes()` kwargs |
| end_panels | True | |
| plinth, plinth_t, plinth_setback, leaf_w | True, 0.019, 0.004, 0.19 | |
| trough, trough_depth, soil_drop | True, 0.24, 0.035 | |
| box_material, pale_material | "m21_box_veneer", "m21_pale_rift" | |

## Cost
- The default build takes about 1.6 s. It has 21 boxes and about 7k faces, plus the soil grid.
- Renders on 4 CPU cores, with proxy ferns and books:
  - camera-matched context at 1200 px, 48 spp, with M2's coffers and their 492 lights: about 6.5 min;
  - hero at 1200 px, 96 spp: about 9 min; macro at 900 px, 96 spp: about 5 min;
  - elevation at 800 px, 16 spp: 25 s.

## Previews (`previews/`)
- `m21_compare_context.jpg`: IMG_4990 next to the render from the matched camera. The context uses M4's tile column
  at M0's (-8.2, 13.7) and M2's coffered ceiling (layout not tuned).
- `m21_compare_hero.jpg`: a photo crop, the hero close-up, and a macro of the mitres, reveals and inset back.
- `render_elev.png`: the front elevation (ortho). `layouts.png`: LAYOUT_4990 plus packed seeds 0 to 10.
- The books and the fern crown in the previews are PROXIES made by `tools/render_views.py`, not part of M21.
  M22 (shelf objets) fills `cells`, and M20 plants the trough.

## Notes for M28 / open questions
- The camera solve against this geometry puts IMG_4990 at about (-11.81, 10.44, 1.58), not M0's guess of
  (-12.0, 12.5, 1.6). This assumes M0's bookcase line (front at x = -9, y 9.0..13.2) and M0's rotation. The solved
  position is in `ctx/IMG_4990_C_m21.npy` (from `tools/solve_cam.py`).
- In the photo the left end of the unit stands in front of the column (the ferns overlap it). With the column at
  M0's (-8.2, 13.7), the unit's 0.40 m depth puts its back exactly at the column's west face (x = -8.6), which fits.
- The back face toward the star room and the far end (y ≈ 9) are not in any photo. Both are pale veneer here.
- The context render uses view white balance 4500 K (`M21_WB=4500`). The hero and macro use 3900 K and were made one
  veneer tweak earlier, so they read slightly cooler. The final grade belongs to M25.
- Usage: `/opt/bvenv/bin/python tools/render_views.py <context|hero|macro|elev> [res] [spp] [exposure|noferns]`.
  `tools/test_build.py` builds and prints the trough and slots.
