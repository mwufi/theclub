# SFO Club Blender — parallel work pieces


> **CORRECTION (photo numbers):** SPEC.md and the briefs below mislabel some photos. Correct mapping:
> 4963 glass door/lounge · 4964 whole room · 4965 lattice + desks · 4966 stone tile close-up · 4967 moss triangle ·
> 4968 ceiling cove corner · 4969 desk wall with 3 prints · 4970 desk close-up with "Stay Connected" sign + outlets ·
> 4971 single tree-ring print · 4972 floating shelves corner · 4973 credenza · 4974 curved slat wall + black bench.

Shared setup for EVERY piece:
- Read /mnt/project-files/sfo_club/SPEC.md and the README_*.md files in /mnt/project-files/sfo_club/lib/.
- References: /mnt/project-files/sfo_club/ref/ (IMG_4963..4974.jpeg photos, video_*.jpg stills).
- Blender: no binary and download.blender.org is blocked. Do: `python3 -m venv /opt/bvenv && /opt/bvenv/bin/pip install bpy==5.3.1`
  then run scripts with `/opt/bvenv/bin/python script.py` (Blender 5.3 API, Cycles CPU only; no PIL in that venv — use system python3 for PIL).
- Copy lib/ to local disk (e.g. /home/claude/lib) and work there; /mnt/project-files is a slow network mount.
- Do NOT write into /mnt/project-files/sfo_club/lib/. Put your result ONLY in /mnt/project-files/sfo_club/contrib/<piece-id>/ :
  the changed/new .py file(s), a preview PNG comparing before/after against the reference photo, and NOTES.md (what changed, API changes, params).
- Keep the existing public API (materials.get(name), assets.build(name, ...), architecture/lighting function signatures); add params, don't rename.
- Materials map in object space (no UVs needed); objects must keep applied scale.

## P1 stone-tile — stone_tile_sculpted v2  (lib/materials.py, node group SFO_StoneTile)
Main wall finish, most visible surface. Compare previews/stone_tile_compare.png with IMG_4966 / IMG_4974 / IMG_4967.
Fix: real tiles are ~11.5 x 4.8 cm landscape strips in stacked columns; carved arcs/scoops are larger and smoother and span
whole tiles; facets should read as crisp planes; stone is slightly greyer and mottled (limestone pores, fossil specks).
Optional: a geometry-displacement variant for close-ups. Output: contrib/p1-stone-tile/.

## P2 woods — wood figure v2  (wood_lattice_teak, wood_desk_walnut, wood_cabinet_oak, wood_slat_oak, lvp_floor_oak; SFO_WoodGrain)
Grain is too regular. Add cathedral/flat-sawn figure, colour variation per board/slat, LVP plank-to-plank contrast and
dark distressed streaks (IMG_4964, IMG_4972), slat colour variation (video stills). Output: contrib/p2-woods/.

## P3 quartz-moss-leaf  (quartz_white, moss_preserved, plant_leaf)
Quartz: long straight soft grey veins (IMG_4973). Moss: less cell-regular clumps, add displacement output (IMG_4967).
Leaf: vein texture, colour variation, translucency (IMG_4971). Output: contrib/p3-quartz-moss-leaf/.

## P4 chair — office_chair_sling v2  (lib/assets.py → build only this asset; deliver chair.py with build_office_chair_sling(**params))
Hero asset, 6 visible. Aluminum-group-style management chair: true I-beam side rails, stitched/padded sling with seams
(horizontal welt lines), proper arm geometry, tilt/recline params. Refs IMG_4964, IMG_4965, IMG_4969. Output: contrib/p4-chair/.

## P5 plants-decor — potted_fern, vase_ceramic, stacked_stones_decor, book_stack, small_framed_art v2
More/denser fronds with per-instance seed variation, realistic leaflets; decor matching IMG_4971 / video_0.5.jpg.
Deliver decor.py with the same build function names. Output: contrib/p5-plants-decor/.

## P6 lounge-backdrop — what's seen through the glass  (new asset)
IMG_4963 + video_6.5.jpg: big lounge beyond the storefront — perforated starry ceiling, cove ring, chandeliers,
green armchairs, people silhouettes, hex tile floor at the door. Build a lightweight backdrop (2.5D cards/simple geometry
+ procedural materials, NO photo of the real people) placed at y < 0, plus frosted-glass soft gradient band for
storefront (gradient frost, not hard edge). Output: contrib/p6-lounge-backdrop/ (backdrop.py with build_lounge_backdrop(collection, width, depth)).

## P7 room-measure — verify the floor plan from the video + photos
Open question: IMG_4964 perspective suggests the desk wall is farther/longer than the 6.4 x 4.8 m SPEC plan, or the
curved slat wall sweeps further toward the front-left (storefront only ~3.2 m wide). Use the video
(the .mov is /mnt/project-files/uploads/hearth/45646d00-8cc3-4aaa-9fdd-da60ce0f0df2 — extract frames with ffmpeg) and known sizes (desk 0.74 h, outlet plates, 2x2 ft ceiling tiles, door 2.3 m,
chair heights) to estimate the real plan. Deliver contrib/p7-room-measure/PLAN.md with a dimensioned plan (coordinates in
the SPEC frame) + a top-view sketch PNG, and confidence per number. Pure analysis; no library edits.

## P8 lighting-presets — reusable lighting presets  (lib/lighting.py)
Add presets usable in other scenes: `preset_lounge_night_warm` (current look), `preset_daylight_overcast` (cool window/sky
fill), `preset_photo_match_iphone` (exposure/tone/WB tuned to phone photos, mild vignette & bloom via compositor), and an IES-like
downlight profile via spot + light texture. Test on the room shell (lib/blend/sfo_architecture.blend).
Output: contrib/p8-lighting-presets/.
