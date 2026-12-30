# Unreal Gameplay Ability System (GAS)

Read when the project uses GAS or a feature needs costs, cooldowns, buffs or predicted actions. Names checked against
the 5.9 source and Lyra; *Advice* marks practice, not an engine rule.

## When
Use it for several abilities with costs, cooldowns, status effects or stacking, and for all predicted combat. For one
door or one jump a component is enough. Decide once per project: no second cooldown, buff or damage system beside it.

| Need | GAS part |
|---|---|
| health, mana, armor, speed | attribute in a `UAttributeSet` |
| damage, heal, buff, debuff, cost, cooldown | `UGameplayEffect` asset (`GE_`) |
| an action with a start and an end | `UGameplayAbility` (`GA_`) |
| "is stunned", "is dashing" | gameplay tag granted by an effect or ability |
| effect and sound | GameplayCue, see [effects.md](effects.md) |
| starting kit | data asset with abilities, effects and sets (Lyra: ability set), returns handles to take it back |

## Setup
- Plugin `GameplayAbilities`, off by default; modules `GameplayAbilities`, `GameplayTags`, `GameplayTasks`.
- ASC on the **PlayerState** if abilities or attributes survive death, on the actor itself for AI, turrets and
  destructibles. The owning actor implements `IAbilitySystemInterface`.
- `InitAbilityActorInfo(Owner, Avatar)` on the server and on the client, again after each possession or respawn.
  *Advice:* player with the ASC on the PlayerState: server in `PossessedBy`, client in `OnRep_PlayerState`. ASC on the
  actor itself: `PostInitializeComponents` or `BeginPlay`.
- Replication mode: `Mixed` for player ASCs, `Minimal` for AI (not for an ASC owned by a player), `Full` for all else.
- Grant and remove abilities on the server only; keep the handles.

## Attributes
- `UPROPERTY(ReplicatedUsing = OnRep_Health) FGameplayAttributeData Health;` +
  `ATTRIBUTE_ACCESSORS_BASIC(UMySet, Health)`.
- Register with `DOREPLIFETIME_CONDITION_NOTIFY(UMySet, Health, COND_None, REPNOTIFY_Always)` and call
  `GAMEPLAYATTRIBUTE_REPNOTIFY(UMySet, Health, OldHealth)` in the OnRep. Without both, prediction shows wrong values.
- Clamp in `PreAttributeChange` and `PreAttributeBaseChange`; no game events there.
- React in `PostGameplayEffectExecute`: it runs for instant and periodic changes of the base value, not for a
  temporary buff.
- Incoming damage is a **meta attribute** `Damage`, not replicated: the effect writes it, `PostGameplayEffectExecute`
  subtracts it from health, clamps, resets it to 0 and reports death once.
- Start values: an instant effect or `InitStats` with a data table. Change values only through effects.
- UI listens to `GetGameplayAttributeValueChangeDelegate(Attribute)`.
- Small sets by topic (health, combat, movement). *Advice:* one attribute only if effects change it; the rest is
  plain data.

## Effects as assets
- One Blueprint class per effect, no logic in it: duration policy, modifiers, period, stacking, cues. Do not build
  effects in C++ at runtime.
- Instant changes the base value. Duration and infinite change the current value and undo themselves. A period makes
  it damage or heal over time.
- Behaviour is added with **effect components** (since 5.3): target tags, tag requirements, immunity, chance, remove
  other effects, grant abilities, additional effects. The old tag fields on the effect are deprecated.
- Magnitude, simplest first:
  1. scalable float with a curve table row and the effect level
  2. attribute based
  3. **SetByCaller**: value known only at runtime (charge time, weapon roll). Tag as key;
     `Spec.Data->SetSetByCallerMagnitude(Tag, Value)`. Missing value = logged error and 0.
  4. `UGameplayModMagnitudeCalculation`: one formula for one modifier
  5. `UGameplayEffectExecutionCalculation`: several inputs and outputs, normally the one damage formula
- Modifier operations: `Add (Base)`, `Multiply (Additive)`, `Divide (Additive)`, `Multiply (Compound)`, `Add (Final)`,
  `Override`. Additive multipliers sum: two times +50 % gives x2.0, compound gives x2.25.
