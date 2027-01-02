# ![mrRoto](assets/bannerAnimated.svg)

[![Documentation](https://img.shields.io/github/actions/workflow/status/Alxiice/mrRoto/documentation.yml?branch=main&label=documentation)](https://alxiice.github.io/mrRoto/)
[![Tests](https://img.shields.io/github/actions/workflow/status/Alxiice/mrRoto/tests.yml?branch=main&label=tests)](https://github.com/Alxiice/mrRoto/actions/workflows/tests.yml)
[![Coverage](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2FAlxiice%2FmrRoto%2Fbadges%2Fbadges.json&query=%24.coverage&label=coverage&color=7d8bff)](https://github.com/Alxiice/mrRoto/actions/workflows/tests.yml)
[![Meshroom](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2FAlxiice%2FmrRoto%2Fbadges%2Fbadges.json&query=%24.meshroom&label=Meshroom&color=7d8bff)](https://github.com/alicevision/Meshroom/releases)
[![Qt](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2FAlxiice%2FmrRoto%2Fbadges%2Fbadges.json&query=%24.qt&label=Qt&color=7d8bff)](https://doc.qt.io/qtforpython-6/)

Draw, animate and correct masks by hand, inside [Meshroom](https://github.com/alicevision/Meshroom).

Automatic masks are rarely perfect: a sail is missing for a few frames, or a lighthouse is kept by
mistake. mrRoto lets you fix these frames with animated shapes, or draw a mask from scratch. The
result is a folder of masks that the other nodes read like any other.

**Status:** in development. The editor draws bezier shapes, B-splines, rectangles and ellipses, and
animates them with keys. It plays large images at the real speed, with the corrected masks.

![Drawing the missing sail of a boat, then removing a lighthouse](docs/images/home.gif)

## Installation

You need [Meshroom](https://github.com/alicevision/Meshroom/releases) 2026.1 or newer, with
AliceVision. Close Meshroom, open a terminal in its folder, then run:

**Windows (PowerShell)**

```powershell
.\meshroom_plugins.exe registry add https://raw.githubusercontent.com/Alxiice/mrRoto/HEAD/mrRoto.json
.\meshroom_plugins.exe install mrRoto
```

**Linux**

```bash
./meshroom_plugins registry add https://raw.githubusercontent.com/Alxiice/mrRoto/HEAD/mrRoto.json
./meshroom_plugins install mrRoto
```

The [installation page](https://alxiice.github.io/mrRoto/start/installation/) has more details.

## Documentation

**[alxiice.github.io/mrRoto](https://alxiice.github.io/mrRoto/)**

- [Install mrRoto](https://alxiice.github.io/mrRoto/start/installation/)
- [Fix your first mask](https://alxiice.github.io/mrRoto/start/firstMask/)
- [Keyboard and mouse](https://alxiice.github.io/mrRoto/shortcuts/)
- [Development](https://alxiice.github.io/mrRoto/development/): tests, type checking and documentation

## Licence

mrRoto is released under the [Mozilla Public License 2.0](LICENSE).
