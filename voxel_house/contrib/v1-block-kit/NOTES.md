# V1 block-kit: voxel builder engine

`blocks.py` turns a layout in the SPEC format into clean, render-ready Blender geometry. It's tested on a
6x6x4 vignette with every block and sub-block type, and on V3's real `house.json`.

```python
import sys; sys.path[:0] = ["/home/claude/lib", "/mnt/project-files/voxel_house/contrib/v1-block-kit"]
import blocks as B
r = B.build_layout("/mnt/project-files/voxel_house/contrib/v3-house-design/layout/house.json", seed=0)
r["shell"], r["sub"], r["windows"], r["leaves"], r["lanterns"], r["hearths"], r["cameras"], r["stats"]
B.build_block("brick", (0, 0, 0))                          # one block
B.build_block("stair", (2, 0, 0), block="oak_planks", facing="+y")
```
`build_layout(path_or_dict, collection=None, seed=0, bevel=0.004, merge=False, use_v2=True, lights=True,
cameras=True, leaves_density=220, layout_lanterns=True)`

## What gets built
| object | contents |
|---|---|
| `VOX_shell` | All opaque full blocks as **one welded multi-material mesh**. Faces between two opaque blocks are culled. Faces toward air, glass, leaves or a lantern are kept. There is one quad per exposed face on the integer lattice, so the mesh is watertight with no T-junctions (the tests check for 0 boundary edges). A **Bevel modifier** (4 mm, 2 segments, 30° angle limit, harden normals) rounds every convex and concave block edge as real geometry. Coplanar neighbours stay flat, and the shader decides whether a 1 m joint shows (see below). |
| `VOX_sub` | Sub-blocks as one multi-material mesh with the same bevel. Faces lying flat against an opaque block are culled. Slabs, posts and stairs get a tilt of up to 0.3° plus up to 1 mm of shift. The tilt is scaled down on long pieces so no point moves more than about 2 mm, which stops a 4 m post poking into the ceiling. Fences and panes stay true so rails and worktops line up. |
| `VOX_window*` | Each connected group of `glass` cells becomes one window: a single continuous 6 mm pane on the mid plane, with a 60 x 100 mm timber frame on the perimeter only. A 2x3 window is one pane, not six glass cubes. |
| `VOX_leaves` | Real leaf geometry, not alpha cards. 220 folded 7-vertex leaves per cell, packed toward exposed faces, around a dark twig core that stops light shining straight through. |
| `VOX_lantern_*` | A blackened iron cage, four 3 mm glass panes, a wax candle, an emissive flame and a real point light (180 lm, 1900 K). A lantern hangs on a chain if there is a solid block above it, otherwise it stands. Layout `lights[]` entries with `"kind": "lantern"` (plus an optional `hang_from_z`) are also built. |
| `VOX_hearth_*` | A stone firebox with a 0.72 x 0.62 m opening and a sooty cavity 0.75 m deep, with two logs, an ember bed (blackbody 1300 K emission on voronoi cracks) and a warm area light. Facing comes from `layout["hearths"]`, otherwise it's the first horizontal side with air. Its outer faces are culled against neighbours. V5 owns the fire itself. |
| cameras | Built from `layout["cameras"]` (36 mm sensor, `lens_mm`). |

### Sub-blocks
All sub-blocks take `block` as the material id.
* `slab`: `half` is `bottom` (the default) or `top`.
* `stair`: `facing` is the direction you walk up toward (same as V3). `half: top` gives an upside-down stair.
* `post`: 0.25 m by default (`width`). Uses V3's fields: `axis` x|y|z, `length` in blocks (starting from the cell's min face) and `align` such as `"-x,-z"`. The older `base` and `height` fields also work.
* `pane`: `facing` is the pane normal, ±x, ±y or ±z (+z gives a 62.5 mm worktop). `align` pushes the pane to that face of the cell. `thickness` sets its thickness.
* `fence`: with `axis` (V3 style) you get a railing: hand rail, mid rail, newel at the min end, a closing newel at the end of the run, and three balusters per cell. `align` such as `-y` pushes it to that side of the cell. Without `axis` you get a 0.25 m post with two rails that auto-connect to neighbouring fences and solid blocks.

### Per-block variation (for V2)
* **Face attributes** on shell and sub faces: `block_rand` (0..1, a hash of cell and seed), `block_cell` (vector), and `block_type` (an index into `BLOCK_TYPES`).
* **`VOX_BlockInfo` node group** recomputes the cell, `Rand` and `Local` (0..1 inside the block) from position alone, plus `Seam` (0 on a block joint in the face plane). It works on merged n-gons and on any mesh.
* **`add_block_variation(mat, tone, hue, rough, seam_depth, seam_width, seam_darken, seed)`** adds per-block tone, hue and roughness jitter to any Principled material. It can also add a V-groove joint bump. It's idempotent, and its parameters are on `vox:*` Value nodes. The stand-ins use `VARIATION`: stone gets joints, planks get tone only.
* **Material lookup:** `BLOCK_MATERIALS[id]` (a name or a callable) wins first. Next is **V2's `block_materials.get(id)`**, picked up automatically from `contrib/v2-block-materials/` (or `$VOX_V2`). After that come the library stand-ins in `_standin()`.
* **`window_glass(mat)`** makes a pane copy of any glass material. Shadow rays pass through it with about 88% transmittance. See gap 1.

