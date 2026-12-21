# M10 bar-stools: the tan leather counter stools

The tan leather counter stools along the bar (IMG_4989, IMG_4991, IMG_4992). This is an original stool in the same form language as the real one:
- an upholstered leather shell whose curved, reclined back tapers from wide at the top to narrow at the base (the trapezoid you see from behind in 4989) and sweeps forward and down into the seat sides
- a separate thick seat cushion
- a slim black steel four-leg frame with a footring
- an optional black grab-handle loop behind the back (the end stool in 4991)

## Files
- `main_bar_stools.py`: the module (bpy 5.3, no library edits, no external files). Its materials are prefixed `m10_`.
- `tools/render_m10.py`: studio and context previews. Usage: `render_m10.py <view> <out.png> [res] [spp] [param=value ...]`, with `_wb=`, `_exp=` and `_seed=` for render options. The env var `M7_DIR` points it at contrib/m7-bar-counter, which the context views use for the real bar.
- `tools/render_all.sh OUTDIR [res] [spp]`: the full preview set.
- `previews/`
  - `m10_compare_sheet.jpg`: photo crops beside the renders (4992, 4991, 4989), also saved one by one as `compare_*.jpg`.
  - `m10_studio_sheet.jpg`: the studio views and macros.
  - `m10_*.png`: the individual renders.

## How to call it
```python
import sys; sys.path[:0] = [".../contrib/m10-bar-stools", ".../contrib/m7-bar-counter"]
import main_bar_stools as BS
root = BS.bar_stool(location=(x, y, 0), rotation_z=rz, collection=coll, seed=3, handle=False)  # front = local -Y
roots = BS.stools_along_bar(bar_root, collection=coll, seed=1)   # one per M7 stool position, facing the bar
roots = BS.stools_along_bar(positions=[(x, y, heading), ...])     # or M7-style positions without M7 importable
```
- The root is an Empty at floor level under the seat centre. Its children are `.shell`, `.cushion`, `.welts`, `.stitches`, `.base` (the cambric dust cover), `.frame` and `.glides`. All of them sit at identity under the root, so the object-space grain stays at real scale.
- `stools_along_bar` takes M7's heading (local +Y toward the bar) and adds π, because this stool's front is -Y.
  - The grab handle goes on the end stools (`handle_ends=True`), plus every n-th stool if you pass `handle_every=n`.
  - Each stool gets a small offset jitter (±25 mm, ±6°), so the row doesn't look machine-placed, and a random wear level.
- Each stool takes 2 s to build and has about 70k faces. All the subdivision is baked in, so the faces are final.

## What it builds
| part | detail |
|---|---|
| shell | A loft of 150 sections along a squircle plan (n 2.6). The plan widens with height (half width 0.182 → 0.240) and the back leans 9° (`recline_deg`). The full-height back covers ±40°; past that the top drops smoothly down to 50 mm above the deck at the arm tips (118°), and the tips round off. The top edge has a rolled crown with a slight dip at the centre. The wall is 46 mm thick at the back and thins toward the tips. Subdivision is applied at level 2. |
| creases | Real displacement, not bump: vertical pull creases where the inner wall meets the seat (strongest at the back corners), long soft diagonals on the inner back, slight slack near the base outside, bunching folds down the cushion's front waterfall, and soft radial creases in the seat dish. All scale with `wear` and `wrinkle`. |
| cushion | Squircle plan, 24 mm proud at the front. It runs from the shell underside up to a 0.765 crown, with a firm welted top arris and a sitting dish that deepens with wear. |
| welts | 6.4 mm piping cords swept on the final surface (BVH projection): along the outer shoulder of the shell top, round the cushion's top arris, and along the shell's base seam. |
| stitches | Real lock-stitch dashes (about 5.5 mm pitch) in tone-on-tone brown thread: 7 mm below the shell welt, and below the cushion welt. |
| frame | Four 17 mm solid rods splaying from (±0.150, ±0.135) under the seat to (±0.215, ±0.205) on the floor. A squircle under-seat ring with fore-aft straps and mounting tabs. A footring centred 300 mm up, welded through the legs with beads. Domed nylon glides. The powder coat wears through to steel on the front top of the footring. |
| handle | A 19 mm tube hairpin, 150 mm wide, its top at 1.205 m. The uprights follow the back's recline 30 mm behind it, then bend through a 25 mm radius into a bracket off the under-seat ring. |

## Materials
- `m10_leather_<hex>` is semi-aniline tan leather.
  - Grain: a pebble grain (Voronoi distance to edge, about 1.3 mm cells) plus pores. This is the only bump in the piece.
  - Colour: hide mottling, and darker dye along the welts and seams (the `edge` attribute).
  - Burnish (the `wear` attribute): darker, smoother and glossier where hands and legs rub, which is the back's top crown, the arm tips and the cushion's front edge.
  - Finish: a thin satin coat.
  - Dye lot: each stool varies by ±5% value (the `m10_tone` object property).
- `m10_powder_black`: a satin powder coat with orange peel, worn through to steel where its `wear` attribute is set.
- `m10_thread_*`, `m10_nylon`, `m10_cambric`.

## Parameters (`BS.DEFAULTS`)
- `color` `9c6840`.
- Heights: `seat_h` 0.765, `deck_z` 0.70, `shell_bot` 0.652, `back_top` 1.065 (level with the 1.07 bar top, as in 4989), `side_drop`.
- Plan: `half_w_bot`, `half_w_top`, `half_d`, `wrap_deg`, `flat_deg`, `recline_deg`, `squircle`, `thick`.
- Detail: `welt_r` and `stitch_pitch`.
- Frame: `leg_r`, `leg_top`, `leg_foot`, `ring_z`, `ring_r`.
- Handle: `handle`, `handle_top`, `handle_w`.
- `wear` (0–1), `wrinkle` (crease multiplier), `subdiv`.

## Notes for integration (M28)
- **Pitch.** In 4989 the gaps between the stool backs are wider than in M7's default `stool_pitch` of 0.62 m. With this 0.48 m wide back, about 0.68–0.72 m matches the photo better. M28 should set M7's pitch together with M0's 9.4 m length, which gives about 13 stools.
- **Colour.** The leather reads right under the room's warm light (the context views). The studio views look slightly pinker because of their cooler fill, so judge colour in context.
- **Not mine.** The penny strip, back bar and room in the context views are proxies; the bar itself is M7's real module.

## Render cost (4 CPU cores, Cycles, 1000 px wide, 64 spp, denoised)
- Studio views: 22–33 s. Macros with depth of field: 31–66 s.
- Context views with M7's bar and 15 stools: 57–83 s.
- Building the scene with 15 stools: about 30 s.
