# Draw a shape

Choose a tool on the left, or press its key:

| Tool | Key | Best for |
|---|---|---|
| **Bezier** | ++b++ | Anything: arms, faces, clothes |
| **B-Spline** | ++p++ | Smooth outlines, without control points to adjust |
| **Rectangle** | ++r++ | Posts, windows, large areas to remove |
| **Ellipse** | ++e++ | Heads, wheels, balls |

The **New Shape** button opens the same list.

## Draw with curves

1. Press ++b++.
2. **Click** to place a corner.
3. **Drag** to place a curve.
4. Click the first point to close the shape. A ring appears when a click would close it.

![Drawing around a hot air balloon, with curves and corners](../images/bezier.gif)

!!! tip "Use few points"

    A shape with few points is easier to animate. Place them where the outline turns.

While you draw:

- ++enter++ closes the shape.
- ++ctrl+z++ removes the last point. Just after closing the shape, it opens it again.
- ++esc++ cancels the shape.

## Draw a smooth shape

1. Press ++p++.
2. Click around the object. The outline appears from the third point.
3. Click the first point to close the shape.

![Drawing around a hot air balloon with a B-spline](../images/bspline.gif)

The outline passes near the points, not through them. Place them a little outside of the object. Dashed
lines join them, so that you can find them.

++enter++, ++ctrl+z++ and ++esc++ do the same as for a bezier shape.

## Draw a rectangle or an ellipse

1. Press ++r++ or ++e++.
2. Drag on the image. You can start outside of it.

![Drawing a rectangle, then an ellipse](../images/boxes.gif)

You can then [edit its points](edit.md), like any other shape.

## After drawing

The editor goes back to the **Select** tool, and the new shape is selected. It adds to the mask, on
all the frames.

- To remove from the mask instead, see [Combine shapes](combine.md).
- To make it follow the image, see [Animate a shape](animate.md).
