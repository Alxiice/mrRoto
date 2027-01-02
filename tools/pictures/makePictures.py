"""Make the screenshots and the GIFs of the documentation, in docs/images.

    python tools/pictures/makePictures.py png
    python tools/pictures/makePictures.py gif

The argument is the start of the names of the functions to run: gifHome only makes this one.
It needs FFmpeg, and the MESHROOM_INSTALL_DIR environment variable, like the tests.
"""
import os
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
IMAGES = ROOT / "docs" / "images"
MESHROOM = Path(os.environ["MESHROOM_INSTALL_DIR"])

os.environ["QT_QPA_PLATFORM"] = "offscreen"  # No window on the screen.
os.environ["QT_QUICK_BACKEND"] = "software"
if sys.platform == "win32":  # Without a screen, Qt does not find the fonts of Windows.
    os.environ["QT_QPA_FONTDIR"] = str(Path(os.environ["WINDIR"], "Fonts"))
if sys.argv[1].startswith("png"):  # The screenshots stay sharp on a high resolution screen.
    os.environ["QT_SCALE_FACTOR"] = "2"
os.environ["ALICEVISION_ROOT"] = str(MESHROOM / "aliceVision")
sys.path[:0] = [str(ROOT), str(MESHROOM / "aliceVision" / "lib" / "python")]
sys.path.append(str(MESHROOM / "lib"))

import pyalicevision  # noqa: E402, F401  OpenImageIO only finds its DLLs after this import.
from PySide6.QtCore import QPointF, QRect, QRectF, QSettings, Qt  # noqa: E402
from PySide6.QtGui import QFont, QGuiApplication  # noqa: E402

from recorder import Recorder  # noqa: E402
from rotoLib.sequence import View  # noqa: E402
from scene import (EXAMPLE, FRAMES, FRAMES_WITHOUT_SAIL, SIZE, getBalloonCenter,  # noqa: E402
                   getBoatTransform, getLighthouseTransform)

FIRST, LAST = FRAMES_WITHOUT_SAIL[0], FRAMES_WITHOUT_SAIL[-1]

# Points around the sail, from the middle of the waterline of the boat. The third one is a curve.
SAIL = ((2, -102), (2, -556), (172, -346), (250, -114))
SAIL_CURVE = (226, -254)  # Where the mouse goes to make the curve.
LIGHTHOUSE = QRectF(-76, -546, 152, 562)  # A box around it, from the middle of its base.


class Studio:
    """Opens the editor on the sequence, in the state that a picture needs."""

    def __init__(self, folder: Path) -> None:
        shutil.copytree(EXAMPLE, folder, dirs_exist_ok=True)  # The editor writes next to them.
        self.views: list[View] = [
            View(frame, frame, folder / "images" / f"sailboat.{frame}.png",
                 SIZE.width(), SIZE.height()) for frame in FRAMES]
        self.masksFolder: Path = folder / "masks"

    def open(self, frame: int, height: int = 700, masks: bool = True) -> Recorder:
        """Open the editor at a frame, with the incoming masks or without them."""
        editor = Recorder(self.views, self.masksFolder if masks else None, 1280, height)
        editor.backend.showFrame(frame)
        return editor


def findOnBoat(point: tuple[float, float], frame: int) -> tuple[float, float]:
    """Return where a point of the boat is at a frame, in pixels of the image."""
    return getBoatTransform(frame).map(*point)


def drawSail(editor: Recorder) -> None:
    """Draw the missing sail with the bezier tool, at the first bad frame."""
    bottom, top, edge, corner = [editor.locate(findOnBoat(point, FIRST)) for point in SAIL]
    editor.type(Qt.Key_B, "B")
    editor.click(bottom)
    editor.click(top)
    editor.drag(edge, editor.locate(findOnBoat(SAIL_CURVE, FIRST)), 0.5)
    editor.click(corner)
    editor.click(bottom)


def followSail(editor: Recorder) -> None:
    """Move the points to where the sail is at the last bad frame."""
    for point, target in zip(editor.backend.points, SAIL):
        editor.drag(editor.locate((point[0], point[1])), editor.locate(findOnBoat(target, LAST)))


def addSail(editor: Recorder) -> None:
    """Add the sail, with its range and its keys."""
    shapes = editor.backend.shapes
    editor.backend.showFrame(FIRST)
    drawSail(editor)
    shapes.rename("Sail")
    shapes.setFirstFrame(FIRST)
    shapes.setLastFrame(LAST)
    editor.backend.showFrame(LAST)
    followSail(editor)


