# M1 star-ceiling: the perforated "star" ovals

Module: `main_star_ceiling.py` (needs the SFO library `lib/` on `sys.path` for `materials` and `lighting`;
it falls back to simple materials without it). Nothing in `lib/` is edited.

## What I read in the photos (full-resolution crops of 4979, 4983 and 4986)
- **Most holes are not open.** Each one frames a polished disc set about 1 cm behind the panel. The disc is a bit off
  centre and tilted, so every hole shows a cream "star" with a dark parallax crescent on one side. Some discs pick
  up red reflections from the room (4979 crop). A few holes read black. That is why the field sparkles instead of
  glowing evenly. I modelled the discs as mirror metal with a faint warm luminous sheen (`disc_glow`). That
  reproduces the uniform cream stars of the night shot (4983) and still catches room colour. The minority of open
  holes (7%) look onto a dim warm plenum.
- **The field is not flat.** It is flat in the middle and rolls down about 0.22 m over the last metre to the rim
  (the hole ellipses squash near the edge in 4986/4979). So the edge panels are curved, and they are cut to the
  ellipse.
- **Rim.** The field edge tucks in above a white drywall lip. An LED tape on top of the lip washes the rolled edge
  from below: that gives the bright line plus the silvery band on the outer panels. Under and outside the lip there
  is a flat white soffit (~3.2 m) with a black shadow-gap reveal about 0.5 m out (4986 right side).
- **Holes.** These are 15 to 52 mm, mostly about 48 mm. They sit in groups of 1 to 7 that almost touch, and the
  density drifts in soft bands.
- **Joints.** 1.2 m panels; the joints read as hair-lines.
- **Devices.** Speakers (white trim ring, dark grille), concealed sprinkler plates (a flush disc in a dark ring),
  low smoke detectors, and wireless access points.
- **2nd oval.** It has a white elliptical drum hanging below the field, with an up-light in its top reveal, and
  canopies under it for the chandelier (M24).

## Builders
```python
import sys; sys.path[:0] = ["<sfo_club>/lib", "<this folder>"]
import main_star_ceiling as SC
big, small, soffit = SC.build_main_ovals(collection)            # both ovals + the soffit plane, provisional layout
root = SC.star_oval(location=(1, 6.6, 0), rotation_z=0, collection=coll, seed=11, a=7.4, b=4.7)   # one oval
SC.soffit_plane(outline_xy, 3.2, cutouts=[big, small], collection=coll)   # flat ceiling with the oval openings
holes = SC.hole_layout(a, b, seed=1, group_rate=95)              # pattern only (pure python), [(x, y, d, group)]
```
`star_oval` children (local frame: centre of the ellipse, +x = major axis):

| object | what |
|---|---|
| `.field` | curved 1.5 mm panels with every hole a real bore (CDT per panel, no booleans). It has analytic custom normals, so the long CDT triangles do not facet. Face attr `m1_panel` gives the per-panel tone. |
| `.joints` | dark carrier strips over the 3 mm reveals, so no light leaks between panels |
| `.mirrors` | one disc per mirrored hole (face attr `m1_disc` gives per-disc haze and brightness) |
| `.plenum`, `.plenum_skirt` | dim warm emissive plenum 0.22 m up (`param:glow`) and a black skirt |
| `.fixtures.*` | speakers, sprinklers, detectors and access points (the speaker and sprinkler plates sit in real cut-outs) |
| `.rim` | lip (with the back of the cove pocket), flat soffit ring and the black shadow gap |
| `.cove`, `.cove_tape` | LED area lights on the lip top, aimed up and inward, plus the visible tape (no light sampling) |
| `.drum`, `.drum_canopies`, `.drum_cove` | only when `drum=(cx, cy, da, db)` is given |

Root custom props: `m1_holes`, `m1_mirrors`, `m1_open_holes`, `m1_panels`, `m1_fixtures`, `m1_a`, `m1_b`, `m1_z_edge`,
`m1_z_soffit`, `m1_s_outer`, and `m1_canopies` (flat xyz list in the local frame: hang the M24 chandelier there).

Main parameters (defaults): `a, b`; `z_field` 3.62; `edge_w` 1.0 / `edge_drop` 0.22 / `edge_pow` 2 / `dome` 0.03
(the roll-down); `panel` (1.2, 1.2), `panel_angle`, `reveal` 0.003; `hole_kw` (see `hole_layout`: `group_rate` 95/m²,
`group_mean` 2.7, `d_min` 0.015, `d_max` 0.052, `density_power`, `floor_density`, `drift_deg`); `mirror_frac` 0.93,
`mirror_gap`, `mirror_tilt_deg` 6, `disc_scale`, `disc_offset` 0.35, `disc_glow` 1.0; `plenum_glow` 0.25;
`fixture_counts` (dict); `z_soffit` 3.2, `lip_s`, `lip_over` -0.07, `gap_s`, `s_outer`; `cove_lm_per_m` 1000 at
2700 K, `cove_tilt_deg` 50; `drum`, `drum_depth`, `drum_lm_per_m`, `canopies`.

The layout is provisional (from README.md, nudged so the two rims don't overlap): big oval at (1.0, 6.6), 7.4 x 4.7 m;
2nd oval at (-3.0, 14.7), 4.0 x 2.2 m, with the drum at local (-0.9, -0.2), 1.05 x 0.62 m. Override with M0's
plan through `build_main_ovals(big={...}, small={...})`.

## Cost
- Build: both ovals take about 4 s. The result is about 780k faces, with 9.9k + 2.3k holes, 36 fixtures and 124 panels.
- Render (4 CPU cores, Cycles with light tree and path guiding, OIDN): 1000 px at 64 spp takes about 3 min per view.
  480 px at 16 spp takes about 12 s.
- Look settings used for the previews: AgX, exposure 1.4, white balance 3100 K.

## Files
- `main_star_ceiling.py`: the module
- `tools/render_m1.py`: the preview room (floor, walls, olive chairs, tables, people so the discs have something to
  reflect) and its cameras. `tools/compare_m1.py` makes the photo | render sheets.
- `renders/render_*.png` (1000 px) and `previews/compare_*.jpg`
- `preview_scene.blend`: the preview scene

## Known gaps / for the integrator
- The preview room is a stand-in, so the overall exposure and the reflections in the discs will change in M28's
  room. Tune `disc_glow`, `plenum_glow` and `cove_lm_per_m` there.
- Discs are flat polygons (8 to 12 sides). Close macro shots would want rounder discs.
- The flat soffit ring of each oval stops at `s_outer`. `soffit_plane` fills the rest; M3 owns the other ceilings.
