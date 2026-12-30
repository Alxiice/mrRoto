"""Images of a sequence, and their masks."""
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np

MASK_EXTENSIONS = (".exr", ".png", ".jpg")


@dataclass
class View:
    """One image of the sequence, as described in the SfMData."""
    viewId: int
    frame: int
    path: Path
    width: int
    height: int


def loadViews(sfmDataPath):
    """Return the views of an SfMData file, in the order of the frames."""
    from pyalicevision import sfmData, sfmDataIO
    data = sfmData.SfMData()
    if not sfmDataIO.load(data, str(sfmDataPath), sfmDataIO.VIEWS):
        raise ValueError(f"Cannot read the SfMData '{sfmDataPath}'.")

    views = []
    for viewId, view in data.getViews().items():
        image = view.getImage()
        views.append(View(viewId, view.getFrameId(), Path(image.getImagePath()),
                          image.getWidth(), image.getHeight()))
    views.sort(key=lambda view: (view.frame, view.path))
    _checkNames(views)
    return views


def _checkNames(views):
    """Refuse images with the same name: their masks would overwrite each other."""
    for name, count in Counter(view.path.stem for view in views).items():
        if count > 1:
            raise ValueError(f"{count} images are named '{name}'. Use one Roto node per sequence.")


def findMask(folder, view):
    """Return the mask file of a view, or None. The names are tried in AliceVision's order."""
    for name in (str(view.viewId), view.path.stem):
        for extension in MASK_EXTENSIONS:
            path = Path(folder, name + extension)
            if path.is_file():
                return path
    return None


def readMask(path, view):
    """Return the mask of a view, as an array of numbers from 0 to 1."""
    import OpenImageIO as oiio
    image = oiio.ImageBuf(str(path))
    if not image.read():
        raise OSError(f"Cannot read the mask '{path}': {image.geterror()}")
    pixels = image.get_pixels(oiio.FLOAT)
    height, width = pixels.shape[:2]
    # AliceVision ignores a mask of another size, with only a message in the log.
    if (width, height) != (view.width, view.height):
        raise ValueError(f"The mask '{path}' is {width} x {height}, "
                         f"but its image is {view.width} x {view.height}.")
    return pixels[:, :, 0]


def writeMask(path, mask):
    """Write a mask in a lossless EXR file with one channel."""
    import OpenImageIO as oiio
    image = oiio.ImageBuf(np.ascontiguousarray(mask[:, :, np.newaxis], dtype=np.float32))
    image.specmod()["compression"] = "zip"
    if not image.write(str(path), oiio.HALF):
        raise OSError(f"Cannot write the mask '{path}': {image.geterror()}")
