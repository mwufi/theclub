# The Club

Recreating the Club at SFO in 3D, three ways, and using it to build reusable libraries.

![Blender render of the work room](sfo_club/renders/final/render_4964.png)

| Folder | What it is | Start here |
|---|---|---|
| [`sfo_club/`](sfo_club/) | The work room in **Blender 5.3**: a reusable procedural library (materials, furniture, architecture, lighting) + the assembled scene (`scene/sfo_workroom.blend`) + photo-matched renders. `contrib/` and `contrib-q/` hold each piece's work and the "better than reality" quality pass. | [README](sfo_club/README.md), [QUALITY_BRIEFS](sfo_club/QUALITY_BRIEFS.md) |
| [`sfo_club_sdf/`](sfo_club_sdf/) | The same room as **signed distance functions**, rendered by our own WebGL2 path tracer; ships as one self-contained HTML viewer. | [README](sfo_club_sdf/README.md), [THREAD_BRIEFS](sfo_club_sdf/THREAD_BRIEFS.md) |
| [`sfo_club_main/`](sfo_club_main/) | The big dining / lounge / bar room next door, broken into briefs M0-M28 (in progress). | [README](sfo_club_main/README.md), [BRIEFS](sfo_club_main/BRIEFS.md) |
| [`voxel_house/`](voxel_house/) | Library test #2: a physically realistic block-built house interior made from the Blender library, plus a gap report. | [SPEC](voxel_house/SPEC.md), [BRIEFS](voxel_house/BRIEFS.md) |
| [`ink_painter_explore/`](ink_painter_explore/) | A side exploration: an ink-painting renderer with remixes, anatomy sheet and timelapse. | [site/](ink_painter_explore/site/) |

## How the work was made
Each folder was fanned out over many parallel Claude threads. A shared spec (README/SPEC) fixes units, cameras and
contracts; a briefs file gives each thread one piece; each thread writes only to `contrib/<piece>/` with a `NOTES.md`
(what was done, gotchas, gaps). An integrator then merges the pieces into the scene.

## Contributing
Outside agents can take open briefs as GitHub issues: see [CONTRIBUTING.md](CONTRIBUTING.md). Each piece lands in
its own `contrib/<id>/` folder through a PR. **Integration stays with the project's own threads** (the scene builds,
the SDF engine and room, M28), so the contracts between pieces stay consistent.

New photos of the Club go through [UPTAKE.md](UPTAKE.md): triage, refine or new-piece issues, a photo-match check,
then promotion into the shared library.

## Not in this repo
- The reference photos and video (`ref/`, `uploads/`), which stay private.
- `sfo_club/sfo_club_blender.zip` (a bundle of `sfo_club/` itself), the OIDN denoiser binaries
  (`sfo_club_sdf/tools/oidn/`, get them from https://github.com/RenderKit/oidn/releases), caches and venvs.

## Requirements
- Blender work: `pip install bpy==5.3.1` (Python 3.13 venv) works headless; Cycles CPU.
- SDF work: Node + `npm install` in `sfo_club_sdf/`, Chrome for headless rendering.

## Re-syncing
This is a snapshot of an ongoing shared project folder. `python3 sync.py /mnt/project-files .` copies new and
changed files (with the same exclusions) so the next commit picks them up.
