# Music - cues, loops, layers, themes (sa3 medium + scripts/music.py)

The skill was built for SFX; this is what changes for game music. Measured on the local install (medium Q8_0,
small-sfx F16, RTX 5070 Ti, 2026-11; tests in `assets/last_protocol_music_direction/tests/`). You cannot hear:
tempo/key/sync numbers are estimates and the melody is a human check - say so on every hand-off.

## Models and canvas limits
| | `medium` | `sfx` (small-sfx) |
|---|---|---|
| Music | Yes - hybrid orchestral, synth, industrial, ambient | No: ignores BPM (60 for a 90 BPM prompt), short canvases fade out early |
| Canvas | 10 s .. **400 s tested, no cap found**; ~20-40 s per take regardless of length (model load dominates) | use only for sound-design layers inside a cue (hits, risers, metal textures) |
`small-music` (`model='music'`) exists in sa3.cpp but is not installed here - ask before downloading, then test it.

What a canvas gives back (padding 6):
- **Every take fades out over its last 1-3 s**; electronic takes often open with a 4-6 s intro/riser. Never loop or
  deliver a raw take edge - crop from the middle.
- Long canvases (> ~90 s) are compositions: quiet intro, builds, breaks (one 95 s take had a full-silence break),
  outro. Tempo and key still hold for minutes.
- Arrangement changes every 10-20 s are normal (drums drop out, a fill). Choose loop windows from the steadiest
  span: print LUFS per 10 s (`loudness(crop(...))`) and read the sheet.

## Prompting music
`<style>, video game soundtrack, <BPM> BPM, <key>, <instruments in order of importance>, <mood words>.`
- **BPM tag works when the prompt has a pulse** (drums, "pulsing arpeggio", "steady toms", "analog pulse"):
  70/100/128/140/160 came back exact. Orchestral, ambient and "calm menu" prompts drift or have no clear pulse
  (72 -> 122.5, 90 -> 120). Always add a rhythmic anchor to anything that must loop or layer.
- Key tag: mostly honoured; relative/parallel swaps (D minor -> D major / F major) are common. Verify with
  `music.key` and reject wrong takes.
- Name the lead instrument ("a lone French horn melody", "slow felt piano melody") - but text cannot write a
  melody. For a recurring theme use a **guide** (below).
- Same rules as SFX: no "loopable/seamless", negations mostly ignored, seeds are the variation tool.

## Tempo, bars, loops
- `music.loop_sec(bars, bpm)`; canvas = loop + 1 bar (crossfade) + ~12 s (intro + outro margin).
- Check the take: `music.tempo(a)` -> bpm, conf (< ~2 = no clear pulse), alt (half/double), per-12 s windows
  (spread = drift). Fit small errors with `music.fit_tempo(a, measured, target)` (pitch kept, keep within ~6 %).
- `music.bar_loop(a, bpm, bars, start=..., xfade_beats=4)` -> sample-exact bar length, crossfade folded into the
  head. Pick `start` after the intro: `music.downbeat(a, bpm, (intro_end, None))`. Starting inside an intro riser
  gave a 4 LU energy jump across the wrap.
- Order: dcblock/hp -> normalize (limit) the whole take -> `bar_loop` -> gain-only trim. A limiter after looping
  breaks the wrap.
- QA: `music.check_loop(path, bpm, bars)` (length, wrap jump, first vs last 4 s within 2 LU, tempo near the grid,
  key estimate) must return no issues; Read `music.seam_png(path, png)` (last/first 8 s with the seam centred).
- check_loop does NOT see holes inside a loop: takes break mid-take (2-5 s silences, 1 s dropouts) and a loop
  window across one passes it. Pick windows from a 1 s loudness profile (ebur128 momentary, smoothed) over ALL
  layers and reject dips > ~11 dB below the loop median (real breaks measured 12-55 dB, busy stabs 5-10 dB) -
  see `assets/last_protocol_music_act3/build.py` (`profile`, `rank_windows`). Long canvases (85-120 s) gave most
  of the clean windows.
- Explore siblings at 0.5-0.55 from a dense combat take stay about as busy (onset density) as the parent; 0.62 was
  no thinner and a low-passed init lost the phase lock and key. Sparse explore beds need ears or a text-first order.

## Longer than one generation
Canvases up to 400 s mean most loops are one take. To grow a chosen take: `music.extend(src, out, total, prompt,
seed=...)` continues with sa3 inpainting from `dur - 4 s` (regenerates the take's fade - continuing after the fade
left a dip/gap; from dur - 4 s it was seamless and kept the tempo). `context=` conditions on only the last N s for
very long pieces. Or stitch takes of one prompt + seed family on bar lines: `music.stitch([a, b], xfade=bar_sec)`
after `fit_tempo`. Then `bar_loop`.

## Layers (explore / combat, boss phases, intensity tiers)
Layers must share key, BPM, length and start so the engine can run them in sync and crossfade.
1. Generate the layer with the clearest pulse first (usually combat), 4 seeds, pick by tempo/key/steadiness.
2. Derive the sibling from the **full take** by audio-to-audio: `music.layer(take, out, prompt, strength=0.5-0.55)`.
   Measured: 0.4 = near copy; 0.55 = new arrangement, phase-locked, same tempo + key; 0.7 drifts (lag up to
   0.45 s, key flips). "No drums, soft pads" in the explore prompt thinned the transients as intended.
3. Cut both with the same `start` and bars. Check `music.sync(a, b)` (|best_lag_s| <= 0.02 or corr0 >= 0.8 x
   best_corr; unrelated takes score 0.01-0.05, siblings 0.15-0.4) and `music.harmony(a, b)` >= 0.8 (0.98 measured).
