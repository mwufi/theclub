# M2: coffered wood ceiling over the bar zone

Reference photos: IMG_4987, 4988, 4989, 4990 (and 4985 at the back).
Module: `main_coffered_ceiling.py` (it needs `materials`, `woodcraft` and `lighting` from `/mnt/project-files/sfo_club/lib`
on `sys.path`; nothing in lib/ is edited).

## What it builds
I read the photos as cabinet joinery. Every part is real geometry with eased 1.2 mm arrises, and the grain frame of
every board comes from `woodcraft.Joinery`.

| part | geometry | material |
|---|---|---|
| coffer walls | 19 mm boards, z0 up to the lid, with 45° mitred corners and the grain running continuously round the 4 sides (horizontal) | `m2_coffer_fir`: vertical-grain fir, orange satin |
| step ledge | a 19 mm board on the wall top that projects 58 mm into the coffer (the thin bright band under the glow line in 4988) | fir |
| lip | a 12 mm upstand, 20 mm tall, on the ledge's inner edge that hides the tape from steep views | fir |
| LED | an anodised U channel against the wall at the back of the cove, tilted 30° toward the centre. It holds a white PCB tape with 5050 SMD dots at 60/m, modelled and emissive. The dots show from shallow angles, as on the far coffers in 4988 | `m2_led_dot` (2400 K, kept out of light sampling) |
| lid | 85 mm above the ledge. It is laid in book-matched leaves ~0.32 m wide, with grain along the coffer's long side and every other leaf mirrored about the joint | `m2_coffer_cherry` |
| beam soffit strip | a ~68 mm wood strip between two coffers. Strips along x run through the crossings; strips along y butt into them | fir |
| black reveals | 22 mm shadow gaps on both sides of every strip, 28 mm deep down to a black backer. They outline each coffer opening (the black double lines in 4988 and 4990) | `m2_reveal_black` |
| fascia | the thick wood-wrapped edge of the field: a 0.34 m soffit board (mitred picture frame), then a vertical face up to the white ceiling. The face is laid in sequence-matched vertical-grain leaves ~0.46 m wide with hairline joints and mitred outside corners. A black 20 mm shadow gap separates it from the ceiling, and a 22 mm reveal separates it from the first coffers | fir |
| services | round speakers in ~18% of the lids (charcoal trim ring, perforated black grille); concealed sprinkler cover plates in ~22% of the lids; black pendant sprinklers (escutcheon, body, frame arms, red bulb, deflector) at ~25% of the beam crossings | various `m2_*` |
| column cells | a cell that a column passes through becomes a flat veneered panel with a picture-framed opening and a black reveal lining, so the column dies into a shadow gap (4990). `column_stubs=True` adds a plain dark box for previews; M4 builds the real columns | fir |
| light | one hidden `lighting.led_cove` per coffer: area lights on the ledge behind the lip, aimed 35° inward. 450 lm/m at 2400 K. This gives the lid's bright rim and the darker middle seen in the photos | |

## Call
```python
import sys; sys.path[:0] = ["/mnt/project-files/sfo_club/lib", "<this folder>"]
import main_coffered_ceiling as CC
root = CC.coffered_ceiling(location=(-7.0, 9.0, 0.0), rotation_z=0.0, collection=None, seed=7,
                           nx=4, ny=9, pitch=(2.15, 1.15), bond="running", z0=3.0, ceiling_z=3.45,
                           fascia_sides="SNWE", column_cells=[(1, 4)])
CC.coffer_lights(root)        # -> the area lights (already built)
```
`location` is the plan centre of the field at floor level, and heights are absolute. All parts are parented to the
returned root Empty (4 joined meshes plus one light Empty per coffer). On a 4x9 running-bond field the build takes about
3 s and makes 39 coffers and 436 area lights.

Key parameters (defaults in brackets):
- Grid and heights: `nx, ny`, `pitch` [2.15, 1.15], `bond` ['running': odd rows shifted half a pitch along x, so the
  y beams are staggered and meet the continuous x beams in T joints, with half coffers at the row ends; 'stack' gives an
  aligned grid], `z0` beam underside [3.0], `ceiling_z` [3.45]. Column cells are (i, j) with i counted within row j.
