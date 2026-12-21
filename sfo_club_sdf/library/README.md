# SDF library (S18)

Everything the SFO Club room threads built, usable in **other** scenes. Open `library/index.html` for the
gallery (every asset path-traced on a neutral stage, four extra turntable angles, every material on a swatch)
and the demo renders. This file is the catalogue: what each function is, its frame, its parameters and ids.

**Proof of reuse:** `scenes/demo_office.json` is a new room (a 4.2 x 3.6 m focus room in an airport lounge)
built only from these functions: carved stone feature wall, oak slat wall with a round-ended bench, lay-in
ceiling with downlights, desk + two management chairs, a square-ended credenza, prints in two new seeded
styles, wall plates, a table sign, a floating shelf, a teak lattice panel with moss, and a lounge corner (tub chair, suitcase, chandelier).
`modules/demo_office.glsl` (~170 lines) only places and shades library calls; the scene includes the room
modules straight from `modules/` with `SDF_NO_ROOM`, so nothing of the SFO room comes along.
Renders: `library/renders/demo_*.png`.

## How to use the library in a new scene

1. Scene JSON: list the room modules you need **directly from `modules/`**, set `SDF_NO_ROOM` (every module's
   `map_<name>` returns at once under it, so you get the functions without the SFO room), and put your own
   module **last**:
   ```json
   {"defines": ["SDF_NO_ROOM"],
    "modules": ["modules/woods.glsl", "modules/arch.glsl", "modules/chair.glsl",
                "library/lib_adapt.glsl", "modules/demo_mine.glsl"],
    "lights": [...], "cameras": {...}, "env": [0.03,0.03,0.035], "exposure": 0}
   ```
   Module order no longer matters for `map_`/`mat_` calls (the assembler forward-declares them); put
   `library/lib_adapt.glsl` (helpers) and your own module after the modules whose other functions they call.
2. In `map_<yours>(p, res)`: move `p` into the asset's local frame (translate, `rotZ(p - c, -yaw)`), bound it
   with a cheap `sdBox` test against `res.x`, call the function, `addObj(res, d, id)`.
3. Materials: use the ids the function returns. Most are pure functions of the world point and work anywhere.
   Four look up the SFO layout by default (stone 200/201, chair leather 500, print 652 / sign card 658, the
   lattice 300/301): for those, re-label the id to one of yours and call the owner's local-frame shading
   from your `mat_<yours>()`: `stone_shade`, `chair_shadeLocal` + `chair_upperFrame`, `fixtures_printShade`,
   `fixtures_signShade`, `lattice_shade` + `moss_shade` (the demo does all of them).
4. Lights are scene JSON, not module code: a reused downlight fixture needs a matching `"spot"` in your
   scene's `"lights"` (the demo has three, at the fixtures' tile centres).
5. Ids: the library and demos use **1100..1199** (1100 stage, 1120-1139 demo_office, 1150-1199 gallery).

Tools: `library/tools/gallery.mjs [keys] [--w 400 --spp 48 --turn 4 --preview]` re-renders the gallery and
rewrites `index.html` + the catalogue block below; `library/tools/render_many.mjs` renders many cameras /
light rigs with one shader compile (`lookAt()` builds a core/cams.json-style camera);
`library/tools/make_demo_office.mjs` writes `scenes/demo_office.json`; `library/tools/build_lib.mjs` is the
fallback for a module without the `SDF_NO_ROOM` guard (writes a copy with its room map stubbed to
`library/lib/`; today only lighting and the decor stub). Stage: `library/lib_stage.glsl` (grey cyclorama with
a 10 cm / 1 m floor grid, id 1100).

## Helper functions (no thumbnail)

