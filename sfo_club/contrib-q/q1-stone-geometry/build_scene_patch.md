# build_scene.py changes for Q1 (apply by hand; the shared file has moved on since)

1. Argument (next to the other add_argument lines):
```python
ap.add_argument("--stone-geo", type=int, default=1, help="1 = real carved tile geometry (stone_wall.py, Q1)")
```
2. Replace the `if args.disp:` block that calls `MAT.stone_tile_true_displacement(...)` with:
```python
if args.stone_geo:   # Q1: every tile a real carved mesh, GN-instanced, real joints + grout
    import stone_wall as SW
    SW.build_room_stone_walls(R)
elif args.disp:      # old path: bump + true displacement on flat walls
    for wn in ("arch.wall_back", "arch.wall_left"):
        MAT.stone_tile_true_displacement(bpy.data.objects[wn], pixel_size=args.disp, depth_scale=0.7)
```
3. Optional camera in LOOKAT (stone at ~0.5 m above the middle desk):
```python
    "stone_close": ((2.62, 6.16, 1.52), (3.10, 6.64, 1.42), 24.0),
```
