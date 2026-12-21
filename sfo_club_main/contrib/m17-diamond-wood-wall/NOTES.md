# M17 diamond-wood-wall — the carved "falling leaves" wall of the fireplace nook

Reference: IMG_4978 (close, right half) and IMG_4976 (behind the fireplace).
Module: `main_diamond_wood_wall.py`. It needs `lib/materials.py`, `lib/woodcraft.py` and
`contrib-q/q2-lighting-physics/lighting_physical.py` on `sys.path`. Lighting is optional (`lights=False`).

```python
import sys; sys.path[:0] = [".../sfo_club_main/contrib/m17-diamond-wood-wall", ".../sfo_club/lib",
                            ".../sfo_club/contrib-q/q2-lighting-physics"]
import main_diamond_wood_wall as DW
root = DW.build(location=(x, y, 0), rotation_z=a, collection=None, seed=17)          # the default 8-panel arc
root = DW.build(path=[(0, 0), (1.1, 0.05), (2.2, 0.08), ...], z0=0.45, z1=3.02)     # your own plan polyline
```

## What it builds
- **Panels**: one mesh per panel, set out along a plan polyline with one panel per segment and the room on the
  LEFT. The default path is a faceted arc that is concave to the room (8 panels, 0.95 to 1.25 m wide, radius 14 m,
  9.25 m developed length). Boards run from `z0` = 0.10 m (above a recessed dark plinth) to `z1` = 3.02 m, just
  under the soffit (3.05 m).
- **Boards**: each panel is a glue-up of vertical reclaimed boards, 85 to 190 mm wide and 22 mm thick. Each board
  column is made of butt-jointed lengths of 0.6 to 2.4 m.
  - Every length has its own species (weighted: reclaimed oak 50 %, reclaimed walnut 30 %, red oak 20 %), its own
    log and figure, and its own tone.
  - Every length sits up to ±0.4 mm proud of its neighbours, so the grazing light picks out board steps.
  - Glue lines are 0.15 mm, and the front arrises are eased by 0.4 mm.
  - The boards sit on an 18 mm ply backer, on 3 cleat strips, 20 mm off a charcoal back wall.
- **Leaf pockets** (real geometry, about 670 on the default wall):
  - Each pocket is the imprint of a square card 36 to 64 mm across with a random 3D attitude (spin, then a tilt
    of up to 62° about a random in-plane axis).
  - The outline is the card's projection onto the wall. That is why the pockets come out as squares, rhombi and
    parallelograms of varied proportions, like the photo.
  - The pocket floor is the card's own plane, scaled into a 3 to 14 mm depth range. So every pocket faces a
    different way and catches the light differently.
  - Inner corners get a 3.2 mm router radius, and the rim gets a 0.7 mm round-over, which gives the bright lower
    lip seen in the photo.
  - Pockets are cut with one EXACT boolean per panel and never cross a panel edge. They do cross board seams.
- **Scatter**: dart throwing over the developed wall, so the pattern runs continuously across the panels.
  - Density rises with height, as (height fraction)^1.7, from 2 to 21 per m².
  - It is multiplied by a "drift" noise field slanted 28°, which gives loose diagonal streams.
  - Pockets keep a 22 mm minimum gap, and a 35 mm margin from panel edges.
- **Pocket shading**:
  - The grain is end-grain aware: a wall that cuts across the grain shows darker, rougher end grain.
  - The interior is unfinished: darker, matte, with no lacquer.
  - Ball-nose tool-path scallops (1.2 mm stepover) run in a direction of their own in every pocket.
- **Reclaimed details** (shader): sparse nail holes with iron-tannin stain halos, rare fine checks along the grain
  and dark mineral streaks. These are added on top of woodcraft's wood shader (wc_* attributes) by
  `_reclaimed_wood()`.
