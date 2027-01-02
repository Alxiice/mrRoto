"""Images of a sequence, and their masks."""
import os
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:  # Only for the type hints. The functions that use it import it.
    import OpenImageIO as oiio

MASK_EXTENSIONS: tuple[str, ...] = (".exr", ".png", ".jpg")
NO_FRAME = 0xFFFFFFFF  # AliceVision's frame number for an image that has none.


@dataclass
class View:
    """One image of the sequence, as described in the SfMData."""
    viewId: int
    frame: int
    path: Path
    width: int
    height: int


def loadViews(sfmDataPath: str | Path) -> list[View]:
    """Return the views of an SfMData file, in the order of the frames."""
    from pyalicevision import sfmData, sfmDataIO
    if not Path(sfmDataPath).is_file():
        raise FileNotFoundError(f"The SfMData '{sfmDataPath}' does not exist. "
                                "Compute the node that writes it first.")
    data = sfmData.SfMData()
    if not sfmDataIO.load(data, str(sfmDataPath), sfmDataIO.VIEWS):
        raise ValueError(f"Cannot read the SfMData '{sfmDataPath}'.")

    views: list[View] = []
    for viewId, view in data.getViews().items():
        image = view.getImage()
        views.append(View(viewId, view.getFrameId(), Path(image.getImagePath()),
                          image.getWidth(), image.getHeight()))
    views.sort(key=lambda view: (view.frame, view.path))
    _checkNames(views)
    return views


def _checkNames(views: list[View]) -> None:
    """Refuse images with the same name: their masks would overwrite each other."""
    for name, count in Counter(view.path.stem for view in views).items():
        if count > 1:
            raise ValueError(f"{count} images are named '{name}'. Use one Roto node per sequence.")


def checkSequence(views: list[View]) -> None:
    """Refuse what the shapes cannot follow: they have one key per frame, in pixels."""
    if not views:
        raise ValueError("There are no images.")
    unnumbered = [view.path.name for view in views if view.frame == NO_FRAME]
    if unnumbered:
        raise ValueError("Some images have no frame number, such as "
                         f"'{unnumbered[0]}'. Number the image files, like 'shot.1001.png'.")
    for frame, count in Counter(view.frame for view in views).items():
        if count > 1:
            raise ValueError(f"{count} images have the frame number {frame}. "
                             "Use one Roto node per sequence.")
    sizes = sorted({(view.width, view.height) for view in views})
    if len(sizes) > 1:
        names = ", ".join(f"{width} x {height}" for width, height in sizes)
        raise ValueError(f"The images have different sizes: {names}.")


def findMasks(folder: str | Path, views: list[View]) -> dict[int, Path]:
    """Return the mask file of each view that has one, by frame.

    The folder is listed once, as looking for each possible name is slow for a long sequence.
    """
    with os.scandir(folder) as entries:
        # Windows ignores the case of the names, and so does normcase there.
        files = {os.path.normcase(entry.name): Path(entry.path)
                 for entry in entries if entry.is_file()}
    masks: dict[int, Path] = {}
    for view in views:
        # In the order of AliceVision.
        names = [os.path.normcase(name + extension)
                 for name in (str(view.viewId), view.path.stem) for extension in MASK_EXTENSIONS]
        path = next((files[name] for name in names if name in files), None)
        if path:
            masks[view.frame] = path
    return masks


def openImage(path: str | Path, view: View) -> "oiio.ImageBuf":
    """Return the image file of a view, or its mask file, if it has the size of the view."""
    import OpenImageIO as oiio
    image = oiio.ImageBuf(str(path))
    if not image.read():
        raise OSError(f"Cannot read '{path}': {image.geterror()}")
    width, height = image.spec().width, image.spec().height
    # AliceVision ignores a mask of another size, with only a message in the log.
    if (width, height) != (view.width, view.height):
        raise ValueError(f"'{path}' is {width} x {height}, "
                         f"but the SfMData says {view.width} x {view.height}.")
    return image


def readMask(path: str | Path, view: View) -> np.ndarray:
    """Return the mask of a view, as an array of numbers from 0 to 1."""
    import OpenImageIO as oiio
    pixels = openImage(path, view).get_pixels(oiio.FLOAT)
    return pixels[:, :, 0]  # pyright: ignore[reportOptionalSubscript]


def getMaskExtension(views: list[View]) -> str:
    """Return the extension of the first image if a mask can have it, or .jpg.

    All the masks have the same one, as the next nodes only look for one.
    """
    extension = views[0].path.suffix.lower()
    return extension if extension in MASK_EXTENSIONS else ".jpg"


def resize(image: "oiio.ImageBuf", divider: int) -> "oiio.ImageBuf":
    """Return an image with its size divided by 1, 2 or 4."""
    import OpenImageIO as oiio
    spec = image.spec()
    # Without the crop or the overscan, as the masks follow the stored pixels.
    image.set_origin(0, 0)
    image.set_full(0, spec.width, 0, spec.height, 0, 1)
    # Each pixel becomes the average of four, once or twice.
    while divider > 1:
        divider //= 2
        spec = image.spec()
        half = oiio.ImageBuf(oiio.ImageSpec((spec.width + 1) // 2, (spec.height + 1) // 2,
                                            spec.nchannels, spec.format))
        if not oiio.ImageBufAlgo.resample(half, image):
            raise OSError(f"Cannot resize '{image.name}': {half.geterror()}")
        image = half
    return image


def writeMask(path: str | Path, mask: np.ndarray) -> None:
    """Write a mask with one channel: a lossless EXR, or a PNG or a JPG with 8 bits."""
    import OpenImageIO as oiio
    image = oiio.ImageBuf(np.ascontiguousarray(mask[:, :, np.newaxis], dtype=np.float32))
    isExr = Path(path).suffix == ".exr"
    # A JPG always changes some black pixels, and AliceVision then keeps them. The best quality
    # changes the fewest. PNG ignores this setting.
    image.specmod()["compression"] = "zip" if isExr else "jpeg:100"
    if not image.write(str(path), oiio.HALF if isExr else oiio.UINT8):
        raise OSError(f"Cannot write the mask '{path}': {image.geterror()}")


def writeProxy(path: str | Path, mask: np.ndarray, divider: int, quality: int) -> None:
    """Write a small JPG copy of a mask. See resize. The quality goes from 1 to 100."""
    import OpenImageIO as oiio
    pixels = np.ascontiguousarray(mask[:, :, np.newaxis], dtype=np.float32)
    image = resize(oiio.ImageBuf(pixels), divider)
    image.specmod()["compression"] = f"jpeg:{quality}"
    if not image.write(str(path), oiio.UINT8):
        raise OSError(f"Cannot write the proxy '{path}': {image.geterror()}")
