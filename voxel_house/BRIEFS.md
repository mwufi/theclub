# Voxel house interior — parallel thread briefs
Every thread: read /mnt/project-files/voxel_house/SPEC.md first. Output only to /mnt/project-files/voxel_house/contrib/<id>/.
Each NOTES.md must end with "## Library gaps".

## V1 block-kit — voxel builder engine  (contrib/v1-block-kit/blocks.py)
Turn a layout (SPEC layout format) into clean Blender geometry. `build_layout(path_or_dict, collection=None, seed=0)`
and `build_block(type, at)`. Face culling between solid blocks, greedy merging per material where it doesn't break
per-block variation, small edge bevels (3–6 mm, real geometry or bevel shader), per-block colour/roughness jitter via an
object/attribute value the materials can read, and the sub-blocks (slab, stair, post, pane, fence) with correct facing.
Glass/leaves/lantern treated as non-culling. Material lookup via a `BLOCK_MATERIALS` dict that V2 fills (start with
library stand-ins). Preview: a 6x6x4 test vignette with every block and sub-block type. Report polycount and build time.

## V2 block-materials — block-scale materials from the library  (contrib/v2-block-materials/block_materials.py)
For every SPEC block id, a physically based material at 1 m block scale, built from library materials/node groups where
possible: planks from the SFO wood group (4–6 boards per block face, seams, board-to-board colour, end grain on log
ends), stone_rough / stone_smooth / stone_carved from the stone group, quartz, wool from carpet, glass, moss, leaves.
Items the library lacks (likely brick + mortar, clay tile, packed earth, wrought/blackened iron, wool knit) — build them
and list them as gaps. Must hold up at 0.5 m and 8 m. Deliver `get(block_id)` + `BLOCK_MATERIALS` + a swatch sheet
(each block as a bevelled cube, one lighting rig).

## V3 house-design — original layout + cameras  (contrib/v3-house-design/layout/house.json)
Design an original, cosy two-storey block house interior roughly 14 x 10 x 10 blocks: great room with a stone hearth,
kitchen corner, reading nook with built-in shelves, stair to a loft bedroom, big window wall (so daylight matters),
timber posts/beams. Fill props[] with library assets (ferns, vases, stones, books, framed art via inkprint, chairs, lamps)
and V4 voxel furniture names; lights[] with lanterns/hearth; 5–6 cameras (wide great room, hearth close-up, kitchen,
nook, loft looking down, a 0.5 m detail shot). Deliver house.json, a per-layer top-view sheet PNG, and a quick
clay/grey-box render of each camera (plain blocks are fine).

## V4 voxel-furniture — block-built furniture + decor dressing  (contrib/v4-furniture/furniture.py)
Original block-style furniture built at sub-block scale but with real-world detail: table (slab top on posts), bench,
chairs from stairs-shaped parts, bed with real cloth (sheet/quilt with folds; cloth sim or sculpted), bookshelf block
filled with library book_stack variants, storage chest with iron straps, a workbench, rug (from carpet material),
potted plants via decor.py ferns in block planters. `build(name, location, rotation_z, **params)` like assets.py.
Reuse library assets wherever they fit and record where they didn't (scale, style, API). Preview sheet of every piece.

## V5 voxel-lighting — physically lit block interior  (contrib/v5-lighting/voxel_lighting.py)
Using lighting.py presets as the base: (a) daytime: sun + sky through the window wall with real dust-free glass,
correct exposure for the bright/dark range; (b) evening: hearth fire (emissive embers + flicker-free fire volume or
emissive cards, warm 1900 K), lanterns (glass + candle/LED source), a few warm practicals; (c) a "golden hour" preset.
Render-config recommendations (light tree, guiding, clamp, denoise, AgX). Test on a simple block room with a window wall
before V3's layout exists. Deliver presets `preset_voxel_day/evening/golden(scene, layout)`.

## V6 exterior — the view through the windows  (contrib/v6-exterior/exterior.py)
What the window wall sees: block terrain (grass/earth/stone blocks stepping away), a few block trees with real leaf
material, distant hills, sky. Lightweight (cards/instancing beyond ~30 m), same 1 m grid near the house. Plug into
V5's sun/sky. Deliver `build_exterior(layout, radius=60, seed=0)` and a preview through a window.