def findLighthouse(frame: int) -> QRectF:
    """Return the box around the lighthouse at a frame, in pixels of the image."""
    return getLighthouseTransform(frame).mapRect(LIGHTHOUSE)


def addLighthouse(editor: Recorder) -> None:
    """Add the rectangle that removes the lighthouse, with its two keys."""
    editor.backend.showFrame(FRAMES[0])
    addBox(editor, "Lighthouse", "Rectangle", "subtract", *findLighthouse(FRAMES[0]).getRect())
    offset = findLighthouse(FRAMES[-1]).center() - findLighthouse(FRAMES[0]).center()
    editor.backend.shapes.move([], offset, FRAMES[-1], False)


def addBox(editor: Recorder, name: str, tool: str, operation: str, *box: float) -> None:
    """Add a rectangle or an ellipse at the current frame, and select it."""
    shapes = editor.backend.shapes
    shapes.addShape(tool, QRectF(*box), editor.backend.frame)
    shapes.rename(name)
    if operation == "subtract":
        shapes.setOperation(operation)


def addBalloon(editor: Recorder, *frames: int, interpolation: str = "linear") -> None:
    """Add an ellipse that follows the balloon, with a key at each of these frames."""
    shapes = editor.backend.shapes
    editor.backend.showFrame(frames[0])
    center = getBalloonCenter(frames[0])
    addBox(editor, "Balloon", "Ellipse", "add", center.x() - 84, center.y() - 92, 168, 184)
    for frame in frames[1:]:
        offset = getBalloonCenter(frame) - QPointF(*shapes.getAveragePositionAt(frame))
        shapes.move([], offset, frame, False)
    for frame in frames:
        shapes.setInterpolation(frame, interpolation)


def zoomAt(editor: Recorder, center: tuple[float, float], zoom: float) -> None:
    """Show a part of the image larger."""
    content = editor.find("content")
    view = content.parentItem()
    view.zoomCenter(zoom)
    middle = QPointF(view.width() / 2, view.height() / 2)
    content.setPosition(middle - QPointF(*center) * content.scale())


def findFrame(editor: Recorder, frame: int, y: float = 12) -> QPointF:
    """Return the position of a frame, in the numbers above the timeline or lower."""
    timeline = editor.find("timeline")
    return timeline.mapToScene(QPointF(timeline.toX(frame), y))


def findKey(editor: Recorder, frame: int, value: float) -> QPointF:
    """Return the position of a value in the curves."""
    graph = editor.find("curveGraph")
    return graph.mapToScene(QPointF(
        graph.toX(frame), graph.property("rulerHeight") + graph.toY(value)))


def getImageRegion(editor: Recorder) -> QRect:
    """Return the part of the window with the tools and the image."""
    return editor.getRegion("toolPanel") | editor.getRegion("imageView")


# The GIFs

def gifHome(studio: Studio) -> None:
    """Fix the sail and the lighthouse, then play."""
    editor = studio.open(FIRST)
    editor.startGif(IMAGES / "home.gif")
    editor.wait(1)
    drawSail(editor)
    editor.backend.shapes.rename("Sail")
    editor.type(Qt.Key_I, "I")
    editor.drag(findFrame(editor, FIRST), findFrame(editor, LAST), 1)
    editor.type(Qt.Key_O, "O")
    followSail(editor)
    editor.drag(findFrame(editor, LAST), findFrame(editor, FRAMES[0]), 1)
    removeLighthouse(editor)
    editor.type(Qt.Key_Space, "Space")
    editor.wait(3)
    editor.stopGif()


def removeLighthouse(editor: Recorder) -> None:
    """Remove the lighthouse with a rectangle, from the first frame to the last one."""
    first, last = FRAMES[0], FRAMES[-1]
    box = findLighthouse(first)
    editor.type(Qt.Key_R, "R")
    editor.drag(editor.locate(box.topLeft().toTuple()), editor.locate(box.bottomRight().toTuple()))
    editor.click(editor.locate("settingsButton"))
    editor.wait(0.3)  # They open.
    editor.click(editor.locate("subtractButton"))
    editor.backend.shapes.rename("Lighthouse")
    editor.drag(findFrame(editor, first), findFrame(editor, last), 1.2)
    editor.drag(editor.locate(box.center().toTuple()),
                editor.locate(findLighthouse(last).center().toTuple()))


def gifSail(studio: Studio) -> None:
    """Draw the missing sail."""
    editor = studio.open(FIRST)
    editor.startGif(IMAGES / "sail.gif", getImageRegion(editor))
    editor.wait(1)
    drawSail(editor)
    editor.stopGif()


