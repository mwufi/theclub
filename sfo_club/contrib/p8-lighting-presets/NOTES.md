# P8 — lighting presets (lib/lighting.py)

Drop-in replacement for `lib/lighting.py`. Everything that was there is kept with the same signatures;
everything below is added. Tested on `lib/blend/sfo_architecture.blend` (room shell, cameras 4964/4965) and on
a scene with no room hooks (bounds-derived rig).

Preview: `p8_preview.png` (row 1: IMG_4964 photo | before = saved legacy rig | presets; row 2: IMG_4965;
row 3: the five IES profiles on a wall). Single renders in `renders/` (480 px, 48 spp + OIDN, ~35–45 s each).

## Usage
```python
import lighting as L
room = bpy.data.collections["SFO_Room_Shell"]          # or architecture.build_room(), or None for any scene
L.preset_lounge_night_warm(room)                        # current SFO look
L.preset_lounge_night_warm(room, ies_profile="downlight_wide")   # same, photometric IES downlights
L.preset_daylight_overcast(room)                        # cool daytime
L.preset_photo_match_iphone(scene, camera)              # layer on top of any preset (camera/tone/compositor)
L.apply_preset("daylight_overcast", room, camera=cam)   # = preset + photo look in one call
L.clear_lighting()                                      # remove what a preset built (also the legacy SFO_Room_Lighting)
```
Each preset replaces the previous one (`replace=True`), builds into `SFO_Lighting_<preset>` (tagged
`sfo_preset`) and returns a dict of the created objects.

## New API
| function | what |
|---|---|
| `preset_lounge_night_warm(room=None, scene=None, bounds=None, cove_lm_per_m=500, cove_kelvin=2400, downlight_lm=1100, downlight_kelvin=3500, downlight_beam=70, ies_profile=None, downlights=None, fill_watts=15, world_strength=0.03, exterior=None, exposure=1.3, white_balance_k=3800, look, with_fixtures=False, replace=True)` | Same numbers as `apply_room_lighting` (renders match the legacy rig). With `room=None` the cove loop and a ~1.8 m downlight grid come from the scene's mesh bounds (or `bounds=(x0,x1,y0,y1,z0,z1)`) |
| `preset_daylight_overcast(room=None, ..., windows=None, sky_strength=1.0, window_w_per_m2=25, window_kelvin=6800, interior=0.25, cove_kelvin=2700, downlight_kelvin=4000, ies_profile="downlight_medium", fill_watts=10, exposure=0.6, white_balance_k=5600, backdrop=True)` | Overcast gradient sky world + invisible cool area light per window opening (default: the storefront) + interior fixtures dimmed to `interior` + cool lounge backdrop through the glass. Use with auto-exposure |
| `preset_photo_match_iphone(scene, camera, exposure=None, white_balance_k=None, wb_shift_k=300, look="AgX - Medium High Contrast", shadow_lift=0.01, saturation=1.0, vignette=0.22, bloom=0.18, bloom_threshold=0.9, bloom_size=0.55, distortion=-0.008, dispersion=0.003, lens_mm=26, set_camera=True, auto_ev=True, ev_bias=0)` | 26 mm-eq camera (34.6 mm sensor), AgX, WB = preset WB + 300 K, phone-style auto exposure, compositor: bloom → slight barrel/lateral CA → lifted blacks → vignette. Pass `exposure=` to fix EV; any stage = 0 disables it |
| `auto_exposure(scene, key=PHONE_KEY, bias_ev=0)` / `measure_log_luminance(scene)` | 96 px / 8 spp metering render; sets EV so the log-average luminance = `PHONE_KEY` (0.14) |
| `ies_light(location, profile="downlight_wide", lumens=900, kelvin=3000, aim=(0,0,-1), rotation_z=0, radius=0.03, use_spot=True)` | Spot + light-node IES texture with a procedural LM-63 file. Drop-in for `downlight()` |
| `IES_PROFILES`, `ies_candela(profile)`, `ies_text(profile, lumens)` | Profiles `downlight_wide`, `downlight_medium`, `downlight_scallop`, `spot_narrow`, `wallwash` (asymmetric, kicks toward local +X). Custom profile = dict with the same keys. `.ies` files exported here (1000 lm) for other tools |
| `sky_world()`, `window_fill(windows, ...)`, `setup_tone(scene, exposure, white_balance_k, look)` | building blocks |

## Calibration
* IES: Cycles' IES texture returns `file candela × 0.07063` (measured, point and spot, Blender 5.3.1).
  `ies_light` sets energy = 4π / (0.07063 × EFFICACY), so an IES fixture of N lm uses the same lm→W
  convention as every other light in the module. Checked: a 1000 lm `downlight_wide` at 2 m gives a nadir
  pixel of 0.3273 against 0.3282 expected (0.3 %).
* `PHONE_KEY = 0.14`: the hand-tuned night look (+1.3 EV) meters 0.11 (view 4964) and 0.14 (view 4965). The
  furnished photos read a little brighter, but a bare shell has no dark furniture, so 0.14 is used.
  Raise it to ~0.16 once desks and chairs are in.

## Gotchas found
* **Headless bpy aborts (exit 134) on any render with a compositor node tree**, because the default
  compositor device is GPU (no EGL/Vulkan). `setup_render()` and the photo look now set
  `render.compositor_device = "CPU"`. Anyone compositing elsewhere needs the same line.
* Blender 5.x compositor: `scene.compositing_node_group` holds a `CompositorNodeTree` with a Group Output
  "Image" socket; there are no Composite or MixRGB nodes (use `ShaderNodeMix`), and Glare, Blur and Lens
  Distortion options are menu *input sockets* with display-name values ("Bloom", "High").
* Daylight uses area lights, not portals, because diffuse rays don't pass `glass_clear` with caustics off.
* Valid AgX looks here are "AgX - Base Contrast", "AgX - Medium High Contrast" and "AgX - Punchy"
  ("AgX - Medium Contrast" doesn't exist).

## Remaining gaps vs photos (not lighting)
Wall/lattice colours (the lattice is too orange), the missing furniture and the `cam_4964` framing in the blend (it is tighter than
the photo) are the main differences left. Those belong to P1, P2, P4 and the scene assembly.

## Tests
`/opt/bvenv/bin/python test_presets.py OUTDIR legacy,night,night_ies,day,generic --views 4964,4965`
(paths assume the lib copy at /home/claude/work/lib). `ies_demo.py OUT.png` renders the profile strip.
