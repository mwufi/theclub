# P2 woods: wood figure v2

**Files**
- `materials.py` is a drop-in replacement for `lib/materials.py`. Only the wood code changed: `_group_wood` (SFO_WoodGrain), `_wood_material`, `m_wood_lattice_teak`, `m_wood_desk_walnut`, `m_wood_cabinet_oak`, `m_wood_slat_oak`, `m_lvp_floor_oak`, plus two DESCRIPTIONS strings.
- `materials_woods.diff` is the same change as a unified diff against the lib version from 2026-12-20. If P1/P3 also edit materials.py, apply this diff, or copy over only the functions listed above.
- `tools/wood_lookdev.py` is a look-dev scene script (floor+bench, curved slat wall via `architecture.slat_wall`, lattice via `architecture.lattice_wall`, credenza, desk), framed like the photos.
  Usage: `/opt/bvenv/bin/python tools/wood_lookdev.py OUTDIR [floor slats lattice credenza desk] [--res 480] [--samples 24]`
- `previews/`
  - `woods_before_after_vs_ref.png`: v1 | v2 | photo crop, one row per wood.
  - `room_4964_4965_v1_v2_ref.png`: the `arch_preview.py` room views, v1 | v2 | photo.
  - `material_previews_v1_top_v2_bottom.jpg`, plus the new `mat_*.png` thumbnails, which can replace `lib/previews/mat_*.png`.
  - `lookdev_floor_closeup.png`, `lookdev_slats_closeup.png`: 760 px close-ups.

**Public API.** Unchanged. `get(name)`, `NAMES` and the material names are the same, and so are all v1 `SFO_WoodGrain` inputs (same names, same order). New sockets and params were only added. Everything still maps in object space, with no UVs.

## SFO_WoodGrain v2
Growth rings are now concentric cylinders around a pith line `Pith Depth` behind the surface. The pith depth wanders along the grain, so the rings cut the face in flat-sawn **cathedral arches**. `Cathedral` blends from straight quarter-sawn stripes (0) to full flat-sawn (1). Ring spacing and latewood width vary from ring to ring.

New inputs:

| input | default | meaning |
|---|---|---|
| Cathedral | 0.6 | 0 = quarter/rift straight grain, 1 = flat-sawn arches |
| Pith Depth | 0.05 m | Smaller gives tighter, more frequent arches |
| Board Width / Board Length | 0 / 0 | > 0 lays out veneer leaves / boards (staggered rows). Each board gets its own pith position, figure offset, tone and hue. 0 = a single board. |
| Board Tone Variation | 0.12 | Per-board value + darkness spread |
| Board Hue Variation | 0.02 | Per-board hue shift |
| Streak Amount | 0 | Distressed dark dashes along the grain, clustered, plus thin mineral lines |
| Knot Amount | 0 | Small dark knots that bend the surrounding rings |
| Streak Color | #2e1a0e | Colour of streaks and knot cores |

New outputs: `Board Random` (0..1 per board) and `Streak` (mask). `Height` now includes streaks and knots.

## Materials (new `param:*` nodes in bold)
- **wood_lattice_teak**: muted orange-brown, matched to the IMG_4965 member colour. Mostly straight grain (cathedral 0.35). Leaves are 8.5 cm × 1.1 m, so members differ slightly in tone. Params: **cathedral, board_width, board_length, tone_variation, streak_amount, knot_amount, grain_vertical** + v1 params.
- **wood_desk_walnut**: taupe/medium brown with low-contrast grain, matched to IMG_4969 (the desks look like a muted laminate). 16 cm flat-cut leaves. Same params.
- **wood_cabinet_oak**: the credenza in IMG_4973 has **vertical** straight/rift grain in a warm orange, so the default is now `grain_vertical = 1` with low cathedral and ~12 cm leaves. Set `param:grain_vertical = 0` for horizontal grain.
- **wood_slat_oak**: paler, less saturated honey oak (matched to IMG_4972).
  - With geometry slats (`stripe_mask = 0`), per-slat identity now comes from **Random Per Island**. Every slat, and each segment above/below the panel joint, gets its own tone. This works on the curved wall, where the old stripe index drifted.
  - Variation: per-slat and per-segment brightness and warmth, panel batches of ~10 slats sharing a tone (video stills), ~14 % pale blonde slats, flat-sawn figure, a few streaks and knots.
  - New params: **slat_variation** (0..1), **segment_length** (2.4), **streak_amount** (0.25), **knot_amount** (0.12).
- **lvp_floor_oak**:
  - Plank-to-plank contrast through per-plank value, hue and saturation: **plank_contrast** (1.0).
  - Within-plank tone gradient and flat-sawn figure per printed design (8 designs).
  - Dark distressed dashes and knots matched to IMG_4964: **distress** (0.55), **knot_amount** (0.35). Distress also roughens the surface slightly.
  - Slightly darker and more saturated base colour. Specular is 0.35.

## Caveats
- The look-dev lighting is brighter than the room, so the floor looks paler there than in the photo. In the room render (`arch_preview.py`) it reads close to IMG_4964.
- Cost: the room views took 15–25 % longer to render than with v1 (4964: 23 s → 28.5 s; 4965: 28 s → 32.5 s, at 480 px and 32 samples). The extra time comes from the streak and knot Voronoi nodes. If that matters, set streak_amount and knot_amount to 0 on far surfaces.
- The lattice is built from separate objects whose local X runs along each member, so the grain follows the members. `board_width` (8.5 cm) is measured across that member's face.
