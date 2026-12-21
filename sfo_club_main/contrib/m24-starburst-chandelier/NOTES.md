# M24 starburst-chandelier

An ORIGINAL branching cluster chandelier for the 2nd star oval (IMG_4975, 4985, 4991): a dense, flat-crowned cloud of
fine rose-copper wire stems that fork two or three times, each tip carrying a small glowing opal "seed-leaf" diffuser.
It's in the spirit of the photographed fixture, but the growth, the diffuser form, the hub, the canopy and the grippers
are our own design. No maker's name, logo or product geometry is copied.

**Module:** `main_starburst_chandelier.py`. It uses only bpy/mathutils. If the library's `lighting_physical.py` is
importable, it takes `EFFICACY` and `cct_rgb` from there, so it follows the same lumens convention as Q2/M25. Otherwise it
uses an identical local copy. It doesn't edit `lib/`.

```python
import sys
sys.path.insert(0, "/mnt/project-files/sfo_club/lib")      # optional (photometry helpers)
sys.path.insert(0, "/mnt/project-files/sfo_club_main/contrib/m24-starburst-chandelier")
import main_starburst_chandelier as SC
root = SC.build_starburst_chandelier(location=(-4.65, 20.2, 2.4), rotation_z=0.0, collection=coll, seed=0,
                                     ceiling_z=3.45)
SC.set_brightness(root, 0.6)   # dim later without rebuilding
```
`location` is the **centre of the cluster** (M0: (-4.65, 20.2, 2.4), med-low confidence). `ceiling_z` is the absolute
height of the canopy, so the cables always reach it. The root is the Empty `M24_starburst_chandelier`. Its children
(identity parent inverse) are:
- `M24_frame` (hub, stems, beads, ferrules: copper)
- `M24_diffusers` (opal leaves, emissive)
- `M24_suspension` (canopy, grippers, steel cables, power cord)

The parts also have their own builders: `build_frame`, `build_diffusers(leaves, ...)` and `build_suspension`.

## Size, fitted to the photos
- From 4975 (high-confidence camera, 23.6 m away) and 4985 (19.3 m), the cluster is **≈1.10 m wide × ≈0.60 m tall**.
  Both views agree within 5 %.
- It's flat-crowned and fuller below, so the envelope is a superellipse crown (exp 3.2, 0.25 m up) on an ellipsoidal
  belly (0.35 m down).
- In 4991 the diffusers are ≈70 mm long, drop-shaped, with slim necks and bright LED ends. The long straight stems
  show between them.
- There are ~200 diffusers. 4985 shows a solid cloud of overlapping glows.

## How it's grown (leaf-first)
1. Leaf centres are dart-thrown through the envelope volume with a minimum gap. The skin is slightly denser
   (`skin_bias`), and the hub core and the cable cone are kept clear.
2. The leaves are grouped by direction (k-means) into `n_arms` hub arms. Each group is then split 2 or 3 ways again
   and again. Each fork sits `fork_frac` of the way toward its group's centroid.
3. The structure follows the light, like a hand-bent fixture. The cloud fills evenly instead of reading as a hollow
   shell, which was the problem with outward recursive growth (tried first and rejected).
4. Wire radius follows the number of tips carried (pipe model): 0.85 mm at a tip, up to 2.4 mm at the hub.
5. Every stem is a swept tube with a slight bow. There are solder beads at forks and crimped ferrules with a lip
   under each diffuser.

## Parameters (`SC.DEFAULTS`)
| key | default | meaning |
|---|---|---|
| radius, top, bottom, top_exp | 0.55, 0.25, 0.35, 3.2 | envelope (m from the centre) |
| n_leaves, min_leaf_gap, skin_bias | 210, 0.066, 0.35 | diffuser count and spacing |
| n_arms, three_way, fork_frac, bend | 18, 0.35, (0.35, 0.6), 0.05 | branching |
| leaf_outward | 0.20 | how far each diffuser turns from its stem toward radial |
| stem_r_tip, stem_r_max | 0.85 mm, 2.4 mm | wire radii |
| leaf_len, leaf_w, leaf_th, leaf_len_jitter | 70, 40, 33 mm, ±10 % | diffuser size |
| hub_r, canopy_d, n_cables, ceiling_z | 36 mm, 150 mm, 3, 3.45 | hardware |
| lumens, kelvin | 3200, 2700 | total delivered light |
| hot_spot, tip_fade, leaf_var | 2.0, 0.55, ±0.18 | glow profile on each diffuser |
| lit | True | False gives an unlit fixture |
| segments | 12 | tube sides |

`seed` changes the whole growth (see `previews/seed_variants.jpg`).

## Materials
- **M24_copper_stem**: rose copper metal with object-space tarnish mottling and roughness drift (0.18–0.34), so the
  wires sparkle in highlights.
- **M24_opal_diffuser**: opal acrylic (slight SSS) under a clear moulded skin (coat, roughness 0.04). The skin gives the
  sparkle.
  - Emission is photometric: mesh strength = lumens / EFFICACY / (π · area), normalised by the mean of the glow
    profile, so `lumens` is what the fixture actually emits.
  - Each leaf is brightest at its LED neck (`param:hot_spot`) and fades toward the tip (`param:tip_fade`), with a
    per-leaf scatter (`param:leaf_var`).
  - The mesh carries two attributes: `leaf_t` (0 at the neck, 1 at the tip) and `leaf_rand`.
  - Tweak `param:strength_scale` or call `set_brightness()`.
- **M24_steel_cable** and **M24_cord**: the steel aircraft cables, and the clear-jacket power cord.
- Each diffuser also has a moulded parting rib along its two edges, which catches a fine highlight line.

## Cost
- Build: ~0.5 s. The geometry is ~57k verts of diffusers, ~43k verts of frame and ~1k verts of suspension.
- Renders: 4 CPU cores, light tree + path guiding, 64 spp adaptive + denoise:
  - hero 1024 px: 3.3 min
  - macro 1024 px: 4.4 min
  - context 960 px: 2.5–3 min
- The ~200 small emitters are handled well by the light tree. No proxy lights are needed.

## Previews (`previews/`)
- `ref/compare_photo_vs_render.jpg`: photo crops from 4991 and 4985 next to renders from the same bearings, in a simple
  stand-in set.
- `hero.png`, `macro_lowexpo.png` and `hero_sheet.jpg`.
  - The macro is exposed −3 EV so the diffuser glow profile, the ribs, the beads and the ferrules read. At room exposure
    the diffusers clip, as they do in the photos.
- `context_4991.png`, `context_4985.png` and `seed_variants.jpg`.
- `ref/ref_crop_*.png`: the photo crops. Everything with photo pixels is under `previews/ref/`, which the public GitHub sync skips.

`tools/render_m24.py <view> <out> [res] [spp] [seed]` re-renders a view: hero, macro, under, context or far. The env
variables EXPO and LUMENS override the exposure and the light output.

## For M25 / M28
- `M24_diffusers["sfo_lumens"]` and `["sfo_kelvin"]` are set for the light-rig bookkeeping.
- The photos are blown out at the fixture (phone HDR), so match exposure on the room, not on the leaves.
- If the camera needs a glow halo like the photos, add it in the compositor (glare). It isn't baked in.
- The position is M0's med-low estimate. Re-pin it once the 2nd oval is measured.
- M1 exposes the 2nd oval's drum canopies as `root['m1_canopies']`. Hang the chandelier from that drum's underside: set
  `ceiling_z` to it, and keep the cluster centre on the drum axis if the photos allow.
