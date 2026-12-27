# Icons, badges and glyphs

Choose the smallest displayed size and the set's visual grammar. Fix a canvas, optical inset, baseline, stroke weight, corner treatment, light direction and fill style. Give equal visual weight to circles, diagonals and squares by eye.

When icons are part of a UI toolkit, include every icon state in the [required UI toolkit exports](ui.md#required-ui-toolkit-exports).

1. Start with a few easy-to-confuse symbols. Use distinct outer shapes and negative spaces. Check the silhouette without color or interior detail.
2. Test at actual size over both light and dark panels. Simplify fine cuts or provide a small-size master where gaps close. Use a shape, badge or value change to communicate disabled, locked and selected states.
3. Keep canvas dimensions, pivot and transparent padding consistent. Use editable paths for geometric glyphs when practical. For painted icons, retain the master and inspect alpha edges on contrasting backgrounds.
4. Export one file per requested symbol or state using stable semantic IDs. Supply an indexed preview. For an atlas include coordinates, pixel dimensions, padding and scale in a machine-readable map. Keep labels off importable art.
5. Check duplicate silhouettes, off-center optical weight, edge halos, naming collisions and missing states. Keep action IDs independent of device-specific glyph art.