| Function | Module | What it does |
|---|---|---|
| `float lattice_member2(vec2 q, vec4 ln, vec3 ca, vec3 cb, float w)` | lattice | 2D member between two cut lines |
| `float lattice_extrude(float d2, float x, float front, float back, float ease)` | lattice | extrude a 2D section between two planes with eased edges |
| `float lattice_sdTri(vec2 p, vec2 p0, vec2 p1, vec2 p2)`, `lattice_triCell(q,a,b,c,w[,tuck])` | lattice | exact 2D triangle; inset moss cell tucked under the members |
| `float arch_soffit2(vec2 xy)`, `arch_carpet2(vec2 q)` | arch | room-specific plan regions (not reusable) |
| `vec3 woods_grain(vec3 p, vec3 axis, float seed, WoodSpec w)` | woods | wood albedo at any point, grain along `axis` |
| `void woods_shadeBoard(vec3 q, vec3 tx, vec3 ty, WoodSpec w, float seed, float bump, inout Mat m)` | woods | full board shading in a board-local frame |
| `void woods_frame(vec3 n, vec3 axis, vec3 alt, out vec3 tx, out vec3 ty)` | woods | tangent frame for the above |
| `void woods_oakSlat(vec3 q, vec3 tx, vec3 ty, float slatIndex, inout Mat m)` | woods | one oak slat |
| `void woods_lvp(vec3 p, inout Mat m)`, `woods_carpet(vec3 p, inout Mat m)`, `woods_felt(vec3 p, inout Mat m)` | woods | floor / textile shading at a world point |
| `WoodSpec woods_spec_oakSlat() / _teak() / _walnut() / _oakCabinet() / _lvp()` | woods | the species presets |
| `WOODS_SLAT_ID(k)`, `WOODS_TEAK_ID(a)`, `WOODS_TEAK_ANGLE(r)` | woods | per-slat / per-angle variant ids (the reuse path for slat and lattice tone) |
| `vec2 fixtures_ring_ink(vec2 uv, int style, float fw)` | fixtures | tree-ring stamp: (coverage, darkness); any int style = seeded variant |
| `float fixtures_ceiling_cut(vec3 p)` | fixtures | holes in the ceiling for recessed devices (room coordinates) |
| `vec3 backdrop_hexTumble(vec2 xy, float size)` | backdrop | tumbling-block hex pattern: (face, grout distance, cell hash) |
| `float backdrop_perfCeiling(vec3 p, float z0, float th)` | backdrop | perforated slab with real holes when they are larger than a pixel |
| `float lighting_channel2(vec2 q, float tilt, float w, float h)` | lighting | 2D LED channel profile |
| `void lib_latticeStrip(q2, S, W, rows, cols, mossMask, out dm, out cellD, out cell, out ea, out edir)` | lib_adapt | a triangle-lattice panel: member distance, nearest moss cell, nearest member for `lattice_shade` |
| `float stone_design(vec2 qTile, int design, int orient)`, `stone_pick(tileId, seed)` | stone | S14's designed carved tiles (see contrib/s14-stone-designs/NOTES.md, design_atlas.png) |

## Catalogue

<!-- CATALOGUE:BEGIN (generated by library/tools/index_html.mjs from library/catalog.mjs; edit the catalogue, not this block) -->
### Assets (geometry)

