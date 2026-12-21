# M12 leather-club-chairs

The leather lounge seating of the SFO Club main room:
- **Club chairs**: the beige/taupe leather club chairs in back-to-back rows (IMG_4987, 4989, 4992).
- **Tub chairs**: the tan leather barrel tub chairs at the mural banquette (IMG_4996).

Module: `main_leather_club_chairs.py`. It needs only `bpy` and `numpy`. If the library's `materials.py` is on `sys.path`, the sled base uses its shared `metal_black`. Otherwise the module builds a local black powder-coat material.

## How to call

```python
import sys, math
sys.path.insert(0, "/mnt/project-files/sfo_club/lib")
sys.path.insert(0, "/mnt/project-files/sfo_club_main/contrib/M12-leather-club-chairs")
import main_leather_club_chairs as M12

M12.club_chair(location=(x, y, 0), rotation_z=0.0, collection=None, seed=0)            # taupe, sled base
M12.club_chair(location=..., seed=3, color="camel", base="legs")                         # 4989 caramel, tapered legs
M12.club_chair_row(location=(x, y, 0), rotation_z=-math.pi/2, n=6, back_to_back=True, seed=3, variants=3)
M12.tub_chair(location=(x, y, 0), rotation_z=0.3, seed=2)                                # 4996 tan tub
M12.club_chair_row(..., kind="tub", n=3, pitch=1.0)                                      # tub chairs in a row
```

Conventions follow the work-room library:
- Units are metres, Z is up, and the front faces -Y.
- The origin is the bottom centre of the footprint, on the floor.
- Every builder returns a root Empty. The parts are its children with identity transforms, so the object-space leather grain stays at real scale. Rotate and move only the root.

### `club_chair(location, rotation_z, collection, seed, **params)`

| param | default | meaning |
|---|---|---|
| `color` | `"taupe"` | `taupe` (4987), `camel` (4989), `cream` (4992), `tan`, `cognac`, or any hex `"rrggbb"` |
| `base` | `"sled"` | `"sled"`: a 12 x 28 mm black flat-bar loop under each arm, with felt glides. `"legs"`: four tapered espresso legs |
| `width`, `depth` | 0.86, 0.86 | overall footprint |
| `arm_t`, `arm_h` | 0.155, 0.62 | square-track arm thickness and top height |
| `back_h` | 0.70 | top of the back frame. The loose back cushion rises about 6 cm higher |
| `seat_h`, `deck_h` | 0.46, 0.335 | top of the seat cushion, and top of the deck under it |
| `leg_h` | 0.115 | clearance under the body |
| `back_tilt_deg` | 11 | lean of the loose back cushion |
| `occupied`, `wear` | seeded | 0..1. Depth of the seat dent and wrinkles, and the amount of edge burnish |
| `res` | 1.0 | mesh density. 1.0 is about 275k tris per chair; use 0.6 for crowds |

### `tub_chair(location, rotation_z, collection, seed, **params)`

| param | default | meaning |
|---|---|---|
| `color` | `"tan"` | as above |
| `radius`, `height`, `shell_t` | 0.40, 0.68, 0.11 | outer radius of the back, shell height, and shell thickness |
| `arm_len` | 0.07 | straight arm run forward of the semicircular back |
| `seat_h` | 0.44 | top of the seat cushion |
| `seams_deg` | (-58, 0, 58) | vertical panel seams on the back, in degrees from the centre back |
| `plinth_h` | 0.03 | recessed black plinth that follows the U plan |
| `occupied`, `wear`, `res` | | as above |

### `club_chair_row(location, rotation_z, collection, seed, n=4, pitch=None, back_to_back=False, gap=0.06, variants=3, jitter=0.012, kind="club", **params)`

- Places `n` chairs side by side along local +X, all facing -Y.
- `back_to_back=True` adds a mirrored row behind, with the backs `gap` apart, as in 4987.
- It builds `variants` distinct seeded prototypes once, in a hidden `m12_prototypes` collection. Every chair is a linked copy, so a row of 12 costs the memory of 3 chairs.
- `chair_variant(kind, seed, **params)` gives direct access to the prototype cache.

## What is modelled (real geometry, not bump)

**Upholstery: the "puff".** Every upholstered part is one closed boxed cushion, built on a profile x outline grid:
- The outline is a rounded rectangle with per-corner radii, resampled with extra density in the corners.
- The cross-section has:
  - a face with a pillow crown, `crown * (1 - k^p)`, which gives the real "flat top, rounded shoulder"
  - an elliptic edge roll
  - a boxing strip that bulges in the middle

The club chair is built from these puffs: two arms, the back frame, the deck, the loose seat cushion and the loose back cushion. The back cushion stands on the deck behind the seat cushion and leans back.

**Square-track arms.** The arms have tight top corners (r 4 to 5 cm) and a crisp front. Welts run round the outer and inner side panels.

**Welt piping.** Each welt is a real 8.4 mm tube that follows the seam row, offset along the surface normal. The hide is pulled into a shallow groove on both sides of the welt, so the cord stands proud.

