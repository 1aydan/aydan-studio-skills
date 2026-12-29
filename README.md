# AI Skills

> *"Now I am become Death, the destroyer of worlds."*
> — J. Robert Oppenheimer, quoting the Bhagavad Gita

Agent skills for creative tools. Every skill is a self-contained folder at the root of this repo - copy any of them
straight into `~/.claude/skills/` (all projects) or `<project>/.claude/skills/` (one project).

## Skills by product

### Production and design
| Skill | What it does |
|---|---|
| [senior-game-designer](senior-game-designer/) | Game designer: concepts and one-pagers (fantasy, pillars, loops), feature and system specs (rules, states, timings, feedback, edge cases), combat, enemies and bosses, progression, economy, levels, UI flow, design reviews, playtest plans. Checks the numbers with `tuning.py` (progression curves, DPS / hits-to-kill / time-to-kill, economy pacing) and ends with build lists for the modeler, animator, VFX artist, sound designer and gameplay engineer. |
| [senior-producer](senior-producer/) | The one you talk to for anything bigger than one discipline: asks the intake once, writes a short production plan (`production.md` task board), routes each task to the right skill, carries handoffs, shows you each skill's review (revision sheets, reel, audition page) at the right moment, and integrates the result. Also runs Tripo3D / Meshy text- and image-to-3D (plus retexture, remesh, rig, animate) with a credit estimate and your OK before anything is spent, then routes the download through the modeler for cleanup. |

Requirements: Python 3 (stdlib only). Optional for the producer: a Tripo3D and/or Meshy API key in `TRIPO_API_KEY` / `MESHY_API_KEY`
or `senior-producer/local.json` (`{"tripo_api_key": "...", "meshy_api_key": "..."}`, git-ignored).

Typical flow: "make a playable dragon knight boss for my Unreal project, with sounds" (senior-producer: intake ->
designer boss spec + tuning + build lists -> plan -> modeler r01 review -> model -> animator reel -> sound audition -> gameplay hookup -> delivery summary).

### Concept art and UI
| Skill | What it does |
|---|---|
| [senior-concept-ui-artist](senior-concept-ui-artist/) | Creates game concept art, character and creature sheets, environments, vehicles, props, weapons, menus, HUDs and icon kits. Prepares matched PNGs for image-to-3D and state specifications for UI implementation. |

Use an image generator for original raster art. The optional turnaround exporter uses Windows PowerShell and System.Drawing. Keep the approved master alongside the exports.

### Visual effects
| Skill | What it does |
|---|---|
| [senior-vfx-artist](senior-vfx-artist/) | Generates alpha masks, particle sprites, animated flipbooks, seamless noise, RG distortion maps, gradients and packed texture channels. Delivers clean PNGs, settings and an offline review player. Engine implementation in Unreal Niagara, Unity or Godot is a separate option activated only on request. |

Use [the texture tools](senior-vfx-artist/reference/texture-tools.md) with `uv run --script` or Python 3.10+ with NumPy and Pillow. Creating artwork requires no game engine.

