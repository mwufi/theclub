# SFO Club work room — ORIGINAL spec (superseded: the measured plan is in lib/architecture.py ROOM_MEASURED and contrib/p7-room-measure)

Blender: Python module `bpy` 5.3.1, run scripts with `/opt/bvenv/bin/python script.py`
(no `blender` binary; `import bpy` directly). Render with Cycles CPU, 4 cores, no GPU.
Keep preview renders small (<= 800 px, <= 64 samples + OpenImageDenoise) — the CPU is shared.

Reference photos: /home/claude/sfo_club/ref/ (IMG_4963..4974.jpeg = phone photos, video_*.jpg = video stills).
Key views: IMG_4964 (whole room toward desk wall), IMG_4965 (lattice wall + desks), IMG_4963 (glass front/door),
IMG_4966/4967 (stone tile + lattice close-ups), IMG_4968/4969 (desks, prints, outlets), IMG_4970 (print),
IMG_4971/4973 (slat wall corner, shelves, credenza), IMG_4972 (curved slat wall + black bench).

## Units / conventions
- Meters, Z up, floor at z=0. Real-world scale always.
- Asset builders: object origin at bottom-center of the object footprint; "front" faces -Y.
- All library code is pure Python, no external downloads, no image files required
  (procedural textures, or textures generated with numpy into packed images).
- Every material/asset gets `.asset_mark()` + a short description and tags when saved to the library .blend.

## Library layout (/home/claude/sfo_club/lib)
- `materials.py`  → `get(name) -> bpy.types.Material` (creates on first call, reuses if it exists),
                     `NAMES` list, `build_all()`.
- `assets.py`     → `build(name, **params) -> bpy.types.Object` (root object; children parented to it),
                     `NAMES` list. Imports `materials` (sys.path includes lib/).
- `lighting.py`   → light rigs/fixtures (LED cove strip, recessed downlight, world/fill).
- `architecture.py` → parametric room-building helpers (walls with tile material, soffit + cove, curved slat wall,
                     lattice wall, storefront glass, floor zones).
- `blend/sfo_materials.blend`, `blend/sfo_assets.blend`, `blend/sfo_architecture.blend` → asset-marked libraries.
- `previews/` → preview renders of every material/asset (contact sheets).

## Material names (materials.py must provide exactly these)
stone_tile_sculpted   white/cream limestone-look 3D tile, ~10x20 cm vertical rectangles in a stacked/staggered grid,
                      each tile carved with random diagonal facets/scoops (strong bump), slightly warm off-white #e8e2d6
wood_slat_oak         vertical acoustic slat panels: warm honey oak strips on black felt backing (use with geometry
                      slats OR as a material-only fallback with stripe mask)
wood_lattice_teak     orange-brown satin veneer used on the triangle lattice (#b0703f-ish)
wood_desk_walnut      medium-brown satin desk veneer (#6b4a35-ish), subtle grain
wood_cabinet_oak      warm oak cabinet veneer for credenza (#a8743f-ish)
lvp_floor_oak         wood-look vinyl plank floor, warm mid-brown, ~18 cm planks, low-sheen
carpet_grey           grey mottled loop carpet tile (light/dark grey cloudy pattern), rough
carpet_edge_black     black rubber transition strip
quartz_white          white quartz counter with faint grey veins, polished
acoustic_ceiling      white acoustic ceiling tile, fine speckle, matte, 2x2 ft grid lines
drywall_white         matte white paint (soffit)
metal_black           black powder-coated metal (storefront frames, shelves)
metal_chrome          polished chrome/aluminium (chair arms, base)
leather_black         black leather/vinyl (chair sling)
glass_clear           architectural glass
glass_frosted         acid-etched frosted glass (lower band of storefront)
moss_preserved        preserved reindeer/sheet moss, deep green, very bumpy
print_tree_ring       framed art: black-ink tree-ring stamp on white paper (procedural rings w/ cracks)
ceramic_white         matte white ceramic (planters, vases)
plastic_white         white plastic (outlet plates, smoke detector)
plastic_black         black plastic (casters, laptop parts)
fabric_black          black nylon (backpack)
plant_leaf            fern leaf green, translucent
led_warm_emission     emission for LED strip, 2700K-ish

## Room layout (estimated from photos + video; X = along desk wall, Y = depth)
- Back (desk) wall: plane y = 4.8, x 0..6.4, stone_tile_sculpted, black 10 cm base.
- Left wall: plane x = 0, y 0..4.8, stone_tile_sculpted with wood triangle lattice (12 cm deep members,
  ~8x8 cm section) over it, some triangles filled with moss panels. Lattice from floor to soffit.
- Right wall: convex curved slat wall bulging into the room: arc from (6.4, 4.2) to (6.4, 0.6) with sagitta 0.55 m
  toward -X; vertical oak slats ~4 cm wide, ~2 cm gaps, on black backing. At its base a black-topped curved bench
  plinth (height 0.45, depth 0.35) with oak front.
- Back-right nook: x 4.85..6.4 at y 4.8 has slat panel backing instead of stone; credenza counter x 4.9..6.3,
  depth 0.62, height 0.92, quartz top 3 cm, oak cabinet with open shelves + door + waste flap, black toe kick.
  Two black floating shelves (1.35 x 0.25 m, 4 cm thick) at z 1.55 and 1.88 with ferns, vases, books, small frame.
- Front: y = 0 storefront: black aluminium frames, clear glass with frosted band 0..1.1 m; door (0.95 x 2.3) near
  the left wall (x 0.1..1.05); a slat-clad column at x 5.8..6.4.
- Desks: 3 desks 1.5 x 0.62 x 0.74 against back wall, x 0.0..4.5, each with a flush black power grommet;
  2 chairs per desk (aluminum-group style management chair, black sling, chrome arms, 5-star base).
- Prints: 3 framed 0.75 x 0.75 m (black 2.5 cm frame, white mat), centres x = 0.85, 2.3, 3.75 at z = 1.72.
  Outlet + data plates at z = 1.02 between/under prints.
- Floor: LVP everywhere; grey carpet zone under desks (x 0..~4.7, y ~2.4..4.8) with a curved front edge sweeping
  toward the front-left, black edge strip.
- Ceiling: perimeter soffit (drywall) at z = 2.60, ~0.55 m wide, following the curved right wall; centre field
  acoustic tile at z = 2.92 with a warm LED cove hidden in the soffit lip; 4-6 recessed downlights,
  smoke detector, square ceiling diffuser, round speaker.
- Lighting mood: warm (2700-3000 K) cove glow, downlights, overall soft, slightly warm white balance.
