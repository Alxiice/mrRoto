# Edit a shape

Press ++q++ for the **Select** tool. Then click a shape, on the image or in the list.

!!! info "A change sets a key"

    When you move a shape or its points, you only change the current frame. mrRoto sets a key there.
    See [Animate a shape](animate.md).

## Move it

- **The whole shape:** drag inside it.
- **One point:** drag it.
- **One edge:** drag the line between two points. Both points move.
- **Several points or edges:** ++shift++ + click each one, then drag one of them.

What you are about to move is highlighted under the mouse. If nothing is, you move the whole shape.

Press ++esc++ during a drag to cancel it.

## Add and delete points

- **Add a point:** double-click the outline. The shape does not change until you move the point,
  except a B-spline, which comes a little closer to its points.
- **Delete points:** select them, then press ++del++.

![Adding two points to an ellipse, then moving them to cover the basket of a balloon](../images/points.gif)

!!! warning

    Points are added and deleted on all the keys of the shape, not only at the current frame.

!!! warning "++del++ can delete the shape"

    It deletes the selected points. Without one, it deletes the whole shape. So does deleting too many
    points, as a shape needs at least three. Press ++ctrl+z++ to get it back.

## Change a curve

Click a point to show its two control points.

- Drag a control point to change the curve. The opposite one turns with it.
- Hold ++alt++ to move it alone, and make an angle.

A B-spline has no control points: move its points instead.

## Turn a corner into a curve

Right-click a point, then choose:

- **Add control points** to make a curve.
- **Remove control points** to make a corner.
