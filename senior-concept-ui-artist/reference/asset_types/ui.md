# UI screens and components

Start from the player's decision. Write the main action, information needed to choose, confirmation or recovery path, target viewport and input devices. Use existing game terminology and dimensions. If unspecified on desktop, design a 1920 x 1080 reference and declare it.

## Construct

- Block the hierarchy with real values, long names and representative inventory counts. Reserve the primary action and controller hints before adding decorative chrome. Use spacing, grouping and typography to establish reading order.
- Build recurring components from editable text, shared style tokens and reusable panels. Define typeface and fallback, sizes and line heights, spacing scale, surface and text colors, icon grid, corner and border sizes. Record which graphics tile, stretch or stay fixed.
- Map the relevant states per component. Distinguish focus from selection, hover from press, disabled from unavailable. Explain locks with a reason. Cover loading, empty, failure and recovery when the screen has data dependencies. Show where focus goes on entry, navigation, cancellation and return.
- Use the same selection model for mouse, keyboard and pad. Use platform-specific hints if provided. Mark touch targets and safe insets for mobile. Keep functional text editable and proofread. Painted text in a generated mockup needs replacement for implementation.

## Export and test

Provide the requested fidelity. A screen concept gets an in-context mockup. A kit gets separate transparent assets, a state board and a mapping of file, control, size, anchor, stretch axes, slice margins in left/top/right/bottom order and token IDs. Include editable sources where produced. For Godot handoff, name the target Control and Theme or StyleBox properties where known.

Check focused versus selected overlap, text expansion, largest values, contrast, busy backdrops and the narrowest target aspect. Never depend on hue alone. Inspect nine-slice corners at minimum and maximum width. Report simulated tests separately from in-engine checks.
