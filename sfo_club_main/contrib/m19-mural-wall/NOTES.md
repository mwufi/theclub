# M19 mural-wall — the printed landscape mural over the green banquette

Reference: IMG_4996 (and the wall's run in IMG_4987). Brief: an ORIGINAL large mural in the spirit of the real one:
a contour-line drawing of pines and peaks in green and ochre on a warm parchment ground, with a lone bird, plus a
subtle matte wallcovering texture and the downlight scallops. Nothing is traced or copied from the real artwork: the
picture is generated from noise and a hand-placed composition of our own.

Files
- `main_mural_wall.py`: the Blender builder (wall, printed sheet, material, soffit downlights).
- `mural_texture.py`: the texture generator. It is pure numpy and has its own PNG writer, so it runs in system
  python or inside Blender. `python3 mural_texture.py <out_dir> [mm_per_px]`
- `tex/`: the cached default texture, `m19_mural_s19_15.40x2.25_1.25mm_{color,ink}.png` (12320 × 1800 px).
- `tools/render_views.py`: the preview scenes. `tools/compare.py` makes the comparison sheets.
- `previews/`: renders and side-by-sides.

## How to call it
```python
import sys; sys.path[:0] = [".../sfo_club_main/contrib/m19-mural-wall",
                            ".../sfo_club/contrib-q/q2-lighting-physics", ".../sfo_club/lib"]
import main_mural_wall as MW
root = MW.build(location=(-21.0, 6.0, 0.0), rotation_z=0.0)   # M0's mural wall: x -21 → -5.6 at y = 6, faces +y
root = MW.build(location=..., length=14.8, z1=2.45, seed=7)    # another size or artwork (texture regenerates, ~35 s)
```
- Local frame: the wall face is the plane y = 0 and faces +y. The mural runs from x = 0 (the WINDOW end, when
  placed as above) to x = length. z is up from the floor.
- Seen from the room, the image reads left to right from the east end (local x = length) to the window, so
  texture u = 0 and `LAYOUT` u = 0 are at the EAST end.
- It returns a root empty. Everything is parented to it.
- `lighting_physical` is optional: without it, no downlights are built.

## What it builds
- **Wall**: a 120 mm gypsum wall slab from the floor to z1 + 0.25 (`m19_gypsum_paint`).
- **Printed sheet**: one quad per 1.37 m (54") wallcovering drop, so the seams are real mesh edges. It sits 0.5 mm
  proud of the wall, from z0 = 0.30 (hidden behind the banquette back) to z1 = 2.55 (the soffit underside), with UVs
  0..1 over the whole mural.
- **Material** `m19_mural_wallcovering`:
  - The base colour is the mural image.
  - The ink mask drives roughness: paper 0.86, ink 0.70, so the lines catch a faint sheen at grazing angles.
  - A linen emboss in object-space metres: crossed 1.1 mm waves plus 0.4 mm noise, bump only (0.12 mm).
  - Butt seams every drop: a 0.6 mm groove in the bump, plus a faint lap shadow in the colour.
  - Tweak with the Value nodes `param:emboss`, `param:seam`, `param:paper_rough` and `param:ink_rough`.
- **Downlights**: a row of `lighting_physical.downlight_fixture` units in the soffit plane, 0.32 m off the wall,
  spaced about 1.3 m and centred, 0.55 m from each end. Each is 800 lm at 2700 K with the simulated-reflector IES
  (45° cut-off), so the beam meets the wall about 0.3 m below the soffit. That gives the soft scallops at the top of
  the mural, as in the photo. The trims and lenses are real geometry.
- **Soffit proxy** (`soffit=True`, off by default): a dark slab with real holes for the downlights. It is context
  only, because M3 builds the real venetian-plaster soffit. M3 should cut its holes at `MW.downlight_positions(...)`.

## The artwork (mural_texture.py)
1. **Tone painting** T (0 = dark, 1 = paper), back to front:
   - a sky with faint wisps;
   - a distant ridge;
   - a continuous forest band with about 400 small conifers along it, which lands in the band just above the
     banquette;
   - four peaks: concave flanks, a shoulder, a craggy summit, gullies radiating from the apex, a lit left face;
   - five pines: three conical, with ragged tiers and drooping limbs, and two old windswept "umbrella" pines with
     stout leaning trunks, forking limbs and flat foliage pads with holes of sky.
2. **Squiggle detail**: domain-warped noise at 2.4 cm, plus a 1.2 cm octave in the foliage and bark. It is
   stronger where the picture is dark.
3. **Drawing**:
   - Iso-contour lines of that field, 21 levels, at a constant 2.5 mm width (anti-aliased through the field's
     gradient). They are deep teal in the darks, olive in the lights, with umber lines in some warm mid-tones.
   - Over posterised fills in 7 bands. Each band picks a green or a warm option (salmon, ochre) from a "warmth"
     channel: bark and the lit faces of the peaks are warm, foliage is green.
   - That gives the "topographic tracing of a painting" look of the real wall.
4. **Paper**: parchment mottle and fibre. Then the **bird**: an original soaring silhouette, 0.36 m wingspan,
   banking slightly, in the sky between the eastern peaks.
- The composition is in `mural_texture.LAYOUT` (metres on the default 15.4 × 2.25 m wall; other sizes scale it).
  Pass `layout=` to `build()` for another picture. `seed` changes every random detail but keeps the composition.

## Parameters (build)
| name | default | notes |
|---|---|---|
| length, z0, z1 | 15.4, 0.30, 2.55 | M0: x -21 → -5.6; the soffit bottom from IMG_4996, fitted (M0 says ≈ 2.4, low confidence) |
| seed, layout, tex_dir | 19, None, `<module>/tex` | a new seed or size writes a new texture into tex_dir |
| px_mm | 1.25 | texture resolution. 1.25 mm holds the line work at 0.3 m; use 2.5 for fast drafts |
| wall_t, drop_w | 0.12, 1.37 | |
| downlights, dl_spacing, dl_offset, dl_end_margin | True, 1.30, 0.32, 0.55 | |
| dl_lumens, dl_kelvin | 800, 2700 | |
| soffit, soffit_depth, soffit_t | False, 1.6, 0.06 | context proxy only |

## Placement check
The IMG_4996 camera from M0 has a guessed position. Fitting it to the photo (the east end block's top and banquette
corners, and the mural top and banquette lines at the right edge, with M0's rotation fixed) puts it at
(-11.6, 9.2, 1.62). That is standing, 3.2 m from the wall. The frame then shows x -5.6 → -11.8 of the wall, and the
mural top lands on the photo's soffit line with z1 = 2.55. M0 could take that position for 4996.

## Cost
- Texture: about 35 s and about 3.5 GB peak RAM at 1.25 mm/px (12320 × 1800). It is about 3 s at 4 mm/px. Cached on
  disk, so it only runs once per seed and size.
- Build: under 1 s with a cached texture (12 downlights, 2 small meshes per fixture). The colour image is 66 MB in
  RAM.
- Renders on 4 CPU cores, Cycles with path guiding and OIDN (`tools/render_views.py`):
  - context 1288 × 966 at 96 spp: about 2.9 min
  - hero 1200 × 900 at 96 spp: about 3.0 min
  - macro 1000 × 750 at 64 spp: about 1.5 min
  - elevation 2400 wide at 32 spp: about 0.8 min
- Camera: AgX, white balance 5200 K (it keeps the photo's warm cast), exposure -0.4 for the context view and
  -0.2 for the close-ups.

## Context proxies in the previews (not part of the module)
The previews use a channelled dark-green box banquette (the real one is a separate brief), a white east end
block, a dark soffit slab with an amber 2200 K cove strip on its north edge, a porcelain floor and a warm area fill
standing in for the coffered ceiling.

## Open points
- The real mural's top line and soffit height (2.55 here, M0 ≈ 2.4) both come from a single photo.
- Whether the print runs behind the banquette to the floor. z0 = 0.30 assumes it does not need to.
- The west (window) end of the wall has no photo. The mural simply runs to x = 0.
