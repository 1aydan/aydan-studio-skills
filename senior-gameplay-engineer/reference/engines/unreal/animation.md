# Unreal animation

Read when a character, creature or prop plays more than one looping clip. Names checked against the 5.9 source and
Lyra; lines marked *Advice* are practice, not an engine rule.

## Split of work
| Part | Holds |
|---|---|
| C++ `UAnimInstance` subclass | gathers speed, direction, aim, state flags into `UPROPERTY(BlueprintReadOnly)` values |
| Animation Blueprint (`ABP_`) on that class | state machines, blends, slots, IK: everything about the pose |
| Gameplay code | sets state, plays montages; never picks a locomotion clip or blends bones |
- No pose graph in C++: no own mixer, crossfade timer or clip player next to the Animation Blueprint. The user works
  in the graph; code hides it from them.
- With GAS, map gameplay tags to anim variables with `FGameplayTagBlueprintPropertyMap` (Lyra does, in its base anim
  instance) instead of querying tags in the graph.

## Update and threads
- `NativeUpdateAnimation` runs on the game thread: only copy data there. `NativeThreadSafeUpdateAnimation` runs on a
  worker thread before the graph: do the math there, on copied values, without touching actors or the world.
- Blueprint side: `Blueprint Thread Safe Update Animation` with **Property Access** nodes instead of the event graph.
- Runs in parallel only with `bUseMultiThreadedAnimationUpdate` on the asset and "Allow Multi Threaded Animation Update"
  in the project.
- Turn on "Warn About Blueprint Usage" (class settings, Optimization) to find graph pins that call into Blueprint.
- Debug with `showdebug animation`, the Animation Blueprint debugger or Rewind Debugger (plugin `GameplayInsights`).

## State machines and transitions
- States for modes (idle, move, jump, fall, land); blend spaces inside a state for speed and direction.
- Transition rules read variables of the anim instance. Several states with the same rule: use a state alias.
- Blend logic **Inertialization** evaluates only one state during the blend, so it is cheaper than a standard blend.
  It needs an `Inertialization` or `Dead Blending` node further toward the root; without one the editor logs an error
  and the pose snaps. One such node near the output serves the whole graph.
- Distance matching and stop or pivot prediction: `AnimationLocomotionLibrary` (beta), before writing own curves.
- Motion matching: `PoseSearch` plugin. *Advice:* only with a large clip set; a state machine is enough for few clips.

## Layers, templates, reuse
- **Linked layers** for weapon or stance sets: an anim layer interface (`ALI_`), implemented by one ABP per weapon,
  switched with `LinkAnimClassLayers(Class)`, removed with `UnlinkAnimClassLayers`. Layers in one group share an
  instance; ungrouped layers get one instance each.
- **Template Animation Blueprint**: not tied to a skeleton, cannot reference animation assets. Use it for shared
  logic such as foot placement or a generic state machine; feed clips through variables.
- **Post process Animation Blueprint** on the skeletal mesh asset: runs after the main graph for every user of that
  mesh. Right place for corrective bones and cloth helpers; set its LOD threshold.
- Clips from another skeleton: IK Retargeter asset (`RTG_`), baked, or live with `Retarget Pose From Mesh`. No own bone
  mapping code.
- Same graph with other clips: child ABP with asset overrides, or clips as variables from a data asset. Never copy a
  graph per character.

## Slots and layered blend
- One-off actions (attack, hit, reload) are **montages** in a slot. A slot group plays one montage at a time; use two
  groups when upper body and full body must overlap.
- Order: locomotion, cached pose, slot, `Layered blend per bone`, aim offset, IK, output.
- Upper body only: `Layered blend per bone` from the first spine bone (branch filter) or with a blend mask. Turn on
  mesh space rotation blend so the torso keeps its facing while the hips turn.
- Aim: an aim offset (`AO_`) of additive poses, not bone rotation in code.
- A montage reaches linked layers only through a slot in the graph that plays it, or with "Use Main Instance Montage
  Evaluation Data" on the linked instance.
- Hits and sounds sit on the montage as notifies. A notify that drives gameplay has no LOD filter; cosmetic ones may.

## Blend spaces and foot phase
- All samples play at the same normalized time. Every clip in one blend space therefore needs **equal phase**: starts
  on the same foot, same number of steps per loop. Otherwise the legs cross while blending.
- **Sync markers** replace the time match by a foot match. Name them by side (`L`, `R`), put them at the plant of each
  foot, in the same order in every sample. If the marker patterns of the samples differ, the engine drops marker sync
  for that blend space without an error.
