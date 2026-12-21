# M6 walls: the vertical surfaces that aren't features

Module: `main_walls.py`. Put it next to the library modules. It imports `materials`, `woodcraft` (needed for
the cherry joinery of the louvered panel) and `lighting_physical` (grazer photometry and CCT colour); all three
are in `sfo_club/lib` or `sfo_club/contrib-q/q2-lighting-physics`. It needs no textures on disk: the tree-ring
artwork, screen content and service sign are generated with numpy when you build, and packed into the .blend
(pass `tex_dir=` to `phone_room_front` to also write the ring PNG).

References: IMG_4979 and 4985 (shimmer wall, louvered panels, menu totem, buffet back wall), IMG_4985 and 4991
(phone-room fronts), IMG_4991 (kitchen doors), IMG_4985 (wall TV, painted walls).

## Frame (same convention as M9)
Every builder works in a LOCAL frame:
- the wall face is the plane y = 0 and the room is on +y
- x runs along the wall from x = 0; z is up from the finished floor
- seen from the room you face -y, so **local +x is on your LEFT**

`location` is where local (0, 0, 0) goes, and `rotation_z` turns local +y to face the room. Use 0 for a wall
facing +y, pi for one facing -y, +pi/2 for one facing -x and -pi/2 for one facing +x. Every builder takes
`(location, rotation_z, collection, seed, **params)` and returns its root Empty, with the parts as children.

## What it builds

| builder | what is modelled |
|---|---|
| `shimmer_wall()` | The shimmering wallcovering behind the buffet, as real geometry. A displaced relief mesh is generated per wall at 4 mm spacing (0.7 M verts for 4 × 2.7 m): smooth vertical rivulets (ridged noise, stretched 3.5×) beaded with droplets, about 6 mm deep, so it reads like water sheeting down a wall. It is hung in 1 m drops with V-groove butt seams. The glaze is a pale silver-white body with a glassy clear coat and ~1.5 mm metallic mica flakes (per-flake normal tilt). A concealed LED **grazing slot** (`lighting_physical.grazer_slot`, 3000 lm/m, 4000 K) sits at the head under a 0.16 m return: the sparkle and the bright-top-to-darker-bottom gradient in the photos come from that grazer. |
| `louvered_panel()` | A cherry-clad panel (`m6_cherry` woodcraft preset: grain per piece, eased arrises, satin lacquer). It has vertical-grain boards with 3 mm shadow reveals and two inset louvered access doors. Each door is a stile-and-rail frame with 42° blades housed 6 mm into the stiles, front edges lower so the closet is screened. There are 3 mm door reveals, a centre mullion, chrome cam locks, and a black cavity behind. |
| `phone_room_front()` | A black anodised storefront: 50 mm face mullions, head, floor shoe, and clad posts between rooms. Glass doors have 75 mm stiles, 90/140 mm rails, a closer cover, 1.06 m bronze offset pulls on stand-offs (both faces) and a bronze plaque with engraved lines. The 12 mm acid-etched glass carries an **original tree-ring graphic** generated per front (`tree_ring_graphic`, below). A white drywall header runs from the head to `head_to`. With `rooms=True` it adds lit rooms behind: partitions behind each post, a back wall, carpet, an acoustic ceiling, a 0.5 m ceiling panel light (1600 lm, 3500 K), a cherry desk ledge and a tan lounge chair, so the frosted glass glows the way it does in the photos. Default: 3 rooms, 6.84 m (`DEFAULT_PHONE_BAYS`). |
| `tree_ring_graphic()` | The ORIGINAL ring artwork: one ring system per ~2.6 m of front, each with its pith on the glass. Rings have uneven annual growth (lognormal widths and a slow trend, tight pith rings) and an outline wobble (6 angular harmonics, eccentric growth on one side, a 2D warp). Lines are 2-4 mm with long dry breaks; there is a heavier bark line and 1-3 radial drying checks. Systems overlap and cross, as in IMG_4991. The ink is an olive-gold frit (diffuse, weakly translucent) on a translucent frost; a Fresnel glossy face sits on top, and the glass is transparent to shadow rays. |
| `kitchen_doors()` | Double-acting impact doors, as photographed: 25 mm black polyethylene leaves with 6 mm rounded edges. Each has a rounded-rect window cut (EXACT boolean) in a proud black rubber gasket, stainless U edge guards on the hinge and latch edges, stainless pivot cover plates with white instruction labels, and textured kick plates on both faces. A stainless jamb trim wraps the wall opening. Behind is a bright back-of-house corridor (4000 K) with a generic red-and-white service sign (bars, no legible text) seen through the windows. `finish="stainless"` gives brushed stainless leaves, which is what the brief text says; the photo shows black. `leaves=1` and `open_deg=` are also available. |
| `painted_wall()` | Drywall with orange-peel eggshell paint and a dark MDF base (100 mm) set into an 8 mm shadow reveal. Openings are cut through (the base skips them), and optional stainless corner guards are added. |
| `thermostat()` | A generic 86 × 124 mm digital thermostat: rounded body, gloss black display with lit digits (a font object, "71" by default), and a 4-button strip. |
| `outlet()` | Decorator plates, 70 × 115 mm: `duplex` (real slot and ground-hole geometry), `usb`, `switch`, `data`, `blank`; white or black. |
| `wall_tv()` | A flat TV on a low wall mount, with `frame="white"` (lacquered picture-frame surround, as the brief says), `"black"` (thin bezel, as in IMG_4985) or `"none"`. The invented "lounge" slide is an abstract lifestyle image with a caption band of text bars and an original mark. The screen is an emission at `nits` (250 cd/m² default) under an AR-glass Fresnel layer. |
| `menu_totem()` | A free-standing 55" portrait digital totem (IMG_4979): black aluminium housing with a chin and a rounded steel base plate, showing an invented menu board (section bars, item rows, price bars, two food blobs), 350 nits. |
| `buffet_back_wall()` | Assembly of the buffet back wall. From x = 0 (south end, on your right when facing it): shimmer wall B and menu totem, white pier, painted wall with a stainless back-of-house door, thermostat and outlet, white pier, shimmer wall A, louvered panel. 9.4 m by default. |
| `place_in_main_room()` | Drops the pieces into the M0 frame (see below). |

