# Your first showcase

[Download Beta 8](../download/MoonShowcase-Lite-v0.10.0-beta.8.zip?raw=true) · [Free on itch.io](https://moonlitlabs.itch.io/moonshowcase-lite) · [Watch the demo](https://www.youtube.com/watch?v=EmLEuB2Qw_4) · [Project home](../README.md)

## Install once

Use the ZIP named `MoonShowcase-Lite-v0.10.0-beta.8.zip`. Leave it compressed. In Blender 5.3, choose **Edit → Preferences → Add-ons**, open the upper-right menu, choose **Install from Disk** and select the file. Check that MoonShowcase Lite is enabled. If it was already installed, check the installed version before replacing it.

Open a project and switch to **Object Mode**. With the pointer in the 3D Viewport, press **N** if the sidebar is closed. Look for **MoonShowcase Lite** or **月展 Lite**. Use the globe menu to change the interface language. Object names come from your project.

## Choose what belongs together

Try this without downloading extra models. In a new default scene, select the cube and use **Shift+D**, **X**, **3**, **Enter**. Repeat once. You now have three separate mesh objects. Choose **Per mesh → Grid → Square → Arrange**. Look for **Items: 3** and a square camera frame.

For a real asset pack, decide which result you want.

| You want | Start with |
| --- | --- |
| A whole burger in one slot | Put its parts in one collection and the next product in a sibling collection. Choose **Auto group**. |
| Separate buns, cheese and patties | Choose **Per mesh**. Each eligible mesh object gets a slot. Loose pieces within a single mesh stay together. |
| Only two products from a larger set | Select an object in each group and enable **Selection only** in Auto group. |

![Hovering over Selection only previews the grouped drink, even though only the lemon is selected.](images/hover.png)

If the count is unexpected, check which objects are visible and how they are organized. Auto group considers collection branches first and can use shared parent roots. It cannot infer a product from its appearance or name. Choose **Back to source** to adjust grouping in the original scene.

## A part is missing, or a hole looks filled in

Look at the original scene. A cylinder used to cut a hole still needs to be there for the Boolean modifier. Turn off rendering for the cylinder and leave the modifier in place. Arrange again. The cylinder no longer takes up a slot or fills the opening. Camera-hidden mesh light cards are filtered in the same way.

| Cutter included | Beta 8 default |
| --- | --- |
| ![A cylinder fills the opening in the cube.](cutter-included.png) | ![The cube keeps its circular opening.](cutter-excluded.png) |

If you need a filtered object in the layout, turn on **Include render- or camera-hidden meshes** in the source scene. The switch appears when Lite finds such a mesh in the viewport. Objects hidden from the viewport must be made visible there first. A helper that remains visible to both the renderer and the camera still counts. Hide it in the viewport if you want to leave it out.

Existing showcases keep their copies. Return to the source and arrange again to apply the new filter.

## Compare layouts

Hover over a layout to see a simplified preview. The example below keeps **Wave** active while showing **Ring** in the small preview. Click a layout to apply it.

![Wave layout in the camera frame with a separate Ring thumbnail near the sidebar.](images/ring.png)

Use **Spacing** to open gaps between items. **Match sizes** makes small props easier to see. Leave it off when relative size matters. To swap two items, enable **Swap by number** and click two different number badges, or enter their numbers in A and B and choose **Swap positions**.

## Render and return

Choose **Ice blue**, **White** or **Transparent**. Use **Lighting preview** to check materials, then click **Export PNG**. Choose a writable folder and a new filename. Let Cycles finish before closing Blender.

- A quick layout preview shows placement. Lighting and materials are evaluated separately.
- If transparency looks black in a viewer, place the PNG over a colored image to check the alpha channel.
- If export stops, read the panel message. Check texture paths, camera framing, render region settings and the output folder before trying again.
- **Back to source** keeps the new scene in the current file. Save your project to keep it after closing. **Discard layout** removes the current showcase. Keep a spare project copy when experimenting with shared materials.

## I chose Wide, but the camera says Square

For example, at 20% scale a wide image should be 300 × 200. If a camera add-on changes that to 240 × 240, Lite asks before exporting.

- To keep the wide format, cancel, disable the camera's resolution override, switch to another frame and back to **Wide**.
- To keep the square dimensions, select **Use actual size for this export only**. Check the framing before you confirm. A later export needs its own approval if the mismatch remains.
- Changing only the scale while preserving the aspect ratio is fine.

[How to report a problem](../CONTRIBUTING.md)
