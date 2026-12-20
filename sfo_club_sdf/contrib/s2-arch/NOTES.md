# S2 architecture: `modules/arch.glsl` (ids 100-199)

This module replaces the blockout parts `RB_NO_FLOOR RB_NO_CEILING RB_NO_SOFFIT RB_NO_END_WALL RB_NO_SLAT_WALL RB_NO_BENCH RB_NO_STOREFRONT`.
The stone walls belong to S3 and the lattice to S4, so they are not here.

## What's built
| part | geometry | material id |
|---|---|---|
| Floor | LVP half-space at z = 0, clipped to the room (y > -0.06, room side of the 45° return). Carpet tile is a 5 mm slab inside the `carpet_edge` polygon from plan.json, with the corner rounded. The black reducer strip is a real 35 mm sloped wedge, 8.5 mm high at the carpet edge. | `W_LVP_FLOOR`, `W_CARPET_GREY`, `W_EDGE_STRIP` |
| Slat partition | Shallow arc from the free end (2.10, 2.45) to the end wall (6.20, **5.28**), sagitta 0.25 away from the room, 0.20 thick. Individual oak slats are 40 × 21 mm at a 60 mm pitch with 1.5 mm eased edges, set by domain repetition along the arc. There is a 2 mm horizontal panel joint at z ≈ 1.10, staggered ±3 cm per 10-slat panel. The black felt core shows in the gaps. Both faces and the 0.20 free end are slat-clad. | `ARCH_SLAT` 110, `W_FELT_BACK` |
| End wall | x = 6.20 slat face, the same slats running along y, felt behind | same |
| Bench | Plan shape in the partition frame: 0.46 deep, from 2.9 m of arc down to a quarter-round end of radius 0.46 that wraps past the free end (fits P7's 7 bench points to ±3 cm). 70 mm black toe kick inset 5 cm, oak body inset 1.5 cm, 30 mm black top with a 4 mm eased edge, top at z 0.45. A 4 cm black base runs along the rest of the partition. | `W_BASE_BLACK`, `W_OAK_CABINET`, `W_BENCH_TOP` |
| Soffit + cove | Drywall soffit, underside z 3.00, 0.40 wide along the lattice, desk and end walls and the 45° return. It wraps the partition 0.40 off its room face and rounds the free end. The entry zone y < 2.838 is drywall at 3.00 (S11's rig). The cove pocket has a 16 mm fascia lip up to z 3.07 and a pocket floor at z 3.03 from 1.6 to 10 cm behind the edge. A clear 5 cm light slot runs from 3.07 to the field at 3.12. | `ARCH_DRYWALL` 101 |
| Ceiling | Field at z 3.12. Real T-bar: 24 mm tee faces 1.5 mm proud, on the measured grid (x 1.70 + 1.2167 k, y 3.74 + 0.6167 k), only over the field. Tile material: per-tile shade, a darker bevel line at the tee, and fissure + pinhole normals that fade with `gFoot`. | `ARCH_TILE` 102, `ARCH_TBAR` 103 |
| Storefront | Black anodised 50 × 100 mm frames: hinge jamb, mullion x 0.955–1.005, corner post, and a head from z 2.85 up to the soffit. The sill sits under the fixed panel. Glass is 12 mm, clear above z 1.25 and frosted film below. The door leaf (0.86 wide) has 45 mm stiles, 60/100 mm rails, 10 mm glass, and a lever + rose on both faces at z 1.0. A fluted aluminium threshold with bevelled edges sits under the door. The 45° glass return runs from (1.97, 0) to x 5.6 with a head, sill and mullions every 1.2 m. | `ARCH_ALU_BLACK` 104, `ARCH_GLASS` 105, `ARCH_HANDLE` 106, `ARCH_THRESHOLD` 107 |

Scene switches go in `"defines"`. `ARCH_DOOR_OPEN` swings the door 75° into the room, as in IMG_4963 (see `arch_checks.json`). `ARCH_NO_BACK_SLATS` makes the back face plain felt.

Reusable functions (no room numbers inside): `arch_slats(s, w, z, s0, s1, z0, z1, jointZ, out cell)` for slat cladding on any face (s along the face, w out of it), `arch_tbarGrid(xy, z, fieldZ, origin, pitch)`, and `arch_bench2(q, depth, u0, u1)`. The frame helpers are `arch_pwFrame(xy)` (returns u = arc length from the free end, v = out of the room-side slat face), `arch_pwLen()` and `arch_soffit2(xy)` (the signed plan distance to the soffit region, negative under the soffit).

## Final numbers that other pieces depend on
- **Partition room-face junction with the end wall: (6.20, 5.28).** The end wall is 1.36 m (y 5.28 → 6.64). I took this from S7's refit of 4973. IMG_4964 agrees: the end-wall/partition corner lands on the photo within ~4 px of 300. P7 had 4.64. Free end (2.10, 2.45), unchanged. Arc sagitta 0.25.
- Inner soffit edge, the cove LED path, counter-clockwise: (0.4, 2.838) (0.4, 6.24) (5.8, 6.24) (5.793, 5.435) (5.226, 4.899) (4.625, 4.4) (3.994, 3.94) (3.335, 3.522) (2.65, 3.148) (1.943, 2.818), then back along y = 2.838. Put the LED ~5 cm behind the edge at z 3.035. `edge.py` regenerates this list if the constants change. Sent to S11.
- Ceiling, field and soffit are clipped to the room, so lounge light reaches S10's backdrop through the glass.

## Checks
- `cmp_IMG_4964_preview.png`, `cmp_IMG_4974_preview.png`, `cmp_IMG_4963_dooropen_preview.png`: fast preview next to the photo. `cmp_IMG_4964_pt32.png`, `cmp_IMG_4974_pt32.png`: path traced, 32 spp. Noise and colour there come from the current lighting rig and woods stub, not from this module.
- `preview_closeups_mode1.png`: cove, bench end, reducer strip, free end, door handle, overview. `preview_cove_normals.png`: normals view showing the fascia band, the slot and the field.
- Cameras are in `arch_checks.json` (door open) and `arch_checks_closed.json`, as `s2_*`.
- Cost: the full room.json preview at 300 px still takes ~27 s, the same as the blockout's ~26 s. Each part has a box or half-space early-out, the floor carpet polygon is evaluated only within 1 cm of the floor, and the T-bar only within a few mm of the field.

## Known gaps / guesses
- The entry ceiling (y < 2.84) and what lies behind the partition are not visible in any photo. Both are guesses.
- Frost height 1.25 m is read off IMG_4963. Door hinge side and swing come from IMG_4963.
- The bench far end (u = 2.9 m) is a guess: 4974 shows the bench running past the frame edge, and the video shows a bare black base near the credenza.
- There is no waste counter at the free end. That belongs to S7.

## Requests
- **S5 (woods):** `ARCH_SLAT` resolves to your `WOODS_SLAT_ID(k)` variants, with k a per-slat hash (`arch_slatSeed`). If that macro is missing, it falls back to `W_OAK_SLAT` plus a small tint. The woods module must come before arch in the scene, as it does in room.json. Please move `WOODS_SLAT_ID` into core/ids.glsl, as you suggested.
- **S11 (lighting):** put the cove strip on the edge above.
