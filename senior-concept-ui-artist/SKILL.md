---
name: senior-concept-ui-artist
description: Design and generate game concept art and UI assets. Use for character or creature turnarounds, image-to-3D reference packs, environment keys, props, vehicles, weapons, menu mockups, HUDs, UI toolkits, component kits, icons and visual design reviews. Includes brief refinement, matched view exports and handoff to a modeler or UI engineer.
---

# Senior Concept & UI Artist

## Choose the deliverable

Read the request, project art, existing UI and references that affect this job. Separate the parts to preserve from the parts open to design. Distinguish exploratory art, a model reference, a screen mockup and a kit of reusable assets. When the request is for art, produce the images. A prompt alone completes a prompt-only request.

Preserve explicit choices. Resolve consequential unknowns such as an existing rig pose, required screen dimensions or a mandatory likeness from project evidence first. Ask about remaining blockers together. State reasonable defaults and proceed when choices are reversible.

Read the relevant file under `reference/asset_types/`. Combine guides only where the deliverables overlap.

| Work | Guide | Default result |
|---|---|---|
| Human, humanoid, dressed robot | [Character](reference/asset_types/character.md) | Matched turnaround and three separate views |
| Animal, monster, nonhuman rig | [Creature](reference/asset_types/creature.md) | Anatomy, contact points and unobstructed profiles |
| Location, architecture, modular set | [Environment](reference/asset_types/environment.md) | Gameplay view, layout and kit breakdown |
| Item, furniture, pickup | [Prop](reference/asset_types/prop.md) | Form, scale, parts and use states |
| Handheld weapon or shield | [Weapon](reference/asset_types/weapon.md) | Profile, sections, grip and attachments |
| Car, ship, mountable machine | [Vehicle](reference/asset_types/vehicle.md) | Aligned views and moving components |
| Menu, inventory, dialogue, UI components | [UI screens](reference/asset_types/ui.md) | Mockup, interactive states and implementation specs |
| UI toolkits, including HUD and menu kits | [Toolkit exports](reference/asset_types/ui.md#required-ui-toolkit-exports) | A separate transparent PNG for every state and one combined PNG showing all states |
| In-game overlay, reticle, gauges | [HUD](reference/asset_types/hud.md) | In-context tests and isolated overlay elements |
| Icon set, badges, input glyphs | [Icons](reference/asset_types/icons.md) | Size-tested singles and indexed preview |

## Direct the work

1. Refine rough requests with [prompt patterns](reference/prompting.md). Define the visual idea in a sentence the user can evaluate. For a set, vary silhouette, construction, palette and role. Hold camera, value range and finish together. Use an approved image as a style reference where helpful.
2. Establish a work folder at `assets/<slug>/` next to this file, or the requested destination. Reuse the production slug. For batches give each subject its own folder. Keep approved art intact when revising. The [starter](templates/new_asset/notes.md) covers the brief, changes, review and downstream handoff.
3. Use the host's image generator for painted or rendered art. Use native design tools or editable vector/layout files for exact geometry, type, repeated symbols and interactive states. Write the final generation prompt and reference roles beside the art. If a tool is unavailable, identify the missing output honestly.
4. Inspect the actual result at intended size and close up. Check the type guide's failure cases. Fix failed views or states before packaging. Make targeted revisions with the accepted image as an anchor. Save new attempts as `source/r02.png` and so on. Recheck related views, icons and states after a change.
5. For a 3D-bound character, follow [turnaround export](reference/turnaround.md). Deliver `combined.png`, `front.png`, `side.png`, `back.png`, direction metadata and a short model prompt. Keep review graphics out of the model inputs. For other assets match the export to the receiver and the relevant guide.
6. For every UI toolkit, verify that the planned states, individual PNGs and combined PNG match before delivery. Provide links to the combined PNG and the individual files or their archive.
7. Show the result and give usable file paths, prompt, chosen assumptions, unresolved discrepancies and checks actually performed. Keep implementation and third-party uploads separate from an art request.

## Hand off

- **senior-modeler** receives single-view images, orientation, size in metres, materials, movable parts, pose, what of the face moves (open mouth and closed eyes on a detail view) and hidden-side assumptions. Mark inferred geometry. If the project uses the sibling's convention, the asset faces -Y with Z up.
- **senior-producer** receives the approved folder, view order and any missing angles. A generation prompt and a set of references can be delivered entirely offline.
- **senior-vfx-artist** receives approved shapes, palette, screen scale, protected HUD regions and state changes for particle masks, animated sheets and other effect textures.
- **senior-gameplay-engineer** receives UI assets with dimensions, state names, anchors, slice margins, fonts and input behavior. Return unresolved flow or interaction decisions to **senior-game-designer**.

Keep reusable material here. Store production-specific art, review pages, notes and prompts under `assets/`.
