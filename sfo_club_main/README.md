# SFO Club — main room (dining, lounge, bar, fireplace nook) — shared spec

Goal (Zen, 2026-12-20): extend the SFO Club Blender library to the big room just outside the work room, where people eat.
Break it down and model every element seriously, in exquisite detail. Same "better than reality" bar as the quality pass
(/mnt/project-files/sfo_club/QUALITY_BRIEFS.md): real geometry, not bump; calibrated light; believable wear.

## References
- Photos: ref/IMG_49xx.jpeg (1200 px, orientation fixed); originals in ref/full/. Video ref/full/IMG_4984.mov (2.8 s,
  a pan of the star ceiling and dining floor); stills in ref/video/.
- What each photo shows:
  - 4975  from the work-room door: the main room under the big star oval, the 2nd oval and the starburst chandelier
          at the back, the bar zone at far left, the hex marble entry tiles, and the work room's diamond lattice at right
  - 4976  toward the fireplace nook: the hanging cone fireplace, its oval cove, the diamond wood wall, the stone mobile,
          woven rope chairs, a grey banquette with ferns, and the window
  - 4978  close-up of the fireplace oval cove, the stone mobile, the diamond wood wall with light slots, the glass rail,
          the fern trough on its marble ledge, and the grey banquette
  - 4979  the star ceiling (oval edge, soffit band) and the buffet wall: buffet, menu totems, kitchen doors, shimmer wall
  - 4983  the star ceiling, looking up
  - 4985  the star ceiling, the coffered bar zone at left with its dark tile columns and neon loops, the 2nd oval with
          the chandelier, the phone rooms, and the louvered wood panels
  - 4986  the dining floor: green chairs, marble tables, the buffet counter with its lit wood front, and the hex
          marble tile path
  - 4987  the bar zone toward the window wall: coffered ceiling, dark plaster curved soffit, beige leather club-chair
          rows, and the banquette under the mural
  - 4988  coffered ceiling close-up, with neon loops and the back bar below
  - 4989  the whole bar: neon loops, back bar, TVs, the 3D hex-tile bar front, tan stools, club chairs, and a green rug
  - 4990  the cube bookcase (wood boxes) with a fern trough on top, a dark ribbed-tile column, and the coffered ceiling
  - 4991  the bar end: neon loops close-up, back bar, kitchen swing doors, the penny-tile floor strip, a black column,
          the 2nd oval, the chandelier and the etched phone-room glass
  - 4992  along the bar toward the window: stools, back bar, sofas and club chairs by the window
  - 4996  the mural wall (trees and a bird) over a dark green channel-tufted banquette, marble bistro tables and tan
          leather tub chairs
  - 4980-4982 (in contrib/m9-back-bar/ref_extra/) the curved backlit shelf wall over a curved quartz counter, next to
          the checkout at the stair top
  - 5038  going down the stair: the full-height diamond-inlay wood wall, the glass stair rail, reception below
  - 5039  from the stair top: the stone spiral mobile in the double-height void, the concourse glass, the reception desk
          and the mosaic "rug" on the ground floor
- The work room (already built): /mnt/project-files/sfo_club/ (README.md, lib/, scene/). Its storefront glass door is
  the entry point of this room. The quality modules still arriving are in /mnt/project-files/sfo_club/contrib-q/.

