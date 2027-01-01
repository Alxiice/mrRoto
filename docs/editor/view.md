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

## Play

Press ++space++. The playback shows 24 images per second. If the computer is too slow, it skips some
images, so the speed is always right. The outlines are hidden meanwhile. If some frame numbers are
missing, the playback goes straight to the next image.

The playback stops when you edit a shape.

It uses the small copies of the images, with masks of the same size. A line under the timeline says
what is ready:

| Color | Meaning |
|---|---|
| Green | The frame is ready |
| Orange | The mask is being drawn again, after a change of the shapes |
| No color | The image is not read yet |

??? question "How do I make the playback faster, or sharper?"

    Click **Half**, in the top bar, and choose another size. The images are then read again. At quarter
    size, more images fit in the memory. At full size, large images may be skipped.

??? question "Why is a long sequence never all green?"

    The copies take up to 4 GB of memory. In 4K, this is about 350 images at half size, and 1400 at
    quarter size. The editor keeps those around the current frame.

## Full image or small copy

When the editor opens, it makes a small copy of each image, from the current frame outwards. You can
work meanwhile. The copies have the size chosen for the playback: half size, unless you change it.

On a new frame, the small copy shows at once. The full image replaces it a moment later. The label at
the bottom left of the image says which one you see.

The copies are also saved on the disk, so the same images load faster the next time. An image that
changes gets a new copy.

??? question "How much room do they take on the disk?"

    4 GB at most. When the limit is reached, the editor deletes those that you have not used for the
    longest time. The bar at the bottom of the window shows their size. They are only there to save
    time: you can delete the folder when the editor is closed.

    - On Windows: `%LOCALAPPDATA%\cache\mrRoto\copies`
    - On Linux: `~/.cache/mrRoto/copies`

??? info "What is different in the small copy?"

    At half size, it has half of the width and of the height. At any size, even full, it loses what is
    brighter than white. With a **Gain** below 1, a bright sky can look darker in the playback.

??? question "I rendered the images again. Why do I see the old ones?"

    The editor keeps them in memory. Close it, and open it again.

## See dark or bright areas

Use **Gain** and **Gamma** to see details in the shadows or in the sky. Click a name to reset it.

They only change the display. The images and the masks stay the same.

## Read a pixel

Move the mouse over the image. The top bar shows the position of the pixel and its color. The color
only shows when the playback is stopped and the full image is read.

![The top bar, with the modes, the zoom, the brightness and the pixel](../images/topBar.png)

??? info "Which color is it?"

    It is the value in the file, without the gain and the gamma. In **Matte** and **Incoming**, it is
    the value of the mask: 0 for black and 1 for white.
