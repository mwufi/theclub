# Q9 glass-lounge: storefront glazing as real glass, plus a much richer lounge beyond it

New module `lounge_v2.py` (drop into `lib/` next to `backdrop.py`). It imports `materials`, `architecture`, `backdrop` and `lighting`, and edits no existing file. Scene integration is `build_scene_q9.py`, which is `scene/build_scene.py` with four small changes, all behind `--q9 1` (the default). `--q9 0` renders the P6 baseline.

## How to use it
```python
import lounge_v2 as LV
for nm in ("arch.storefront", "arch.storefront_return"):
    LV.upgrade_storefront(bpy.data.objects[nm], frosted_h=R["frosted_h"])   # replaces BD.apply_storefront_frost
LV.build_lounge_v2(None, center_x=1.0)                                         # replaces BD.build_lounge_backdrop
```
Recommended render settings (set in build_scene_q9.py): light tree on, path guiding on (`guiding_training_samples=128`), `blur_glossy=0.5`, `transmission_bounces=12`, `max_bounces=16`, `transparent_max_bounces=16`, `sample_clamp_indirect=10`.

## What it builds
**Glazing** (`storefront_glass_material`, `upgrade_storefront`)
- Each pane is rebuilt as one closed 12 mm solid in world space. The storefront meshes carry a mirroring matrix, and in-place volume glass came out opaque brown. The old frosted/clear split at 1.10 m is welded, so the frost no longer has a hard line.
- The glass is soda-lime: IOR 1.52 with iron-green volume absorption of 6.0 / 2.5 / 4.3 per metre (R/G/B). Through the 12 mm face it reads almost clear. Seen edge-on (about 1 m of glass) it reads deep green, as real float glass does.
- The acid-etched film is applied only to the face looking into the room (face attribute `q9_film`). The etch fades on a world-z smoothstep from 0.85 m to 1.40 m. It has micro-pitting (roughness noise plus a tiny bump) and a milky diffuse-transmission layer.
- Faint hand smudges are added between 0.9 and 1.5 m on the clear part (`smudge`, default 0.035; set 0 to turn them off).
- Every value is a `param:` node.

**Door hardware** (`door_hardware`): this is called automatically on the door leaf.
- 19 mm swept lever handles on 52 mm roses, on both faces. The old box lever is removed.
- A lock cylinder with escutcheon, and a thumb turn on the room side.
- Top and bottom offset-pivot plates, an overhead closer body and arm, and a small white safety label near the floor, as in IMG_4963.

**Starry ceiling with real holes** (`perforated_ceiling`)
- 1.2 m panels of 1.5 mm perforated metal with 4 mm reveals, carrying about 15,000 real round holes (16 to 60 mm) in drifting clusters.
- Each panel is built as a constrained Delaunay triangulation of the square minus its holes, with real bore walls. This takes about 2.5 s; a Manifold boolean was too slow at this hole count.
- A warm LED plenum (4300 K) sits 18 cm above. The lounge receives that light only through the holes, and the low-roughness floor reflects the dot pattern.
- Dark backer strips over the reveals stop light leaking between panels.

**Crystal chandeliers** (`chandelier_v2`)
- Five chrome rings carry about 400 strands of faceted octagon beads, each strand ending in a teardrop pendalogue. The crystal is lead crystal: IOR 1.62 with real dispersion (Abbe number 30).
- Eight candle bulbs each have a 25 W point light, flagged as a caustics light. The crystal is a caustics caster (Cycles MNEE), so receivers flagged with `is_caustics_receiver` get refracted caustics.

**Upholstered chairs** (`lounge_chair_v2`)
- A padded tub shell built as a subdivision cage. The top is rolled and the back sits higher than the arms.
- Welt piping runs along the top and around the cushion front. The seat cushion is loose.
- The fabric is a boucle-like weave with sheen (procedural voronoi loops and heathering). The base is a black 4-star swivel.

**People** (`figure`)
- Tasteful low-detail figures with no face and no likeness. Each is a skin-modifier skeleton, subdivided.
- Poses are stand, phone, walk and sit; about 8 % of standing figures are child height.
- Clothing is assigned per bone: top, pants with a belt line, and shoes. Skin has subsurface. Hair is a trimmed cap, short or long; about 8 % are bald.
- Bags are optional: a soft backpack, or `suitcase()` (a rounded hard-shell spinner with telescoping handle and wheels).
- 58 people by default, 55 % of them seated in the chairs. About a third of the seated people have a suitcase beside them.

**Planters** (`planter_v2`)
- Troughs planted with about 650 curved leaf strips per metre. The leaves carry `leaf_uv`, so `plant_leaf` draws the midrib and lateral veins and varies the tone per leaf.

`build_lounge_v2` builds the P6 lounge first, then swaps in all of the parts above. It keeps P6's layout, bar, walls, floor, hex threshold and fill lights. It takes the same keyword arguments as `build_lounge_backdrop`, plus `people`, `seated_frac`, `chair_color`, `hole_density`, `plenum_glow`, `chandelier_caustics`, and switches for each part.

## Cost
- Build time is about 6 s on top of P6. Memory is fine (about 600k ceiling faces).
- At 640 px / 32 spp, 4963 renders in about 50 s, the same as P6 at those settings.
- At 1024 px / 128 spp with guiding, it renders in 8.4 min on 4 CPU cores.
- For finals I recommend 128 to 256 spp with guiding. The crystal and glass are the noisy parts; `blur_glossy=0.5` and the indirect clamp keep fireflies down.

## Files
- `lounge_v2.py`: the module.
- `build_scene_q9.py`: the scene builder with Q9 switched on.
- `tools/lookdev.py`: close-up cameras for the door hardware, glass edge, chairs, chandelier and ceiling (run it on a saved scene).
- `tools/figs.py`: the figure and chair lineup.
- `previews/compare_4963.jpg`: reference photo, P6 baseline and Q9, at 1024 px / 128 spp. `previews/render_4963_q9.png` and `previews/render_4963_p6.png` are the same renders on their own.
- `previews/lookdev_sheet.jpg`: close-ups. `previews/figures_lineup.png`: the people and chair.

## Known gaps
- The figures are still stylised. They hold up at 3 m or more and behind the glass, but not in a close-up portrait.
- MNEE chandelier caustics only land on objects flagged as receivers. The lounge ceiling soffit is not flagged by default because it costs render time; flag `lounge.ceiling` if a shot looks up at a chandelier.
- With refractive caustics off, the room's lights do not cast light through the glass into the lounge, and the lounge's lights do not reach the room through the glass. This is the usual Cycles trade-off. The lounge has its own fills and the room has its own cove.
- The layout is still P6's plausible reading of two photos, not a survey. The real lounge is denser near the bar.
