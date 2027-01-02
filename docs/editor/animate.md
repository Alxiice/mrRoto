# Animate a shape

You place the shape on a few frames. mrRoto moves it on the frames between them.

Each of these positions is a **key**. The timeline shows the keys of the selected shape as diamonds,
and its range as a band: blue if the shape adds to the mask, orange if it removes from it.

![The timeline, with two keys](../images/timeline.png)

## Follow a motion

1. Go to another frame.
2. Move the shape, or its points. This sets a key.
3. Go through the frames, and fix the shape where it drifts.

![Following a balloon with three keys](../images/animate.gif)

!!! tip "Where to put the keys"

    Start with the first and the last frames. Then go to the middle, where the error is often the
    largest. Continue in the same way, until the shape fits everywhere.

## Work with the keys

| To do this | Use |
|---|---|
| Set or delete a key at the current frame | ++k++ |
| Go to the previous or the next key | ++ctrl+left++, ++ctrl+right++ |
| Go to a key | Click it in the timeline |
| Move a key to another frame | Drag it in the timeline |

![Dragging a key in the timeline](../images/moveKey.gif)

!!! info

    A key cannot go past the next one, or past the previous one. The last key of a shape cannot be
    deleted.

!!! info "The small purple keys are those of the feather"

    You can click and drag them too. To set or delete one, use the [curves](curves.md): ++k++ and the
    arrows only use the keys of the outline.

## Choose how the shape moves

Go to a key, open the **Settings** on the right, then choose one of the four buttons of **Key**. The
pictures show the same three keys.

=== "Linear"

    The shape moves in a straight line, at a constant speed. This is the default.

    ![A curve with straight lines between the keys](../images/linear.png)

=== "Smooth"

    The shape goes through the key without a sudden change. Good for most natural motions.

    ![A curve that is round around the key](../images/smooth.png)

=== "Bezier"

    You choose the motion with two handles. See [Refine with curves](curves.md).

    ![A curve that follows two handles](../images/bezier.png)

=== "Constant"

    The shape stays still, then jumps to the next key. Good for cuts.

    ![A curve that stays flat, then jumps](../images/constant.png)

??? question "The shape goes too far around a smooth key"

    This can happen when a motion stops suddenly. Use **Linear** or **Bezier** for this key.
