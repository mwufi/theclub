# V6 exterior: the view through the windows

`exterior.py` builds everything outside the voxel house: block terrain on the SPEC 1 m grid, block trees with real
leaf geometry, a real lawn near the house, distant stepped hills, a physical sky with a matching sun lamp, and cheap
aerial perspective. One call, about 3 s to build.

```python
import sys; sys.path.insert(0, "/home/claude/lib"); sys.path.insert(0, ".../contrib/v6-exterior")
import exterior as X
info = X.build_exterior("layout/house.json", radius=60, seed=0)   # path, dict or None (14x10x10 stand-in)
X.set_sun(elevation_deg, azimuth_deg)    # re-aims sky + sun lamp + haze together (compass az: 0 = +Y/north, 90 = +X/east)
X.match_sky_to_sun()                     # or follow a SUN lamp V5 already made (build_exterior does this automatically)
```

## What it builds (all in collection `VX_Exterior`)
| part | how | cost |
|---|---|---|
| Terrain | integer heightfield (fbm value noise) around the footprint, flat for 4 m, then terraces rising away; **cut to 25 % in front of the window walls** (read from glass blocks in the layout, V3's faces −Y) so the windows look out to the hills, not into a terrace. Only exposed block faces (culled). Grass-block top, 1–2 earth blocks, rough limestone below and on cliff tops (drop ≥ 3). Face attribute `block_rand` gives per-block colour jitter. Split into `vx_terrain_near` (≤ 30 m) and `vx_terrain_far`. | ~23k quads, 0.2 s |
| Lawn | hair particles on grass tops within 15 m: ~1700 blades/m², 7.5 cm, 2.4 mm wide, dark roots (thatch), per-blade hue, translucency; density fades over the last 5 m into the textured tops. `grass_hair=False` to skip. | the main render cost near the house |
| Trees | oak (round), birch (narrow), spruce (cone) on the block grid; ~32 in a 60 m radius, none within 9 m of the house. Logs: bark sides + end-grain rings (library `SFO_WoodGrain`). Leaves: **near trees (≤ 45 m) = 1 m blocks of ~2600 real leaf blades** (folded midrib, per-leaf hue, translucent) around a dense alpha-cut core; 3 cluster variants per species, instanced (linked meshes) with 90° turns. Far trees = alpha leaf boxes. `keep_clear=[(x, y, r)]` keeps trunks off camera spots / view corridors. | ~3000 block instances, 9 leaf meshes |
| Far ring | three cylindrical hill bands at 160 / 320 / 700 m, stepped silhouettes (2 / 4 / 8 m steps so they stay blocky), forest blobs, rock and a little snow on the far band; flat ground disc from the terrain edge out to the first band. | trivial |
| Sky + sun | world `VX_Sky`: Blender *Multiple Scattering* sky (sun disc off) + SUN lamp `vx_sun` (0.53°, colour from elevation 1800–5900 K). Sun strength set from a **measured** table of sky illuminance vs elevation so the direct/diffuse ratio is a clear day's (≈ 4.8 : 1 at 35°). | – |
| Aerial perspective | node group `VX_AerialHaze` on every exterior material: mixes in the sky's own radiance along the view ray by `1 − exp(−d / visibility)` (default 1800 m). No volume, no noise; it stays in sync with the sun via `set_sun(visibility=...)`. | ~free |

Materials (stand-ins until V2 delivers; `build_exterior` picks up V2's `block_materials.get()` for packed_earth,
stone_rough, oak_log automatically, and `materials={key: mat}` overrides anything): `grass_block`, `packed_earth`,
`stone_rough`, `oak_log`, `birch_log`, `spruce_log`, `leaves*`, `leaves_box*`, `grass_hair`, `far_ground`,
`far_hills0..2`. Get any with `X.mat(key)`.

## Hooking into V5 (tested with contrib/v5-voxel-lighting)
V5 owns the lighting. `build_exterior` checks the scene first:
- a SUN lamp exists (V5 `sky_sun` / `preset_voxel_day|golden`) -> it follows that sun (same compass convention as V5,
  verified: V5 az 200 / el 38 reads back as 200 / 38), takes the world's sky strength for the haze, and makes no world or sun of its own;
- a sky world exists but no sun (V5 `night_sky` / evening) -> it keeps V5's world untouched and dims the haze to match;
- nothing yet -> it makes `VX_Sky` + `vx_sun` itself.
If V5's preset runs *after* the exterior, call `X.match_sky_to_sun()` once afterwards.
Material names are prefixed `vx6_` so they never collide with V2's `vx_<id>` block materials; V2's packed_earth,
stone_rough and oak_log are picked up automatically when V2 is on disk.
Exposure: a clear-day exterior wants about **−3.5 EV** (AgX) at 25–35° sun; the interior is ~4–5 EV darker, so
interior shots need V5's window fill / higher exposure and will clip the view a little, like a real photo. Golden
hour (sun 5°) wants about −1.6 EV. The sky world strength stays 1.0 (physical); scale exposure, not the sky.

## Previews (`previews/`, 960 px, 64 spp + OIDN, Cycles CPU 4 cores)
- `v6_sheet.jpg` — all of them on one sheet.
- `v6_window.png` — stand-in block room, 6 x 3 m window wall facing −Y, looking out (200 s).
- `v6_v3_window.png` — V3's real house (its greybox builder) with this exterior, from the great room through the
  two-storey south window wall (sun 24° from the south, −3 EV; 97 s).
- `v6_wide.png` — from outside, high: terrain steps, trees, hill bands, stand-in house (131 s).
- `v6_detail.png` — a near oak: real leaf blades on the block canopy, bark, end grain.
- `v6_edge.png` — 35 mm at knee height over the lawn and a terrace edge (hair grass, turf fringe, earth side).
- `v6_window_golden.png`, `v6_wide_golden.png` — `set_sun(5, 240)`.
- `tools/preview.py` (stand-in room, all cams, `--elev --az --exposure --hair --tag`), `tools/v3_window.py` (V3 house).
Final settings I recommend: 256–512 spp adaptive + OIDN, light tree, path guiding, clamp indirect 10, AgX Base
Contrast, `grass_hair=True` only when the lawn is within ~10 m of the camera (it doubles render time otherwise).

## Known limits
- The view through glass uses the library `glass_clear` (no caustics), so the sun does not cast window-shaped patches
  through closed panes unless V5 uses a window fill or the panes are excluded from shadow rays.
- Far trees' leaf boxes (beyond `near` = 45 m) read as textured solid boxes from < 15 m; keep them far.
- No water, paths, fences or flowers yet; terrain is one seed-driven style (temperate meadow).

## Library gaps
- **No outdoor anything**: no sky with a sun (only `sky_world`, an overcast gradient with no sun disc), no sun lamp,
  no sun-position helper, no physical exposure guidance for daylight. Built `ensure_sky / set_sun / match_sky_to_sun`
  with a measured sky-illuminance table. The library should offer `sky_sun(elevation, azimuth)` that keeps the world
  and the lamp in sync, plus an outdoor exposure value.
- **No ground materials**: no grass, soil, gravel, natural rock. `stone_tile_sculpted` is a carved interior tile, not a
  rubble block. Built `grass_block` (lawn top + turf fringe), `packed_earth`, `stone_rough`.
- **No vegetation beyond potted ferns**: `plant_leaf` is one flat colour with no per-leaf variation; `decor.potted_fern`
  only makes ferns in pots. Built leaf blades with per-leaf/per-block hue, leaf-cluster blocks, alpha leaf boxes, hair
  lawn. Want a `foliage` module: leaf/needle/blade generators, scatter on a surface, LOD (geometry → alpha card).
- **No bark or end-grain material**: `SFO_WoodGrain` is veneer-oriented. It *did* work for end rings by feeding it
  `(z, x−cx, y−cy)`, which is worth documenting as a pattern ("grain along any axis: swizzle the vector").
- **No LOD / instancing helpers**: no "make linked instances of this mesh at these transforms", no distance-based
  material/mesh swap. Wrote it by hand (linked duplicates + object-linked material slots).
- **No aerial perspective / distance haze**: interiors never needed it. Built `VX_AerialHaze` (sky radiance by
  distance). Should be a shared group any outdoor material can wrap.
- **The node DSL is private**: `materials.T`, `_new_material`, `srgb`, `P` are what make new materials quick, but they
  are underscore/undocumented. Make them public (`materials.dsl`) since every remix will write materials.
- **`lighting.setup_render` assumes interiors** (white balance 3800 K default, clamp 8): fine, but daylight needs
  `white_balance_k=None` and a much lower exposure; a `preset="exterior"` would save the guesswork.
- **No world/sun coordination with `window_fill`**: `window_fill` takes a fixed kelvin/power; it should derive both
  from the current sky + sun so interior daylight matches the view.
