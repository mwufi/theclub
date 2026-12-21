# S8 fixtures: prints, wall devices, sign, ceiling devices

Module: `modules/fixtures.glsl` (ids 650..699). It replaces `RB_NO_PRINTS`. Everything is procedural GLSL:
no images, no meshes.

## What's in it

| Piece | Where (SPEC frame) | Notes |
|---|---|---|
| 3 framed tree-ring prints | centres x 0.715 / 2.296 / 3.852, z 1.592 / 1.605 / 1.611 (S13 plan_v2), on the desk wall (y 6.64) | 0.785 m black satin frame (22 mm members, 32 mm deep, inner rabbet lip), 8-ply white mat with a real 45° bevel-cut window (0.60 m), cotton paper with tooth bump. |
| Tree-ring art | `fixtures_ring_ink(uv, style, fw)`; `fixtures_printShade(uv, style, m)` fills a Mat in the print's local frame | A dry-brush painter in GLSL: lobed outline, wobbling rings denser toward the bark, per-ring gaps that open and close, bristle lines, dry blotches, radial drag streaks, radial cracks, a broken bark band, a missing rim chunk, a pale pith. Style 0 = the lobed, cracked print (left, matches 4965), 1 = the broken "piano key" bark ring (middle), 2 = the dark one with the missing chunk and crescent (right, 4971). v3 (S16 QA): stamp ~78% of the mat opening, near-black indigo, finer irregular rings. Any other int gives a seeded variant. `fw` (pass `gFoot`) fades every sub-pixel band to its mean, so distant prints don't alias. |
| Data plate + duplex under each print | z 0.96; data at cx−0.035, duplex at cx+0.12 (print 1: cx−0.115 / cx+0.04, from 4965) | 70 × 115 mm pillowed plates. Duplex: two D-shaped faces with real slots and ground holes (dark ids), centre screw. Data plate: two blue keystone jacks with RJ45 mouths, recessed label window and blank strip. |
| Thermostat | x 0.09, z 1.245 (just right of the lattice edge) (left of print 1, from 4965) | Rounded white box with a recessed grey LCD and 2 segment digits. |
| "Stay Connected" table sign (`fixtures_sign`, `fixtures_signShade(q, m)` in the sign's local frame) | desk 3, x 3.732 (print 3 centre − 0.12), y 6.585, on the desk top z 0.74 (4964, 4969, 4970) | Black acrylic block with side posts, tan card. "Stay / Connected" is a small stroke font (arcs + segments) set in the card material; the Wi-Fi lines underneath are word blobs (they are ~2 mm tall). |
| 2×2 supply diffuser | (2.19, 5.895) | Square plaque type: flange, throat, centre plaque hung 12 mm low. |
| Return grille | x 1.11–1.56, y 4.45–5.01 | Flanged frame + 13 mm egg-crate (real webs up close, merged into a plate when sub-pixel) + dark plenum. |
| Smoke detectors | (2.02, 5.39), (5.22, 5.39) | Stepped body, vent grooves, red LED (faint emission). |
| Small sensor | (2.84, 5.39) | Dome. |
| Round speakers | (1.78, 4.71), (4.76, 6.00) | 210 mm trim ring, micro-perforated grille in the material. |
| Fire horn/strobe | (1.59, 4.02) | Round body, clear lens, red lettering. |
| Downlight trims | (3.65, 5.36), (5.67, 5.36) | White trim ring and a frosted lens `FX_DL_LENS` (id 665). The light itself is S11's. |

Placements: prints, diffuser, smoke detectors, speaker a and downlight b from S13's `contrib/s13-plan/plan_v2.json`; the rest from `sfo_club/contrib/p7-room-measure/plan.json` (`ceiling.fixtures_xy`, `furniture.prints`,
`heights`); plate offsets, thermostat and sign were measured on 4964/4965/4969/4970 against the 0.77 m frames.

