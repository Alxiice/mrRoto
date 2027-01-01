__version__ = "1.0"

import json
import logging
from pathlib import Path

from meshroom.core import desc
from pyalicevision import parallelization as avpar

logger = logging.getLogger("Roto")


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

The masks only have black and white pixels. A gray pixel becomes white from 50%.
"""

    size = avpar.DynamicViewsSize("input")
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
            description="Open the editor. The input and the masks must be computed.",
        ),
        RotoShapesParam(
            name="shapes",
            label="Shapes",
            description="Shapes drawn in the editor, as JSON. Do not edit them by hand.",
            value="",
            advanced=True,
        ),
    ]

    outputs = [
        desc.File(
            name="output",
            label="Masks Folder",
            description="Folder of the masks, named like the images.",
            value="{nodeCacheFolder}",
        ),
        desc.File(
            name="masks",
            label="Masks",
            description="Mask of each image.",
            semantic="image",
            value="{nodeCacheFolder}/<FILESTEM>.exr",
        ),
    ]

    def onEditShapesClicked(self, node) -> None:
        """Open the editor. Meshroom calls this when the button is clicked."""
        from .launcher import openEditor
        openEditor(node)

    def processChunk(self, chunk) -> None:
        """Write the masks of one block of images."""
        import numpy as np
        from rotoLib.rasterizer import drawMask
        from rotoLib.sequence import checkSequence, findMasks, loadViews, readMask, writeMask
        from rotoLib.shapes import fromJson

        node = chunk.node
        data = fromJson(node.shapes.value)
        masksFolder = node.masksFolder.value if data.useIncomingMask else ""
        if masksFolder and not Path(masksFolder).is_dir():
            raise FileNotFoundError(f"The masks folder '{masksFolder}' does not exist.")

        views = loadViews(node.input.value)
        checkSequence(views)
        views = views[chunk.range.start:chunk.range.end]
        maskPaths = findMasks(masksFolder, views) if masksFolder else {}
        for view in views:
            maskPath = maskPaths.get(view.frame)
            if maskPath:
                mask = readMask(maskPath, view)
            else:
                mask = np.zeros((view.height, view.width), np.float32)
                if masksFolder:
                    logger.warning(f"No mask for '{view.path.name}': it starts black.")
            writeMask(Path(node.output.value, view.path.stem + ".exr"),
                      drawMask(data, view.frame, mask))
