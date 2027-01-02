# Troubleshooting

## Installation

### The Roto node is not in Meshroom

- Close Meshroom, and start it again. It only looks for plugins when it starts.
- If you installed mrRoto from the sources, check that `MESHROOM_PLUGINS_PATH` contains the `mrRoto`
  folder itself, not the one above it.
- Look at the messages in the terminal or the log of Meshroom. They say why a plugin was refused.

### The editor does not open

Meshroom shows a message with the reason. If a library is missing:

- Remove mrRoto, then install it again, like for an [update](start/installation.md#update-mrroto).
- If you installed mrRoto from the sources, do the
  [second step](start/installation.md#install-from-the-sources) again. The folder must be named
  `venv`.

## Opening the editor

| Message | What to do |
|---|---|
| The SfMData does not exist | Compute the node that is connected to **SfMData** |
| Some images have no frame number | Rename the files, like `shot.1001.png` |
| Several images have the same frame number, or the same name | Use one `Roto` node for each sequence |
| The images have different sizes | Use one `Roto` node for each size |

## In the editor

### The editor is blocked

The node was deleted, or its inputs changed. The shapes may no longer fit the images.

![The message of a blocked editor](images/blocked.png)

- **To continue,** undo the change in Meshroom. The message goes away.
- **To use the new inputs,** close the editor and click **Edit Shapes** again.

??? question "What happens to my unsaved shapes?"

    They stay in the [history](editor/save.md#get-your-work-back), but only for the same project file
    and the same SfMData.

### "No incoming masks found"

The folder has no mask for any image.

![The message, with its button](images/reload.png)

1. In Meshroom, compute the node that is connected to **Masks Folder**. You can draw meanwhile.
2. Click **Reload Masks**. Your shapes do not change.

If the message stays, check the names of the masks. See [how the node finds a mask](node.md#inputs).

### "No mask for this image: it starts black"

The folder has masks for other images, but not for this one. Check its name. See
[how the node finds a mask](node.md#inputs).

The timeline marks these images with a red line. If their masks arrive later, close the editor and
open it again.

### "Not saved: the node is computing"

Wait for the end of the computation, or stop it. Then press ++ctrl+s++ again. Your shapes are still in
the editor.

### "The history is not kept on the disk"

Another editor may use the same node, from another Meshroom. Close it, then open yours again.

If no other editor is open, delete the `.lock` file that the message names.

## In Meshroom

### The next nodes ignore the masks

Their **Mask Extension** must be the format of the masks. By default, it is the one of the images. See
[Use the masks in the next nodes](node.md#use-the-masks-in-the-next-nodes).

### The viewer says "Missing File"

Click an image in the **Image Gallery** first. The viewer then knows which mask to show. Check also that
the `Roto` node is computed.

## Still stuck?

[Open an issue](https://github.com/Alxiice/mrRoto/issues), with the message that you see and what you
did before.