## Layout (MEASURED by M0, v1; full numbers in contrib/m0-plan-measure/PLAN.md and plan.json)
Zen confirmed the topology. The stair photos IMG_5038/5039 then moved the fireplace nook from the window side to the
stair side. Look at contrib/m0-plan-measure/plan_topview.png before placing anything.
Frame: metres, z up. Origin = centre of the work-room glass door threshold, on the main-room side.
+y = straight out of the door (toward the bar's back wall and the phone rooms), +x = to your right as you step out.
The window is on the -x side. The stair, fireplace nook and exit are on the +x side.
Confidence: high ±0.15 m · medium ±0.5 m · low ±1.5 m.
- Work room (built, P7): x -5.70..0.50, y -6.64..0.
- Entry: a white hex-marble path, y 0..1.5 in front of the door, running +x to the stair top / checkout, and branching
  north along the buffet front. Everything else is large-format grey porcelain.
- BIG STAR OVAL, straight out of the door: centre (-1.8, 5.6), semi-axes 4.2 (x) × 5.3 (y), axis-aligned (low-med).
  - The perforated field is at z ≈ 3.45, inside a curved drywall band whose underside is at 3.24. There is an LED cove at
    the field edge and a second at the band's outer edge. The flat ceiling beyond is at ≈ 3.0.
  - Under it: olive tub chairs on the round green rug, beige club-chair rows and marble dining tables.
- 2ND STAR OVAL: centre (-3.8, 19.5), semi-axes ≈ 5.0 × 3.8. The chandelier centre is at (-4.65, 20.2, 2.4), about
  1.0 m across (low).
- BACK WALL, y ≈ 23.5, x -7..3: phone rooms with tree-ring etched glass, louvered wood and white columns (low).
- BUFFET, on the +x side: the front runs from (4.0, 8.6), curves to x ≈ 5.5, then runs north to y ≈ 18. Counter 0.9.
  The back wall (shimmer wallcovering, kitchen doors, menu totems) is at x ≈ 7.5.
- BAR ZONE, on the -x side: x -21..-9, y 6..22.5 (low).
  - Coffered wood ceiling in RUNNING BOND: rows of coffers along x, with alternate rows offset by half a coffer. The
    module is ≈ 2.15 × 1.15 m, beam bottoms at ≈ 2.9 and lids at ≈ 3.2.
  - Dark ribbed-tile columns, 0.8 m square: two on the east edge at ≈ (-8.2, 13.7) and (-9.0, 19.5), and two near the
    window at x ≈ -18.5.
  - The cube bookcase runs along x ≈ -9, y 9..13.2, facing the bar zone, next to the east column.
- BAR on the north wall: the front is at y ≈ 21.0 and the back-bar wall at ≈ 22.0.
  - It is 9.4 m long, x -19.6..-10.2, and stops ≈ 1.4 m short of the window. Top 1.07.
  - The neon soffit bottom is at ≈ 2.6, with a rounded east end over the kitchen swing doors (x ≈ -10.3..-9.3, top ≈ 2.15).
  - A white penny/hex mosaic strip runs along the bar front.
- WINDOW WALL: x ≈ -21, y 6..22, head ≈ 2.75. It looks over the concourse walkway.
- MURAL WALL, the south wall of the bar zone: y ≈ 6.0, x -21..-5.6, facing +y.
  - The green channel-tufted banquette sits along its foot, under the dark venetian-plaster soffit.
  - Its white east end block at x ≈ -5.6 carries a TV facing +x into the star room.
  - What lies behind it (south) is unknown.
- FIREPLACE NOOK, on the +x side at the stair top: x 7..12, y -0.8..5 (low).
  - The oval cove is ≈ 4 × 2.5 at z ≈ 3.0, and the hanging cone fireplace is at ≈ (9, 2).
  - The curved grey banquette backs onto the fern trough on a white marble ledge, with a glass rail over the stair void.
  - The DIAMOND WOOD WALL runs along the nook's south side (y ≈ -0.8) and on down the stair.
- STAIR VOID: x 12..16, y -5..5, double height, down to the ground-floor reception. The STONE MOBILE hangs here.
- CURVED SHELF WALL + quartz counter (IMG_4980-4982): next to the checkout at the stair top, ≈ (8, -3) (low).
Heights: star field 3.45, band 3.24, flat ceiling 3.0, coffer beams 2.9 / lids 3.2, neon soffit 2.6, window head 2.75,
kitchen doors 2.15, storefront head 2.95, bar top 1.07, counters 0.9, dining table 0.75.
Matched cameras for every photo (rotation solid, position per its confidence): contrib/m0-plan-measure/cams/ and
plan.json → cameras.

## Shared setup for EVERY piece
- Read this file, /mnt/project-files/sfo_club/README.md and the README_*.md files in /mnt/project-files/sfo_club/lib/.
  Reuse the library, don't fork it: materials.py, woodcraft.py, plants_real.py, lounge_v2.py (it already has a
  perforated_ceiling, chandelier_v2, lounge_chair_v2, figure, suitcase and planter_v2), lighting.py, and
  contrib-q/q2-lighting-physics/lighting_physical.py.
- Blender: `python3 -m venv /opt/bvenv && /opt/bvenv/bin/pip install bpy==5.3.1`, then run /opt/bvenv/bin/python.
  - Cycles is CPU only; use light tree and path guiding.
  - When running headless with compositor nodes, set scene.render.compositor_device = "CPU".
  - The venv has no PIL; use system python3 for image work.
- Copy what you need to local disk and work there (/mnt/project-files is a slow network mount).
- Write ONLY to /mnt/project-files/sfo_club_main/contrib/<piece-id>/:
  - a NEW module (main_<piece>.py) with documented builder functions
  - NOTES.md: what it builds, how to call it, parameters, the cost of a render
  - previews: a hero close-up plus an in-context render, side by side with the reference photo crop
- Do not edit /mnt/project-files/sfo_club/lib/. Use real-world metres. Object-space materials need applied scale.
  Builders take (location, rotation_z, collection, seed, **params) and return the root object.
- Originality: no brand logos, no copyrighted artwork, no real people. Where the real place uses a recognisable
  designer product or artwork, model an original piece in the same spirit (form language, material, scale).
- Take the time you need. Quality over speed.
