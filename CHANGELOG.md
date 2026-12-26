# Release history

## [0.10.0-beta.8](releases/v0.10.0-beta.8.md)

- Skip render-disabled meshes by default, keeping Boolean cutters out of the layout while preserving the cut.
- Skip meshes with camera visibility disabled, including light cards. You can opt back in from the source scene.
- Compare the selected aspect ratio with the render dimensions before PNG export. A mismatch needs explicit approval for that export. Recheck the dimensions after file selection.

Return to the original scene and arrange again to apply the visibility filter to an existing project.

## [0.10.0-beta.7](releases/v0.10.0-beta.7.md)

First entry in this repository. This is a snapshot of the Lite beta.

- Compare Grid, Wave and Ring layouts with hover previews.
- Choose between grouping by scene structure and arranging individual mesh objects.
- Swap positions using numbered items and adjust spacing and relative sizing.
- Keep the source scene intact while arranging copies. Generated item names put the item or part before the Lite suffix.
- Export one wide, square or tall PNG with a choice of three backgrounds.
- Follow the Blender interface language or select a supported language independently.

The packaging refresh includes a copy of the GPL text. The add-on code and extension ID are unchanged from the tested Beta 7 build.
