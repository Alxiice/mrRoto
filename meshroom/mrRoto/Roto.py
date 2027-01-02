__version__ = "1.0"

import json
import logging
from pathlib import Path

from meshroom.core import desc

logger = logging.getLogger("Roto")

PROXY_DIVIDERS = {"half": 2, "quarter": 4}  # What divides the size of the masks.


def countViews(node) -> int:
    """Return the number of images of a node, which Meshroom shares between its blocks.

    DynamicViewsSize, from AliceVision, does not replace the variables of the path.
    """
    from pyalicevision import sfmData, sfmDataIO
    path = node.input.evalValue
    data = sfmData.SfMData()
    if not sfmDataIO.load(data, path, sfmDataIO.VIEWS):
        raise RuntimeError(f"Cannot read '{path}'.")
    return max(1, len(data.getViews()))


class RotoShapesParam(desc.StringParam):
    """The shapes, as JSON text that only the editor writes.

    Meshroom's text field keeps 32767 characters, and writes the cut text back when it loses the
    focus. Refusing invalid JSON keeps the shapes.
    """

    def validateValue(self, value: str) -> str:
        """Return the text, or raise a ValueError if it is not valid JSON."""
        value = super().validateValue(value)  # pyright: ignore[reportAssignmentType]
        if value:
            json.loads(value)
        return value


