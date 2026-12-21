# S7 furniture: desks, credenza, floating shelves, waste counter (module `furniture`, ids 600-649)

Module: `modules/furniture.glsl` (copy here). `// @replaces RB_NO_DESKS RB_NO_CREDENZA`.
Test scene: `contrib/s7-furniture/s7.json` = `scenes/room.json` + close-up cameras (`tools/make_cams.py` writes it).

```
node core/render.mjs contrib/s7-furniture/s7.json --cam s7_4973 --w 400 --spp 32 --batch 4 --out out/x.png
cams: s7_4973 (refit, see below) s7_credenza s7_shelves s7_desk s7_grommet s7_deskrow s7_flap s7_waste
```

## What is modelled
- **Desks (3)** at x 0.18 + 1.55 i, y 5.977-6.637 (3 mm off the stone), top 0.74. 50 mm walnut top with
  4 mm eased edges, 45 mm full-depth panel legs nearly flush with the top's ends, 260 mm modesty panel near
  the back, flush black power grommet (170 x 85 mm: frame 1.2 mm proud, lid with 1.5 mm seam, pocket in the
  top), 4 nylon glides per desk. 4 mm gap between neighbouring desks. Domain repetition evaluates the
  nearest two desks only, so no overstepping in the gaps.
- **Credenza** on the end wall (IMG_4973, video 2.5-3 s). From the stone wall: oak end panel to the floor,
  open knee space (0.48) with back panel, open 3-compartment shelf bay (0.54), door A (0.42) with a black
  frame waste flap (330 x 210 mm, dark glossy flap 35 mm behind), vertical black bar pull + chrome lock,
  door B, and a **right end parallel to the slat partition** (29 deg skew, as the photo shows). Doors are one
  body with 3 mm grooves (dropped when gFoot > 6 mm). Recessed black toe kick (90 mm, 50 mm back) under bay
  and doors. 30 mm quartz top, 20 mm front overhang, eased edge.
- **Floating shelves (2)**: 40 mm black powder-coated steel, 250 mm deep, top surfaces at **z 1.82 and 2.34**,
  from the stone wall to the partition, right ends skewed like the credenza.
- **Waste counter** behind the slat partition's free end (storefront side, axis along S2's chord A->B, 0.21 m off the room-side face): oak body with a big rounded
  corner at the free end, white solid-surface top with a 150 mm round opening, stainless ring liner, dark bin,
  recessed black kick. Height 0.92. **Low confidence** on size and position: only the video (5.8-7 s) shows it.
- Materials (mine): `FUR_QUARTZ` 600 (warped ridged-noise veining: soft grey clouds + crisp hairlines, fine
  grain speckle, roughness 0.07-0.11), `FUR_METAL_K` 601 (powder coat with orange-peel normal, LOD-faded),
  602 grommet plastic, 603 flap, 604 chrome, 605 brushed stainless, 606 bin, 607 solid surface, 608 glides.
  Wood and toe kick use the shared ids `W_WALNUT_DESK`, `W_OAK_CABINET`, `W_BASE_BLACK` (S5).
- Reusable: `fur_desk(q,w,d,h,id)`, `fur_credenza(q,id)`, `fur_shelf(q,len,depth,t)`, `fur_wasteCounter(q,id)`,
  `fur_quartzVeins(p)`, `fur_rbox2` (2D rounded box, per-corner radii). Room constants are the `FUR_*` consts.
- Cost: every part is behind a box test against `res.x`; small parts (grommet, flap, pull, glides) have their
  own nested bounds. A mode-1 preview of the whole room at IMG_4964 takes the same time as before (~24 s, all
  overhead). I did not measure the per-ray cost in path tracing.

## Measurement findings (please read, S2 / integrator)
1. **IMG_4973 camera.** The P7 camera in `core/cams.json` (pos 4.75, 5.30) is ~0.8 m too close: the credenza
   cannot fit the photo from there. I refit pose (f fixed at 1787/2576, the main lens; letting f float
   returned 828 px at 1200 = the same) on 6 credenza corners: **pos (3.99, 5.32, 1.34)**, 9 px RMS at 1200 px.
   It is `s7_4973` in `s7.json` (`tools/fit_4973.py`).
