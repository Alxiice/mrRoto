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

## Outputs

| Attribute | What it gives |
|---|---|
| **Masks Folder** | The folder of the new masks. Connect it to the next nodes |
| **Masks** | The mask of each image, for the viewer of Meshroom |

The masks are EXR files, with the same names and the same sizes as the images. They are only black and
white. A gray pixel becomes white from 50%.

## Use the masks in the next nodes

Connect **Masks Folder** to the folder of masks of the next node. Then check these settings:

| Setting | Nodes | Value |
|---|---|---|
| **Mask Extension** | `FeatureExtraction`, `PrepareDenseScene`, `ExportImages`, `MeshMasking` | `exr` |
| **Undistort Masks** | `MeshMasking` | On, if the lens has distortion |

!!! danger "Do not forget the extension"

    The default is `png`. These nodes then do not find the masks of mrRoto.
