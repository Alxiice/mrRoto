__version__ = "1.0"

import logging
from pathlib import Path

from meshroom.core import desc
from pyalicevision import parallelization as avpar

logger = logging.getLogger("Roto")


class Roto(desc.Node):
    """
Draw, animate and correct masks by hand.

The node reads the masks of an image sequence, and writes them in a new folder that other nodes can
use in the same way. Images without a mask get a black one.

The editor is not available yet, so the masks are not changed.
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
            label="Edit Shapes",
            description="Open the editor. Not available yet.",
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

    def processChunk(self, chunk):
        """Write the masks of one block of images."""
        import numpy as np
        from rotoLib.sequence import findMask, loadViews, readMask, writeMask

        node = chunk.node
        masksFolder = node.masksFolder.value
        if masksFolder and not Path(masksFolder).is_dir():
            raise FileNotFoundError(f"The masks folder '{masksFolder}' does not exist.")

        views = loadViews(node.input.value)
        for view in views[chunk.range.start:chunk.range.end]:
            maskPath = findMask(masksFolder, view) if masksFolder else None
            if maskPath:
                mask = readMask(maskPath, view)
            else:
                mask = np.zeros((view.height, view.width), np.float32)
                if masksFolder:
                    logger.warning(f"No mask for '{view.path.name}': it starts black.")
            writeMask(Path(node.output.value, view.path.stem + ".exr"), mask)