- Generate them: `FootstepAnimEventsModifier` places markers and notifies from foot bone data; check the result.
- Clips in different nodes: same sync group name in the player node, with leader and follower roles. Clips that blend
  in and out use the transition roles.
- Axis values equal the real speed of each clip in cm/s. The blend space **Analyse** tool (BlendSpaceMotionAnalysis,
  on by default) reads speed and direction from the clip; do not guess them.
- Smooth the input on the axis settings, not with an extra lerp in code as well.

## Feet: warping and placement
Plugin `AnimationWarping`, off by default. The first three nodes work on IK foot bones, so the rig needs
`ik_foot_root`, `ik_foot_l`, `ik_foot_r` or equivalents.
| Node | Fixes |
|---|---|
| Orientation Warping | legs turn to the movement direction, spine counter-rotates; removes most diagonal clips |
| Stride Warping | stride scale = character speed / root motion speed; removes slide at speeds between clips |
| Foot Placement (experimental) | locks planted feet, fits them to slopes and steps, moves the pelvis |
| Offset Root Bone (experimental) | mesh lags behind the capsule on starts, stops and turns |
- Graph mode reads the root motion of the clip, so clips need **Enable Root Motion** even if the capsule moves by code.
  Without it, use manual mode and pass angle and stride scale.
- Foot Placement decides "planted" from foot speed: manual mode needs a speed curve per foot, graph mode does not.
- Order: orientation, stride, foot placement; then `Leg IK` solves FK legs to the IK feet.
- *Advice:* keep stride scale within about 0.8 to 1.2; past that a further clip looks better.
- Jumps to a target, vaults, melee lunges: `MotionWarping` (beta) on root motion montages, not a lerp of the actor.

## Hands and bones
- Second hand on a weapon: `Two Bone IK` to a socket on the weapon. Retargeted hands: `Hand IK Retargeting`.
- **Virtual bones** (skeleton asset, prefix `VB `) give a bone relative to another, for example the left hand in the
  space of the right hand. They need no change of the rig in the DCC tool.
- More than one or two IK chains: Control Rig in the graph instead of a chain of own nodes.
- Loose parts (tail, straps): `Anim Dynamics`, `Rigid Body` or `Spring Controller`, not own spring code.

## Own anim node
Only if no node above and no Control Rig does it, and the user agreed. Two modules:
- **Runtime** module: `struct FAnimNode_X : public FAnimNode_SkeletalControlBase` (or `FAnimNode_Base`). Override
  `EvaluateSkeletalControl_AnyThread`, `IsValidToEvaluate`, `InitializeBoneReferences`; expose bones as
  `FBoneReference`. The `_AnyThread` functions must not touch game thread objects.
- **UncookedOnly** module, depends on `AnimGraph` and `BlueprintGraph`: `UAnimGraphNode_X` with the runtime node as a
  `UPROPERTY`, plus title and tooltip. An `Editor` module is wrong here: it is not loaded in uncooked `-game` runs.

## Measure foot slide
1. Move at constant speed on flat ground, once per clip speed and once between two clips.
2. Each frame read the ball or foot socket in world space. The foot is planted while its height is near its minimum.
3. Slide = horizontal distance the planted foot travels per step. Report maximum and mean in cm.
4. Compare with the warping nodes off and on: `a.AnimNode.StrideWarping.Enable`, `a.AnimNode.FootPlacement.Enable`.
- *Advice:* under 2 cm per step is not visible in a normal game camera. Fix the clip speed on the axis first, then
  phase and markers, then stride warping, then foot locking.

## Cost for many characters
- `VisibilityBasedAnimTickOption` on the mesh: the default ticks the graph even when not rendered
  (`ACharacter`: `AlwaysTickPose`, bones only when rendered). Use `OnlyTickPoseWhenRendered`, or
  `OnlyTickMontagesWhenNotRendered` if montage notifies drive gameplay. A dedicated server renders nothing:
  keep the bones refreshed there if hits use them.
- Update rate optimization (`bEnableUpdateRateOptimizations`) for medium counts.
- **Animation Budget Allocator** for crowds: use `USkeletalMeshComponentBudgeted`, turn it on (`a.Budget.Enabled 1`,
  off by default, and `Enable Animation Budget` for the world), set the significance per component; it then controls
  tick rate and interpolation and replaces update rate optimization on these components.
- Groups in the same pose: `AnimationSharing`. Hundreds in the distance: see Mass in [ai.md](ai.md).
- *Advice:* use LOD thresholds on IK and layered blend nodes before you cut features.