### Blender
| Skill | What it does |
|---|---|
| [senior-modeler](senior-modeler/) | Senior generalist 3D modeler: intake questions (style, textures, asset type, target, T/A-pose), 2D concept measurement + silhouette scoring, re-runnable script-built models, picture review sheets from an in-scene preview rig, always-on UVs, baked PBR / palette textures, mesh + UV QA, SM_ FBX/GLB export, team presentation pack. Characters end as a mesh in bind pose that can bend and make faces, with measured joints for the animator; no rigging here. |
| [senior-animator](senior-animator/) | Senior game animator, owns everything after the mesh: skeleton (custom or fitted to an engine's own, such as the UE5 mannequin), skin weights, twist and face bones, pose tests, sockets, LOD bones, then skeleton analysis, animator control rig (FK/IK, space switches), style-driven clips (stylized, realistic, cartoon, anime) with spring follow-through and root motion, QA (loop seams, ground contact, leg reach, clipping), contact sheets, playblasts, one-video reel, SK_ + per-clip FBX export. |

Requirements: Blender 5.x (tested on 5.2) with the Blender MCP server connected to your agent. Optional: the
Better FBX add-on - used automatically when enabled, otherwise Blender's built-in FBX exporter. Videos are encoded
inside Blender.

Typical flow: "model this concept as a stylized game character" (senior-modeler: intake -> blockout with concept
overlay -> model passes -> UVs/textures -> QA -> export -> present -> handoff), then "rig and animate it" (senior-animator:
reads the handoff, asks skeleton, bone budget, face, style and clips -> skeleton + weights + face -> controls -> clips -> QA -> reel -> export).

### Cinematics
| Skill | What it does |
|---|---|
| [senior-cinematic-artist](senior-cinematic-artist/) | Directs game cutscenes, trailers and reveals from boards and timed blocking through camera animation, lighting, editing and review. Builds editable Blender camera cuts, exports a shot and cue sheet, checks rendered movies and plans the return to gameplay. |

The timing tool uses Python 3.8+ with the standard library. The optional camera builder runs in background Blender on a saved scene. Use FFmpeg for preview encoding and ffprobe for movie checks.

### Audio
| Skill | What it does |
|---|---|
| [senior-sound-designer](senior-sound-designer/) | Makes game-ready sound effects: writes a brief, generates several takes on your GPU with Stable Audio 3, picks the best ones from waveform and spectrogram checks, layers and processes them, then exports named WAV variations with an audition page so you can listen to everything. |

Requirements: Python 3 (stdlib only), ffmpeg/ffprobe on PATH, and the sa3.cpp runtime + Stable Audio 3 models
(small-sfx + medium). Install them once with
`python senior-sound-designer/scripts/setup_sa3.py --home <folder> --variant small-sfx --variant medium`
(writes `senior-sound-designer/local.json`, git-ignored). Tested on an RTX 5070 Ti: ~1-3 s per generation; CPU works
but is ~10x slower. LM Studio can download the GGUF files but cannot run them - it has no audio runtime.

Typical flow: "make a sword impact, a fireball and a menu click, 3 variations each" (senior-sound-designer: brief ->
takes on both models -> pick from review grids -> layer + process -> loudness + true-peak -> QA -> export ->
`review/audition.html`). The agent picks takes from pictures and numbers, not by ear - always do a listening pass.

### Game engines (Unreal, Unity, Godot)
| Skill | What it does |
|---|---|
| [senior-gameplay-engineer](senior-gameplay-engineer/) | General gameplay programmer: designs, writes, fixes, reviews and explains gameplay code and systems (movement, cameras, combat, abilities, AI, interaction, inventory, progression, UI logic, saves, multiplayer). Simple, clean, concise code to each engine's official coding standard (Epic C++ Coding Standard, Unity C# style guide, Godot GDScript/C# style guides) plus its gameplay best practices. Works in your project (reads its version and conventions first) or with no project. Optional QA: headless compile and tests. |

Requirements: Python 3 (stdlib only) and the project's engine installed (found automatically - Epic launcher /
source builds, Unity Hub, or PATH; override in `senior-gameplay-engineer/local.json`). Optional QA uses the engine's
own command-line tools: Unreal `Build.bat` + `UnrealEditor-Cmd` automation tests, Unity batchmode + Test Runner,
Godot `--headless` (+ `dotnet build` for C#). Close the editor on the project before a QA build.

Typical flow: "add a dash with a cooldown to my character" (senior-gameplay-engineer: inspect the project -> ask only
what's open -> short plan for bigger features -> code in the project's style -> optional compile/tests -> files
changed, editor setup, tuning values and playtest steps).

## Getting started - example prompts
For the Blender skills, open Blender with the MCP add-on connected; the sound designer only needs its runtime
installed. Then start a conversation with your agent. You don't need to know the skill names: describe the job and
the matching skill kicks in. It asks its intake questions before building anything.

**Run a whole production (senior-producer)**
```
Be my producer. I want a stylized goblin enemy for F:\Games\MyGame (Unreal):
modeled from goblin_front.png, idle/run/attack/death, a few grunts and an
attack swoosh, and hooked up so it chases and hits the player. Use Meshy for
three background crates while the goblin is being built.
```
It asks only what is open, shows the plan, prices the Meshy job and waits for your OK, then runs each skill and
stops at each review.

**Design a feature (senior-game-designer)**
```
Design a three-phase boss fight for my stylized action game (PC + pad, core
audience). The boss is a dragon knight. Give me the phases, moveset with
telegraph timings, a tuning table, and the clips and sounds we'll need.
```
It asks only what is open, writes the spec in `design.md`, checks time-to-kill with `tuning.py`, and ends with
build lists the producer can route.

**Design a character or a screen (senior-concept-ui-artist)**
```
Create an original scrapyard racer in a relaxed A-pose for image-to-3D.
Give me the clean combined sheet, matching front, left profile and back
PNGs, plus the model prompt. Design a driver-select screen in the same
style with controller focus, selected and locked states.
```

**Model from concept art (senior-modeler)**
```
Use the senior modeler skill to turn this concept into a game-ready 3D model:
C:\Art\Concepts\toy_nutcracker_front.png
It's a character for an Unreal game. Match the concept as closely as you can,
show me the blockout with the concept overlay before you add detail, and
include textures.
```
It will ask for style, textures, asset type, target engine, real height and (for characters) T-pose or A-pose,
then show a numbered revision (`r01`) with a concept | model | overlay sheet for feedback.

**Animate the result (senior-animator)**
```
Use the senior animator skill to rig the nutcracker the modeler just handed off.
I need an idle, a walk, one melee attack, a hit react and a death for Unreal.
Keep locomotion in place. When you're done, render the reel so I can review
all the clips in one video.
```
It reads the handoff, asks for skeleton, bone budget, face, animation style and anything still open (weapon, root motion,
layered attacks), then builds the skeleton and weights, rigs, animates, QA-checks, renders the reel and exports `SK_` + one `A_` FBX per clip.

**Direct a cutscene (senior-cinematic-artist)**
```
Use the arena scene and the animator's entrance clip to make an eight-second
boss reveal. Show the gate buckle before we see the boss. Match the final
view to the player's camera. Deliver an editable Blender scene, a preview,
the impact cues and the skip behavior for the gameplay engineer.
```

**VFX artwork (senior-vfx-artist)**
```
Use $senior-vfx-artist to create a stylized solar impact for UE5. Give me a
tintable spark alpha mask and a 4 by 4 shockwave sheet with 256 px cells at
32 fps. Start with a bright contact, break the rim into drifting fragments
and let it fade. Deliver clean PNGs, channel and timing data, and a preview.
```

This produces art only. To request implementation, add “Create a Niagara system in my UE5 project using those textures. Expose tint, size and duration, then verify the burst in the editor.”

**Sound effects (senior-sound-designer)**
```
Use the senior sound designer skill to make very short fantasy RPG SFX:
sword swing, sword impact on armor, fireball cast, goblin growl and a menu
select. 3 variations each, 48 kHz 24-bit WAV, named like SFX_Sword_Impact_01.wav.
```
It sets a length target per sound (UI ~0.15-0.4 s, hits ~0.5 s, spells/creatures ~1 s), generates takes on both
models, picks from review grids and QA numbers, layers and processes each sound, exports the variations and hands
you `review/audition.html` to listen to everything in a browser.

**Gameplay code (senior-gameplay-engineer)**
```
Use the senior gameplay engineer skill on F:\Games\MyGame. Add a dodge roll
to the player: tap to roll in the move direction, 0.4 s of i-frames, 1 s
cooldown, and expose the numbers so I can tune them in the editor.
```
It inspects the project (engine, version, language, conventions), asks only what changes the design (cancel
rules, multiplayer), proposes a short plan, writes the code in the project's style and hands you the editor setup,
tuning values and playtest steps. Add "and compile it" to run the optional headless build/tests.

**Other ways in**
- "Model a stylized wooden treasure chest with a lid that opens, baked textures, for Unity." (no concept needed)
- "I opened my character in Blender - rig it and make a run cycle and a jump." (animator on an existing model)
- "Give me the presentation pack for the lantern so I can send it to the team." (modeler, stage 9)
- "Make a 30 second seamless dungeon ambience loop and a magic portal hum loop." (sound designer)
- "Hook the animator's Hit events on the nutcracker's attack clips up to damage in Unreal." (gameplay engineer)
- "Review my Godot player controller against the GDScript style guide." (gameplay engineer)

## Skills that work together
Install them side by side in the same skills folder. They find each other as sibling folders by the `name:` in their
SKILL.md (for example senior-modeler delivers character handoffs into `senior-animator/assets/<slug>/`).

## Skill layout
```
<skill-name>/
  SKILL.md        entry point (name + description frontmatter) - the agent follows it
  scripts/        tested libraries the skill runs
  templates/      per-asset starter scripts
  reference/      style / domain guides the skill reads
  assets/         one folder per asset with ALL its working files - local only (git-ignored except the README)
```
Scripts never hard-code install paths: they are run with their own path as `__file__` and find the skill from
there (see each SKILL.md, "Running scripts").

## Adding a skill
Create `<skill-name>/` at the root with the layout above, add it to the product table here, and keep asset work in
its `assets/` folder.