def gifSailMotion(studio: Studio) -> None:
    """Limit the sail to the bad frames, then make it follow the image."""
    editor = studio.open(FIRST)
    drawSail(editor)
    editor.backend.shapes.rename("Sail")
    editor.startGif(IMAGES / "sailMotion.gif")
    editor.wait(1)
    editor.type(Qt.Key_I, "I")
    editor.drag(findFrame(editor, FIRST), findFrame(editor, LAST), 1)
    editor.type(Qt.Key_O, "O")
    followSail(editor)
    editor.drag(findFrame(editor, LAST), findFrame(editor, FIRST), 1.5)
    editor.stopGif()


def gifLighthouse(studio: Studio) -> None:
    """Remove the lighthouse."""
    editor = studio.open(FIRST)
    addSail(editor)
    editor.backend.showFrame(FRAMES[0])
    editor.startGif(IMAGES / "lighthouse.gif")
    editor.wait(0.6)
    removeLighthouse(editor)
    editor.stopGif()


def gifModes(studio: Studio) -> None:
    """Go through the display modes."""
    editor = studio.open(1015)
    addSail(editor)
    addLighthouse(editor)
    editor.backend.shapes.select(-1)
    editor.backend.showFrame(1015)
    editor.startGif(IMAGES / "modes.gif", editor.getRegion("toolPanel", "imageView", "zoomButton"))
    for key in "123412":
        editor.type(getattr(Qt, f"Key_{key}"), key)
        editor.wait(0.6)
    editor.type(Qt.Key_1, "1")
    editor.stopGif()


def gifBoxes(studio: Studio) -> None:
    """Draw a rectangle and an ellipse."""
    editor = studio.open(1001, masks=False)
    editor.startGif(IMAGES / "boxes.gif", getImageRegion(editor))
    editor.wait(0.5)
    editor.type(Qt.Key_R, "R")
    lighthouse, balloon = findLighthouse(1001), getBalloonCenter(1001)
    editor.drag(editor.locate(lighthouse.topLeft().toTuple()),
                editor.locate(lighthouse.bottomRight().toTuple()))
    editor.wait(0.5)
    editor.type(Qt.Key_E, "E")
    editor.drag(editor.locate((balloon.x() - 84, balloon.y() - 92)),
                editor.locate((balloon.x() + 84, balloon.y() + 92)))
    editor.stopGif()


def gifBezier(studio: Studio) -> None:
    """Draw a balloon with curves."""
    editor = studio.open(1015, masks=False)
    center = getBalloonCenter(1015)
    zoomAt(editor, (center.x(), center.y() + 20), 2.6)
    editor.startGif(IMAGES / "bezier.gif", getImageRegion(editor))
    editor.wait(0.5)
    editor.type(Qt.Key_B, "B")
    points = [(0, -86, 44, 0), (78, 0, 0, 46), (18, 84, 0, 0), (18, 120, 0, 0), (-18, 120, 0, 0),
              (-18, 84, 0, 0), (-78, 0, 0, -46)]
    for x, y, tangentX, tangentY in points:
        point = editor.locate((center.x() + x, center.y() + y))
        if tangentX or tangentY:
            editor.drag(point, editor.locate((center.x() + x + tangentX,
                                              center.y() + y + tangentY)), 0.5)
        else:
            editor.click(point)
    first = editor.locate((center.x(), center.y() - 86))
    editor.moveTo(first)
    editor.wait(0.8)  # The ring is visible.
    editor.click(first)
    editor.stopGif()


def gifBspline(studio: Studio) -> None:
    """Draw a balloon with a B-spline."""
    editor = studio.open(1015, masks=False)
    center = getBalloonCenter(1015)
    zoomAt(editor, (center.x(), center.y() + 20), 2.6)
    editor.startGif(IMAGES / "bspline.gif", getImageRegion(editor))
    editor.wait(0.5)
    editor.type(Qt.Key_P, "P")
    points = [(0, -95), (61, -67), (87, 0), (61, 67), (0, 95), (-61, 67), (-87, 0), (-61, -67)]
    for x, y in [*points, points[0]]:
        editor.click(editor.locate((center.x() + x, center.y() + y)))
    editor.wait(0.8)
    editor.stopGif()


