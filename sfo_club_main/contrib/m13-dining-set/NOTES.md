# M13 dining-set: marble pedestal tables, green dining chairs, tent cards

The round white marble pedestal tables (dining in IMG_4986, bistro in IMG_4996), the green upholstered dining side
chairs with slim black legs (IMG_4986), and the small table tent cards. Shape and colour were also checked against
the public photos `ref_public/photos/corgan/TheClubSFO_006` (a bistro table with two green chairs, in neutral light)
and `TheClubSFO_001` (bistro tables by the banquette).

The chair is an ORIGINAL design in the same spirit: an upholstered shell with a tall rounded back that sweeps down
through low wings into the seat, a loose seat pad, and four splayed rod legs. It copies no product. The card copy and
its code panel are invented: the code is a grid of random modules, not a readable code.

## Files
- `main_dining_set.py`: the module (builders, materials, geometry).
- `tools/render_m13.py`: the studio views and vignettes.
  Usage: `/opt/bvenv/bin/python render_m13.py LIBDIR MODULEDIR OUTDIR views res spp`. The views are `hero`,
  `chair34`, `chair_side`, `chair_rear`, `chair_front`, `table_bistro`, `table_bronze`, `macro_edge`, `macro_card`,
  `macro_leg`, `vig006`, `vig4986` and `vig4996`.
- `tools/compare_m13.py`: builds the comparison sheets (run it with system python3 and PIL).
- `previews/`
  - `m13_*.png`: the renders.
  - `hero_sheet.jpg`: the set, the table edge, the card and the leg, close up.
  - `compare_4986.jpg`, `compare_006.jpg`, `compare_4996.jpg`, `compare_001.jpg`: a photo crop beside the
    matching render.

## How to call it
```python
import sys; sys.path[:0] = ["/path/to/sfo_club/lib", "/path/to/contrib/m13-dining-set"]
import main_dining_set as DS
DS.marble_table(location=(x, y, 0), rotation_z=0, collection=coll, seed=3, kind="bistro")  # "dining" | "small"
DS.dining_chair(location=(x, y, 0), rotation_z=rz, collection=coll, seed=7)                # front = local -Y
DS.tent_card(location=(x, y, 0.75), rotation_z=rz, collection=coll, seed=1, number=12)    # stands on a table top
DS.table_set(center=(x, y), rotation_z=0, kind="dining", n_chairs=4, collection=coll, seed=5)
```
- Every builder returns an Empty root. The parts are its children, at identity, so the object-space materials stay
  at real scale.
- The roots of the table and the chair sit on the floor. The card's root sits where its feet touch the table top.
- `table_set` places the table, then the chairs: they face in, are pulled out a little and turned a little at random
  (`jitter` scales this, 0 to 1). Then it stands a card on the table. It returns the table root.
  `root["m13_parts"]` lists the names of the chair and card roots, so M28 can move the chairs on their own.
  Table roots also carry `m13_top_z` and `m13_radius`.

## Parameters
**marble_table(kind=...)**

| kind | diameter | base disc | column |
|---|---|---|---|
| `bistro` | 0.76 | ⌀0.47 | ⌀76 mm |
| `dining` | 1.07 | ⌀0.60 | ⌀90 mm |
| `small` | 0.61 | ⌀0.43 | ⌀70 mm |

Any of these can be overridden:
- `diameter`, `thickness` (0.030), `height` (0.75), `base_r`, `plate_r`, `col_r`;
- `ease_top` / `ease_bot`: the radius of the eased edge on the top and bottom arris (5 mm / 3 mm);
- `finish`: `polished` (crisp reflections, as in 006) or `honed` (soft, as in 4996);
- `base_finish`: `black` (satin powder coat) or `bronze` (oil-rubbed);
- `wear` (0 to 1): how many etched glass rings and scratches;
- `seg` (160): the slab's lathe segments.

**dining_chair**: see `CHAIR_DEFAULTS`. The main ones:
- `color` (`737c2c`);
- `seat_h` 0.465, `back_h` 0.815, `arm_mid` 0.575 (the wing height at the side);
- `arm_end` 132 deg: where the wing meets the seat front;
- `a0` / `a1`: the half width at the base / at the top of the back;
- `recline` 0.17 m/m;
- `t_top` / `t_deck` / `t_front`: the shell thickness at the top, at the deck and at the seat-front lip;
- `pad` and `crown`: the seat pad;
- `leg_r0` / `leg_r1` (10.5 / 7 mm): leg radius at the top / at the foot;
- `leg_top`: where the legs leave the mounting plate;
- `foot_x` / `foot_yf` / `foot_yb`: the foot positions, which set the splay;
- `wrinkle`, `soil` (0 to 1);
- `subdiv` (2; use 1 for chairs in the background).

With a `seed`, each chair gets its own soil, wrinkles and pad crown.

**tent_card**:
- `width` 0.095, `height` 0.115 (the slant length of a panel), `splay` 16 deg (each panel off vertical);
- `thickness` 0.4 mm, `bow` 1.2 mm;
- `color` (`b9a27c`, kraft);
- `front_lines`: two short lines of copy;
- `number`: the table number on the back (taken from the seed if not given);
- `code` (True): the invented code panel.

