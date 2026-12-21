# M15 rope-chairs-drums — woven-cord armchairs and wood drum side tables

The lounge chairs around the hanging fireplace (IMG_4976) and the round wood drum side tables that stand between them
(IMG_4976, also IMG_4975 and IMG_4986). The close-up public photos `ref_public/photos/corgan/TheClubSFO_005` and
`hospitalitysnapshots/AD-SFO1-1589` show the same chairs well and were used for the construction.

The chair is an original piece in the same form language, not a copy of the real product. It is a low, wide solid-wood
lounge chair with these parts:
- one bent horseshoe top rail on four splayed, cigar-turned legs;
- a bent seat ring, and an X of flat stretchers under the seat;
- black braided cord, looped once round the rail at each wrap and laced down to the seat ring in a diamond
  crosshatch, woven over and under where the cords cross;
- a boxed seat cushion and a loose knife-edge back pillow.

## Files
- `main_rope_chairs_drums.py`: the module. It has the builders `rope_armchair()`, `drum_table()` and
  `fireplace_ring()`, and the materials.
- `tools/render_m15.py`: the studio views and the IMG_4976-style vignette.
  - Usage: `/opt/bvenv/bin/python render_m15.py LIBDIR MODULEDIR OUTDIR views res spp`.
  - The views are `front34,rear34,side,front,top,macro_rail,macro_weave,drum,drum_macro,vignette`.
  - The env var `M15_WB` sets the vignette's white balance (default 4300).
- `previews/`:
  - `m15_*.png` are the renders.
  - `compare_4976.jpg` puts the photo crop (chairs and drums round the fireplace) beside the vignette.
  - `compare_005.jpg` puts the public close-up beside the hero views and the macros.
  - `compare_drum.jpg` puts the drum crops from IMG_4976 and IMG_4975 beside the drum renders.

## How to call it
```python
import sys; sys.path[:0] = ["/path/to/sfo_club/lib", "/path/to/contrib/m15-rope-chairs-drums"]
import main_rope_chairs_drums as RC
chair = RC.rope_armchair(location=(x, y, 0), rotation_z=rz, collection=coll, seed=3)   # front faces local -Y
drum  = RC.drum_table(location=(x, y, 0), rotation_z=0.0, collection=coll, seed=1)
chairs, drums = RC.fireplace_ring(center=(9.0, 2.0, 0), radius=1.35, angles_deg=(200, 237, 303, 340), seed=4)
```
- `fireplace_ring` puts the chairs on an arc round a centre, all facing it, with a drum table in each gap. For
  the nook, use M0's fireplace at about (9, 2) and turn the arc toward the open side; M28 should place them on the
  photo.
- Every root is an Empty at floor level:
  - for a chair, under the middle of the seat;
  - for a drum, at its axis.
- The children sit at identity under the root, so object-space mapping and the attribute-based wood grain stay at
  real scale:
  - chair: `.frame`, `.cord`, `.cushion`, `.pillow`;
  - drum: `.body`, `.base`, `.glides`, `.plate`.

## Chair parameters (`CHAIR_DEFAULTS`; all optional, metres)
| param | default | what it does |
|---|---|---|
| `half_w`, `half_d`, `cy` | 0.395, 0.355, 0.035 | half width and half depth of the rail centreline, and the plan centre's y |
| `n_plan` | (2.5, 3.6) | superellipse exponents for the back and the front. A round back, with arms that run forward square |
| `th0` | -48 | where the rail ends at the front posts, in degrees (0 = +x, 90 = the back) |
| `rail_z`, `rail_rise`, `rail_r` | 0.600, 0.012, 0.0165 | top rail height, how much it rises at the back, and its radius (33 mm bent solid wood) |
| `seat_z`, `seat_w`, `seat_h` | 0.320, 0.028, 0.040 | seat ring height and its rounded-rectangle section |
| `leg_angles` | (-48, 50, 130, 228) | where the four legs meet the rail |
| `splay` | 0.11 | the feet sit 11 % further out than the rail |
| `leg_r` | (0.0145, 0.0225, 0.0175) | cigar turning: the radius at the foot, the belly and the top |
| `str_z`, `str_w`, `str_h` | 0.18, 0.024, 0.048 | height and section of the X stretchers |
| `cord_r` | 0.0026 | braided cord radius (5.2 mm cord) |
| `wrap_pitch` | 0.056 | spacing of the loops along the rail (about 30 loops) |
| `lace_k` | 3 | each strand travels this many loop spacings sideways on its way down. 3 gives about 3 rows of diamonds, as in the photos |
| `weave_amp` | 1.0 | over/under depth at the crossings, in cord diameters |
| `cushion_t`, `cushion_inset`, `cushion_front` | 0.115, 0.026, 0.045 | seat cushion thickness, its gap to the lattice, and how far it runs past the ring at the front |
| `pillow`, `pillow_w/h/t`, `pillow_lean` | True, 0.62/0.42/0.17, 22 | the loose back pillow |
| `color`, `pillow_color`, `cord_color` | b3ab9d, aaa498, 0c0c0c | sRGB hex |
| `cord_sides`, `subdiv` | 8, 2 | cord facets and the cushions' render subdivision. Use 6 and 1 for chairs in the background |

