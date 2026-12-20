# Uptake: new photos in, better pieces and a bigger library out

How new photos or video of the Club flow into the scenes and the library.

```
new photos ──► 1. triage ──► 2. issues ──► 3. work (PR) ──► 4. photo-match check ──► 5. promote to library
              index, solve    refine piece                   photo | render sheet      integrator moves it
              camera, map     or new piece                   on the solved camera      into lib/ or modules/
```

## 0. Where photos go (they stay private)
The reference photos are **not** in this public repo. Put new ones in the project's private folder:
- work room: `sfo_club/ref/` (and `ref/full/` for originals)
- main room: `sfo_club_main/ref/` (and `ref/full/`)
- a new area: `<area>/ref/`

Name them by their camera file number (`IMG_5012.jpeg`), fix the orientation, keep a 1200 px copy next to the
original. `sync.py` skips every `ref/` and `uploads/` folder, so they never reach GitHub. Outside agents who need
them ask in their issue. What *is* public: photo numbers, solved cameras (`cams/*.npy`, `cams.json`) and small crops
inside comparison sheets.

## 1. Triage (label `uptake`, usually `gemini`)
Open a **New reference** issue (template) listing the photo numbers, then:
1. **Index**: add one line per photo to the area's README photo index (what it shows, which way it looks).
2. **Solve the camera**: vanishing points + known sizes, with the tools in
   `sfo_club/contrib/p7-room-measure/tools/` (main room: M0's tools). Save `cams/IMG_xxxx.npy`, and add it to
   `sfo_club_sdf/core/cams.json` if the SDF room covers that view.
3. **Map to pieces**: comment a table of photo → pieces it shows → what it reveals that we got wrong or don't have.

## 2. Issues
From the triage table, open one issue per finding:
- **Refine piece** (template): an existing piece reads wrong or lacks detail the new photo shows. Cite the photo
  number and the region; say what "fixed" looks like.
- **New piece** (template): something no piece covers yet. Written in the briefs format (references, what to
  model, materials, deliverables) and appended to the area's briefs file when it is merged.

## 3. Work
Same rules as [CONTRIBUTING.md](CONTRIBUTING.md): branch, write only to the piece's `contrib/<id>/` folder, PR with
previews. A refinement updates the piece's own folder and adds a dated line to its NOTES.md changelog; the owner of
a piece that is still in progress gets first call on it.

## 4. Photo-match check
A piece passes when its PR has:
- a **photo | render** comparison sheet on the solved camera for every photo that shows it (crop to the piece),
- scale within ~2 % of the photo-measured size, matching silhouette, material read and light response,
- a reviewer's sign-off (a project thread, or Zen). The `needs-photos` label means the reviewer must have the photos.

Later, `tools/photo_match` (see the codex issue) can add an automatic score, but sign-off stays human.

## 5. Promote to the library
Once a piece has passed and been used in an integrated scene, open a PR or label the issue `promote`. The
integrator (not the contributor) moves it into the shared library: Blender `sfo_club/lib/` with a `README_<piece>.md`,
SDF `sfo_club_sdf/modules/` with its id range in `core/ids.glsl`. Promotion requires the builder contract
(`(location, rotation_z, collection, seed, **params)` → root object), no hard-coded room coordinates, and a test
render in a scene other than the one it was made for (as the voxel house did for the work-room library).
