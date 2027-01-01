# Look at the images

## Choose what to see

| Mode | Key | What it shows |
|---|---|---|
| **Overlay** | ++1++ | The image, with the mask in red |
| **Matte** | ++2++ | The final mask only |
| **Incoming** | ++3++ | The mask before your shapes |
| **Plate** | ++4++ | The image only |

![Going through the four display modes](../images/modes.gif)

!!! tip

    Press ++2++ then ++3++ to compare your mask with the original one.

## Zoom and move

- **Zoom:** turn the mouse wheel. The point under the mouse stays in place.
- **Move:** drag with the middle button.
- **See the whole image:** press ++f++.

## Change the frame

- Press ++left++ and ++right++ for the previous and next images.
- Drag the blue handle of the timeline.
- Type a frame number in the box, then press ++enter++.
- Press ++space++ to play, and again to stop.

The mouse wheel also zooms in the timeline, and the middle button moves it.

A red line under the frame numbers marks the images without an incoming mask. They start black.

## Full size or half size

When the editor opens, it makes a small copy of each image, from the current frame outwards. You can
work meanwhile.

On a new frame, the small copy shows at once. The full image replaces it a moment later. The label at
the bottom left of the image says which one you see.

??? info "What is different in the small copy?"

    It has half of the width and of the height, and loses what is brighter than white. With a **Gain**
    below 1, a bright sky can change a little when the full image arrives.

??? question "I rendered the images again. Why do I see the old ones?"

    The editor keeps them in memory. Close it, and open it again.

??? question "Why is the playback slow?"

    The editor reads each image at full size. Large images play slower than 24 images per second.

## See dark or bright areas

Use **Gain** and **Gamma** to see details in the shadows or in the sky. Click a name to reset it.

They only change the display. The images and the masks stay the same.

## Read a pixel

Move the mouse over the image. The top bar shows the position of the pixel and its color. The color
of the image only shows at full size.

![The top bar, with the modes, the zoom, the brightness and the pixel](../images/topBar.png)

??? info "Which color is it?"

    It is the value in the file, without the gain and the gamma. In **Matte** and **Incoming**, it is
    the value of the mask: 0 for black and 1 for white.
