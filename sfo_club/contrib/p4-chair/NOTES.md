# P4 — office_chair_sling v2

Files
- `chair.py`: the v2 builder. `office_chair_sling(**params)` (same name and signature style as in assets.py),
  `build_office_chair_sling(**params)` (direct build without the cache), and `install()`, which swaps the v2 builder into
  `assets.BUILDERS`, clears cached v1 prototypes and updates `assets.INFO`. It imports `assets` for MB, catmull, _frames,
  _rrect, _root, _link and mat. To merge, paste the builder into assets.py in place of v1 (and drop the `A.` prefixes),
  or keep chair.py next to assets.py and call `chair.install()` after `import assets`.
- `previews/chair_v1_v2_vs_ref.png`: v1 vs v2 studio views, a desk-context render vs IMG_4965, and a tilt + recline pose.
  `previews/chair_v2_stitch_closeup.png`: the back bow, the top roll and the stitch rows.
- `tools/render_chair.py`, `tools/render_chair_context.py`: the scripts that made the previews (arguments: OUTDIR v1|v2). Copy them next to assets.py and chair.py before running, because they import from their own folder.

What changed vs v1
- **Side rails are true I-beams** (19 x 34 mm, 5 mm flanges facing front and back, 6.5 mm web). The sling edge sits in the
  inner channel, so from the side you see the dark groove and from behind the polished flange, as in IMG_4964/4965.
- **Padded sling with welts.** The cushions puff toward the sitter between fused welt seams, with a slim bead on each
  welt, and the sling sags between the rails. Two **stitch rows** sit 4.2 mm either side of every welt. They come from a
  chair-local copy of `leather_black` (`prop_chair_leather_p050_s030`) that reads the sling's UVMap
  (u = metres across, v = arc length). The stitches therefore stay locked to the geometry welts and bend with recline.
- **Leather tone.** The rolls and pads use `prop_chair_leather`, a plain copy. Both copies lower Sheen (0.15 → 0.06) and
  Specular IOR Level (0.5 → 0.38) because the photos read near-black. The shared `leather_black` is not modified.
- **Arms** are closed polished loops (13 x 24 mm section, 50 mm corner radius), set 42 mm outboard of the rails. Each loop
  is held by two yokes, one at the back upright and one at the back-bottom corner, and carries a black pad on top.
  This matches the rear views in IMG_4964, 4965 and 4969 better than v1's cantilever.
- **Thicker top roll** (60 mm tall) that covers the rail ends, a front seat roll, and a **chrome back bow** 105 mm below
  the top. The bow is flat across the middle and sweeps up into clamp blocks on the rail flanges.
- **Under-seat** spider with drop links, a black mechanism with a tilt knob, and a height lever.
- **Base**: slimmer tapered legs, and casters whose swivel angles vary by `caster_seed`, so they don't all point radially.

Parameters (v1 parameters are kept; `rib_spacing` default 0.048 → 0.05)
| param | default | meaning |
|---|---|---|
| seat_height | 0.46 | seat top at front-centre |
| back_top | 0.93 | top of the back roll (before recline) |
| arms / arm_style | True / "loop" | `arm_style="none"` or `arms=False` removes the arms |
| arm_height | 0.67 | arm-pad top. Keep it ≤ 0.69 so chairs tuck under the 0.74 desk |
| sling_width | 0.456 | between the rails |
| rib_spacing | 0.05 | welt pitch along the sling |
| padding | 0.0045 | cushion puff (0 gives a flat sling) |
| stitches | True | stitch rows (material) |
| tilt_deg | 0 | whole upper part tilts back about the mechanism pivot (y 0.03, z 0.395). Stored on the `chair.tilt` empty, so it can be posed or animated afterwards |
| recline_deg | 0 | back-only recline about the seat/back crease. This bends the sling and rails, so it is geometry |
| swivel | 0 | radians, stored on the `chair.swivel` empty |
| rail_depth | 0.034 | I-beam depth |
| base_radius | 0.33 | |
| caster_seed | 1 | `None` points the casters radially (v1 look) |
| detail | 1.0 | mesh density. 1.0 ≈ 103k tris, 0.5 ≈ 51k tris (for background chairs). Copies made through `assets.build` share mesh data |

Hierarchy change: the v1 `chair.upper` empty is now `chair.swivel` → `chair.tilt`, and the parts are children of
`chair.tilt` with a parent-inverse to the pivot. Part objects have identity transforms relative to the root when
tilt is 0, so the object-space materials stay at real scale. `chair.base`, `chair.wheels` and `chair.caster_hoods`
stay on the root. Origin and facing are unchanged: bottom-centre, front −Y, and `rotation_z=pi` to face a desk on the back wall.

Known issues
- In the desk-context test the backs still read slightly greyer than the photos. That comes from the test lighting
  (a bright area light and a white wall behind the camera) and should be judged again under the P8 room lighting.
- bpy 5.3.1 occasionally segfaulted after a render while building the next chair in the same process. It happened
  2 of about 8 runs and a re-run passed; it was not reproducible.