def gifPoints(studio: Studio) -> None:
    """Change an ellipse so that it also covers the basket of the balloon."""
    editor = studio.open(1015, masks=False)
    center = getBalloonCenter(1015)
    addBalloon(editor, 1015)
    zoomAt(editor, (center.x(), center.y() + 20), 2.6)
    editor.startGif(IMAGES / "points.gif", getImageRegion(editor))
    editor.wait(0.5)
    right, left = [findOnOutline(editor, center.x() + side) for side in (24, -24)]
    editor.doubleClick(editor.locate(right))
    editor.doubleClick(editor.locate(left))
    editor.click(editor.locate((center.x(), center.y() + 92)))
    editor.type(Qt.Key_Delete, "Del")
    editor.click(editor.locate(right))
    editor.click(editor.locate(left), Qt.ShiftModifier)
    lower = (left[0], left[1] + 36)
    editor.drag(editor.locate(left), editor.locate(lower))
    editor.rightClick(editor.locate(lower))
    editor.wait(0.8)
    entry = editor.findText("Remove control points")
    editor.click(entry.mapToScene(QPointF(60, entry.height() / 2)))
    editor.stopGif()


def findOnOutline(editor: Recorder, x: float) -> tuple[float, float]:
    """Return the lowest point of the selected shape at this distance from the left."""
    shapes = editor.backend.shapes
    y = max(point[1] for point in editor.backend.points) + 2
    while not shapes.findEdge(QPointF(x, y), 1, editor.backend.frame):
        y -= 0.5
    return x, y


def gifOrder(studio: Studio) -> None:
    """Change the order of two shapes."""
    editor = studio.open(1001, masks=False)
    addBox(editor, "Lighthouse", "Rectangle", "add", *findLighthouse(1001).getRect())
    lantern = getLighthouseTransform(1001).mapRect(QRectF(-60, -495, 120, 100))
    addBox(editor, "Lantern", "Ellipse", "subtract", *lantern.getRect())
    editor.startGif(IMAGES / "order.gif", editor.getRegion("imageView", "shapePanel"))
    editor.wait(1)
    rows = editor.find("shapeList")
    top = rows.mapToScene(QPointF(130, 16))
    for start, end in ((0, 40), (34, -6)):
        editor.drag(top + QPointF(0, start), top + QPointF(0, end), 1)
        editor.wait(1)
    editor.stopGif()


def gifAnimate(studio: Studio) -> None:
    """Follow the balloon with three keys."""
    editor = studio.open(1001, masks=False)
    addBalloon(editor, 1001)
    editor.startGif(IMAGES / "animate.gif")
    editor.wait(0.8)
    frame = 1001
    for nextFrame in (1030, 1015):
        editor.drag(findFrame(editor, frame), findFrame(editor, nextFrame), 1.2)
        position = editor.backend.averagePosition
        editor.drag(editor.locate((position[0], position[1])),
                    editor.locate(getBalloonCenter(nextFrame).toTuple()))
        frame = nextFrame
    editor.type(Qt.Key_Space, "Space")
    editor.wait(3)
    editor.stopGif()


def gifMoveKey(studio: Studio) -> None:
    """Move a key in the timeline."""
    editor = studio.open(1001, masks=False)
    addBalloon(editor, 1001, 1015, 1030)
    editor.backend.showFrame(1012)
    editor.startGif(IMAGES / "moveKey.gif")
    editor.wait(0.8)
    for start, end in ((1015, 1022), (1022, 1015)):
        editor.drag(findFrame(editor, start, 34), findFrame(editor, end, 34), 1.5)
        editor.wait(0.6)
    editor.stopGif()


def openCurves(studio: Studio, interpolation: str) -> Recorder:
    """Open the curves of the balloon."""
    editor = studio.open(1001, 900, masks=False)
    addBalloon(editor, 1001, 1015, 1030, interpolation=interpolation)
    editor.type(Qt.Key_C)
    editor.wait(0.3)
    return editor


def gifCurves(studio: Studio) -> None:
    """Change the value of a key in the curves."""
    editor = openCurves(studio, "smooth")
    editor.backend.showFrame(1015)
    editor.startGif(IMAGES / "curves.gif")
    editor.wait(0.8)
    editor.click(editor.locate("curveName1"))
    height = editor.backend.averagePosition[1]
    for change in (70, -70):
        editor.drag(findKey(editor, 1015, height), findKey(editor, 1015, height + change), 1.2)
        editor.wait(0.5)
        height += change
    editor.stopGif()


