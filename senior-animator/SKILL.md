---
name: senior-animator
description: Rig, skin, animate, review and export characters, creatures, pets and props in Blender with Blender MCP. Takes a finished mesh (senior-modeler handoff or any model) and owns everything after it, so use for "rig this", skeleton, skin weights, twist bones, face rig, blink, pose test, sockets, LOD bones, control rig and clips. Builds a custom skeleton or fits an engine's own, such as the UE5 mannequin, with exact names and axes. Analyze any skeleton, facing axis and bone naming. Build FK/IK control rigs with space switches, custom shapes and a sidebar without changing the game skeleton. Author pose-to-pose clips with spring follow-through and collision-aware secondary motion. Check loop seams, ground contact and self-intersection, then review contact sheets and a labelled reel. Export skeletal mesh and per-clip deform-only FBX for Unreal 5, Unreal 4, Unity, Godot or Generic. Share clip events with the VFX and sound artists.
---

# Senior Animator - mesh -> skeleton + weights + face -> controls -> clips -> review -> QA -> export

Generic libraries in `scripts/`, thin per-character data in `assets/<slug>/`. **Never put character specifics in a
library or in `reference/`.** A library change must keep every character in `assets/` building (re-run and QA).
`reference/` is genre/style and body-type knowledge only; per-character notes live with the character.

```
senior-animator/
  SKILL.md
  scripts/                       generic libraries - work for any skeleton
    inspect_character.py         inspect() dump, analyze() facing/sides/archetype/chains, draft_rig_config(), snapshot()
    run.py                       runs any of these scripts without MCP, in a headless Blender
    skeleton_builder.py          read_handoff(), biped() + build_skeleton(), fit_engine() + check_engine(), round_trip(), twists, LOD strip lists
    skin_weights.py              skin_rigid() / skin_auto() / skin_parts() rules, check(), pose_sheet(), make_lod()
    face_rig.py                  small and full face set: bones, weights, poses, check_face() (does the blink close?), face_sheet()
    engine_skeletons.py          engine bone lists + name table: rename(), add_helpers(), check(), SIDE_TOKENS
    rig_builder.py               build_rig(CFG): character-relative controls for any facing, FK/IK, spaces, shapes, panel
    anim_framework.py            configure(), Anim, @clip, springs + colliders + follow, world-space targets, hooks, QA
    anim_review_camera.py        setup() (hides other preview rigs), set_view(), contact_sheet(), playblast(),
                                 reel() (all clips in one labelled video), teardown()
    fbx_export.py                export() SK + per-clip (Better FBX if enabled, else Blender FBX), verify()
  templates/new_character/       skeleton.py / rig_config.py / clips.py / export.py / reel.py starters (or draft_rig_config for the rig)
  assets/<slug>/                 one folder per character = ALL of its working files (git-ignored): skeleton.py, rig_config.py,
                                 clips.py, export.py, reel.py, notes.md (+ handoff_from_modeler.json/.md), renders/
                                 (contact sheets, playblasts, reel), export/ (SK_<Char>.fbx + <Clip>.fbx) and the working .blend
  reference/styles/              genre guides - timing, posing, secondary ranges, pitfalls per style:
    stylized.md                  stylized game action (hero shooter / MOBA / ARPG) - the default
    realistic.md                 grounded / mocap-adjacent / souls-like
    cartoon.md                   toon, squash & stretch, cute pets, mascots
    anime.md                     anime action: snap into held poses, flowing hair/cloth
  reference/archetypes.md        body-type lessons: armed/unarmed biped, quadruped, flyer, hair/cloth, faces
  reference/engine_skeletons.md  fitting and sharing an engine's skeleton, names, helpers, export for it
  reference/clip_lessons.md      pops, elastic keys, root motion reach, FBX checks
```
## Running scripts (portable - no hard-coded paths)
`<skill>` = the folder that holds this SKILL.md. Start a character by copying `templates/new_character/` to
`<skill>/assets/<slug>/` (or let `draft_rig_config()` write `assets/<slug>/rig_config.py`). Run every script through
MCP `execute_blender_code` with its own path as `__file__` (`result` must be a dict):
`p = r"<skill>\assets\<slug>\clips.py"; g = {'__file__': p, 'ONLY': [...]}; exec(open(p).read(), g); result = {'built': g['BUILT']}`
The scripts derive `HERE` (the character folder) and `SKILL` from `__file__` and load libraries from
`<skill>/scripts/`. One-off library calls: `p = r"<skill>\scripts\inspect_character.py"; ic = {'__file__': p};
exec(open(p).read(), ic)`. All outputs land in the character folder: `renders/` and `export/`. Save the working
.blend as `assets/<slug>/<Char>_anim.blend` (no MCP: the first lines of `scripts/run.py` show the headless call) (Save As - never overwrite the file the user or the modeler handed you).

