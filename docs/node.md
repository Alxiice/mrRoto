# The Roto node

`Roto` reads the masks of an image sequence, corrects them with your shapes, and writes new masks. It
is in the **Masks/Operations** category.

![The attributes of the node](images/node.png)

## Inputs

| Attribute | What to connect |
|---|---|
| **SfMData** | The images. They usually come from a `CameraInit` node |
| **Masks Folder** | The masks to correct. Optional: without them, all the masks start black |
| **Edit Shapes** | This button opens the editor. The masks can be computed later |
| **Shapes** | Your shapes, as text. Only the editor changes them. It is an advanced attribute, so it is hidden by default |

The next attributes choose [how the masks are written](#settings-of-the-masks), and can write small
copies of them. See [Mask proxies](#mask-proxies).

The paths can have environment variables, like `${ASSETS}/masks`.

!!! note "Rules for the images"

    - Only one sequence for each `Roto` node.
    - A different frame number in each name, like `shot.1001.png`.
    - The same size for all the images.

??? info "How does it find the mask of an image?"

    It looks in the folder for a file with the view ID, then for one with the name of the image. The
    file can be an EXR, a PNG or a JPG.

    If a mask is missing, the image starts black. The editor marks it on the timeline, and the log of
    the node says so.

## Settings of the masks

| Attribute | What it does |
|---|---|
| **Output Type** | `binary`: only black and white. A gray pixel becomes white from 50%. `soft`: the edges, the [feather](editor/combine.md#soften-the-edge) and the incoming masks keep their grays |
| **Invert Masks** | Exchanges black and white, after all the shapes |
| **Keep Filename** | Names the masks like the images. Otherwise, their name is the view ID |
| **Mask Extension** | `match images`: the format of the images if it is EXR, JPG or PNG, and JPG otherwise. Or always `jpg`, `png` or `exr` |

The editor ignores these settings: it always shows soft masks, which are not inverted. You can change
them while it is open.

!!! warning "A soft mask is larger for the nodes of AliceVision"

    They keep every pixel that is not black, even a very dark gray. Use `soft` for other software, like
    a compositing one.

!!! warning "JPG masks are not exact"

    JPG changes some black pixels near the edges, and the nodes of AliceVision keep them. If your
    images are JPG files, choose `png` or `exr` for exact masks.

## Outputs

| Attribute | What it gives |
|---|---|
| **Masks Folder** | The folder of the new masks. Connect it to the next nodes |
| **Masks** | The mask of each image, for the viewer of Meshroom |
| **Proxy Folder** | The folder of the small copies, if you create them |
| **Proxies** | The small copy of each mask, for the viewer of Meshroom |

The masks have the same sizes as the images. By default, they also have their names and
their format.

## Mask proxies

Small JPG copies of the masks, to look at them quickly or to send them for a review. They have the
names of the masks.

| Attribute | What it does |
|---|---|
| **Create Mask Proxies** | Writes the copies, in the **Proxy Folder** |
| **Proxy Size** | `half` or `quarter` of the size of the masks |
| **Proxy Quality** | Quality of the JPG, from 1 to 100 |

!!! warning "Do not connect the proxies to the next nodes"

    They do not have the size of the images, and the JPG format changes the black pixels a little.

## Use the masks in the next nodes

Connect **Masks Folder** to the folder of masks of the next node. Then check these settings:

| Setting | Nodes | Value |
|---|---|---|
| **Mask Extension** | `FeatureExtraction`, `PrepareDenseScene`, `ExportImages`, `MeshMasking` | The format of the masks: by default, the one of the images |
| **Undistort Masks** | `MeshMasking` | On, if the lens has distortion |

!!! danger "Do not forget the extension"

    Their default is `png`, so they do not find EXR or JPG masks. You can also set the **Mask
    Extension** of the `Roto` node to `png`.

    `MaskProcessing` and `MaskEroding` only read EXR masks: set it to `exr` for them.
