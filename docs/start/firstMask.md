# Fix your first mask

In this tutorial, a statue raises its arm. Its automatic masks have two mistakes:

- The arm is missing from frame 1011 to frame 1020.
- The lamp post is in the mask, on all the frames.

You will fix both with two shapes. Use your own images, and follow the same steps.

## 1. Add the node

1. In Meshroom, add a `Roto` node.
2. Connect your images to **SfMData**. They usually come from a `CameraInit` node.
3. Connect the masks to fix to **Masks Folder**. Leave it empty to draw a mask from scratch.
4. Compute the nodes before `Roto`.

```mermaid
graph LR
  A[CameraInit] -->|SfMData| B[Your mask node]
  A -->|SfMData| C[Roto]
  B -->|Masks Folder| C
  C -->|Masks Folder| D[The next nodes]
```

!!! note "One sequence per node"

    The images must have the same size, and a frame number in their names, like `shot.1001.png`.

## 2. Open the editor

Select the node, then click **Edit Shapes**.

![The Edit Shapes button, in the attributes of the Roto node](../images/node.png)

The red color shows the mask.

## 3. Draw the missing arm

Go to the first bad frame. Here, it is 1011.

1. Press ++b++ to draw a bezier shape.
2. Click around the arm to place the points. Drag instead of clicking to make a curve.
3. Click the first point to close the shape.

![Drawing the arm point by point](../images/arm.gif)

## 4. Follow the motion

The shape must only exist on the bad frames, and follow the arm.

1. Press ++i++. The shape now starts at this frame.
2. Go to the last bad frame, and press ++o++. The shape now ends here.
3. Drag the points to put them back on the arm.

![Setting the range of the shape, then moving its points](../images/armMotion.gif)

You only placed the arm on two frames. mrRoto moves it on the frames between them.

!!! tip

    Go through the frames. If the shape drifts somewhere, fix it there too.

## 5. Remove the lamp post

1. Press ++r++, then drag a rectangle over the lamp post.
2. Click **Subtract**, in the settings on the right.

![Drawing a rectangle over the lamp post, then clicking Subtract](../images/lamp.gif)

The lamp post does not move, so one rectangle is enough for all the frames.

## 6. Save and compute

1. Press ++ctrl+s++. The shapes go in the node.
2. In Meshroom, compute the `Roto` node.
3. Connect its **Masks Folder** output to the nodes that use the masks.

!!! warning "Set the mask extension to `exr`"

    mrRoto writes EXR masks. Many nodes look for PNG masks by default, and ignore the others. See
    [Use the masks in the next nodes](../node.md#use-the-masks-in-the-next-nodes).

!!! success "Well done!"

    Your masks are fixed. To go further, learn to [animate a shape](../editor/animate.md), or look at
    the [shortcuts](../shortcuts.md).
