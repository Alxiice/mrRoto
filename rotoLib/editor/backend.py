"""Data and actions of the editor. The interface is in the qml folder."""
from pathlib import Path
from typing import Any

import numpy as np
from PySide6.QtCore import Property, QLocale, QObject, QSize, Signal, Slot
from PySide6.QtGui import QImage
from PySide6.QtQuick import QQuickImageProvider

from rotoLib.editor.display import imageToScreen, maskToMatte, maskToTint, outlineToSvg, toBytes
from rotoLib.editor.frameCache import FrameCache
from rotoLib.editor.savedCopies import SavedCopies
from rotoLib.editor.session import Session
from rotoLib.editor.shapeEditor import ShapeEditor
from rotoLib.rasterizer import Output, drawMask
from rotoLib.sequence import View, findMasks, readMask
from rotoLib.shapes import RotoData


class ImageProvider(QQuickImageProvider):
    """Gives the current image and its mask to QML.

    The addresses are `plate/<version>/<gain>/<gamma>`, `incoming/<version>`, `matte/<version>` and
    `tint/<version>`. The versions are there because QML reads an image again only when its address
    changes.
    """

    def __init__(self) -> None:
        super().__init__(QQuickImageProvider.Image)
        # At full size, or its small copy. None if it cannot be read. The masks can be small too.
        self.image: np.ndarray | None = None
        # The backend sets both masks before the window opens.
        self.incoming: np.ndarray  # The incoming mask, black if there is none.
        self.mask: np.ndarray      # The incoming mask corrected by the shapes, like in the node.

    def requestImage(self, address: str, size: QSize, requestedSize: QSize) -> QImage:
        kind, _, *settings = address.split("/")
        if kind == "plate":
            gain, gamma = map(float, settings)
            # QML only asks for an image that could be read, here and in getPixelAt.
            return imageToScreen(self.image, gain, gamma)  # pyright: ignore[reportArgumentType]
        if kind == "tint":
            return maskToTint(self.mask)
        return maskToMatte(self.incoming if kind == "incoming" else self.mask)


# What divides the size of the images during the playback.
PLAYBACK_SIZES: dict[str, int] = {"Full": 1, "Half": 2, "Quarter": 4}

# Approximate width of the mask while a shape moves, if the image is larger. A full 4K mask takes
# 50 ms, which is too slow to follow the mouse, and one of this size 11 ms.
PREVIEW_WIDTH = 2048