`seed` sets per-chair variation: how the pillow leans and turns, how deep the seated dish is, and the tone of each
wood piece. With `seed=None` there is no variation.

## Drum parameters (`DRUM_DEFAULTS`)
| param | default | what it does |
|---|---|---|
| `radius`, `height` | 0.225, 0.50 | drum radius, and the height of the top surface |
| `body_z` | 0.085 | the drum body floats this high on its short black legs (IMG_4976 shows dark legs under it) |
| `staves`, `groove` | 22, 0.7 mm | the vertical coopered staves and the V joint between them |
| `top_t`, `top_round`, `reveal` | 0.024, 0.006, 0.004 | the solid lid, its round-over, and the shadow reveal between the lid and the staves |
| `leg_r`, `leg_inset`, `n_legs` | 0.009, 0.06, 4 | the black steel legs on felt glides |
| `plug` | True | a small turned wood plug in the centre of the top. The real table has a small dark disc there; no logo is modelled |

## What is modelled
- **Frame**: one wood mesh whose grain follows every member. It writes woodcraft's `wc_grain`, `wc_piece`, `wc_end`
  and `wc_dir`, so the lib's grain shader runs along the bent rail and each leg, and the domed rail ends and the leg
  feet show end grain.
  - The top rail is a swept 33 mm round. It runs past the front posts and ends in a dome, and it rises 12 mm at the
    back.
  - The legs are cigar-turned and splayed outward. They run up into the rail, passing through the seat ring.
  - The seat ring is a closed bent ring with a rounded-rectangle section.
  - Two flat stretchers cross in an X under the seat.
- **Cord**: real swept tubes, 5.2 mm, about 30 m in all.
  - At every wrap there is a single loop round the rail, slightly helical so its ends land side by side.
  - Two strands leave the bottom of each loop and run down to the seat ring, one each way, crossing the other family
    to make the diamonds.
  - At every crossing the two cords bow apart along the surface normal by one cord diameter, in a plain-weave
    parity, so the over/under is real geometry. The cords also bow inward by 4 mm under tension.
  - Where two strands meet on the seat ring, there is a loop round the ring.
  - The braid is a shader height field on a UV in metres: 2 × 4 carriers at ±35 degrees, with fibre sheen. The loops
    on the rail carry a `wear` attribute (a slightly polished hand path).
- **Cushions**:
  - The seat cushion is a superellipsoid (a boxed cushion with soft edges). Its plan follows the seat ring and its
    front runs 4.5 cm past it. It has a crown with a seated dish, and a `soil` attribute along the front edge.
  - The pillow is a knife-edge pillow: thick in the middle, a thin seam edge, pinched corners and noise wrinkles. It
    is bent to the curve of the back and leans back onto the lattice.
  - The fabric is an object-space 2×2 basket weave. It blends three planar weaves by the normal, so the top, front and
    side panels all show the weave. It has slub, a heather and sheen.
- **Drum**:
  - 22 coopered staves, each a separate wood piece with vertical grain, its own tone and log, and V joints between
    them.
  - Eased top and bottom arrises.
  - A dark recessed underside, where the stave shell shows its end grain.
  - A 4 mm shadow reveal under a solid lathed lid with a round-over and a turned centre plug.
  - Four black powder-coated legs on felt glides, on a black mounting disc.

## Materials
All of them are new and prefixed `m15_`. Nothing in lib is changed.
- `m15_wood_frame` and `m15_wood_drum` are woodcraft `_wood` presets:
  - the frame is an oiled teak-walnut with a low satin coat;
  - the drum is a darker walnut veneer with a satin lacquer.
- `m15_cord_<hex>`, `m15_weave_<hex>`, `m15_weave_pillow_<hex>`, `m15_powder_black`, `m15_felt`.

## Cost
- Build: about 1.5 s for a chair and 0.05 s for a drum.
  - A chair is about 71k faces: the cord is 55k, the frame 11k, and the cushions 5k cage faces (about 78k after
    render subdivision 2). A drum is 4.4k faces.
  - With `cord_sides=6, subdiv=1`, a chair in the background is about 50k faces.
- Render (4-core CPU, Cycles, OIDN):
  - studio 1000 px at 64 spp: 50 to 80 s;
  - the macros at 1000 px: 2 to 3 min;
  - the vignette, with 4 chairs and 3 drums, 1500 × 1000 at 96 spp: see `previews/` (about 4 min).

## Known limits
- The lattice strands are straight chords between the rail and the seat ring. Near the front posts the pattern is
  clamped, so the last strands fan into the post, as they do on the real chair.
- Plan sizes come from the photos and the seated people in them, with no measured dimension: about ±3 cm.
- The vignette's fireplace, banquette, wood wall and rug are grey stand-ins for M16, M17 and the floor brief.
- Against IMG_4976, the real drums read darker and greyer than the studio render, and their black legs look a little
  taller (about 0.10 m). Pass `body_z=0.10` and a darker `light_color` on `m15_wood_drum` if M28's photo-match asks
  for it. The chair wood and cushions also read greyer in that photo, because of its cooler white balance.
