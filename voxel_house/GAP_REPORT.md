# What the SFO library lacked when remixed into a block-built house

Test: six threads (V1–V6) plus an integrator built an original two-storey block house (14 x 10 x 10 m on a 1 m grid)
from /mnt/project-files/sfo_club/lib/, lit for day, evening and golden hour. Scene: voxel_house/integrate/.
Verdict: the core shading (SFO_WoodGrain, SFO_StoneTile limestone, leaf, moss, quartz), the asset builder (MB) and the
lighting conventions carried over well. What broke was everything SFO-specific being baked in: materials can't be varied,
lighting assumes one office room, and there is nothing domestic, outdoor or fire-lit. Ranked by how many threads hit it.

## 1. Window glass blocks daylight (V1, V2, V4, V5)
`glass_clear` is a solid refractive Glass BSDF; with caustics off no sun or sky light passes, so the first house render
was black inside. Every thread wrote its own fix. **Add** `glass_thin`/`param:shadow_transparent` (thin-sheet Fresnel with
1/IOR on back faces; V5's `thin_glass_material`), and use it in `architecture.storefront`.

## 2. No way to vary or re-seed a material (V1, V2, V4)
`M.get(name)` returns one shared datablock; coordinates are hard-wired to object space inside each material; no seed,
cell or instance input. A 30-block wall reads as one slab, and a second colour of carpet means copying nodes by hand.
**Add** `M.variant(base, new_name, **params)`, a `Vector`/`Seed`/`Variation` input on every material (as node groups),
a coords group with object/world space + grid size + instance random (V2's `VX_BlockCoords`, V1's `VOX_BlockInfo`),
and make the node DSL (`T`, `_new_material`, `srgb`, `P`, `_wood_material`) public.

## 3. Wood grain has no per-board axis or end grain (V1, V2, V4, V6)
`SFO_WoodGrain` grain axis is per object, Board Length always staggers rows (can't grid-align), no end-grain rings, and
the default hue variation turns oak pink at large scale. V4's per-face `vx_rand`/`vx_grain` attributes and V2's end-grain
rings fix it; V6 found that swizzling the input vector gives grain along any axis. **Fold these into the group.**

## 4. No sun, no physical sky, no daylight exposure (V1, V5, V6)
Only `sky_world` (overcast gradient) and `world_fill`. **Add** `sun_sky(elevation, azimuth)` on the 5.3 Multiple
Scattering sky with the sun lamp calibrated to the sky's own disc (V5 `SKY_TABLE`, V6 `set_sun`), one compass convention,
per-preset auto-exposure keys (day 0.2, golden 0.14, night 0.05), clamp scaled with exposure, path guiding and ≥6 diffuse
bounces set explicitly in `setup_render`, and an `exterior` preset.

## 5. Lighting presets and fixtures are SFO-shaped (V3, V5)
Presets assume an LED cove, ceiling downlight grid and one -Y window. The only fixture is `recessed_downlight`.
**Add** presets that take windows + fixtures lists, and fixtures as assets with lights inside: lantern, candle, fire/hearth,
table lamp, sconce, pendant; `point_light(lumens, kelvin)` photometry; native blackbody instead of `kelvin_to_rgb`.

## 6. Missing material families (V1–V6)
brick + mortar (and a running-bond/grid layout helper), terracotta tile, packed/rammed earth, lime plaster, wrought/blackened
iron, firebrick + soot, embers, flame, candle wax, knit wool, linen/quilt cloth, rug with border/fringe, soil, grass, bark,
natural rock. All built in V2/V4/V5/V6 and ready to lift. Also split `SFO_StoneTile` into a surface group (`SFO_Limestone`,
which was excellent for rubble and ashlar) and the tile layout/carving.

## 7. Nothing domestic or outdoor (V3, V4, V6)
No bed, sofa, dining table, bookcase, chest, rug, lamps, textiles, firewood, kitchenware, large plants, curtains; no grass,
trees, terrain. V4 built ten block-style pieces (furniture.py), V6 terrain/trees/lawn/far hills. Library decor is sized for
0.25 m shelves and doesn't read at room scale.

## 8. Asset API friction (V3, V4, integrator)
- `assets.register(name, fn, mount, info)` instead of mutating BUILDERS/MOUNT/INFO/NAMES.
- `A.info(name, **params) -> bbox, mount` before building, and a returned size on every asset.
- Placement: `place(obj, surface=..., at=...)` / snap-to-surface; mount conventions differ per asset.
- One signature for `potted_fern`/`vase_ceramic` (assets.py vs decor.py differ until `decor.install()`).
- A shared prop-param schema: V3's layout params (`d`, `top`, `style`, `note`) didn't match V4's kwargs; the integrator
  had to translate them. Builders should ignore unknown keys or accept a documented common set.
- `delete(root)` (children are orphaned now), `book_row`/`fill_shelf`, `potted_fern(pot=None)`, `framed_print(art=...)`,
  generic `true_displacement(obj)`, `soften_edges(obj)`, instancing/LOD helpers, an aerial-haze group.

## 9. No grid builder
No voxel/grid layout → geometry; V1 built one (culled watertight shell, sub-blocks, panes as one window, bevels, tests).
Not needed for SFO, but it's the reusable piece that made this test possible.

## 10. Look and exposure (integrator)
Daylight shots come out pale: auto-exposure keys on the log-average, so a dark interior with bright windows is pushed
+3 to +6 EV and pale oak goes washed and pink-beige; golden hour reads only slightly warmer than day. The library needs a
house-style tone preset (AgX look + highlight roll-off + saturation) and exposure that meters a chosen region, not the
whole frame. 32 spp + OIDN smears fine grain at 960 px; finals want 256+ spp (V1/V5 recommend 1920 px, 256–768 spp).

## Integration bugs found
- Horizontal log beams (mantel, storey transom) show end-grain rings on their long faces: V2's `oak_log` defaults to axis Z
  and V1 doesn't pass a beam axis. The layout needs a per-block orientation field (axis x|y|z) like the post sub-block has.
- V6 `build_grass_hair` sets `material_slot = "vx_grass_hair"` but the material is `vx6_grass_hair` (TypeError). Fixed in
  integrate/overlay/v6-exterior/exterior.py.
- V1 and V5 both build the hearth and lanterns; the integrator lets V5 own fixtures (`lights=False`, V1 hearth removed).
