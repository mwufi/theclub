# S18 library: NOTES

Deliverables (all under /mnt/project-files/sfo_club_sdf/):
- library/README.md: catalogue of every reusable function (signature, frame, params, ids, thumbnail),
  usage recipe, helper table, and the reuse-friction log with its status.
- library/index.html: the gallery (18 assets path traced on a neutral cyclorama + 4 turntable angles each,
  57 materials on swatches) and the demo renders.
- scenes/demo_office.json + modules/demo_office.glsl: a new 4.2 x 3.6 m focus room built only from library
  functions; renders in library/renders/demo_*.png.
- library/tools/: gallery.mjs, render_many.mjs (one compile, many cameras / light rigs), index_html.mjs,
  make_demo_office.mjs, build_lib.mjs (fallback for modules without SDF_NO_ROOM).
- room_check/: room.json previews before/after S18's edits to chair, furniture, woods, backdrop (max diff 1/255).

Costs: gallery assets 4-40 s each at 400x300 48 spp (one Chrome process, one core); the shader for one asset
compiles in ~0.1 s, so the cost is all sampling. Demo room: ~45 s preview at 360 px; path traced at 520 px
40 spp takes tens of minutes per camera on one core, so render cameras in parallel processes.

Known gaps: lighting/decor not in the gallery (decor was a stub when built); BD_FLOOR's hex zone and the
data-plate label (657) still follow room coordinates; the assembler still needs woods before arch.
- The lattice panel's rightmost moss cell (bit 8) is outside the clipped strip end: drop it from the mask (0x092u) next time.
