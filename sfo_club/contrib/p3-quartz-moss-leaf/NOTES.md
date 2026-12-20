# P3 — quartz_white, moss_preserved, plant_leaf v2

**Files**
- `materials.py` — full lib/materials.py with only `m_quartz_white`, `m_moss_preserved`, `m_plant_leaf` replaced (drop-in). `materials.diff` = unified diff vs current lib.
- `p3_builders.py` — just the three functions, if someone else also edited materials.py (merge by replacing the functions).
- `test_p3.py LIBDIR OUTDIR [quartz moss moss_disp leaf]` — look-dev renders (counter + slat wall, moss panel in teak frame, fern + single UV leaf).
- `p3_compare.png` — reference crop | v1 preview | v2 preview | v2 look-dev ×2, one row per material. `previews/` — all renders.

Public API unchanged: `get(name)`, same names, all old `param:` nodes kept. Object-space, no UVs required, scale applied.

## quartz_white (ref IMG_4973)
Calacatta-style: long meandering soft-grey veins running mainly along one direction, domain-warped (slow meander + small jaggedness),
width varies along the vein, veins fade in/out, soft halo, sparse diagonal hairline branches, faint wisps, cloud + speckle.
Veins slightly less glossy. 3D noise, so veins wrap continuously over the slab edge (as in the photo).
New params: `vein_angle` (deg about object Z, default 12; 0 = along object X), `vein_width` (1.0), `vein_color` (#858a90 → #7b8086).
Kept: `seed`, `vein_scale`, `vein_strength` (now 0.85), `base_color` (#f2f0ec).
Known: an occasional closed loop/curl where the noise iso-line closes; change `seed` if one lands somewhere prominent.

## moss_preserved (ref IMG_4967)
Clumps are now irregular: three overlapping domain-warped Voronoi dome layers (scales 31/42/60 per m) with per-clump random size,
plus 6 mm sub-balls, frizzy tips, broad undulation. Darker, bluer forest green with near-black crevices, patchy lighter tips,
dye-batch variation, sparse pale fibres.
**Displacement output added**: height (0..1) × `depth_m` → Displacement node → material output. Default
`m.displacement_method = "BUMP"` (fast, like stone). For real relief: `mat.displacement_method = "BOTH"` + subdivide the panel
(test used Simple subsurf level 8 on a 1 m quad, see `previews/moss_disp*.png`). The fine hairy tips stay on the Normal bump.
Kept params: `clump_scale`, `depth_m` (0.02), `dark_color` (now #12301a), `tip_color` (now #355c28), `seed`.

## plant_leaf (ref: the ferns are in IMG_4972 / video stills; IMG_4971 in the brief is the tree-ring print)
- Per-leaflet colour variation from **Geometry › Random Per Island** — each pinna in `assets.potted_fern` is its own island, so every
  leaflet gets its own value/yellow-green shift, plus rare dry/brown leaflets. Works on any plant mesh with separate leaf islands.
- Veins: fine reticulate network (Voronoi distance-to-edge, ~4 mm cells, object space, always on) + optional midrib and angled
  laterals from a UV map named **`leaf_uv`** (u 0..1 base→tip, v 0..1 across, midrib v=0.5) when `param:use_uv = 1`.
  → P5: if you give pinnae/leaves a `leaf_uv` layer, set use_uv=1 to get midribs.
- Underside (Backfacing) paler and more matte; translucency via Mix(Principled, Translucent) with a brighter yellow-green transmission colour.
New params: `seed`, `use_uv` (0), `lateral_count` (9), `variation` (0.5), `translucency` (0.35). Kept: `base_color` (#2e4f1e).

Render cost: each look-dev view renders in well under a minute at 640 px / 32–48 spp on the 4-core CPU; true moss displacement (subsurf 8) is noticeably slower than BUMP.
