# Unreal AI and crowds

Read when building enemies, companions, waves or crowds. Names checked against the 5.9 source and Lyra; *Advice*
marks practice, not an engine rule.

## Split of work
| Part | Holds |
|---|---|
| StateTree or Behavior Tree asset | **all decisions**: what to do, when to change, priorities |
| C++ tasks, conditions, evaluators, services | one small step or question each, with exposed parameters |
| Data asset | numbers per enemy: ranges, weights, speeds |
| Ability or component | the action itself (attack, dash), see [abilities.md](abilities.md) |
- No decision tree as `if` chains, enum state machine or Tick in a C++ AI class. The user must be able to change the
  behaviour in the asset.
- `AAIController` runs the tree and holds perception; the pawn only offers actions.

## StateTree or Behavior Tree
- *Advice:* StateTree for new work: states with clear transitions, cheap, also runs in Mass and Smart Objects. Behavior
  Tree if the project has them or priority selection with aborts fits better. Do not mix both for one enemy.
- Plugins: `GameplayStateTree` (AI components) is on by default and enables `StateTree`.

**StateTree**
- `UStateTreeAIComponent` on the AI controller, schema `StateTreeAIComponentSchema`.
- States hold tasks; a transition reacts to completion, a condition, an event or a tick. Shared parts: linked trees or
  subtrees; variants by tag with `AddLinkedStateTreeOverrides`.
- Send facts from outside with `SendStateTreeEvent` (hit, target lost) instead of polling.
- C++ task: `USTRUCT` from `FStateTreeAIActionTaskBase` or `FStateTreeTaskCommonBase`; functions are **const**, so all
  runtime state is in the instance data struct (`FInstanceDataType`, `GetInstanceDataType`). Inputs, outputs and
  parameters are properties with those categories and get bound in the editor.
- `EnterState` starts, `ExitState` cleans up in every case. Set `bShouldCallTick = false` if the task does not tick.
- Designers may write tasks as Blueprint (`StateTreeTaskBlueprintBase`, `STT_`).
- Debug: StateTree debugger in the asset editor.

**Behavior Tree**
- Blackboard = facts, decorators = conditions with observer aborts, services = periodic updates, tasks = steps.
- React by observer abort and blackboard change, not with a fast service. Node instances are shared between agents:
  state goes into node memory or an instanced node.

**Both**
- Perception: `UAIPerceptionComponent` with sight, hearing, damage, team or own sense. No own overlap scan per frame.
- Where to stand: Environment Query (`EQS_`), at a low rate, not for each frame and unit.
- Focus and turning: `SetFocus` on the controller. Teams: `IGenericTeamAgentInterface`.
- Places with a use (cover, bench, gate): Smart Objects.
- Test in the asset debugger and with the Gameplay Debugger (`'` key).

## Movement, crowds, routes
- Ground movement: navmesh, `MoveTo` task, `CharacterMovementComponent`. No own path finding on a level with navmesh.
- **Avoidance:** use one, not both.
  - Detour crowd: `ADetourCrowdAIController`, or `UCrowdFollowingComponent` as path following component. Stays on the
    navmesh. Default `MaxAgents` is **50**; agents above this do not take part. Raise it in the Crowd Manager settings
    and measure.
  - RVO: `bUseRVOAvoidance` on the movement component. Runs only on the server and does not know the navmesh, so it can
    push units off it.
- **Preferred routes:** guide with nav areas, not with own steering:
  - Nav modifier volume, or `USplineNavModifierComponent` along a spline, with an own `UNavArea` (`DefaultCost`,
    entering cost).
  - `UNavigationQueryFilter` per enemy kind, so light and heavy units rate the same area in another way. Default per
    controller: `DefaultNavigationFilterClass`.
  - Spread: give each unit its own sideways offset at spawn and move to the next route point plus offset, projected
    on the navmesh. All units on the same point form a queue. *(Advice)*
  - Fixed traffic with many agents: `ZoneGraph` lanes with Mass (experimental).
- Jumps, doors, ladders: nav link proxy with a smart link, not a teleport in code.
- Stuck: path following has block detection. React to the move result `Blocked` (new path, other target); do not add an
  own watchdog first.
- Large or dynamic world: navigation invokers; dynamic obstacles with `NavModifierComponent`.

## NavWalking
Movement mode `MOVE_NavWalking` ("Navmesh Walking") of the character movement: moves on the navmesh and ignores world
geometry, so there are no floor sweeps and only the navmesh edge stops it at walls. For many simple
ground units.
- Set `DefaultLandMovementMode` to `MOVE_NavWalking`, or call `SetGroundMovementMode`. Without navmesh it falls back to
  walking.
- `bSweepWhileNavWalking` is **true** by default and sweeps the capsule on each move. The mode gets cheap only when you
  turn it off, and overlap events on the capsule too. Then nothing stops units from overlapping: add crowd separation.
- The navmesh is coarser than the ground: turn on `bProjectNavMeshWalking` to fit the height by a trace; its interval
  and interpolation are settings.
- Go back to walking for knockback, jumps and moving platforms. Leaving needs a free spot, otherwise the unit stays in
  the mode and tries again.
- Clients get the mode replicated and allow a height tolerance (`NavWalkingFloorDistTolerance`).

## Flying
- The navmesh is a walkable surface; it finds no way through the air.
- Character with `MOVE_Flying`, or a pawn with `UFloatingPawnMovement`. `MoveTo` with pathfinding off goes in a straight
  line.
- Low flyers: path on the navmesh below and keep a height offset, with one trace for the ground. Enough for most
  enemies. *(Advice)*
- Routes over a level: spline or point actors. Free flight among obstacles: a few avoidance traces per decision step, or
  a 3D navigation plugin after asking the user.
- Hover, bank and wing beat are animation, not movement.

## Many units: significance, budget, Mass
1. **Reduce first:** decisions at 5 to 10 Hz, spread over frames; perception by event; tick off when idle.
2. **Significance Manager** (plugin, off by default): `RegisterObject` with a function that rates distance, screen size
   and threat; the post function sets tick interval, animation, shadows, effects. You must call `Update(Viewpoints)` each
   frame and `UnregisterObject` in `EndPlay`, otherwise it crashes on a dead object. No own LOD manager beside it.
3. **Animation budget** for the poses, see [animation.md](animation.md), and NavWalking.
4. **Mass** for hundreds to thousands of similar units. The entity core is in the engine; `MassGameplay`, `MassAI`,
   `MassCrowd` and `ZoneGraph` are marked **experimental** in 5.9, so ask the user before building on them.
   - Entity config asset with traits, fragments for data, processors for logic; StateTree for behaviour.
   - Representation: actor near, instanced mesh far. Damage, abilities and hits belong to the near actor or need own
     processors.
   - *Advice:* up to about 100 normal characters with steps 1 to 3 usually do; measure in a packaged build first.
- Server: the same limits count for movement and replication. Lower the net update frequency for distant units.
