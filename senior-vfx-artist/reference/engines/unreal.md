# Unreal Engine 5 · Niagara

Use the installed editor, a connected editor bridge or supported project automation. Inspect an existing system, emitter, material and content path first. Prefer project naming such as `FXS_` or `NS_` where established. Confirm what the bridge can actually create, edit, compile and save. If only import is supported, report exactly which native objects remain to be authored. Keep .uasset editing inside Unreal.

## Worked request

> Create a Niagara impact system for UE5 using your own textures.

1. Generate an original transparent shockwave sheet and a separate spark mask. For example, use 16 frames at 32 fps in a 4 by 4 grid, 256 px cells and zero gutter. Check the art before importing it. Use one material per distinct sampling or blend requirement, reusing project masters where possible.
2. Import the PNGs into the requested content folder. Verify alpha survived compression. Turn off sRGB for sampled mask data. Keep color RGB in the project's color workflow. Check clamping and mip behavior on the sheet. Preserve data channels during compression.
3. For a simple impact, create an unlit translucent sprite material compatible with Niagara sprites. Multiply sampled color by Particle Color RGB and an intensity parameter for emissive. For a white mask, use particle tint directly. Feed the appropriate coverage channel times Particle Color A to opacity. Match the texture sampler to the import settings. The generator provides straight alpha, so omit any unpremultiplication meant for premultiplied bakes.
4. Create the Niagara System with a one-shot emitter. In Emitter Update schedule one instantaneous burst of one particle. In Particle Spawn initialize lifetime to 0.5 s and set size, color, pivot and orientation. For a floor ring align to the surface. Use camera facing for a screen-facing burst. Choose world space for a detached hit.
5. In the Sprite Renderer assign the material and set Sub Image Size to X 4, Y 4. Drive the renderer's Sub Image Index in Particle Update using SubUV Animation or an equivalent age calculation. For the example, use integer frames 0 through 15 exactly once. Start with frame blending off. Avoid double animation in the material. Inspect one cell at a time before adding interpolation.
6. If sparks support the design, add a second burst using the separate mask, varied outward velocity, drag and a shorter size and opacity envelope. Expose useful user parameters such as `User.Tint`, `User.Size` and `User.Intensity`. Bind and test each. Use a single duration control for both frame progression and lifetime when exposing duration.
7. Compile and save materials, emitters and system. Verify a real activation in context, the final cell, completed state and repeated activation. Check bounds at the largest intended scale, especially for GPU simulation. Record the system's content path and any animation or gameplay trigger expected by the engineer.

For a loop, choose emitter behavior and particle lifetime deliberately. Avoid accumulating particles indefinitely. For a ribbon, test fast motion, teleports and restart so no line stretches back to a previous location.

Use the version selector in Epic's [flipbook and sprite setup](https://dev.epicgames.com/documentation/unreal-engine/niagara-flipbook-baker-quick-start-guide-in-unreal-engine?lang=en-US) and [Particle Update reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/particle-update-group-reference-for-niagara-effects-in-unreal-engine) to match the installed editor.
