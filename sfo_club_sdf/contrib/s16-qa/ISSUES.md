# S16 photo-match QA: ranked issues

Biggest visible mismatches between the photos and the SDF room, most important first. Each has an owner, a
crop (`crops/`), and a concrete fix. Sheets per round are in `renders/qa_<round>/`:
`<cam>_prev.jpg` (preview, layout only) and `<cam>_pt.jpg` (path traced, 16 spp + OIDN, 300 px). Each sheet has
four panels: photo | render | edges (red photo, cyan render, white both) | log-luminance difference (red = render brighter).
Tools: `tools/qa/round.sh`, `sheet.py`, `pairs.py`, `crop.py`. IMG_4963 renders with `tools/qa/room_4963.json`
(door open, `ARCH_DOOR_OPEN`), as in the photo.

## Round 1 (22:13-22:40, cameras: core/cams.json + early S13)

| # | issue | owner | crop | fix |
|---|---|---|---|---|
| 1 | **No LED cove glow, so the ceiling is dark.** In 4964/4965/4968/4972 the photo has a bright warm line along the soffit's inner edge, and the ceiling field is lit by it (it's the brightest surface in the room). In the render the field is a dim, even brown and the cove line can't be seen at all. | S11 (S2 for the slot) | crops/01_cove_ceiling_4964.jpg | Check that the cove rects (z 3.04, behind the 3.07 fascia lip) actually reach the field through S2's 3.07-3.12 slot: render `--mode 0` with only the cove lights, looking up. Make the visible strip in the slot emissive (lighting.glsl), so the bright line shows from below as it does in the photo. Target: the field next to the cove at about 2x the wall's luminance. |
| 2 | **Exposure and white balance.** The render is about 1.5 EV darker than the photos (median luminance, 4964/4965/4973), and it reads orange/salmon: the oak credenza in 4973 is salmon, the stone pinkish, the LVP pink-beige. The photos are warm cream but neutral-er. | S11 | crops/03_wb_oak_floor_4973.jpg | +1.5 EV, and WB ~600-800 K cooler. Calibrate on the print mats (photo: near-white with a slight warm cast) and the carpet (photo: neutral grey). |
| 3 | **The stone reads as flat brick.** At 4965/4973/4964 distance the photo wall is strongly sculpted (light and shadow on every tile, diagonal facets). The render shows a regular grid of dark joint lines with little relief, like subway tile. Preview mode shows near-black pixels in the joints at every distance. | S14 (stone) | crops/02_stone_relief_4965.jpg | Joints are nearly invisible in the photos: make them shallower and lighter (not dark grout). The carve relief has to carry the look, so keep a few mm of real normal variation past the geometry LOD. Re-check after #1, because the photo's relief comes from the cove light grazing down the wall. |
| 4 | **The ceiling grid and devices don't read.** The photo shows the 2x4 T-bar grid clearly at room distance, plus a big square supply diffuser with louvres. In the render the field is smooth, with no grid lines, and the diffuser is just an outline. | S2 (grid), fixtures (diffuser) | crops/01_cove_ceiling_4964.jpg | The 1.5 mm proud tee is sub-pixel at 4 m, so draw the tee as a material line (lighter, 24 mm wide face + a thin dark shadow line) that LOD-fades by `gFoot`, not as geometry alone. The diffuser needs its stepped square cone louvres (darker rings). |
| 5 | **The lounge through the glass is too dark under an over-bright ceiling (4963).** In the photo the lounge is bright and busy (people, armchairs, cove ring, lit columns) and the starry ceiling is bright but not blown. In the render the perforated ceiling clips to white and the floor zone is dim. | S10 + S11 | crops/04_lounge_4963.jpg | Lower the star backlight about 1-1.5 EV and add the lounge's ambient/cove-ring light, so the people zone sits about 1 EV below the ceiling. |
| 6 | **The LVP floor is too pale and flat.** In 4973/4974/4964 the photo floor is a mid honey-brown with clear plank-to-plank contrast and dark streaks. The render's is pale and nearly uniform. | S5 woods (done) | renders/qa_r1/IMG_4974_pt.jpg | Albedo about 25% darker, with more plank-to-plank variance. Re-judge after #2. |
| 7 | **The print stamps are too small and too light.** In the photos the ink stamp fills about 75-80% of the mat opening and is near-black indigo. In the render it's about 45-50% and mid grey-blue, and in 4971 the rings look like blocky polygons. | S8 fixtures (done) | renders/qa_r1/IMG_4965_pt.jpg | Scale the stamp and darken the ink. (Print centres were fixed by S16 at 22:47: plan_v2 x 0.715/2.296/3.852.) |
| 8 | The end-wall data outlet above the credenza (4973, black plate on the slats) is missing. | fixtures (done) | renders/qa_r1/IMG_4973_pt.jpg | Add it at plan_v2 `end_wall_outlet`. |
| 9 | The chairs read brown, not black, with dull frames (4964/4965 PT). | S11 first (WB), then S6 | renders/qa_r1/IMG_4964_pt.jpg | Re-check after #2. If they're still brown, darken the leather albedo and raise the aluminium's specular. |

## Round 2 (22:44-23:12, S13 cameras, renders/qa_r2/)