## 0. Existing engine skeletons (UE mannequin and similar) - read `reference/engine_skeletons.md` first
An L_/R_ skeleton that `rename()` turned into engine names only has the names: it retargets, but never shares the mannequin's skeleton
asset or its clips. For that, fit the engine's own skeleton (`ENGINE_FBX` in skeleton.py), and prove the round trip before anything else.
A character already skinned in the engine: import it with Automatic Bone Orientation OFF, never re-orient a joint.

## 1. Analyze the model (never assume)
- Characters built by the **senior-modeler** skill (a sibling skill folder) arrive as `assets/<slug>/handoff_from_modeler.json` (+ `.md`):
  mesh parts in the bind pose facing -Y, measured joints, stiff and loose parts, face numbers. Read it first. Older ones only have
  the `.md` and a finished `<Name>_SK`: skip section 2.
- A bare mesh from anywhere else: measure the joints yourself (middle of the limb, left side) and go to section 2. A character
  that is already skinned: analyze() + snapshot(), then section 3.
- `get_objects_summary` / `get_blendfile_summary_path_info`; save an unsaved file to a NEW path, never overwrite blindly.
- `inspect_character.analyze(ARM, MESH)` gives, from geometry + hierarchy (not names):
  - `facing` ('-Y' / '+Y' / '-X' / '+X' + confidence): mass of the lowest joint of each leg chain (ball/toe when present -
    a foot bone alone can read its heel), head ahead of the body; the left/right mirror plane can pick the axis, and
    confidence is halved when it disagrees. Confidence < 1 (or a disagreement with the handoff) means check the
    snapshot and set `CFG['facing']` by hand.
  - `side_tokens`: the left/right naming tokens found from geometrically mirrored bones (L_/R_, lf_/rt_, .L/.R, Left...).
  - `height`, `ground`, `archetype` (biped / quadruped / winged / other-hover), `ground_limbs` (IK candidates),
    `spring_candidates` (hair, skirts, tails, ears, cloth, armor flaps...), `props` (weapon/prop bones), `fingers`.
  - Use **% of height** for every distance you author (stride, crouch, jump) - characters range from 1 to 60 units.
- `snapshot(MESH, dir)` and LOOK. Confirm the archetype, what each unweighted/odd bone is, and what the weapon/props are.
  Ask the user only for genuinely open choices (weapon grip, combat style, in-place vs root motion, clip interpretations).
- **Pick the style (ask before authoring any clip).** If the request already names a style, map it with the table
  below and confirm it in one line. Otherwise ask the user with `AskUserQuestion` (header "Anim style"), offering:
  | Option | Means | Guide |
  |---|---|---|
  | Stylized (Recommended) | game action: pushed poses, held hangs, punchy hits (Overwatch/League/Hades) | `styles/stylized.md` |
  | Realistic | grounded, close to mocap, physics-driven weight (Souls-like, tactical) | `styles/realistic.md` |
  | Cartoon | squash & stretch, elastic overshoot, cute/mascot appeal | `styles/cartoon.md` |
  | Anime | snap into held poses, flowing hair/cloth (Genshin, arena fighters) | `styles/anime.md` |
  Words to match: stylized/punchy/hero/MOBA -> Stylized; realistic/grounded/mocap/Souls -> Realistic;
  cartoony/toon/cute/bouncy/Pixar -> Cartoon; anime/cel-shaded/sakuga/on twos -> Anime.
  "Other" answers or mixes (e.g. "realistic weight, anime hair"): take timing/posing from one guide and secondary from
  the other, and state the split. Then read the chosen guide(s) + `reference/archetypes.md` and record the style in
  `assets/<slug>/notes.md`.
