# P7: measured floor plan of the SFO Club work room

**Short answer to the open question:** the room is **deeper** than the SPEC says, and its right-hand side is a different shape.
- The room is **~6.6 m deep**: 6.64 m from the storefront glass to the desk wall. SPEC said 4.8.
- The desk wall is **~6.2 m** long. SPEC said 6.4.
- The credenza and shelves stand on the room's **end wall**, perpendicular to the desk wall. They are not in a nook on the desk wall.
- The slat wall is a long, almost straight partition at **~28°**. It runs from that end wall (6.2, 4.64) to a free end at about (2.1, 2.45), about 2.5 m inside the storefront.
- The storefront is only **~2 m** wide: the door, one fixed panel, then a 45° glass return.

![plan](plan_topview.png)

Machine-readable numbers are in `plan.json`. Everything is given in the SPEC frame: metres, x along the desk wall measured from the lattice wall, y from the storefront glass (y = 0) to the desk wall, z up from the floor.

## Method (what each number is built on)
1. **Lens.** I took three orthogonal vanishing points from LSD line segments in each photo. The x–y and x–z pairs gave a focal length of 1762–1825 px on the 2576 px long side. That is the iPhone's 24 mm equivalent lens (1787 px), so I fixed f = 1787 for every photo. Each camera rotation was then refined on all its lines, with 0.3–0.4° RMS error. For the video I solved f the same way and got 1530–1620 px on the 1920 px side, so I used 1575.
2. **Scale. All three references below agree:**
   - The ceiling is a **2×4 ft lay-in grid (0.61 × 1.22 m)**, with the long side along x. The rectified ceiling (`evidence/ceiling_rectified_IMG_4964.jpg`) shows grid lines spaced in a clean 1:2 ratio. That gives the field height above the camera directly: 1.52 m in IMG_4964 and in IMG_4965.
   - **Desk height 0.74 m.** Measured from the desk legs, it gives camera heights of 1.62 m (4964) and 1.60 m (4965). So the **acoustic field is at z ≈ 3.12 m**.
   - **Outlet plates** come out at 79 × 124 mm. That is exactly the size of a "midway" duplex plate, so the overall scale is right to about 3%.
3. **Joining the photos together.** These features were matched across views:
   - The prints link 4964 to 4965.
   - The bench front edge, at z 0.45, links 4964 to 4974. Its curve from the two photos overlaps at a constant offset of 3.14 ± 0.04 m, which is a strong check that both calibrations are right.
   - The door threshold in 4974 fixes the storefront.
   - The lattice and door jambs link 4963 to the rest.
   - In the video, frames 2.5–3.5 s and 7 s give the credenza, desk wall and storefront distances. The camera moves during the clip, so I used it to confirm the layout and distances, not to chain one frame to the next.
   - IMG_4973 and video frame 3 s both show the credenza on the end wall. Its long edges run toward the y vanishing point, with 0–1.4° error against the y point and 13–30° against the x point.