## What is modelled
- **Table top.** A lathed slab:
  - a flat top, then an eased top arris (5 mm radius, 7 segments), a straight edge band, and an eased bottom arris
    (3 mm);
  - the underside uses a separate sawn-and-honed material, with faint saw arcs.
- **Under the top.**
  - A 6 mm steel mounting plate with an eased rim, and four countersunk zinc screws.
  - A turned hub that steps down to the column.
- **Column and base.**
  - A round column with a turned top collar, and a flared foot collar that runs into the base.
  - A cast disc base: eased rims (4 to 5 mm), a low cone rising to the column, and a recessed underside.
  - The base stands on four zinc levellers with felt pads, so it floats 5 mm off the floor.
- **Chair shell.**
  - About 150 closed sections lofted round the seat. Each section runs:
    - the underside, with a black cambric dust cover;
    - a rolled under-edge;
    - the outer wall;
    - a sewn seam groove just under the top;
    - the rolled top edge;
    - the inner wall, with a lumbar crown;
    - a fillet into the deck.
  - The top line is flat across the back. It falls through the wings on a curve tuned to pass `arm_mid` at the side,
    and becomes a rolled front lip, flush with the pad.
  - The plan is a superellipse that goes from round at the back to squarer at the front.
  - It is a Catmull-Clark cage at render level 2.
- **Seat pad.**
  - It follows the inner wall.
  - The top is crowned, with a shallow seated dish and small wrinkles.
  - The boxing edge is rounded.
  - A self-welt (2.8 mm cord) runs along the exposed front, with ends that taper into the shell.
- **Chair frame.**
  - A rounded-rectangle mounting plate, held by four screws.
  - Four tapered rod legs (21 mm to 14 mm across), welded into flared sockets and splayed to the corners.
  - Domed nylon glides.
- **Tent card.**
  - One 0.4 mm sheet (solidify), folded over a 1.6 mm radius, with each panel bowed by about 1 mm.
  - The print is ink geometry, 0.1 mm proud of the paper:
    - front: the line "order from your seat", a 21×21 code panel of random modules with three corner squares, the
      line "scan with your phone camera", and a thin printed frame;
    - back: the word "table" and the table number.
  - The text is Blender's built-in font, converted to mesh.

## Materials
All are new and prefixed `m13_`. Nothing in lib is changed. They are built with lib's `materials.T` node DSL.
- `m13_marble_polished` / `_honed` / `_underside`:
  - **Body.** A white body with soft grey clouding.
  - **Veins.** Two families of feathered primary veins: a thin core inside a soft halo, fading in and out along the
    run. Plus diagonal hairline veins.
  - **Grain.** Calcite grain jitter at about 1 mm.
  - **Translucency.** Subsurface scattering (4 mm), so the eased edge glows a little.
  - **Per-table variation.** Object Info > Random sets the slab's offset and orientation, so no two tables match.
  - **Wear, top face only.** Etched glass rings (26 to 40 mm radius, duller and faintly lighter) and fine scratches.
- `m13_powder_black`: a satin powder coat with orange peel.
- `m13_bronze`: an oil-rubbed patina, rubbed back to warm metal on convex edges (Pointiness).
- `m13_zinc`, `m13_felt`, `m13_nylon`.
- `m13_wool_<hex>`: a tight melange wool mapped by UV in metres. It has:
  - a 2/2 basket-weave height field;
  - three fibre tones and rare dark fibres;
  - fuzz;
  - sheen;
  - a `soil` attribute: the top of the back and the seat front go darker and flatter.
- `m13_cambric`, `m13_kraft_<hex>` (fibre flecks, mottling, slight translucency), `m13_ink`.

**Colour.** Balanced against the white wall in IMG_4986, the chair cloth reads about sRGB (117, 128, 78). The
neutral photo 006 shows a deeper yellow-olive. The default `737c2c` matches 006 under the neutral vignette light.

## Cost
- **Build.** A chair takes about 0.06 s; it is 8k cage faces, or 94k at render level 2. A table takes about 0.5 s
  the first time (most of that is building the materials), and is 6.4k faces. A card takes 0.02 s and 2.2k faces.
- **Render** (4-core CPU, Cycles, OIDN):
  - studio views at 800 px and 48 spp: 25 to 85 s;
  - `vig006` (one set) and `vig4996`, at 1200x900 and 64 spp: about 2 min each;
  - `vig4986` (4 sets, 13 chairs): about 4 min.

## Known limits
- The table heights are 0.75 for every kind. The bistro tables by the banquette (4996) might be a little lower:
  pass `height=` once M0 or M28 knows.
- The 4986 dining table may be larger than 1.07 m. The people round it suggest 1.07 to 1.2 m: pass `diameter=`.
- The chair cloth reads smooth at room distance. It has no channel or tufting, which matches the photos.
- The vignettes use stand-ins for the floor, the walls, the counter, the banquette, the mural and the tan tub chairs.
  Those belong to other briefs.
