# Unreal effects, camera shake and sound

Read when something must flash, spark, shake or sound. Names checked against the 5.9 source and Lyra; *Advice* marks
practice, not an engine rule.

## Split of work
Gameplay reports **what happened** (tag, location, normal, magnitude). An asset decides **how it looks and sounds**.
- No own effect manager, particle pool or sound player in C++. Niagara pools, GameplayCues route, sound assets limit
  voices. Hit flash: a material parameter or `SetOverlayMaterial` on the mesh, set from the cue.
- With GAS: a **GameplayCue** per event. Without GAS: anim notifies for actions, and a small Blueprint event
  (`BlueprintImplementableEvent`) on the actor for the rest.

## Niagara
- **Base system + user parameters.** One system per kind of effect (hit, muzzle, trail, area) with `User.` parameters
  for color, size, count, direction; set with `SetVariableLinearColor`, `SetVariableFloat`, `SetVariableVec3`,
  `SetVariablePosition` for world positions. Variants are data, not copied systems. A new system only for new motion.
- Emitters shared by systems: emitter assets with inheritance (`NE_`), reusable logic in module scripts.
- **Pooling:** `SpawnSystemAtLocation` / `SpawnSystemAttached` take an `ENCPoolMethod`; the default is `None`.
  - `AutoRelease`: one-shot effects. Do not touch the component after the tick in which it was spawned.
  - `ManualRelease`: effects you keep updating. Call `ReleaseToPool`, otherwise it leaks.
  - Size per system: `Max Pool Size` (default 32) and `Pool Prime Size` to avoid the first hitch.
  - Only finite systems return to the pool by themselves; a looping system with `AutoRelease` never does.
- **Effect type** on every system: cull distance, instance limits per type and per system, budget scaling, cull
  reaction and update frequency, each per platform and quality. Start with impact, ambient, player ability.
  - Culling is off for the local player's effects by default (`bAllowCullingForLocalPlayers`).
  - Significance handler: distance or age decides which instances survive a limit.
- **Scalability** per emitter: spawn count scale or disable by quality level. *Advice:* the readable core of an effect
  stays at every level; sparks and smoke scale.
- **Data channels** for many small events of one kind (impacts, shell hits, footsteps): gameplay writes entries, a few
  systems read all of them. Use the global type for few places, islands or gameplay burst for a large world. Use the
  nodes with an access context; those with search parameters are named "Legacy" in 5.9.
  *Advice:* change over when one frame often spawns more than about 10 systems of the same kind.
- **Ribbons** for trails and beams: ribbon renderer, one ribbon id per trail, UV distribution by tiled length or
  distance for tiling textures. Weapon trails attach to two sockets and start and stop from a notify state.
- **SubUV sheets:** set `Sub Image Size` to columns and rows, animate the index with the SubUV animation module, turn
  on sub UV blending for slow smoke. A wrong size shows as a cut picture.
- **Decals:** a decal component or the Niagara decal renderer. Always give a life span and fade (`SetFadeOut`).
  *Advice:* limit the count; large overlapping decals cost pixel time.
- Set fixed bounds on GPU emitters: the CPU does not know their particle positions. Wrong bounds make effects vanish
  at the screen edge.
- Debug: Niagara Debugger in the editor, `fx.Niagara.*` console variables.

## GameplayCues
| Class | Use |
|---|---|
| `GameplayCueNotify_Burst` (`GCN_`) | one-off, not instanced: no delay, no timeline |
| `GameplayCueNotify_BurstLatent` | one-off with timeline or delay, instanced actor |
| `GameplayCueNotify_Looping` (`GCNL_`) | on while the cue is added; gameplay adds and removes it |
| `GameplayCueNotify_Static` / `_Actor` | bases for own logic when the four above do not fit |
- `GameplayCueNotify_HitImpact` is deprecated: use Burst.
- Burst and looping classes have slots for particles, sounds, camera shake, lens effect, force feedback and decals,
  with chance to play, local player rules and surface filter. Fill the slots first; graph only for the rest.
- Tag starts with `GameplayCue.` The tag is taken from the asset name if the name matches (`GC_Hit_Fire` becomes
  `GameplayCue.Hit.Fire`) and that tag exists; with another prefix set it by hand. Add the cue folder to
  `GameplayCueNotifyPaths`, otherwise the manager does not know the cues.
- **Who fires**
  - From an effect: list the tag in the GameplayEffect. Instant or periodic effects execute, duration effects add and
    remove. Prefer this: prediction and cleanup come with it.
  - From an ability: `ExecuteGameplayCue`, `AddGameplayCue`, `RemoveGameplayCue` on the ASC; server to all, predicted
    on the owner.
  - From animation: `AnimNotify_GameplayCue`; local, because the animation runs on every machine.
  - Local only: `UGameplayCueManager::ExecuteGameplayCue_NonReplicated`.
  - `ExecuteGameplayCueOnActor` in the function library: replicated from the server if the target has an ASC, else
    local. On a client it does nothing for targets with an ASC.
- **Limits:** each replicated execute is an unreliable multicast and can be lost, so no gameplay state may depend on
  it. RPCs per net update are limited (`net.MaxRPCPerNetUpdate`); the engine warns when cues are throttled. For rapid
  fire send one cue for the burst or play it locally.
- A late joiner gets `WhileActive`, not `OnActive`: put the visible loop in `WhileActive`, the start bang in `OnActive`.
- Frequent actor cues: `Num Preallocated Instances`; the manager recycles instances, so reset state on recycle.
- Debug: `AbilitySystem.DisplayGameplayCues 1`.

## Camera shake
- `UCameraShakeBase` Blueprint (`CS_`) with a pattern: Perlin noise, wave oscillator, or composite for both. The
  patterns are in `EngineCameras`, on by default. Do not start new work on `LegacyCameraShake`.
- Local hit: `ClientStartCameraShake` on the player controller, or the shake slot of a cue. World event:
  `PlayWorldCameraShake` with inner and outer radius. Moving source: `CameraShakeSourceComponent`.
- `Single Instance` for rapid fire, otherwise the shakes add up.
- Give players a strength setting (0 to 100 %) and pass it as scale. Never move the camera in Tick to shake it.

## Sound
- **Which asset:** sound wave for raw audio; **sound cue** for simple random and mix; **MetaSound source** for
  layered, procedural or parameter driven sound. *Advice:* new work uses MetaSounds, with presets for variants.
- Play: `PlaySoundAtLocation` for fire and forget, `SpawnSoundAttached` when you must stop it or set parameters
  (`SetFloatParameter`, `SetTriggerParameter` on the audio component), `PlaySound2D` for UI.
- Random pick, pitch and layers belong in the asset, never in an array in C++.
- **Concurrency** (`SCON_`): max count, owner limit, resolution rule, retrigger time. Every frequent sound needs one:
  steps, impacts, weapons, voices.
- **Attenuation** (`ATT_`): one shared asset per class of sound (step, weapon, ambience). No attenuation means the
  sound is heard at full volume everywhere.
- Loops that go silent: virtualization mode Restart or Play When Silent, on purpose.
- Mix: sound classes or `AudioModulation` control buses for the volume settings, submixes for effects.
- **Surfaces:** physical materials with surface types from Project Settings. Trace with
  `Params.bReturnPhysicalMaterial = true`, read `UGameplayStatics::GetSurfaceType(Hit)`. Map surface to effect and
  sound in one data asset (Lyra: context effects library), not in a switch per weapon.
- Steps: notify on the clip, one trace, surface lookup.
