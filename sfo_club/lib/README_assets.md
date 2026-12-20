# SFO Club — furniture & props asset library (`assets.py`)

Procedural (pure-Python, bmesh + modifiers) furniture, decor, props and fixtures for the SFO Club work room.
No external files. Real-world meters, Z up, **front faces −Y**.

```python
import sys; sys.path.insert(0, "/home/claude/sfo_club/lib")
import assets as A
desk  = A.build("desk_workstation", location=(0.75, 4.49, 0))
chair = A.build("office_chair_sling", location=(0.39, 4.05, 0), rotation_z=math.pi)   # face the desk (+Y)
A.NAMES     # all asset names
A.MOUNT     # name -> "floor" | "tabletop" | "wall" | "ceiling"
A.INFO      # name -> (description, tags)
```

`build(name, collection=None, location=None, rotation_z=0.0, cache=True, **params)` returns a root **Empty**.
All parts are children of it. The first call with a given parameter set builds the meshes. Later calls with
identical params copy the object tree and **share mesh data**, so six chairs cost one chair's memory.
`cache=False` forces fresh, independent meshes. Edits to shared mesh data affect every copy; light data is
shared as well.

### Origin / mount conventions (`A.MOUNT`)
| mount     | origin                                                                      | placement example |
|-----------|------------------------------------------------------------------------------|-------------------|
| floor     | bottom-centre of footprint (z=0 on floor)                                    | desk at `(x, wall_y - d/2, 0)` |
| tabletop  | bottom-centre of footprint (z=0 on the supporting surface)                   | laptop at `(x, y, 0.74)` |
| wall      | bottom-centre of the **back face**: y=0 is the wall surface, object extends to −Y | print centred at z 1.72 → `(x, 4.8, 1.72 - 0.375)` |
| ceiling   | centre of the ceiling plane: z=0 is the ceiling surface; visible parts hang to −Z, recessed parts go to +Z | `(x, y, 2.92)` |

For a wall that faces another direction, rotate with `rotation_z` (e.g. the left wall x=0 facing +X: `rotation_z=-pi/2`).

### Materials
Shared materials come from `materials.get(<SPEC name>)`. If `materials.py` is missing or a single material
fails to build, that material falls back to `materials_stub`, and a line is printed. Set the env var
`SFO_ASSETS_STUB_MATERIALS=1` to force the stub. `materials.py` maps everything in **object space**.
Each part object therefore sits at the asset root's origin with identity transform, so textures stay at
real scale. Parts that need **vertical wood grain** (desk legs; credenza carcass and doors) are stored
rotated 90° about Y, with the object rotation compensating (`MB.finish(vgrain=True)`).
All meshes also get box-projected UVs in meters (`UVMap`). Art planes get 0–1 UVs.

Prop-only materials (not in the SPEC list) are created locally with the prefix `prop_`:
`prop_book_cover_cream/white/sand`, `prop_book_pages`, `prop_soil`, `prop_card_tan`, `prop_ink_dark`,
`prop_plastic_blue`, `prop_laptop_alu`, `prop_laptop_screen` (emissive document), `prop_suitcase_shell`,
`prop_glass_smoke`, `prop_glass_amber`, `prop_water`, `prop_red_led`, `prop_red_label`, `prop_rubber_dark`,
`prop_art_map` (small framed bay-map art), `prop_downlight_lens` (blackbody emission).

## Assets