class Backend(QObject):
    """Gives the sequence of a session to QML, one frame at a time."""

    frameChanged = Signal()
    imageChanged = Signal()
    maskChanged = Signal()
    missingMasksChanged = Signal()
    playbackSizeChanged = Signal()
    readyFramesChanged = Signal()
    messageChanged = Signal()
    outlinesChanged = Signal()
    saveStatusChanged = Signal()
    blockReasonChanged = Signal()
    outputChanged = Signal()

    def __init__(self, session: Session, views: list[View],
                 historyPath: Path | None = None, savedCopies: SavedCopies | None = None) -> None:
        super().__init__()
        self.imageProvider: ImageProvider = ImageProvider()
        self._session: Session = session
        self._output: Output = session.output
        self._views: dict[int, View] = {view.frame: view for view in views}
        self._maskPaths: dict[int, Path] = self._findMasks()  # By frame.
        self._imageSize: QSize = QSize(views[0].width, views[0].height)
        self._missingFrames: list[int] = []  # Those without an incoming mask, if it is used.
        self._imageVersion: int = 0
        self._maskVersion: int = 0
        self._saveStatus: str = ""
        self._blockReason: str = ""
        self._shapes: ShapeEditor = ShapeEditor(session.data, list(self._views), historyPath)
        self._savedCopies: SavedCopies | None = savedCopies
        self._cache: FrameCache = FrameCache(self._views, self._maskPaths, self._shapes.data,
                                             savedCopies, session.output)
        self._playbackSize: str = "Half"
        self._savedData: RotoData = self._shapes.data  # What the node has.
        self._sentData: RotoData = self._shapes.data   # What the last save sent.
        self._shapes.dataChanged.connect(self._onShapesChanged)
        # A change of the shapes also emits selectionChanged.
        for signal in (self.frameChanged, self._shapes.selectionChanged):
            signal.connect(self.outlinesChanged)
        for signal in (self.imageChanged, self.maskChanged):
            signal.connect(self.messageChanged)
        self._cache.imageRead.connect(self._onImageRead)
        self._cache.copiesChanged.connect(self.readyFramesChanged)
        session.saved.connect(self._onSaved)
        session.refused.connect(lambda reason: self._setSaveStatus(f"Not saved: {reason}"))
        session.blocked.connect(self._setBlockReason)
        session.outputChanged.connect(self._setOutput)
        self._frame: int  # The current frame.
        self._maskProblem: str  # Why its mask cannot be read, or an empty text.
        self._isMaskPreviewed: bool  # True while the mask is the one of previewMask.
        self.showFrame(views[0].frame)  # Sets them.
        self._updateMissingFrames()

    @Slot(int)
    def showFrame(self, frame: int) -> None:
        """Show the image and the mask of a frame.

        If the image has a small copy, show it until the full image is read. The playback only
        shows the small copies and their masks.
        """
        self._frame = frame
        self._cache.goTo(frame)
        self._showImage()
        self._readIncoming()
        self._drawMask()
        self.frameChanged.emit()

    @Slot()
    def reloadMasks(self) -> None:
        """Look for the incoming masks again, and read all the files again."""
        self._maskPaths = self._findMasks()
        self._updateMissingFrames()
        self._cache.reload(self._maskPaths)
        self.showFrame(self._frame)

    @Slot(bool)
    def setPlaying(self, isPlaying: bool) -> None:
        """Start or stop the playback, which calls showFrame for each frame."""
        self._cache.setPlaying(isPlaying)
        self.showFrame(self._frame)

    @Slot(str)
    def setPlaybackSize(self, size: str) -> None:
        """Choose the size of the images of the playback, in PLAYBACK_SIZES."""
        self._playbackSize = size
        self._cache.setDivider(PLAYBACK_SIZES[size])
        self.playbackSizeChanged.emit()
        self.showFrame(self._frame)

    @Slot(int)
    def moveFrame(self, offset: int) -> None:
        """Show the image that is some images after the current one, or before it."""
        frames = list(self._views)
        index = frames.index(self._frame) + offset
        if 0 <= index < len(frames):
            self.showFrame(frames[index])

    @Slot(list, float)
    def previewMask(self, points: list[list[float]], feather: float) -> None:
        """Draw the mask with other values for the selected shape, while the user changes them.

        Without points, draw the real mask again after a preview.
        """
        if points:
            step = max(1, round(self._imageSize.width() / PREVIEW_WIDTH))
            incoming = self.imageProvider.incoming[::step, ::step]
            data = self._shapes.copyDataAndSetValues(points, feather)
            mask = drawMask(data, self._frame, incoming, (1 / step, 1 / step), self._output)
            self._showMask(toBytes(mask))  # The type of the small copies.
            self._isMaskPreviewed = True
        elif self._isMaskPreviewed:
            self._drawMask()

    @Slot(int, int, str, result=list)
    def getPixelAt(self, x: int, y: int, mode: str) -> list[float]:
        """Return the red, green and blue values of a pixel, in what this display mode shows."""
        provider = self.imageProvider
        masks = {"Matte": provider.mask, "Incoming": provider.incoming}
        if mode in masks:
            return [float(masks[mode][y, x])] * 3
        return provider.image[y, x].tolist()  # pyright: ignore[reportOptionalSubscript]

    @Slot()
    def save(self) -> None:
        """Send the shapes to Meshroom."""
        self._setSaveStatus("Saving...")
        self._session.data = self._sentData = self._shapes.data
        try:
            self._session.save()
        except OSError as error:
            self._setSaveStatus(f"Not saved: {error.strerror}")

    def _findMasks(self) -> dict[int, Path]:
        """Return the incoming mask of each frame that has one."""
        if not self._session.masksFolder:
            return {}
        try:
            return findMasks(self._session.masksFolder, list(self._views.values()))
        except OSError:  # The node that makes the folder is not computed yet.
            return {}

    def _updateMissingFrames(self) -> None:
        """Find the images without an incoming mask. There are none if the node uses no masks."""
        isUsed = self._session.masksFolder and self._shapes.data.useIncomingMask
        missing = [frame for frame in self._views if isUsed and frame not in self._maskPaths]
        if missing != self._missingFrames:
            self._missingFrames = missing
            self.missingMasksChanged.emit()

    def _hasNoMasks(self) -> bool:
        """Return True if masks are expected, but no image has one."""
        return len(self._missingFrames) == len(self._views)

    def _showImage(self) -> None:
        """Show the best image that is ready for the current frame."""
        played = self._cache.getPlayed()
        self.imageProvider.image = played[0].image if played else self._cache.getImage()
        self._imageVersion += 1
        self.imageChanged.emit()

    def _onImageRead(self, frame: int) -> None:
        if frame == self._frame:
            self._showImage()

    def _isFullImage(self) -> bool:
        """Return True if the full image is shown, and False for its copy or nothing."""
        image = self.imageProvider.image
        return image is not None and image.dtype != np.uint8

    def _describeQuality(self) -> str:
        """Return the size of the image that is shown."""
        return "Full size" if self._isFullImage() else f"{self._playbackSize} size"

    def _readIncoming(self) -> None:
        """Read the incoming mask of the current frame, which is black if there is none."""
        view, maskPath = self._views[self._frame], self._maskPaths.get(self._frame)
        self._maskProblem = ""
        if self._session.masksFolder and not maskPath:
            self._maskProblem = "No mask for this image: it starts black."
        played = self._cache.getPlayed()
        if played:
            self.imageProvider.incoming = played[0].incoming
            return
        self.imageProvider.incoming = np.zeros((view.height, view.width), np.float32)
        try:
            if maskPath:
                self.imageProvider.incoming = readMask(maskPath, view)
        except (OSError, ValueError) as error:
            self._maskProblem = str(error)

    def _drawMask(self) -> None:
        """Correct the incoming mask of the current frame with the shapes."""
        played = self._cache.getPlayed()
        self._isMaskPreviewed = False
        self._showMask(played[1] if played else drawMask(
            self._shapes.data, self._frame, self.imageProvider.incoming, output=self._output))

    def _showMask(self, mask: np.ndarray) -> None:
        self.imageProvider.mask = mask
        self._maskVersion += 1
        self.maskChanged.emit()

    def _describeProblems(self) -> str:
        """Return the problems of the current frame. Those of an unused mask are left out.

        Without any mask, another message already says it for all the images.
        """
        isMaskShown = self._shapes.data.useIncomingMask and not self._hasNoMasks()
        maskProblem = self._maskProblem if isMaskShown else ""
        return "\n".join(filter(None, (maskProblem, self._cache.getProblem())))

    def _onShapesChanged(self) -> None:
        self._updateMissingFrames()
        self._cache.setData(self._shapes.data)
        self._drawMask()
        self._showIfSaved()

    def _setOutput(self, output: Output) -> None:
        """Show the masks with other settings of the node."""
        self._output = output
        self.outputChanged.emit()
        self._cache.setOutput(output)
        self._drawMask()

    def _onSaved(self) -> None:
        # The shapes may have changed since they were sent.
        self._savedData = self._sentData
        self._showIfSaved()

    def _showIfSaved(self) -> None:
        self._setSaveStatus("Unsaved changes" if self._isUnsaved() else "Saved")

    def _isUnsaved(self) -> bool:
        """Return True if the node does not have the current shapes."""
        return self._shapes.data is not self._savedData

    def _setSaveStatus(self, status: str) -> None:
        self._saveStatus = status
        self.saveStatusChanged.emit()

    def _setBlockReason(self, reason: str) -> None:
        self._blockReason = reason
        self.blockReasonChanged.emit()

    def _describeOutlines(self) -> list[dict[str, Any]]:
        """Return the outlines of the shapes that change the current mask."""
        return [{"path": outlineToSvg(shape.getOutlineAt(self._frame)),
                 "operation": shape.operation, "selected": index == self._shapes.selected}
                for index, shape in enumerate(self._shapes.data.shapes)
                if shape.isActive(self._frame)]

    def _describeReadyFrames(self) -> list[list[int]]:
        """Return the groups of frames that are ready for the playback."""
        return self._groupImages(self._cache.findReadyFrames())

    def _describeUpdatedFrames(self) -> list[list[int]]:
        """Return the groups of frames whose mask will be drawn again."""
        return self._groupImages(self._cache.findUpdatedFrames())

    def _describeDiskCache(self) -> str:
        """Return the size of the copies that are saved on the disk, and its limit."""
        if not self._savedCopies:
            return "Disk cache: off"
        size, maxSize = [
            QLocale.c().formattedDataSize(size, 1, QLocale.DataSizeTraditionalFormat)
            for size in (self._savedCopies.size, self._savedCopies.maxSize)]
        return f"Disk cache: {size} of {maxSize}"

    def _groupImages(self, frames: set[int]) -> list[list[int]]:
        """Return the first and the last frame of each group of images that follow each other.

        Their numbers may have gaps. One group per image would be slow to show.
        """
        images = list(self._views)
        groups = _groupFrames([index for index, frame in enumerate(images) if frame in frames])
        return [[images[first], images[last]] for first, last in groups]

    nodeLabel = Property(str, lambda self: self._session.nodeLabel, constant=True)
    frames = Property(list, lambda self: list(self._views), constant=True)
    imageSize = Property(QSize, lambda self: self._imageSize, constant=True)
    frame = Property(int, lambda self: self._frame, notify=frameChanged)
    message = Property(str, _describeProblems, notify=messageChanged)
    hasImage = Property(bool, lambda self: self.imageProvider.image is not None,
                        notify=imageChanged)
    isFullImage = Property(bool, _isFullImage, notify=imageChanged)
    quality = Property(str, _describeQuality, notify=imageChanged)
    imageVersion = Property(int, lambda self: self._imageVersion, notify=imageChanged)
    isFullMask = Property(bool, lambda self: self.imageProvider.mask.dtype != np.uint8,
                          notify=maskChanged)
    maskVersion = Property(int, lambda self: self._maskVersion, notify=maskChanged)
    playbackSize = Property(str, lambda self: self._playbackSize, notify=playbackSizeChanged)
    playbackSizes = Property(list, lambda self: list(PLAYBACK_SIZES), constant=True)
    readyFrames = Property(list, _describeReadyFrames, notify=readyFramesChanged)
    updatedFrames = Property(list, _describeUpdatedFrames, notify=readyFramesChanged)
    diskCache = Property(str, _describeDiskCache, notify=readyFramesChanged)
    missingMasks = Property(list, lambda self: _groupFrames(self._missingFrames),
                            notify=missingMasksChanged)
    hasNoMasks = Property(bool, _hasNoMasks, notify=missingMasksChanged)
    outlines = Property(list, _describeOutlines, notify=outlinesChanged)
    points = Property(list, lambda self: self._shapes.getPointsAt(self._frame),
                      notify=outlinesChanged)
    feather = Property(float, lambda self: self._shapes.getFeatherAt(self._frame),
                       notify=outlinesChanged)
    curveValues = Property(list, lambda self: self._shapes.getCurveValuesAt(self._frame),
                           notify=outlinesChanged)
    shapes = Property(QObject, lambda self: self._shapes, constant=True)
    isSoft = Property(bool, lambda self: self._output.isSoft, notify=outputChanged)
    saveStatus = Property(str, lambda self: self._saveStatus, notify=saveStatusChanged)
    isUnsaved = Property(bool, _isUnsaved, notify=saveStatusChanged)
    blockReason = Property(str, lambda self: self._blockReason, notify=blockReasonChanged)


def _groupFrames(frames: list[int]) -> list[list[int]]:
    """Return the first and the last frame of each group of frames that follow each other."""
    groups: list[list[int]] = []
    for frame in frames:
        if groups and frame == groups[-1][1] + 1:
            groups[-1][1] = frame
        else:
            groups.append([frame, frame])
    return groups
