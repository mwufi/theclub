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
- The work room (already built): /mnt/project-files/sfo_club/ (README.md, lib/, scene/). Its storefront glass door is
  the entry point of this room. The quality modules still arriving are in /mnt/project-files/sfo_club/contrib-q/.

## Layout (provisional, M0 replaces it with measured numbers)
Frame: metres, z up. Origin = centre of the work-room glass door threshold, on the main-room side.
+y = into the main room (the view of IMG_4975), +x = to your right as you stand there.
- Entry: a strip of white hex marble tile, ~1.5 m deep, then large-format grey porcelain tile.
- Main room under the BIG STAR OVAL: the ellipse is centred about (1, 7), with semi-axes about 8 x 5.5 m. The perforated
  field sits about 3.6 m up, inside a curved drywall soffit band at about 3.2 m that has an LED cove in its edge reveal.
  - Under it: olive swivel tub chairs on a round dark-green rug, rows of beige leather club chairs, and round marble
    dining tables with green side chairs.
  - BUFFET along the right wall (x ≈ +8, y 3..13): a curved run with a wood-wrapped fascia and LED cove above it.
  - Back wall (y ≈ 15): phone rooms with tree-ring etched glass in dark frames, louvered wood panels, and white columns.
- 2ND (smaller) STAR OVAL: centred about (-3, 13), with the starburst chandelier and a round inner drum.
- BAR ZONE to the left (x < -4): a coffered wood ceiling at about 3.0 m on dark ribbed-tile square columns (about 0.8 m
  square, on a ~6 m grid).
  - The bar runs toward the window wall. It has a curved wood-wrapped soffit carrying the neon loops, a back bar on a
    green tile wall, and kitchen swing doors at the inner end.
  - Rows of club chairs run toward the window. The cube bookcase stands by a column, facing the star room.
- MURAL BANQUETTE: along the far-left wall, under a dark venetian-plaster curved soffit, toward the window.
- WINDOW WALL (airside): floor-to-ceiling glazing along the far side of the bar zone and the fireplace nook.
- FIREPLACE NOOK: between the star room and the window, under its own oval cove (about 4 x 2.5 m).
  - A curved grey banquette backs onto a fern trough on a white marble ledge, with a glass rail and a drop to the
    terminal concourse beyond.
  - The carved diamond wood wall runs along its right side, and the stone mobile hangs in front of the glass.
Heights to verify: star field ~3.6, soffit band ~3.2, coffers ~3.0 to 3.3, fireplace oval ~3.3, doors 2.3, counters 0.9,
bar top 1.07, dining table 0.75.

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
