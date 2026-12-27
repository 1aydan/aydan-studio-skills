# UI screens and components

Start from the player's decision. Write the main action, information needed to choose, confirmation or recovery path, target viewport and input devices. Use existing game terminology and dimensions. If unspecified on desktop, design a 1920 x 1080 reference and declare it.

## Construct

- Block the hierarchy with real values, long names and representative inventory counts. Reserve the primary action and controller hints before adding decorative chrome. Use spacing, grouping and typography to establish reading order.
- Build recurring components from editable text, shared style tokens and reusable panels. Define typeface and fallback, sizes and line heights, spacing scale, surface and text colors, icon grid, corner and border sizes. Record which graphics tile, stretch or stay fixed.
- Map the relevant states per component. Distinguish focus from selection, hover from press, disabled from unavailable. Explain locks with a reason. Cover loading, empty, failure and recovery when the screen has data dependencies. Show where focus goes on entry, navigation, cancellation and return.
- Use the same selection model for mouse, keyboard and pad. Use platform-specific hints if provided. Mark touch targets and safe insets for mobile. Keep functional text editable and proofread. Painted text in a generated mockup needs replacement for implementation.

## Required UI toolkit exports

Every UI toolkit needs both deliverables, including kits supplied alongside a screen, HUD or icon set.

1. **Individual PNGs.** Export each applicable state of every component and visual variant as its own transparent PNG. Use stable paths such as `png/bars/health-empty.png` and `png/bars/health-full.png`. Preserve dimensions, padding, origin and pivot across interchangeable states. Keep review labels and backgrounds off the textures.
2. **One combined PNG.** Build `Toolkit.png` from the same individual exports. Group by component and variant, label every state and show each file once. Grow the canvas to preserve legibility. Extra sheets, atlases, SVGs and interactive previews are optional additions. Always include the full combined PNG and the separate PNGs.

Before drawing, list expected states in the component map. Include project-specific states and combinations that can occur together. Use this checklist where applicable.

| Component | Coverage |
|---|---|
| Buttons and tabs | Normal, hover, focus, pressed, selected, disabled and locked. Preserve selection during hover, focus, press and disable. |
| Switches, checkboxes and radio buttons | Off and on in each supported interaction state. Include mixed or indeterminate where used. |
| Bars, meters, sliders and gauges | Complete empty and full PNGs per variant. For continuous values show 0%, 25%, 50%, 75%, 100% and both sides of each visual threshold. Include all discrete steps for stepped controls. Export reusable tracks, fills, masks, handles and pointers separately as well. |
| Panels, indicators, icons and other components | Every distinct appearance, including any loading, empty, active, warning, error or recovery states. Export static artwork once. |

Check the map against the design first. Then compare its IDs with the unpacked PNGs and the combined board. Require one file and one labeled placement per ID. Check that all images decode, have visible artwork and retain transparency and alignment. Inspect the board for clipping, missing labels and incorrect states. Fix discrepancies and regenerate both outputs before calling the toolkit complete.

For a Windows build, [build_ui_board.ps1](../../scripts/build_ui_board.ps1) can assemble the combined PNG directly from a planned CSV. Run it from the skill folder with a fresh destination. Use columns `id,png,family,state`, with PNG paths relative to the CSV. Give each interchangeable set its own family. Include `percent` for ranges with states named `empty` and `full` at the endpoints. Use additional columns for the handoff data below.

```powershell
.\scripts\build_ui_board.ps1 -Manifest .\assets\MyKit\components.csv -Board .\assets\MyKit\Toolkit.png
```

## Export and test

Provide an in-context mockup for a screen concept. For a toolkit, map every file to its control, state, size, anchor, pivot, stretch axes, slice margins in left/top/right/bottom order and token IDs. Include editable sources where produced. For Godot handoff, name the target Control and Theme or StyleBox properties where known.

Check focused versus selected overlap, text expansion, largest values, contrast, busy backdrops and the narrowest target aspect. Never depend on hue alone. Inspect nine-slice corners at minimum and maximum width. Report simulated tests separately from in-engine checks.