| | Function | Module | Local frame | Params | Material ids |
|---|---|---|---|---|---|
| <img src="gallery/chair.png" width="160"><br>**Management chair** | `float chair_sdf(vec3 p, float seed, out float matId)`<br>`float chair_sdf_pose(vec3 p, float seed, float swivel, float tiltRad, out float matId)`<br>`bool  chair_shadeLocal(int id, vec3 pWorld, vec3 qUpper, inout Mat m)`<br>`vec3  chair_upperFrame(vec3 pLocal, float swivel, float tiltRad)` | chair | origin on the floor under the column, faces -Y, seat top 0.46, back top 0.93 | seed picks base rotation (and swivel/tilt for chair_sdf); swivel rad about Z; tiltRad back tilt about the mechanism pivot | 500-505 (leather, hide, polished alu, plastic, chrome, tread); 500 stitches need chair_shadeLocal off the SFO desks |
| <img src="gallery/desk.png" width="160"><br>**Desk (walnut top, legs, modesty panel, grommets)** | `float fur_desk(vec3 q, float w, float d, float h, out float id)` | furniture, woods | origin = centre of the footprint on the floor, +y = back (toward the wall) | w, d, h: width, depth, top height (room: 1.55, 0.66, 0.74) | 404 walnut, 410 base, 600-612 metal/grommet |
| <img src="gallery/credenza.png" width="160"><br>**Credenza (quartz top, oak cabinet)** | `float fur_credenzaP(vec3 q, float len, float depth, float endSkew, out float id)`<br>`float fur_credenza(vec3 q, out float id)   (the SFO one)` | furniture, woods | q.x along the run from the left (closed) end, q.y = 0 at the top's front edge, +y to the wall, z up | len at the wall, depth, endSkew rad (0 = square end; SFO ~25 deg); keep the front length >= 1.55 m; height 0.87 | 405 oak, 600 quartz, 601-612 |
| <img src="gallery/shelf.png" width="160"><br>**Floating shelf** | `float fur_shelf(vec3 q, float len, float depth, float t)` | furniture | q.x 0..len along the wall, q.y = 0 at the wall and -depth at the front, q.z 0..t | len, depth, thickness | returns distance only (room uses 601 black metal) |
| <img src="gallery/wastecounter.png" width="160"><br>**Waste counter** | `float fur_wasteCounter(vec3 q, out float id)` | furniture, woods | origin = centre of the footprint on the floor, x along the long side | none (0.60 x 0.48 x 0.92) | 405 oak, 607 solid surface, 605 steel, 410 kick |
| <img src="gallery/print.png" width="160"><br>**Framed tree-ring print** | `float fixtures_print(vec3 q, out float id)`<br>`void  fixtures_printShade(vec2 uv, int style, inout Mat m)`<br>`vec2  fixtures_ring_ink(vec2 uv, int style, float fw)` | fixtures | x right, y up, z out of the wall; back of the frame at z = 0, art centre at q.xy = 0; 0.77 m square | style 0,1,2 = the three SFO prints, any other int = seeded variant; fw = filter width (pass gFoot) | 650 frame, 651 mat, 652 print (off the SFO wall: relabel and call fixtures_printShade), 653 glazing |
| <img src="gallery/print_styles.png" width="160"><br>**Tree-ring stamp styles (fixtures_ring_ink)** | `vec2 fixtures_ring_ink(vec2 uv, int style, float fw)` | fixtures | uv metres from the art centre | styles shown: 0, 1, 2, 5, 9, 23 | shading helper |
| <img src="gallery/wallplates.png" width="160"><br>**Wall devices: duplex, data plate, thermostat** | `float fixtures_duplex(vec3 q, out float id)`<br>`float fixtures_dataplate(vec3 q, out float id)`<br>`float fixtures_thermostat(vec3 q, out float id)` | fixtures | x right, y up, z out of the wall (wall surface z = 0), plate centre at q.xy = 0 | none | 654-659, 667-670 |
| <img src="gallery/sign.png" width="160"><br>**"Stay Connected" table sign** | `float fixtures_sign(vec3 q, out float id)`<br>`void  fixtures_signShade(vec3 q, inout Mat m)` | fixtures | origin = centre of the base footprint on the desk, x right, y toward the wall, z up | none | 658 card (off the SFO desk: relabel and call fixtures_signShade), 659 base |
| <img src="gallery/ceiling.png" width="160"><br>**Ceiling kit: T-bar grid + devices (shown upside down)** | `float arch_tbarGrid(vec2 xy, float z, float fieldZ, vec2 o, vec2 pitch)`<br>`void  arch_tileShade(vec2 gridUV, vec2 pitch, inout Mat m)`<br>`float fixtures_smoke/sensor/strobe/speaker/downlight/diffuser(vec3 c, out float id)`<br>`float fixtures_grille(vec3 c, vec2 hs, out float id)` | arch, fixtures | devices: origin at the device centre on the ceiling plane, c.z = height ABOVE the ceiling (negative hangs below) | grid origin o and pitch (SFO: 0.6096 x 1.2192); grille half size hs | 102 tile (SFO grid; elsewhere arch_tileShade), 103 T-bar (arch), 660-666 (fixtures) |
| <img src="gallery/stone.png" width="160"><br>**Carved limestone wall (stone_wall)** | `float stone_wall(vec3 q, float seed, out vec4 info)`<br>`void  stone_shade(int id, vec3 q, float seed, vec3 T, vec3 B, inout Mat m)`<br>`float stone_design(vec2 qTile, int design, int orient)   (S14)` | stone | q.x along the wall, q.y up, q.z out of the face (room side > 0; carvings go below z = 0) | seed: wall variant (room: 1 desk wall, 2 lattice wall); info = (carve depth, tile hash, groove, tone) | 200 face, 201 grout (off the SFO walls: relabel and call stone_shade), 202 base |
| <img src="gallery/lattice_moss.png" width="160"><br>**Triangle lattice + preserved moss** | `float lattice_tri(vec2 q, vec2 a, vec2 b, vec2 c, float w)`<br>`float lattice_triCell(vec2 q, vec2 a, vec2 b, vec2 c, float w)`<br>`float lattice_extrude(float d2, float x, float front, float back, float ease)`<br>`void  lattice_shade(vec2 q2, vec2 dir, float depth, float seed, float seam, inout Mat m)`<br>`float moss_panel(vec3 l, float seed)`<br>`void  moss_shade(vec3 l, float seed, inout Mat m)`<br>`void  lib_latticeStrip(...)   (library/lib_adapt.glsl)` | lattice, woods | lattice: any 2D plane + depth coordinate; moss: l.x = height above the moss mat, l.yz in the panel plane | w member width (room 0.075), front/back planes, ease radius; moss seed | wood: lattice_shade from your own id (or W_TEAK_LATTICE); moss: moss_shade (300/301 follow the SFO layout)<br>adapter: `lib_latticeStrip` |
| <img src="gallery/slats.png" width="160"><br>**Oak slat cladding on felt (arch_slats)** | `float arch_slats(float s, float w, float z, float s0, float s1, float z0, float z1, float jointZ, out float cell)` | arch, woods | s along the face, w = distance out of the face (slat fronts at w = 0), z up | [s0,s1] x [z0,z1] extent, jointZ height of the staggered 2 mm joint; cell = slat index | WOODS_SLAT_ID(int(cell)) for per-slat tone (ARCH_SLAT 100 is room-bound), 402 felt |
| <img src="gallery/bench.png" width="160"><br>**Round-ended bench (arch_bench2)** | `float arch_bench2(vec2 q, float depth, float u0, float u1)` | arch, woods | plan: u along the wall, v out from it (0..depth); quarter-round end at u0 | depth, u0, u1 | 410 kick, 405 oak body, 409 black top |
| <img src="gallery/tubchair.png" width="160"><br>**Lounge tub armchair** | `float backdrop_tubChair(vec3 q, out float mat)` | backdrop | origin on the floor, opens toward +y | none | 810 sage fabric, 807 black base |
| <img src="gallery/people.png" width="160"><br>**Anonymous mannequins (standing / seated)** | `float backdrop_person(vec3 q, float pose, float sc, float hs, out float mat)` | backdrop | origin on the floor, faces +y | pose 0 standing .. 1 seated, sc scale, hs hash (hair / backpack) | 818 skin, 819/820 clothing (colour from position hash), 821 hair, 822 bag |
| <img src="gallery/suitcase.png" width="160"><br>**Roller suitcase** | `float backdrop_suitcase(vec3 q, out float mat)` | backdrop | origin on the floor | none | 822 bag, 807 handle |
| <img src="gallery/chandelier.png" width="160"><br>**Crystal chandelier** | `float backdrop_chandelier(vec3 q, float r, out float mat)` | backdrop | centre of the crystal ball; the rod runs up to +2 m | r radius | 813 crystal (emissive), 807 rod |

