# M26 window-airside: the window wall, its glass guard and the airside view

References: IMG_4987, IMG_4992 (the window wall behind the bar-zone club chairs), IMG_4978 (the glass rail at the
fireplace overlook, with the window seen beyond the stair void), public photo corgan/TheClubSFO_013 (glass stair rail).
Module: `main_window_airside.py`. It uses `materials` (drywall_white), `lighting` (kelvin, window_fill) and
`backdrop` (concourse mannequins) from `/mnt/project-files/sfo_club/lib` when they are on `sys.path`. Nothing in lib/
is edited, and it still builds without them (with no people).

## What the photos say, and how I read them
- **The lounge glazing is frameless and butt-glazed.** Floor-to-head low-iron panes about 1.5 m wide meet at thin
  dark silicone joints (the fine vertical lines in 4987 and 4992). I found no lounge-side mullions or fins, so fins are
  off by default (`fins_every`). The "mullions" in the brief are the far concourse wall's heavy grid, which is built
  in the view.
- **The sill line is a lit glass guard.** A warm, glowing horizontal line crosses every pane at about 1.07 m, at the
  same height in front of the columns too. I read it as a frameless laminated glass guard in a floor shoe just inside
  the window, edge-lit from the shoe, so its polished top edge glows. The same guard without the glow is the rail over
  the stair void in 4978.
- **Through the glass is the concourse below.** The lounge is a mezzanine. You see a white panel ceiling sloping up
  away from you, with long linear light slots (the diagonal streaks in 4992); square white columns along the far side;
  and a far curtain wall with strong horizontal transoms. Through that you see a grey pier roof, jet bridges, parked
  aircraft and a pale overcast sky. The phone clips most of this to near white.

## What it builds
| part | geometry | material |
|---|---|---|
| panes | 21.5 mm laminated slabs (10 + 1.52 PVB + 10), equal widths near `panel_w` = 1.52 m; they run 30 mm into the head and the shoe | `m26_glass_lowiron`: IOR 1.52, roughness 0, faint aqua volume absorption that only shows edge-on at the joints |
| butt joints | 10 mm structural silicone, full height | `m26_silicone_black` |
| head | black anodised U channel, 22 mm of it visible under a white drywall bulkhead (0.30 m room side, 0.12 m airside), with a 15 mm black shadow gap on the room side | `m26_alu_black_anod`, library `drywall_white`, `m26_reveal_black` |
| shoe / sill line | 60 mm black anodised floor shoe, both faces, with the gasket line | anodised + silicone |
| glass guard | 17.5 mm laminated panels in a 100 mm shoe, 8 mm gaps, 1.07 m tall, 0.30 m inside the glass. Its top 4 mm is a 2700 K emissive edge (`guard_glow`) | glass, shoe black (window) or satin stainless (stair rail) |
| jambs | white returns at both ends | drywall |
| concourse | 4.6 m drop. Slab nose, mezzanine face, terrazzo floor with brass strips on a 3 m grid. Panel ceiling sloping 3.55 → 6.8 m, with 4000 K diagonal light slots every 6 m and round downlights. Flared white columns on a 9.15 m pitch. Beam seating. About 10 library mannequins (some with bags) | `m26_terrazzo`, `m26_concourse_ceiling`, ... |
| far curtain wall | 21 m away. Mullions every 1.55 m and transoms at 0.05 / 2.45 / 4.6 / 6.8 m above the concourse floor, with float glass | `m26_alu_silver`, `m26_glass_float` |
| apron | concrete 5 m below the concourse, with 7.5 m slabs, dark joints, patches, and yellow lead-in lines and stop bars | `m26_apron` |
| aircraft | `airliner()`: a generic, original twin-jet, ~2,150 faces, 37.6 m long. It has an ogive nose, an upswept tail cone, swept wings with dihedral and winglets, nacelles on pylons, a fin, a tailplane, and gear. The livery is plain white with a grey belly, painted-on window and windscreen bands, and a plain dark tail. No logos or airline. There are 3 nose-in at our gates and 4 at the opposite pier | `m26_airliner_paint` |
| jet bridges | `jet_bridge()`: a stub from the wall, a rotunda on a column, two telescoping tunnels with window strips, a cab with a dark canopy, and a lift leg with a wheel bogie | `m26_jetbridge_skin`: corrugated bands |
| pier + far field | a 520 m pier 175 m away with a glazing band and a pitched standing-seam roof, 4 apron light masts, 18 ground vehicles (tugs, carts, belt loaders), and a ring of hazy hills 3.8 km away (camera-only emitter) | `m26_roof_seam`, `m26_hills_haze` |
| sky | `overcast_sky(strength=4)`: a ground → bright warm horizon → cooler zenith gradient, about 8.5 klux horizontal | world `M26_Overcast` |

