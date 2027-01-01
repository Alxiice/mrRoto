# Overview of the editor

Click **Edit Shapes** on a `Roto` node to open the editor. It has its own window, and Meshroom stays
usable.

![The window of the editor](../images/editor.png)

| Where | What you find there |
|---|---|
| **Top** | Display modes, zoom, brightness, size of the playback, pixel under the mouse, and **Save** |
| **Left** | Tools, timeline or curves, history, and full screen |
| **Center** | The image, its mask in red, and the outlines of the shapes |
| **Right** | The list of the shapes, and the settings of the selected one |
| **Bottom** | Playback, keys, and the timeline. Below, the size of the [copies on the disk](view.md#full-image-or-small-copy) |

!!! tip "Forgot what a button does?"

    Leave the mouse on it. A tooltip gives its name and its key.

## How it works

1. **Start from a mask.** The editor shows the one that comes from the node before. This is the
   *incoming mask*. Without one, the mask starts black.
2. **Add shapes.** Each shape adds to the mask, or removes from it.
3. **Animate them.** When you move a shape, mrRoto remembers its position at this frame. This is a
   *key*.
4. **Save.** The shapes go in the node, which writes the new masks when you compute it.

Your original masks never change.

## The colors

| Color | Meaning |
|---|---|
| Red area | The mask |
| Blue outline | A shape that adds to the mask |
| Orange outline | A shape that removes from the mask |
| White outline | What you are drawing or moving |

Press ++h++ to hide the outlines, and again to show them.
