# S13: room plan v2 + camera refit

One joint solve of every photo camera and the uncertain plan numbers. Results: `plan_v2.json` (plan) and
`scenes/cameras.json` (cameras, keys `IMG_49xx`, which override `core/cams.json`). Video cameras are in
`tools/cams_solved.json` as `video_t2.5/3.0/7.0`, for S17. Overlays of the plan lines on each photo are in `overlays/`.

## What moved (vs P7 `plan.json`)
| element | P7 | v2 | confidence |
|---|---|---|---|
| End wall (slat face) | x 6.20, y 4.64 to 6.64 (2.0 wide) | **x 6.306, y 5.309 to 6.647 (1.339 wide)** | width ±0.05; x ±0.2 (scale) |
| Partition room face | straight, 28°, (2.10,2.45) to (6.20,4.64) | **32°, (1.61,2.30) to (6.306,5.309)**, bows 0.196 m away from the room | angle ±1.5°; junction ±0.08; free end x ±0.15 |
| Bench | 0.42 deep, parallel to the wall | **crescent**: ~0.55 deep round the free end, tapering to a point on the wall at [3.196, 3.533] | ±0.08 |
| Desk edges x | 0.18 / 1.73 / 3.28 / 4.84 | -0.01 / 1.557 / 3.18 / 4.808 | ±0.05 |
| Desk front y / depth | 5.98 / 0.66 | 6.052 / 0.596 | ±0.04 |
| Print centres x | 0.89 / 2.49 / 4.02 | 0.715 / 2.296 / 3.852 (outer 0.785 x 0.784) | ±0.04 |
| Credenza | depth 0.55, top 0.87 | depth 0.665 from the end-wall face, top 0.858 | ±0.04 |
| Shelf tops | (S7) 1.82 / 2.34 | 1.781 / 2.283, depth 0.166 | ±0.04 |
| Soffit / ceiling | 3.00 / 3.12 | 2.974 / 3.225 | ±0.08 |
| Storefront corner / mullion / jamb x, head z | 1.97 / 0.96-1.00 / 0.09, 2.95 | 1.903 / 0.979 / 0.135, 2.785 | low (see gaps) |

Partition room-face polyline, free end to end wall: (1.601,2.356) (2.189,2.811) (2.777,3.241) (3.365,3.647) (3.953,4.028) (4.541,4.385) (5.130,4.717) (5.718,5.025) (6.306,5.309)
(or `y = 4.057 + 0.624(x-4) + -0.035(x-4)^2`).
Ceiling devices (diffuser, smoke detectors, speaker, downlight b) land within 0.05-0.13 m of P7's positions.

## Cameras
| camera | pos | RMS px (1200 px image) | note |
|---|---|---|---|
| IMG_4963 | (0.48, 2.33, 1.59) | 3.8 | storefront only; height assumed ~1.6 |
| IMG_4964 | (0.32, 1.75, 1.6) | 6.8 |  |
| IMG_4965 | (1.1, 1.72, 1.58) | 3.4 |  |
| IMG_4974 | (2.66, 4.44, 1.37) | 3.6 | moved 0.9 m from P7 |
| IMG_4973 | (4.04, 5.37, 1.32) | 10.8 | S7 refit confirmed (±0.1) |
| IMG_4969 | (1.73, 4.32, 1.47) | 2.4 | new real camera |
| IMG_4971 | (4.02, 5.63, 1.64) | 0.8 | print C corners |
| IMG_4970 | (3.8, 5.27, 1.57) | 1.4 | print C, plates, desk 3 |
| IMG_4972 | (4.22, 4.92, 1.54) | 8.8 | shelves + corners |
| IMG_4968 | (0.83, 4.01, 1.77) | 1.3 | lattice corner, print A, downlight |
| video_t2.5 | (2.55, 4.79, 1.77) | 10.7 |  |
| video_t3.0 | (2.68, 4.89, 1.9) | 8.5 |  |
| video_t7.0 | (0.64, 3.96, 1.66) | 3.9 |  |

All photos use the iPhone main lens, f = 1787 px on the 2576 px long side (fixed). The video stills (675x1200,
rotated) solve at f = 984 px on the 1200 px side.

## Method
- ~80 feature tracks were picked by hand in the 1200 px photos and video stills (2x zoom with pixel grids):
  print frame corners, outlet plates, desk ends (top and floor), stone/end-wall/partition corners, credenza
  and shelf corners, ceiling devices, slat/bench junction, partition foot, lattice base, storefront posts.
  The list is in `tools/obs.py`.
- Every track's 3D position is an expression in shared plan unknowns. For example, a credenza front-right corner
  is `(xE-dC, partition(xE-dC), zCr)`, and all three prints share one frame size. `tools/ba2.py` then solves every
  camera and every plan unknown together (scipy `least_squares`, soft-L1, sparse Jacobian): ~150 unknowns,
  ~400 residuals, 4.6 px RMS.
- Priors: desk top 0.74 (standard), ceiling 3.12 ± 0.04 (P7 tile grid), desk depth 0.66 ± 0.03, stone face of the
  lattice wall x -0.10 ± 0.05, bench top 0.45, hand-held camera heights ~1.55 ± 0.25 (4964/4965 1.6 ± 0.05),
  and the desk wall at y 6.64 ± 0.10 (see below).
- Sensitivity runs move one prior hard and re-solve. With the desk wall at 6.40 or 6.90, the fit residual is
  identical and everything just translates in y. With the ceiling free (3.35) or hard (3.12), end-wall x moves
  6.10 to 6.54, but end-wall width (1.30-1.38) and partition angle (32.0-32.1°) barely change.

## Known gaps / confidence
- **Room depth is not observable.** No photo or video still links the storefront to the desk wall. 4963 and video
  7 s see only the storefront; 4974 sees the lattice base and the partition, but the storefront corner there is
  hidden by the open door. The desk wall is therefore held at P7's y 6.64 (which came from video distances with an
  assumed camera height), and the storefront cluster's own scale rests on assumed camera heights (head 2.79 ± 0.15).
- Overall scale ±3%: the data prefer a ceiling of ~3.27 m, against P7's 3.12 from the tile grid.
- The partition shape between x 3.3 and 5.5 is seen mainly at its two ends. The quadratic bow (0.19 m away from the
  room) is weakly determined, so a straight wall at 32° fits within ~3 px.
- IMG_4966 (stone close-up) and IMG_4967 (moss triangle) see only stone and lattice members, with no surveyed
  feature, so they keep their hand-placed look-ats. They could be fitted against S4's lattice once that is final.
- The video stills show ~10 px systematic residuals near the shelf ends. Stabilisation warp and rolling shutter are
  not modelled.

## Files
`plan_v2.json`, `overlays/ovl_*.jpg` (white walls, cyan partition at z 0 / 0.45 / soffit, red prints, green desks,
magenta credenza + shelves, blue storefront), `tools/` (obs.py tracks, ba2.py solver, export.py, write_plan.py,
overlay2.py, crop/ticks pickers, cams_solved.json, params_solved.json).
Run: `python3 tools/ba2.py && python3 tools/export.py && python3 tools/write_plan.py && python3 tools/overlay2.py`
(needs numpy, scipy, pillow; paths inside point at /home/claude/s13 and the share).
