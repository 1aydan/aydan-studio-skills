# HUD

List what the player must read during a split-second glance, what can wait and what can hide. Establish the center of action, horizon, reticle area, subtitle band and safe margins. Protect sightlines for the target camera.

When delivering a HUD toolkit, follow the [required UI toolkit exports](ui.md#required-ui-toolkit-exports) for all components, including complete empty and full meter states alongside their individual layers.

- Map information to stable anchors. Keep related quantities together. Use a distinctive shape and location for urgent warnings. Encode direction, threshold or urgency with a second cue beyond color.
- Show typical play, a critical event and a crowded overlap case. On a racing HUD these might be cruising, engine damage and finishing a lap during a collision. Prevent transient messages from covering gauges or navigation.
- Test overlays against bright sky, dark tunnels and detailed midtones. Use local backing, outlines or shadows only where they improve separation. Check narrow and ultrawide anchoring, large numbers and the readability of units.
- Supply a context preview and the isolated transparent components at logical size with anchors, pivots and render order. For meters include empty track, fill mask, sweep origin, direction, range and thresholds. Document appear, hold, clear and reduced-motion behavior where relevant.
- Recheck legibility at actual pixel scale. Mark estimates and list any tests still needed in the game.