- Coffer profile: `wall_h` [0.32], `step_w` [0.058], `step_h` [0.085], `lip_h` [0.02].
- Beams and reveals: `beam_w` [0.15], `reveal` [0.022], `reveal_depth` [0.028].
- Veneer: `leaf_w` [0.32], `fascia_leaf_w` [0.46].
- Fascia: `fascia`, `fascia_sides` (any of 'SNWE'; a side without fascia ends in a plain end strip),
  `fascia_soffit_w` [0.34], `shadow_gap` [0.02].
- Columns: `column_cells`, `column_size` [0.8], `column_stubs`.
- Services: `speakers`, `plates`, `pendants` (fractions).
- LED: `led`, `led_dots`, `lights`, `led_lm_per_m` [450], `led_kelvin` [2400], `led_tilt` [30].
- Materials: `wood`, `lid_wood`.

M0's plan measured the coffers as running bond, about 2.15 x 1.15 m, and those are now the defaults. M28 still has to
set nx and ny, z0, ceiling_z, the rotation, and which sides have a fascia from plan.json. The bar side
meets M8's curved neon soffit, so that side should probably have `fascia_sides` without it.

## Look settings used for the previews
AgX Base Contrast, exposure 1.3, white balance 4500 K with tint -12 (in Blender 5.3 a higher temperature gives a
warmer image; the photos read orange, not neutral). World fill 0.05, plus one dim 3000 K floor-bounce area light
(40 W) standing in for the room. The white ceiling, floor and column in the previews are stubs (`context_stub`, and
`column_stubs`); they are not part of the element.

## Render cost
CPU Cycles, 4 cores, light tree + path guiding, OIDN:
- 1200x900 at 64 spp: about 6 to 11 min per view (the hero is the slowest because the cove lighting fills the frame).
- 800x600 at 32 spp: about 1.5 to 2.5 min.

The 492 small area lights are the cost driver. For far-away views, `lights=False` on part of the field plus one
emissive strip would be cheaper.

## Previews (`previews/`)
- `compare_hero_4988.jpg`: a crop of the 4988 photo next to the hero close-up up at a beam crossing.
- `compare_wide_4988.jpg`: 4988 next to a similar wide view, with the fascia at upper left and the field receding.
- `compare_column_4990.jpg`: 4990 next to the column cell and fascia.
- `macro_sheet.jpg`: the mitred wall corner, ledge and lip from below, next to a cutaway view into the cove showing the
  channel, the PCB and the individual SMD dots.
- The raw renders are `m2_*.png`.

## Known gaps / next
- The field outline and heights are still estimates. The macro and LED close-ups (`m2_macro`, `m2_leds`) were rendered
  on the earlier square grid; the joinery they show is unchanged.
- The bar-side edge meets M8's curved neon soffit. That junction belongs to M8 and M28, so the default here builds a
  fascia on all 4 sides.
- The photos show the walls slightly more saturated and darker against a brighter lid rim. M25's calibrated rig and
  the real room's bounce should close that gap; I tuned the previews by eye only.
- Against the photos, the lid middles and walls render a little brighter and more saturated than the real ones (the real lids are darker in the centre). Pull exposure down about 0.3 EV, or drop `led_lm_per_m` to ~380, once M25's rig is in.
- In 4990 the column may sit under a beam crossing rather than inside a cell. If M0 confirms that, column_cells should become a crossing option.
- The wide 4989 context view was not rendered at final quality (the worker restarted); `tools/render_m2.py --views context` makes it.
- The fascia face is lit only by the stub ambient in the previews. In the room, the star field and the downlights
  light it.

## Tools
- `tools/render_m2.py`: builds a 6x7 field plus context stubs and renders the named views
  (4x9 running bond; `--views hero,match4988,column,macro,leds,context --res 1200 --samples 64 --exposure 1.3 --wb 4500`; floor bounce
  via the `M2_BOUNCE` environment variable). Set `SFO_LIB` to the lib folder if it isn't `./lib`.
- `tools/compare_m2.py`: makes the photo | render sheets (system python3 with PIL).