### Merging
`merge=True` dissolves coplanar faces of the same material into n-gons. It keeps the lattice vertices on their borders, so the mesh stays watertight and per-block variation still works through the shader. On the house it takes the shell from 1401 to 164 faces, but tris only fall from 7.1k to 6.3k after the bevel. It's off by default: the saving is small, and per-face `block_*` attributes are lost on merged faces (`VOX_BlockInfo` still works).

## Cost (CPU, 4 cores)
| scene | base faces | tris after bevel | build time |
|---|---|---|---|
| vignette 6x6x4, every type | 1,820 | 6,162 | 1.5 s |
| V3 house 14x10x10 (38 sub-blocks, 11 windows, hearth, lanterns) | 4,188 | 32,294 | 1.7 s (materials included) |
| house with `merge=True` | 2,951 | 31,498 | — |

Most tris come from the bevelled sub-blocks (10k). Geometry won't be the bottleneck.
Renders at 960 px: the vignette took 80 s at 64 spp. The house took 70–86 s per camera at 32 spp with sun and sky only.
**Recommended final settings:** 1920 px, 256 spp, adaptive threshold 0.01, light tree on, path guiding on, OIDN denoising, and caustics off (window panes use `window_glass`). Keep the bevel at 4 mm / 2 segments, or use 3 segments for the 0.5 m detail shot.

## Files
* `blocks.py`: the engine.
* `tools/test_blocks.py`: 17 geometry checks, all passing. They cover culling counts, a watertight shell before and after the bevel and with merging, material slots and attributes, facing in all four directions, a closed outward stair of volume 0.75, culling of a slab on a block, a 2x2 window as one object, and the tilt limit.
* `tools/vignette.py`: the test vignette. `vignette_layout.json` is its layout.
* `tools/house_test.py`: builds V3's `house.json` and renders its cameras with a simple sun and sky.
* `previews/vignette_wide.png`, `previews/vignette_close.png` (shows the bevel, lantern and hearth), and `previews/house_through_v1.jpg` (V3's house: great room, hearth, kitchen; materials are stand-ins and lighting is a test rig).

## Library gaps
1. **`glass_clear` blocks all direct light behind a window.** It's a refractive solid, and with caustics off (the library default) Cycles sends no sun or sky light through it. My first house render was black inside. *What I did:* `window_glass()` mixes in a Transparent BSDF on shadow rays. *What the library should offer:* a `thin_glass` or `architectural_pane` material, or a `param:shadow_transparent` switch on `glass_clear`, plus a note in `lighting.setup_render`.
2. **There's no way to make variants of a material.** `M.get(name)` returns one shared datablock, so two differently tuned copies (white wool versus grey carpet, 1 m planks versus LVP) need a hand-written copy-and-set-`param:*` helper (`_copy_lib`). *What the library should offer:* `M.variant(base, new_name, **params)`.
3. **The materials have no per-instance or per-cell variation input.** Every library material uses object-space coordinates only, so a wall of 30 blocks reads as one continuous slab. *What I did:* an injector (`add_block_variation`) and `VOX_BlockInfo`. *What the library should offer:* a standard `Variation` input on every material, driven by Object Info Random or a named attribute, plus an optional grid or joint mask.
4. **The library is missing these materials:** brick with mortar, clay tile, packed earth, soot, embers, candle wax and candle flame. I built stand-ins: `_simple()` uses Blender's brick texture, and there are ember and flame emission materials. V2 is replacing these with proper ones.
5. **`SFO_BoxCoords` has no block-local or end-grain mode.** The wood group can't put end grain on log ends, and the grain axis is one global `grain_vertical` switch, so log blocks show side grain on their top faces. That's V2's to fix, but the coordinate group should expose a per-face axis choice.
6. **`lighting.py` has no point-source helpers.** There's no candle, lantern, fire or practical-lamp light, and `lumens_to_watts` only covers area lights and spots, so I used a rough lumens / 15 for the 180 lm point light. *What the library should offer:* `point_light(lumens, kelvin, radius)` with correct photometry.
7. **`setup_render` doesn't turn on the light tree or path guiding**, and it has no setting for an interior lit only through windows. I set those flags by hand. `sky_world` has no sun, and there's no `sun(azimuth, elevation)` helper. I got the sun direction backwards on the first try.
8. **No bevel or edge-softening utility.** Everything in the library is built with sharp edges. A shared `soften_edges(obj, width, segments)` (the bevel modifier settings above) would help every builder.