- **Pick the engine (ask before building the rig; renaming later breaks it).** If the request or the handoff names one,
  confirm it in one line (plain "Unreal" = Unreal 5). Otherwise ask with `AskUserQuestion` (header "Engine"), offering
  Unreal 5, Unreal 4, Unity, Godot. "Other" or no engine = `Generic` (the character keeps its own names). Record it in
  `assets/<slug>/notes.md`.

## 2. Skeleton, weights and face - `assets/<slug>/skeleton.py`
Decide before building; ask what the request does not answer (AskUserQuestion), changing it later means doing everything after it again:
- **Skeleton**: the engine's own (Unreal with the mannequin's animations, retargets, shared AnimBP: `ENGINE_FBX`) or custom, fitted to the body.
- **Bone budget**: a number for each kind (crowd enemy, hero, boss) at the project's level. Everyone of one kind shares names,
  hierarchy and face poses, so clips can be shared.
- **Face set** whenever there is a face: `small` for crowds (jaw, 2 eyes, 2 upper lids, 2 brows, 2 mouth corners), `full` for heroes and
  bosses seen close, plus nose or ears when they are big. "No face bones" needs the user's yes: such a character cannot even blink.
- **Extra bones**: hair, cloth, ears, tail, wings, visors come from the handoff's `loose`, `chains` and `pivots` by themselves. A `parent` nobody
  gave is guessed (`REPORT['guessed']`, read it). A handoff without body joints builds an animal, machine or prop from its chains and pivots.

Then `skeleton.py` (template) in a .blend of your own: it loads the mesh (the modeler's file stays untouched), builds, skins, checks, makes the
pictures and gives the bones the engine's names. `REPORT['ok']` must be True.
- **The mesh changed after the rig?** Run it again: with controls in the file it only swaps the skin; controls, clips and skeleton stay. It says
  which joints moved. `FORCE=True` builds the skeleton anew and deletes the controls.
- **Can this mesh bend? Look first**: wire at every joint, eyes, lids, lips. Missing rings, eyes welded to the lids, no gap between the lips
  or no inside of the mouth: `send_back(slug, [...])` writes the list for the modeler. Do not hide it with weights.
- Custom: `biped()` + `build_skeleton()`; it pre-bends knees and elbows 2.5 %, or IK buckles sideways. Stiff one-piece limbs get 1 segment.
- Weights: one rule for each part. The handoff's `rigid`, `clothes` and `loose` become rules, the body is split by its part names or by the vertex
  groups `region_arm`, `region_hand`, `region_leg`, `region_foot`, `region_head` (no others; the rest is trunk). Own rules go in `RULES`. `chain()` changes from bone to bone across the
  joint's rings and shares with twist bones; clothes use the rule of the skin below them, or it pokes through. `skin_auto()` (heat)
  only for one closed mesh; read `failed`. Armour fused to skin stretches at the joint: test a bend early and ask for it as its own part.
- `check(budget=)`: every point weighted, sums 1, at most 4 bones a point. `check_engine()`: names, parents, axes, mirrored sides.
- `pose_sheet()` and `face_sheet()` (views front, front3q, left, right, back, low) and LOOK, at the armpits, hips, thumb, **back, underside**, inside of the mouth. `check_face()` must say
  the eyeball is gone in a blink. Stretch numbers only say where to look.
- **Sockets sit on bones** (hands, back, head). FBX sockets only work on static meshes: `unreal_socket()` gives place and turn for a script.
- **LODs**: `strip_list()` names the bones to remove: face from LOD1; jaw, fingers, twist and loose parts from LOD2; never hands, feet or a bone with a socket.
  The engine removes them (Unreal: LOD bones to remove), or `make_lod()` builds the mesh with the weights moved up.

## 3. Control rig - `assets/<slug>/rig_config.py`
- **Engine names first** (`scripts/engine_skeletons.py`, loaded like any library as `eng`). `skeleton.py` has already done it; a skeleton from
  elsewhere needs `eng['rename'](ARM, ENGINE)` now. Not for `Generic` or skeletons that came from the engine. Then
  `analyze(ARM, MESH, eng['SIDE_TOKENS'][ENGINE])` ->
  `draft_rig_config(ARM, MESH, path, slug, eng['SIDE_TOKENS'][ENGINE], ENGINE)`. Record the returned old -> new names in notes.md.
  - `rename()` knows the names of `biped()` and `face_bones()`; for any other skeleton pass `aliases={'UpperArm.L': 'L_upperarm', ...}` (keys
    are your bones, values are the first column of `BONES`). Bones not in the table (hair, tails, props) keep their names.
  - The rig config's last lines call `add_helpers()` after `build_rig` (Unreal's `ik_*`, `weapon_*`, follow their joints and
    export as unweighted deform bones) and report `engine_missing`, which must be `[]` for a humanoid.
  - Only names and helpers are added. Bones the character does not have (UE5 spine_03-05, metacarpal and
    corrective bones) are not built; say so to the user, or fit the engine's skeleton (section 0).
  - Unity Humanoid and Godot's profile are biped only: creatures use Unity's Generic rig and quadruped rows are a convention.
