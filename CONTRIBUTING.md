# Feedback and local builds

Use the repository’s **Issues** tab for bugs or workflow suggestions. English, 简体中文, 繁體中文 and 日本語 are welcome. Include the Lite version and Blender version. A small scene made from primitives is often enough to reproduce a grouping problem. Keep private projects and local paths out of public reports.

## Build the Blender ZIP

Use Python 3.9 or newer. Run `python tools/build.py` from the repository root. The script uses the standard library, checks the explicit Lite file list and writes the installable ZIP and SHA-256 checksum to `download/`. It replaces the generated files for the current manifest version. Make a new version before distributing a changed build.

To validate the ZIP with Blender on your PATH, run

```sh
blender --command extension validate download/MoonShowcase-Lite-v0.10.0-beta.8.zip
```

The manifest and Python entry point belong at the root of the ZIP. The historical ID `moonshowcase_free` lets Blender recognize existing Lite installations.

## Checks before sharing a change

1. Install the ZIP in a separate Blender profile. Open a disposable project with a multi-part object and a second object.
2. Compare Auto group with Per mesh. Hover over a layout and confirm the original scene stays unchanged.
3. Arrange, swap two items, change frame and export a transparent PNG. Confirm both opaque and transparent pixels are present.
4. Return to the source scene. Check the original object transforms and parent relationships. Save a copy and reopen it.
5. Check translated labels and hover help. Include the environment and any untested cases in your report.
6. Disable rendering on a Boolean cutter and camera visibility on a mesh light card. Both should be excluded by default. Enable the inclusion switch and check the item count again.
7. Override a wide frame with square dimensions. Check that export asks for confirmation, that a change in dimensions invalidates the approval and that proportional scaling proceeds without a warning.
