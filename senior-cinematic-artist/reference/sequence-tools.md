# From shot list to review cut

Use these tools for a contiguous, fixed-rate edit with hard cuts. For dissolves, retimes, overlapping tracks or multi-scene edits, keep the native editor timeline authoritative. Use the sheet for the resulting picture timing if helpful.

## Plan and cue sheet

Copy [the example](../templates/new_sequence/sequence.json) to the working revision. The example is a six-second beacon reveal. Replace the positions and beats for the actual set. The template contains camera instructions only. It relies on an existing scene for subjects, performance and lighting.

Run the following PowerShell examples from a fresh working revision. Set `$skill` to the folder holding SKILL.md and `$blender` to the installed Blender executable. Use Python 3.8+ for the timing tool. Pass paths as separate arguments.

```powershell
$plan = Join-Path $PWD 'sequence.json'
if (Test-Path -LiteralPath $plan) { throw 'Choose a fresh revision folder.' }
Copy-Item -LiteralPath "$skill/templates/new_sequence/sequence.json" -Destination $plan
# Edit the copy before validating it.
python "$skill/scripts/sequence.py" $plan --csv timings.csv
```

- `fps` accepts an integer or an exact fraction such as `"24000/1001"`. `size` is the final width and height in square pixels.
- Give each shot a stable, unique `id`, a visible `beat` and inclusive integer `start` and `end`. Use absolute scene frames throughout, starting at zero or later. The next start is the previous end plus one. Trim handles outside these ranges.
- For existing animation, use `"camera": "HeroCam"` with the exact Blender object name. For new cameras use `keys`. Each key gives `frame`, world positions `eye` and `aim` in scene units, and focal length `mm` on a horizontal 36 mm sensor. Begin at the shot start. A single key holds. Add keys in increasing order. For shallow focus, set optional `fstop` on the shot. The generated aim empty also sets focus distance.
- Optional `cues` contain `frame`, `event` and optional `note`. Multiple events may share a frame. Keep each source event name, including repeated footsteps. Cues describe sync points. They do not trigger game logic or play audio.
- The CSV uses seconds relative to the first picture frame. The out time excludes the next frame. A cue occupies one frame on the sheet. At 24 fps with a first frame of 101, frame 125 is exactly 1 second. For an unretimed source clip, the sequence offset in seconds is `(event_frame - source_in) / source_fps` added to the clip's placement time. Round once at the destination rate and check the pose. For variable speed, read the event from the evaluated timeline.

## Build camera cuts

Use an independent saved source copy. Inspect the active scene, frame range, units, animation timebase, preview collections, sequencer strips, compositing outputs and render destination. Preserve dependencies. A video strip can hide scene cameras and a compositor file node can write to an older delivery path. Isolate these in the working scene before rendering. Keep required rigs and caches working.

```powershell
& $blender -b --factory-startup --disable-autoexec 'scene.blend' --python-exit-code 1 -P "$skill/scripts/build_cameras.py" -- $plan 'cut_r01.blend'
```

The builder works in background Blender and saves a **new** file. It refuses occupied destinations, missing cameras, existing camera cuts inside the edit and mismatched picture settings. Append `--set-format` only to deliberately adopt the plan's resolution, square pixels, full scale and fps. Changing fps affects the speed of existing keyed actions. Check drivers and simulations that might depend on embedded scripts disabled by the command.

Generated cameras track an animated empty with world Z up. For a vertical view, a roll, a path passing through its target or independent focus animation, author a custom rig and bind its camera by name. Inspect spline interpolation between keys. The builder checks active cameras at shot starts, midpoints and ends. It cannot assess visibility or composition. Rebuild from the source into a fresh revision, or continue editing the saved cut directly and record any changes to the timing sheet.

## Render and verify

Render a small selection first, including both frames around each cut. Then render to a **new** numbered image folder. The following example uses the sample's frames 1–144 at 24 fps and produces a silent review copy. Substitute the actual first frame, rate, cut frames and file names. Preserve the source color workflow. For final deliveries with sound, sync the approved mix to the same picture start, preserve tails, check the output channels and listen across cuts.

```powershell
& $blender -b --factory-startup --disable-autoexec 'cut_r01.blend' -o '//checks/f_####' -F PNG -f 1,48,49,84,85,144
& $blender -b --factory-startup --disable-autoexec 'cut_r01.blend' -o '//frames/f_####' -F PNG -a
ffmpeg -v error -n -framerate 24 -start_number 1 -i 'frames/f_%04d.png' -c:v libx264 -crf 16 -pix_fmt yuv420p -movflags +faststart 'review.mp4'
python "$skill/scripts/sequence.py" $plan --movie 'review.mp4'
```

Check each command's exit status before moving on. Use a fresh CSV path for each export. Movie checks use ffprobe to compare the first video stream's decoded count, dimensions and average rate. They cannot establish constant pacing, correct shot content, audio sync or runtime behavior. Inspect the actual export.
