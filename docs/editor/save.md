# Save and undo

## Save

Press ++ctrl+s++ to put the shapes in the `Roto` node. The editor stays open.

Then, in Meshroom:

1. **Compute** the `Roto` node to write the masks.
2. **Save the project**. The shapes are saved with it.

!!! warning "Saving in the editor does not save the project"

    The shapes are only in the open project. Meshroom asks to save it when you close it.

## Undo and redo

Press ++ctrl+z++ to undo, and ++ctrl+shift+z++ to redo.

To go back further, click the clock on the left. It shows all the changes. Click one to go back to
it.

![Going through the history of the changes](../images/history.gif)

!!! info "Two different histories"

    The editor and Meshroom each have their own. Undoing in Meshroom does not undo your shapes.

## Get your work back

Every change is written on the disk at once. After a crash, or if you closed without saving:

1. Open the same project, and click **Edit Shapes**. You see the shapes of the last save.
2. Press ++ctrl+shift+z++ to redo, or choose a change in the history.

??? question "My changes are not in the history"

    The history belongs to one node, one project file and one SfMData. After **Save As**, or if the
    images change, a new history starts. The shapes that you saved are still in the node.

??? info "Where is the history on the disk?"

    - Windows: `%LOCALAPPDATA%\mrRoto\history`
    - Linux: `~/.local/share/mrRoto/history`
