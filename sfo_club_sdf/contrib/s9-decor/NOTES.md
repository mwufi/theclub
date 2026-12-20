# S9 decor: plants, shelf dressing, props  (modules/decor.glsl, ids 700-799 + 1000-1099)

Work in progress. A first working version is published; details and previews follow.

- Shelf dressing sits on S7's shelves (tops z 1.82 / 2.34, slat face x 6.161, y 6.635 -> ~5.30).
- Props positions are back-projected from IMG_4964 through its solved camera.
- Test scenes: `decor_test.json` (full room + close-up cameras s9_*), `decor_mini.json` (woods + blockout +
  furniture + decor + lighting, faster to compile). Previews need `--exposure -1.5` with the current lighting rig.
