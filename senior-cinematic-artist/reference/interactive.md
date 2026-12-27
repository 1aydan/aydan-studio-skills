# Cutscene to gameplay

Work in the project's existing sequence system. If there is no project, give a specific handoff and label it untested. A pre-rendered cinematic needs the same playback and exit decisions as a live scene.

## Pin the transition

Record the triggering condition, participant bindings, entry transform, gameplay camera and FOV, input context, HUD, audio mix and simulation state. Identify who owns each while the scene plays. Agree on the first controllable frame, end pose, player facing, next objective and earliest hostile action. Keep player-specific state out of shared scene data.

- Compare the last cinematic frame with the first live one at the same aspect. Match horizon, player size, focal point, travel direction and intended aim. For a blend, match motion through the join. Test near walls and on uneven terrain. A deliberate hard cut can hide a necessary relocation.
- Build framing around the actual actor sockets and floor. Check alternate equipment, body sizes, safe areas, long subtitles, wide and narrow crops. Protect readable gestures and preserve player orientation if camera shake is reduced.
- Name the editable tracks and bindings. Typical starting points are a Godot cutscene scene with Camera3D and AnimationPlayer, Unreal Level Sequence with Cine Camera Actors and Camera Cuts, or a Unity Timeline with the project's existing camera system. Follow the installed version and existing patterns. Keep runtime logic with the gameplay system.

## Make exits predictable

| Path | Required check |
|---|---|
| Complete | End transforms, quest state and one-time effects are applied once. The current gameplay camera, HUD, input and audio have the intended owners. |
| Skip early or late | Converge on the same story outcome. Apply required state explicitly and cancel remaining presentation cues. Avoid firing every skipped hit, subtitle or sound. |
| Cancel, death or scene unload | Release camera and input locks, clear timers and temporary effects, and use the project's recovery state. Avoid granting progress for an aborted scene unless designed. |
| Replay or load | Honor persistent flags. Rebind participants and prevent duplicate rewards, overlapping playback or abandoned callbacks. |

Put irreversible gameplay state in the project's authoritative system. The cinematic can signal an event. For multiplayer, specify who can skip and who advances the shared state. Test the actual branches that exist, including pause/resume and buffering for a movie. Record what was run and what remains a design expectation.
