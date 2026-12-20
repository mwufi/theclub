# Q6 chair-hero: the six management chairs, simulated

## Files
- `chair_hero.py` is a drop-in replacement for `lib/chair.py` (v2). It keeps the builder name
  `office_chair_sling(...)`, `build_office_chair_sling(...)` and `install()`, and every v2 parameter. It imports
  `assets` and `chair` (for `_ibeam` and `_rounded_loop`), so put it next to them in `lib/`.
- `build_scene_q6.py` is `scene/build_scene.py` with three lines added. With `SFO_CHAIR_HERO=1`, which is the
  default, it calls `chair_hero.install()` after `CHAIR.install()`. It also adds two hero cameras,
  `cam_chairs_rear` (like IMG_4970 but closer) and `cam_chair_low` (3/4 view of the pulled-out chair).
- `tools/render_hero.py` makes the studio close-ups: `python render_hero.py LIB OUTDIR [views] [res] [spp]`.
- `previews/`:
  - `q6_compare.jpg`: the main sheet (photo, v2 and hero, all in the current room scene).
  - `render_*_hero.png` and `render_*_v2.png`: renders of the room scene at 1024 px and 64 spp.
  - `chair_hero_*.png`: studio close-ups.
  - `sim_fields.png`: the solved sling fields.

## How to use it
```python
import assets as A, chair, chair_hero
chair.install(); chair_hero.install()      # every A.build("office_chair_sling") is now the hero chair
A.build("office_chair_sling", location=(x, y, 0), rotation_z=math.pi, swivel=0.1)   # a fresh seed is assigned automatically
A.build("office_chair_sling", ..., seed=3, wear=0.7, creep=0.5)                     # or set them explicitly
```
New parameters:
- `seed`: per-chair variation. `None` gives no variation.
- `vary`: scales the variation. `0` turns it off.
- `wear`: 0 to 1, edge abrasion on the rolls and arm pads.
- `creep`: 0 to 1, permanent seated sag and creases.
- `sag`: sag of the sling between the rails, in metres.
- `padding`: foam thickness of the cushions, in metres.

`install(auto_seed=True)` wraps `assets.build`. Any chair built without a `seed` gets the next one (101, 102, ...),
so the six chairs in the room all differ.

## What is simulated, and how
The sling is solved as physical membranes on its own grid. The grid runs across the chair (u) and along the sling
(arc length s), and is mapped onto the sling's centre-line frames. The steps:

1. **Global sag.** The sling is a tensioned, anisotropic membrane clamped in the two rail channels and at the rolls:
   `-(Tu z_uu + Ts z_ss) = q`. The load is the normal component of gravity, plus a preload bow, plus an optional
   "creep" load. Creep is the permanent dish left by years of sitters, centred on the seat pan and the lumbar area.
   The equation is solved exactly with a 2-D sine transform (numpy FFT), then scaled to `sag`.
2. **Cushions.** Each skin is a membrane on an elastic foam foundation (Winkler), `Tu f_uu + Ts f_ss = k(f - t_foam)`.
   The skin is glued to the other skin along every welt and pinched into the rail channel. Relaxation solves it in
   0.3 s. This produces the real padded-welt profile, a flat top with rounded shoulders, instead of a sine bump. The
   rear skin has a much thinner foam layer, so the welts show only as faint lines from behind, as in IMG_4965.
3. **Creases.** The creep field and the welt shoulders give a `crease` field. It raises shallow geometric wrinkles
   (0.35 mm, parallel to the welts) in the loaded zones, and the leather shader reads it as an attribute.
4. **The section is closed.** It runs front skin, rolled edge into the channel, rear skin, rolled edge, so there is
   no solidify modifier and no paper-thin edge.

I used analytic membrane solves rather than Blender's cloth simulator. They are deterministic, run headless in about
1 s per chair and need no baking, and the result is the equilibrium that a cloth simulation with internal pressure
would settle into.

## Materials
All of them are new and prefixed `chair_hero_`. The shared library materials are not modified.
- **Leather** (`front`, `rear`, `roll` variants), mapped by UV in metres, so the grain is the same size everywhere:
  - two scales of pebble grain (about 1.2 mm and 3 mm) and pores;
  - stitch rows 4.2 mm either side of each welt, with tilted stitches, needle holes and black thread;
  - a satin coat and a small subsurface term;
  - wear from the `wear` attribute, which is highest at the roll ends, along the top edge and at random grab spots.
    Worn hide gets lighter and matte, like the scuffed corner in IMG_4970.
- **Polished cast aluminium**:
  - measured F0 of about 0.91, with an F82 edge tint;
  - anisotropic polish lines that follow each part (the UV tangent runs along every sweep), plus faint smudges;
  - orange-peel waviness, so reflections wobble the way they do on real castings;
  - **casting seams as geometry**: a 0.25 to 0.3 mm parting-line ridge on the arm loops and legs.
- **Chrome** (gas lift, hub caps, lever): darker and bluer than aluminium, close to a mirror.
- **Rubber casters**:
  - lathed twin wheels with tread grooves, a rounded shoulder, a sidewall and a recessed chrome hub cap;
  - the rubber has a dust film only on the upward-facing parts;
  - each caster has a rounded aluminium body between its wheels.
- **Mechanism**: stippled glass-filled nylon.

## Per-chair variation (from the seed)
Each seed adds:
- tilt of 0 to 3 degrees and recline of 0 to 4 degrees;
- a swivel jitter of about 4 degrees;
- a seat height change of up to 12 mm either way;
- different caster angles;
- wear between 0.25 and 0.8, and creep between 0.3 and 0.9.

These add to any explicit parameters, so `build_scene.py`'s ±0.12 swivel still applies.

## Cost
- At `detail=1`, one chair has about 250k triangles after modifiers and builds in about 1 s.
- `detail=0.5` gives about 125k triangles in 0.3 s.
- In the room, six hero chairs add no noticeable render time: about 130 s per view at 800 px and 40 spp on 4 CPU
  cores, the same as v2.

Recommended final settings: 64 to 128 spp with OIDN, and glossy bounces of 4 or more so the aluminium can reflect
itself. The room's `setup_render` uses 3. Path guiding is on in the studio tool.

## Known limits
- The membrane solves are small-deflection, which is right for a sling under tension. A person sitting in the chair
  would need a true contact simulation.
- The arm pads and rolls are shaped analytically (crowned superellipse bolsters with wear), not simulated.
- The stitches are bump-mapped in the material, not geometry. At 0.3 m they read correctly; in a macro shot a few
  millimetres away they would need real thread geometry.
- The `cam_4970` camera in `build_scene.py` is still the hand-placed one, which is known to be off. `cam_chairs_rear`
  is the better close-up for judging the chairs.