4. Weak-pulse material (pads, slow orchestra) gives no usable sync numbers - add a pulse or check by ear.

## Themes (leitmotifs) - guides
`music.guide(melody, bpm, chords, bars=...)` renders a plain synth sketch (saw lead, triangle pad, square pulse) from
note lists `[(midi or None, beats)]`. Keep a project's motifs in ONE file (e.g. `assets/<project>_music_direction/
motif.py`) and transpose from it. Orchestrate with `sa3.generate(prompt, out, model='medium', init=guide,
init_noise=0.65-0.75, padding=6)`: 0.6/0.75 kept the guide's bar grid and harmony (`music.harmony` 0.81), 0.85 lost
it (0.60). The contour of the melody must be confirmed by ear.

## Loudness, format, naming (defaults - a project bible overrides)
- WAV 48 kHz / 24-bit / **stereo**; read takes with `au.read` (resamples 44.1 -> 48 k), write with `au.write`.
- Integrated loudness, -1 dBTP: explore/menu beds -18 LUFS-I; combat layers -16.5 (1-2 LU over their explore
  layer); boss/intense -16; cinematics -16..-17; stingers -14 (< 3 s: -12 LUFS-M max).
- `MUS_<Name>_<Layer>.wav`: Layer = Explore | Combat | Intense | P1..P4 | Loop | Full | <StingerName>.
- Non-loops: natural decay, or cut on a bar line + exponential fade >= 1 bar (min 2 s; stingers >= 0.5 s), end
  <= -60 dBFS, <= 250 ms dead air (`qa.analyze(kind='oneshot')`). Stingers that play over music use open fifths /
  octaves (no third) so they fit any key; game-over style "swell" takes often lack an onset - layer a hit.
- Music takes are bass-heavy (presence ~-28 dB vs the low band). Decide one house EQ per project after listening
  in game - not per track.

## QA expectations for music
Per loop: `check_loop` clean, seam PNG read, tempo/key estimates + seeds + strengths recorded in notes.md. Per layer
set: sync + harmony numbers, loudness table, one sheet with all layers. Per delivery: audition page
(`qa.audition(paths, html, kind='music')`), and an explicit request for a listening pass.

## Field lessons (Last Protocol themes composer, 2026-11)
- **Guide-init canvas = guide length** (`padding` does not extend it) and the take fades over its last 1-3 s: render
  the guide 1-2 bars longer than the cue needs (rest bars + held pad), then cut.
- **90 BPM with 8th-note ostinatos fools `music.tempo`**: it reads 60 / 120 / 180 (the exact 90 BPM LEGION guide reads
  60). Judge by flux autocorrelation peaks instead: 0.67 / 1.33 / 2.67 s (90 grid) vs a 0.5 s peak (120 grid).
- Give an 85 s loop a **130 s canvas**: at loop + 15 s there was no room to move the window past breaks.
- Pick the loop start with `check_loop` on the built loop for several bars, not only from raw-take edges: post-loop
  edge numbers differed by up to 2 LU from the raw scan.
- Sparse explore sibling: sparse words ("no drums, sparse distant clanks, drone") at **0.55** thinned the layer and
  stayed phase-locked; the same words at 0.62 flipped the key and broke the edge match.
- A loop crossfade of correlated material raises true peak ~1-2 dB: limit the full take 2-3.5 dB under the ceiling
  before `bar_loop`, or the gain-only trim misses the LUFS target.

- **A 1 s (or max-of-0.5 s) profile hides short stops**: ECHO P2 had eight 0.25 s full stops (-70 dB) on beat 4-and
  that the window scan passed; a 100-125 ms RMS envelope shows them. Periodic on the grid + carried into the a2a
  sibling and the `extend` continuation = a written stop-time figure, not a dropout - keep it but flag it for ears.
- **Non-loop endings**: look at the take past the last theme bar before cropping. The credits take went silent for 1 s,
  re-attacked the final chord and rang out a button; splicing beat 3 -> beat 3 of the same chord removed the gap and
  kept the natural ring (a crop before the re-attack cut the cue mid-sustain).

## Field lessons (Last Protocol act1 composer, 2026-11; code in `assets/last_protocol_music_act1/build.py`)
- **Theme overlays need level**: a melody-only motif mixed into a sibling's init at -6 dB left no trace at a2a 0.55-0.6
  (theme-note energy in the theme bars = control). At **0 dB, 0.55** the notes survived (ratio 4-67x vs ~1-2 control).
  Measure it (energy of the motif's long notes in the theme bars vs other bars); the timbre still needs ears.
- On a guide-made anchor put overlays on the **guide's bar grid** (bar k at k x bar): the take's strongest onset was
  half a bar off.
- Key bias: "G minor" / "A minor" prompts at 96-110 BPM came back D-centred about half the time (L2/L3). More text
  seeds on 100-130 s canvases found in-key takes; a chord-only guide (key pin, 0.7) gave long silences and still drifted.
- A break that sits in every window can be **edited out**: remove whole bars from every layer and stitch with a 1-bar
  equal-power crossfade (`build.py` `cut`). The bar grid and the layer lock are kept; render the splice region and
  look at it.
- `music.tempo` reads dotted / 3-3-2 ostinatos as 4/3 of the BPM (110 -> 146.6). Confirm with the 2-bar lock: flux
  autocorrelation at exactly 2 bars minus its value 1.5 % either side (`two_bar_lock`: 0.21-0.26 at the grid vs
  0.02 at 4/3).
- Phase lock of a sparse explore layer: `music.sync` (onset flux) reads 0.03-0.1 even for true siblings. The mid-band
  (150 Hz-1.8 kHz) loudness-envelope correlation (`env_lock`) peaked at lag 0 on every sibling (0.2-0.6).
