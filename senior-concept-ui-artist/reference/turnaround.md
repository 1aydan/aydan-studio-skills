# Matched exports for image-to-3D

Use one approved high-resolution, opaque white, three-column PNG with front, true profile and back in reading order. Ask for open vertical gutters and even light. Check the art before assigning direction. In a neutral human stance, nose and toes pointing to image left expose the subject's left side. If the receiver needs the other side, generate that view from the approved master. Mirroring can swap asymmetrical details.

A combined sheet helps people compare proportions. A tool accepting one subject image usually needs `front.png`. Map `front.png`, `side.png` and `back.png` to the directions in `views.json`. The sibling producer's positional order is front, left, back, right. Use the three-file prefix only when the profile is left and the target supports three views. Check the receiving tool before assigning slots.

## Export

From this skill folder on Windows with PowerShell and System.Drawing, run

```powershell
.\scripts\export_turnaround.ps1 -Source '.\assets\Driver\source\r01.png' -Destination '.\assets\Driver\export' -Profile Left
```

Use a fresh destination. The script detects three separated silhouettes on white. It keeps native pixels, adds common clean margins, aligns sole rows and packs the exact three panels into `combined.png`. It records pixel dimensions, source hash, bounds, profile direction and height spread in `views.json`. Coordinates are zero-based from top left. Bounds are x, y, width, height.

- Inspect every PNG. A detector cannot verify pose, direction, finger anatomy, clothing continuity or the difference between a shadow and a sole. Compare crown, chin, shoulders, belt, knees and boots. Treat angles as drawn references with some artistic variation.
- The default height tolerance is 3% of the tallest detected view. Revisit a mismatched master. `-Threshold` controls the minimum channel drop below white for detection. Lower it for pale edges, raise it for faint noise and recheck contours. Avoid cutting on thirds or stretching one axis to force a fit.
- If this script cannot handle the art or host, use lossless panel export from the native layout tool. Preserve equal scale and ground line with padding, separate clean views, correct orientation metadata and full edges. Keep alpha if requested.

## Handoff text

Save the actual art prompt as `prompt.txt`. Save the receiver's prompt as `model-prompt.txt`. Name one subject, the pose, identity and material anchors, height, governing view for ambiguous details, and exclusions such as scenery or a pedestal. Keep masks, notes, scale bars and model instructions out of the PNGs. Distinguish export checks from a tested reconstruction.
