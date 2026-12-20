# P5 plants and decor v2

`decor.py` holds drop-in v2 builders for `potted_fern`, `vase_ceramic`, `stacked_stones_decor`, `book_stack` and
`small_framed_art`. They keep the same names and every old parameter, and they return a root Empty just like the
assets.py builders. They match the two floating shelves in the back-right nook. Sources: IMG_4962.mov frames at
0.5 s, 0.75 s and 1.3 s, plus video_0.5.jpg.

Previews: `previews/compare_shelves.png` (reference | v1 | v2, same shelf vignette), `previews/decor_v2_sheet.png`
(close-ups), and single PNGs. Scripts: `tools/` (shelf_vignette.py v1|v2 out.png, closeups.py outdir res spp,
smoke.py tri counts).

## Using it
```python
import assets as A, decor as D
D.install()        # A.BUILDERS/INFO now point at v2; cached v1 prototypes are dropped; adds A._VASES["stacked"]
A.build("potted_fern", location=..., habit="upright", seed=4)   # top shelf
A.build("potted_fern", location=..., habit="boston", seed=21)   # lower shelf
```
To merge into assets.py, either call `decor.install()` at the end of assets.py (decor imports assets, so do it
from the scene script or with a lazy import), or move the functions in. They need `MB, catmull, _root, _link,
_frames, _mitre_frame, _VASES` from assets.py.

## What changed, per asset
| asset | v2 | params (new in **bold**) |
|---|---|---|
| potted_fern | 84 fronds, each with ~30-35 **alternate** pinnae. Pinnae are 7-point lanceolate, crenate, with an auricle base, folded and drooping. Rachis is tapered. Fronds rise out of the pot first, then arch, and are pushed outside the vase wall so none clip through it. Colour varies per frond and young tips are lighter (face attributes `leaf_rand`, `leaf_t`, `leaf_kind`, read by `prop_fern_leaf` = a copy of `plant_leaf` with an HSV node inserted, so it picks up P3's leaf changes). **Trailing grey-green strands** hang over the rim, as seen on both shelf vases. **habit="upright"** gives taller fronds plus light broad-leaf sprigs for the top-shelf mixed arrangement. `seed` changes every random choice. | pot (default **"stacked"**), pot_height (None → 0.23 stacked / 0.19), fronds=84, frond_len=(0.15,0.27), droop, seed, pot_material, **habit, trailers=8, broadleaf (None → 0/7), leaf_detail 0..2, glaze** |
| vase_ceramic | New default style **"stacked"**, the two-piece shelf vase: a 9-lobed bowl on a waisted pedestal, 0.23 m tall. The bowl can take soft grey drip glaze (`prop_ceramic_streak`). Old styles are unchanged. | style="stacked", height (None → 0.23/0.16), material, **lobes, lobe_depth, glaze="streaked"\|"matte"** |
| stacked_stones_decor | 5 flattened, slightly lumpy pebbles with soft contact faces and lateral jitter, about 0.10 W x 0.115 H. Material is `prop_stone_white` (honed, pitted). | count=5, base=0.052, seed, **material, taper, thickness, jitter** |
| book_stack | 4 cloth hardbacks (`prop_book_cloth_white/cream/grey`, linen weave). Boards overhang by 3 mm, spines are rounded, the page block has page lines (`prop_book_pages_v2`), and each book is rotated a little. | count=4, seed, covers, **size=(0.27,0.19), titles** |
| small_framed_art | Carved-wood bay map with real relief: a 3 mm grid displaced 2.5 mm, tan fibrous land over charcoal water, and a seeded coastline (`prop_art_baymap`, reads point attribute `land`). Default size is 0.22 x 0.34 (measured against the vase in the 1.3 s frame), frame 14 mm. | w=0.22, h=0.34, frame_w=0.014, depth, lean_deg, **art="baymap"\|<material>, relief, seed, grid** |

Changed defaults: potted_fern pot is now "stacked" (0.23 m), vase_ceramic style is now "stacked", stones count
is 5, books count is 4, and small art is 0.22 x 0.34. Pass the old values to get the v1 sizes back.

Triangle counts: fern 139k (boston) / 143k (upright) at leaf_detail=2, about 95k at leaf_detail=1. Vase 23k,
art 14k, stones 7.6k, books 1.5k. Each builds in under 0.3 s.

## Known gaps
- The plant uses one leaf material driven by attributes. Leaves have no vein texture of their own; P3's plant_leaf supplies that.
- Real top-shelf foliage is a mixed artificial arrangement. "upright" approximates it but is less bushy and dark than the photo.
- The vase's grey drips are subtle, and the real bowl has more crinkled vertical folds.
- The vignette lighting is a test rig, not lighting.py. The black frame and shelves look grey under it.
