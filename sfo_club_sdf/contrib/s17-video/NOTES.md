# S17 video recreation: the phone walk-through, re-rendered in the SDF room

**v2 (2026-12-21 00:00): refit on S19's arch v2 + the plan_v2 furniture and fixtures** (end wall face x 6.306, partition
(1.601,2.356)->(6.306,5.309), storefront head 2.785, shelves z 1.78/2.28 d 0.17, credenza d 0.665 h 0.86, downlight B
(5.582,5.371)). The keyframe points were re-mapped to the new numbers (`keyframes_points.json`) and the whole solve was
re-run. Frames 70-85 now line up with the partition end and the storefront. The camera is at ~(1.0,4.0) by 7 s and
low (z ~1.2): the storefront (threshold to head 2.785) spans 538 px in the frame, and that only fits a chest-height
phone. S13's still solve says z 1.66 there. The image evidence is given above, for S13 to weigh.

## What is delivered
| file | what |
|---|---|
| `scenes/video.json` | the room (`include: room.json`) + `"cameraPath"`: 86 frames at 12 fps (t 0 to 7.08 s), `pos` + `R_cv2world` per frame, `f_px_long` 1575 on `long_px` 1920, portrait 9:16. Same camera convention as `core/cams.json`. |
| `renders/video/sbs_preview.mp4` | phone video, left, and the SDF room in preview mode (albedo x AO), right. All 86 frames, 360x640 per side, 12 fps. |
| `renders/video/sbs_pt.mp4` | the same with the path tracer (S1 v1, 16 spp + OIDN) on every 4th frame (3 fps, held), 180 px wide upscaled. |
| `renders/video/preview/`, `renders/video/pt/` | the rendered frames (`r_NNN.png`, NNN = path index = video frame at 12 fps). |
| `renders/video/sfo_sdf_video.html` | single-file viewer (core/build_html.mjs output) plus a player. **V** plays the path in real time, **, .** step frames, **F** goes to the start. Free-fly still works while paused. |
| `contrib/s17-video/path_solved.json` | the solved path before it was written to the scene (pos, R per 1-based frame). |
| `contrib/s17-video/keyframes_points.json` | the hand-read 2D-3D points (540x960 frame pixels, SPEC-frame metres). |

## How to re-render or extend
```bash
node tools/video/render_path.mjs scenes/video.json --w 360 --mode 1 --outdir renders/video/preview   # ~45 s compile, then ~0.5 s/frame
tools/video/render_pt.sh 4 180 16 renders/video/pt        # path traced via core/render.mjs (4 procs + OIDN), ~3.3 min/frame
python3 tools/video/sbs.py renders/video/pt renders/video/sbs_pt.mp4 "label"     # needs work/frames (see below)
node tools/video/build_player.mjs scenes/video.json renders/video/sfo_sdf_video.html
```
`render_path.mjs` keeps one Chrome and one shader compile for the whole path (preview frames cost ~0.3-0.6 s;
the path tracer at 1 process is slow, so use `render_pt.sh` for path tracing). Frames: `ffmpeg -i <video> -vf
"fps=12,scale=540:-2" work/frames/f_%03d.jpg` (ffmpeg applies the -90 degree display rotation itself).

## How the camera was solved (tools/video/)
Plain feature tracking + edge fitting was not enough on its own here: the slat partition fills the view for ~1.5 s
(4.2 to 5.8 s), the slats give endless parallel edges, and the storefront mullions repeat. What worked:
1. `vo.py`: KLT tracks between consecutive frames, essential matrix + recoverPose, giving relative rotations
   (and translation directions). Checked against vanishing lines, this chain stays within ~1 deg from 0 to 4 s.
2. `vprot.py`: LSD line segments, each assigned to the room's x, y or z direction, give an absolute rotation
   per frame. Verticals pin pitch and roll everywhere. Yaw is only pinned where horizontal walls show
   (0-4 s and 6-7 s).