### Materials

Any id below works on any geometry, anywhere (unless marked room-bound in "Reuse friction"). Swatch = 26 x 30 cm panel + 15 cm ball (floor ids: a 34 cm tile).

**Core palette (core/materials.glsl)**

|   |   |   |   |   |   |
|---|---|---|---|---|---|
| <img src="gallery/materials/1.png" width="110"><br>`1` drywall | <img src="gallery/materials/2.png" width="110"><br>`2` metal black | <img src="gallery/materials/3.png" width="110"><br>`3` chrome | <img src="gallery/materials/4.png" width="110"><br>`4` glass | <img src="gallery/materials/5.png" width="110"><br>`5` frosted glass | <img src="gallery/materials/8.png" width="110"><br>`8` stone flat |
| <img src="gallery/materials/9.png" width="110"><br>`9` oak | <img src="gallery/materials/10.png" width="110"><br>`10` walnut | <img src="gallery/materials/11.png" width="110"><br>`11` teak | <img src="gallery/materials/12.png" width="110"><br>`12` felt black | <img src="gallery/materials/13.png" width="110"><br>`13` quartz | <img src="gallery/materials/14.png" width="110"><br>`14` ceramic |
| <img src="gallery/materials/15.png" width="110"><br>`15` plastic white | <img src="gallery/materials/16.png" width="110"><br>`16` plastic black | <img src="gallery/materials/17.png" width="110"><br>`17` leather black | <img src="gallery/materials/18.png" width="110"><br>`18` moss | <img src="gallery/materials/19.png" width="110"><br>`19` leaf | <img src="gallery/materials/20.png" width="110"><br>`20` acoustic |
| <img src="gallery/materials/22.png" width="110"><br>`22` paper | <img src="gallery/materials/23.png" width="110"><br>`23` rubber black |

