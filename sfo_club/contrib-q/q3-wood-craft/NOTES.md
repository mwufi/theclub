# Q3 wood-craft: slats, lattice, millwork as real joinery

**Module:** `woodcraft.py` (drop into `lib/`). It imports `materials`, `architecture` and `assets` and doesn't
modify them. It works by swapping builders in at runtime.

```python
import woodcraft as WC
WC.install()            # before ARCH.build_room_measured() and before A.build("desk_workstation"/"credenza_counter")
```
`install(slats=True, lattice=True, millwork=True, bench=True)` points `architecture.slat_wall`,
`architecture.lattice_wall` and `architecture.curved_bench`, plus `assets.BUILDERS["desk_workstation"|"credenza_counter"]`,
at the new builders. It also clears the asset cache. All v1 signatures and return values are kept, and new
keyword params are only additions. The scene hook is `scene/build_scene_q3.py`, which is `build_scene.py` plus
`--woodcraft 1` (default), which calls `WC.install()` after `DECOR.install()`. To merge, add these 3 lines to
build_scene.py.

## What is modelled
**Grain frame per piece.** Every wood face carries mesh attributes. The `wc_*` shaders read them.
- `wc_grain` (corner vec: along grain, across, depth into the board in metres) means grain follows each lattice
  member and each slat. It wraps continuously over the desk's waterfall mitres. Edge banding runs along its
  edge, and the door veneer is sequence-matched across the two doors.
- `wc_piece` (face): each piece gets its own random log, figure and tone. Slats also get a strong slat-to-slat
  tone spread with occasional pale sap slats.
- `wc_end` (face): end grain on cut ends and mitres. It is darker, rougher, has open pores, and almost no coat
  builds up on it.
- `wc_dir` (face): the grain direction drives **anisotropic** specular along the grain (chatoyance).
- Finish: **satin lacquer** as a Principled *coat* layer (roughness 0.22–0.34) with a faint orange-peel and
  pore dimples in the coat normal.

**Slat wall** (`slat_wall`): real veneered-MDF slats with 1.5 mm rounded front arrises and square backs.
- Cut ends have a 0.5 mm sanded ease. On the ends, the **0.6 mm veneer rim wraps front and sides** and the
  **MDF core** (`wc_mdf`) shows. There's no veneer on the back.
- Factory panels of 10 slats each have their own joint height (±6 mm stagger around `joint_z`, 3 mm gap).
- Each slat has a ±0.35° twist and up to 0.4 mm proud offset, so reflections break up like on a real wall.
- Behind the slats is black needle-punched PET **acoustic felt** (`wc_felt_black`): near-black albedo, soft
  sheen and fibre-scale bump.

**Lattice** (`lattice_wall`): same seeded pattern as `architecture.lattice_pattern`, but jointed:
- Collinear pieces are merged into continuous members.
- **Half-laps** where members cross. The front layer goes to stiles, then rails, then longer diagonals.
- **Mitres** on the bisector where two members end at one point, e.g. a V of two diagonals.
- **Scribed butt (T) joints** where a member ends on another.
- Joints are cut with Manifold booleans (falls back to Exact), have a 0.3 mm hairline, and are then eased
  (1.8 mm, 3 segments). No overlapping volumes and no z-fighting.
- All members sit flush (they used to step 3–6 mm) and are one object, `<name>.members`. The root Empty and
  the `<name>.moss` triangles are unchanged.
- Root also stores `sfo_moss_triangles` (u,z flat list) for Q4.

**Desk** (`desk_workstation`, `waterfall=True` default):
- Top and full-depth leg panels are **45° mitred** with a 0.3 mm seam. The grain is one leaf wrapping up the
  leg, across the top and down the other leg.
- Long edges are **edge-banded**: horizontal on the top, vertical on the legs.
- The legs float 3 mm on hidden glides, which gives a shadow line.
- An 18 mm modesty panel is recessed 40 mm, with a 4 mm black **shadow-gap reveal** under the top.
- Grommet as in v1. `waterfall=False` gives the v1-style inset legs, banded.

**Credenza** (`credenza_counter`, v1 params):
- Panels have **banded front edges**. Doors are banded on all 4 edges, with **3 mm reveals**, and the angled
  end door is included.
- The bay sides have **32 mm-system shelf-pin holes** (5 mm). The adjustable shelves sit on chrome pins with
  2 mm side clearance, set back 10 mm.
- Vertical rift-oak doors are sequence-matched.
- Quartz top is eased 3 mm. Toe kick, pull, lock and waste flap are as in v1.

**Bench plinth** (`curved_bench`): same geometry as v1. The oak is laid as **vertical veneer leaves (16 cm)
continuously round the curve**, with each leaf its own flitch tone, as in IMG_4974.

## Colour calibration
I set the albedos so that renders through the current pipeline (exposure 1.4, WB 3500 K, tint −12, photo-look
off) match the median wood colour in the photos:
- lattice 4965: median 0.58/0.40/0.28 against the photo's 0.53/0.36/0.25 (v1 was 0.66/0.45/0.33). What's left is mostly the grazer lighting
- slats 4974: more yellow
- desk 4970: darker, browner, with more visible straight grain
- credenza 4973: unchanged hue

The `wc_*` materials expose `param:*`-style Value/RGB nodes (light_color, dark_color, roughness, coat,
coat_roughness, anisotropy, piece_variation) for tweaking.

## Cost
- Build time is about 1 s for the whole room. The booleans for ~40 lattice members take about 0.3 s.
- Geometry for the whole room is about 17 k slat verts and about 3.9 k lattice verts. These are real
  vertices, with no render-time modifiers.
- Render time at 1024 px / 40 spp is 225–260 s per view on 4 cores, the same as v1.

## Recommended final settings
These matter for the wood:
- Cycles path guiding on and light tree on.
- **Filter Glossy 0.5** (the anisotropic coat on many slats gives fireflies otherwise).
- At least 128 spp with OIDN (albedo+normal).
- Coat roughness stays ≥ 0.2, so no caustic clamping is needed. Clamp indirect at 10.

## Files
- `woodcraft.py`: the module
- `build_scene_q3.py`: scene builder with the hook
- `tools/wc_lookdev.py`: close-up lookdev scene; `WC_LEGACY=1` renders v1
- `tools/wc_compare.py`: photo | before | after sheets
- `previews/compare_49xx.jpg`: photo | v1 | Q3 in the current room, cams 4965/4974/4973/4970, 1024 px 40 spp
- `previews/lookdev_*.png`: joint and macro close-ups in a neutral lookdev rig. These are over-bright AgX and show the geometry only (the lattice is one colour step before final)
- `previews/render_49xx.png`: the after renders

## Known limits / next
- The 4970 camera is still off (a known scene issue), so the desk comparison is at a different angle.
- Moss panels are still the v1 boxes. Q4 can replace them using `sfo_moss_triangles`.
- Wood colour depends on the final Q2 lighting. Re-check the medians once Q2 lands.