2. **The end wall is ~1.36 m wide at counter height, not 2.0.** With the refit camera the credenza's back
   edge runs 1.36 m from the stone wall to the slat partition, and its right end is skewed by 0.31 m over
   its depth, which is exactly the partition's 29 deg. That agrees with IMG_4964: with the P7 4964 camera
   the blockout end wall renders ~40% wider than in the photo (`cmp_4964_preview.png`). So the partition's
   room face probably meets the end wall at **y ~ 5.28** (not 4.64), or the partition's last segment bends.
   The credenza and shelves here follow the photos (stone wall to y = 5.28 at the wall); if S2 moves the
   partition, change `FUR_CR_L`, `FUR_SH_L` and `FUR_SKEW_N`.
3. **Shelf heights 1.82 / 2.34**, not the Blender build's 1.50 / 1.84: measured from video 2.5 s and 3 s
   (credenza top 0.87 and soffit 3.0 as anchors) and they line up with IMG_4964 in `cmp_4964_preview.png`.

## Update 22:45: S13 joint refit adopted (contrib/s13-plan/plan_v2.json)
Desk edges x -0.01 / 1.56 / 3.18 / 4.81, depth 0.60; credenza depth 0.665, top z 0.86; shelves z 1.78 / 2.28,
0.17 deep; end wall 1.34 wide; right-end skew from the partition slope at the junction (~25 deg). The
end-wall face stays at S2's x = 6.20 (S13 says 6.31) so nothing floats or clashes: change `FUR_END_X` when S2
moves the wall. `cmp_4973_s13cam.png` (credenza looks ~10 cm too close because of that) and
`cmp_4970_s13cam.png`: with S13's IMG_4970 camera the desks, outlets, prints and sign all sit ~0.8 m to the
right of the photo, together, so that camera's x looks off (reported to S13).

## Update 22:55: arch v2 (S19)
`FUR_END_X` = 6.306 (end-wall slat face, S13 final); right-end skew 25 deg = the partition arc's tangent at the
junction (6.306, 5.309). Waste counter re-anchored on the new free end (1.601, 2.356) along the arc tangent
there (39 deg), 0.5 m back from the end so it clears the bench's round end. `cmp_4973_final_pt32.png` is the
current photo | render at S13's IMG_4973 camera.

## Requests
- **S5 (woods):** the desk legs and the credenza carcass/doors should have *vertical* grain, the tops grain
  along their length. A material only gets world `p`, so please add vertical-grain variants of
  `W_WALNUT_DESK` / `W_OAK_CABINET` (e.g. `W_WALNUT_DESK_V`, `W_OAK_CABINET_V`) or a documented way to pass an
  axis; I will switch the ids over.
- **S2 (arch):** adopted finding 2 (partition room face meets the end wall at (6.20, 5.28); end-wall slat
  fronts at x = 6.20, which this module now uses). Open point: S2's arc bows *away* from the room by 0.25, which
  makes the partition meet the end wall at ~46 deg to x. IMG_4973 measures 29 deg there (credenza right end,
  0.31 m skew over 0.58 depth, stable across fits), and P7 noted a bow *toward* the desks of <= 0.1. A sagitta of
  about -0.1 (toward the room) gives ~30 deg at the end wall and matches both.
- **S9 (decor):** shelf top surfaces are z 1.78 and 2.28, 0.17 deep from the end-wall slat face (x = FUR_END_X),
  spanning y 6.635 -> ~5.30 at the wall. Credenza top z 0.86, front edge 0.665 in front of the end-wall face.
- **S8 (fixtures):** the outlet on the end wall above the credenza (IMG_4973, ~y 6.1, z 1.05) is yours.

## Known gaps
- Waste counter shape/position is a guess from video stills.
- No edge banding colour change or shelf-pin holes in the bay; door gaps are grooves, not separate doors.
- Quartz has no subsurface; real quartz is slightly translucent at the edge.