## Dimensioned plan (SPEC frame)
| element | value | confidence |
|---|---|---|
| Lattice wall | x = 0 (the black base/lattice front line on the floor; stone face ~0.1 m behind), y 0 → 6.64 | high |
| **Desk wall (stone)** | **y = 6.64**, x 0 → 6.20 | medium (±0.3 in y) |
| **End wall (slats)** | **x = 6.20**, y 4.64 → 6.64 (2.0 m wide) | medium (±0.15) |
| **Slat wall** | polyline (6.20, 4.64) → (5.40, 4.20) → (4.50, 3.72) → (3.55, 3.22) → (2.63, 2.76) → free end (2.10, 2.45). Mean angle 28°, bows toward the desks by ≤ 0.1 | ends medium (±0.2); bow low |
| Slat wall free end | flat slat-clad end. A small white-topped wooden waste counter sits at its tip (video 5.8–7 s) | layout low |
| **Bench** | front edge (z 0.45) through (1.59, 2.50), (1.72, 2.66), (2.05, 2.92), (2.42, 3.16), (2.93, 3.39), (3.36, 3.60), (3.54, 3.68). Rounded end toward the storefront, ~0.4 deep, black top, oak body | high (two photos agree to ±0.05) |
| **Storefront** | y = 0. Door opening x 0.09–0.96 (0.87 clear), mullion, fixed panel x 1.00–1.92, corner at x ≈ 1.97, then a glass **return at 45°** toward +x +y. At least 0.8 m of the return is visible; the rest runs out of view behind the slat wall | widths high; return medium |
| Storefront heights | head z ≈ 2.95. The glass door is full height, top at ≈ 2.85. There is no transom | medium (camera height assumed 1.6) |
| Desks | 3 desks, x 0.18 → 4.84 (1.55 each), depth ≈ 0.66 (y 5.98 → 6.64), h 0.74 | x high; depth medium |
| Prints | centres x 0.89 / 2.49 / 4.02, centre z 1.59, outer frame ≈ 0.77 × 0.77 | high |
| Outlet + data plates | centre z ≈ 0.95, below the prints | high |
| Credenza | against the end wall. y ≈ 4.70 → 6.64 (≈ 1.95 long), depth ≈ 0.55, top z ≈ 0.87 | medium |
| Carpet edge | (0, 3.13) → (1.98, 4.02) → (3.06, 4.50) → (3.96, 4.91) → (4.78, 5.28) → rounded corner (5.17, 5.66) → reaches the desk wall at x ≈ 5.3. Carpet on the desk side, LVP elsewhere | medium |
| Ceiling | acoustic field z ≈ 3.12 (±0.08). Soffit underside ≈ 3.00 (±0.1), ~0.35–0.45 wide at the desk wall. Tile grid lines at x = 1.70, 2.92, 4.13, 5.35 and y = 3.74, 4.35, 4.97, 5.59 | field high; soffit medium |
| Ceiling fixtures | 2×2 supply diffuser (2.19, 5.90); smoke detectors (2.02, 5.39) and (5.22, 5.39); downlights (3.65, 5.36) and (5.67, 5.36); round speakers (4.76, 6.00) and (1.78, 4.71); fire strobe (1.59, 4.02); return grille x 1.11–1.56, y 4.45–5.01 | medium (±0.15) |

The camera positions I solved for are drawn in red on the sketch and listed in `plan.json`. IMG_4964 was taken from (0.68, 1.71). Its view down the room is what made the desk wall look 6–8 m away, and it really is about 6 m from the camera.

## What changes for other pieces
- **architecture.py `ROOM`:**
  - Depth 4.8 → **6.64**. Width 6.4 → **6.2**.
  - Soffit 2.65 → **~3.0**. Field 2.95 → **~3.12**.
  - Remove the desk-wall "nook" (`nook_x0`). Instead, clad the **end wall x = 6.2 (y 4.64–6.64)** in slats.
  - Replace the bulging arc at x = 6.4 with the slat polyline above, plus a free end near the storefront.
  - Storefront x 0 → 1.97, plus the 45° return. The column at x 5.8–6.4 does not exist; the slat end at (2.1, 2.45) takes its place.
- **Credenza and shelves** turn 90°: they run along y against the end wall, and the credenza is ~1.95 m long.
- **Camera fits:** the IMG_4964 camera is at about (0.68, 1.71, 1.62), yaw 48.5° from +x (rotation matrix in `tools/`).

## Not resolved
- What is behind the slat wall, between its back face and the 45° glass return. No photo shows it.
- How much the slat wall curves. The data supports a near-straight wall with a slight bow. Its strongly curved look in the photos comes from the bench's rounded end and the soffit wrapping around the free end.
- The shelf lengths and heights on the end wall, and the exact credenza depth, ±0.07.

## Files
- `plan.json`: every number above.
- `plan_topview.png`: the sketch.
- `tools/`: the scripts. `lsd.py` (line segments), `vp2.py` (RANSAC vanishing points), `refine.py` (rotation and f fit), `rect.py` (plane rectification), `geo.py` (ray to plane helpers), `make_plan.py` (rebuilds plan.json and the PNG).
- `evidence/`: the rectified ceiling of IMG_4964, its line detection, and a strip of video stills.

I analysed the video through stills extracted with ffmpeg (every 0.5 s, plus 5.8/6.2/6.6/7.0 s). I could not watch the clip itself.
