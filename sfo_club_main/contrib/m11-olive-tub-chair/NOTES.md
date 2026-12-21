# M11 olive-tub-chair — the olive swivel tub chair

The olive-green swivel lounge chair from IMG_4975 (rear view, by the drum tables on the green rug), IMG_4986 (front
and side views) and IMG_4983. It is an original piece in the same form language: one upholstered shell whose tall,
tapered back runs into the arms, a tight T-cushion, and a black 4-star swivel base on glides.

## Files
- `main_olive_tub_chair.py`: the module, with builders `olive_tub_chair()` and `chair_group()`, and the
  materials.
- `tools/render_m11.py`: the studio views and the room vignette.
  Usage: `/opt/bvenv/bin/python render_m11.py LIBDIR MODULEDIR OUTDIR views res spp`, where views are
  `front34,rear34,side,front,top,macro_nose,macro_seat,macro_base,vignette`. The env var `M11_WB` sets the
  vignette's white balance (default 4300).
- `previews/`
  - `m11_*.png`: the renders.
  - `compare_4986.jpg`: the photo crop beside the hero front and side views.
  - `compare_4975.jpg`: the photo crop (chairs from behind, round the drum table on the rug) beside the rear view and
    the vignette.

## How to call it
```python
import sys; sys.path[:0] = ["/path/to/sfo_club/lib", "/path/to/contrib/m11-olive-tub-chair"]
import main_olive_tub_chair as OTC
root = OTC.olive_tub_chair(location=(x, y, 0), rotation_z=rz, collection=coll, seed=7)   # front faces local -Y
OTC.chair_group(center=(x, y, 0), radius=0.95, n=4, start_angle=0.3, seed=5)  # around a drum table, all facing in
```
The root is an Empty at floor level under the column. Its children are:
- `.swivel`, an Empty that carries the shell, cushion and welts. Rotate it to swivel the seat while the base stays
  put.
- `.base`, the powder-coated hub, column, housing and legs.
- `.glides`, the nylon glides, the mounting plate and the screws.

Every part sits at identity under its parent, so the object-space and UV mappings stay at real scale.

## Parameters
All of them are optional keyword arguments. Lengths are in metres.

| param | default | what it does |
|---|---|---|
| `color` | `6b7248` | the cloth colour, as sRGB hex |
| `seat_h` | 0.445 | top of the cushion crown |
| `back_h` | 0.88 | top of the back |
| `arm_h` / `arm_front_h` | 0.665 / 0.605 | arm top where it leaves the back, and just before the nose |
| `zb` / `deck` | 0.275 / 0.335 | shell underside / the upholstered deck under the cushion |
| `a0` / `a1` | 0.28 / 0.39 | half width at the underside / at the top of the back (the taper seen from behind) |
| `b_back` / `b_front` | 0.30 / 0.315 | half depth |
| `recline` | 0.10 | lean of the back, in metres per metre of height |
| `n_back` / `n_front` | 2.35 / 6.0 | superellipse plan exponents: a round tub at the back, square shoulders at the front |
| `back_flat`, `arm_end`, `nose` | 32, 138, 14 (degrees around the tub) | the flat top of the back, where the arm ends, and the length of the nose drop |
| `t_top` / `t_deck` | 0.062 / 0.045 | wall thickness at the top edge / at the deck |
| `lumbar` | 0.018 | crown of the inside back |
| `crown` / `sag` | 0.012 / 0.006 | cushion crown, and the seated dish |
| `welt_r` | 0.0035 | welt cord radius |
| `swivel` | 0 | seat rotation, in radians |
| `wrinkle` | 0.0016 | upholstery wrinkle amplitude |
| `soil` | 0.5 | 0 to 1: crushed and darkened pile where people touch the chair |
| `subdiv` | 2 | render subdivision. Use 1 for chairs in the background. |
| `leg_r`, `hub_z` | 0.365, 0.115 | base spread and hub height |