Fixed since round 1: the print positions follow plan_v2 now (S16 edit, then S8 v3 with larger, darker stamps).
IMG_4963 renders with the door open. IMG_4967 has a real camera (S16 fit on the moss triangle, scenes/cameras.json).
S13's other close-up cameras (4968-4972) all line up: edge recall is 0.83-0.87 on 4969/4971.

Still open, in order:
1. **(#1 + #2) The lighting level is the biggest gap.** Path-traced median luminance vs photo: 4969 x0.12,
   4965 x0.16, 4974 x0.22, 4964 x0.37, 4963 x0.41, 4973 x0.66. That's 1.5-3 EV under, and worst on the desk wall
   (4969). There's still no visible cove line and the ceiling field is dark. S11 calibrated "+1 EV on the 4964 wall"
   before S1's core v1 (new camera/exposure path + OIDN) landed, so check whether the exposure convention changed
   (S1 + S11).
2. (#3) The stone still reads as brick at 3-6 m in this round's renders. S14 pushed shallower joints + 9 designs
   around 22:54, after this round's sync: re-check in round 3.
3. **New: the bench is straight, the photo's is a crescent** (4974, crops/11_bench_4974_r2.jpg). The photo bench
   curves with the partition and its oak front is convex. modules/arch.glsl is still S2's v1 straight arc. S19 is porting
   contrib/s2-arch/arch_v2_candidate.glsl (plan_v2 partition + crescent bench).
4. New, minor: in 4973 a chair and the end of desk 3 sit about 0.1-0.3 m further toward the credenza than the photo's
   (crops/10_chair_desk_4973_r2.jpg). Re-check after S19's 11 cm end-wall fix before moving anything.
5. New, minor: in 4967 the lattice member below the 1.89 rail under the moss triangle leans the other way from the
   photo's. The photo shows a '+' member (going down-left) meeting the rail at about y 4.55; layout.json has
   '-4.8' ending at the rail there. S4 is done: low priority, only visible in this close-up.
6. (#4-#9) Unchanged; re-judge after the lighting fix.

## Round 3 (23:10-23:55, S11's 23:05 rig, S14 stone v2, S19 arch v2; renders/qa_r3/)

Big step: the exposure is now in range. Render/photo median luminance: 4964 x1.17, 4973 x1.00, 4965 x0.75,
4974 x0.67, 4969 x0.57, 4963 x3.1. The cove line shows, the bench is a crescent (4974), and the IMG_4963 door is open.

Ranked, now:
1. **Cove scallops on the ceiling** (4964, crops/12_ceiling_scallops_4964_r3.jpg). Where the cove follows the curved
   partition soffit, the field shows a row of separate bright fan-shaped hot spots, one per straight rect segment.
   In the photo the wash is one continuous smooth gradient, warm and peaking at the edge. The field next to the
   cove also clips to white. Fix (S11): shorter segments on the curve (or a wider cone) so the fans overlap into one
   gradient, and about 0.5 EV less peak there. The downlight lenses no longer show as bright discs (they do in the
   photo and did in round 2): check the emissive lens under v1's "emissive only for camera rays".
2. **The lounge through the glass is now about 3x too bright and washed out** (4963). The photo's lounge is darker
   than the room, warm, and crowded. The fill rects (BACKDROP_FILL_LIGHTS) overshoot: about -1.5 EV on the fills (S11/S10).
3. **The woods are desaturated and pinkish** (4973 oak cabinet, 4969 walnut desk, LVP). Sampled sRGB green/blue
   ratio, photo vs render: oak door 1.89 vs 1.30, walnut desk 1.39 vs 1.10, LVP 1.32 vs 1.16. Walls and stone
   match (1.12-1.25 both), so this isn't white balance: the wood albedos have too much blue (or a white clear-coat
   sheen is washing them out). Fix (S5 woods, done; integrator to assign): pull the blue out of oak/walnut/LVP base
   colours by about 25-30%, so oak reads honey (photo ~ 118/68/36 in shade) and not salmon.
4. **The desk wall is still about 0.6-0.8 EV under** (4969 x0.57, 4973 wall) while 4964 is right. The desk wall is
   lit mainly by the cove above it, and the end of the room is darker than the photo. Re-check after #1.
5. (#3 from round 1) The stone at 3-6 m: 16 spp + OIDN smooths the stone face to a plain texture, so these QA
   renders can't judge the relief (the raw noisy frame is pure noise there). I'm checking it with normal-AOV renders
   (mode 2) instead; see the next round.
6. (#4) The T-bar grid is still invisible at room distance, and the supply diffuser is an outline.
7. Minor, carried over: the 4973 chair/desk end (crops/10), the 4967 lattice member below the rail, and the end-wall
   outlet.

Preview mode (`--mode 1`) now comes out blue-white because the scene's camera kelvin (3300 K) WB is applied to
albedo x AO. That's harmless for layout checks, but S1 may want preview to skip the camera WB.

Round 1 note: layout (geometry vs photo) is good with S13's cameras: 4963, 4964, 4965 and 4970 match within a few px on the
storefront, prints, desks, credenza and shelves. Round 2 re-checks 4969/4972/4974/4968 with S13's cameras.