- Start from `draft_rig_config(ARM, MESH, path, slug)` (one control per weighted deform bone, COG over the pelvis,
  IK on ground limbs with solved poles, shapes sized from the skin, collections by role) or the template; then edit:
  names, which chains get IK (biped feet/hands: yes; flyer legs: FK), fingers/toes parented to the deform hand/foot,
  props via `spaces` (prop follows hand <-> world), arm/leg pole placement (relaxed elbows/knees).
- `CFG['facing']` = analyze()'s facing. Controls are built pointing backward with roll 0, so for EVERY model the control
  frame is character-relative: local -Y forward, +X character's left, +Z up. All authoring conventions below hold.
- `build_rig` clears constraints: the config calls `drive_twists(ARM)` after it; twist bones get no controls.
- A fitted engine skeleton needs `aligned=True` on every IK; the draft writes it. Without it bones leave their bind pose and the export is refused.
- Gate: `REPORT['rest_errors'] == {}`, pole errors ~0; pose a control and see the mesh follow.
- `analyze()` archetype can be wrong on unusual skeletons. Check the snapshot; pass `SIDE_TOKENS` so control names stay clean.
- Root motion: put a non-deform `CTRL_World` above `CTRL_Root` and parent the foot IK targets to it, so feet stay
  planted while the root travels. Include `Root` in every `A.pose` so world-space hand targets compensate.

## 4. Clips - `assets/<slug>/clips.py`
Conventions (any model): r.x+ = pitch forward / nose down, r.y+ = roll top to the character's left, r.z+ = turn left;
right side mirrors as (x,-y,-z) rot and (-x,y,z) loc; `_X` in pose dicts = both sides.
- `BASE_P` = the neutral stance every clip starts/ends in (match the art reference). If the game already has an idle
  on the deform bones, use `pose_from_action(ARM, idle, frame, refine=40)` so clips start/end exactly on it. Blend
  near-straight IK arms from FK at the ends (`A.prop('IK_Arm_L', ...)`). Author offsets from it (`base_val` + delta).
  Do not `.mirrored()` clips over an asymmetric idle. `A.pose` blocking keys,
  `A.key` accents, `A.wave` loops (periods must divide the loop), per-key easing (`qi/qo/xi/bo/eo...`).
- **World-space targets** (`world=True`) for IK hands, weapons and feet: aim is exact regardless of body pitch/twist.
  For spins carry world points with the body yaw (rotate point, add yaw to Euler Z) (see `reference/archetypes.md`).
