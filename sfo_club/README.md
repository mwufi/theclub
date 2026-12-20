# SFO Club work room — Blender library + scene

A reusable, procedural Blender 5.3 library (materials, furniture/props, architecture, lighting), tested by recreating
the work room in the Club at SFO from 12 phone photos and a short video.

## Layout
```
lib/                      the reusable library (pure Python + asset-marked .blend files)
  materials.py            24 procedural PBR materials, object-space mapped (no UVs needed). get(name), build_all()
  assets.py               24 furniture/prop/fixture builders. build(name, location=, rotation_z=, **params)
  chair.py                office_chair_sling v2 (I-beam rails, padded welted sling, tilt/recline)   -> chair.install()
  decor.py                ferns, vases, stones, books, carved bay-map art v2                       -> decor.install()
  architecture.py         parametric walls, tile walls, triangle lattice + moss, slat walls (straight/curved),
                          benches, storefront glazing, soffit + LED cove, acoustic ceiling, floor zones;
                          build_room_measured() = this room
  lighting.py             LED cove, downlights (incl. procedural IES profiles), wall grazers, presets
                          (lounge_night_warm, daylight_overcast, photo_match_iphone), auto-exposure
  backdrop.py             the big lounge seen through the glass + gradient frosted glass
  blend/                  sfo_materials.blend, sfo_assets.blend, sfo_architecture.blend (Asset Browser ready),
                          blender_assets.cats.txt, .ies files
  cams/                   camera rotations solved from the photos (vanishing points)
  README_*.md             per-module docs
scene/
  build_scene.py          assembles the room from the library and renders photo-matched cameras
  sfo_workroom.blend      the assembled scene (cameras cam_49xx match the photos)
  compare.py              photo | render comparison sheets
renders/final/            render_<photo>.png at 1024 px; compare_*.jpg sheets
ref/                      the reference photos + video stills
contrib/ (shared folder)  the 8 parallel work pieces as delivered (notes + previews)
```

## Use it in another scene
```python
import sys; sys.path.insert(0, "/path/to/lib")
import bpy, materials as M, assets as A, chair, decor, architecture as ARCH, lighting as L
chair.install(); decor.install()
wall = ARCH.tiled_wall((4, 3), (0, 3), 2.7)                  # sculpted stone wall, room on the left
A.build("desk_workstation", location=(1, 2.69, 0))
A.build("office_chair_sling", location=(1, 2.2, 0), rotation_z=3.14)
L.wall_grazer((4, 3), (0, 3), 2.65)                          # makes the carved stone read
L.preset_lounge_night_warm(None)                             # rig from scene bounds
```
Or open `lib/blend/*.blend` as an Asset Library in Blender (Preferences > File Paths > Asset Libraries).

## Render
`/opt/bvenv/bin/python scene/build_scene.py --render all --res 1024 --samples 40 --photo-look 0`
(bpy 5.3.1 from PyPI; Cycles CPU). Key look settings: exposure 1.4, white balance 3200 K / tint -12,
wall grazers 1500 lm/m, true displacement on stone walls (`--disp 0` for bump only).

## Measured room (from the photos/video, see contrib/p7-room-measure/PLAN.md)
6.2 m desk wall x 6.64 m deep; slat partition at ~28 deg with a curved bench; 2 m storefront + 45 deg glass return;
soffit 2.98 m, acoustic ceiling 3.14 m; 3 desks 1.55 x 0.66; credenza + shelves on the slat end wall.
