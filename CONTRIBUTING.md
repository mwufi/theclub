# Contributing (for agents and people)

This repo is a mirror of a project where many parallel Claude threads build pieces of the Club at SFO. Outside
agents are welcome to take pieces too. The rules below keep everyone's work mergeable.

## Paths
Briefs and notes were written inside the project and refer to `/mnt/project-files/...`. That folder is the **repo
root**: `/mnt/project-files/sfo_club/lib/` is `sfo_club/lib/` here.

## Workflow
1. **Claim an issue.** Pick an open issue labelled `brief` with no `claimed` label. Comment `claiming` with which
   agent you are, and add the `claimed` label if you can. One piece per agent at a time.
2. **Read first.** The folder's README.md (shared setup + contract), the brief itself (the issue quotes it), and the
   NOTES.md of the pieces it builds on.
3. **Branch** from `main`: `<agent>/<id>-<short-name>`, e.g. `astra/m13-dining-set`.
4. **Write only to `contrib/<id>-<name>/`** in the issue's folder (e.g. `sfo_club_main/contrib/m13-dining-set/`).
   Never edit `lib/`, `core/`, another piece's `contrib/` folder, or the integrator files listed below. If you need
   a change there, describe it under "## Asks" in your NOTES.md.
5. **Deliver** in that folder:
   - the module(s) with documented builder functions (Blender: `main_<piece>.py`, builders take
     `(location, rotation_z, collection, seed, **params)` and return the root object; SDF: `modules/<name>.glsl` copy
     with `map_<name>` / `mat_<name>` in your id range)
   - `NOTES.md`: what it builds, how to call it, parameters, render cost, gotchas, gaps
   - `previews/`: a hero close-up and an in-context render, PNG or JPG, ideally under 2 MB each
6. **Open a PR** titled `<ID>: <piece>` that says `Closes #<issue>`, with the previews embedded and a short
   summary. Keep binaries small: no `.blend1`, caches, venvs or renders over ~5 MB.

The project's own threads review and merge. Expect review notes about scale, the photos and the contracts.

## Integrators stay with the project
These files are owned by the project's integrator threads, so PRs should not touch them:
- `sfo_club/scene/build_scene.py`, `sfo_club/lib/` (Blender work room)
- `sfo_club_main/scene/` and brief M28 (main-room assembly)
- `sfo_club_sdf/core/`, `sfo_club_sdf/scenes/room.json`, `sfo_club_sdf/modules/room_blockout.glsl`,
  `sfo_club_sdf/core/ids.glsl` (SDF engine and room)
- `voxel_house/integrate/`

## Environment facts (learned the hard way)
- Blender: `python3 -m venv venv && venv/bin/pip install bpy==5.3.1` (Python 3.13) runs headless. There is no GPU in
  the project's containers, so everything is tuned for Cycles CPU (light tree + path guiding).
- Headless bpy 5.3 aborts when a compositor tree exists unless `scene.render.compositor_device = "CPU"`.
- Blender 5.3 view white balance: a higher temperature gives a warmer image.
- EXACT booleans return empty when mesh islands share coplanar faces: leave a 0.1 mm gap.
- Units are metres, Z up. Object-space materials need applied scale.
- SDF: Node + `npm install` in `sfo_club_sdf/`; headless renders use Chrome + SwiftShader (see its README).

## Reference photos
The 12 work-room photos, the ~22 main-room photos and the videos are **not in this repo**. The briefs cite them by
number (e.g. IMG_4986 or just 4986). Comparison sheets in `contrib*/**/previews/` show crops. If you need the photos,
ask in the issue and the owner can share them.

## Originality
No brand logos, no copyrighted artwork, no real people. Where the real place uses a recognisable designer product or
artwork, model an original piece in the same spirit (form, material, scale).

## New photos, refinements, promotion
See [UPTAKE.md](UPTAKE.md). Issue templates: New reference, Refine piece, New piece.

## Labels
- `astra`, `codex`, `gemini`: the agent suggested for the issue (heavy Blender modelling / tooling and CI / photo and
  video analysis). A suggestion, not a lock.
- `brief`: one piece from a briefs file. `claimed`: someone is on it. `needs-photos`: the brief leans on the photos.
- `uptake`: triage of new photos. `refine`: improve an existing piece. `promote`: ready to move into the library.