- **Secondary** (`SPRINGS`): tip-chasing springs baked per frame. Weight = gravity term + damping + frequency:
  heavy hair/cloth ~1.6-2.2 Hz, damping 0.4-0.5, gravity 0.5-0.7, tight clamps; light antenna/ear 2.5-3.5 Hz, 0.25.
  Gravity keeps the parent's heading (hanging parts turn with spins).
- **Colliders** (`colliders` + `collide`): capsules on body controls or IK-solved deform bones (`('bone', name, r)`);
  whole strands are collided (not just tips), tunnelling on fast hits is resolved toward the body-relative side,
  radii are auto-calibrated against the bind pose so they never fight the model's own styling.
- **Follow** (`follow`): limb-driven offsets before springs - skirts pushed by thighs, auto clavicle shrug (carry most of
  an overhead lift on the clavicle), pauldrons gently on top.
- Props/settings: `props` keyed every clip; `A.prop()` + `A.after()` hooks with `world_matrix()/key_matrix()` for
  hand-offs between spaces (drop a weapon in world space, pick it up later without pops).
- Faces: `face_rig.clip_pose(F, 'blink', unit)` gives a face pose as keys for the face controls (template clips.py shows it).
- Events: `A.mark(f, 'Hit'|'Fire'|'Cast'|...)`; mirrored clips via `.mirrored()`; generators for locomotion.
- When VFX accompanies a clip, give **senior-vfx-artist** the clip's first frame, fps, event frame, attachment
  bone and intended direction. Check the source and target at release, including mirrored and rearward attacks.
- **Upper-body layer clips** (attacks played over locomotion): `configure(upper_split=dict(root='COG', branch='Spine'))`
  + `Anim(..., upper_body=True)`. Lower body is held at the base pose, root rotation moves onto the spine, root
  translation is dropped. Author them without whole-body spins, leaps or steps (use coil/twist instead, keep spine
  twist under ~60 deg) and put impact shakes on the chest, not the COG. **Ask which clips are layered before authoring.**

## 5. Review - `anim_review_camera.py`
`setup(ARM, follow_bone, aim_height, distance, height_ref=gameplay height)`, `contact_sheet(png, frames, views)`,
`playblast(mp4)`, then **`teardown()`** when done. `setup()` hides other skills' preview rigs that live in the model
scene (the Senior Modeler `Preview` collection: camera, lights, checker floor) so the two floors/cameras never
overlap, and snapshots the scene camera, render engine and their visibility once; `teardown()` restores them and
hides `ANIM_Review` (`teardown(remove=True)` deletes it).
**Reel** - `assets/<slug>/reel.py` (one command): every clip back to back in ONE video,
`Renders/<Char>/anim/<Char>_reel.mp4`. Clips in the CLIPS order (idle, locomotion, attacks, reactions, death last),
loops repeated (LOOPS, default 2), a short hold between clips, and a burnt-in label per clip: name, length,
`LOOP xN` / `root motion` (only when the root really travels) and event markers. Each clip renders once as PNGs, a
temporary sequencer scene assembles and encodes them, then everything temporary is removed and teardown() runs.
Send it to the user after the contact sheets - it is the quickest way to review or share the whole set.
**Beauty reel** (optional, for sharing): `reel.py` with `LOOK='beauty'` -> `<Char>_beauty.mp4`, full-colour EEVEE
1920x1080 with the character's own materials, a dark floor and soft lights riding the camera (`setup(look='beauty')`).
Slow (EEVEE, ~1-2 s/frame) - the MCP call times out while Blender keeps rendering; wait for the mp4.
Floor grid + height ring, Workbench, review objects in `ANIM_Review` (never exported). Build a proxy
for any weapon without a mesh (parented to the weapon bone, shaft through the socket) and state the assumption.
Close-up the hands for grips; render stacked sheets of all clips; delete any test duplicates before rendering.

## 6. QA - numbers, then eyes
- `qa_report(body_bone='pelvis', exclude_groups=('weapon_r',))` (deform bone names): loop seams == 0, height, min mesh z at start/end (ground contact; find the
  culprit with per-vertex-group min z).
