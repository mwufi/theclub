# S9 decor: plants, shelf dressing, props  (modules/decor.glsl, ids 700-799 + 1000-1099)

## What's in it
Shelf dressing on S7's two floating shelves on the end wall (IMG_4972, video), and the props in IMG_4964.

| piece | function (local point, z up, origin at base centre) | notes |
|---|---|---|
| fern | `decor_fern(q, seed, habit, n, faceAz, best)`, `decor_frond(...)` | each frond is a circular-arc rachis in a vertical plane; arc length s plus offsets give a frond frame where alternate pinnae are domain-repeated (swept to the tip, drooping, V-folded, lanceolate with crenate edge and auricle, tapering to base and tip). habit 0 boston (arching), 1 upright. 44 / 50 fronds. Fronds avoid the wall side (`faceAz`) and are clipped at the slat face / shelf above. Leaf = thin translucent (trans 0.22), 8 per-frond tints (ids 700-707), rachis 710 |
| hanging strands | `decor_strands(q, seed, rimR, n, faceAz)` | string-of-turtles style: flat round leaves spiralling down a stem, draped over the rim (711) |
| stacked vase | `decor_vase(q, seed)` (0.237 m; placed at scale 1.18 = 0.28 m) | 9-lobed tulip bowl with finer crinkles on a rounded pedestal, white glaze with grey drips (720) |
| stones | `decor_stones(q, seed, n)` | 5 flattened lumpy pebbles, soft contact faces, honed white with pits (721) |
| votives / glass | `decor_tumbler(q, r, h, wall)` | smoky votives (722), water glass (1010) |
| amber bowl | `decor_glassbowl(q)` | 0.26 m thick bowl with rolled rim (723) |
| books | `decor_book(q, hs, coverId)` | hardback lying flat: boards, rounded spine, page block with page lines, spine lettering that fades below 1-3 mm footprint (724-728) |
| relief map | `decor_mapframe(q, size, frameW, depth)` | 0.36 x 0.44 black box frame leaning on the wall, terraced cork land over slate water with contour lines (730-731) |
| laptop | `decor_laptop(q, openDeg)` | space-black aluminium, keyboard well with keycaps (dropped when footprint > 4 mm), trackpad, lid with black glass bezel and an emissive document UI (1000-1001) |
| small bowl | `decor_dish(q)` | white ceramic bowl on the middle desk (1011) |
| suitcase | `decor_suitcase(q, handleExt)` | ribbed hard shell, zip seam, telescoping handle up, carry handle, 4 twin spinner wheels (1020-1023) |
| backpack | `decor_backpack(q)` | tapered soft body, front pocket, zip seam, slumped straps, grab loop, ripstop (1030-1031) |

## Placement and sizes
- **Shelf dressing reads S7's constants** (`FUR_END_X`, `FUR_SH_Z0/Z1`, `FUR_SH_D`), so modules/furniture.glsl
  must be loaded before decor.glsl (it is in scenes/room.json and in my test scenes). When S7/S2 move the end
  wall or the shelves to the S13 refit, the dressing follows. At 23:00 that is wall x 6.20, tops 1.78 / 2.28,
  shelves 0.17 deep: the amber bowl is oval (0.26 x 0.17) and the books are 0.19-0.21 deep with spines a
  little proud of the front edge, so everything stays on the 17 cm shelf.
- Sizes and y positions come from a camera I solved for IMG_4972 from the shelf corners (`tools/cam_4972.json`,
  about 15 px residual at 1200 px) with the 0.52 m shelf spacing as scale: vase 0.28 m (Blender had 0.23),
  art 0.36 x 0.44, books ~0.33 long, amber bowl 0.26, stones 0.11 x 0.09, votives 0.105 / 0.125.
  Top shelf from the stone wall: map frame (y 6.22), votives (6.11 / 6.03), upright fern (5.67), stones (5.39).
  Lower shelf: boston fern (6.30), 3 books (5.88), amber bowl (5.44).
- Props are back-projected from IMG_4964 through its solved camera: the laptop is on the middle desk at
  (2.08, 6.27), not the left desk as in the Blender build; glass (1.90, 6.15); bowl (2.67, 6.26); suitcase
  (2.92, 5.40), its handle top lands at z 0.95 as in the photo; backpack (2.66, 5.28) slumped against it.
  All placement constants are the `DECOR_*` consts at the top of the module.

## Cost
- Everything is behind box tests against `res.x`; the two ferns share one loop body, and loops use a
  `DECOR_DYN0` (= int(min(gPixAngle,0))) bound so the compiler doesn't unroll them. Pinnae get thicker with
  `gFoot` so marching converges on sub-pixel leaves; keys, lettering and map terraces fade with `gFoot`.
- The ferns are the expensive part: a lateral pre-test and a bounding sphere per frond, then 4 pinna cells.
  Full room IMG_4964 preview at 360x480 takes ~70 s including compile with everything on.

## Test scenes and tools
- `decor_test.json`: full room + cameras `s9_4972` (solved), `s9_shelves`, `s9_top`, `s9_low`, `s9_fern`,
  `s9_desk`, `s9_bags`. `decor_mini.json`: woods + blockout + furniture + decor + lighting (compiles faster).
  `decor_studio.json`: same modules with a 3-softbox lookdev rig instead of the room lighting (the room's cove
  lighting needs hundreds of samples in that corner). `tools/mkcams.py` regenerates the cameras.
- With the current `scenes/lighting.json`, `--mode 1` previews need `--exposure -1.5` or they come out white.

## Previews
`compare_4972_lookdev_pt16.png` (photo | lookdev render from the solved camera), `compare_4964_room_preview.png`
and `compare_4972_room_preview.png` (full room, mode 1), `preview_top_shelf_pt16.png`, `preview_low_shelf_pt16.png`, `preview_desk_pt16.png`,
`preview_bags_pt16.png`.

## Known gaps
- The top-shelf arrangement in the photo is a mixed faux bouquet (some broader, lighter leaves). Here it is all fern.
- The hanging strands read as thin stems at room distance; their leaves only show in close-ups.
- No water in the glass. Glass is thin-walled (the tumbler's 4 interfaces would use up the bounce budget), so
  the amber bowl doesn't refract like solid glass.
- Book titles are abstract lettering, not real text.
- The backpack is a soft blob with straps; no buckles or mesh side pocket.

## Requests
- **S1 (renderer):** thin-sheet diffuse transmission would make the fern leaves glow properly. They use
  `trans 0.22, thin 1, rough 0.5` now, which goes through the rough thin-glass path.
- **S11 (lighting):** the laptop screen emits `bg * 3.2` (radiance units). Please scale it if it reads too
  bright or dark under the calibrated exposure.
