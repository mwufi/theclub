# SFO Club — quality pass ("better than reality") — parallel briefs

Goal from Zen: spare no expense on physical simulation and rendering so the room looks BETTER than the photos.
Resolution is not the point; quality is. Think: real geometry instead of bump, simulated materials, physically
calibrated light, clean but believable detail.

## Shared setup (every piece)
- Start from the CURRENT library: /mnt/project-files/sfo_club/lib/ (+ README.md, scene/build_scene.py, renders/final/).
  The room now follows the measured plan (`architecture.build_room_measured`, ROOM_MEASURED). The scene builder is
  scene/build_scene.py; current renders and photo comparisons: renders/final/compare_*.jpg. Read README.md first.
- Photo numbers: 4963 door/lounge · 4964 whole room · 4965 lattice + desks · 4966 stone close-up · 4967 moss
  triangle · 4968 ceiling cove corner · 4969 desk wall with 3 prints · 4970 desk close-up · 4971 one print ·
  4972 shelves · 4973 credenza · 4974 bench + slat partition. Photos: /mnt/project-files/sfo_club/ref/ (1200 px) and
  full-res originals (2576 px) in /mnt/project-files/sfo_club/ref/full/; the video is /mnt/project-files/uploads/hearth/45646d00-8cc3-4aaa-9fdd-da60ce0f0df2.
- Blender: `python3 -m venv /opt/bvenv && /opt/bvenv/bin/pip install bpy==5.3.1`, run with /opt/bvenv/bin/python.
  Cycles CPU only. Path guiding (cycles.use_guiding) and light tree work on CPU — use them. Headless: set
  scene.render.compositor_device = "CPU" if you add compositor nodes. No PIL in the venv (use system python3).
- Copy lib/ to local disk and work there (the shared mount is slow). Write ONLY to
  /mnt/project-files/sfo_club/contrib-q/<piece-id>/ : changed/new .py (prefer NEW modules or whole replacement
  functions, so pieces merge cleanly), NOTES.md (what, how to call it, cost), and before/after renders in the
  CURRENT room scene (run scene/build_scene.py with your change) next to the reference photo.
- Keep public APIs; add params. Real-world meters. Object-space materials need applied scale.
- Budget: take the time you need. Renders for your checks can be slow; say what final settings you recommend.

## Q1 stone-geometry — carved limestone tile as real geometry
The sculpted tile is the dominant surface. Replace bump/displacement with real per-tile carved geometry
(instanced tile set: e.g. 20–40 carved tile variants built with bmesh/booleans/sculpt-like deformation, scattered
with geometry nodes or instancing on the wall grid, with joints, chipped arrises, slight per-tile tilt).
Limestone shading: subsurface, pores, fossil specks, faint dust in carved hollows (AO-driven). Must read like
IMG_4966/4967 at 0.5 m and like IMG_4964 at 6 m. Deliver `stone_wall.py: build_stone_wall(p0, p1, height, ...)`.

## Q2 lighting-physics — physically calibrated lighting + render settings
Real LED cove: emissive strip in the actual cove pocket geometry (not just tilted area lights), measured lumen
values, light bouncing off the soffit/ceiling as in IMG_4968; downlights with real IES-like distributions, trim
reflectors; the wall-wash that makes the stone read (it exists in the photos — find its physical source and model it).
Path guiding, light tree, clamping strategy, filter glossy, denoiser (OIDN with albedo/normal passes), adaptive
sampling, AgX/Filmic look, physical camera (24 mm eq, f/1.8-ish phone, slight DOF only where the photo shows it).
Calibrate exposure/WB against the photos' paper-white of the prints and wall. Deliver lighting_physical.py +
recommended render config.

## Q3 wood-craft — slats, lattice, millwork as real joinery
Slat wall: individual slats with rounded arrises, veneer wrap edge, real end grain at cuts, MDF core visible where
appropriate, black acoustic felt with fibre (sheen) behind. Lattice: proper half-lap/mitre joints where members
cross (no z-fighting overlaps), eased edges, grain following each member, satin lacquer with coat layer.
Desks/credenza: edge banding, slight reveal lines, drawer/door gaps. Deliver woodcraft.py (drop-in builders).

## Q4 moss-sim — preserved moss panels as real geometry
Geometry-nodes or bmesh scattered reindeer/sheet moss clumps (branching cushion clusters, thousands of instances,
2–3 clump species, colour variation, translucency) recessed in the lattice triangles. Must hold up at IMG_4967
distance (~0.6 m). Deliver moss.py: build_moss_panel(polygon, depth, density, seed).

## Q5 floors — carpet tile + LVP as geometry/simulated surfaces
Carpet: loop-pile carpet tiles (geometry-nodes hair/loops or high-detail displacement), the cloudy grey pattern from
IMG_4964/4965, tile seams, the black transition strip. LVP: individual planks with micro-bevel, slight height
variance, embossed-in-register grain, satin sheen with scuffs. Deliver floors.py (replace architecture.floor_zones
output, same signature).

## Q6 chair-hero — the six management chairs, simulated
Cloth/soft-body simulation (or shape keys) for the leather sling sag and welts, leather material with pores,
creases and edge wear, polished cast aluminium with anisotropic highlights and casting seams, rubber casters.
Per-chair variation (tilt, swivel, slight recline). Start from lib/chair.py. Deliver chair_hero.py with the same
build function + install().

## Q7 plants-real — ferns and shelf foliage with real botany
Fern fronds with proper pinna geometry, vein normal maps, subsurface/translucency, slight dust; the trailing plant;
believable soil/moss topping. Start from lib/decor.py. Deliver plants_real.py with install().

## Q8 ceiling-detail — ceiling as built
2x4 ft lay-in acoustic tiles (measured!) with fissured texture as geometry or strong displacement, exposed white
T-bar grid with real profile, tegular/flat edges, the 2x2 supply diffuser, return grille, smoke detectors, speakers,
fire strobe at their measured spots (see contrib/p7-room-measure/plan.json), drywall soffit with taped-joint
subtlety and paint sheen. Deliver ceiling.py.

## Q9 glass-lounge — storefront glass and the lounge beyond
Physically correct glazing (thickness, green edge tint, reflections of the room), acid-etched film with soft
gradient, door hardware, and a much richer lounge backdrop (IMG_4963): perforated starry ceiling as real holes
with backlight, chandeliers with crystal caustics, upholstered chairs, plants, people as tasteful low-detail
figures. Start from lib/backdrop.py. Deliver lounge_v2.py.

## Q10 props-life — believable detail
Laptop (screen content like the photo), water glass with liquid, sign with the real "Stay Connected" text layout,
cables/power cords to the grommets, the luggage and backpack upgraded (zippers, fabric weave), outlet plates with
screws, thermostat. Subtle realism: faint dust on dark surfaces, fingerprints/smudges on glass and glossy plastic,
scuffs on the black base and floor near chairs. Deliver props_life.py.