**Woods, floors, textiles (woods)** (modules: woods)

|   |   |   |   |   |   |
|---|---|---|---|---|---|
| <img src="gallery/materials/401.png" width="110"><br>`401` W_OAK_SLAT | <img src="gallery/materials/422.png" width="110"><br>`422` WOODS_SLAT_ID(2) | <img src="gallery/materials/431.png" width="110"><br>`431` WOODS_SLAT_ID(11) | <img src="gallery/materials/402.png" width="110"><br>`402` W_FELT_BACK | <img src="gallery/materials/403.png" width="110"><br>`403` W_TEAK_LATTICE | <img src="gallery/materials/464.png" width="110"><br>`464` WOODS_TEAK_ID(4) |
| <img src="gallery/materials/404.png" width="110"><br>`404` W_WALNUT_DESK | <img src="gallery/materials/405.png" width="110"><br>`405` W_OAK_CABINET | <img src="gallery/materials/408.png" width="110"><br>`408` W_EDGE_STRIP | <img src="gallery/materials/409.png" width="110"><br>`409` W_BENCH_TOP | <img src="gallery/materials/410.png" width="110"><br>`410` W_BASE_BLACK | <img src="gallery/materials/406.png" width="110"><br>`406` W_LVP_FLOOR |
| <img src="gallery/materials/407.png" width="110"><br>`407` W_CARPET_GREY |

**Chair, furniture, fixtures** (modules: chair, furniture, fixtures)

|   |   |   |   |   |   |
|---|---|---|---|---|---|
| <img src="gallery/materials/501.png" width="110"><br>`501` CHAIR_HIDE | <img src="gallery/materials/502.png" width="110"><br>`502` CHAIR_ALU | <img src="gallery/materials/503.png" width="110"><br>`503` CHAIR_PLASTIC | <img src="gallery/materials/504.png" width="110"><br>`504` CHAIR_CHROME | <img src="gallery/materials/600.png" width="110"><br>`600` FUR_QUARTZ | <img src="gallery/materials/601.png" width="110"><br>`601` FUR_METAL_K |
| <img src="gallery/materials/605.png" width="110"><br>`605` FUR_STEEL | <img src="gallery/materials/607.png" width="110"><br>`607` FUR_SOLID_W | <img src="gallery/materials/650.png" width="110"><br>`650` FX_FRAME | <img src="gallery/materials/651.png" width="110"><br>`651` FX_MAT | <img src="gallery/materials/654.png" width="110"><br>`654` FX_PLATE | <img src="gallery/materials/661.png" width="110"><br>`661` FX_METAL_W |
| <img src="gallery/materials/664.png" width="110"><br>`664` FX_REFLECTOR |

**Architecture + lounge (arch, backdrop)** (modules: arch, backdrop)