- **Light**:
  - A vertical LED channel (aluminium with an opal lens, 130 lm/m, 2700 K) sits at the back of every 45 mm reveal
    and lights the panel edges.
  - Above every panel, `lighting_physical.grazer_slot()` adds a concealed grazing slot in the soffit (2000 lm/m,
    2700 K, 50 mm off the face). It gives the photo's bright top fading down the wall.
  - Both emitters are photometric: the mesh radiance comes from lm/m.
- **Context** (optional): a soffit strip above the wall (`ceiling=True`) and the back wall (`back_wall=True`).

## Parameters (build)
| name | default | notes |
|---|---|---|
| path | None | plan polyline, room on the LEFT, one panel per segment; slots are taken out of the inner joints |
| n_panels, panel_w, curve_radius | 8, (0.95, 1.25), 14.0 | default arc when there is no path |
| z0, z1, slot_w | 0.10, 3.02, 0.045 | board bottom and top, reveal width |
| board_t, backer_t, standoff | 0.022, 0.018, 0.020 | build-up from the wall |
| density_top, density_bottom, density_power | 21, 2.0, 1.7 | leaves per m² |
| leaf_size, max_tilt_deg, depth_min, depth_max | (0.036, 0.064), 62, 0.003, 0.014 | |
| lights, slot_lm_per_m, slot_kelvin, graze_lm_per_m, graze_kelvin | True, 130, 2700, 2000, 2700 | |
| ceiling, ceiling_z, ceiling_depth, back_wall, base_reveal | True, 3.05, 1.2, True, True | |

Material params (Value nodes `param:*` inside each `m17_*` wood): `nail_hole_rate` 0.07, `check_amount` 0.8,
`pocket_darken` 1.0, plus all of woodcraft's (`light_color`, `dark_color`, `piece_variation`, ...).
`DW.scatter_leaves(...)` is pure Python and can be reused for any carved surface.

## Cost
- Build: about 5 s for the default wall (8 booleans, about 40k faces in total).
- Renders on 4 CPU cores (elevation 1800 px at 32 spp: 3.5 min), Cycles with path guiding and OIDN (see `tools/render_views.py`):
  - context 1200×900 at 96 spp: 6.3 min
  - hero 1000×750 at 96 spp: 7.5 min
  - macro 1000×750 at 64 spp: 5.7 min
- Camera WB is 4300 K with tint -14, AgX. Exposure is +1.0 for the room view and 0 for the close-ups.

## Previews
- `previews/m17_compare_context.jpg`: IMG_4978 crop next to the in-context render.
- `previews/m17_compare_hero.jpg`: the photo close-up crop next to the hero close-up.
- `previews/render_macro.png`: macro of the pockets (tilted floors, rim lip). Rendered with the first-pass
  defaults (pockets 42 to 78 mm, 18 mm deep, more tone contrast).
- `previews/render_elev.png`: front elevation, also first-pass defaults.
- `previews/first_pass_compare_context.jpg`: the first pass next to the photo, kept to show why the defaults changed.

## Known gaps / guesses
- Panel count, widths and the plan curve are read from perspective, not measured. Pass the real `path` once M0
  has the nook plan.
- The real wall may be one species with a stain. The three-species mix is a reading of the tone variety.
- Pocket interiors are shaded darker on the assumption that they were cut after finishing. If they were oiled
  with the face, set `pocket_darken` to 0.
- The fern trough, glass rail and banquette in front of the wall belong to other briefs (M20 and others), so they
  are not in these renders.
- Still short of the photo: its boards show long, soft dark streaks, and the board-to-board tone steps are calmer.
  Ours still read a little patchy, with a fine pinstripe grain. The top 30 cm is a bit hot near the grazer.
  The next step would be a wider streak/figure scale in `SPECIES` and a dimmer graze (about 1500 lm/m).
- `tools/*.py` expect the module and a copy of lib/ plus lighting_physical.py in /home/claude/m17 (local copy).
  Edit the `sys.path` line to run them from elsewhere.