- `qa_clipping(capsules, pairs)` over every frame of every clip: limbs vs body, arm vs arm, weapon vs body, **hair/cloth
  vs back, shoulders and arms**. Fix > ~5 cm; render the worst frames - hair resting on a shoulder is fine, hair
  through the torso is not. A user-spotted clip means: sweep everything, fix the root cause.

## 7. Export - `fbx_export.py` (Better FBX if enabled, else Blender FBX)
`SK_<Char>.fbx` (mesh + armature, rest, no animation), then `<Clip>.fbx` per tagged action, named exactly like the action (armature only,
sampled, timeline = action range). Deform bones only, selection only, cm. Smoothing data must be in the file (`verify()` reports `smoothing`). Per-character options (e.g. an FBX version
the project needs) go in that character's `export.py` `opts`, not in the library. `verify()` re-imports: bone count,
no CTRL/MCH/SNAP leaks, range, probe bone values; check the file header version if one was requested. For a fitted engine skeleton `export()` picks
the right options itself and compares every written file with the engine's bones: a difference raises. Files go to `assets/<slug>/export/`. Save the .blend (`assets/<slug>/<Char>_anim.blend`).

## Animation direction
Style-specific timing, posing and spring ranges are in `reference/styles/`; body-type lessons in `reference/archetypes.md`.
Always: neutral stance per the art reference, distances in % of height, planted feet, uniform scale only.

## Gotchas (more, for pops, springs, elastic keys, root motion and FBX files: `reference/clip_lessons.md`)
- Blender 5.x slotted actions: `act.slots.new`, `anim_utils.action_ensure_channelbag_for_slot`; set action + slot
  (and never set a slot when the action is None). MCP `result` must be a dict. PowerShell aliases `R` (use Python for
  scripted file patches).
- Raw CTRL bones look sideways in Edit mode (they are character-relative, roll 0); only deform bones export.
- Finger curl axis: find it with a close-up render test before authoring grips.
- `anim_review_camera.setup()` switches the scene to Workbench and its own camera: always `teardown()` before saving,
  or the user's materials look missing and the model's Preview rig stays hidden.
- Loops: frame N == frame 0 by design (engines wrap at N). Play them 0..N-1 in Blender or the loop stalls one frame;
  `build_all()` and the rig panel's Animation menu set that range. A seam of 0 is not enough: also compare the
  velocity across the wrap with the largest frame-to-frame change inside the clip.
- IK/FK switches: if ANY clip keys an `IK_*` prop, list every switch in `configure(props={...: default})` - clips that
  do not key it otherwise inherit the last clip's value (a march ran on FK legs and sank 4 cm).
- `poles_deg_err` is (solved pole angle, residual): the residual must be ~0; the angle (often ~90) is fine. Perfectly
  straight leg chains (no knee pre-bend) still buckle sideways in motion - pre-bend the skeleton's knees forward.
- Characters from the Senior Modeler skill: its Preview rig (camera/lights/floor) lives in the model scene -
  `setup()` hides it automatically and `teardown()` brings it back (add other rigs' collection names to
  `OTHER_PREVIEWS` / `setup(hide_previews=...)`).

## Deliverable checklist
- [ ] skeleton, bone budget, face set decided; check() / check_engine() / check_face() clean; pose and face sheets looked at (back, underside)
- [ ] sockets and LOD strip lists written down
- [ ] analyze() + snapshot reviewed; style guide chosen; assumptions confirmed with the user
- [ ] engine confirmed; bones have its names before the rig; `engine_missing` [] (humanoids)
- [ ] rig built (rest_errors {}), panel registered
- [ ] clips built; loops seam 0; events listed
- [ ] contact sheets + clipping sweep (incl. hair/cloth) reviewed and fixed
- [ ] reel rendered (`reel.py`) and shown to the user
- [ ] review `teardown()` run (scene camera, engine, model Preview rig restored)
- [ ] exported + verified; .blend saved; `assets/<slug>/notes.md` written (clip table, events, decisions, review lessons)
