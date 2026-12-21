# M16 hanging-fireplace

The suspended black cone fireplace in the fireplace nook (IMG_4976, edge of 4978). It's an original design in the
spirit of the photographed piece. No maker's name, logo or exact product geometry is copied.

**Module:** `main_hanging_fireplace.py` (self-contained, only `bpy`/`bmesh`; it doesn't import or edit `lib/`).

```python
import sys; sys.path.insert(0, "/mnt/project-files/sfo_club_main/contrib/m16-hanging-fireplace")
import main_hanging_fireplace as HF
root = HF.build_hanging_fireplace(location=(x, y, floor_z), rotation_z=0.0, collection=coll, seed=0,
                                  ceiling_z=3.40, rim_z=1.22)
```
`location` is the floor point under the fireplace axis. All heights are absolute above it. The root is the Empty
`M16_hanging_fireplace`, and every part is parented to it with identity inverses. `rotation_z` turns the glass
door (local -y is the front).

## Parameters (`HF.DEFAULTS`)
| key | default | meaning |
|---|---|---|
| ceiling_z | 3.40 | underside of the oval cove the flue enters (M0 should give the measured value) |
| rim_z | 1.22 | bottom of the hood's rolled rim. Photo: rim-to-ceiling is about 2.2 x the rim diameter |
| hood_d | 1.00 | rim outer diameter |
| flue_d | 0.24 | flue diameter (photo: 0.235 x rim) |
| flare_h, flare_p | 0.80, 1.6 | trumpet: r = rf + (R - rf)(1 - t)^p over flare_h. **Fitted to the photo silhouette** (see below) |
| sheet, bead_r | 3 mm, 6.5 mm | spun-steel wall and rolled-rim bead |
| sleeve_drop | 0.16 | telescopic slip-joint sleeve, distance below the ceiling |
| glass_d, glass_h, glass_t | 0.60, 0.40, 5 mm | glass cylinder (photo: 0.59 x rim wide, 0.41 x rim tall) |
| door_deg, door_center_deg | 110, -90 | the hinged door arc and where it faces |
| bowl_depth | 0.13 | hearth bowl belly |
| n_logs | 4 | 1..5 logs |
| flame_strength | 1.0 | flame emission multiplier. It's baked into `M16_flame` on the first build. Afterwards, tweak the `param:flame_strength` Value node (default 10) |
| light_watts | 55 | each of the 3 flicker lights. The ember up-light is 0.35 x this |
| segments | 160 | resolution around the axis |
| `lit=False` | | build without the flames and lights (a cold fireplace) |

Each part has its own builder with the contract signature `(location, rotation_z, collection, seed, parent=None,
**params)`: `ceiling_collar`, `flue_and_hood`, `glass_screen`, `hearth_bowl`, `firewood`, `flames`, `fire_lights`.
Their origin is the rim centre, except the collar.

## What is modelled
**Ceiling collar.** A 10 mm black escutcheon with an eased edge, standing 4 mm off the ceiling (a shadow gap).

**Flue and hood.** One spun thin-wall shell, closed inside the ceiling:
- a straight flue flaring into a trumpet hood
- a rolled bead at the rim, with a real 3 mm wall (so the inside of the hood exists and is shaded)
- a slip-joint sleeve with three set screws
- a rolled-sheet seam bead up the back of the flue

**Hood paint** (`M16_hood_paint`), in object space keyed on height above the rim and the surface normal:
- satin black high-temperature paint with orange-peel, faint spinning (lathe) rings under the paint, and
  circumferential anisotropy
- **heat discolouration**: the inner flare and the rim cook to a chalky grey-brown and go flatter, mottled
- a few burnt-off spots on the bead show bare steel with a straw/bronze **temper film** (thin-film interference)
- a sooty, velvety **smoke lip** on the outside just above the rim, heavier at the door side
- velvet soot up the throat, and a very faint dust bloom on the up-facing flare

**Glass screen**:
- a 5 mm thin-wall ceramic glass cylinder, made of a fixed arc plus a 110° hinged door arc with 3 mm gaps
- top and bottom flat bands with inner retaining lips, and woven **rope gaskets** where the glass seats
- door stiles, two hinge knuckles, and a **coil-spring cool-touch handle** (26 turns of wire on a rod, on standoffs)
- 4 round posts from the bowl lip up into a **bracket ring inside the hood**, with 6 gussets to the hood wall
- the glass has a streaky **soot haze** on its upper third and a faint ash bloom at the foot
- shadow rays pass through the glass. The library's `glass_clear` blocks the fire's light when caustics are off.

**Hearth**:
- a spun bowl with a rolled lip and a turned finial below
- a lumpy **ash bed** that glows faintly under the logs
- a **cast-iron grate**: side rails, 7 cross bars with upturned log stops, legs into the ash, and a rusty sand-cast
  skin

**Firewood**: 4 logs, two along the grate and two crossing on top.
- Each log is unique: oval, bowed, with knots and bark ridges. Some are split. The ends are sawn and eased.
- The shader (`M16_firewood`) uses mesh attributes: `m16_end` (end grain with growth rings), `m16_split` (split
  face with long grain), and `m16_hot`.
- The bark is grey-brown with lichen and gives way to **alligator-checked charcoal**: warped Voronoi blocks with
  silvery sheen and deep cracks.
- Cracks **glow** (blackbody 900–1280 K) only where hot and in patches, pulsing with the frame. Hot upper blocks
  get a white **ash skin**.

**Embers.** About 170 irregular coal chunks with ash crusts and flickering cores.

**Flames** (`M16_flame`):
- 7 emissive **volume** tongues (box domains with Generated coords)
- a tapered envelope warped by 4D noise that scrolls up with the frame, with fine licks, pointed tips and
  breakaway holes higher up
- colour is blackbody, from about 1650 K at the edges to about 2650 K in the core
- each tongue is different (Object Random). `seed` shifts all of them, and the frame animates them (drivers are
  simple expressions, so no Python auto-exec is needed).
- They're visible to camera, glossy and transmission, but **not diffuse**. The illumination comes from
  `fire_lights`: 3 point lights at 1750–1850 K flickering by a sum of sines, plus a 1300 K disk up-light under
  the logs. All are hidden from camera and reflections. This is much less noise than lighting by the volume.

## Photo fit (IMG_4976)
Silhouette widths measured off the photo crop (rim = 340 px):
- the flue is about 80 px wide, so 0.235 x the rim
- the flare begins about 260 px above the rim, so 0.78 x the rim
- the half-widths at 0.19, 0.65 and 0.77 of the flare height give p = 1.76, 1.53 and 1.47, so p = 1.6
- the glass is 0.59 x the rim wide and about 0.41 x the rim tall
- the rim sits about 2.2 rim diameters below the cove

The absolute scale assumes a 1.0 m rim. Scale `hood_d` and the rest together if M0 measures otherwise.

## Previews (`previews/`)
- `compare_4976.jpg`: the photo crop next to an in-context render. The stand-in nook is a placeholder oak wall,
  banquette, ledge and oval cove. The real ones come from M17/M20/M28.
- `hero.png`, `fire_macro.png`, `rim_macro.png`, `hero_sheet.jpg`: close-ups.
- `flame_variants.jpg`: seed 0 at frames 1 and 12, seed 3, and seed 7 at frame 30.
- Tools: `tools/render_m16.py <hero|fire|rim|full|context> out.png [res] [spp] [seed] [frame]` (env `DARK=1`
  turns off the room lights to judge the fire alone), `tools/batch.sh`, `tools/sheets.py`.

## Cost
CPU Cycles, 4 threads, with the stand-in nook:
| render | resolution | samples | time |
|---|---|---|---|
| hero | 768 px | 96 spp | 5.2 min |
| fire macro | 960 px | 96 spp | 5.1 min |
| rim macro | 800 px | 80 spp | 3.0 min |
| in-context | 712 px | 96 spp | 4.6 min |
| a variant | 400 px | 40 spp | about 1 min |

- The volume flames add about 25 %.
- Builds in 1.1 s: 39 objects, about 165 k triangles (mostly the 160-segment hood, the logs, the embers and the
  handle coil).

Lower `segments` for distant use.

## Known gaps / judgement calls
- In the photo the flames are smaller and lower: just a glow at the foot of the glass. Use
  `flame_strength` < 1 or `n_logs=3` for a quieter fire. The defaults show off the fire.
- With 55 W x 3 fire lights inside the hood, the hood's sooty interior reads orange from below. That is
  physically right (soot albedo 0.007 at about 100 W/m2), but it is only seen from seated-low cameras.
- The flare shows a soft horizontal reflection band. That is the room's ceiling/wall edge reflected in the
  satin paint, not a crease.
- The bowl is fully suspended (no floor plinth). The photo's view of the foot is blocked by chairs.

## Integration notes (M25/M28)
- The fire lights are scene lights. M25 can scale them via `light_watts`, or find objects named `M16_firelight_*` /
  `M16_ember_uplight`.
- In the photo the fire is a modest orange glow under daylight. 55 W x 3 reads right with a warm interior
  exposure.
- The hood's rim ring is lit by the oval cove LED above. The sheen on the flare is reflection, so it depends on
  M25's environment.