def gifHandles(studio: Studio) -> None:
    """Ease a key with its handles."""
    editor = openCurves(studio, "bezier")
    editor.backend.showFrame(1008)
    editor.click(editor.locate("curveName1"))
    graph = editor.find("curveGraph")
    editor.startGif(IMAGES / "handles.gif")
    editor.wait(0.5)
    editor.click(findKey(editor, 1015, getBalloonCenter(1015).y()))
    for x, y in ((0, 70), (-3, -70)):
        handle = graph.property("handles").toVariant()[0]["end"]
        editor.drag(findKey(editor, handle[0], handle[1]),
                    findKey(editor, handle[0] + x, handle[1] + y), 1.2)
        editor.wait(0.5)
    editor.stopGif()


def gifHistory(studio: Studio) -> None:
    """Go back to older changes."""
    editor = studio.open(1001)
    addSail(editor)
    addLighthouse(editor)
    editor.backend.showFrame(1015)
    editor.startGif(IMAGES / "history.gif")
    editor.wait(0.5)
    editor.click(editor.locate("historyButton"))
    editor.wait(0.5)
    rows = editor.find("historyList")
    last = rows.property("count") - 1
    for index in (last - 2, 1, last):
        editor.click(rows.mapToScene(QPointF(90, index * 26 + 13 - rows.property("contentY"))))
        editor.wait(0.8)
    editor.stopGif()


# The screenshots

def openFinished(studio: Studio) -> Recorder:
    """Open the editor with the masks corrected, at a frame between the two keys of the sail."""
    editor = studio.open(FIRST, 760)
    addSail(editor)
    addLighthouse(editor)
    editor.backend.showFrame(1015)
    editor.backend.shapes.select(0)
    return editor


def pngEditor(studio: Studio) -> None:
    """The window, and its parts."""
    editor = openFinished(studio)
    # Without a click, the mouse stays on the image: the top bar shows its pixel.
    editor.find("shapePanel").setProperty("settingsOpen", True)
    editor.takeScreenshot(IMAGES / "editor.png")
    editor.takeScreenshot(IMAGES / "shapePanel.png", editor.getRegion("shapePanel"))
    bar = editor.getRegion("timeline", "keyButton", margin=10)
    bar.setLeft(0)
    bar.setRight(editor.window.width() - 1)
    editor.takeScreenshot(IMAGES / "timeline.png", bar)
    editor.takeScreenshot(IMAGES / "topBar.png", QRect(0, 0, editor.window.width(), 46))


def pngMasks(studio: Studio) -> None:
    """The mask, before and after the shapes."""
    editor = openFinished(studio)
    for key, name in ((Qt.Key_3, "maskBefore"), (Qt.Key_2, "maskAfter")):
        editor.type(Qt.Key_H)
        editor.type(key)
        editor.takeScreenshot(IMAGES / f"{name}.png", editor.getRegion("content"))
        editor.type(Qt.Key_H)


def pngInterpolations(studio: Studio) -> None:
    """The same keys, with each interpolation."""
    for interpolation in ("constant", "linear", "smooth", "bezier"):
        editor = openCurves(studio, interpolation)
        editor.click(editor.locate("curveName1"))
        editor.backend.showFrame(1001)
        height = getBalloonCenter(1015).y()
        editor.click(findKey(editor, 1015, height))
        if interpolation == "bezier":  # Flat handles, which are not those of a new key.
            handle = editor.find("curveGraph").property("handles").toVariant()[0]["end"]
            editor.drag(findKey(editor, *handle), findKey(editor, handle[0], height))
        editor.takeScreenshot(IMAGES / f"{interpolation}.png", editor.getRegion("curveGraph"))


def pngBlocked(studio: Studio) -> None:
    """The editor, when its node has changed."""
    editor = openFinished(studio)
    editor.session.receive("blocked: The inputs of the node have changed.")
    editor.wait(0.5)
    editor.takeScreenshot(IMAGES / "blocked.png")


def pngReload(studio: Studio) -> None:
    """The editor, before the incoming masks are computed."""
    editor = Recorder(studio.views, studio.masksFolder / "notComputed", 1280, 700)
    editor.takeScreenshot(IMAGES / "reload.png")


def main() -> None:
    app = QGuiApplication(sys.argv[:1])
    app.setFont(QFont("Segoe UI", 9))
    app.setOrganizationName("mrRoto")
    app.setApplicationName("mrRoto")
    IMAGES.mkdir(exist_ok=True)
    with TemporaryDirectory() as folder:
        # The pictures do not read or change the settings of the user.
        QSettings.setDefaultFormat(QSettings.IniFormat)
        QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, folder)
        studio = Studio(Path(folder))
        for name, function in list(globals().items()):
            if name.startswith(sys.argv[1]) and name.startswith(("png", "gif")):
                print(name, flush=True)
                function(studio)


if __name__ == "__main__":
    main()
