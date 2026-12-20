# Q7 plants-real: ferns and shelf foliage built from botany and physics

`plants_real.py` is a drop-in replacement for the `potted_fern` builder. It keeps the same name, and every old
parameter still works. It builds the mixed arrangement on the two end-wall shelves (IMG_4972, video_0.5):

| part | botany | how it is built |
|---|---|---|
| Boston fern fronds (*Nephrolepis exaltata*) | ~70 fronds, 0.25 to 0.42 m long. Alternate, sessile, linear-lanceolate pinnae with an acroscopic auricle, a crenate margin and an acute tip. The stipe is bare for about the first 12 %. Pinnae ascend toward the frond tip and shrink there. | The rachis is solved as a **tapered elastic rod (Euler elastica)** under its own weight plus the weight of its pinnae (`elastica()`). EI ∝ (1−0.8s)³ and the load follows the pinna-length profile. There is an intrinsic crown arch, and the load is ramped in so it converges. Inner fronds are stiff (α = wL³/EI ≈ 1 to 6), outer fronds arch (5 to 13), and a cascade side hangs (9 to 16). Each pinna sags under gravity in proportion to how horizontal it is, has a V-fold along the midrib and a slight wave, and has 19 stations along its length × 5 across. Fronds collide with the vase and the wall. Against a wall the crown spreads along it. |
| Croziers | 2 or 3 young fronds in the crown, rolled in a circinate (logarithmic) coil, with furled pale pinnae and scaly stipes | spiral tube + small folded pinnae |
| Maidenhair (*Adiantum raddianum*) | Black wiry stipes, alternate pinnae, and fan-shaped pinnules with lobed outer margins on hair stalks. Lighter, yellower and more translucent than the fern. This is the light filigree on the lower-shelf vase. | elastica stipe, branch tubes, batched fan meshes |
| String-of-pearls (*Curio rowleyanus*) | 6 to 7 mm spheroid leaves with an acute mucro and the species' translucent "window" stripe. Spiral phyllotaxis about every 1 cm, smaller pearls at the growing tip, purplish stems. | **Verlet rope simulation** (`rope_sim()`): gravity, inextensible 6 mm segments, bending stiffness, damping, and collision with the actual lathe profile of the vase (radial push-out, or lift onto the rim), with the shelf top (with friction, so long strands come to rest there) and with the wall plane. 14 to 16 strands per pot. |
| Topping | Preserved sheet moss over dark potting soil | displaced cushion (two-octave noise) + 2.5k fibrous sprigs |

## Materials (created on first use)
- `plant_real_leaf` is two-sided. The **front** is dark waxy green with cuticle gloss (rough 0.34, IOR 1.47), and
  the midrib and free veins (about 55° to the midrib, about 1.2 mm apart) show as grooves. The **back** is paler
  and matte, with lower specular (hairy), raised veins and **two submarginal rows of brown sori**. Sori appear
  only on mature fronds (about 70 %) and only on the underside. That matters here, because the photo camera looks
  up at the shelves. About 30 % of the light is diffuse transmission in yellow-green, so backlit fronds glow.
  Colour varies per frond, frond tips are lighter, and maidenhair and croziers are lighter and yellower. A faint
  **dust** film, broken up by noise, sits on up-facing front surfaces (`dust=0.12`). Everything is driven by the
  per-pinna UV (u base→tip, v across, midrib at v = 0.5) and the face attributes `leaf_rand`, `leaf_t` and
  `leaf_kind` (0 fern, 1 maidenhair, 2 young, 3 moss, 4 pearl).
- `plant_real_stem`: fern rachis green with brown scales toward the base. Maidenhair glossy black, pearl stems
  purplish green, croziers pale.
- `plant_real_pearl`: **subsurface scattering** (radius scale 2.5 mm, red/green-weighted), waxy coat, and the
  darker translucent window stripe.
- `plant_real_moss`: mottled olive, yellow-green and brown, with sheen (fibre) and a little translucency.

## Using it
```python
import assets as A, decor as D, plants_real as PR
PR.install()          # runs decor.install() (P5 v2 decor) then routes A.build("potted_fern") here
A.build("potted_fern", location=..., rotation_z=..., habit="upright", seed=4)   # top shelf
A.build("potted_fern", location=..., rotation_z=..., habit="boston", seed=21)   # lower shelf
```
To use it in scene/build_scene.py, add two lines after `DECOR.install()`:
```python
import plants_real as PLANTS
PLANTS.install()
```
`tools/build_scene_q7.py` is build_scene.py with exactly that change (switch it off with `Q7_PLANTS=0`), plus
two close-up cameras: `q7shelf` (both shelves from below, like the photo) and `q7top` (top shelf).

Parameters: `habit` ("upright" | "boston"), `seed`, `fronds`, `frond_len`, `droop` (scales gravity, 0 = rigid),
`trailers` (pearl strands), `maidenhair`, `croziers`, `cascade` (hanging fronds on one side), `wall_clearance`
(distance from the pot centre to a wall at local +Y, 0.12 on the shelves, `None` = free-standing),
`leaf_detail` 0..2, `moss`, `moss_sprigs`, plus the old `pot`, `pot_height`, `pot_material` and `glaze`.
`broadleaf` is still accepted and maps to the maidenhair count.

## Cost
- Build: about 2.0 to 2.5 s per plant (the numpy batches, the elastica and the rope sim are all vectorised).
- About 750k to 830k triangles per plant at `leaf_detail=2` (P5 v2 was about 140k). `leaf_detail=1` is
  roughly half. Use 1 for plants further than about 3 m from the camera.
- Render: in the room (1024 px, 64 spp, CPU, 4 threads) the close-up shelf view takes about 5 min. The plants
  add little to that because Cycles BVH handles the thin geometry well.
- Recommended final settings for close-ups: 128 to 256 spp, `cycles.use_guiding = True`, transmission bounces
  of 6 or more (already the default), and OIDN with albedo and normal passes. Leaf translucency converges
  slowly at 64 spp, so expect a slightly mottled look in shadowed frond interiors at preview settings.

## Files
- `plants_real.py`: the module (needs `assets.py` and `decor.py` from lib/).
- `tools/build_scene_q7.py`: the scene builder with Q7 switched in, plus the q7 cameras.
- `tools/lookdev.py`: an isolated rig with a black shelf and warm wall. Args: `out.png res spp front|close|under|macro|macro_under|top`.
- `tools/pinna_test.py`: renders single pinnae, top and underside (shows veins and sori).
- `previews/`: before/after in the room next to the photo, and macro look-dev frames.

## Known gaps
- The real shelf plants are an artificial arrangement, so their colours are a bit more uniform than live
  foliage. This version uses live botany, as the brief asked.
- Fronds do not collide with each other, only with the vase, wall and shelf. In dense crowns a few pinnae
  interpenetrate, which is invisible at shelf distance.
- Pinna teeth are geometry (9 per side), so they read as slightly polygonal under 10 cm.
