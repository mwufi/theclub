# M7 bar-counter: the bar die and top

Module: `main_bar_counter.py` (bpy 5.3, no library edits, no external files). The materials live in the module (`M7_*`).

```python
import sys; sys.path.insert(0, "/mnt/project-files/sfo_club_main/contrib/m7-bar-counter")
import main_bar_counter as BC
root = BC.build_bar_counter(location=(x, y, 0), rotation_z=a, collection=coll, seed=7)   # all defaults
BC.stool_positions(root)        # [(x, y, heading)] in world space, 0.42 m in front of the tile, for M10
BC.bar_path(**params)           # the tile-face path (BarPath.eval(s) -> P, N) for M5's penny strip etc.
```

## Local frame
- The root Empty sits on the floor. The straight front runs along local +X, from x=0 (where the end-A curve starts) to x=`length`.
- The tile face is at y=0, the guest side is -Y (the library convention), and the bartender side is +Y.
- End A, the kitchen end, curves back toward +Y and dies into a wall or column after `tail_a`, as in IMG_4991.
- End B, the window end, is square by default, with a tiled end panel and a corner trim.
- Every part is a child of the root with an identity transform, so the object-space materials stay at real scale.

## What it builds (13 objects, about 107k faces after modifiers, built in 1.2 s)
| part | detail |
|---|---|
| `_tiles` | The 3D "tumbling blocks" hex tile, as real geometry. Each tile is a cube-corner relief: the apex stands 25 mm proud, and three planar rhombus faces meet a rim at alternating depths (0 / h/2), so neighbours meet without steps. Each tile also has side walls, a 1.1 mm rolled glaze edge (Bevel), random ±0.4 mm depth, a ±0.2° tilt and a kiln-batch tone. Tiles are cut cleanly at the toe, the apron and the ends, and they bend around the curve. Hex circumradius 50 mm (87 mm across flats), measured against the 9 cm apron in 4991. |
| `_grout` | A recessed grout bed that follows the relief (1.5 mm below the faces), with dirt mottling. |
| `_top` | An absolute-black granite slab 50 mm thick, swept with an eased nose (12 mm top radius, 6 mm bottom radius). It overhangs the tile face by 250 mm and is 640 mm deep. The material has fine grain, rare mica glints, wipe smudges, faint glass rings, slight polish waviness, and a sawn (matte) underside. |
| `_apron` + `_led_channel` + `_led_wash` | A black band 90 mm tall under the top, 50 mm proud of the tile. A 2400 K strip in an aluminium channel on its underside washes the tile, which gives the bright top rows of 4991 and 4989. |
| `_hardware` | A power module between every 2nd pair of stools: two generic 3-slot receptacles, USB-A (with its tongue) and USB-C, and screws. A black J bag hook sits between every pair of stools. |
| `_trims`, `_carcass`, `_led_toe` | A recessed toe kick (100 mm tall, 75 mm deep), a black trim angle under the tile, a faint warm floor glow, a vertical corner trim at the square end, and the die carcass. |
| `_foot_rail` | A 51 mm rail at a height of 200 mm, 190 mm out from the die. Its satin black powder coat over brass is worn through on top where shoes rest. It has elbows back to the die at square ends, domed caps at curved ends, and die-mounted escutcheons and arms every 1.25 m. |
| `_underbar` | Bartender side, straight run only: black cabinets with door reveals, a stainless ledge at 0.88 m, a kick and a speed rail. It is simple and mostly hidden; M9 owns the back bar. |

## Parameters (`BC.DEFAULTS`)
- Size: `length` 9.6. Kitchen end: `end_a` "curve", with `radius_a` 0.70, `angle_a` 90 and `tail_a` 0.30. Window end: `end_b` "square" (it also takes "curve" or "none").
- Heights and depths: `height` 1.07, `top_thick`, `overhang`, `top_depth`, `nose_r_top/bot`, `apron_h`, `toe_h`, `toe_depth`, `die_depth`.
- Tile: `hex_r`, `relief` (apex height ÷ hex_r, 0.5), `gap`, `tile_jitter`.
- `palette`: "tri" (the default: white, grey and charcoal faces, the classic tumbling-blocks look that matches 4992) or "white" (one glaze, with the cube read coming only from light; that is weaker under this room's light, see below). Also `glaze_color` and `grout_color`.
- Lights: `led_kelvin` 2400, `led_wash_w_per_m` 22 (the emission strength of the wash strip), `toe_led` and `toe_led_strength`.
- Rail: `foot_rail`, `rail_h`, `rail_out`, `rail_r`, `rail_bracket_pitch`.
- Seating and fittings: `stool_pitch` 0.62, `stool_margin`, `outlets_every`, `hooks`, `underbar`, `underbar_depth`, `bevel`.

## Decisions and open questions
- Glaze: I tried a single white glaze first. It is physically plausible, but under the room light it reads as faint hexagons. The photos clearly show three tones, so "tri" is the default. If M25's calibrated lighting makes the white version read right, switch with `palette="white"`.
- Length: 9.6 m straight plus the curve fits about 15 stools at 0.62 m. M0's plan should set `length` and the end types. I took end A as the curve because 4991 shows the curved end at the kitchen doors. The window end is not visible in any photo.
- Not mine: the penny-tile strip (M5), the stools (M10) and the back bar (M9). The previews use crude proxies for these.

## Previews (`previews/`)
- `m7_compare_sheet.jpg`: each photo crop next to its render (4992, 4991 ×2, 4989), with each pair also saved as `compare_*.jpg`.
- Renders: `r_hero.png` (along the die), `r_end.png` (the curved return), `r_top.png` (under the nose: outlet and hooks), `r_macro.png` (the tiles at 50 mm, f/4) and `r_context.png`.
- To re-render, run `tools/render_m7.py <view> <out.png> [res] [spp] [param=value ...]`. Views: hero, context, end, macro, top, endb.

## Render cost
These are times on 4 CPU cores in Cycles, at 1000 × 750 px and 64 spp with denoise:
- Most views take 65–115 s.
- The macro view, with depth of field, takes 136 s.
- Building the scene takes 1.2 s.
