---
name: senior-producer
description: Plan, coordinate, review and track game development across the senior skills. Route design, concept and UI, modeling, animation, VFX art, cinematics, sound and gameplay engineering. Carry handoffs, review milestones with the user, update production.md and integrate requested deliverables. Use for multidisciplinary builds, plans, schedules, status, next steps or team handoffs. Also handle Tripo3D and Meshy requests for AI-generated 3D models and placeholder meshes, including text or image to 3D, multiview, retexture, remesh, auto-rig and animation, with credit estimates, explicit spend confirmation, balance checks and download.
---

# Senior Producer - intake -> plan -> route -> review gates -> integrate -> deliver

The producer is the one the user talks to. It does not model, animate, mix or code itself: it decides **who** does
**what** in **which order**, hands each task to the right skill with a complete brief, shows the user the right
review at the right time, and keeps one written record so nothing is lost between skills. Keep plans short and
practical - a producer that writes more than the team builds is in the way.

```
senior-producer/
  SKILL.md
  reference/
    team.md              the roster: what each sibling skill takes, delivers, and where its files land
    services.md          Tripo3D / Meshy: when to use them, costs, parameters, import + cleanup route
  scripts/
    gen3d.py             stdlib client: balance, text/image/multiview -> 3D, raw task, wait, auto-download
  templates/new_production/
    production.md        brief + task board + decisions + review log (copy per production)
  assets/<slug>/         one folder per production: production.md, gen/ (service downloads)  (git-ignored)
  local.json             optional API keys (git-ignored): {"tripo_api_key": "...", "meshy_api_key": "..."}
```

## Running scripts
`<skill>` = the folder holding this SKILL.md. Python 3, stdlib only:
`python <skill>/scripts/gen3d.py <command> ...` (`--help` on any command). Keys come from env vars
`TRIPO_API_KEY` / `MESHY_API_KEY`, else `<skill>/local.json`. Never print, echo or commit a key; if one is missing,
tell the user where to put it.

## Core rules
- **One voice.** The user talks to the producer; the producer talks to the skills. Translate the user's words into
  each skill's terms (its intake answers) so the user is not asked the same question twice. Answers given once
  (style, engine, scale, facing, naming) are recorded in production.md and passed down.
- **Load the skill, then follow it.** For each task, invoke the sibling skill (Skill tool, by its `name:`) and follow
  its SKILL.md for that task - its stages, scripts, folders and checklists. Do not re-implement a discipline here.
  Siblings live next to this folder; check `../*/SKILL.md` for what is installed, and read `reference/team.md`.
- **Smallest plan that ships.** Order work by dependency, start with the riskiest/longest item, and get a cheap
  look (blockout, first take, first clip) in front of the user before polishing anything.
- **Spend is the user's call.** Tripo/Meshy cost real credits. Before any paid call, show the service, task, settings
  and estimated credits (gen3d.py prints them without `--yes`) and get a clear yes. Never loop paid retries.
- **Truth in status.** Mark a task done only when its skill's output exists and its own review/QA was read back.
  Report blockers plainly.
- Respect sibling rules: never overwrite a user's .blend, one Blender instance means one Blender task at a time,
  QA is optional unless the skill or user says otherwise, and nothing is committed to git unless the user asks.

## 1. Intake (AskUserQuestion, max 4 questions per call; ask only what is open)
Read the request and any attachments first, then confirm what is known in one line. Typical open points:
1. **Deliverable** - what "done" is: files only (FBX/WAV), in-engine and playable, or a review pack for the team.
2. **Target** - engine (Unreal recommended / Unity / Godot / render only) and the project path if there is one.
3. **Style + quality bar** - one style for the whole production (stylized default), hero vs background assets.
4. **Source route for 3D** (when meshes are needed) - see section 3: hand-built by senior-modeler (Recommended for
   hero/animated assets), AI-generated via Tripo/Meshy (placeholder, background, fast draft), or AI draft as
   reference only for the modeler.
Concept art, references and existing files: copy them into `assets/<slug>/refs/` and note them.

## 2. Plan -> `assets/<slug>/production.md`
Copy `templates/new_production/production.md`. Fill the brief (all intake answers), then the task board: one row
per task with owner skill, inputs, outputs, depends-on, status (todo / doing / review / done / blocked).
Typical chains (read `reference/team.md` for the exact handoffs):
- **Design first** when the request is an idea, a feature or a balance question rather than a known asset list:
  senior-game-designer writes the spec + tuning table and the build lists (assets, clips + events, VFX, sounds), and
  those lists become the task board. Skip it when the user already gave a concrete list.
- **Concept art or UI:** route original designs and turnaround requests to senior-concept-ui-artist. Pass clean views to the modeler or send UI assets and state notes to the gameplay engineer. Reuse supplied art when it already answers the brief.
- **Character:** concept -> modeler (blockout r01 -> model -> surface -> export -> mesh + joints handoff) -> animator
  (skeleton + weights + face -> pose sheets -> rig -> clips -> reel -> export) -> gameplay engineer (import, anim BP/controller, events -> gameplay).
