# SFO Club: architecture and lighting library

Files:
- `architecture.py`: parametric room-shell builders, plus `build_room()` for this room
- `lighting.py`: light fixtures and rigs, and render/colour setup
- `tools/arch_preview.py`: builds the room, renders the test views and saves the library `.blend`
- `blend/sfo_architecture.blend`: the room shell, lighting and two fitted cameras, with the reusable pieces asset-marked
- `previews/arch_4964.png`, `previews/arch_4965.png`: test renders

```python
import sys; sys.path.insert(0, "/home/claude/sfo_club/lib")
import bpy, architecture as A, lighting as L
room = A.build_room()                      # Collection "SFO_Room_Shell"
rig  = L.apply_room_lighting(room)         # Collection "SFO_Room_Lighting" + world + AgX exposure
L.setup_render(bpy.context.scene, resolution=(640, 853), samples=64)
```
To rebuild the library and the previews:
`/opt/bvenv/bin/python tools/arch_preview.py --res 640 --samples 64 --fixtures --save blend/sfo_architecture.blend`.
Pass `--views 4963` for the storefront check view, and `--seed N` to try other lattice layouts.

## Conventions
- Units are meters, Z is up and the floor is at z=0. Plan paths are lists of `(x, y)`.
- **The room interior is on the LEFT of the path direction**, so walk room outlines counter-clockwise. Every wall builder uses this rule to place its finished face.
- `materials.py` maps textures in **object space** using box projection. Shell objects therefore keep an identity transform, so tiles, planks and grain line up across pieces. Lattice members and the door leaf get a local frame whose X axis runs along the part, so the veneer grain follows the member. The ceiling object's origin sits on a 2x2 ft grid node, so the tile seams centre on the field.
- Each builder takes `name=` and `collection=` (the default is the active collection). It returns its object(s), or a root Empty with the parts as children.

## architecture.py

