# M18 stone-mobile

The spiral mobile that hangs in the double-height stair void (IMG_4976, IMG_4978, IMG_5039). It is an ORIGINAL piece
in the spirit of the photographed one. No artist's name or exact arrangement is copied: every strand and every
object is generated from a seed.

**Module:** `main_stone_mobile.py`. It is self-contained (only `bpy`, `bmesh` and `mathutils`) and doesn't import
or edit `lib/`.

```python
import sys; sys.path.insert(0, "/mnt/project-files/sfo_club_main/contrib/m18-stone-mobile")
import main_stone_mobile as SM
root = SM.build_stone_mobile(location=(14.5, 1.6, 3.0), rotation_z=0.0, collection=coll, seed=0)
```
- `location` is the **ceiling point above the ring centre**. Everything hangs down from it: the ring is `drop` below it,
  and the strands reach about 4.9 m below the ceiling, so they pass the upper floor and end in the void.
- The root is the Empty `M18_stone_mobile`. Its children are `M18_ring_helix`, `M18_hangers` and
  `M18_strand_00..04`, each parented with an identity inverse. `rotation_z` turns the whole piece.
- `SM.bounds_hint(params)` returns a rough local bounding box for the integrator.

## Placement (for M28)
- The plan (M0) puts the stair void at x 12..16, y -5..5 (low confidence).
- I cast IMG_4978's pixel rays through M0's camera for that photo. The ring centre falls on a line from (12, 2.0) to
  (16, 1.4). At z ≈ 2.8 (0.2 m under the 3.0 ceiling) that gives **x ≈ 14.5, y ≈ 1.6**. At that distance the ring's
  pixel width gives a **diameter of ≈ 1.0 m**, so 0.9 to 1.1 m depending on the camera position, which is a guess.
- The render through that camera lines up with the photo: the ring is at the same frame height, and the mobile sits
  at the same x span. See `previews/ref/compare_4978*.jpg`.
- The ground floor under the void is unmeasured. The previews assume it is 4.6 m below the upper floor.

## Parameters (`SM.DEFAULTS`)
| key | default | meaning |
|---|---|---|
| drop | 0.20 | from the ceiling down to the ring centreline |
| ring_d, ring_bar | 1.00, 0.022 | ring centreline diameter and bar diameter |
| rod_d | 0.016 | helix bar diameter |
| helix_turns, helix_drop | 2.2, 4.10 | the helix below the ring. IMG_5039 shows about 2 turns |
| helix_taper | 1.0 | bottom radius / ring radius. At 1.0 the bar meets every strand, as in the photos |
| n_strands | 5 | number of chains hanging from the ring (IMG_4978 shows about 5) |
| strand_len | (3.0, 4.7) | min and max strand length below the ring |
| n_hangers | 3 | suspension cables from the ring to the ceiling |
| stone_frac | 0.30 | share of river stones among the stones and pebbles. The rest is cast bronze |
| chain | True | chain links in the gaps. False gives a plain 1.5 mm cable, which is lighter |
| detail | 1.0 | mesh density. Use 0.5 for far shots |

Part builders, with the contract signature `(location, rotation_z, collection, seed, parent=None, **params)`:
- `ring_and_helix`
- `hangers`

The helper `build_strand(name, length, rng, mats, collection, parent, p, clips, location)` builds one chain. The
piece builders (`piece_pebble`, `piece_pod`, `piece_stack`, `piece_leaf`, `piece_bead`, `piece_knot`) can be
reused for other decor, for example M22's stone sphere.

## What is modelled
**Ring and helix (`M18_forged_steel`).**
- A 22 mm forged ring.
- A 16 mm bar welded to it, with a weld bead. The bar leaves the ring level, eases into its pitch and spirals down
  2.2 turns. It ends in a forged teardrop finial.
- The steel is blackened: a near-black oxide with grey mill-scale patches, a satin wax and a faint hammer peen.

**Suspension.** Three turned ceiling canopies with eyes, 1.5 mm cables with crimp ferrules, and snap-hook links
closed round the ring bar.

**Strands.** Each strand is built like this:
- It hangs from an S-hook over the ring bar.
- A 0.10–0.24 m lead chain (alternating 11 mm links) runs down to the first piece.
- Pieces follow, separated by short chain runs, with a small cast drop at the end.
- Where the helix bar crosses a strand, a clip ring holds the strand to the bar, and pieces keep clear of it.
- Pieces are mixed so that a big piece is never followed by another one straight away.

