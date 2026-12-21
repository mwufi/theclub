# S5 woods, floors, textiles (module `woods`, ids 400-499)

`modules/woods.glsl` implements every shared id in `core/ids.glsl` as a procedural material, plus reusable
functions. It is material-only: `map_woods` is empty. `woods` is the first module in `scenes/room.json`, so every
other module can call its functions and macros.

## What each id gives you (from the world position alone)
| id | material | frame it assumes |
|---|---|---|
| W_OAK_SLAT 401 | pale honey white oak, rift stripes, pores, ray flecks, matte lacquer | grain = world Z. Plain id: one shared figure. **Use `WOODS_SLAT_ID(k)` for per-slat tone** |
| W_FELT_BACK 402 | black PET felt, fibre albedo + bump, spec 0 | none |
| W_TEAK_LATTICE 403 | orange-brown satin veneer, 8.5 cm leaves | grain = Z. **Use `WOODS_TEAK_ID(WOODS_TEAK_ANGLE(rad))` per member** |
| W_WALNUT_DESK 404 | taupe walnut, flat-cut cathedrals, 16 cm leaves, satin | grain = world X (desks run along the desk wall); end faces fall back to Z |
| W_OAK_CABINET 405 | warm orange rift oak, 12 cm leaves | grain vertical; horizontal faces fall back to world Y (credenza runs along y) |
| W_LVP_FLOOR 406 | printed oak LVP: 0.18 x 1.22 m planks along x, staggered, 8 repeating print designs, cathedral figure, pin knots, distress dashes, cloudy smudges, 1.5 mm micro-bevel (dark seam + bent normal), embossed grain | floor z = 0 |
| W_CARPET_GREY 407 | 0.5 m loop-pile tiles, quarter-turned, cloudy grey + strie per tile, yarn heather, loop micro-relief normals, faint seams | floor z = 0 |
| W_EDGE_STRIP 408 | black rubber/vinyl | none |
| W_BENCH_TOP 409 | black solid surface, rough 0.38 with wipe marks, orange peel | none |
| W_BASE_BLACK 410 | black vinyl base / toe kick | none |

### Variant ids (defined in woods.glsl; integrator: please copy the two macros into core/ids.glsl)
- `WOODS_SLAT_ID(k)` = 420 + (k & 31): slat number k along the wall. Each stick gets its own tone and
  rift/flat mix; consecutive k share ~8-slat "batch" tones (as in the video stills); ~14 % pale blonde sticks, ~10 %
  darker redder ones; a new piece above each 2.4 m joint. **S2: please use this for the partition, end wall and
  slat-clad end.**
- `WOODS_TEAK_ID(a)` = 460 + a (0..15): lattice member whose grain runs at angle a*11.25 deg in the y-z plane (lattice
  at x = const). `WOODS_TEAK_ANGLE(rad)` converts. **S4: use this per member so the grain follows it.**

### Reusable functions (all `woods_` prefixed)
- `WoodSpec woods_spec_oakSlat() / _teak() / _walnut() / _oakCabinet() / _lvp()`: tweak any field (colours,
  rings/m, cathedral 0..1, pith depth, contrast, pores, flecks, streak, knots, leaf width/length, tone/hue spread).
- `float woods_figure(vec3 q, WoodSpec w, float seed, out float h)`: q board-local (x along grain, y across, z out
  of the face); returns darkness and a height (m) for bump.
- `void woods_shadeBoard(q, tx, ty, w, seed, bump, inout Mat m)`: albedo + bump in one call when you know your frame
  (best quality, e.g. S7 for a door panel: `woods_shadeBoard(local, tx, ty, woods_spec_oakCabinet(), 7.0, 0.6, m)`).
- `vec3 woods_grain(vec3 p, vec3 axis, float seed, WoodSpec w)`: albedo only (small props, S9).
- `void woods_oakSlat(q, tx, ty, slatIndex, m)`, `woods_lvp(p, m)`, `woods_carpet(p, m)`, `woods_felt(p, m)`,
  `woods_blackSolid(p, m, colour, rough)`, `woods_frame(n, axis, alt, tx, ty)`, `woods_finish(m, rough, p, seed)`.

## LOD
Everything fades with `gFoot`: ring contrast fades by ring spacing on the face (the spacing is computed from the
ring geometry, so wide cathedral apexes survive further than tight edges); pores, fibre streaks, ray flecks, carpet
loops and seams fade to their mean darkening. Thresholds are ~1 px because the tracer jitters and accumulates.
Bump maps cost 2 extra figure evaluations and switch off when gFoot > 2 mm.

## Test scenes (contrib/s5-woods/)
- `panels.json` + `woods_panels.glsl`: every id on plausible geometry. Cameras: wide, floor, slats, lattice,
  floortop, lvptop. `node core/render.mjs contrib/s5-woods/panels.json --cam slats --w 450 --spp 32 --batch 8`.
- `room_s5.json` + `room_s5.glsl`: copy of the v0 blockout with the shared ids and real per-slat slats on the
  partition (testing only; not for the build).
- `tools/mkcams.py`: adds look-at cameras to a scene JSON.

## Previews
- `previews/preview_panels.png`, `preview_slats.png`, `preview_floor.png` (path traced 32 spp, panel lighting).
- `previews/lvp_photo_vs_albedo.png`: IMG_4974 floor crop | LVP albedo, top-down.
- `previews/photo_vs_render_4974.png`, `photo_vs_render_4964_rigv0.png`: photo | render with the v0 lighting rig
  (still very noisy and overexposed; judge hue/relative value, not noise).

## Cost
Material evaluation happens once per path vertex, so it is cheap relative to marching: the panel scene renders
at about the same speed with the woods ids as with the core ids (~1 s/spp at 400x300).

## Known gaps / next
- LVP: the photo has denser short dark scratches than mine; the arches can still read a little "pine".
- v1.1 (core v1): veneers use a clear coat (coat 1, coatRough = the finish roughness) over a rougher base; LVP has
  a 0.8 urethane wear-layer coat; felt (sheen 0.07) and carpet (sheen = 0.35 x its colour) use the Charlie sheen.
- Plain W_OAK_SLAT / W_TEAK_LATTICE cannot know the instance, so they share one figure: use the variant ids.
- The black transition strip, base and bench top are materials only; their profiles are S2's geometry.

## Requests
- **Integrator:** WOODS_SLAT_ID is in ids.glsl now; WOODS_TEAK_ID / WOODS_TEAK_ANGLE could join it. Each macro in
  woods.glsl has its own #ifndef guard.
- **S2:** slats with `WOODS_SLAT_ID(slatIndex)`; floor with W_LVP_FLOOR / W_CARPET_GREY at z = 0 (plank layout is
  in the material, so no plank geometry is needed).
- **S4:** members with `WOODS_TEAK_ID(WOODS_TEAK_ANGLE(memberAngle))`.

## Changed by S18 (library, 2026-12-20 22:40, with the integrator's go-ahead)
- Header signatures corrected: woods_oakSlat(q, tx, ty, slatIndex, m), woods_lvp/woods_carpet/woods_felt(vec3 p, m). No code change.
Room check: scenes/room.json previews at IMG_4964 and IMG_4973 before/after differ by at most 1/255 in a few pixels (contrib/s18-library/room_check/).
