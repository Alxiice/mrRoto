# Refine with curves

The curves show the position of a shape over time. Use them to find a jump, or to ease a motion.

Press ++c++ to show the curves. Press it again to go back to the timeline.

![Dragging a key in the curves](../images/curves.gif)

## Read the curves

- **Position X** goes up when the shape moves to the right.
- **Position Y** goes up when the shape moves **down**, as an image starts at its top.
- **Feather** is the width of the soft edge. Its curve is hidden at first: check its box to show it.

The positions are those of the whole shape. Select one or more points to follow only these points.

Click the name of a curve to show it alone. Drag the bar above the curves to make them larger.

## Change a key

| To do this | Use |
|---|---|
| Change its frame and its value | Drag it. ++esc++ cancels |
| Add a key | Double-click a curve, or go to the frame and click **Add Key** |
| Delete a key | Click it, then **Delete Key** |
| Change how the shape moves | Click it, then choose one of the four buttons |

!!! warning "A key belongs to the whole shape"

    With some points selected, a drag changes the value of these points only. But the **frame** of the
    key changes for the whole shape.

    The **feather** has its own keys. On the timeline, they are smaller and
    purple.

## Ease with handles

A **Bezier** key has two handles. They ease the motion before and after the key.

1. Click a key, then choose the **Bezier** button.
2. Drag a handle. The opposite one turns with it.

![Dragging the handle of a bezier key](../images/handles.gif)

- A **flat** handle makes the shape slow down near the key.
- A **steep** handle makes it go fast.
- Hold ++alt++ to move a handle alone.
- Hold ++shift++ to turn it by steps of 45°.

??? question "A handle is missing"

    The first key has no handle before it, and the last key has none after it.
