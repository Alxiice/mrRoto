"""Data and actions of the editor. The interface is in the qml folder."""
from PySide6.QtCore import Property, QObject, QSize, Signal, Slot
from PySide6.QtQuick import QQuickImageProvider

from rotoLib.editor.display import imageToScreen, maskToMatte, maskToTint, readImage
from rotoLib.sequence import findMask, readMask


class ImageProvider(QQuickImageProvider):
    """Gives the current image and its mask to QML.

    The addresses are `plate/<frame>/<gain>/<gamma>`, `matte/<frame>` and `tint/<frame>`. The
    frame is there because QML reads an image again only when its address changes.
    """

    def __init__(self):
        super().__init__(QQuickImageProvider.Image)
        self.image = None
        self.mask = None

    def requestImage(self, address, size, requestedSize):
        kind, _, *settings = address.split("/")
        if kind == "plate":
            gain, gamma = map(float, settings)
            return imageToScreen(self.image, gain, gamma)
        return maskToMatte(self.mask) if kind == "matte" else maskToTint(self.mask)


class Backend(QObject):
    """Gives the sequence of a session to QML, one frame at a time."""

    frameChanged = Signal()
    saveStatusChanged = Signal()
    blockReasonChanged = Signal()

    def __init__(self, session, views):
        super().__init__()
        self.imageProvider = ImageProvider()
        self._session = session
        self._views = {view.frame: view for view in views}
        self._imageSize = QSize(views[0].width, views[0].height)
        self._saveStatus = ""
        self._blockReason = ""
        session.saved.connect(lambda: self._setSaveStatus("Saved"))
        session.refused.connect(lambda reason: self._setSaveStatus(f"Not saved: {reason}"))
        session.blocked.connect(self._setBlockReason)
        self.showFrame(views[0].frame)

    @Slot(int)
    def showFrame(self, frame):
        """Read and show the image and the mask of a frame."""
        view = self._views[frame]
        folder = self._session.masksFolder
        maskPath = findMask(folder, view) if folder else None
        problems = [] if maskPath else ["No mask for this image."]
        image = mask = None
        try:
            image = readImage(view)
        except (OSError, ValueError) as error:
            problems.append(str(error))
        try:
            mask = readMask(maskPath, view) if maskPath else None
        except (OSError, ValueError) as error:
            problems.append(str(error))
        self.imageProvider.image = image
        self.imageProvider.mask = mask
        self._frame = frame
        self._message = "\n".join(problems)
        self.frameChanged.emit()

    @Slot(int)
    def moveFrame(self, offset):
        """Show the image that is some images after the current one, or before it."""
        frames = list(self._views)
        index = frames.index(self._frame) + offset
        if 0 <= index < len(frames):
            self.showFrame(frames[index])

    @Slot(int, int, bool, result=list)
    def pixelAt(self, x, y, inMask):
        """Return the red, green and blue values of a pixel, in the image or in the mask."""
        if inMask:
            return [float(self.imageProvider.mask[y, x])] * 3
        return self.imageProvider.image[y, x].tolist()

    @Slot()
    def save(self):
        """Send the shapes to Meshroom."""
        self._setSaveStatus("Saving...")
        try:
            self._session.save()
        except OSError as error:
            self._setSaveStatus(f"Not saved: {error.strerror}")

    def _setSaveStatus(self, status):
        self._saveStatus = status
        self.saveStatusChanged.emit()

    def _setBlockReason(self, reason):
        self._blockReason = reason
        self.blockReasonChanged.emit()

    nodeLabel = Property(str, lambda self: self._session.nodeLabel, constant=True)
    frames = Property(list, lambda self: list(self._views), constant=True)
    imageSize = Property(QSize, lambda self: self._imageSize, constant=True)
    frame = Property(int, lambda self: self._frame, notify=frameChanged)
    message = Property(str, lambda self: self._message, notify=frameChanged)
    hasImage = Property(bool, lambda self: self.imageProvider.image is not None,
                        notify=frameChanged)
    hasMask = Property(bool, lambda self: self.imageProvider.mask is not None,
                       notify=frameChanged)
    saveStatus = Property(str, lambda self: self._saveStatus, notify=saveStatusChanged)
    blockReason = Property(str, lambda self: self._blockReason, notify=blockReasonChanged)
