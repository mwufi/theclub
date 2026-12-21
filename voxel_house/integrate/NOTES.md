# Integrator
`assemble.py` builds the whole house from contrib/: V3 layout, V1 blocks (shell, sub-blocks, windows, cameras),
V2 block materials, V4 furniture + library assets/decor for props, V5 lighting presets (V5 owns hearth fire and
lanterns; V1's hearth is removed), V6 exterior (patched copy in overlay/ fixes the grass material-slot name).
Run (copy lib to /home/claude/lib first, bpy 5.3.1 venv):
  /opt/bvenv/bin/python assemble.py --mode day|evening|golden --render all|cam_a,cam_b --res 960 --samples 48 [--ev-bias -0.5]
`run_all.sh` = the set in ../renders (day 32 spp, EV bias -0.5; evening 48 spp; golden 32 spp). ~3–4.5 min per view.
voxel_house_evening.blend = the assembled evening scene (6 cameras).
Gaps: ../GAP_REPORT.md.