`seed` sets per-chair variation: a swivel jitter of ±6 degrees, how deep the seated dish is, how soiled and wrinkled
the cloth is, and ±4 mm of seat height. With `seed=None` there is no variation.

## What is modelled
- **Shell**: a Catmull-Clark cage lofted through about 150 stations around the tub (denser at the back corners and
  the arm noses). Each station is a closed section:
  - the underside: a flat black cambric dust cover, with the cloth wrapping 3 cm under;
  - a rounded under-edge, so that from behind the base reads narrow (the trapezoid in IMG_4975);
  - the outer face, which flares wider and leans back as it rises;
  - a sewn seam groove just below the top edge, where the outside and inside panels meet;
  - a rolled top edge;
  - the inner face, with a lumbar crown;
  - a fillet into the deck.

  The plan is a superellipse whose exponent goes from 2.35 at the back to 6 at the front, so the arms come forward
  square, as in IMG_4986. The top line is flat across the back, falls smoothly into the arms, slopes gently forward
  and drops through a rounded nose onto the apron under the cushion. Smooth noise adds 1 to 2 mm wrinkles where the
  inside wall meets the deck and on the noses.
- **Cushion**: a T-cushion that fills the whole well, so the arm noses never poke through it.
  - The top and bottom are Coons-patch grids bounded by the real outline: the inner wall from nose to nose, plus the
    front edge.
  - The boxing band has support loops, so it keeps a tailored edge after subdivision.
  - The top has a crown and a seated dish.
  - Self-welt cords, 3.5 mm thick, run along the free edges (the front and front corners). Their ends taper into the
    arm.
- **Base**: lathed hub, column, swivel housing and mounting plate, with 4 pan-head screws. Four tapered
  squircle-section legs, with slightly crowned tops and rounded tips. Domed nylon glides.

## Materials
All of them are new and prefixed `m11_`. Nothing in lib is changed.
- `m11_boucle_<hex>`: the upholstery, mapped by UV in metres, so the weave is the same size everywhere. The shell UV
  runs around the tub and down the section; the cushion uses its plan on the top and the boxing band's arc length on
  the sides. The material has:
  - a 1.8 mm plain-weave height field and boucle loops (Voronoi edge distance, 2.2 mm), plus a fine fuzz;
  - a three-ply heather with sparse light flecks, and large-scale mottling;
  - a per-panel nap difference between the inside and outside panels (`panel` attribute);
  - sheen;
  - a `soil` attribute: the pile is crushed and darker where hands, legs and heads rest (arm tops toward the nose,
    the noses, the top of the back, the front of the cushion).
- `m11_cambric`, `m11_powder_black` (fine orange-peel satin powder coat), `m11_nylon_glide`, `m11_zinc`.

**Colour.** The photos are lit by warm light of about 3000 K. Balanced against the white buffet wall in IMG_4986, the
cloth measures about sRGB (84, 81, 65). The default `6b7248` is that olive, nudged a little toward green so it reads
as the olive the eye sees in the room. Under the warm vignette light with WB 4300 K it matches the photo's look.

## Cost
- Build: about 0.4 s per chair. About 14k cage faces, or about 120k faces at render subdivision 2. Use `subdiv=1`
  for distant chairs.
- Render (4-core CPU, Cycles, OIDN):
  - studio 1000 px at 64 spp: 50 to 80 s;
  - macros 800 px at 64 spp: about 60 s;
  - the vignette with 6 chairs, 1330x1000 at 96 spp: about 3 min.

## Known limits
- From the side, the cushion's front corners sit about 4 cm in front of the arm noses (a T-cushion). In the photos
  the real chair may be a little more flush.
- At the front corners of the cushion, where it meets the arm nose, there is a small pull crease. It is real on many
  chairs, but it is not tuned.
- The drum table and rug in the vignette are stand-ins for M15 and the floor brief.