class Roto(desc.Node):
    """
Draw, animate and correct masks by hand.

The node reads the masks of an image sequence, corrects them with the shapes of the editor, and
writes them in a new folder that other nodes can use in the same way. Images without a mask start
black.

By default, the masks only have black and white pixels. A gray pixel becomes white from 50%.
"""

    size = countViews
    parallelization = desc.Parallelization(blockSize=40)

    category = "Masks/Operations"

    inputs = [
        desc.File(
            name="input",
            label="SfMData",
            description="SfMData file with the images of one sequence.",
            value="",
        ),
        desc.File(
            name="masksFolder",
            label="Masks Folder",
            description="Folder of the masks to correct, named by view ID or like the images.\n"
                        "Without a folder, all the masks start black.",
            value="",
        ),
        desc.PushButtonParam(
            name="editShapes",
            label="\ue3c9 Edit Shapes",  # The pen of Material Icons, a font of Meshroom.
            description="Open the editor. The SfMData must be computed.",
        ),
        RotoShapesParam(
            name="shapes",
            label="Shapes",
            description="Shapes drawn in the editor, as JSON. Do not edit them by hand.",
            value="",
            advanced=True,
        ),
        desc.ChoiceParam(
            name="outputType",
            label="Output Type",
            description="Values of the masks:\n"
                        " - binary: only black and white. A gray pixel becomes white from 50%.\n"
                        " - soft: also the grays of the edges and of the incoming masks.\n"
                        "AliceVision keeps every pixel that is not black, so a soft mask is "
                        "larger for its nodes.",
            value="binary",
            values=["binary", "soft"],
            exclusive=True,
        ),
        desc.BoolParam(
            name="maskInvert",
            label="Invert Masks",
            description="Exchange black and white in the masks.",
            value=False,
        ),
        desc.BoolParam(
            name="keepFilename",
            label="Keep Filename",
            description="Name the masks like the images, instead of by view ID.",
            value=True,
        ),
        desc.ChoiceParam(
            name="extensionOut",
            label="Mask Extension",
            description="Format of the masks. The next nodes must look for the same one.\n"
                        "With 'match images', it is the one of the images if it is exr, jpg or "
                        "png, and jpg otherwise.",
            value="match images",
            values=["match images", "jpg", "png", "exr"],
            exclusive=True,
        ),
        desc.BoolParam(
            name="createMaskProxies",
            label="Create Mask Proxies",
            description="Also write small JPG copies of the masks, to view them faster. They are "
                        "not for the other nodes.",
            value=False,
        ),
        desc.ChoiceParam(
            name="proxySize",
            label="Proxy Size",
            description="Size of the copies, compared with the masks.",
            value="quarter",
            values=list(PROXY_DIVIDERS),
            exclusive=True,
            enabled=lambda node: node.createMaskProxies.value,
        ),
        desc.IntParam(
            name="proxyQuality",
            label="Proxy Quality",
            description="Quality of the JPG files. A smaller one makes smaller files.",
            value=80,
            range=(1, 100, 1),
            enabled=lambda node: node.createMaskProxies.value,
        ),
    ]

    outputs = [
        desc.File(
            name="output",
            label="Masks Folder",
            description="Folder of the masks.",
            value="{nodeCacheFolder}",
        ),
        desc.File(
            name="masks",
            label="Masks",
            description="Mask of each image.",
            semantic="image",
            value=None,  # Set by processChunk, as the extension can depend on the images.
        ),
        desc.File(
            name="proxyFolder",
            label="Proxy Folder",
            description="Folder of the small copies, named like the masks.",
            value="{nodeCacheFolder}/proxy",
            enabled=lambda node: node.createMaskProxies.value,
        ),
        desc.File(
            name="proxies",
            label="Proxies",
            description="Small copy of the mask of each image.",
            semantic="image",
            value=lambda node: "{nodeCacheFolder}/proxy/"
                               + ("<FILESTEM>" if node.keepFilename.value else "<VIEW_ID>")
                               + ".jpg",
            enabled=lambda node: node.createMaskProxies.value,
        ),
    ]

    def onEditShapesClicked(self, node) -> None:
        """Open the editor. Meshroom calls this when the button is clicked."""
        from .launcher import openEditor
        openEditor(node)

    def processChunk(self, chunk) -> None:
        """Write the masks of one block of images."""
        import numpy as np
        from rotoLib.rasterizer import Output, drawMask
        from rotoLib.sequence import (checkSequence, findMasks, getMaskExtension, loadViews,
                                      readMask, writeMask, writeProxy)
        from rotoLib.shapes import fromJson

        node = chunk.node
        data = fromJson(node.shapes.value)
        output = Output(node.outputType.value == "soft", node.maskInvert.value)
        # With evalValue, a path can have variables, like ${ASSETS}/masks.
        masksFolder = node.masksFolder.evalValue if data.useIncomingMask else ""
        if masksFolder and not Path(masksFolder).is_dir():
            raise FileNotFoundError(f"The masks folder '{masksFolder}' does not exist.")

        views = loadViews(node.input.evalValue)
        checkSequence(views)
        extension = (getMaskExtension(views) if node.extensionOut.value == "match images"
                     else f".{node.extensionOut.value}")
        # Meshroom replaces the name for each image of the viewer.
        name = "<FILESTEM>" if node.keepFilename.value else "<VIEW_ID>"
        node.masks.value = f"{node.output.value}/{name}{extension}"
        views = views[chunk.range.start:chunk.range.end]
        maskPaths = findMasks(masksFolder, views) if masksFolder else {}
        proxyFolder = Path(node.proxyFolder.value)
        if node.createMaskProxies.value:
            proxyFolder.mkdir(exist_ok=True)  # Another block may have made it.
        for view in views:
            maskPath = maskPaths.get(view.frame)
            if maskPath:
                mask = readMask(maskPath, view)
            else:
                mask = np.zeros((view.height, view.width), np.float32)
                if masksFolder:
                    logger.warning(f"No mask for '{view.path.name}': it starts black.")
            name = view.path.stem if node.keepFilename.value else str(view.viewId)
            mask = drawMask(data, view.frame, mask, output=output)
            writeMask(Path(node.output.value, name + extension), mask)
            if node.createMaskProxies.value:
                writeProxy(proxyFolder / f"{name}.jpg", mask,
                           PROXY_DIVIDERS[node.proxySize.value], node.proxyQuality.value)
