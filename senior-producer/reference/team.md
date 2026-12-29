# The team - what each skill takes, delivers, and where files land

Sibling skills sit next to `senior-producer/` (same skills folder). Check `../*/SKILL.md` for what is installed; a
skill that is missing cannot be routed to - say so and offer the closest alternative (e.g. a service mesh instead of
the modeler). Each skill keeps one folder per asset in its own `assets/<slug>/`; use the **same slug** across skills
for one production item so files are easy to find.

## senior-game-designer (docs + Python, no Blender)
- **Takes:** the idea or feature, genre/references, platform, audience, scope, existing docs or project.
- **Delivers:** `senior-game-designer/assets/<slug>/design.md` - fantasy/pillars/loops, feature specs (rules,
  states, timings, feedback, edge cases), tuning table checked with `tuning.py`, and **build lists**: assets
  (-> modeler), clips + events (-> animator), visual cues (-> VFX artist), sounds (-> sound designer), spec (-> gameplay engineer).
- **Gate:** the user agrees the spec before art and code start; later, playtest feedback comes back here.

## senior-concept-ui-artist (concept art and game UI)
- **Takes** the design brief, target camera or viewport, style references, scale, pose and required states.
- **Delivers** art in `senior-concept-ui-artist/assets/<slug>/`. Send the individual PNGs, `views.json` and model notes to the modeler or use the actual view directions for a multi-view request. Give UI assets, anchors and states to the gameplay engineer.
- **Review** the combined turnaround or in-context UI before dependent work. Keep presentation sheets separate from single-image inputs.

## senior-modeler (Blender + MCP)
- **Takes:** style, textures (baked PBR / palette / none), asset type, target engine, real size, character pose
  (T/A), whether the face moves, concept images, or an existing model to fix (incl. a Tripo/Meshy import).
- **Delivers:** `senior-modeler/assets/<slug>/` - `renders/r##/` revision sheets, `textures/`, `export/SM_<Name>.fbx`
  (or glb), `renders/present/` team pack, `<Name>.blend`, notes.md.
- **Hands off:** characters -> `senior-animator/assets/<slug>/handoff_from_modeler.json` + `.md` (mesh in bind pose, joints, stiff and
  loose parts, face numbers). No skeleton or weights: those are the animator's. A mesh that cannot bend comes back as `from_animator.md`.
- **Gate:** r01 blockout with concept overlay before detailing.

## senior-animator (Blender + MCP)
- **Takes:** the modeler handoff (or any mesh or skinned character), skeleton (engine's own or custom), bone budget and face set for each
  kind of character, animation style, clip list, root motion vs in place, events.
- **Delivers:** `senior-animator/assets/<slug>/export/` - `SK_<Char>.fbx` + one FBX per clip, `renders/` contact
  sheets and the reel `<Char>_reel.mp4`, notes.md with the clip table and **events** (`Hit`, `Fire`, `Cast`,
  footsteps...).
- **Gate:** pose and face sheets before clips, then the reel.

## senior-cinematic-artist (shot direction, editorial and Blender cameras)
- **Takes** the story change, delivery format and duration, existing set, actor clips and events, sound and any required gameplay views.
- **Delivers** the requested boards, animatic, editable sequence or finished cut under `senior-cinematic-artist/assets/<slug>/` or in the target project. Share shot IDs and cue timings with animation and sound. Send camera bindings, entry, skip and exit behavior to the gameplay engineer.
- **Review** the timed cut before polish. For an interactive scene, verify the transition to player control separately.

## senior-vfx-artist (texture generation and optional engine effects)
- **Takes** visual brief, target size, mask channels, camera, clip or shot cues and any required grid or frame rate.
- **Delivers** clean PNGs, JSON settings and an offline review under `senior-vfx-artist/assets/<slug>/r##/` or the requested art destination.
- **Review** alpha against light and dark, tiling and motion at playback speed. A project path or engine name alone keeps this an art task. Only a user request for implementation adds a native effect and engine checks. Pass the resulting bindings to gameplay for requested hookup.

## senior-sound-designer (Python + ffmpeg + Stable Audio 3, no Blender)
- **Takes:** the list of sounds (often the animator's events + UI/ambience), style, length, variations, format.
- **Delivers:** `senior-sound-designer/assets/<slug>/export/` named WAVs (`SFX_<Name>_01.wav`), `review/audition.html`.
- **Gate:** the user listens on the audition page. Can run in parallel with art from day one.

## senior-gameplay-engineer (engine project, no Blender)
- **Takes:** the engine project path, the feature, and the art/audio it hooks up (FBX paths, clip + event names,
  WAV names).
- **Delivers:** code in the project, editor setup steps, tuning values, playtest steps; optional headless compile.
- **Gate:** the user playtests.

## Handoff consistency (check before integration)
| Item | Rule |
|---|---|
| Names | SM_ static, SK_ skeletal, A_/clip FBX per animation, T_ textures, SFX_ sounds |
| Scale | metres, real size from the brief; service imports get rescaled by the modeler |
| Facing | modeler builds facing -Y; engine axes set at export |
| Skeleton | animator builds it and names bones for the target engine (UE5/UE4/Unity/Godot/Generic); sockets sit on its bones |
| Events | share the designer's event names across clips, VFX peaks, sound and gameplay code |