**The glass is physically plausible and reflects the room.** Camera and glossy rays see the real dielectric. Both
faces reflect (Fresnel, ~4% each), so the warm coffers and chairs show in the panes, as in 4992. Shadow and diffuse
rays see a thin, tinted transparent sheet (`_pane_switch`). A flat pane barely displaces a ray, so this is fair, and it
lets the real sky and the concourse light the room with caustics off. Without it, Cycles blocks all light behind
refractive glass (the Q10 / voxel gotcha). `daylight_fill()` adds optional hidden area lights per pane; it is off by
default because the physical path is already open.

## Call
```python
import sys, math; sys.path[:0] = ["/mnt/project-files/sfo_club/lib", "/mnt/project-files/sfo_club_main/contrib/m26-window-airside"]
import main_window_airside as W
out = W.place_in_room()          # {'window', 'view', 'fireplace_rail'} roots + overcast sky world
# piece by piece (local frame: glass at y = 0, room +y, airside -y, runs 0..length):
wall = W.window_wall(location=(-21, 22, 0), rotation_z=-math.pi / 2, length=16.0, head_z=2.75, guard_glow=6.0)
view = W.airside_view(location=(-21, 22, 0), rotation_z=-math.pi / 2, length=16.0, drop=4.6, gates=3)
rail = W.glass_guard(path=[(0, 0), (5.8, 0)], location=(12.0, -0.8, 0), rotation_z=math.pi / 2, height=1.10)
ac = W.airliner(location=(0, 0, 0), rotation_z=0.0, tail_rgb=(0.55, 0.12, 0.10))
W.overcast_sky(strength=4.0)
```
- Every builder takes `(location, rotation_z, collection, seed, **params)` and returns the root Empty. Its parts are
  children with identity local transforms. The defaults are `WALL_DEFAULTS`, `GUARD_DEFAULTS` and `VIEW_DEFAULTS`.
- `glass_guard(path=...)` takes any polyline. Curves become straight chord panels, as they are built in reality.
  `z0` lifts it onto a ledge.
- `place_in_room()` uses M0's window line: x = -21, y 6..22, head 2.75. The fireplace rail goes at x = 12 along
  the stair void, y -0.8..5. Both are low confidence, so M28 should pass the final numbers.

Build cost: wall 366 faces, guard 42 faces, view ~22k faces (incl. 7 aircraft + people); all in ~0.2 s.
Render cost (4 CPU cores, Cycles, light tree + guiding, OIDN, 1024x768 at 48 spp): IMG_4992 match 5.3 min (it also
has M2's coffers and the M4/M12 context), guard hero 5.3 min, airside 4.7 min, IMG_4987 4.0 min, head hero 1.2 min,
rail 0.7 min.
Tools: `tools/render_m26.py <view> <out.png> [resx] [spp]`. The views are 4992, 4987 (M0 cameras),
hero_guard, hero_head, airside and rail.

## For M28 / open points
- **The far wall is the biggest visible gap.** In the photo it reads as a horizontal ribbon window, sill at about our
  eye level, with plain white wall below and a dark pier roof showing through. The model has a full-height mullion
  grid, and the aircraft show through it more than in the photo. A next pass should raise the sill
  (`far_transoms[0]`) and add a solid spandrel.
- **The room stand-ins are placeholders.** The previews are blue-white because the context room is bare (no back
  bar, people or rugs), so daylight dominates. The warm/cool balance should be judged in M28 with the real room.
- **The rail preview is weak.** Its context box is crude; use it for the rail's form only.
- **The window's north end may be off.** In IMG_4992 (M0 camera) the glass runs to ~67% of the frame width, but at
  M0's y = 22 it stops at ~53%. Either the window runs about 1 m further north than the back-bar wall, or that
  camera sits further south. The tile column lines up exactly.
- **Concourse depth is a guess.** The concourse drop (4.6 m) and width (21 m) come from sight lines in 4987/4992 plus
  the public text ("views of the walkway below, planes in the distance"). No drawing confirms them.
- **The sky and concourse are much brighter than the room, as in reality.** Use the library looks (AgX, WB ~3450 K,
  exposure ~1.6) to get the photo's blown-out window. For a readable view, drop exposure by ~2 EV (the `airside`
  view).
- **The warm line may be something else.** If someone gets a close photo of it, `guard_glow=0` plus `guard=False`
  turns it off: it could also be a lit sill reflection.
