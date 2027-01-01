# Combine shapes

The list on the right shows your shapes, with the **Incoming mask** at the bottom. Click **Settings**
below it to open the settings of the selected shape, and again to close them.

![The list of the shapes, and the settings of the selected one](../images/shapePanel.png){ width="320" }

## Add or subtract

Select a shape, then choose its **Operation** in the settings:

- **Add** keeps what is inside the shape.
- **Subtract** removes what is inside the shape.

## Change the order

The mask is made from the bottom of the list to the top. Each shape changes the result of those below
it.

Drag a shape in the list to move it.

![Moving a shape that subtracts below a shape that adds, then back](../images/order.gif)

Here, **Lantern** subtracts. Above **Lighthouse**, it removes the lantern. Below it, **Lighthouse**
adds the lantern again.

## Rename a shape

Double-click it in the list, type the name, then press ++enter++. ++esc++ keeps the old name.

## Duplicate a shape

Select it, then press ++ctrl+d++. The copy has the same settings and keys. It is just above the first
one, in the list and on the image.

## Choose the frames

By default, a shape is on **All frames**. To use it on some of them only:

1. Go to the first frame, and press ++i++.
2. Go to the last frame, and press ++o++.

You can also type the numbers in **Frames**, in the settings. The list shows them next to the name of the shape.

## Turn a shape off

Uncheck it in the list. It stays there, but no longer changes the mask.

Uncheck **Incoming mask** to ignore the original masks, and only use your shapes.

??? example "Replace a mask that is completely wrong"

    On a range where nothing is good:

    1. Draw a rectangle larger than the image, and set it to **Subtract**.
    2. Set its frames with ++i++ and ++o++.
    3. Draw the right shape above it, and give it the same frames.
