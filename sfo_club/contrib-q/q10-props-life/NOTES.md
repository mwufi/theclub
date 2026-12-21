# Q10 props-life — believable detail and wear

Everything is in one new module, `props_life.py` (drop it in `lib/` next to `assets.py`), plus the font it
uses (`fonts/Carlito-Regular.ttf`, SIL OFL, licence file alongside). `build_scene_q10.py` is
`scene/build_scene.py` with the module switched on (the diff is `build_scene_q10.diff`, about 30 changed lines).

## How to call it
```python
import props_life as PL
PL.install()            # assets.build("laptop_open" | "water_glass" | "table_tent_sign" | "outlet_plate" |
                        #   "data_plate" | "thermostat" | "rolling_suitcase" | "backpack" | "bowl_spoon") -> v2
...build the room as before (outlets/thermostat calls are unchanged and now give v2)...
PL.dress_room(DESK_X, D - DD / 2, desk_d=DD, desk_w=DW, chairs_xy=[(x, front - dy) for x, dy, _ in CHAIRS],
              suitcase=(2.30, front - 0.95, 0.25), collection=props)   # props + cable + backpack cloth + wear
```
`build_scene_q10.py --props-life 0` reproduces the old scene (that is how the "before" renders were made).
Every builder keeps the asset conventions (front faces -Y, metres, origin on its mount), so the builders also
work on their own via `assets.build(...)`.

## What's in it
| piece | detail |
|---|---|
| laptop_open | A 14-inch class unibody with no logo. Rounded plan, bead-blast anodised shell (anisotropic, with fingerprints), about 80 individual keycaps in a real layout (home-row and space bar polished by use), glass trackpad, perforated speaker grilles, side ports, hinge barrel and rubber feet. The display is black glass (reflective and smudged) that emits a generated document image like IMG_4965: menu bar wrapping the notch, toolbar with a blue button, sidebar tree, two columns of glyph-level text, and the purple selection at the top left. `root["port"]` gives the USB-C port position for cables. |
| charger cable | `rope_sim()` is a position-based (verlet) rope with gravity, bending, contact friction and box colliders (the desk and the laptop). It starts from the overmoulded USB-C plug, falls into a natural loop on the desk and dives into the power grommet's lid gap. The jacket is braided black. |
| water_glass | A soda-lime tumbler with a thick base and smudges. The water has a meniscus and a 0.2 mm overlap into the glass wall for a clean nested interface, plus 60 tiny air bubbles on the inner wall (IOR 1/1.333), as tap water does after it has stood. |
| bowl_spoon | The white glazed bowl from IMG_4965, on a foot ring, with a brushed-steel teaspoon resting on the rim. |
| table_tent_sign | IMG_4970 measured: black painted-wood U base (bar and posts, worn arrises showing wood, dust on top) holding a 0.095 x 0.127 peach card between two 2 mm acrylic sheets. The text layout comes from the photo: "Stay / Connected", WI-FI NAME (letter-spaced), The Club SFO, PASSWORD, and the password. The real password is unreadable in the photo, so the param defaults to `clubsfo`. The camera sees real refractive acrylic. Every other ray passes through it (slightly tinted), so the card gets direct and bounced light. Without that, with refractive caustics off, Cycles leaves the card dark brown. |
| outlet_plate | A standard duplex receptacle on a pillow-edged plate. The hot and neutral slots and the U-ground are real blind cavities, cut with an applied exact boolean and lined in black. The slotted centre screw is cut too, at a random slot angle. The plate and receptacle whites are slightly mismatched, as in real installs, and the plate has finger smudges. |
| data_plate | Two blue keystone jacks with cut RJ45 openings and 8 gold contacts each, a label strip, and two slotted screws. |
| thermostat | Pillowed body, reflective LCD showing "72 °F", three buttons, vent slots. |
| rolling_suitcase | The rounded polycarbonate shell is a projected subdivided cube with moulded grooves on the front and back. The seam is recessed and carries a real zipper: woven tape and about 500 individual teeth, two sliders with pulls. The shell material is a glossy coat over grain, with scratches, low scuffs and smudges. Spinner wheels have a corner housing, swivel, fork and twin treaded tyres. The handles are telescopic and top. |
| backpack | Woven-nylon shader (basket-weave bump, fibre sheen, faint dust), a front pocket, and coil zippers projected onto the surface (teeth, slider, cord pull), with webbing straps and a grab loop. `settle_backpack()` runs Blender cloth (low compression stiffness, slight internal pressure, self-collision) so the bag slumps against the suitcase and floor as in IMG_4964. The pocket, zippers and straps follow it through bound Surface Deform modifiers. The result is frozen to plain meshes, so the .blend has no simulation cache. |
| wear (`apply_wear`) | Node injectors that wrap any Principled BSDF. Dust (up-facing, patchy, heavier in crevices, single specks) goes on metal_black and plastic_black. Fingerprints (Voronoi-scattered whorls of 0.48 mm ridges plus smear haze, in roughness) go on chrome, leather, quartz, laptop, screen, acrylic, glass and plates. Grey shoe and caster streaks go on the black rubber base (carpet_edge_black, below 10 cm). Floor wear follows the chair positions: concentric caster arcs and a trampled annulus (darker, slightly shinier crushed pile on carpet; dulled and lightened satin on the LVP, which also gets two standing spots in front of the credenza). Elbow polish runs along the desk front edges. Each injector can be used on its own: `add_dust`, `add_smudges`, `add_scuffs`, `add_floor_wear`, `add_desk_polish`. |

Placement follows the photos. The laptop sits left of desk 1's grommet with the glass to its left
(IMG_4964/4965), the bowl is on desk 2, the sign is where it was, and the backpack leans on the suitcase.

## Cost
- Build: about +8 s (cloth settle about 5 s for 46 frames, rope about 1 s, booleans under 1 s). Total scene build is 14 s.
- Render: no measurable change at 1024 px / 48 spp (4–5 min per view on 4 CPU cores). The water glass and bubbles
  are the only expensive bits, and they cost something only in close-ups.
- Recommended final settings: the scene's own (`--res 1024 --samples 40..64`, denoised). For the q10 close-up cameras,
  64–128 spp keeps the fingerprints and glass clean.

## Files
- `props_life.py` is the module. `fonts/` holds Carlito Regular (OFL).
- `build_scene_q10.py` and `build_scene_q10.diff` give the scene integration and add three detail cameras: `q10_desk`, `q10_bags`, `q10_wall`.
- `tools/props_lookdev.py` renders per-prop close-ups (`python props_lookdev.py LIB OUT [names] [res] [spp]`).
- `previews/` holds the per-prop lookdev images, the in-room before/after renders, and comparison sheets against the photos.

## Known limits
- Key legends are not modelled. At room distance they would not show, but they would in a macro shot.
- The bubbles and meniscus need about 128 spp in a close-up to clear the glass noise.
- The backpack's top still crumples a little where the dome pole sits. The body gets a smoothing pass, but the
  zipper and handle bound to it keep some spiky folds (visible in q10_bags). A sewn top panel instead of a pole is
  the next step.
- The `--wear` flag in build_scene_q10 only switches wear on or off (0). Its strength is
  `PL.apply_wear(strength=...)`.
