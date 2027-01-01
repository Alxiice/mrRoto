---
title: Home
hide:
  - navigation
  - toc
---

<div class="home-banner" markdown>

# ![mrRoto](images/bannerAnimated.svg){ .off-glb }

**Draw, animate and correct masks by hand, inside [Meshroom](https://github.com/alicevision/Meshroom).**

[Get started](start/installation.md){ .md-button .md-button--primary }
[See the shortcuts](shortcuts.md){ .md-button }

</div>

Automatic masks are rarely perfect. A sail is missing for a few frames. A lighthouse is kept by
mistake. With mrRoto, you fix these frames with a few animated shapes.

![Drawing the missing sail of a boat, then removing a lighthouse](images/home.gif)

## Before and after

The sail was missing on ten frames, and the lighthouse was on all of them. Two shapes fix the whole
sequence.

<div class="grid" markdown>

<figure markdown="span">
  ![Mask without the sail, and with the lighthouse](images/maskBefore.png)
  <figcaption>The automatic mask</figcaption>
</figure>

<figure markdown="span">
  ![Mask of the whole boat, without the lighthouse](images/maskAfter.png)
  <figcaption>The mask after mrRoto</figcaption>
</figure>

</div>

## What you can do

<div class="grid cards" markdown>

-   :lucide-pen-tool:{ .lg .middle } **Draw**

    ---

    Draw with curves, rectangles and ellipses. Each shape adds to the mask, or removes from it.

    [Draw a shape](editor/draw.md)

-   :lucide-diamond:{ .lg .middle } **Animate**

    ---

    Move the shape on a few frames. mrRoto fills the frames between them.

    [Animate a shape](editor/animate.md)

-   :lucide-chart-spline:{ .lg .middle } **Refine**

    ---

    Check the motion on its curves, and ease it with handles.

    [Refine with curves](editor/curves.md)

-   :lucide-history:{ .lg .middle } **Work safely**

    ---

    Every change is kept on the disk. After a crash, your work is still there.

    [Save and undo](editor/save.md)

-   :lucide-workflow:{ .lg .middle } **Use it anywhere**

    ---

    The result is a folder of masks. The other nodes read it like any other.

    [The Roto node](node.md)

-   :lucide-keyboard:{ .lg .middle } **Go fast**

    ---

    Every tool has its key.

    [Keyboard and mouse](shortcuts.md)

</div>

!!! info "In development"

    mrRoto works, but there is no release yet. New tools are on their way.
