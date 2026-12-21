# S19 architecture v2: `modules/arch.glsl` (ids 100-199, takes over from S2)

S2's API, ids and switches are kept (`arch_slats`, `arch_tbarGrid` 5-arg, `arch_bench2`, `arch_pwFrame`,
`arch_pwLen`, `arch_soffit2`, `ARCH_DOOR_OPEN`, `ARCH_NO_BACK_SLATS`). What changed:

## 1. Partition, bench, end wall: S13's final joint solve (contrib/s13-plan/plan_v2.json)
- Partition room face: arc from the free end **(1.601, 2.356)** to the end-wall junction **(6.306, 5.309)**,
  `ARCH_PW_SAG = -0.17` (negative = bows *toward* the room; the frame code now handles the sign). Fits S13's
  9-point polyline to 8 mm. Angle 39 deg at the free end, 25 deg at the junction, 32 deg mean.
  (S13's json text says the bow is "away from the room"; its own points bow ~0.16 m toward the room.)
- End wall slat face **x = 6.306** (`ARCH_W`; S2 had 6.20), slats from y 5.10 (hidden behind the partition)
  to the desk wall, so the visible end wall is 1.33 m wide. Felt backing runs past the desk wall so the corner reads
  as a dark reveal until the stone reaches x 6.31 (asked S14).
- Bench: a crescent (`arch_benchPlan`). Front edge = circle c (3.6807, 0.2992), r 3.2925 through S13's nine
  front-edge points (+-4 cm) and its tip on the partition at (3.196, 3.533) (u ~1.98); a round end of radius 0.48
  about the partition's centre line wraps the free end. Toe kick / oak body / 30 mm black top as S2. Black base
  strip from the tip to the end wall. Matches IMG_4974 (cmp_IMG_4974_preview.png).
- Not moved: soffit 3.00 / field 3.12 (S13 prefers 2.97 / 3.22 but flags +-3% scale; S8, S11 and stone are
  built on 3.12), storefront corner 1.97 (S13: 1.903, low confidence; S10's region test uses 1.97).
- Cove edge for S11 (sent): (0.4,2.838) (0.4,6.24) (5.906,6.24) (5.905,5.8) (5.857,5.625) (5.587,5.405)
  (4.946,5.071) (4.316,4.718) (3.698,4.345) (3.091,3.953) (2.497,3.542) (1.916,3.113) (1.33,2.85).
  `tools/edge_v2.py` regenerates it (numpy port of arch_soffit2 + projection onto its zero set).

## 2. Storefront glass: gradient frost (P6 values)
Full frost below z 0.85, smoothstep to clear at 1.40 (world z, so the open door leaf is right), roughness 0.42,
milky white layer 0.18. Overridable: scene defines `ARCH_FROST_Z0` / `ARCH_FROST_Z1`. The path tracer's thin glass
is binary (diffuse transmission above roughness 0.25), so the film is a 1 mm dot screen: each cell is frosted with
probability f, which averages to f under pixel jitter. `cmp_IMG_4963_frost_test_pt64.png` (arch + backdrop only):
stars sharp through the top, blurred below ~1.1 m. The frosted zone is the noisiest part of the frame (diffuse
transmission toward the bright star ceiling) and needs more spp than the rest.

## 3. Storefront head height
Refit on IMG_4963 with S13's camera: sill, floor and mullions line up, and the head bottom lands at ~2.75-2.79,
so it is set to S13's **2.785** (it was 2.85; S10's estimate was 2.95). The black head frame is now 0.10 m, with
a painted drywall bulkhead above it up to the soffit, as in the photo. The head was not hiding the lounge's
ceiling: the stars in the door opening are lower in the photo than in the render, which is the backdrop's
geometry (told S10).

## 4. Black specks on the ceiling (renders/int_2220_preview_4964.png)
Cause: thin vertical faces seen edge-on. The ray hits the 1.5 mm side of a T-bar tee, the normal is horizontal,
and preview AO samples along the ceiling plane (map ~1 mm) and goes to 0. Material ids, albedo and NaNs were all
fine. Arch's part (most specks): the tee relief now fades out between 1.5 and 3 mm/pixel `gFoot`
(`ARCH_TBAR_LOD0/1`, extra `drop` arg on `arch_tbarGrid`), and `arch_tileShade` paints the 24 mm white tee face,
box-filtered by the footprint, with the shadow line beside it (this also makes the grid read at room distance:
QA issue #4). The rest were fixtures' flanges and trims; S8 applied the same LOD. Speck density in the 4964
preview ceiling: 0.45% -> 0.13% of pixels (`specks_before_after_4964.png`); what's left is the cove lip and the
diffuser plaque's real 12 mm drop. Suggestion for whoever owns `pt.glsl` preview: start the AO taps at h >= a
few cm or use the bent normal to avoid black on thin faces.

## 5. Other
- `@replaces ARCH_CEILING_CUT_FIXTURES`: tiles get `max(tile, -fixtures_ceiling_cut(p))`, guarded on
  `RB_NO_PRINTS` (fixtures in the scene), so S8's devices are recessed and lighting.glsl's recessed downlight
  branch is active.
- Library reuse (S18): `SDF_NO_ROOM` (map_arch adds nothing), `arch_tileShade(gridUV, pitch, m)`, frost defines,
  header notes on `WOODS_SLAT_ID(int(cell))` and the woods-before-arch order.

## Checks (S13 cameras, scenes/cameras.json)
`cmp_IMG_4963_preview.png` (door open), `cmp_IMG_4963_pt16.png`, `cmp_IMG_4964_preview.png`,
`cmp_IMG_4973_preview.png`, `cmp_IMG_4974_preview.png`. Scenes: `s19_checks.json`, `s19_checks_dooropen.json`
(door open), `arch_only.json`, `frost_test.json`; `tools/cam.py` makes look-at cameras. Full room preview at
360 px: ~55 s, unchanged.

## Known gaps / requests
- **S7 furniture:** FUR_END_X 6.20 -> 6.306; the credenza's right end should follow the partition's ~25 deg at the
  junction (in 4973 the credenza currently stands off the slats).
- **S14 stone:** desk-wall stone to end at x 6.31 (box ends at 6.25 now).
- **S11 lighting:** cove strip on the new edge above.
- The free end is modelled as a flat slat-clad face; IMG_4974 may show a rounded bullnose there (hard to tell).
- Room depth (desk wall y 6.64) and overall scale are not observable in the photos (S13), so every y moves with them.