- **Execution calculation:** capture attributes in the constructor (`RelevantAttributesToCapture`), choose source or
  target and snapshot or live, read with `AttemptCalculateCapturedAttributeMagnitude`, write with
  `AddOutputModifier`. It is not predicted.
- Stacking: per source or per target, limit, refresh and expiration rule. Decide this in the design, not by default.
- Pass who and what through the effect context (instigator, causer, hit result); subclass it for own fields.

## Abilities
- Set **Instancing Policy to Instanced Per Actor** in your base class: the engine default is Per Execution, and
  Non Instanced is deprecated since 5.5. State survives between activations: reset it at the start.
- Net execution: `Local Predicted` for player actions, `Server Only` or `Server Initiated` for AI and rules,
  `Local Only` for cosmetic things. Security policy `Server Only Execution` if a client must not start it.
- Flow: `ActivateAbility`, `CommitAbility`, work, `EndAbility`. Every path ends the ability, also cancel and
  interrupted montage.
- **Cost** = instant effect with negative modifiers. **Cooldown** = duration effect that grants a cooldown tag. Both
  are set on the ability; `CommitAbility` checks and applies them. UI reads the remaining time from the effect with
  that tag. One cooldown effect with a SetByCaller duration can serve many abilities; then override `ApplyCooldown`
  and `GetCooldownTags`.
- Rules through tags: block, cancel, activation required and blocked, owned tags. No `if` chain over other abilities.
- `SetAssetTags` in the constructor replaces the deprecated `AbilityTags`; `GetDynamicSpecSourceTags()` replaces
  `DynamicAbilityTags`.
- Input: bind input tags to abilities (Enhanced Input action to tag to spec, as in Lyra), not one function per key.

## Ability tasks and montages
- Anything that waits is a task: `PlayMontageAndWait`, `WaitGameplayEvent`, `WaitTargetData`, `WaitDelay`,
  `WaitInputRelease`, `ApplyRootMotion...`, `MoveToLocation`, `SpawnActor`. No timers and no Tick in abilities.
- C++: create, bind the delegates, then `ReadyForActivation()`. Without the last call nothing starts.
- Melee: play the montage by task, an anim notify sends a gameplay event, the ability waits for it and applies the
  effect. Bind completed, blend out, interrupted and cancelled.
- The task replicates the montage to other clients; do not add a multicast for it.
- Own task: static factory creates only, `Activate()` starts, `OnDestroy()` unbinds, and check
  `ShouldBroadcastAbilityTaskDelegates()` before each broadcast.

## Prediction and target data
- Predicted: activation, modifiers, granted tags, cues, montages, character movement.
- **Not predicted:** execution calculations, removal of effects, periodic ticks. Show damage numbers and death from the
  server result.
- The prediction window is the call stack of `ActivateAbility`; it ends at the first latent step. To go on, open an
  `FScopedPredictionWindow` or use a task that does (`WaitTargetData`, `NetworkSyncPoint`).
- No "if server do X else do a fake X" in the ability.
- **Target data** carries what the client aimed at: hit result, actor list or location in
  `FGameplayAbilityTargetDataHandle`. Send with `CallServerSetReplicatedTargetData`; the server validates range,
  angle, line of sight and rate before it applies anything, then calls `ConsumeClientReplicatedTargetData`.
- `AGameplayAbilityTargetActor` spawns an actor per activation, and the engine itself warns that it is not efficient:
  good for placement previews, not for each shot. For weapons trace in the ability (Lyra: ranged weapon ability).

## Enemies, turrets, destructibles
- Same parts as the player: ASC on the pawn or actor, `Minimal` replication, same damage effect and formula. One
  health system for everything that can be hit.
- Behaviour decides **when**, the ability does **what**: a StateTree or Behavior Tree task calls
  `TryActivateAbilityByClass` or `TryActivateAbilitiesByTag` and waits for the end. No attack timing in the AI task.
- Turret: ability `Server Only`, target from a query on a timer, rate of fire as the cooldown effect, projectile gets
  the effect spec and applies it at impact. Upgrades are effects or effect levels.
- Auras: an infinite effect added on enter and removed by handle on leave.
- *Advice:* with hundreds of simple units measure first; units without own abilities may live in Mass and only get an
  ASC when they are promoted to an actor.
- Debug: `showdebug abilitysystem`, Gameplay Debugger category Abilities.