**Wear and use.** These are driven by the seed:
- the seat dent of a sitter
- compression wrinkles fanning from the cushion corners, as geometry that also writes a `crease` attribute
- low-frequency filling lumps
- a slightly different back-cushion slump
- a `wear` attribute on the welts, the arm fronts and the cushion noses

**Tub chair.**
- The shell is one closed profile swept along a U plan (straight arm run, then a semicircular back, then a straight arm run).
- Capsule end caps round off the arm fronts.
- The top roll carries a welt on its outer shoulder that wraps round the arm ends.
- Vertical panel seams are pressed in as grooves, with twin topstitch rows.
- Horizontal compression folds sit on the inner face just above the seat.
- The loose seat cushion's nose sits 35 mm proud of the deck, which leaves a shadow line.
- A recessed black plinth follows the U plan.

**Leather material (`leather(color)`).** There is one material per colour:
- Two scales of pebble grain plus pores, as bump of about 0.2 mm.
- Hide mottling.
- Crease lines, as ridged noise gated by `crease`.
- Edge darkening: dye pooling and burnish where `wear` is high, darker and slightly shinier.
- A satin topcoat (Principled coat 0.35, roughness 0.24), a little sheen, and a tiny warm subsurface.
- Topstitches and needle holes, drawn from the `seam_d` and `seam_s` point attributes. Only the tub-chair seams set these.

## Previews (in `previews/`)

- `render_hero.png`: club chair, 3/4 front. `render_rear.png`: rear 3/4.
- `render_macro_arm.png`: square-track arm front, welts, grain and seat-cushion corner crease.
- `render_macro_seat.png`: seat cushion nose, dent and wrinkles.
- `render_lineup.png`: taupe/sled, camel/legs, cream/sled, and the tan tub chair.
- `render_tub_hero.png`, `render_tub_macro.png`, `render_tub_rear.png`: the tub chair; its welted top roll round the arm end; and the back with its panel seams and twin topstitching.
- `render_row4987.png`: two back-to-back rows plus a facing row, under warm coffer light with the bright window wall.
- `render_tub4996.png`: three tub chairs at marble bistro tables against a green banquette.
- `m12_sheet.jpg`: contact sheet of the hero and macro views.
- The `compare_*.jpg` sheets put each photo crop beside its render: 4987 rows, 4996 tubs, 4992 hero, 4989 lineup.
- Tools: `tools/render_m12.py <view> <out.png> [res_x] [spp]` (bpy venv), `tools/run_all.sh`, and `tools/compare_m12.py` (system python3 with PIL).

## Cost

Cycles CPU, 4 cores, with light tree and denoise:
- Building takes about 1.5 s for a club chair and 1 s for a tub chair.
- A row of 12 builds 3 prototypes plus linked copies, in about 5 s.
- A hero view at 1200 px / 64 spp renders in about 2.3 min; a macro at 1000 px / 64 spp in 4 to 5 min (the fine grain bump needs the samples).
- The in-context row scene (16 chairs, 5 prototypes, about 1.4M unique tris) renders in about 3.3 min at 1300 px / 64 spp.

## Placement in the measured plan (README v1, M0)

This piece builds furniture only. M28 places it. Suggested placement:

- **Club-chair rows in the bar zone** (x -21..-9, y 6..22). The rows run toward the window (local +X along world -X), as seen in 4987.
  - Example: `club_chair_row(location=(-14.0, 12.0, 0), rotation_z=math.pi, n=6, back_to_back=True)`. With `rotation_z=pi`, local +X runs along world -X and the chairs face +y. Add more rows on a pitch of about 2.0 m in y.
  - Keep the rows clear of the columns at (-8.2, 13.7), (-9.0, 19.5) and x ≈ -18.5, and about 2 m back from the bar front (y 21).
- **Club-chair rows under the big star oval** (centre (-1.8, 5.6)). The README lists "beige club-chair rows" there too.
- **Tub chairs at the mural banquette** (the mural wall is at y ≈ 6.0, x -21..-5.6, facing +y). The banquette seat is about 0.6 m deep, so the bistro tables sit at y ≈ 7.0 and the tub chairs at y ≈ 7.7.
  - With `rotation_z=0` a chair faces -y, toward the banquette. Add ±0.3 rad of random yaw, as in 4996.

## Known gaps / notes for M28

- **Colours** are set for the hide itself, so they read correctly under neutral light. Under the room's ~3000 K light they warm up, as in the photos. `taupe` is the 4987 rows; the camel chairs in 4989 may be a second model. Pick per zone.
- **Base.** The brief asks for sled bases. In the photos the bases are mostly hidden in shadow: the front posts are visible, the floor bars are not. Switch with `base="legs"` if M0 or a closer look says otherwise.
- **Tub chair proportions** are estimated from the partial views in 4996 (the shell top and the seams). Nothing in the photos shows the seat or the base.
- Back-to-back rows use `gap=0.06`. In 4987 the rows nearly touch.
