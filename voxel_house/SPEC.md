# Voxel house interior — shared spec (read first)

Goal (Zen): remix the SFO Club library into a **physically realistic block-built house interior** (good lighting,
decorations, materials) to test whether the library generalises. The house is our own original design: built from
cubes, but every block is a real physical material (oak planks, limestone, brick, wool, glass...) rendered in Cycles.
Do NOT use Minecraft textures, characters, logos, block names as branding, or copy its exact items/blocks; the
"blocky" feel comes only from the 1 m grid.

The second goal is a **gap report**: every time the library is missing something or is awkward to use outside the
SFO room, write it down in your NOTES.md under "## Library gaps" (what was missing, what you did instead, what the
library API should offer). This is as important as the render.

## Grid and units
- 1 block = 1.0 m cube, axis-aligned. Block (i, j, k) occupies x in [i, i+1], y in [j, j+1], z in [k, k+1]. Z up, meters.
- Floor of the ground storey is the top of layer k=0 (z = 1.0). Interior storey height 4 blocks (floor 1.0 → ceiling 5.0).
- Doors 1 x 2 blocks, windows typically 1 x 1 or 2 x 2 openings with sub-block frames.
- Real-world detail lives *inside* a block: 3–6 mm bevels on block edges, plank seams, mortar joints, slight per-block
  colour/tilt jitter (≤0.3°), so it reads as a real built object, not a game cube.
- Sub-blocks allowed: slab (half height), stair (L profile), post (0.25 m square), pane (0.0625 m thick), fence.

## Layout format (owned by V3, consumed by V1/V6)
`layout/house.json`:
```
{"size": [X, Y, Z], "palette": {".": "air", "P": "oak_planks", ...},
 "layers": [ ["row y=0 as string of X chars", ...  Y rows], ...  Z layers (k=0 first) ],
 "subblocks": [{"type": "stair", "at": [i,j,k], "facing": "+x", "block": "oak_planks"}, ...],
 "props":  [{"asset": "potted_fern", "at": [x,y,z], "rot_z": 0.0, "params": {}}, ...],
 "lights": [{"kind": "lantern", "at": [x,y,z]}, ...],
 "cameras":[{"name": "cam_living", "loc": [x,y,z], "look_at": [x,y,z], "lens_mm": 24}]}
```
Block type ids (snake_case, generic names): air, oak_planks, dark_planks, oak_log, stone_rough (rubble/cobble-like
limestone), stone_smooth (dressed limestone), stone_carved (the SFO sculpted tile), brick, clay_tile, quartz, wool_white,
wool_grey, glass, moss_block, leaves, packed_earth, iron (blackened metal), lantern, hearth. V2 may add ids; keep the list in
V2's NOTES.md.

## Shared setup for every thread
- Library: /mnt/project-files/sfo_club/lib/ (read /mnt/project-files/sfo_club/README.md and lib/README_*.md).
  Quality upgrades may land in /mnt/project-files/sfo_club/contrib-q/<piece>/ — use them if present, fall back to lib/.
- Blender: `python3 -m venv /opt/bvenv && /opt/bvenv/bin/pip install bpy==5.3.1`; run `/opt/bvenv/bin/python x.py`.
  Cycles CPU only (4 cores); use light tree, path guiding, adaptive sampling, OIDN denoise. Headless: set
  `scene.render.compositor_device = "CPU"` if a compositor tree exists. No PIL in the venv (use system python3).
  Blender 5.3 view white balance: higher temperature = warmer image.
- Copy lib/ to local disk (/home/claude/lib) and work there; /mnt/project-files is a slow network mount.
- **Never write into /mnt/project-files/sfo_club/**. Write ONLY to /mnt/project-files/voxel_house/contrib/<thread-id>/:
  your .py modules, previews/ (PNG/JPG), NOTES.md (what it does, how to call it, cost, and "## Library gaps").
- Import the library, don't fork it: `sys.path.insert(0, LIB); import materials as M, assets as A, decor, lighting as L, inkprint`.
  If you must change a library function, put a replacement in your own module and record it as a gap.
- Preview renders: 960 px, ≤64 spp + denoise is enough; say what final settings you recommend.
- Don't block on other threads: if a dependency isn't in contrib/ yet, use a simple stand-in and swap later.