|   |   |   |   |   |   |
|---|---|---|---|---|---|
| <img src="gallery/materials/101.png" width="110"><br>`101` ARCH_DRYWALL | <img src="gallery/materials/104.png" width="110"><br>`104` ARCH_ALU_BLACK | <img src="gallery/materials/105.png" width="110"><br>`105` ARCH_GLASS | <img src="gallery/materials/807.png" width="110"><br>`807` BD_BLACK | <img src="gallery/materials/808.png" width="110"><br>`808` BD_OAK | <img src="gallery/materials/809.png" width="110"><br>`809` BD_WALNUT |
| <img src="gallery/materials/810.png" width="110"><br>`810` BD_SAGE | <img src="gallery/materials/817.png" width="110"><br>`817` BD_QUARTZ | <img src="gallery/materials/813.png" width="110"><br>`813` BD_CRYSTAL | <img src="gallery/materials/102.png" width="110"><br>`102` ARCH_TILE | <img src="gallery/materials/800.png" width="110"><br>`800` BD_FLOOR |

<!-- CATALOGUE:END -->

## Reuse friction found, and what the owners changed

Building the demo and the gallery turned up 13 places where reuse was awkward. Each went to the owning thread
(or, for finished threads, was changed here with the integrator's go-ahead, checked against before/after room
previews at IMG_4964 and IMG_4973: at most 1/255 difference in a few pixels). Status at 23:05.

| # | Where | Problem in another scene | Status |
|---|---|---|---|
| 1 | every module's `map_<name>` | functions and SFO placement in one file: including `chair.glsl` also added six chairs at the SFO desks | **fixed**: `SDF_NO_ROOM` guard in arch, stone, lattice, chair, furniture, fixtures, backdrop (woods' map is empty). Lighting/decor: `build_lib.mjs` fallback |
| 2 | stone 200/201 | shading recomputed the tile frame from the two SFO walls | **fixed** (S14): `stone_shade(id, q, seed, T, B, m)` |
| 3 | chair leather 500 | welt stitches looked up the nearest of the six SFO chairs | **fixed** (S18 for S6): `chair_shadeLocal` + `chair_upperFrame`, any pose |
| 4 | fixtures 652 / 658 / 657 | ink/text placed from the SFO print, sign and plate positions | **fixed** (S8): `fixtures_printShade`, `fixtures_signShade`; the data-plate label (657) is still tied to room z |
| 5 | lattice 300 / 301 | wood and moss shading follow the SFO member layout | **fixed** (S4): `lattice_shade`, `lattice_triCell`, documented `lattice_sdTri`; set `lattice_shadeAxis` for panels not facing x |
| 6 | arch slat 110 | per-slat tone in the SFO partition frame | **documented** (S19): use `WOODS_SLAT_ID(int(cell))` |
| 7 | arch tile 102, glass 105 | tile edges on the SFO grid; frost at the SFO height | **fixed** (S19): `arch_tileShade(gridUV, pitch, m)`; `ARCH_FROST_Z0/Z1` defines |
| 8 | `fur_credenza` | right end skewed to the SFO partition, fixed size | **fixed** (S18 for S7): `fur_credenzaP(q, len, depth, endSkew, id)` (demo uses a square end) |
| 9 | backdrop floor 800 | hex marble zone at the SFO door | open, minor |
| 10 | assembly order | `arch` called `mat_woods`: listing arch before woods failed to compile | **fixed** (S15): `assemble.mjs` forward-declares every `map_`/`mat_`; use `matUse(id, p)` for another module's material |
| 11 | woods header | documented signatures of `woods_oakSlat`, `woods_lvp` didn't match | **fixed** (S18 for S5) |
| 12 | lights | a fixture asset carries no light; reusing a downlight means hand-writing a spot | open (idea for S1/S11) |
| 13 | ids | no id range for library/demo scenes | **fixed**: 1100-1199 in the README table |

Everything else reused cleanly from the start: `chair_sdf_pose`, `fur_desk`, `fur_shelf`,
`fur_wasteCounter`, every `fixtures_*` geometry function, `stone_wall`, `lattice_tri`/`lattice_extrude`,
`moss_panel`/`moss_shade`, `arch_slats`, `arch_tbarGrid`, `arch_bench2`, all `backdrop_*` props, and every
woods/floor/textile id (pure functions of the world point, right at any position).
