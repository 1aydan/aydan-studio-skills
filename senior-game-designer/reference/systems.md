# Systems - what to specify and the standard formulas

## Combat and abilities
- Spec per action: input (tap/hold/charge), wind-up / active / recovery (s or frames @60), damage, range/area,
  cost (stamina, mana, cooldown), cancel rules (into what, from which phase), hit reaction caused, counters.
- Damage: `final = base x multipliers x crit`, with armour as `dmg x 100 / (100 + armour)` (smooth, never 0) or flat
  `max(1, dmg - armour)` (harsh, makes weak hits useless). State which.
- DPS = `damage x rate x (1 + crit_chance x (crit_mult - 1)) x accuracy`. Hits-to-kill = `ceil(hp / damage per hit)`.
  TTK = `(hits - 1) / rate` (first hit at t=0). Check with `tuning.py combat`.
- Breakpoints: hits-to-kill is a step function - a 5% damage buff that does not change hits-to-kill does nothing.
  Tune around breakpoints on purpose.
- Cooldown vs resource: cooldowns pace use; resources create choice between abilities. Use one main limiter each.
- Player health: count it in "mistakes" (survives 3-5 big hits) rather than raw numbers.

## Enemies and encounters
- Each enemy has a **role** (fodder, tank, ranged, swarm, disruptor, elite) and **one clear rule** the player must
  respect. Spec: role, stats, moveset (with telegraph times), behaviour states, weakness, reward.
- Telegraph length scales with damage: light 0.3-0.5 s, heavy 0.6-1.0 s, unblockable/area 1.0 s+ (pad players).
- Encounters = combinations of roles in a space. Introduce alone, then mix. Limit simultaneous attackers (attack
  tokens: e.g. max 2 melee attackers at once).
- **Bosses:** 2-3 phases, each adding or remixing one idea; a learnable pattern with tells; a punish window after
  big attacks; a mid-fight checkpoint only for long fights. Spec phases as a table: HP range, moves, new rule.

## Progression
- Curves (`tuning.py curve`): linear (steady, flat feel), poly `a x L^p` (smooth growth, p 1.5-2.5 typical), exp
  `a x g^(L-1)` (fast; g 1.05-1.2 typical, explodes past ~50 levels), s-curve (slow-fast-slow, good for caps).
- XP to level is usually tuned against expected XP per session: target sessions per level, then derive the curve.
- Power vs challenge: if player power and enemy power both scale on the same curve, nothing changes - progression
  must unlock new options, not only bigger numbers.
- Horizontal (more options) vs vertical (bigger numbers): prefer horizontal for longevity and balance.

## Economy
- Faucets (where currency enters) and sinks (where it leaves). Without sinks inflation makes rewards meaningless.
- Price unlocks in sessions of play: "the first upgrade after ~1 session, the best weapon after ~8".
  Check with `tuning.py economy`.
- One soft currency is usually enough; every extra currency needs a clear purpose.
- Loot: rarity tiers with disclosed drop rates, pity timers for rare drops, bad-luck protection.

## Levels and encounters
- Beat chart per level: beat, purpose (teach/test/rest/twist/climax), mechanics used, intensity 1-5, length.
- Space: sightlines, cover, choke points, verticality, landmarks for navigation; guide with light, colour, layout.
- Teach in safe spaces, test where failure is cheap, combine before climax; end on a high, then rest.
- Blockout first (greybox), dress later - geometry metrics (jump height/distance, corridor width) come from the
  character's movement spec.

## UI / UX
- Flow first: a screen list with how the player gets in and out of each (back always works).
- HUD shows only what drives the next decision; everything else on demand.
- Every action gets feedback within ~0.1 s; long operations show progress.
- Spec per screen: purpose, contents, inputs, states (empty, error, loading), and controller/touch navigation.

## Multiplayer (when in scope)
- Who decides (server-authoritative for anything competitive), what lag does to feel (favour the shooter or the
  target - state it), anti-grief rules, matchmaking needs. Keep the first version smaller than you want.
