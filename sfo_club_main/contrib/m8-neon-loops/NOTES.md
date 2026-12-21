# M8 neon-loops: the LED flex-tube pendant loops over the bar, and their curved soffit

References: IMG_4988, 4989 (the whole run), 4991 (close-up of the rounded end, ferrules and plumes), 4992 (along the
bar, loops in depth). Module: `main_neon_loops.py` (+ `elastica.py`, pure numpy).

## What it builds
- **~40 hanging U loops** of 30 mm opal silicone LED neon flex.
  - Shape: each loop is a heavy, inextensible, slightly stiff tube clamped in two ferrules. It is solved exactly as a
    planar heavy elastica: damped Newton on the KKT system, with gravity continuation so it stays on the hanging
    branch. The residual is below 1e-9, and a solve takes about 3 ms.
  - The only material knob is the bending length `ell = (EI/q)^(1/3)` (0.12 to 0.20 m). That alone gives what the
    photos show: the ends leave the ferrules straight, the sides stay almost parallel for a hand-span, and the bottom
    is a round elastica U, not a parabola or a catenary. A catenary is wrong here, because a clamped stiff tube can't
    have the pointed ends a chain has.
  - Non-physical branches (a curl or loop-the-loop) are detected by checking that the tangent turns monotonically,
    with a curvature limit, and are redrawn.
- **Layout** (`plan_loops`): loops are spread down the bar with jittered pitch, in 3 depth bands (0.5, 0.95 and
  1.4 m from the back-bar wall), all inside the soffit footprint.
  - Plane angles are mostly within ±17° (sd) of the bar line; 12 % are "wild", at 35 to 90°, as in 4992.
  - Span is log-uniform from 0.18 to 0.78 m. Drop is about 0.7 to 1.45 × span (from 4989 and 4991: wide loops hang
    about as deep as they are wide), clipped to 0.28 to 0.95 m.
  - Cords are 4 to 100 mm, and the two ends of a loop usually differ, which gives asymmetric loops.
  - Ferrules tilt about ±3° and loop planes lean about ±2°.
  - Collision rejection: no tube comes within 15 mm of another (ferrules count fatter), and no two ferrules are within
    70 mm. Tubes cross in projection, never in space.
- **Hardware per end**:
  - a 36 × 62 mm turned, brushed aluminium ferrule: lathe profile with an eased top rim, a turned groove, a bottom
    chamfer and a bore lip. The material is anisotropic, with a UV tangent around the axis and lathe-ring bump;
  - a centre boss, with an **opal leak ring** around it at the ferrule top;
  - a 4.8 mm black cord running plumb to a low black canopy on the soffit;
  - the tube runs 40 mm up inside the ferrule, so the joint is a real insertion.
  - The leak ring is what paints the narrow bright plumes on the black underside above each ferrule in IMG_4991. They
    come out of the render on their own; there are no fake lights.
- **Bar soffit** (`bar_soffit`):
  - Plan: an open outline that leaves the back-bar wall, turns the rounded kitchen end (r 0.95 m), runs 13.5 m along
    the bar and turns a tighter r 0.2 m corner back to the wall at the window end.
  - Fascia: a 300 mm walnut-look veneered fascia, built with the woodcraft Joinery attributes, so the grain follows the
    curve continuously through the rounded end. It is cut into ≤ 2.44 m sheets with real 2 mm joints over a black
    backer, and has eased outer arrises.
  - Underside: a 10 mm black shadow reveal, then a black satin underside (roughness 0.30), which shows the soft
    reflections of the tubes.
  - Cove: a white pocket floor 50 mm below the fascia top, with a real `lighting_physical.cove_strip` (aluminium
    channel and opal lens, 2700 K, 300 lm/m) tilted 25° toward the room. It washes the ceiling above, as in 4991.

## Photometry
- Tube: 380 lm/m at 3500 K by default. Radiance = lm/m / EFFICACY / (π d) / π (the lighting_physical convention),
  with a centre-bright profile (opal over a top-emitting strip), normalised to keep the flux.
- Per-loop batch variation (object props `m8_gain` ±4 % and `m8_dk` ±60 K) is read by the one shared material.
- Seed 8 has 40 loops and about 54 m of tube, so about 20 klm in total (`root["sfo_total_lumens"]`). The cove has
  `root["sfo_cove_lumens"]`.
