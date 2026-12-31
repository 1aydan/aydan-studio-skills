# Stable Audio 3 - prompting and generation settings (sa3.cpp)

Learned from test runs on the local install (RTX 5070 Ti, small-sfx F16 + medium Q8_0). Update this file when a
run teaches something new - it is the skill's memory for the model.

## Which model
| Model (`model=`) | Strong at | Weak at | Speed (warm, GPU) |
|---|---|---|---|
| `sfx` (small-sfx 0.5B, SAME-S) | (needs >= 2 s canvases) Foley, organic textures, irregular events (bone rattles, debris), creature vocals, wooden/body impacts, short pickups | Pure metallic impacts (can smear into 2-3 s of noise), very short tonal UI, long steady beds (fades out) | ~1.3 s per clip |
| `medium` (1.5B, SAME-L) | Short canvases (0.8-1.5 s) for very short SFX, clean transients + ring (sword on armor), tonal/musical elements (ascending tones, chimes, level-up flourishes), string twangs, steady ambiences and loops | Rhythmic foley gets machine-regular (skeleton rattles became an even click train) | ~2-3 s per clip |

**Never commit to one model blind.** For each sound generate 3-4 seeds on BOTH models (`build.py takes`), review the
take sheet + audition page, then pick. It costs ~15 s per sound.

## Prompt shape
- Natural sentences work (T5Gemma encoder). Lead with the **source + action**, then the **character of each
  phase** in time order: "A heavy greatsword striking metal armor, sharp metallic clang, deep resonant impact, short
  ringing decay." The model honours time order surprisingly well (rumble -> whoosh -> burst).
- Name materials and sizes: steel, iron-banded oak, dry bone, wet stone, small/massive. Size words move pitch and
  low end more than any parameter.
- Negations ("no impact", "no background noise") are mostly ignored by the distilled default. If an unwanted
  element keeps appearing, use `cfg=2.5-3` with `negative="music, melody, speech, ..."` (doubles the cost per step)
  - or remove it in post (EQ, trim, inpaint).
- "No intelligible speech" for creatures is fine - creature prompts did not produce words in tests.
- Don't ask for "loopable" or "seamless" - loops are made in post (`audio.make_loop`).
- One sound per prompt. For multi-part designs (cast + travel + impact) generate the parts separately and layer.

## Duration and padding
- `duration` is exact, and the model fits the WHOLE described event into the canvas - a short canvas gives a
  compressed, complete event (onset + body + decay), not a cut-off long one.
- **Short SFX (0.1-1.5 s finished): use `medium` at a 0.8-1.5 s canvas.** Tested: sword impact, menu click+chime and
  fireball at 0.8 s and 1.2 s all came back as clean events with natural decays.
- **`sfx` (small-sfx) collapses below ~2 s**: every 0.7-1.2 s canvas came back as continuous noise/texture
  (impact, UI, fireball alike). Use `sfx` only at >= 2 s canvases and trim (`trim_silence` + `crop` + `fade`).
- Prefixing one-shot prompts with "Short, punchy one-shot game sound effect: " is harmless and helps keep events
  tight; the canvas length matters far more.
- `padding=0` (one-shots): the model may end the sound inside the clip -> natural decays, real tails.
- `padding=6` (loops/ambience/music beds): keeps full energy to the last sample -> steady material to crossfade.
- Ambience: generate the loop length + the crossfade (e.g. 30 s for a ~28 s loop with a 2 s crossfade).

## Settings
| Param | Default | When to change |
|---|---|---|
| `steps` | 8 | 16 rarely helps (distilled model); not worth the time |
| `cfg` | None (single pass) | 2.5-3 for prompt adherence / negatives; adds low-end body to impacts |
| `seed` | fixed per take | Seeds are the variation tool - record the chosen ones (picks.json) |
| `init` + `init_noise` | - | Audio-to-audio: 0.2-0.4 = same sound, new texture (variations of a chosen take); 0.6-0.8 = restyle (e.g. turn a synth riser into "magical shimmer") |
| `init` + `inpaint=(s, e)` | - | Fix a span (bad tail, unwanted event), or extend a clip |
| `peak_db` | -1.0 | Raw takes come peak-normalized to -1 dBFS without a limiter - transients stay intact |