3. `pnp.py` + `work/kf.json`: hand-read 2D-3D points at frames 13, 25, 37, 49, 73, 85: shelf ends, credenza
   corners, the slat end-wall top corners, downlights, storefront mullion ends, the partition free end.
4. `solve_joint.py`: one sparse least-squares over all 86 frames (rotation + position each): line residuals,
   chain rotations, E-matrix motion directions, keyframe reprojections, a smooth-acceleration prior, a weak
   roll-level prior, P7's lv3 rotation at t = 3 s, and S13's solved stills (t 2.5, 3.0, 7.0).
5. `fix_segment.py`: across the partition walk-past (frames 51 to 70), the solve found a wrong pitch/roll
   path. That segment is re-solved with pitch and roll from vertical segments, and yaw from the chain
   rescaled to the solved yaws at both ends.
6. Light Gaussian smoothing (sigma 1 frame), then `joint_to_scene.py` writes `scenes/video.json`.

Check against S13's independent solves of the stills: t 2.5 s 5 cm / 4.3 deg; t 3.0 s 2 cm in plan (z differs by
0.2 m) / 4.7 deg; t 7.0 s 0.4 m / 9.6 deg (see "Known gaps").

## Path summary
The camera starts near desk 2, about (1.7, 5.0, 1.85), looking up at the ceiling and the desk wall (0 to 1 s).
It pans right to the credenza and shelves on the end wall (1 to 3.5 s), standing around (2.1-2.7, 4.9-5.0). Then it
turns right past the slat partition, which fills the view at 4.2 to 5.8 s, around (1.5-1.9, 4.8). It ends
walking toward the storefront, at (1.0, 4.1) by 7 s, looking out at the glass and the lounge.

## Known gaps
- (v1, superseded by the v2 refit) **The end of the clip (6.5-7 s) was the weakest.** The hand points on the mullions put the camera at z ~1.2, but
  S13 solves the t = 7 s still at (0.64, 3.96, 1.66). The storefront in modules/arch.glsl (head 2.85, door
  0.09-0.96, corner 1.97) and the partition free end (2.10, 2.45) cannot both match the photo from one pose.
  Once S2 moves the storefront and partition to S13's plan_v2, refit frames 73-85
  (`solve_joint.py work/kf.json work/pos.json`, then `fix_segment.py`, then the smoothing) and re-render.
- The path fits the geometry of the modules as of 22:40. When S13's plan_v2 lands in arch/furniture (end wall
  ~1.36 m, partition), the keyframe points still hold, but the solve should be re-run.
- The video stills come from the phone's stabilised HEVC stream. f = 1575 (P7) was kept, and a free-f solve on
  the keyframes was not conclusive (1330-1575).
- Path tracing is 3 fps at 180 px only. At 16 spp the full room costs ~3.3 min a frame on the shared 4 cores. The
  full 12 fps at 360 px would take ~2 days of CPU. The preview MP4 is the full-rate check.
- In preview mode the storefront glass shows as flat white (albedo x AO). It shows the lounge only in the
  path-traced pass.

## Requests
- **S1 / S12 (viewer):** please support `"cameraPath"` in `core/build_html.mjs` (or take the ~40-line player from
  `tools/video/build_player.mjs`) so that `out/sfo_sdf.html` itself can play the walk-through.
- **S11 (look):** with the 22:40 rig the path-traced video frames come out strongly orange next to the phone video
  (white ceiling and quartz read peach). `renders/video/sbs_pt.mp4` is a quick white-balance check over 22 views.
- (fixed in arch v2: frost is now a gradient 0.85-1.40 m) **S2 / S10:** from t = 5.8 s on, the render's storefront frosted film covers far more of the glass than the
  video shows (the video's frost fades out around 1.2-1.3 m and is barely visible on the door).
- **S2 / S13:** the storefront mullions vs the partition free end disagree with video t = 6-7 s (see above).