| function | what it builds | key params |
|---|---|---|
| `tiled_wall(p0, p1, height, material="stone_tile_sculpted", base_height=0.10, base_material="carpet_edge_black", thickness=0.10, base_depth=0.012, z0=0)` | Straight wall box with the finished face on the p0→p1 line, plus a proud black base strip | base 0 = no base |
| `lattice_pattern(length, z0, z1, n_bands=3, pitch=1.0, seed, angle_deg=(56,68), band_jitter=0.10, full_prob=0.45, rail_drop=0.0, margin)` | 2D layout of the irregular triangle lattice: horizontal rails plus alternating diagonals that each run over a random set of bands. Returns `segments` and the closed `triangles` | `full_prob`: how often a diagonal runs floor-to-top. `rail_drop` > 0 merges cells but can leave dangling ends |
| `lattice_wall(p0, p1, z0=0.10, z1=2.65, member_w=0.075, member_d=0.12, n_bands=3, pitch=1.0, seed=11, moss_fill_ratio=0.45, material="wood_lattice_teak", moss_material="moss_preserved", moss_depth=0.085, pattern=None)` | Timber lattice standing proud of the wall line (one object per member, with a 2 mm bevel). A seeded fraction of closed triangles gets a moss prism, inset to the member inner edge | pass your own `pattern` dict for hand-made layouts |
| `slat_wall(path, height, slat_w=0.04, gap=0.02, depth=0.021, z0=0, backing_t=0.018, slat_material="wood_slat_oak", backing_material="metal_black", joint_z=None, start_offset=None, bevel=0.0015)` | Black backing ribbon plus real slats, spaced by arc length along any polyline (straight or curved) and turned to the local tangent. All slats share one mesh at 8 vertices each (a 4 m curve is about 600 vertices), so instancing would not save anything. Returns `(backing, slats)` | `joint_z` = horizontal panel joint. The slat face ends up at path + `backing_t` + `depth` |
| `curved_bench(path, height=0.45, depth=0.38, top_t=0.03, overhang=0.015, toe_h=0.05, toe_inset=0.04, round_start, round_end, top_material="metal_black", body_material="wood_cabinet_oak", toe_material="plastic_black")` | Built-in plinth that follows a wall face path: oak body, black top, recessed toe kick, optional semicircular ends | `path` = the face the bench backs onto |
| `storefront(p0, p1, height=2.65, mullion_max=1.25, door=(0.10,1.05), door_h=2.30, frosted_h=1.10, frame_w=0.05, frame_d=0.10, sill_h=0.03, door_open_deg=0, hinge="start")` | Black aluminium frames: jambs, mullions, head, sill, transom bar and transom glass. Clear glass above a frosted band. Glazed door leaf with black stiles and levers, which swings into the room | `door=None` for fixed glazing. `hinge="end"` for the other side |
| `soffit_with_cove(outline, soffit_w=0.5, soffit_z=2.65, soffit_t=0.12, field_z=2.95, field_overlap=0.2, cove_setback=0.06, outer=None, led_strip=True)` | Solid drywall soffit ring (outline grown into the walls, minus the opening), a back wall that closes the cove pocket, and an optional emissive strip. Returns a dict: `soffit`, `cove_back`, `strip`, `led_path` (xyz), `field_poly`, `opening` | Works on any outline, including sampled arcs, because it uses a miter offset |
| `acoustic_ceiling(field_poly, z=2.95, grid=0.6096, grid_origin=None, return_grille=None)` | Downward-facing ngon field. The 2x2 ft seams come from the material, aligned through the object origin. Optional linear return grille | `grid_origin=(x, y)` pins the grid |
| `floor_zones(outline, carpet_poly=None, carpet_edge=None, edge_w=0.035, carpet_t=0.007, margin=0.12)` | LVP slab (top at z=0), carpet prism, and a sloped black transition strip along the free carpet edge | |
| `slat_column(x0, x1, y0, y1, height, faces=("-x","+y"), **slat_kw)` | Black core with slat cladding on the listed faces | |
| helpers | `arc_points(p0, p1, sagitta, n, bulge="left")`, `bezier_points(ctrl4, n)`, `offset_polyline(pts, d)` (+ = left), `offset_polygon(poly, d)` (+ = grow), `sub_path(pts, s0, s1)`, `point_at(pts, s)`, `polyline_length`, `MB` (multi-material mesh builder: `face`, `box`, `box_frame`, `prism`, `ribbon`, `finish`) | |
| `build_room(spec_dict=None)` | This room. Keys are in `ROOM`; pass a dict to override any of them, for example `{"lattice_seed": 3, "soffit_z": 2.6}`. Stores the lighting hooks as collection custom properties: `led_path`, `field_z`, `soffit_z`, `room_w`, `room_d` | |
| `room_outline(spec)`, `slat_wall_path(spec)` | The plan outline (counter-clockwise, including the arc) and the structural line of the slat wall | |
| `CEILING_FIXTURES`, `RETURN_GRILLE` | Estimated plan positions for `assets.py` ceiling fixtures (downlights, smoke detector, speakers, supply diffuser), plus the return grille built by `acoustic_ceiling` | |

### Final room dimensions
These come from SPEC.md plus corrections from the photos. The authoritative list is at the top of `architecture.py`.
- Plan: x 0–6.40 along the desk wall, y 0–4.80, with the storefront at y=0.
- **Soffit underside z=2.65.** SPEC said 2.60. In IMG_4965 the desk-top to wall-height ratio gives 2.62–2.70.
- Soffit 0.50 m wide and 0.12 m deep.
- **Acoustic field z=2.95**, overlapping the soffit by 0.20 m to form the cove pocket.
- LED cove strip 6 cm behind the soffit edge.
- Desk wall: stone tile from x 0 to 4.85, slat-clad nook from x 4.85 to 6.40.
- Curved slat wall: arc from (6.4, 0.6) to (6.4, 4.2) with sagitta 0.55 (R 3.22 m), then straight along x=6.4 to the back corner. Slats 40×21 mm at a 60 mm pitch on an 18 mm black backing, with a panel joint at z 1.10.
- Column at x 5.8–6.4, y 0–0.6.
- Bench: h 0.45, d 0.38, along the slat face from y≈0.75 to y≈3.5, with a rounded front end.
- Storefront: 50×100 mm frames, door 0.95×2.30 at x 0.10–1.05 with its hinge on the lattice side, frosted band to 1.10 m.
- Lattice: members 75×120 mm, seed 29, 45% of closed triangles filled with moss.
- Carpet edge: cubic curve (0, 1.30) → (2.2, 1.05) → (4.7, 2.55) → (4.65, 4.8), with a 35 mm black strip.
- Black base 0.10 m.