## Hooks (handshakes with other pieces)
- **Reuse outside the room.** `#define SDF_NO_ROOM` makes `map_fixtures` place nothing; call the `fixtures_*`
  geometry functions yourself and shade with `fixtures_printShade` / `fixtures_signShade` (local frames, no
  room coordinates involved). The data-plate label still uses room z.
- **Ceiling cut (S2).** Tiles are S2's, so I can't cut holes into them. `fixtures_ceiling_cut(vec3 p)` returns the
  volume to remove (downlight apertures, diffuser throat, grille). If S2 adds the line
  `// @replaces ARCH_CEILING_CUT_FIXTURES` to `arch.glsl` and, in its ceiling,
  `#ifdef ARCH_CEILING_CUT_FIXTURES  float fixtures_ceiling_cut(vec3 p);  ...  d = max(d, -fixtures_ceiling_cut(p));  #endif`
  (the prototype is enough; the define is global so both modules see it), my devices switch to the recessed build:
  semi-specular cone reflectors with the lens 70 mm up, the diffuser's 45° throat and round neck, a deep grille
  plenum. Without it they are built flush and still read correctly from below.
- **Stone face.** Wall devices sit on y = 6.64, the outermost plane of S3's relief (S3 carves inward). If S3 ever
  `#define`s `STONE_FACE_Y`, they follow it.
- **Downlight emitters (S11).** Flush build: lens disc r 53 mm at z 3.1188..3.12. Recessed build: lens disc r 38 mm at
  z 3.188..3.190. S11 can put a matching emissive disc + spot light there; the lens material itself doesn't emit.
- **Glazing.** 2 mm picture glass is ON (core id M_GLASS, which core v1 shadow rays pass); `#define FIX_NO_GLAZING` removes it.

## Previews (in this folder)
- `preview_prints_albedo_vs_photo.png`: photo crops (top) vs the three prints, albedo mode (bottom).
- `cmp_IMG_4964.png`, `cmp_IMG_4969.png`, `cmp_IMG_4970.png`: photo | path-traced render, room blockout + fixtures,
  24 spp (an early pass: the 4969/4970 cameras are rough hand-placed look-ats).
- `preview_room_4964_fast.png`: the full room.json with every piece, fast preview mode.
- `preview_pt_print3.png`, `preview_pt_plates_sign.png`, `preview_pt_sign.png`: path-traced close-ups, 32 spp.
- `preview_thermo_ceilingcut_plates.png`: fast-preview geometry check (thermostat; recessed ceiling build with a
  test ceiling that applies the cut; plates + sign). `test_fixtures_cut.json` + `test_ceiling.glsl` are that test.
- Test scene: `test_fixtures.json` (blockout + woods + fixtures + lighting, plus close-up cameras written by
  `tools/mkcams.py`). `tools/prints.sh` re-renders the print sheet in ~30 s.

## Cost
Measured on the full `scenes/room.json` (all pieces as of 22:30), IMG_4964, 450x600, 4 spp: 266 s without
fixtures, 299 s with, so about **+12%**. On the bare blockout it is ~+45%, and that overhead is shader size, not
bounds: disabling the ceiling or wall branches at runtime changed nothing, removing their code at compile time did.
(A table-driven ceiling with one call site per device type was tried and was 30% slower: dynamic array indexing
is expensive on SwiftShader.) Every device has its own box test inside a wall slab / two ceiling cluster boxes.

## Known gaps
- The 4964 render frames the room differently from the photo with the current solved camera + blockout, so the
  comparison shows the prints/plates/sign in the right places relative to the room, not pixel-aligned to the photo.
- 4968 shows a ring downlight near the lattice/desk-wall corner that isn't in plan.json; not added.
- Sign: the small Wi-Fi lines are blobs, not letters.

## Requests
- **S2 (arch):** please adopt the ceiling cut handshake above, so downlights and the diffuser get real depth.
- **S11 (lighting):** downlight lens positions above; the smoke detector LED emits a little red (0.6 W/m²/sr).
