# M0: measured plan of the SFO Club main room (v1)

![plan](plan_topview.png)

Machine-readable numbers are in `plan.json`. Per-photo cameras are in `cams/IMG_xxxx_R.npy` and `cams/IMG_xxxx_C.npy`.

## Frame
- Metres, z up.
- The origin is the centre of the work-room glass door threshold, on the main-room side.
- **+y** points straight out of the door, toward the bar's back wall and the phone rooms. **+x** is to your right as you step out.
- The window wall is on the **-x** side. The stair, the fireplace nook and the exit are on the **+x** side.
- The work room from P7 maps in as `x = -(x_p7 - 0.525)`, `y = -y_p7`.

## Layout
Zen confirmed v0 (`layout_sketch_v0.png`). The stair photos IMG_5038/5039 then corrected it to v1 (`layout_sketch_v1.png`):
- **Out of the door:** the big star oval is straight ahead. The hex-marble entry path runs right (+x) toward the stair top and checkout, and branches north along the buffet.
- **Right (+x):** the fireplace nook, with its glass rail and fern trough over the double-height stair void. The stone mobile hangs in the void. The diamond wood wall runs along the nook's south side and on down the stair. The buffet runs north along the +x side.
- **Ahead, far:** the 2nd star oval with the chandelier. The phone rooms and louvers stand on the back wall.
- **Left (-x):** the bar zone, under the coffered wood ceiling, reaching to the window wall. The mural and banquette form its south wall. The end of that wall has a TV facing the star room. The bar is on the north wall, running from the window to the kitchen swing doors.
- **Curved shelf wall + counter (IMG_4980-4982):** "next to the checkout" at the stair top (from Zen; not measured).

## Method
1. **Lens.** Every photo was taken on the iPhone 1x lens: f = 1787 px on the 2576 px side.
   - The free vanishing-point fits disagreed (0.5x looked possible for a few photos), so I settled the lens three independent ways:
     - the 45° storefront return in IMG_4975 gives f ≈ 1787;
     - standing people's heads sit on the horizon only at 1x (4985, 4986, 4991);
     - the round drum table in IMG_4976 has the ellipse ratio expected at 1x.
2. **Rotations** come from `tools/solve_cam.py`. It finds the vertical vanishing point from long verticals, then searches the yaw of the orthogonal horizontal pair, then refines everything by least squares on the inlier segments. RMS is 0.42–0.53°. The 90° yaw ambiguity was resolved by hand from the layout. All photos are tilted up 1–27°.
3. **Scale and anchor.** IMG_4975 sits inside the work room. Its storefront mullions (door 0.87 m, corner at 1.445 m; P7) put that camera at (-0.70, -3.02) with residuals under 1.5 cm. Its height is 1.55 m, set by the storefront head.
4. **Linking the photos** (`tools/bundle.py`). This is a known-rotation bundle adjustment over the chandelier, two exit signs, the kitchen door, a back-bar TV and two column lines, seen across 4975/4985/4986/4989/4991. Reprojection error is ≤ 2.5 px. There is a 1.6 m standing camera prior and weak height priors on the chandelier and exit signs. The far end of the room hangs on those priors, which is why it is **low** confidence.
5. **Local measurements** use single photos with the floor or a known-height plane:
   - the bar and coffers from IMG_4989 (bar die base, bar top, coffers rectified at the beam plane);
   - the soffit band height from IMG_4976 (wall base to the top of the corner);
   - the window head and column from IMG_4992;
   - the oval rim points from IMG_4975 and 4985, intersected with the field plane.

