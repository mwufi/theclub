# Q4 moss-sim: preserved moss panels as real geometry

The lattice moss is now modelled branch by branch instead of being a bumped box. Each reindeer-lichen clump is
grown like the real thing (Cladonia podetia that fork every few millimetres and thin out toward frizzy tips, packed
into a cauliflower cushion). The clumps are then scattered by the thousand with geometry-nodes instancing.

## Files
- `moss.py`: new module, drop into `lib/`. Pure bpy, with no edits to existing modules.
- `tools/build_scene_q4.py`: `scene/build_scene.py` with the three changes below (diff it, they are small).
- `tools/moss_test.py`, `tools/proto_view.py`: standalone panel and prototype look-dev scenes.
- `tools/q4_compare.py`: makes the comparison sheet.
- `previews/q4_compare.jpg`: photo, then before, then after, for the IMG_4967 framing, a 0.26 m macro and IMG_4965.
- `previews/render_*_{before,after}.png`: the full 1024 px renders. `previews/prototypes.png` shows clump species.

## API
```python
import moss
moss.build_moss_panel(polygon, depth=0.045, density=1.0, seed=0, normal=None, name="moss_panel",
                      collection=None, backing=True, fibres_per_m2=25.0, layers=2, proto_seed=0)
#   polygon = world points of the mounting board; moss tops land ~`depth` out along `normal`.
moss.upgrade_lattice_moss(objs=None, density=1.0, hide_old=True, seed=0, depth=None)
#   finds every "<lattice>.moss" box infill from architecture.lattice_wall, builds a real panel per triangle
#   (moss top where the old front face was, so the recess behind the frame is unchanged), hides the old mesh.
```

## How it works
- **Prototype library**: `build_prototypes()` grows 4 variants each of 3 species, plus 4 stray fibres.
  - `reindeer_fine` (the bulk): 1.1 to 1.6 cm radius, 7 fork levels, 2- or 3-way forks, second-order frizz at the surface.
  - `reindeer_coarse`: bigger, more open clumps with thicker stems. These give the lumps you see from a few metres.
  - `sheet_mat`: a low, darker feathery under-layer that hides the board between the cushions.
  - The fibres are the pale wisps visible in IMG_4967.

  Tubes are built in numpy as 5-sided rings with a per-vertex `tip` attribute. Each cushion also has a small dark
  lumpy core, the dense inner tangle, so it reads as a solid ball and not as see-through brush. The library is
  about 820k faces in total, takes 2.6 s to build, and is shared by every panel.
- **Scatter**: done in Python and numpy so it is deterministic, then instanced by a 6-node geometry-nodes tree
  (Instance on Points with Pick Instance from the prototype collection).
  - The sheet layer and the two cushion tiers use Poisson-disk placement.
  - A smooth lumpy bed field gives height variation, and clumps against the frame are squashed slightly.
  - Large "dye batch" patches carry per-instance colour, through the `moss_var` instancer attribute.
  - Density 1.0 gives about 2,800 instances per m² (0.5 gives about 1,450, 2.0 about 5,500).
- **Shading** (`moss_clump`): Principled (sheen for the fuzzy rim) mixed at 22% with a Translucent lobe tinted by
  the dye, so the thin lichen stems glow when backlit.
  - Colour comes from a dye-batch ramp, lightened toward the tips and darkened toward the base (from the `tip`
    attribute). The sheet moss is darker and the fibres are pale sage.
  - Colour is calibrated in the room render against IMG_4967 using the moss-to-wall brightness ratio. The render
    gives 0.14, 0.21, 0.09 (R, G, B) and the photo gives 0.14, 0.21, 0.11.

## Changes in build_scene (tools/build_scene_q4.py)
1. `--moss <density>` (default 1.0, 0 = old box). After the room is built:
   `MOSS.upgrade_lattice_moss(density=args.moss)`.
2. New camera `4967m`: picks the moss triangle nearest eye height and frames it the way IMG_4967 does (looking up
   from about 0.8 m). The existing `cam_4967` points at stone and only catches the corner of a moss cell.
3. New camera `4967macro`: 0.26 m from the moss, for checking detail.

## Cost (4-core CPU, Cycles, 1024 px, 48 spp, photo-look off)
- In the room: 3 moss triangles, about 960 instances, built in about 2 s.
- Render time was essentially unchanged:

  | View | Before | After |
  |---|---|---|
  | 4967m | 287 s | 287 s |
  | 4967macro | 135 s | 149 s |

  Instancing keeps memory low, and the geometry is opaque apart from the cheap translucent lobe, so there is no
  random-walk subsurface cost.
- Recommended final settings: density 1.0 (use 1.5 for hero close-ups), 64+ spp with OIDN. No extra light bounces
  are needed.

## Known limits / next steps
- At 0.26 m you can sometimes glimpse the dark core of a tilted cushion. Shrinking it further (in `_core_mesh`,
  0.45 R) trades this for a slightly more see-through pile.
- The room has only 3 moss cells (`lattice_moss` in ROOM_MEASURED). IMG_4965 suggests a few more. That is a
  layout choice and was left alone here.
- The top of the moss panel is shadowed by the upper lattice member under the soffit grazer, which is darker than
  in the photo. Q2's lighting work (the real wall-wash source) should even this out.