## Output
44.1 kHz stereo 16-bit WAV. Treat raw takes as source material: work in float at 48 kHz (`audio.read`), deliver at
the project rate/bit depth (`audio.write`). Never deliver a raw take - it always has pre-roll, unshaped tails and
inconsistent loudness.

## Lessons from Last Protocol (sci-fi set, 2026-11)
- small-sfx also fails tonal / glitch stings at 2-2.5 s (steady noise for the whole canvas) - stings, alerts and
  lock-on tones go to `medium` (2 s canvas for a 1.5 s sting worked).
- `medium` renders sequenced UI-ish events well: "rising electronic tone with accelerating beeps ending in a steady
  lock tone" at 1.5 s came back as stepped rising beeps; fit length with `('stretch', r)` instead of a cap fade.
- "Servo" in a footstep prompt gives a thud plus several small servo ticks, not one clean step - pick takes with
  the strongest first onset and let a synth thump carry the weight.
- Short pulsing loops (1-2 s): prompt a steady hum (medium, padding 6) and add the pulse after `make_loop` as
  loop-periodic modulation/sweeps - a generated pulse is never locked to the loop length and stutters at the wrap.
- medium at 1.5 s rendered "bright rising confirmation chime" as a clean onset + rising glide; small-sfx at 2 s gave
  stuttering tone stacks. Mechanical "clamp ... then whine" prompts: sfx takes started late (110-160 ms lead) and
  no take had a clear whine - synthesize the whine.
- Jet takeoff ("thruster ignition blast followed by a short rising roar") at a 1.05 s medium canvas: clean spike +
  held broadband roar, but no clear pitch rise - synthesize the rise. small-sfx at 2 s turned it into slow swells.
- "Heavy robot landing" takes (medium 0.9 s and sfx 2 s) have sustained bodies, and medium often double-hits; shape
  the body with an exponential decay and let synth thump/sub carry the weight.
- Boss set (Legion Warlord): small-sfx at 2-2.5 s turned "robot shutting down", "war machine collapsing" and "force
  field shattering" into steady noise; medium at 1.5-2 s gave clean power-down harmonic stacks, crashes and glassy
  shatters. Multi-phase events (power-down -> collapse) work best as two generations layered at the hit time.
- Short loops at a canvas of loop + crossfade + 0.5 s (3 s for a 2 s loop) still decayed and stopped ~0.6 s early;
  generate >= 2x the loop length ("constant steady ... unchanging") and crop from the middle.
- medium "giant slams fists into the ground" / "colossal footstep" takes are low-only booms; once a synth thump/sub is
  layered they lose all mid-range - prefer the broadband (often small-sfx at 2 s) takes for colossal impacts.

- Big SFX batch (59 prompts): small-sfx at a 2 s canvas gave clean single transients for gunshots, explosions,
  grenade clinks and cracks (attack 1-11 ms) - often the best weapon/explosion picks. It also rendered "charging up /
  spinning up ... rising in pitch" as clear rising partials with energy to the end, where medium charges decayed. It
  still failed fanfares and corrupted-voice prompts (steady noise).
- medium did tonal UI well: "three-note notification" came back as exactly three notes; "rising data sweep ending in
  a confirmation tone" as a stepped rise into a held tone; "level up fanfare" as brass-like harmonic stacks.
- Neither model gave a rising 3 s "power on" (medium decays, sfx flat) - impose a gain ramp + synth riser.
- Rhythmic loops ("spinning axe whirling") come back rhythmic but not locked to the loop length: measure the period
  (envelope autocorrelation) and time-stretch so whole periods fit, then make_loop with xfade = one period.