## How to call
```python
import sys; sys.path[:0] = ["<sfo_club/lib>", "<contrib-q/q2-lighting-physics>", "<contrib/m6-walls>"]
import main_walls as W
W.place_in_main_room(collection)                     # everything, in the M0 measured frame
# or piece by piece:
W.shimmer_wall((x, y, 0), rot, coll, seed=3, width=4.0, height=2.7, res=0.004, grazer_lm_per_m=3000)
W.louvered_panel((x, y, 0), rot, coll, width=1.4, height=2.75, doors=2, louver_z=(1.30, 2.56))
W.phone_room_front((x, y, 0), rot, coll, seed=21, bays=None, height=2.44, rooms=True, tex_dir=None)
W.kitchen_doors((x, y, 0), rot, coll, width=1.0, height=2.15, finish="black", open_deg=(0, 0))
W.painted_wall((x, y, 0), rot, coll, width=3, height=3, openings=[(x0, x1, z0, z1)], corner_guards=(0,))
W.thermostat((x, y, 1.45), rot, coll); W.outlet((x, y, 0.3), rot, coll, kind="usb")
W.wall_tv((x, y, 1.7), rot, coll, size_in=55, frame="white"); W.menu_totem((x, y, 0), rot, coll)
```
Main parameters:
- shimmer: `relief` (6 mm), `cell` (16 mm droplet), `stretch` (3.5), `panel_w` (1.0 m drops), `res` (4 mm; use
  8 mm beyond ~4 m), `grazer`, `grazer_kelvin`, `soffit`
- louver: `blade_deg`, `blade_pitch`, `stile`, `rail`, `wood` (any woodcraft preset)
- phone front: `bays` (list of `{kind: fixed|door|post, w}`), `face`, `frame_d`, `head_to`, `room_lm`,
  `room_kelvin`, `ink`, `ring_step` (45 mm average annual ring), `ppm` (artwork px per metre, 360)
- kitchen doors: `window`, `window_r`, `window_z`, `kick_h`, `leaf_t`, `wall_t`, `corridor`, `corridor_lm`

## Placement in the M0 frame (`place_in_main_room`)
- **Buffet back wall:** x = 7.5, facing -x (rotation +pi/2), from y = 8.6 north for 9.4 m. The order was matched
  to IMG_4979 and 4985: the louvered panel is the north end.
- **Phone rooms:** on the back wall y = 23.5, facing -y, x -0.2 to -7.04. A second louvered panel sits at
  x 0..1.4.
- **Kitchen swing doors:** in the back-bar wall y = 22.0, x -10.3 to -9.3, facing -y. The green wall around
  them is a stand-in (`m6_tile_green` paint). M9's `tile_wall` or M28 should replace it.
- **Mural east-end TV:** (-5.6, 4.6, 1.7), facing +x, 50" black bezel.

The in-context renders use the M0 photo cameras. The kitchen doors and the phone rooms land where the photos
put them, within about 0.3 m on screen in IMG_4991. The buffet wall order matches IMG_4979. M0 rates all of these
positions low confidence (±1.5 m), so M28 should nudge them.

## Previews (`previews/`)
- `compare_*.jpg`: the photo crop(s) on the left, the M6 render(s) on the right:
  - shimmer: hero and macro
  - phone_rooms: hero and macro
  - kitchen_doors
  - fixtures: wall + TV + totem, and a thermostat/switch macro
  - context_4979, context_4985, context_4991: M0 cameras
- `render_*.png`: the raw renders.

The stage in the hero renders is a PLACEHOLDER, standing in for pieces other briefs own: floor, ceiling, a
buffet counter, room fill lights, and in the context views flat glowing discs for the star ovals.

## Render cost (4-core CPU, Cycles, light tree + path guiding, OIDN)
- 1200 × 900 at 96 spp: about 3.5 min per hero view; the M0 context views take about 2-3 min.
- Build times: `buffet_back_wall` 1.5 s (0.9 M shimmer verts in total), `phone_room_front` 4 s at 360 ppm
  (2460 × 880 artwork), kitchen doors 0.2 s.
- Tools: `tools/render_m6.py` (views: shimmer, shimmer_macro, phone, phone_macro, kitchen, fixtures,
  ctx_<photo>) and `tools/compare_m6.py` (system python3 + PIL).

## Known gaps / notes for M28
- The shimmer wall's real material is unknown: it could be a textured metallic wallcovering, cast glass tiles,
  or a water feature. The photos read as a frozen water sheet raked by a grazer, so that is what was built. In
  IMG_4979 it looks bluer than here, probably from the phone's white balance and the screens nearby. Change the
  glaze colours in `m_shimmer` if wanted.
- The glints only come alive at higher sample counts (the denoiser smears them at 96 spp). For hero stills use
  256 spp or more.
- The kitchen doors' brief text says stainless, but the photo shows black leaves with stainless edges. The
  default follows the photo; `finish="stainless"` follows the brief and is used for the buffet's back-of-house
  door, which reads as stainless in IMG_4979.
- What the phone-room interiors hold is a guess. Only the glow and the silhouettes show through the frost.