**Open question.** IMG_4964's perspective puts the desk wall's nook end ~6–8 m from the camera, which does not fit the 6.4×4.8 SPEC plan with a 26 mm lens. The room may be larger, or the slat wall may sweep further to the front-left with a shorter storefront (IMG_4963 shows the door, two panels and a glass return). IMG_4965 fits the SPEC plan well. Details are in the `architecture.py` header.

## lighting.py

| function | notes |
|---|---|
| `kelvin_to_rgb(k)` | Blackbody fit returning linear RGB with the max channel at 1 |
| `lumens_to_watts(lm, kind="area"\|"spot"\|"point", cone_deg)` | Uses `EFFICACY = 683/4` lm per Blender watt, the same as `assets.recessed_downlight`. For a spot, the power is scaled up by 4π/Ω_cone because Blender spot power is the full-sphere equivalent |
| `led_cove(path_xyz, lumens_per_m=450, kelvin=2700, tilt_deg=35, seg_len=0.45, width=0.03, closed=True, spread_deg=150)` | Rectangular AREA lights of up to 0.45 m along the strip, facing up and tilted toward the room (the left of the path). They are invisible to the camera, and sample far cleaner than an emissive mesh |
| `downlight(location, lumens=900, kelvin=3000, beam=60, blend=0.55, radius=0.035, with_fixture=False)` | Downward SPOT just under the ceiling plane, with a soft IES-like edge from the spot blend and the source radius. `with_fixture=True` adds `assets.recessed_downlight(light=False)` as the trim |
| `room_fill(center, size=(3,2), watts=60, kelvin=3200, z=0.9, up=True)` | Invisible upward area light, standing in for the bounce and HDR shadow lift of a phone night-mode shot (soffit underside, slat shadows). Invisible to camera and glossy rays |
| `world_fill(color, strength=0.03)` | Very low neutral world |
| `exterior_glow(p0, p1, z0, z1, floor_strength=0.25, ceiling_strength=2.5, kelvin=3000)` | Emissive backdrop behind the storefront: a dim lower half for the busy lounge and a bright upper band for its luminous ceiling. Casts no shadow and is invisible to diffuse rays |
| `setup_render(scene, preset="preview"\|"final", resolution, samples, exposure=1.0, look="AgX - Base Contrast", threads=4, white_balance_k=3800)` | Cycles on CPU with adaptive sampling, OIDN, sensible bounce counts and no caustics. Uses the AgX view transform. **White balance at 3800 K** acts like phone auto white balance: the 2400 K cove still reads amber and the walls read cream |
| `apply_room_lighting(room, cove_lm_per_m=500, cove_kelvin=2400, downlight_lm=1100, downlight_kelvin=3500, downlight_beam=70, downlights=DOWNLIGHTS, world_strength=0.03, exterior=True, exposure=1.3, fill_watts=15, with_fixtures=False)` | The rig for this room: 68 cove area-light segments (about 71 W in total), 5 downlights, fill, world, exterior glow and exposure |

Tuned look: **AgX Base Contrast, exposure +1.3 EV, white balance 3800 K**. This is close to the iPhone photos: bright, warm-cream walls and amber cove glow.

## Assets in `blend/sfo_architecture.blend`
Collection assets, with descriptions and tags:
- `SFO_Room_Shell`
- `SFO_Room_Lighting`
- `SFO_Sec_LatticeWall_3m`
- `SFO_Sec_SlatWall_Straight_2m`
- `SFO_Sec_SlatWall_Curved_Bench`
- `SFO_Sec_Storefront_4m`
- `SFO_Sec_SoffitCove_4x3` (soffit, cove lights and acoustic field)

The `SFO_Sec_*` collections are not linked to the scene, so they don't render there. `SFO_Ceiling_Fixtures` holds assets.py fixtures placed from `CEILING_FIXTURES`.

The two fitted cameras are saved as well. Both use lens 26 mm and sensor 34.6 mm with sensor fit AUTO, which is a 26 mm-equivalent on a 4:3 frame:
- `cam_4964`: location (5.65, 0.25, 1.45), rotation (92°, 0°, 20°), portrait 3:4
- `cam_4965`: location (2.10, 0.05, 1.45), rotation (90°, 0°, 23°), landscape 4:3
