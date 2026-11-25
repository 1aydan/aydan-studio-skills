# Design craft - engine- and genre-agnostic

## Experience first
- **Fantasy:** one sentence of what the player gets to be/do ("a nimble thief who never fights fair").
- **Pillars:** 3 short phrases every feature must serve ("read the room", "always an exit", "greed is punished").
  A feature that serves none gets cut or reworked. Pillars settle arguments - use them in reviews.
- **Aesthetic goals (MDA):** you design mechanics -> they produce dynamics in play -> the player feels aesthetics
  (challenge, discovery, expression, fellowship, fantasy, narrative, sensation, submission). Design backwards from
  the feeling, test forwards from the mechanic.

## Loops
- **Core loop (seconds):** the verb the player repeats most (aim-shoot-reload, jump-land-jump). It must feel good
  with no rewards attached - prototype it first.
- **Session loop (minutes):** a run, a level, a match - a goal, rising tension, a payoff.
- **Meta loop (hours):** progression, collection, unlocks - gives a reason to start the next session.
- Write each as *verb -> outcome -> reward -> reason to repeat*. A loop with no reason to repeat is a dead end.

## Decisions
- A good decision has a trade-off, enough information to reason about, and a visible consequence.
- Dominant strategies kill decisions: if one option is always best, nerf it, give it a cost, or add a situation
  where something else wins (rock-paper-scissors at the system level, not only on paper).
- Fewer, bigger choices beat many small ones. Avoid +3% choices nobody can feel.

## Feel (game feel / juice)
- Responsiveness: input -> visible reaction within 1-3 frames; buffer inputs (~0.1-0.15 s) and allow coyote time.
- Timing envelope: anticipation (wind-up) -> action (active) -> follow-through (recovery). Longer wind-ups = more
  power and more readable; recovery is where the risk lives.
- Impact: hit-stop (2-6 frames), screen shake (small, short, directional), flashes, knockback, sound, controller
  rumble. Scale feedback with importance - not everything can shake the screen.
- Camera and controls feel are part of the design; spec them like any mechanic.

## Readability
- Telegraphs: shape, colour, sound and timing tell the player what is coming; danger gets a consistent language
  (e.g. red = unblockable). The same tell must always mean the same thing.
- Silhouettes and colour separate player / enemy / interactive / background.
- After a failure the player should know what killed them and what to do differently.

## Difficulty and flow
- Keep the player between boredom and anxiety: raise challenge as skill rises, with rests after peaks (sawtooth).
- Teach -> test -> twist: introduce a mechanic safely, test it, then combine it with something known.
- Difficulty levers: enemy count, health, damage, aggression, telegraph length, resources, checkpoints, aim
  assist. Easier modes should change levers, not remove the core loop.
- Failure should be fast to retry and cost something proportionate.

## Onboarding
- Teach by doing in a safe space; one new thing at a time; show, don't text-wall.
- The first minutes must deliver the fantasy, not the menu.
- Gate a mechanic only until the player has shown they can use it.

## Motivation and rewards
- Intrinsic (mastery, curiosity, expression) outlasts extrinsic (loot, XP). Rewards should feed back into play
  (new options), not only numbers.
- Mix fixed rewards (predictable goals) with variable ones (surprise), but keep odds honest and visible.
- Reward the behaviour you want to see more of; the player optimises fun away if the optimal path is boring.

## Ethics (always)
- No dark patterns: fake scarcity timers, pay-to-remove friction that was added on purpose, hidden odds, confusing
  currencies, loss aversion on streaks, social pressure to pay.
- If monetization is in scope: show prices in real money terms where possible, disclose odds, cap spending for
  young audiences, sell content or cosmetics rather than relief from designed frustration.
- Accessibility is design: remappable controls, subtitles, colour-blind-safe tells (shape + colour), hold/toggle
  options, difficulty and timing assists.

## Review checklist
- Fantasy and pillars clear? Does each feature serve one?
- Core loop fun on its own? Session and meta loops give a reason to continue?
- Real decisions, or a dominant strategy?
- Readable: telegraphs, feedback, failure understood?
- Difficulty curve with rests; onboarding teaches by doing?
- Numbers sane (tuning.py) and tunable? Scope buildable?
- Fair to the player and accessible?