## Numbers (confidence: high ±0.15 m · medium ±0.5 m · low ±1.5 m)
| element | value | conf |
|---|---|---|
| Work room | x -5.70 → 0.50, y -6.64 → 0 (P7) | high |
| Big star oval | centre (-1.8, 5.6), semi-axes 4.2 (x) × 5.3 (y), axis-aligned; south edge just clear of the storefront | low-med |
| Star field / soffit band | field z ≈ 3.45, band underside 3.24, lower flat ceiling ≈ 3.0. Two LED coves: one at the field edge, one at the band's outer edge | med |
| 2nd star oval | centre (-3.8, 19.5), semi-axes ≈ 5.0 × 3.8, near rim y ≈ 15.6 | low |
| Chandelier | centre (-4.65, 20.2, 2.4), cluster ≈ 1.0 m dia | med-low |
| Back wall (phone rooms) | y ≈ 23.5, x -7 → 3 | low |
| Bar | 9.4 m long, x -19.6 → -10.2; front y ≈ 21.0, back-bar wall y ≈ 22.0; top 1.07 (assumed; measured 0.98–1.07) | length med, position low |
| Neon soffit | bottom z ≈ 2.6, front edge ≈ 0.7 m in front of the bar, rounded east end over the kitchen doors | med |
| Kitchen swing doors | x ≈ -10.3 → -9.3, on the back-bar wall line, top ≈ 2.15 | low |
| Bar window end | bar stops ≈ 1.4 m short of the glass | med |
| Window wall | x ≈ -21, y 6 → 22, head ≈ 2.75 | low |
| Bar zone | x -21 → -9, y 6 → 22.5 | low |
| Coffers | **running bond** (rows along x, alternate rows offset half a coffer), module ≈ 2.15 × 1.15 m, beam bottoms ≈ 2.9, lids ≈ 3.2 | module ±10% |
| Dark tile columns | 0.8 m square; (-8.2, 13.7), (-9.0, 19.5) at the east edge; two more near the window (x ≈ -18.5) | low |
| Cube bookcase | along x ≈ -9, y 9 → 13.2, facing the bar zone, ≈ 1.85 tall with the planter | low |
| Mural wall | y ≈ 6.0, x -21 → -5.6, faces +y. White end block at x ≈ -5.6 with a TV facing +x | low |
| Buffet | front from (4.0, 8.6) curving to x ≈ 5.5, north to y ≈ 18; counter 0.9; back wall x ≈ 7.5 | south end med-low, run low |
| Fireplace nook | x 7 → 12, y -0.8 → 5; oval cove ≈ 4 × 2.5 at z ≈ 3.0; fireplace ≈ (9, 2) | low |
| Stair void | x 12 → 16, y -5 → 5, double height | low |
| Hex entry path | y 0 → 1.5 in front of the door, running +x | med near the door |

Areas, as a sanity check against SFO's lease (~1,158 m² in total, including the lobby, kitchen and showers):
- main room plus bar zone ≈ 560 m²;
- nook and stair ≈ 90 m².
That leaves room for the wellness rooms, restrooms, kitchen and lobby, so the scale is plausible.

## Cameras
`plan.json → cameras` gives each photo's C, its yaw (clockwise from +y), f, and `R` (rows = world x, y, z axes in OpenCV camera coords: x right, y down, z forward). Camera coords of a world point: `d = (P - C) @ R`, then `p = K d`. `tools/geo.py Cam.project` does this.
- **Solved positions:** 4975 (high), 4985 and 4986 (medium), 4989 and 4991 (low).
- **Placed by eye** from what each photo shows: 4976, 4978, 4979, 4983, 4987, 4988, 4990, 4992, 4996. Their rotations are solid.
- **Unplaced:** 4980.

## Not resolved
- The global position of the bar zone and the 2nd oval (±1.5 m). One measured floor point visible in both the door view and the bar would pin it.
- What is behind the mural wall, between the bar zone and the work room.
- The exact buffet run length and its north end. How the nook, the TV block and the hex path meet at the stair top.
- The curved shelf wall's exact place. The big oval's true shape: rim points scatter ±0.8 m, and it may be rotated a little.

## Files
- `plan.json`, `plan_topview.png`, `cams/`
- `layout_sketch_v0.png` (Zen-confirmed topology), `layout_sketch_v1.png` (stair correction)
- `tools/`:
  - `solve_cam.py`: rotation solve
  - `geo.py`: Cam class (ray, floor hit, project)
  - `rectify.py`: plane rectification
  - `bundle.py`: known-rotation bundle
  - `gridcrop.py`: pixel picking
  - `make_plan.py`: rebuilds plan.json, the PNG and cams
- `solver/`: per-photo rotation solves, the observation list and the bundle output
- `evidence/`: line classification for IMG_4989 and its coffers rectified at the beam plane
