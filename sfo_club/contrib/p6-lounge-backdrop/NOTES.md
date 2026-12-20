# P6: lounge backdrop and gradient frosted glass

New module `backdrop.py` (drop into `lib/`, next to `architecture.py`). It only imports `materials` and `architecture`, plus `lighting.kelvin_to_rgb`. No existing file changed. Test script: `tools/lounge_test.py`.

## What it builds
`build_lounge_backdrop(collection=None, width=24.0, depth=15.0, center_x=1.5, front_y=-0.08, seed=7, ...)`
builds the Club lounge seen through the storefront in IMG_4963 and video_6.5. Everything sits at `y < front_y`, and it returns a root Empty with `sfo_kind='lounge_backdrop'` and `bounds`.

- **Ceiling.** A perforated "starry" field at `field_z=3.75` sits inside an oval, with two stepped drywall soffit rings (3.30 m and 3.00 m). Each step has a fascia and a warm LED line on its lip. Builder: `perforated_ceiling_rings(center, rings, field_z, rect, collection)`.
- **Floor.** Grey 0.6 x 1.2 m porcelain with low roughness, so it picks up the dotted ceiling reflections from the photo. A white marble hex "tumbling block" wedge sits in front of the door (`hex_zone`), and a round dark-green carpet (`carpet=(x, y, r)`) lies under the chairs.
- **Furniture.** Eight clusters of sage tub armchairs (`lounge_chair()`, 4-star black base) around walnut side tables. There is also a bar with an oak canopy, black slatted columns, a quartz counter, backlit shelving and glowing hoop pendants. Other pieces: two planter rows (`planter_row()`), three crystal chandeliers (`chandelier()`), back-wall black door frames with backlit panels, an exit sign, a wood panel, and a partition stub with a TV.
- **People.** 40 low-poly mannequins (`person()`, poses `stand` / `sit` / `phone`, optional backpack or suitcase), with random clothing, skin and hair colours. They are generic shapes with no photo or likeness of the real people. 60 % are seated in chairs.
- **Lights.** 12 wide spot lights (`light_watts` each, 3800 K) under the soffit lift the chairs and floor. Spots with a 5 cm radius are used because area lights showed up as white rectangles through the glass. Most of the glow comes from the emissive ceiling dots (`ceiling_glow`), the coves and the chandeliers.

Build time is about 1 s. Including it adds about 40 % to the storefront render (640 px, 48 spp: about 56 s on 4 cores).

## Gradient frosted glass
- `frost_gradient_material(name="glass_frost_gradient", z_full=0.85, z_clear=1.40, floor_z=0, frost_roughness=0.42, milk=0.18, curve=1.6)`
  - The frost is 1 below `z_full`, fades on a smoothstep to 0 at `z_clear`, and is measured in **world z**. One material therefore works on every pane and on a door leaf that swings open.
  - Roughness is `frost * frost_roughness`. A white translucent layer with weight `frost * milk` gives the milky look.
  - Every value is a `param:` node.
- `apply_storefront_frost(storefront_root, material=None, **kw)` swaps `glass_clear` and `glass_frosted` on a storefront from `architecture.storefront` for that one material. With the gradient on, the hard 1.10 m `frosted_h` split in the geometry no longer shows.
- Suggested follow-up for the library owner: register `glass_frost_gradient` in `materials.NAMES`, or make it the default `glass_material` and `frosted_material` in `build_room`.

## Usage
```python
import architecture as A, lighting as L, backdrop as B
room = A.build_room({"door_open_deg": 80})
B.apply_storefront_frost(bpy.data.objects["arch.storefront"])
L.apply_room_lighting(room, exterior=False)   # the backdrop replaces lighting.exterior_glow
B.build_lounge_backdrop(None)
```
To render: `/opt/bvenv/bin/python tools/lounge_test.py --views 4963,v65 --res 640 --samples 48 [--no-backdrop] [--save x.blend]`.

## Materials (made on first use by `backdrop.mat(name)`)
`lounge_perforated_ceiling` (params panel_m, hole_scale, density, hole_size, glow), `lounge_floor_stone` (tile_w, tile_l), `lounge_hex_marble` (hex_size), `lounge_carpet_green`, `lounge_fabric_sage` (color), `lounge_slat_dark`, `lounge_cove`, `lounge_crystal`, `lounge_screen`, `lounge_exit_sign`, `lounge_backlit_panel`, `lounge_skin_N`, `lounge_hair`, `lounge_cloth_N`, `glass_frost_gradient`.
These are object-space mapped, so they need no UVs.

## Known gaps
- In IMG_4963 the storefront turns a corner at the left. The SPEC storefront is straight, which is a P7 question. The test camera is therefore only roughly fitted.
- The real lounge is more crowded and cluttered (luggage, buffet, more columns). Raise `people`, or add `chair_groups`.
- The people are deliberately simple. They hold up at 3 m or more and behind frost, not in close-ups.
- The lounge layout is a plausible reading of two photos, not a survey.
- The v65 test camera is only a rough stand-in for the video still: the still shows a corner storefront and a sink counter that the SPEC room does not have. Use it to judge the backdrop, not the room.
- previews/lounge_wide.png was rendered before the chair fabric went greener (#8e9270).
