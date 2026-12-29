# Clip and file lessons (read when a number or a frame looks wrong)

- Root motion: check leg reach (calf tail vs IK foot target gap) on every frame. Longer travel needs earlier back-foot steps or a hop.
- 'eo' (elastic) keys: Blender's default amplitude 0.8 is absolute, so unchanged channels bounced +-0.8; the framework
  now writes amplitude 0 (bounce proportional to the change). Re-check old characters' 'eo' clips after updating.
- Pops (one-frame speed steps): measure the largest frame-to-frame change of each bone's local rotation speed
  (idles ~0.2 deg/frame, strikes < ~5). Causes found: (1) springs whose simulated tip ran past max_deg and flipped -
  the tip is now clamped too, but reaching the stop still halts it, so set max_deg ABOVE the natural lag (~ speed x
  2 x damping / (2 pi freq)); (2) head/jaw springs at full weight on strikes - keep them light (~0.1); (3) giant
  characters: strike with the neck/head, not the whole column (head speed ~40-50 m/s at 40 m is already violent).
  `interpolation=` is now applied before the spring bake too (it used to leave spring controls with the old easing).

## FBX files
- `verify()` re-imports with Blender's own FBX importer in a temporary scene - never call the Better FBX IMPORTER over
  MCP (it can error or close Blender). Cheap outside check: binary header version (7400 = FBX 2014/2015, 7500 = Better
  FBX `FBX201800`) and no `CTRL_/MCH_/SNAP_/WGT_/GM_/ANIM_` names in the file bytes.
