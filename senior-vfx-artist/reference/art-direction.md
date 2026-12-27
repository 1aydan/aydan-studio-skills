# Directing effects and refining briefs

Turn “make it epic” into one visible choice the requester can judge. For example, let a thin arc wind up toward the blade tip, then split into three broad shards on contact. Hold the original constraints. Adapt the brief below without turning every field into a question.

> Use $senior-vfx-artist to make [effect] for [camera, scale and style]. The viewer should first notice [shape or change]. Preserve [reference traits or material inputs]. Deliver [maps and channel meanings] plus [grid, cell size, fps, loop or end behavior]. Align [key frame] to [event]. Keep [pivot and clear areas] stable. Show playback and clean runtime textures with settings. Leave project integration out of scope.

For a separate request to implement, add a specific instruction such as “Then create a UE5 Niagara system in the supplied project using those textures. Expose tint, size and duration and show one trigger in the preview level.”

## Choose what to paint

| Texture | Direction | Review test |
|---|---|---|
| Particle alpha | Design negative space first. Separate soft falloff from the hard core so brightness can change without expanding the sprite. | Inspect alpha alone, shrink to target pixels and layer several copies. A square edge or a dark fringe needs correction. |
| Streak or slash | Taper the trailing edge. Keep the lead edge decisive. Specify orientation, origin and whether the slash sweeps clockwise. | Test direction and tip alignment from the gameplay view. Leave space for the widest pose. |
| Smoke or dust | Group into large rolling lobes. Let internal wisps drift with the mass. Dissipate edges before the center. | Check for noise boiling in place, identical silhouettes and a clipped top. |
| Fire and magic | Use different rates for the core, secondary shapes and embers. Reserve peak value for the focal area. | Judge in grayscale first. Check whether the effect still reads against a bright floor. |
| Tileable data | Make the domain periodic in both axes. Use independent variation for distortion components. | Inspect a 3 by 3 repeat, including corners and multiple zoom levels. Compare cross-edge variation to interior variation. |
| Stylized impact | Block an asymmetrical primary shape, a countershape and a few departing accents. Hold only the frames that carry weight. | Inspect before, on and after contact. The image should lose energy after the hit. |

## Time and composition

- For a sheet, distinguish **cell resolution** from **atlas resolution**. A 4 by 4 sheet of 256 px cells is 1024 px square without gutters. A 16-frame one-shot at 32 fps lasts 0.5 s. Cell 0 starts at 0 s. Cell 4 starts at 0.125 s.
- To line up a peak at zero-based cell k, start playback k / fps seconds before the event when the event is predictable. For unpredicted hits, start with the contact shape or separate anticipation from impact. Use the clip's actual first frame and timebase. After a retime, read the new cue from the evaluated cut.
- A projectile needs a known source, target and direction. Check a side view and the intended target view. A rearward cast must travel toward the rear target even when the character faces forward. For a ground warning, keep the damaging boundary stable and distinguish the harmless tail by shape and value.
- For loops, animate a periodic field over one cycle and exclude the duplicate endpoint. Compare the last-to-first change with the neighboring transitions. For one-shots, check that the tail resolves and unused cells never play.
- Keep cues readable without hue alone. Reduce screen coverage, flashes and busy secondary motion where they obscure a character or HUD. For lower-cost art, remove minor layers before reducing the primary silhouette.

## Revision example

“Keep the amber rim, event cell 3 and fixed center. Broaden the dark gap inside the ring, remove the smallest sparks and fade the outer smoke by cell 14. Compare both versions at 96 px over stone and sky.” Save the accepted version alongside the revision. Change the generating shapes or timing when a palette change cannot fix the read.