### Furniture
| name | params (defaults) | notes |
|---|---|---|
| `desk_workstation` | `w=1.5, d=0.62, h=0.74, top_t=0.05, leg_t=0.045, leg_inset=0.012, modesty_h=0.26, grommet=True, grommet_pos=(0,0.05), grommet_size=(0.17,0.085)` | Walnut (`wood_desk_walnut`). Thick top with grain along X; full-depth panel legs and modesty panel with vertical grain; flush black power grommet (frame + recessed lid); 4 glides. Desks butt together at 1.5 m pitch. |
| `office_chair_sling` | `seat_height=0.46, back_top=0.93, arms=True, sling_width=0.456, rib_spacing=0.048, base_radius=0.33, swivel=0.0` | Aluminium-group style management chair. Black leather sling (`leather_black`) has welded horizontal ribs and sags between chrome I-section side rails, with front and top rolls. A curved chrome back stretcher sits below the top roll (as in IMG_4970). Cantilever chrome arms with black pads. Chrome H-spider and black mechanism; chrome piston and hub; 5-star polished base, one leg pointing −Y; twin-wheel casters with chrome hoods. `swivel` rotates the upper part about Z (base fixed). Arm-pad top is z≈0.67, so the chair tucks under a 0.74 desk (underside 0.69). To face a desk on the back wall use `rotation_z=pi`; for pushed-in chairs put the origin ~0.13 m in front of the desk's front edge. |
| `credenza_counter` | `w=1.4, d=0.62, h=0.92, top_t=0.03, overhang=0.02, knee=0.43, bay=0.36, door=0.33, kick_h=0.09, kick_recess=0.05, angled_end=0.0, waste_flap=True` | Matches IMG_4973. From the left: oak end panel to the floor, open knee space with back panel, open 3-compartment shelf bay, door A with black-framed waste flap, black bar pull and lock, then door B. The bay and doors sit on a recessed black toe kick. Quartz top (`quartz_white`) has a 2 cm front overhang. `angled_end=c` chamfers the front-right corner by c m (top, carcass and an angled door panel). |
| `floating_shelf` | `w=1.35, d=0.25, t=0.04` | Black powder-coat (`metal_black`). Wall mount: back at y=0, bottom at z=0. |

### Decor
| name | params | notes |
|---|---|---|
| `potted_fern` | `pot="pedestal", pot_height=0.19, fronds=48, frond_len=(0.15,0.28), droop=1.0, seed=11, pot_material="ceramic_white"` | Boston fern. Arching fronds with tapered rachis and ~30–40 pairs of V-folded pinnae (`plant_leaf`); outer fronds droop over the pot. The hollow lathe vessel has a soil disc. `pot` takes any `vase_ceramic` style. Vary `seed`/`droop` between instances; about 40k tris. |
| `vase_ceramic` | `style="bud" \| "pedestal" \| "bulb" \| "bowl" \| "cylinder", height=0.16, material="ceramic_white"` | Smooth hollow lathe vessel with a rolled rim. `pedestal` is the footed shape seen on the top shelf. |
| `stacked_stones_decor` | `count=4, base=0.055, seed=3` | White stacked pebbles (top-shelf right). |
| `book_stack` | `count=3, seed=7, covers=(...)` | Hardbacks lying flat: boards, spine and inset cream page block, with dark title strokes on spines facing −Y. |
| `small_framed_art` | `w=0.26, h=0.34, frame_w=0.018, depth=0.02, lean_deg=8` | Black frame leaning back against the wall. Origin is bottom-centre and the frame back touches y≈+0.02. Art is a procedural tan/teal "bay map" (`prop_art_map`). |
| `framed_print` | `size=0.75, frame_w=0.025, depth=0.035, mat_border=0.085, glass=True, art="print_tree_ring", height=None` | Four mitred black frame members, a white mat with a bevelled opening, a black backing board, and optional front glass (shadow-invisible). The artwork plane is built in **local XY** and rotated +90° about X. That keeps the **Generated** coordinates of `print_tree_ring` a clean 0–1 square (UVs 0–1 too). Ring size and seed are parameters of the shared material, not of this asset. |
| `glass_votive_smoke` | `height=0.075, r=0.033` | Smoked-glass tumbler (pair on the top shelf). |
| `decor_bowl_amber` | `diameter=0.19, height=0.045` | Amber glass bowl (lower shelf). |

