# Engine skeletons (UE mannequin and similar)

Clips and weights only play on an EXISTING engine skeleton when the Blender armature carries the engine's own names, hierarchy and
joint axes. A custom skeleton with `L_`/`R_` names does not fit it: renaming changes the names, not the axes and the missing bones.
- **New body on that skeleton**: `skeleton_builder.fit_engine()` reads the engine's FBX itself, moves the joints to the landmarks
  and keeps the axes. No importer is involved. Our own bones (face, ears, cloth) hang below the engine's, never between them.
- **Character already skinned in the engine**: import its FBX with Better FBX **Automatic Bone Orientation OFF** (Unreal joints are
  unoriented, right side mirrored). An auto-oriented import looks fine in Blender but every clip explodes in the engine. Bake the
  import's object scale (often 0.01) into bone/mesh data (`edit_bone.transform`, `mesh.transform`; `transform_apply` may no-op from MCP).
- **First of all** prove the round trip by script: `round_trip(engine_fbx, out_fbx)` or `compare_bones(read_fbx(a)['bones'],
  read_fbx(b)['bones'])` must give 0.00 cm / 0.00 deg. Do the same with the engine's own idle, comparing curves over time.
- `export()` uses `exporter='builtin', opts=ENGINE_OPTS, armature_node='Armature'` by itself when skeleton.py fitted the skeleton; pass them for an imported one: Unreal drops a node with exactly that name, any other
  name becomes a second root bone. `check_engine()` on the exported file too, not only on the armature.
- rig with `aligned=True` IK (joint->joint chain + snap children), IK targets on the hand/foot joints, `seg:` shape
  offsets, explicit spring tip vectors, and finger/hand directions from joints, never from bone tails.
Names are already right here: skip `rename()` and use `check()`.

## Rig lessons
- Feet and toes keep the engine's axes even when the ankle is higher or lower, or the sole tilts. Limbs turn the shortest way.
- The hand needs two directions (to the middle finger, across the knuckles), or the fingers curl sideways: ask for finger landmarks.
- Pass `SIDE_TOKENS[engine]` from `engine_skeletons.py` to `analyze()` / `draft_rig_config()`; detection alone misreads `_l`/`_r` and Left/Right.
- Disconnected limb segments (gap between lower bone tail and hand/foot head, common on UE skeletons): IK
  `target_pivot='tail:<lower bone>'` + `end_mode='rotation'`, or the hand/foot slides off when the wrist turns.
- Engine IK bones (`ik_foot_*`, `ik_hand_*`) are exported but stay at rest unless the project uses them.
- Hand poses give the WRIST point; offset along the forearm to the joint if the skeleton needs it.
- Fewer bones than the mannequin: retarget in the engine (IK Rig, Humanoid Avatar, BoneMap). The clips then play, the skeleton asset is not shared.

## Names
- Custom skeletons are built with lowercase words and `L_`/`R_` in front (`L_upperarm`, `spine`), because side detection reads that without
  mistakes: `_l`/`_r` at the end and capital Left/Right are also found inside other names. The engine's names come last, in `finish_skeleton()`.
- After that always pass `SIDE_TOKENS[engine]`.