- `lit=False` gives the unlit milky silicone, for day shots or lights-off variants.

## How to call
```python
import sys; sys.path[:0] = ["<contrib/m8-neon-loops>", "/mnt/.../sfo_club/lib", "/mnt/.../contrib-q/q2-lighting-physics"]
import main_neon_loops as NL
root = NL.build(location=(x, y, 0), rotation_z=a, collection=None, seed=8,
                soffit=dict(length=13.5, depth=2.0, z_under=2.74, r_start=0.95, r_end=0.2),
                field=dict(count=40), tube=dict(lm_per_m=380, kelvin=3500))
NL.bar_soffit(location, rotation_z, collection, seed, **SOFFIT_overrides)   # soffit + cove only
NL.loop_field(location, rotation_z, collection, seed, **FIELD_overrides)    # loops only (same frame)
NL.neon_loop(location, rotation_z, collection, seed, span=0.4, drop=0.5, cord=(0.02, 0.06), ell=0.16)
NL.plan_loops(seed)        # numpy only: the solved centre-lines, for checks or other engines
```
- Frame: local +x runs along the bar, and +y points from the back-bar wall (y = 0) out into the room (the fascia is
  at y = depth). `location` is the wall-line point at floor level where the soffit starts (the kitchen end).
- Same local frame as M9's back_bar(): the wall is at y = 0, x = 0 is the KITCHEN end (the big rounded corner), and
  the window end is at x = length. M0 measures the bar at 9.4 m. For that, pass `soffit=dict(length≈10.0)` (about
  0.3 m beyond each bar end) and `field=dict(count=30)` to keep the photo density of about 3 loops per metre.
- Heights, provisional until M0 measures them: soffit underside at 2.74 m, fascia top at 3.04 m, ceiling about
  3.2 m. Pass M0's numbers through `soffit=`.
- Dependencies: woodcraft.py (and, through it, architecture.py and materials.py) and lighting_physical.py. Nothing
  in lib/ is edited; the fascia veneer is added as a new `WC.WOOD_PRESETS["m8_fascia_walnut"]` entry at runtime.

## Cost
- Build: about 4 s. That is the solve plus collision rejection, and 40 loops of about 3 ms each per candidate.
  Under full CPU load from a render it can take a minute.
- Mesh: about 260 k faces, of which the tubes are 24 sides at 8 mm spacing.
- Render, CPU 4 cores (preview context scene): 640 px at 48 spp takes about 45 s; 1200 px at 96 spp takes about
  4 to 6 min per view.

## Files
- `main_neon_loops.py`, `elastica.py`; `rod.py` is an earlier PBD solver, kept for reference and not used.
- `tools/render_m8.py <views|all> [res] [spp] [--off]` builds a minimal bar context (back bar, bar, walls, a coffer
  glow stand-in, downlights, window fill and diffuse-only room bounce) and renders hero, context, macro, side and
  detail. Env: `M8_OUT`, `M8_EXPOSURE` (1.2), `M8_WB` (3300), `M8_BLOOM` (1 = lens bloom in the compositor),
  `M8_SAVE` (.blend path).
- `tools/compare_m8.py ref_dir render_dir out_dir` makes the photo | render sheets. `tools/plan_sheet.py` and
  `tools/draw_sheet.py` draw the solved field in elevation and plan.
- `previews/`: the final renders, the comparison sheets, `loop_field_sheet.png` and `m8_preview_scene.blend`.

## Known gaps and notes for M28
- The context in the previews is a stand-in: no real back bar, coffers or people. Its light balance isn't calibrated
  to the photos; M25 should take the tube and cove lm from here.
- The soffit's exact plan (how far the kitchen-end radius sweeps, and the window-end return) is read by eye from 4989
  and 4991. Re-fit it to M0's plan.
- In IMG_4991's close-up, most ferrules sit almost directly on the underside and show a small side set screw.
  The default cord range (4 to 100 mm) follows the staggered heights in 4989 and 4992. For a tighter look pass
  `field=dict(cord=(0.002, 0.03))`. There is no set screw yet.
- The bloom in the previews is a compositor post effect, to match the phone's veil. It adds no light.
