# Texture generator and review player

Run from the skill folder in PowerShell. Use `uv run --script` to resolve the declared dependencies in an isolated environment. Alternatively run `python scripts/vfx.py` in an environment with Python 3.10+, NumPy 1.24+ and Pillow 10+. The offline review builder needs only Python 3.10+. Paths are ordinary arguments, including paths with spaces. Each export reserves a **new** PNG, JSON sidecar and optional loose frame folder. Use a fresh revision for changes.

## Common jobs

```powershell
$dir = 'assets/SunStrike/r01'
uv run --script scripts/vfx.py mask star --mode alpha --size 512 --out "$dir/Flare.png"
uv run --script scripts/vfx.py mask noise --size 512 --seed 7 --out "$dir/Fog.png"
uv run --script scripts/vfx.py mask cells --size 512 --out "$dir/Cracks.png"
uv run --script scripts/vfx.py flow --size 512 --out "$dir/Distortion.png"
uv run --script scripts/vfx.py ramp 330039,ed3111,ffa020,ffffcc --out "$dir/Heat.png"
uv run --script scripts/vfx.py channels "$dir/Flare.png" "$dir/Fog.png" "$dir/Cracks.png" --out "$dir/Masks.png"
uv run --script scripts/vfx.py sheet shockwave --size 256 --frames 16 --cols 4 --fps 32 --mode color --colors 531560,eb3918,ffaa20,ffface --loose --out "$dir/Impact.png"
uv run --script scripts/vfx.py sheet flame --frames 32 --cols 8 --fps 32 --out "$dir/Fire.png"
python scripts/review.py "$dir/Impact.png" "$dir/Fire.png" "$dir/Flare.png" "$dir/Fog.png" --out "$dir/Review.html"
```

The review page embeds the PNGs and metadata. Open it locally, check backgrounds, scrub the timeline, change scale and compare full sheets or 3 by 3 repeats. Use the channel selector to inspect alpha or view grayscale as coverage. The player labels cells from zero and replays one-shots with a short review pause. Use the PNGs and JSON for delivery. For a large library, split reviews into smaller sets. Inspect independent RGB data in four-channel packs directly in a texture tool, since browsers composite RGBA as color and opacity.

## Controls

| Command | Inputs and output |
|---|---|
| `mask` | `soft`, `ring`, `star`, `streak`, `slash`, `smoke`, `splat`, `noise`, `cells`. Defaults to single-channel grayscale. Noise and cells repeat in both axes. |
| `sheet` | One-shots `shockwave`, `burst`, `slash`, `smoke`, `lightning`. Seamless motion cycles `flame`, `portal`. Defaults to white on straight alpha. Playback ends after the final cell, so stop rendering a one-shot at its duration. |
| `flow` | Seamless RGB displacement texture. R and G encode independent signed offsets at 0.5 bias. B is zero. Decode with `rg * 2 - 1`. |
| `ramp` | Horizontal RGB palette, evenly spaced hex stops, interpolated as encoded bytes. Defaults to 256 by 8. Use `--width` and `--height`. |
| `channels` | Two to four equal-sized masks in R, G, B, A order. Reads grayscale directly or extracts alpha from RGBA. Two inputs leave B zero. Keep independent data linear. |
| `pack` | Assemble one numbered PNG sequence without scaling, cropping, recoloring or retiming. Use `--loop` to flag an existing loop. |

- `--size` specifies square cell size in pixels, default 256. `--seed` controls stochastic variation. For masks and sheets, try `--power 1.4` to tighten soft edges or `--power 0.75` to open them. Use `--mode gray` for 8-bit grayscale data, `--mode alpha` for white RGB with coverage in A, or `--mode color --colors 1d004f,296cef,faffff` for straight RGBA with a custom palette. Color maps use RGB for appearance. Coverage data stays linear.
- A generated sheet defaults to 16 frames at 24 fps. Choose a grid that divides evenly where possible. Frame 0 is top left, then across and down. Unused cells are zero. The JSON reports actual frame count, cell and image sizes, order, seconds and loop state. `--loose` also writes numbered unpadded frames in `<stem>_frames/`.
- `--gutter 2` extrudes two pixels on **each** edge of every cell. A 256 px frame then occupies 260 px. The renderer must sample inside that margin. Default zero suits regular fixed grids. Inspect minified sheets for neighboring-cell bleed. Padding alone cannot guarantee isolation at every mip.
- For bespoke motion, copy [fields.py](../scripts/fields.py) and [vfx.py](../scripts/vfx.py) together into the working revision, add a recipe to the appropriate list and define its field. Use pixel-centered coordinates from -1 to 1, positive Y down, a stable seed and coverage in [0,1]. For loops, phase 1 must match phase 0. Avoid per-frame normalization or random reseeding.

## Pack a painted or simulated sequence

Render or paint to a dedicated folder of equal-sized, consecutive 8-bit PNGs such as `fx_0001.png` through `fx_0024.png`. Keep the camera and pivot fixed. Use grayscale, RGB or straight RGBA consistently. Convert premultiplied imagery correctly before packing. Remove the duplicate loop endpoint if present. For a Blender source, preserve the editable scene, cache settings, simulation preroll, transparent film, color management and frame range. Check a few stills before a full bake.

```powershell
uv run --script scripts/vfx.py pack "$dir/Impact_frames" --cols 4 --fps 32 --out "$dir/Repacked.png"
```

The packer checks numbering, size and mode, then verifies the written pixels. It cannot determine the intended pivot, whether an image is premultiplied, whether a loop looks seamless or whether the art reads in a game. Check those separately.
