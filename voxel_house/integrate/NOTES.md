# Integrator (this thread)
`assemble.py` builds the house from whatever is in contrib/: V3 layout (else a 14x10 stand-in), V1 blocks.build_layout
(else a face-culling stand-in), V2 block_materials.get (else library stand-ins), V4 furniture.build then assets.build for
props, V5 preset_voxel_<mode>(scene, layout) (else sun/sky + point lights), V6 build_exterior(layout). Gaps it hits are
written to out/gaps.json.
Run: `/opt/bvenv/bin/python assemble.py --render all --mode day|evening|golden --res 960 --samples 48`

## Early observations (stand-in, before any piece landed)
- No brick, clay tile, hearth/firebox, packed earth materials.
- quartz_white veining is sized for a counter; on a 1 m block wall it reads as blobby marble.
- No grid/voxel builder; no sun + physical sky preset; no fire, candle or lantern light.
- Interior daylight needs ~+6 EV over defaults; auto_exposure clamps at 6 EV (raise clamp for bright-exterior/dark-interior).