**Pieces.** Every one is a unique mesh from its own random stream:
- **Lentil pebbles, 0.20–0.34 m.** A superellipsoid whose flatness drives how boxy it is, with egg asymmetry and
  water-worn low-frequency lumps.
- **Spheres, 0.08–0.20 m.**
- **Ribbed seed pods.** Staggered rows of overlapping scales, each scale a lip that thickens downwards. Real geometry.
- **Ruffled pods.** A lentil with a crimped wavy flange round the equator.
- **Stacked stones.** 3–5 small discs touching.
- **Leaf blades, 0.16–0.28 m.** Thin cast metal with a midrib, fine veins, tapered edges and tips curling up.
- **Turned wood beads.** A real bore and eased ends.
- **Small knobby cast clusters.**
- **Hammering on the bronze pieces is real geometry.** A Voronoi dimple field (7–13 mm cells, 1.6–3 mm deep) on
  subdivision-5 icospheres. The pits write `m18_cav`, so the patina pools in them.

**Materials.** All of them use object space, offset per piece by the `m18_rand` mesh attribute, so no two pieces
share texture.
- `M18_bronze`, cast bronze. The finish is set per piece by `m18_fin`: gilded, honey, olive-brown or chocolate.
  Pods, ruffles and leaves are forced dark. The high points are rubbed bright. The recesses hold a brown-black
  liver-of-sulphur patina, with a faint verdigris in the deepest pits. There's a sand-cast grain bump.
- `M18_stone`, polished river stone. The rock type changes per piece: charcoal basalt, blue-grey granodiorite,
  cream quartzite, warm jasper, white marble and a dark and a brown stone.
  - A mottled cloud, two layers of mineral speckle (coarse and fine grains).
  - Thin quartz veins on about 30 % of stones, drawn as contour lines of a warped noise.
  - A tumbled polish: a clear coat over a satin base. It goes duller and a bit chalky in the hollows, with tiny pits.
- `M18_wood`: oiled turned beads, walnut to ash, with ring grain.
- `M18_chain`: dull warm stainless for the chain, cable, hooks, ferrules and canopies.

## Cost
- **Build:** about 3 s, about 260k vertices in 7 objects. With `detail=0.5` it is about 4× fewer.
- **Renders** (4 CPU cores, Cycles, light tree and path guiding):
  - whole mobile at 640×1067, 64 spp: about 80 s
  - macro at 800×1000, 64 spp: about 2.5 min
  - IMG_4978 camera at 1200×900, 48 spp: about 2 min

  `tools/batch.sh` renders the whole preview set in about 10 min.

## Previews
- `previews/hero.png`: the whole mobile in a stand-in void (concourse glass, wood wall, upper floor and ledge).
  Exposure is -1.5 against the bright daylight.
- `previews/macro.png`, `previews/studio.png`: close-ups of the stones, pods, leaves, beads and chain (the studio is
  a dark look-dev backdrop).
- `previews/ring.png`: the ring, hangers, S-hooks, the weld and where the helix starts.
- `previews/ctx4978.png`: rendered through M0's camera for IMG_4978.
- `previews/down.png`: from the stair top, like IMG_5039.
- `previews/seed_variants.jpg`: seeds 0 to 3.
- **The sheets with photo crops are in `previews/ref/`**, because the public repo sync skips any `ref/` folder:
  - `compare_4978.jpg` (crop) and `compare_4978_full.jpg`
  - `compare_5039.jpg` (IMG_5039 crop vs the hero and the ring)
- Tools:
  - `tools/render_m18.py <view> <out> [res] [spp] [seed]`, with views hero, macro, studio, ring, ctx4978, down
  - `tools/batch.sh`
  - `tools/sheets.py` (system python3 + PIL)

## Known gaps / notes
- The position and ring size depend on M0's IMG_4978 camera, whose position is a guess. The ground-floor level is
  also a guess.
- The stand-in room in the previews is only for judging the piece. M28 places the mobile in the real void.
- The piece mix follows IMG_5039. It is mostly bronze, about 30 % polished stone (the brief asks for stones), with
  a few wood beads. Raise `stone_frac` for a more stony look.
- The strands hang straight down. There is no sway or wind.
- Gotcha for anyone writing bmesh in Blender 5.3: `bmesh.ops.create_icosphere` invalidates Python references to
  vertices made earlier in the same bmesh. Per-vertex data therefore goes into bmesh float layers right after each
  piece is made (`_Acc.tag`).
