# MoonShowcase Lite

[English](README.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md) · [日本語](README.ja.md)

**Make a preview image for a whole Blender asset pack.** Arrange copies in a separate scene, swap two items and export a PNG. Your original objects stay in place.

**[Download the Blender ZIP · Beta 8](download/MoonShowcase-Lite-v0.10.0-beta.8.zip?raw=true)** · [Free on itch.io](https://moonlitlabs.itch.io/moonshowcase-lite)  ·  [Watch the 2-minute demo](https://www.youtube.com/watch?v=EmLEuB2Qw_4)  ·  [Quick start](docs/quick-start.md)

[![A burger in layers on the left and nine finished snacks on the right. Watch the MoonShowcase Lite demo on YouTube.](docs/images/demo.jpg)](https://www.youtube.com/watch?v=EmLEuB2Qw_4)

A burger in our demo has ten meshes. For a menu, you want one burger. For a breakdown, you want all ten pieces. **Auto group** reads collections and parent links. **Per mesh** gives each eligible mesh object its own place. The same file gives us nine snacks or forty parts.

## Try it on your own models

1. Keep the downloaded ZIP intact. In **Edit → Preferences → Add-ons**, open the upper-right menu and choose **Install from Disk**. Select the ZIP and enable MoonShowcase Lite.
2. In Object Mode, move the pointer over the 3D Viewport and press **N** to show the sidebar. Open **MoonShowcase Lite**.
3. Hover over **Grid**, **Wave** or **Ring** to preview the arrangement. Pick a layout and click **Arrange**.
4. Adjust **Spacing**, toggle **Match sizes** or use **Swap by number**. Check **Lighting preview**, then **Export PNG**.

Use the named ZIP in [download](download/). GitHub’s **Code → Download ZIP** and **Source code** archives contain the whole project.

## Beta 8 in practice

**Six cameras, 145 meshes.** Give each camera its own collection. With **Auto group** you can move a camera to another slot and its lens, shutter and body stay together.

![Six multi-part cameras arranged in Blender with MoonShowcase Lite.](docs/workflow.gif)

- A Boolean cutter with rendering disabled used to fill the very hole it cut. Lite now leaves it out of the layout. Mesh light cards hidden from the camera stay out too. To bring either back, enable **Include render- or camera-hidden meshes** in the source scene and arrange again.
- If another add-on changes a wide frame to a square one, Lite shows the expected and actual sizes. Cancel to restore your frame, or choose **Use actual size for this export only**.

[See the before and after](releases/v0.10.0-beta.8.md)

## Three ways to frame a set

| Frame | Size at 100% | Example |
| --- | --- | --- |
| Wide · 3:2 | 1500 × 1000 | A collection header |
| Square · 1:1 | 1200 × 1200 | A shop cover |
| Tall · 4:5 | 1000 × 1250 | A vertical post |

Choose an ice-blue, white or transparent background. **Back to source** keeps your showcase scene. Materials and textures can still be shared with the original objects.

## Before you install

- Tested with Blender 5.3.1 on Windows using Cycles. The manifest allows Blender 4.5 and later. Earlier Blender releases and other operating systems are unverified for this build.
- Lite handles up to 500 layout items and exports one PNG at a time. Demo models are not included.
- The globe menu follows Blender or switches to English, Simplified Chinese, Traditional Chinese or Japanese. Your object names stay as you named them.
- The add-on runs locally. It needs file access to check textures and save PNGs.

[Release notes](releases/v0.10.0-beta.8.md) · [SHA-256](download/SHA256SUMS.txt) · [Report an issue or build from source](CONTRIBUTING.md) · [Credits](docs/credits.md)

Moonlit Labs · Code licensed under [GPL-3.0-or-later](LICENSE).