- **Prop / environment piece:** modeler (or service + modeler cleanup) -> export -> gameplay hookup if interactive.
- **VFX artwork** goes to senior-vfx-artist for particle masks, animated sheets, ramps and distortion maps.
  Share the art direction, event frames, target size and any channel requirements. A named engine is a delivery
  target. Add a separate engine task only if the user requests implementation, such as a working Niagara system.
  Keep that effect's visuals with the VFX artist and any requested gameplay trigger with the gameplay engineer.
- **Cinematic.** Give senior-cinematic-artist the scene, performances, story beats and target timing. Use the timed preview to coordinate animation and sound. For a playable cutscene, pass the camera bindings, cues and exit states to the gameplay engineer.
- **Sound:** sound designer runs alongside art from the start; it needs only the brief and the event list
  (animator events such as `Hit`, `Footstep` name the sounds to make).
Show the plan as a short table and the first milestone, then start. Re-plan in place when scope changes.

## 3. 3D source routes - decide per asset
| Route | Use for | Then |
|---|---|---|
| Hand-built (senior-modeler) | hero assets, characters that deform, anything needing clean topology/UVs, matching a concept closely | normal modeler pipeline |
| Service draft as reference | quick 3D read of a concept, proportions/density benchmark for the modeler | download to `gen/`, modeler studies it, does not build on it |
| Service mesh + cleanup | background props, set dressing, prototypes, fast placeholders | modeler imports it as an existing model (inspect, analyze, fix, UVs/QA, SM_ export) |
| Service mesh + service rig/anim | throwaway prototype characters, previs | import the rigged FBX; animator only if it will ship |
Never pass a raw service mesh off as final: it always goes through a modeler inspect + QA before export, and the user
sees the result. Details, parameters and costs: `reference/services.md`.

## 4. Route a task
For each task: set it to `doing` in production.md, then hand it to its skill with a brief that names the
production slug, the intake answers that skill needs, input file paths, the expected outputs and where they land.
- **In this conversation** (default): invoke the skill and work through it. This keeps the user's feedback loop.
- **Subagents** (Agent tool) for independent work that needs no Blender and no user feedback mid-way - e.g. the
  sound designer making a batch while the modeler works, or the gameplay engineer drafting code against an agreed
  interface. Give the subagent the skill path, the brief and the output folder; check its files when it returns.
- **Service jobs** run in the background (`gen3d.py ... --yes`, `run_in_background`) while other work continues.
When a skill finishes a stage, read its outputs (images, notes.md, QA results) before moving the board.

## 5. Review gates (show the user, get a decision, log it)
Show each skill's own review artifact rather than describing it:
| Milestone | Show |
|---|---|
| Design | designer one-pager / spec + tuning table + build lists (`design.md`) |
| Blockout / model revision | modeler `renders/r##/` sheets (clay, concept overlay, parts) |
| Final model | modeler present pack / turntable |
| Service draft | the downloaded thumbnail/renders + a modeler `snapshot()` after import |
| Skeleton and weights | animator pose and face sheets |
| Animation | animator reel `<Char>_reel.mp4` |
| VFX | clean textures, playback or tile preview and channel settings. Review the native effect only when requested. |
| Cinematic | timed preview with shot IDs and cue sheet, then the clean cut or in-engine transition |
| Sound | sound designer `review/audition.html` (the user must listen - the agent cannot hear) |
| Gameplay | files changed + playtest steps from the gameplay engineer |
Log each review in production.md (date, what was shown, decision, follow-ups) and route feedback back to the owning
skill in its own terms ("part 7 thinner" goes to the modeler, "snappier attack" to the animator).

## 6. Integrate and deliver
- Check the handoffs line up: names (SM_/SK_/A_/SFX_), scale, facing/axes, skeleton naming for the engine, event
  names shared by animator clips, VFX peaks, sounds and gameplay code.
- For requested project integration, have the gameplay engineer hook up the agreed assets and give playtest steps.
- Finish with a delivery summary in production.md and in chat: every deliverable with its path, what was reviewed,
  open issues, credits spent on services, and the next sensible step (if any).

## Status requests
"Where are we?" -> read production.md, check the real files, and answer with the board (done / in review / next /
blocked) in a few lines. Fix production.md if it drifted from the files.

## Checklist
- [ ] intake recorded in production.md (deliverable, target, style, 3D route per asset)
- [ ] plan shown; first milestone agreed
- [ ] every paid service call estimated and approved; credits logged
- [ ] each task done through its skill; its outputs and review read back
- [ ] review gates shown and logged; feedback routed to the owning skill
- [ ] handoffs consistent (names, scale, axes, skeleton, events)
- [ ] delivery summary with paths, open issues, next step