- Tonal synth layers over a tonal take: detect the take's periodicity and build the synth notes on it (`tuned()` in
  assets/last_protocol/build.py) instead of a fixed key.
- Very short clinks/ticks (< 0.25 s, sfx) read only -22..-24 LUFS-M at -1 dBTP; set their foley target there.
- Throughput: with a second sa3-generate process sharing the GPU, each call took ~12-16 s (model load per call).

## Lessons from Scrap County (vehicle set, 2026-12)
- small-sfx at 2-3 s gave steady noise for steel barrel, tyre stack, windshield, barn wall, "car crash" and nitro prompts, but good single
  events for heavy crash, wood fence, sign, plastic, suspension landing. medium was the safe choice for all metal and glass.
- "Constant" skids, scrapes and gravel rolls still swell and drop out on medium (padding 6). Rebuild them with circular granular
  overlap-add of the loud steady windows (`grains()` in assets/scrap_county/build.py) instead of make_loop.
- Engine prompts always rev or drift: synthesise fixed-rpm loops (assets/scrap_county/engine.py).
- medium country punk at 112 / 168 BPM held tempo (within 0.05 BPM) and mostly held E minor; picking the wrap by spectral similarity gave clean seams.

## Lessons from TDRPG goblins and ambience (2026-12)
- medium gives usable long creature voices: scream (1.5 s), dive yell (1.3 s), falling scream (2.5 s) and giggle (1.2 s) all came back with clear partials
  and the pitch curve of the prompt. small-sfx turned the scream and the yell into blocks of noise.
- "Four short giggles" on medium gives ten or more syllables. Cut at the gap after the fourth.
- "Tiny old single cylinder engine" at 8 s with padding 6 stays steady (within 1 dB), but has no firing beat. Use it as dirt under a synthetic firing grid.
- Birds: medium at 1.8 to 2 s gives clean single phrases, small-sfx only noise. Waterfalls at 22 s are steady within 1 dB, leaves and canvas swell by 5 to 15 dB.
- Drones (portal, crystal) fade in and out over 2 to 4 s in spite of padding 6. Generate twice the loop length and cut from the middle.
- "Clay pot thrown through the air" gives a thud, no whoosh. Take the air from a weapon swing.

## Lessons from TDRPG towers and Spirit Bear (2026-12)
- small-sfx at 2 s gives clean single short creature voices (grunt of effort, oof, bear grunt, paw steps, earth thuds). Longer voices (groan, bellow, dying moan) come out as steady noise, take medium at 1.3 to 2 s.
- small-sfx also fails for anything with a sequence or a mechanism (trap armed, winch and latch, flame that catches): noise blocks. medium gives the sequence, move it with its loudest moment to the time you need.
- "Constant" hiss, rumble and hum at 8 to 18 s swell and break off again on medium, in spite of padding 6.

## Lessons from TDRPG hub and travel (2026-12)
- medium wind takes hold nearly all energy below 120 Hz. Tilt them up (shelf at 300 to 700 Hz) and add moving noise bands, or small speakers play nothing.
- "Friendly crystal charging up" on medium always came in C major (C, E, G, several seeds). Shift it to the key of the project. Its rise lasts only the first second and then decays, so the build-up has to be made in post.
- small-sfx at 2 s is very good at hammer on anvil: one clean hit, short ring, all six seeds. Teleport, arrival and glow fading are noise on it.
- Fire, forge and tavern murmur at 24 to 40 s with padding 6 are steady (forge fire within 1 dB on two of four seeds).

## Lessons from TDRPG Romilly ice (2026-12)
- Ice is a strong subject for both models: cracks, shattered blocks, slams and snow hits come back as one clean hit with a dry fall. small-sfx at 2 s gives the deeper body, medium the brighter glass.
- small-sfx fails for "freezing", "frost spreading" and "ice shock wave" (steady noise). medium gives good crackle, but the shock wave is only low rumble and starts slowly.
- Synthetic splinters made of pure partials look and act like beeps when they stand alone at the end. Mix them with short band noise and let them end early.
