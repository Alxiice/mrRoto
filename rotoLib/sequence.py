"""Images of a sequence."""
from collections import Counter
from dataclasses import dataclass
from pathlib import Path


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
