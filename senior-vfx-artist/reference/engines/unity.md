# Unity · Particle System or VFX Graph

- Inspect the Unity version, render pipeline, installed packages, project import presets and a matching prefab. Reuse the existing pipeline. Use a Particle System for a straightforward sprite effect or VFX Graph where the project supports it and the effect benefits. Keep asset changes inside supported editor tooling or project editor scripts.
- Preserve texture alpha, resolution, compression and mip behavior deliberately. Disable sRGB for data. Avoid transparency processing on independently packed channels. Bind the material to a compatible particle shader that samples the correct channel, respects vertex color and matches the intended blend.
- For a full sheet, use Texture Sheet Animation in Grid mode, Tiles X = columns and Y = rows, Whole Sheet and a zero start frame. Choose an FPS mode supported by the project or a single lifetime cycle with a linear frame curve. For a single 16-cell burst at 32 fps use 0.5 s particle lifetime, one burst at time zero, no continuous emission and looping off. Check cell order and avoid random start offsets.
- In VFX Graph, bind the sheet and grid to a compatible particle output. Set the texture index from particle age and the valid cell count in Update. Verify bounds under motion. Keep one time source and expose only the properties needed by the caller.
- Save a reusable prefab or graph with its required material. Check the first play, cancellation and reactivation after stopping and clearing. Inspect the Game view, transparent sorting, camera scale and the resource after reopening. Keep authored GUID relationships intact.

See Unity's [Texture Sheet Animation module](https://docs.unity3d.com/6000.0/Documentation/Manual/PartSysTexSheetAnimModule.html) for the matching editor version.
