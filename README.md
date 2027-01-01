# ![mrRoto](assets/bannerAnimated.svg)

Draw, animate and correct masks by hand, inside [Meshroom](https://github.com/alicevision/Meshroom).

Automatic masks are rarely perfect: an arm is missing for a few frames, or a lamp post is kept by
mistake. mrRoto lets you fix these frames with animated shapes, or draw a mask from scratch. The
result is a folder of masks that the other nodes read like any other.

**Status:** in development. The editor draws bezier shapes, rectangles and ellipses, and animates
them with keys.

## Installation

mrRoto needs Meshroom with AliceVision, Python 3.10 to 3.12, and [uv](https://docs.astral.sh/uv/).

1. From this folder, create the virtual environment of the plugin. It must be named `venv`, and
   use the same Python version as Meshroom: 3.11 for the Windows installer.

   ```
   uv venv --python 3.11 venv
   uv pip install --python venv -r pyproject.toml
   ```

2. Add this folder to the `MESHROOM_PLUGINS_PATH` environment variable, and start Meshroom.

## Use

1. Add a `Roto` node. Connect the SfMData of one image sequence, and the folder of its masks if
   there are some. Both must be computed. The images must have the same size, and a frame number in
   their names, like `shot.1001.png`.
2. Click **Edit Shapes** to open the editor.
3. Click **New Shape**. Drag a rectangle or an ellipse on the image. For a bezier shape, click for
   a corner or drag for a curve, then click the first point to close it. A ring appears around
   this point when a click would close the shape. The shape adds to the mask, or subtracts from
   it, on all the frames or on a range.
4. To animate the shape, go to another frame and move it. Each move sets a key at the current
   frame, and the shape follows its keys on the other frames. **Key** chooses how it passes
   through the key at the current frame. Drag a key in the timeline to change its frame.
5. To check the motion, press C. The curves of the position replace the timeline. They are those of
   the selected points, or of the whole shape. Several points give the curve of their average.
   Drag a key to change its frame and its value. A key belongs to the whole shape: its frame
   changes for all the points, and its value only for the selected ones. A Bezier key has two
   handles, which ease the motion before and after it. Click the key to show them, then drag them.
6. Click **Save** to put the shapes in the node.

If the node is deleted or its inputs change while the editor is open, the editor is blocked.
Undo the change to continue, or close the editor and open it again.

Each change is also kept on the disk, in the `mrRoto/history` folder of your local data
(`%LOCALAPPDATA%` on Windows, `~/.local/share` on Linux). After a crash, or if you closed without
saving, open the editor again: it shows the shapes of the node, and undo or redo brings back the
other changes. Each node has its own history for each scene file and each SfMData.

| Action | Control |
|---|---|
| Previous or next image | Left and right arrows, or drag the blue handle of the timeline |
| Go to an image | Type its frame number, then Enter |
| Play or stop | Space |
| Zoom, pan in the image, the timeline or the curves | Mouse wheel, middle button |
| Reset the gain or the gamma | Click its name |
| Position and color of a pixel | Move the mouse over it, and read the top bar |
| Fit the image | F, or click the zoom level |
| Image with its mask, mask only, incoming mask only, image only | 1, 2, 3, 4 |
| Select a shape | Q, then click it on the image or in the list |
| Change the order of the shapes | Drag a shape in the list. The bottom one is applied first. Esc cancels |
| Move the selected shape at the current frame | Q, then drag it. Esc cancels |
| Move a point of the selected shape | Q, then drag it |
| Select several points, to move them together | Shift + click each one |
| Move a control point | Click its point, then drag it. With Alt, the opposite one does not turn |
| Add a point | Double-click the outline of the selected shape |
| Add or remove control points, delete points | Right-click a point |
| Set or delete a key of the selected shape | K |
| Change the frame of a key | Drag it in the timeline. Esc cancels |
| Previous or next key of the selected shape | Ctrl+Left, Ctrl+Right |
| Show the curves, or the timeline | C |
| Show only one curve | Click its name |
| Change the frame and the value of a key | Drag it in the curves. Esc cancels |
| Add a key | Double-click a curve |
| Move a handle of a Bezier key | Click the key, then drag it. With Alt, the opposite one does not turn. With Shift, it turns by steps of 45° |
| Resize the curves | Drag the bar above them |
| Draw a rectangle, an ellipse | R, E, then drag. Esc cancels |
| Draw a bezier shape | B, then click or drag for each point. Enter closes it. Esc cancels |
| Hide or show the outlines | H |
| Undo, redo | Ctrl+Z, Ctrl+Shift+Z. While drawing, undo removes the last point |
| Show all the changes, and go to any of them | Click the clock on the left, then a change |
| Hide the settings of the shape, for a longer list | Click **Settings**, below the list |
| Start or end the selected shape at the current frame | I, O |
| Delete the selected points, or the shape | Del |
| Full screen | F11 |
| Save | Ctrl+S |

## Tests

```
uv pip install --python venv --group dev
uv run --no-project --python venv python -m pytest
```

Set the `MESHROOM_INSTALL_DIR` environment variable to the folder of an installed Meshroom first.
For example, in PowerShell:

```
$env:MESHROOM_INSTALL_DIR = "$env:LOCALAPPDATA\Programs\Meshroom"
```

Without it, the tests that need its libraries are skipped, including those of the editor window.

## Type checking

[Pyright](https://github.com/microsoft/pyright), which is also in VS Code's Pylance, checks the type
hints. It is installed with the tools of the tests:

```
uv run --no-project --python venv python -m pyright
```

## Licence

mrRoto is released under the [Mozilla Public License 2.0](LICENSE).