### Props
| name | params | notes |
|---|---|---|
| `laptop_open` | `w=0.312, d=0.221, base_t=0.0155, lid_t=0.006, angle_deg=112` | Dark 14" laptop with a 6×14 key grid and trackpad. The lid is a child of the `laptop.hinge` empty, so animate or adjust its X rotation. The emissive screen shows a document with a blue title bar (strength 1.6). |
| `water_glass` | `height=0.12, r=0.034, fill=0.55` | Closed-manifold glass tumbler plus a separate water volume (IOR 1.333). `fill=0` gives an empty glass. |
| `table_tent_sign` | `text="Stay\nConnected", card_w=0.085, card_h=0.125` | Black block holder with a tan card. Text uses real font objects (title plus small Wi-Fi lines). |
| `rolling_suitcase` | `w=0.36, d=0.23, h=0.55, handle_ext=0.36` | Glossy black shell (bevelled box), vertical ribs, zipper band, top handle, telescoping handle (set `handle_ext=0` to retract), 4 twin spinner wheels. |
| `backpack` | `w=0.30, d=0.17, h=0.44, seed=5, lean_deg=8` | Soft body made from stacked superellipse rings with subdivision, a front pocket, shoulder straps on +Y, a grab loop and zipper pulls. |

### Fixtures
| name | mount | params | notes |
|---|---|---|---|
| `outlet_plate` | wall | `w=0.07, h=0.115, t=0.006` | US duplex receptacle on a decorator plate. Place the SPEC centre z=1.02 at `z = 1.02 - h/2`. |
| `data_plate` | wall | `w=0.07, h=0.115, t=0.006, ports=2` | Blue keystone jacks and a label strip (IMG_4970). |
| `thermostat` | wall | `w=0.085, h=0.12, t=0.026` | White rounded body with a small dark display and 3 buttons. |
| `recessed_downlight` | ceiling | `diameter=0.15, lumens=900, kelvin=3000, beam_deg=100, lens_strength=25, watts=None, light=True` | White trim flange, chrome reflector, black can, and an emissive lens that is invisible to shadow rays. Child **spot light** sits at z=+0.035 pointing −Z. Power is `lumens/170 lm·W⁻¹ × 4π/Ω(beam)`, so 900 lm at 100° ≈ 29.5 W. Pass `watts=` to override, or `light=False` when `lighting.py` supplies the lights. `prop_downlight_lens` is shared, so `lens_strength`/`kelvin` only apply when it is first created. |
| `smoke_detector` | ceiling | `r=0.068` | Stepped white dome with a red label and LED. |
| `ceiling_diffuser_square` | ceiling | `size=0.6, rings=3` | 2×2 ft supply diffuser: flange, concentric stepped louvers, centre plaque, and a dark plenum behind the slots. |
| `ceiling_speaker_round` | ceiling | `r=0.105` | Flush white speaker: trim ring and subtle concentric grille beads. |

## Files
- `assets.py`: the library (`build`, `NAMES`, `MOUNT`, `INFO`, `BUILDERS`, helper `MB` mesh builder, `catmull`, `mat`).
- `blend/sfo_assets.blend`: one asset-marked collection per asset, with description, author, tags (+ mount),
  catalog (`SFO Club/Furniture|Decor|Props|Fixtures/Wall|Fixtures/Ceiling`) and preview image. Each collection's
  `instance_offset` equals its layout position, so instancing or dragging places the origin correctly.
  Catalogs are merged into `blend/blender_assets.cats.txt`. Rebuild with
  `/opt/bvenv/bin/python make_assets_blend.py` (after rendering previews).
- `previews/assets/<name>.png`, `previews/assets_sheet.png`: per-asset renders and the contact sheet.
  Rebuild with `/opt/bvenv/bin/python render_asset_previews.py [names] [--res 360] [--samples 24] [--view az,el[,zoom]]`
  and `python3 make_contact_sheet.py` (system python, PIL).
- `test_asset_vignette.py` → `previews/asset_vignette.png`: desk wall placed at SPEC positions (3 desks,
  6 chairs, 3 prints, outlet/data plates, laptop, glass, sign, luggage, downlights) as an integration check
  against IMG_4969. Its lights are a crude test rig, not the scene lighting.

## Known limitations / ideas
- Chair: the leather is a single-sided sling with solidify, and the rails are rounded rectangles rather than true
  I-beams. The base legs are swept, not cast-shaped. Seat tilt and recline are not parametrised (only `seat_height` and `swivel`).
- Fern: leaflets are flat triangle fans with one material, with no per-leaf colour variation or hanging runners.
  For close-ups, raise `fronds` and vary `seed` per instance.
- Backpack and suitcase are background-quality props.
- The book and sign text is generic.
