"""Tests of the editor window, used with the mouse and the keyboard."""
import json
from dataclasses import replace
from pathlib import Path
from threading import Event
from time import sleep, time
from typing import Any

import numpy as np
import pytest
from PySide6.QtCore import (QEvent, QObject, QPoint, QPointF, QRectF, QSettings, Qt,
                            qInstallMessageHandler)
from PySide6.QtGui import QColor, QGuiApplication, QMouseEvent, QWindow
from PySide6.QtTest import QTest

from rotoLib.editor import backend, frameCache
from rotoLib.editor.backend import Backend
from rotoLib.editor.display import imageToScreen
from rotoLib.editor.savedCopies import SavedCopies
from rotoLib.editor.session import Session
from rotoLib.editor.window import openWindow
from rotoLib.sequence import View, readMask, writeMask
from rotoLib.shapes import RotoData, fromJson
from test_frameCache import waitFor
from test_rasterizer import makeBox

FRAMES = (1001, 1002, 1003, 1008, 1011)


class Editor:
    """An open editor, with shortcuts to what the tests look at."""

    def __init__(self, session, views, savedCopies=None):
        self.session = session
        self.views = views
        self.backend = Backend(session, views, savedCopies=savedCopies)
        self.engine = openWindow(self.backend)
        self.window: Any = self.engine.rootObjects()[0]
        self.window.setWidth(1600)  # Its first width depends on the fonts of the system.
        self.window.requestActivate()  # Keys need the active window.
        assert QTest.qWaitForWindowActive(self.window)
        self.content = self.find("content")

    def waitForImages(self):
        """Wait until the threads have read the images that they can."""
        waitFor(lambda: not self.backend._cache._jobs)

    def find(self, name):
        """Return the QML item that has this object name."""
        return self.window.findChild(QObject, name)

    def press(self, key, modifier=Qt.NoModifier):
        QTest.keyClick(self.window, key, modifier)

    def setShapes(self, *shapes):
        """Replace the shapes, in one undo step."""
        self.backend.shapes._change(RotoData(shapes=list(shapes)), "Test")

    def savedText(self):
        """Return the shapes of the session file, which Meshroom reads."""
        return json.loads(self.session.path.read_text("utf-8"))["shapes"]

    def click(self, item, x, y):
        QTest.mouseClick(self.window, Qt.LeftButton, pos=self.toWindow(item, x, y))

    def drag(self, *points, modifier=Qt.NoModifier):
        """Drag the left button through points of the image, then return without releasing it."""
        first, *others = [self.toWindow(self.content, x, y) for x, y in points]
        QTest.mousePress(self.window, Qt.LeftButton, modifier, first)
        for position in others:
            QTest.mouseMove(self.window, position)

    def release(self, x, y):
        QTest.mouseRelease(self.window, Qt.LeftButton, pos=self.toWindow(self.content, x, y))

    def enter(self, name, text):
        """Type a text in a box, then press Enter."""
        box = self.find(name)
        self.click(box, 10, 10)
        QTest.qWait(1)
        for character in text:
            self.press(character)
        self.press(Qt.Key_Return)

    def toggleSettings(self):
        """Open or close the settings of the shapes, and wait for the end of the transition."""
        self.window.grabWindow()  # Places the button.
        self.click(self.find("settingsButton"), 10, 10)
        settings = self.find("settings")
        grid, = settings.childItems()
        isOpen = self.find("shapePanel").property("settingsOpen")
        # It lasts 150 ms, but much longer on a slow computer.
        waitFor(lambda: settings.property("shownHeight")
                == (grid.implicitHeight() + 8 if isOpen else 0))
        self.window.grabWindow()  # Places the settings.

    def toWindow(self, item, x, y):
        """Return the position in the window of a point of an item."""
        return item.mapToScene(QPointF(x, y)).toPoint()

    def colors(self):
        """Return the colors on the screen in the middle of the left and right halves."""
        screen = self.window.grabWindow()
        return [screen.pixelColor(self.toWindow(self.content, x, 24)).getRgb()[:3]
                for x in (16, 48)]


@pytest.fixture
def editor(app, tmp_path):
    """An editor with gray images of 64 x 48. The left half of their masks is white."""
    oiio = pytest.importorskip("OpenImageIO")
    masksFolder = tmp_path / "masks"
    masksFolder.mkdir()
    mask = np.zeros((48, 64), np.float32)
    mask[:, :32] = 1
    views = []
    for frame in FRAMES:
        path = tmp_path / f"image.{frame}.png"
        gray = np.full((48, 64, 3), frame - 900, np.uint8)
        assert oiio.ImageBuf(gray).write(str(path), "uint8")
        writeMask(masksFolder / f"image.{frame}.exr", mask)
        views.append(View(viewId=frame, frame=frame, path=path, width=64, height=48))
    path = tmp_path / "session.json"
    path.write_text(json.dumps({"nodeName": "Roto_1", "nodeLabel": "Roto", "shapes": "",
                                "scene": "", "sfmData": "", "masksFolder": str(masksFolder)}))
    # The tests do not read or change the settings of the user.
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path))
    warnings = []
    qInstallMessageHandler(lambda kind, context, message: warnings.append(message))
    editor = Editor(Session(path), views)
    yield editor
    editor.waitForImages()  # Its threads must not work during the next test.
    qInstallMessageHandler(None)
    # Errors in QML are only warnings, with the name of the file.
    assert [warning for warning in warnings if ".qml" in warning] == []


def testModesShowTheMaskAndTheImage(editor):
    gray = (101, 101, 101)
    inside, outside = editor.colors()
    assert outside == gray
    assert inside[0] > 150 and inside[1] < 101
    editor.press(Qt.Key_2)
    assert editor.colors() == [(255, 255, 255), (0, 0, 0)]
    editor.press(Qt.Key_4)
    assert editor.colors() == [gray, gray]


def testMasksKeepTheirGrays(editor):
    mask = np.zeros((48, 64), np.float32)
    mask[:, :32] = 0.2
    for frame in FRAMES:
        writeMask(Path(editor.session.masksFolder, f"image.{frame}.exr"), mask)
    editor.backend.reloadMasks()
    editor.press(Qt.Key_2)
    gray, black = (51, 51, 51), (0, 0, 0)
    assert editor.colors() == [gray, black]
    editor.waitForImages()
    for small in editor.backend._cache._masks.values():  # Those of the playback.
        assert small[12, [8, 24]].tolist() == [51, 0]
    editor.setShapes(makeBox(0, 0, 10, 10))
    editor.backend.previewMask(editor.backend.points, 0)
    assert editor.colors() == [gray, black]


@pytest.mark.parametrize("name, gray", [("Gain", 140), ("Gamma", 162)])
def testGainAndGammaChangeTheImage(editor, name, gray):
    editor.press(Qt.Key_4)
    editor.enter(f"{name}Box", "2")
    assert editor.colors()[0] == (gray, gray, gray)
    slider = editor.find(f"{name}Slider")
    assert slider.property("value") == pytest.approx(2 ** 0.25)
    editor.click(slider, slider.width() / 2, slider.height() / 2)
    # The center can be between two pixels, so the value is 1 or the next step of the slider.
    assert editor.colors()[0][0] == pytest.approx(101, abs=10)
    assert float(editor.find(f"{name}Box").property("text")) == pytest.approx(1, abs=0.1)


@pytest.mark.parametrize("name, typed, value", [
    ("Gain", "1,5", 1.5), ("Gain", ".5", 0.5), ("Gain", "2.", 2), ("Gain", "0.256", 0.26),
    ("Gain", "-3", 0), ("Gain", "9999", 1000), ("Gamma", "0", 0.01)])
def testGainAndGammaBoxes(editor, name, typed, value):
    box = editor.find(f"{name}Box")
    editor.enter(f"{name}Box", typed)
    assert float(box.property("text")) == box.property("value") == value
    editor.colors()  # The image is drawn without errors.
    editor.click(editor.find(f"{name}Button"), 10, 10)
    assert box.property("text") == "1.00"
    assert editor.find(f"{name}Slider").property("value") == 1


def leaveAndComeBack(editor):
    """Use another window for a moment, like the one of Meshroom."""
    other = QWindow()
    other.show()
    other.requestActivate()
    assert QTest.qWaitForWindowActive(other)
    editor.window.requestActivate()
    assert QTest.qWaitForWindowActive(editor.window)


def testTypedTextStaysWhenAnotherWindowIsUsed(editor):
    box = editor.find("GainBox")
    editor.click(box, 10, 10)
    QTest.qWait(1)
    editor.press("2")
    leaveAndComeBack(editor)
    assert (box.property("text"), box.property("activeFocus")) == ("2", True)
    editor.press("5")  # After the 2, which is not selected.
    editor.press(Qt.Key_Return)
    assert box.property("value") == 25
    editor.click(box, 10, 10)
    QTest.qWait(1)
    editor.press("3")
    leaveAndComeBack(editor)
    editor.press(Qt.Key_Escape)  # Still forgets the text.
    assert box.property("text") == "25.00"


def useMenuThenClickTheImage(editor, box):
    """Open the menu of a text box, then click the image, which closes the menu."""
    QTest.mouseClick(editor.window, Qt.RightButton, pos=editor.toWindow(box, 10, 10))
    QTest.qWait(200)
    assert not box.property("activeFocus")
    editor.click(editor.content, 30, 25)
    editor.window.requestActivate()  # The system does it when the menu closes.
    QTest.qWait(200)


def testClickingTheImageFromTheMenuForgetsTheText(editor):
    box = editor.find("GainBox")
    editor.click(box, 10, 10)
    QTest.qWait(1)
    editor.press("2")
    useMenuThenClickTheImage(editor, box)
    assert (box.property("text"), box.property("value")) == ("1.00", 1)


def readPixel(editor):
    """Return the position and the color that the top bar shows."""
    return [editor.find(name).property("text")
            for name in ("xValue", "yValue", "redValue", "greenValue", "blueValue")]


def testPixelUnderTheCursor(editor):
    image = editor.backend.imageProvider.image.copy()
    image[20, 10] = (0.25, 0.5, 20)
    editor.backend.imageProvider.image = image
    editor.enter("GainBox", "2")
    assert readPixel(editor) == ["--"] * 5
    QTest.mouseMove(editor.window, editor.toWindow(editor.content, 10.5, 20.5))
    assert readPixel(editor) == ["10", "20", "0.250", "0.500", "20.0"]
    swatch = editor.find("swatch").property("color")
    assert swatch.getRgb() == (137, 188, 255, 255)
    # The cursor does not move, but another pixel is under it.
    editor.press(Qt.Key_Right)
    editor.waitForImages()
    assert readPixel(editor) == ["10", "20"] + ["0.133"] * 3
    editor.press(Qt.Key_2)
    assert readPixel(editor)[2:] == ["1.000"] * 3
    editor.press(Qt.Key_Plus)
    assert readPixel(editor)[:2] == ["14", "21"]


def testSmallCopyIsShownBeforeTheFullImage(editor, monkeypatch):
    editor.waitForImages()
    canRead, readImage = Event(), frameCache.readImage
    monkeypatch.setattr(frameCache, "readImage",
                        lambda view: readImage(view) if canRead.wait(5) else None)
    # Not the place of another test: the mouse must move.
    QTest.mouseMove(editor.window, editor.toWindow(editor.content, 12.5, 20.5))
    editor.press(Qt.Key_4)
    label = editor.find("quality")
    assert label.property("text") == "Full size"
    editor.press(Qt.Key_Right)
    assert label.property("text") == "Half size"
    assert editor.colors() == [(102, 102, 102)] * 2
    assert readPixel(editor) == ["12", "20"] + ["--"] * 3  # Only the full image has the values.
    canRead.set()
    editor.waitForImages()
    assert label.property("text") == "Full size"
    assert editor.colors() == [(102, 102, 102)] * 2
    assert readPixel(editor)[2:] == ["0.133"] * 3
    editor.press(Qt.Key_2)
    assert not label.property("visible")


def testImageThatDisappearsKeepsItsSmallCopy(editor):
    editor.waitForImages()
    editor.views[1].path.unlink()
    editor.backend.showFrame(1002)
    editor.waitForImages()
    assert "image.1002.png" in editor.find("message").property("text")
    assert editor.find("quality").property("text") == "Half size"
    assert editor.colors()[1] == (102, 102, 102)


def testSwatchHasTheColorOfTheImage(editor):
    image = np.full((48, 64, 3), (0.0005, 0.002, 0.005), np.float32)  # Dark on the left.
    image[:, 32:] = (0.02, 0.2, 0.9)
    editor.backend.imageProvider.image = image
    for x in (16, 48):
        QTest.mouseMove(editor.window, editor.toWindow(editor.content, x + 0.5, 24.5))
        shown = imageToScreen(image).pixelColor(x, 24)
        assert editor.find("swatch").property("color").getRgb() == shown.getRgb()


def testPixelInfoOutsideTheImage(editor):
    corner = editor.toWindow(editor.content, 64, 48)
    for offset in range(-2, 2):
        QTest.mouseMove(editor.window, corner + QPoint(offset, offset))
        assert readPixel(editor)[:2] in (["63", "47"], ["--", "--"])
    assert readPixel(editor) == ["--"] * 5


def testImageFitsUntilTheUserZooms(editor):
    view = editor.content.parentItem()
    assert editor.content.scale() == min(view.width() / 64, view.height() / 48)
    before = editor.content.scale()
    editor.window.resize(900, 500)
    QTest.qWait(1)
    assert editor.content.scale() == min(view.width() / 64, view.height() / 48) < before
    editor.press(Qt.Key_Plus)
    zoomed = editor.content.scale()
    editor.window.resize(1000, 700)
    QTest.qWait(1)
    assert editor.content.scale() == zoomed
    editor.press(Qt.Key_F)
    assert editor.content.scale() == min(view.width() / 64, view.height() / 48)


def testPanelStaysOnTheRightOfTheImage(editor):
    view, panel = editor.content.parentItem(), editor.find("shapePanel")
    for width in (1280, editor.window.minimumWidth()):
        editor.window.resize(width, 500)
        QTest.qWait(1)
        assert (panel.x(), panel.width()) == (view.x() + view.width(), 270)
        assert panel.x() + panel.width() == width


def testBarFitsInTheSmallestWindow(editor):
    editor.window.resize(editor.window.minimumWidth(), 500)
    QTest.qWait(1)
    button = editor.find("saveButton")
    right = editor.toWindow(button, button.width(), 0).x()
    assert right == pytest.approx(editor.window.width() - 10, abs=1)


def testZoomButtonShowsTheZoomAndFits(editor):
    button, fitted = editor.find("zoomButton"), editor.content.scale()
    assert button.property("text") == "Fit"
    editor.press(Qt.Key_Minus)
    assert editor.content.scale() == pytest.approx(fitted / 1.25)
    assert button.property("text") == f"{fitted / 1.25:.0%}"
    QTest.mouseClick(editor.window, Qt.LeftButton, pos=editor.toWindow(button, 10, 10))
    assert button.property("text") == "Fit"
    assert editor.content.scale() == fitted


def testWheelKeepsThePointUnderTheMouse(editor):
    before, mouse = editor.content.scale(), editor.toWindow(editor.content, 10, 20)
    QTest.wheelEvent(editor.window, QPointF(mouse), QPoint(0, 120))
    assert editor.content.scale() == pytest.approx(before * 1.25)
    point = editor.content.mapFromScene(QPointF(mouse))
    assert (point.x(), point.y()) == pytest.approx((10, 20), abs=0.1)


def testMiddleButtonPans(editor):
    before, start = editor.content.position(), editor.toWindow(editor.content, 32.5, 24.5)
    QTest.mousePress(editor.window, Qt.MiddleButton, pos=start)
    for step in (10, 20, 30):
        QTest.mouseMove(editor.window, start + QPoint(step, -step))
        assert readPixel(editor)[:2] == ["32", "24"]
    QTest.mouseRelease(editor.window, Qt.MiddleButton, pos=start + QPoint(30, -30))
    assert editor.content.position() - before == QPointF(30, -30)
    assert readPixel(editor)[:2] == ["32", "24"]


def testArrowKeysGoThroughTheImages(editor):
    shown = []
    for key in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Right, Qt.Key_Right, Qt.Key_Left):
        editor.press(key)
        shown.append(editor.backend.frame)
    assert shown == [1001, 1002, 1003, 1008, 1003]
    assert editor.colors()[1] == (103, 103, 103)


def testTimelineChoosesTheClosestImage(editor):
    bar = editor.find("bar")
    frameWidth = bar.width() / 10
    chosen = []
    editor.backend.frameChanged.connect(lambda: chosen.append(editor.backend.frame))
    positions = [editor.toWindow(bar, frame * frameWidth, 10) for frame in (1.4, 4, 6, 7, 10)]
    QTest.mousePress(editor.window, Qt.LeftButton, pos=positions[0])
    for position in positions[1:]:
        QTest.mouseMove(editor.window, position)
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=positions[-1])
    QTest.mouseMove(editor.window, positions[0])
    assert chosen == [1002, 1003, 1008, 1011]
    assert editor.find("playhead").x() == pytest.approx(bar.width() - 1)


@pytest.mark.parametrize("delay", [0, 100])
def testPlaybackLoopsAtTheRealSpeed(editor, delay):
    """Also when showing a frame takes too long: the next ones are then skipped."""
    shown = []

    def onFrameChanged():
        shown.append((time(), FRAMES.index(editor.backend.frame)))
        sleep(delay / 1000)

    editor.press(Qt.Key_Space)
    start = time()
    editor.backend.frameChanged.connect(onFrameChanged)
    QTest.qWait(1000)
    editor.press(Qt.Key_Space)
    assert len(shown) > 5  # Enough images to check the speed.
    for moment, index in shown[:-1]:  # The last one is when the playback stops.
        # The screen can be one image late, or two if the computer is busy.
        late = ((moment - start) * 24 - index) % len(FRAMES)
        assert late < 3 or late > 4
    count = len(shown)
    QTest.qWait(150)
    assert len(shown) == count


def testPlaybackShowsTheSmallCopies(editor):
    editor.setShapes(makeBox(32, 0, 64, 48))
    editor.waitForImages()
    QTest.mouseMove(editor.window, editor.toWindow(editor.content, 14.5, 20.5))
    provider, label = editor.backend.imageProvider, editor.find("quality")
    editor.press(Qt.Key_Space)
    for key, colors in ((Qt.Key_2, [(255,) * 3] * 2), (Qt.Key_3, [(255,) * 3, (0,) * 3])):
        editor.press(key)
        assert editor.colors() == colors
        assert readPixel(editor) == ["14", "20"] + ["--"] * 3
    assert provider.image.shape == (24, 32, 3) and provider.mask.shape == (24, 32)
    editor.press(Qt.Key_4)
    assert label.property("text") == "Half size"
    editor.press(Qt.Key_Space)
    editor.waitForImages()
    assert provider.image.shape == (48, 64, 3) and provider.mask.shape == (48, 64)
    editor.press(Qt.Key_2)
    assert readPixel(editor)[2:] == ["1.000"] * 3
    editor.press(Qt.Key_4)
    assert label.property("text") == "Full size"


def testEditingStopsThePlayback(editor):
    _, shapes = openKeys(editor)
    editor.waitForImages()
    provider = editor.backend.imageProvider

    def isPlaying():
        return editor.backend._cache._isPlaying

    def play():
        editor.backend.showFrame(1001)
        editor.press(Qt.Key_Space)
        assert isPlaying()

    def checkEditing():
        """Check that the playback has stopped, and that it cannot start."""
        editor.press(Qt.Key_Space)
        assert not isPlaying() and provider.mask.shape == (48, 64)

    play()
    editor.drag((15, 15), (15, 20))
    checkEditing()
    editor.release(15, 20)
    play()
    last = pressTimeline(editor, 1006, 1005)
    checkEditing()
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=last)
    play()
    shapes.undo()
    assert not isPlaying()
    graph = openCurves(editor)
    play()
    _, last = pressGraph(editor, graph, (1011, 35), (1010, 36))
    checkEditing()
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=last)
    play()
    editor.press(Qt.Key_B)
    assert isPlaying()  # Choosing a tool changes nothing.
    drawPoints(editor, (5, 5))
    checkEditing()  # Also between two clicks.
    editor.press(Qt.Key_Escape)
    play()


def testUnreadableImageDoesNotStopThePlayback(editor):
    editor.waitForImages()
    editor.views[1].path.write_text("not an image")
    editor.backend.reloadMasks()
    editor.backend.setPlaying(True)
    editor.backend.showFrame(1002)
    assert "image.1002.png" in editor.find("message").property("text")
    editor.press(Qt.Key_2)
    assert editor.colors() == [(255,) * 3, (0,) * 3]
    editor.backend.showFrame(1003)
    assert not editor.find("message").property("visible")


def testChoosingThePlaybackSize(editor):
    button = editor.find("playbackButton")
    assert button.property("text") == "Half"
    editor.click(button, 10, 10)
    QTest.qWait(300)  # The menu opens with an animation.
    entries = editor.find("playbackMenu").property("contentItem")
    entry = entries.property("contentItem").childItems()[2]
    assert entry.property("text") == "Play at quarter size"
    editor.click(entry, 10, 10)
    assert button.property("text") == "Quarter"
    editor.waitForImages()
    editor.press(Qt.Key_Space)
    assert editor.backend.imageProvider.image.shape == (12, 16, 3)
    assert editor.find("quality").property("text") == "Quarter size"
    editor.press(Qt.Key_Space)


def testChoosingAFrameStopsThePlayback(editor):
    editor.press(Qt.Key_Space)
    editor.press(Qt.Key_Right)
    QTest.qWait(150)
    assert editor.backend.frame == 1002
    editor.press(Qt.Key_Space)
    QTest.mouseClick(editor.window, Qt.LeftButton, pos=editor.toWindow(editor.find("bar"), 1, 10))
    QTest.qWait(150)
    assert editor.backend.frame == 1001


def testLeavingThePlaybackOnlyReadsTheChosenFrame(editor, monkeypatch):
    """Reading the full mask of the frame that is left would take time for nothing."""
    paths = []
    monkeypatch.setattr(backend, "readMask",
                        lambda path, view: paths.append(path.stem) or readMask(path, view))
    for leave in (lambda: editor.press(Qt.Key_Right),
                  lambda: editor.click(editor.find("bar"), 1, 10)):
        editor.press(Qt.Key_Space)
        editor.waitForImages()
        paths.clear()
        leave()
        assert paths == [f"image.{editor.backend.frame}"]


@pytest.mark.parametrize("typed, frame", [
    ("1003", 1003), ("1006", 1008), ("5", 1001), ("99999", 1011), ("", 1002)])
def testFrameBoxShowsTheClosestImage(editor, typed, frame):
    editor.backend.showFrame(1002)
    editor.enter("frameBox", typed)
    assert editor.backend.frame == frame
    editor.press(Qt.Key_Escape)
    assert editor.find("frameBox").property("text") == str(frame)


def testFrameBoxStopsThePlayback(editor):
    box = editor.find("frameBox")
    editor.press(Qt.Key_Space)
    editor.enter("frameBox", "1008")
    QTest.qWait(150)
    assert editor.backend.frame == 1008
    # The keyboard is free again.
    editor.press(Qt.Key_Right)
    assert (editor.backend.frame, box.property("text")) == (1011, "1011")


@pytest.mark.parametrize("name", ["bar", "GainSlider", "zoomButton", "shapePanel",
                                  "emptyArea", "toolPanel"])
def testClickingOutsideABoxFreesTheKeyboard(editor, name):
    editor.backend.showFrame(1002)
    box, item = editor.find("frameBox"), editor.find(name)
    QTest.mouseClick(editor.window, Qt.LeftButton, pos=editor.toWindow(box, 10, 10))
    assert box.property("activeFocus")
    # Near the bottom, where the bars and the panels have no button.
    editor.click(item, 10, item.height() - 5)
    frame = editor.backend.frame
    editor.press(Qt.Key_Right)
    assert editor.backend.frame > frame


def testBlockedEditorDoesNotPlay(editor):
    editor.press(Qt.Key_Space)
    editor.session.receive("blocked: The inputs of the node have changed.")
    QTest.qWait(150)
    assert editor.backend.frame == 1001


@pytest.mark.parametrize("last, step", [(1002, 1), (1030, 2), (1200, 20), (7001, 500)])
def testLabelsDoNotOverlap(editor, last, step):
    timeline = editor.find("timeline")
    timeline.setProperty("width", 1080)
    editor.find("timeView").setProperty("frames", [1001, last])
    assert timeline.property("labelStep") == step


def testSingleImage(editor):
    editor.find("timeView").setProperty("frames", [1001])
    editor.window.grabWindow()
    assert editor.find("timeline").property("labelStep") == 1


def zoomTimeline(editor, item, x, steps):
    """Turn the wheel over an item, at this distance from its left side."""
    for _ in range(abs(steps)):
        QTest.wheelEvent(editor.window, QPointF(editor.toWindow(item, x, 10)),
                         QPoint(0, 120 if steps > 0 else -120))


def getVisibleFrames(editor):
    """Return the first and the last frames that the timeline shows."""
    view = editor.find("timeView")
    return view.property("start"), view.property("end")


def testWheelZoomsInTheTimeline(editor):
    bar = editor.find("bar")
    zoomTimeline(editor, bar, bar.width() / 2, 1)
    assert getVisibleFrames(editor) == pytest.approx((1002, 1010), abs=0.01)
    zoomTimeline(editor, bar, 0, 20)  # At least 4 frames stay visible.
    assert getVisibleFrames(editor) == pytest.approx((1002, 1006), abs=0.01)
    zoomTimeline(editor, bar, bar.width() / 3, -20)
    assert getVisibleFrames(editor) == (1001, 1011)
    assert editor.content.scale() == editor.content.parentItem().height() / 48  # Not the image.


def testMiddleButtonMovesInTheTimeline(editor):
    bar = editor.find("bar")
    zoomTimeline(editor, bar, 0, 20)
    frameWidth = bar.width() / 4
    for frames, expected in ((-2, 1003), (-99, 1007), (3, 1004), (99, 1001)):
        start = editor.toWindow(bar, bar.width() / 2, 10)
        end = start + QPoint(round(frames * frameWidth), 0)
        QTest.mousePress(editor.window, Qt.MiddleButton, pos=start)
        QTest.mouseMove(editor.window, (start + end) / 2)
        QTest.mouseMove(editor.window, end)
        QTest.mouseRelease(editor.window, Qt.MiddleButton, pos=end)
        assert getVisibleFrames(editor) == pytest.approx((expected, expected + 4), abs=0.01)
    assert editor.backend.frame == 1001


def testZoomedTimelineFollowsTheCurrentFrame(editor):
    bar, playhead = editor.find("bar"), editor.find("playhead")
    zoomTimeline(editor, bar, 0, 20)
    starts = []
    for frame in (1003, 1008, 1011, 1008, 1001):
        editor.backend.showFrame(frame)
        starts.append(getVisibleFrames(editor)[0])
        assert playhead.isVisible()
    assert starts == [1001, 1004, 1007, 1007, 1001]
    editor.find("timeView").moveTo(1005)
    assert not playhead.isVisible()
    editor.click(bar, bar.width() * 3 / 4, 10)
    assert editor.backend.frame == 1008


def testHandleOfTheCurrentFrame(editor):
    timeline, handle = editor.find("timeline"), editor.find("frameHandle")
    editor.find("timeView").setProperty("frames", [*range(1001, 1009), 1011, 9000])
    editor.backend.showFrame(1008)
    chosen = []
    timeline.frameChosen.connect(chosen.append)
    # A frame is less than a pixel wide, but the side of the handle does not move it.
    side = editor.toWindow(handle, handle.width() - 3, 5)
    QTest.mousePress(editor.window, Qt.LeftButton, pos=side)
    assert chosen == []
    editor.find("timeView").setProperty("frames", editor.backend.property("frames"))
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=side)
    side = editor.toWindow(handle, 3, 5)
    end = side - QPoint(round(5 * timeline.property("frameWidth")), 0)
    QTest.mousePress(editor.window, Qt.LeftButton, pos=side)
    QTest.mouseMove(editor.window, end)
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=end)
    assert chosen == [1003]
    assert handle.x() + handle.width() / 2 == pytest.approx(timeline.toX(1003))
    assert editor.window.cursor().shape() == Qt.SizeHorCursor


def testMissingFilesAreNamed(editor):
    view = editor.views[1]
    editor.waitForImages()  # A file cannot be deleted while it is read.
    view.path.unlink()
    Path(editor.session.masksFolder, f"image.{view.frame}.exr").unlink()
    editor.backend.reloadMasks()
    editor.backend.showFrame(view.frame)
    message = editor.find("message").property("text")
    assert "No mask" in message and view.path.name in message
    assert editor.colors() == [(22, 24, 26)] * 2


def testProblemsOfAnUnusedMaskAreHidden(editor):
    Path(editor.session.masksFolder, "image.1002.exr").unlink()
    Path(editor.session.masksFolder, "image.1003.exr").write_text("not an image")
    editor.backend.reloadMasks()
    message, shapes = editor.find("message"), editor.backend.shapes
    for frame, problem in ((1002, "No mask"), (1003, "Cannot read")):
        editor.backend.showFrame(frame)
        assert problem in message.property("text")
        shapes.setUseIncomingMask(False)
        assert not message.property("visible")
        shapes.undo()
        assert problem in message.property("text")


def testMasksAreOnlyLookedForOnDemand(editor):
    for path in Path(editor.session.masksFolder).iterdir():
        path.unlink()
    editor.press(Qt.Key_2)
    editor.backend.showFrame(1002)
    message = editor.find("message")
    assert "Cannot read" in message.property("text")
    writeMask(Path(editor.session.masksFolder, "1002.exr"), np.ones((48, 64), np.float32))
    editor.backend.reloadMasks()
    assert not message.property("visible")
    assert editor.colors() == [(255, 255, 255)] * 2


def testWithoutAFolderTheMaskStartsBlack(editor):
    editor.session.masksFolder = ""
    editor.backend.reloadMasks()
    assert not editor.find("message").property("visible")
    editor.press(Qt.Key_2)
    assert editor.colors() == [(0, 0, 0)] * 2


def testShapesChangeTheMaskOnTheScreen(editor):
    add, subtract = makeBox(32, 0, 64, 48), makeBox(0, 0, 32, 48, operation="subtract")
    editor.setShapes(add, subtract)
    editor.press(Qt.Key_2)
    QTest.mouseMove(editor.window, editor.toWindow(editor.content, 48, 24))
    assert editor.colors() == [(0, 0, 0), (255, 255, 255)]
    assert readPixel(editor)[2:] == ["1.000"] * 3
    editor.press(Qt.Key_3)  # The incoming mask does not change.
    assert editor.colors() == [(255, 255, 255), (0, 0, 0)]
    assert readPixel(editor)[2:] == ["0.000"] * 3
    editor.press(Qt.Key_2)
    editor.setShapes(subtract)
    assert editor.colors() == [(0, 0, 0)] * 2
    assert readPixel(editor)[2:] == ["0.000"] * 3
    editor.press(Qt.Key_Right)
    editor.setShapes(add, subtract)
    assert editor.colors() == [(0, 0, 0), (255, 255, 255)]


def testBlockedEditorIgnoresTheUser(editor, capsys):
    dialog = editor.find("blockDialog")
    editor.session.receive("blocked: The inputs of the node have changed.")
    QTest.qWait(300)  # The dialog opens with an animation.
    assert dialog.property("visible")
    editor.press(Qt.Key_Right)
    editor.press(Qt.Key_S, Qt.ControlModifier)
    editor.press(Qt.Key_Escape)
    position = editor.toWindow(editor.find("bar"), 300, 10)
    QTest.mouseClick(editor.window, Qt.LeftButton, pos=position)
    assert dialog.property("visible")
    assert editor.backend.frame == 1001
    assert capsys.readouterr().out == ""

    editor.session.receive("unblocked")
    QTest.qWait(300)
    assert not dialog.property("visible")
    editor.press(Qt.Key_Right)
    assert editor.backend.frame == 1002


def testSaveShowsTheAnswerOfMeshroom(editor, capsys):
    editor.press(Qt.Key_S, Qt.ControlModifier)
    assert capsys.readouterr().out == "saved\n"
    assert editor.backend.saveStatus == "Saving..."
    editor.session.receive("ok")
    assert editor.backend.saveStatus == "Saved"
    editor.session.receive("refused: the node is computing")
    assert editor.backend.saveStatus == "Not saved: the node is computing"


def testOutlinesFollowTheShapesOfTheFrame(editor):
    def outlineColor():
        """Return the color where the left side of the shape is. The images are gray."""
        screen = editor.window.grabWindow()
        color = screen.pixelColor(editor.toWindow(editor.content, 40, 24))
        if abs(color.red() - color.blue()) < 50:
            return "none"
        return "blue" if color.blue() > color.red() else "orange"

    editor.press(Qt.Key_4)
    editor.setShapes(makeBox(40, -9, 80, 60, range=(1001, 1002)))
    editor.backend.shapes.select(0)
    assert outlineColor() == "blue"
    editor.backend.shapes.setOperation("subtract")
    assert outlineColor() == "orange"
    editor.press(Qt.Key_H)
    assert outlineColor() == "none"
    editor.press(Qt.Key_H)
    assert outlineColor() == "orange"
    editor.backend.showFrame(1003)
    assert outlineColor() == "none"


def testDrawingARectangle(editor):
    editor.press(Qt.Key_2)
    editor.press(Qt.Key_Right)
    editor.press(Qt.Key_R)
    editor.drag((60.5, 40.5), (50, 30), (40.5, 10.5))  # From the bottom right corner.
    assert editor.colors()[1] == (0, 0, 0)  # Added when the button is released.
    assert readPixel(editor)[:2] == ["40", "10"]
    editor.release(40.5, 10.5)
    assert editor.colors()[1] == (255, 255, 255)
    shape, = editor.backend.shapes.data.shapes
    assert (shape.name, list(shape.path.keys)) == ("Rectangle 1", [1002])
    corners = shape.getOutlineAt(1002)[:, :2]
    assert corners.min(axis=0) == pytest.approx([40.5, 10.5], abs=0.1)
    assert corners.max(axis=0) == pytest.approx([60.5, 40.5], abs=0.1)
    # The Select tool is back.
    editor.drag((45, 20), (55, 30))
    editor.release(55, 30)
    assert len(editor.backend.shapes.data.shapes) == 1


def testDrawingAnEllipseFromTheMenu(editor):
    editor.click(editor.find("newShapeButton"), 10, 10)
    QTest.qWait(300)  # The menu opens with an animation.
    entries = editor.find("newShapeMenu").property("contentItem")
    editor.click(entries, 20, entries.height() * 7 / 8)  # The last of four.
    QTest.qWait(300)
    editor.drag((-2, 5), (66, 45))  # It can start outside of the image.
    editor.release(66, 45)
    assert [shape.name for shape in editor.backend.shapes.data.shapes] == ["Ellipse 1"]


def getVisibleItems(parent):
    """Return the visible items inside an item, at any depth."""
    items = [parent]
    for item in items:  # It grows during the loop.
        items += [child for child in item.childItems() if child.isVisible()]
    return items


def drawPoints(editor, *points):
    """Click on points of the image."""
    for x, y in points:
        editor.click(editor.content, x, y)


def testDrawingABezierShape(editor):
    shapes = editor.backend.shapes
    editor.press(Qt.Key_Right)
    editor.press(Qt.Key_B)
    drawPoints(editor, (10, 10), (40, 10))
    editor.drag((40, 40), (35, 40), (30, 42))
    editor.window.grabWindow()  # Drawn without errors.
    assert [len(shapes.drawing["points"]), len(shapes.data.shapes)] == [3, 0]
    editor.release(30, 42)
    drawPoints(editor, (10, 40), (10.2, 10.2))  # Closed on its first point.
    shape, = shapes.data.shapes
    assert (shape.name, list(shape.path.keys), shapes.selected) == ("Bezier 1", [1002], 0)
    points = shape.getOutlineAt(1002)
    assert points[:, :2] == pytest.approx(
        np.array([[10, 10], [40, 10], [40, 40], [10, 40]]), abs=0.1)
    assert points[2, 2:] == pytest.approx([10, -2, -10, 2], abs=0.1)
    assert not points[[0, 1, 3], 2:].any()
    assert editor.find("toolPanel").property("tool") == "Select"


def testDrawingABspline(editor):
    shapes = editor.backend.shapes
    editor.press(Qt.Key_P)
    drawPoints(editor, (10, 10), (50, 10))
    editor.drag((50, 40), (55, 45))  # A drag does not curve the point.
    editor.release(55, 45)
    editor.window.grabWindow()  # Drawn without errors.
    drawPoints(editor, (10, 40), (10, 10))  # Closed on its first point.
    shape, = shapes.data.shapes
    assert (shape.name, shape.kind) == ("B-Spline 1", "bspline")
    assert shape.path.getValueAt(1001) == pytest.approx(
        np.array([[10, 10], [50, 10], [50, 40], [10, 40]]), abs=0.1)
    assert editor.find("toolPanel").property("tool") == "Select"
    before = shape.getOutlineAt(1001)
    editor.drag((50, 40), (55, 42), (60, 45))  # A point, which is outside the outline.
    lines = editor.find("pointLines")
    assert lines.property("path").count("L") == 3 and lines.property("path").endswith("Z")
    editor.release(60, 45)
    shape, = shapes.data.shapes
    assert shape.path.getValueAt(1001)[2] == pytest.approx([60, 45], abs=0.1)
    assert (shape.getOutlineAt(1001) != before).any()
    x, y = shape.getOutlineAt(1001)[0, :2]
    QTest.mouseDClick(editor.window, Qt.LeftButton, pos=editor.toWindow(editor.content, x, y))
    assert shapes.data.shapes[0].pointCount == 5


def testEnterClosesABezierShape(editor):
    shapes = editor.backend.shapes
    editor.press(Qt.Key_B)
    drawPoints(editor, (10, 10), (40, 10))
    editor.press(Qt.Key_Return)  # Two points are not enough.
    assert shapes.data.shapes == []
    drawPoints(editor, (40, 40))
    editor.press(Qt.Key_Return)
    assert [shape.pointCount for shape in shapes.data.shapes] == [3]
    assert editor.find("toolPanel").property("tool") == "Select"


def testFirstPointDoesNotCloseASmallShape(editor):
    shapes = editor.backend.shapes
    editor.press(Qt.Key_B)
    drawPoints(editor, (10, 10), (40, 10))
    before = shapes.drawing
    editor.drag((10, 10), (20, 20))  # This must not curve the last point either.
    editor.release(20, 20)
    assert (shapes.drawing, shapes.data.shapes) == (before, [])
    drawPoints(editor, (40, 40), (10, 10))
    assert [shape.pointCount for shape in shapes.data.shapes] == [3]


def testRingShowsThatAClickClosesTheShape(editor):
    ring, content = editor.find("closingRing"), editor.content
    editor.press(Qt.Key_B)

    def isShownAt(x, y):
        QTest.mouseMove(editor.window, editor.toWindow(content, x, y))
        return ring.isVisible()

    drawPoints(editor, (10, 10), (40, 10))
    assert not isShownAt(10, 10)  # Two points are not enough.
    drawPoints(editor, (40, 40))
    assert not isShownAt(30, 30)
    assert isShownAt(10.2, 10.2)
    center = ring.mapToItem(content, QPointF(ring.width() / 2, ring.height() / 2))
    assert center.toTuple() == pytest.approx((10, 10), abs=0.1)
    assert ring.scale() * content.scale() == pytest.approx(1)  # The same size at any zoom.
    editor.window.grabWindow()  # Drawn without errors.
    editor.press(Qt.Key_Z, Qt.ControlModifier)
    assert not ring.isVisible()
    drawPoints(editor, (40, 40))
    editor.drag((30, 40), (20, 20), (10, 10))  # A drag that curves a point does not close.
    assert not ring.isVisible()
    editor.release(10, 10)
    assert ring.isVisible()
    drawPoints(editor, (10, 10))
    assert len(editor.backend.shapes.data.shapes) == 1 and not ring.isVisible()


def testBezierShapeIsCancelled(editor):
    shapes = editor.backend.shapes
    editor.press(Qt.Key_B)
    for key in (Qt.Key_Escape, Qt.Key_R):
        drawPoints(editor, (10, 10), (40, 10), (40, 40))
        assert len(shapes.drawing["points"]) == 3
        editor.press(key)
        assert shapes.drawing == {}
    assert shapes.data.shapes == []


def testUndoRemovesTheLastPointDrawn(editor):
    shapes = editor.backend.shapes
    editor.setShapes(makeBox(0, 0, 9, 9))
    editor.press(Qt.Key_B)
    drawPoints(editor, (10, 10), (40, 10))
    for count in (1, 0):
        editor.press(Qt.Key_Z, Qt.ControlModifier)
        assert len(shapes.drawing.get("points", [])) == count
    assert len(shapes.data.shapes) == 1
    editor.press(Qt.Key_Z, Qt.ControlModifier)
    assert shapes.data.shapes == []


def testUndoReopensAClosedShape(editor):
    shapes, toolPanel = editor.backend.shapes, editor.find("toolPanel")
    editor.press(Qt.Key_B)
    drawPoints(editor, (10, 10), (40, 10), (40, 40), (10, 10))
    assert toolPanel.property("tool") == "Select"
    editor.press(Qt.Key_Z, Qt.ControlModifier)
    assert (len(shapes.drawing["points"]), shapes.data.shapes) == (3, [])
    assert toolPanel.property("tool") == "Bezier"
    editor.press(Qt.Key_Z, Qt.ControlModifier | Qt.ShiftModifier)
    assert (shapes.drawing, len(shapes.data.shapes)) == ({}, 1)
    assert toolPanel.property("tool") == "Select"
    editor.press(Qt.Key_Z, Qt.ControlModifier)
    drawPoints(editor, (10, 40), (10, 10))  # One more point, then closed.
    assert [shape.pointCount for shape in shapes.data.shapes] == [4]


def testUndoStopsTheDragOfAPoint(editor):
    shapes = editor.backend.shapes
    editor.press(Qt.Key_B)
    drawPoints(editor, (10, 10))
    editor.drag((40, 10), (45, 10))
    editor.press(Qt.Key_Z, Qt.ControlModifier)
    QTest.mouseMove(editor.window, editor.toWindow(editor.content, 50, 20))
    editor.release(50, 20)
    point, = shapes.drawing["points"]
    assert point[2:] == [0, 0, 0, 0]


def testBoxesKeepTheirKeysWhileDrawing(editor):
    shapes = editor.backend.shapes
    editor.press(Qt.Key_B)
    drawPoints(editor, (10, 10), (40, 10), (40, 40))
    editor.enter("frameBox", "1003")
    assert editor.backend.frame == 1003
    editor.click(editor.find("frameBox"), 10, 10)
    editor.press(Qt.Key_Escape)  # Only leaves the box.
    assert len(shapes.drawing["points"]) == 3
    assert shapes.data.shapes == []
    editor.press(Qt.Key_Return)
    assert len(shapes.data.shapes) == 1


def testDrawingIsCancelled(editor):
    editor.press(Qt.Key_E)
    editor.drag((10, 10), (20, 20))
    editor.press(Qt.Key_Escape)
    editor.release(20, 20)
    editor.drag((10, 10))
    editor.release(10, 10)  # Without moving.
    editor.drag((10, 10), (20, 20))
    editor.press(Qt.Key_Q)
    editor.release(20, 20)
    assert editor.backend.shapes.data.shapes == []


def testClickingAShapeSelectsIt(editor):
    shapes = editor.backend.shapes
    editor.setShapes(makeBox(0, 0, 20, 20), makeBox(10, 10, 40, 40))
    selected = []
    for x, y in ((15, 15), (5, 5), (50, 45)):
        editor.click(editor.content, x, y)
        selected.append(shapes.selected)
    assert selected == [1, 0, -1]


def testDraggingAShapeMovesIt(editor):
    shapes = editor.backend.shapes
    editor.setShapes(makeBox(40, 10, 50, 40))
    editor.backend.showFrame(1003)
    editor.press(Qt.Key_2)
    editor.drag((45, 20), (30, 20), (25, 22))
    before = shapes.data.shapes[0]
    assert before.getOutlineAt(1003)[0, :2].tolist() == [40, 10]  # Moved when it is released.
    editor.release(25, 22)
    moved = shapes.data.shapes[0]
    assert list(moved.path.keys) == [1, 1003]
    assert moved.getOutlineAt(1)[0, :2].tolist() == [40, 10]
    assert moved.getOutlineAt(1003)[0, :2] == pytest.approx([20, 12], abs=0.1)
    editor.press(Qt.Key_Z, Qt.ControlModifier)
    assert shapes.data.shapes[0] is before


@pytest.mark.parametrize("width", [64, 32])  # The mask is at full size, then at half size.
def testMaskAndOutlineFollowTheMovedShape(editor, monkeypatch, width):
    monkeypatch.setattr(backend, "PREVIEW_WIDTH", width)
    shapes, provider = editor.backend.shapes, editor.backend.imageProvider
    editor.setShapes(makeBox(40, 10, 50, 40))
    shapes.select(0)
    before, mask = shapes.data, provider.mask
    editor.press(Qt.Key_2)
    editor.drag((45, 25), (43, 25), (37, 25))
    assert provider.mask.shape == (48 * width // 64, width)
    assert provider.mask[24 * width // 64, 33 * width // 64] == 255
    assert shapes.data is before and not editor.backend.isFullMask
    outline, = [item for item in getVisibleItems(editor.content)
                if item.property("selected") and item.property("path")]
    left = float(outline.property("path")[1:].split()[0])
    assert left == pytest.approx(32, abs=0.1)
    editor.window.grabWindow()  # Drawn without errors.
    editor.press(Qt.Key_Escape)
    assert (provider.mask == mask).all() and editor.backend.isFullMask
    assert shapes.data is before
    editor.release(37, 25)


def testDraggingPoints(editor):
    shapes = editor.backend.shapes

    def corners():
        return np.round(shapes.getPointsAt(1001))[:, :2].tolist()

    editor.setShapes(makeBox(20, 10, 40, 40))
    editor.drag((20.3, 10.3), (10.3, 5.3))  # Its points cannot be grabbed until it is selected.
    editor.release(10.3, 5.3)
    assert corners() == [[10, 5], [30, 5], [30, 35], [10, 35]]
    assert shapes.selectedPoints == []
    editor.press(Qt.Key_Z, Qt.ControlModifier)
    for point, modifier in (((20, 10), Qt.NoModifier), ((40, 10), Qt.ShiftModifier)):
        editor.drag(point, modifier=modifier)
        editor.release(*point)
    for missed in ((30, 25), (55, 25)):  # Inside the shape, then outside.
        editor.drag(missed, modifier=Qt.ShiftModifier)
        editor.release(*missed)
    assert shapes.selectedPoints == [0, 1]
    editor.drag((40, 10), (42, 6), (45, 5))
    editor.release(45, 5)
    assert corners() == [[25, 5], [45, 5], [40, 40], [20, 40]]
    assert shapes.selectedPoints == [0, 1]
    editor.drag((45, 5))  # A click selects a single one.
    editor.release(45, 5)
    assert shapes.selectedPoints == [1]
    editor.press(Qt.Key_H)  # Hidden points cannot be grabbed.
    editor.drag((41, 10), (31, 10))
    editor.release(31, 10)
    assert corners() == [[15, 5], [35, 5], [30, 40], [10, 40]]


def testDraggingAnEdge(editor):
    shapes, edge = editor.backend.shapes, editor.find("highlightedEdge")

    def corners():
        return np.round(shapes.getPointsAt(1001))[:, :2].tolist()

    editor.setShapes(makeBox(20, 10, 40, 40))
    shapes.select(0)
    QTest.mouseMove(editor.window, editor.toWindow(editor.content, 30, 25))
    assert not edge.isVisible()
    QTest.mouseMove(editor.window, editor.toWindow(editor.content, 40, 25))
    assert edge.isVisible() and edge.property("path").startswith("M40.000 10.000")
    editor.drag((40, 25), (44, 24), (50, 20))
    assert shapes.selectedPoints == [1, 2]
    assert (edge.x(), edge.y()) == pytest.approx((10, -5), abs=0.1)  # It follows the mouse.
    editor.release(50, 20)
    assert corners() == [[20, 10], [50, 5], [50, 35], [20, 40]]
    assert (edge.x(), edge.y()) == (0, 0)
    left = float(edge.property("path")[1:].split()[0])
    assert left == pytest.approx(50, abs=0.1)  # The mouse only stops on whole pixels.
    # Shift adds another edge, and a drag then moves both.
    editor.drag((20, 25), modifier=Qt.ShiftModifier)
    editor.release(20, 25)
    assert shapes.selectedPoints == [0, 1, 2, 3]
    editor.drag((50, 20), (45, 25))
    editor.release(45, 25)
    assert corners() == [[15, 15], [45, 10], [45, 40], [15, 45]]
    editor.click(editor.content, 45, 25)  # A click selects a single one.
    assert shapes.selectedPoints == [1, 2]
    editor.press(Qt.Key_H)
    assert not edge.isVisible()


def testDoubleClickAddsAPointUnderAControlPoint(editor):
    shapes = editor.backend.shapes
    editor.setShapes(makeBox(20, 10, 40, 40))
    shapes.select(0)
    tangents = np.zeros((4, 4))
    tangents[0] = (0, 0, 8, 0)  # Exactly on the top edge.
    points = np.hstack([np.array(shapes.getPointsAt(1001))[:, :2], tangents])
    shapes._replaceShape(0, shapes.data.shapes[0].copyAndSetKey(1001, points), "Test")
    position = editor.toWindow(editor.content, 28, 10)
    QTest.mouseClick(editor.window, Qt.LeftButton, pos=position)
    QTest.mouseDClick(editor.window, Qt.LeftButton, pos=position)
    assert len(shapes.getPointsAt(1001)) == 5


def testPointUnderTheMouseIsHighlighted(editor):
    shapes, view = editor.backend.shapes, editor.content.parentItem()

    def moveTo(x, y):
        QTest.mouseMove(editor.window, editor.toWindow(editor.content, x, y))

    def getPoint():
        """Return the highlighted point or control point. See findControlPoint."""
        return view.property("highlighted").toVariant()["controlPoint"]

    def getHighlighted():
        """Return the indices of the points that are drawn larger."""
        squares = [item for item in getVisibleItems(editor.content)
                   if item.objectName() == "shapePoint"]
        return [index for index, item in enumerate(squares) if item.width() > 9]

    editor.setShapes(makeBox(20, 10, 40, 40))
    moveTo(40, 10)
    assert getPoint() == []  # Its shape is not selected.
    shapes.select(0)
    assert (getPoint(), getHighlighted()) == ([1, 0], [1])
    moveTo(30, 25)
    assert (getPoint(), getHighlighted()) == ([], [])
    editor.drag((40, 10), (45, 12))
    assert getHighlighted() == [1]  # Also while it is dragged.
    editor.release(45, 12)
    assert getHighlighted() == [1]
    shapes.addControlPoints(1001)
    x, y = np.add(shapes.getPointsAt(1001)[1][:2], shapes.getPointsAt(1001)[1][4:])
    moveTo(x, y)
    assert (getPoint(), getHighlighted()) == ([1, 4], [])
    editor.press(Qt.Key_H)  # A hidden point cannot be grabbed.
    assert getPoint() == []


def testDraggingAControlPoint(editor):
    shapes = editor.backend.shapes
    shapes.addShape("Ellipse", QRectF(12, 4, 40, 40), 1001)  # The top is at 32, 4.
    shapes.selectPoints([0], False)
    x = 32 + shapes.getPointsAt(1001)[0][4]
    editor.drag((x, 4), (32, 15))
    editor.window.grabWindow()  # Draws the points, to find the errors.
    editor.release(32, 15)
    top = shapes.getPointsAt(1001)[0]
    assert top == pytest.approx([32, 4, 0, -11.05, 0, 11], abs=0.1)


def testMenuOfThePoints(editor):
    shapes, menu = editor.backend.shapes, editor.find("pointMenu")

    def rightClick(x, y):
        """Open the menu, and return the entries that it shows."""
        position = editor.toWindow(editor.content, x, y)
        QTest.mouseClick(editor.window, Qt.RightButton, pos=position)
        QTest.qWait(300)  # The menu opens with an animation.
        if not menu.property("visible"):
            return []
        items = menu.property("contentItem").property("contentItem").childItems()
        shown = [item for item in items if item.isVisible() and item.property("text")]
        return sorted(shown, key=lambda item: item.y())

    def texts(items):
        return [item.property("text") for item in items]

    editor.setShapes(makeBox(20, 10, 40, 40))
    shapes.select(0)
    assert rightClick(30, 20) == []
    entries = rightClick(20, 10)
    assert texts(entries) == ["Add control points", "Delete point"]
    assert shapes.selectedPoints == [0]
    assert entries[1].y() == entries[0].y() + entries[0].height()
    editor.click(entries[0], 20, 5)
    QTest.qWait(300)
    assert any(shapes.getPointsAt(1001)[0][2:])
    shapes.selectPoints([1], True)
    entries = rightClick(40, 10)  # A selected point: the others stay selected.
    assert texts(entries) == ["Add control points", "Remove control points", "Delete points"]
    editor.click(entries[1], 20, 5)
    QTest.qWait(300)
    assert not any(shapes.getPointsAt(1001)[0][2:])
    editor.click(rightClick(20, 40)[-1], 20, 5)
    assert np.array(shapes.getPointsAt(1001))[:, :2].tolist() == [[20, 10], [40, 10], [40, 40]]


def testRightButtonDoesNotEndADrag(editor):
    shapes = editor.backend.shapes
    editor.setShapes(makeBox(20, 10, 40, 40))
    before = shapes.data
    editor.drag((30, 20), (40, 20))
    QTest.mouseClick(editor.window, Qt.RightButton, pos=editor.toWindow(editor.content, 40, 20))
    assert shapes.data is before
    editor.release(40, 20)
    assert shapes.getPointsAt(1001)[0][:2] == pytest.approx([30, 10], abs=0.1)


def testDoubleClickAddsAPoint(editor):
    shapes = editor.backend.shapes
    editor.setShapes(makeBox(20, 10, 40, 40))

    def doubleClick(x, y):
        position = editor.toWindow(editor.content, x, y)
        QTest.mouseClick(editor.window, Qt.LeftButton, pos=position)
        QTest.mouseDClick(editor.window, Qt.LeftButton, pos=position)
        QTest.qWait(500)  # The next click is not a third one.
        return len(shapes.getPointsAt(1001))

    assert doubleClick(19.8, 20) == 0  # Just outside of a shape: this does not select it.
    shapes.select(0)
    # Just outside of the outline of the selected shape. Then on a point, and inside.
    assert [doubleClick(19.8, 20), doubleClick(20, 10), doubleClick(30, 25)] == [5, 5, 5]
    assert shapes.getPointsAt(1001)[4][:2] == pytest.approx([20, 20], abs=0.1)
    assert (shapes.selected, len(shapes.data.shapes)) == (0, 1)


def testClickOnTheOutlineKeepsTheSelectedShape(editor):
    shapes = editor.backend.shapes
    editor.setShapes(makeBox(20, 10, 40, 40), makeBox(5, 5, 60, 45))
    shapes.select(0)
    shapes.selectPoints([2], False)
    position = editor.toWindow(editor.content, 20, 25)  # On its outline, below the other shape.
    QTest.mouseClick(editor.window, Qt.LeftButton, pos=position)
    assert (shapes.selected, shapes.selectedPoints) == (0, [0, 3])  # Those of the edge.
    QTest.mouseDClick(editor.window, Qt.LeftButton, pos=position)
    assert (shapes.selected, [shape.pointCount for shape in shapes.data.shapes]) == (0, [5, 4])
    editor.click(editor.content, 30, 25)  # Away from its outline, the top one is selected at once.
    assert shapes.selected == 1
    shapes.select(0)
    editor.press(Qt.Key_H)
    editor.click(editor.content, 20, 25)  # Its outline is hidden.
    assert shapes.selected == 1


def testHiddenPointsAreNotSelected(editor):
    shapes = editor.backend.shapes
    editor.setShapes(replace(makeBox(20, 10, 40, 40), range=(1001, 1002)))
    shapes.select(0)

    def isKeptAfter(*keys):
        """Select a point, press some keys, and return True if it is still selected."""
        shapes.selectPoints([1], False)
        for key in keys:
            editor.press(key)
        QTest.qWait(1)
        return shapes.selectedPoints == [1]

    assert isKeptAfter(Qt.Key_Right)
    assert not isKeptAfter(Qt.Key_Right)  # Out of the range of the shape.
    editor.press(Qt.Key_Left)
    assert isKeptAfter(Qt.Key_Space, Qt.Key_Space)  # The playback.
    assert not isKeptAfter(Qt.Key_H)
    assert shapes.selected == 0
    editor.press(Qt.Key_H)
    assert not isKeptAfter(Qt.Key_R)  # The other tools do not show the points.
    editor.press(Qt.Key_Q)
    before = shapes.data
    editor.drag((40, 10), (45, 5))
    editor.press(Qt.Key_H)  # This cancels the move.
    QTest.qWait(1)
    editor.release(45, 5)
    assert shapes.data is before


def testKeysOnTheTimeline(editor):
    shapes, bar = editor.backend.shapes, editor.find("bar")

    def diamonds():
        """Return the frames that have a diamond."""
        screen = editor.window.grabWindow()
        step = bar.width() / 10
        colors = {frame: screen.pixelColor(editor.toWindow(bar, (frame - 1001) * step + 3, 10))
                  for frame in range(1001, 1012)}
        return [frame for frame, color in colors.items() if color.blue() - color.red() > 80]

    editor.setShapes(makeBox(40, 10, 50, 40))
    shapes.select(0)
    assert diamonds() == []  # Its key is before the first image.
    for key in (Qt.Key_K, Qt.Key_Right, Qt.Key_Right, Qt.Key_K):
        editor.press(key)
    shapes.toggleKey(1009)  # Without an image.
    assert diamonds() == [1001, 1003, 1009]
    shown = []
    for key in (Qt.Key_Right, Qt.Key_Left, Qt.Key_Left, Qt.Key_Right):
        editor.press(key, Qt.ControlModifier)
        shown.append(editor.backend.frame)
    assert shown == [1003, 1001, 1001, 1003]
    editor.press(Qt.Key_K)
    assert diamonds() == [1001, 1009]
    shapes.select(-1)
    assert diamonds() == []
    assert not editor.find("keyButton").property("enabled")


def getBand(editor):
    """Return the frames at the two ends of the range on the timeline, or None without a shape."""
    timeline, band = editor.find("timeline"), editor.find("rangeBand")
    if not band.isVisible():
        return None
    reach = timeline.property("markReach")
    left = band.mapToItem(timeline, QPointF(reach, 0)).x()
    right = band.mapToItem(timeline, QPointF(band.width() - reach, 0)).x()
    return timeline.toFrame(left), timeline.toFrame(right)


def testRangeOfTheSelectedShapeOnTheTimeline(editor):
    shapes = editor.backend.shapes
    editor.setShapes(makeBox(0, 0, 10, 10), makeBox(0, 0, 10, 10, range=(1002, 1002)))
    assert getBand(editor) is None  # No shape is selected.
    shapes.select(0)
    assert getBand(editor) == pytest.approx((1001, 1011))  # All the frames.
    editor.backend.showFrame(1003)
    editor.press(Qt.Key_I)
    assert getBand(editor) == pytest.approx((1003, 1011))
    editor.backend.showFrame(1008)
    editor.press(Qt.Key_O)
    assert getBand(editor) == pytest.approx((1003, 1008))
    editor.toggleSettings()
    editor.enter("lastFrameBox", "1006")
    assert getBand(editor) == pytest.approx((1003, 1006))
    shapes.undo()
    shapes.undo()
    assert getBand(editor) == pytest.approx((1003, 1011))
    shapes.redo()
    assert getBand(editor) == pytest.approx((1003, 1008))
    shapes.select(1)
    assert getBand(editor) == pytest.approx((1002, 1002))
    assert editor.find("rangeBand").width() >= 6  # A single frame can be seen.
    shapes.deleteSelected()
    assert getBand(editor) is None


def testRangeIsCutAtTheEdgesOfTheVisibleFrames(editor):
    bar = editor.find("bar")
    editor.setShapes(makeBox(0, 0, 10, 10, range=(1003, 1009)))
    editor.backend.shapes.select(0)
    editor.backend.shapes.toggleKey(1008)
    editor.find("timeView").zoomAround(99, 1006)
    start, end = getVisibleFrames(editor)
    assert 1003 < start and end < 1009
    assert getBand(editor) == pytest.approx((1003, 1009))

    def isBand(x):
        """Return True if this position, from the left of the bar, has the color of the range."""
        color = editor.window.grabWindow().pixelColor(editor.toWindow(bar, x, 3))
        return color.blue() > 60

    assert isBand(3) and isBand(bar.width() - 3)
    assert not isBand(-4) and not isBand(bar.width() + 4)
    editor.find("timeView").moveTo(1007)
    assert isBand(3) and not isBand(bar.width() - 3)  # It ends between the two.


def removeMasks(editor, *frames):
    """Delete the incoming masks of these frames, then look for the masks again."""
    for frame in frames:
        Path(editor.session.masksFolder, f"image.{frame}.exr").unlink()
    editor.backend.reloadMasks()


def getMarks(editor, name="timeline", marks="missingMasks"):
    """Return the first and the last frame of each visible mark with this name."""
    ruler = editor.find(name)
    reach = ruler.property("markReach")
    return [(ruler.toFrame(item.x() + reach), ruler.toFrame(item.x() + item.width() - reach))
            for item in ruler.childItems()
            if item.objectName() == marks and item.isVisible()]


def testTimelineShowsTheFramesThatAreReady(editor):
    editor.waitForImages()
    assert getMarks(editor, marks="readyFrames") == [pytest.approx((1001, 1011))]
    assert getMarks(editor, marks="updatedFrames") == []
    editor.backend._cache._startJobs = lambda: None  # The threads stop.
    editor.setShapes(makeBox(0, 0, 9, 9, range=(1002, 1008)))
    assert getMarks(editor, marks="readyFrames") == [
        pytest.approx((1001, 1001)), pytest.approx((1011, 1011))]
    assert getMarks(editor, marks="updatedFrames") == [pytest.approx((1002, 1008))]


def testStatusBarShowsTheSizeOfTheDiskCache(editor, tmp_path):
    assert editor.find("diskCache").property("text") == "Disk cache: off"
    copies = SavedCopies(tmp_path / "copies")
    other = Editor(editor.session, editor.views, copies)
    other.waitForImages()
    assert copies.size > 0
    size = f"{copies.size / 1024:.1f} kB"
    assert other.find("diskCache").property("text") == f"Disk cache: {size} of 4.0 GB"


def testMissingMasksAreMarked(editor):
    assert getMarks(editor) == []
    removeMasks(editor, 1001, 1002, 1008)
    marks = [pytest.approx((1001, 1002)), pytest.approx((1008, 1008))]
    assert getMarks(editor) == marks
    openCurves(editor)
    assert getMarks(editor, "curveGraph") == marks
    editor.press(Qt.Key_C)
    editor.find("timeView").zoomAround(99, 1001)
    editor.find("timeView").moveTo(1001.5)
    assert getMarks(editor) == [pytest.approx((1001.5, 1002))]  # Cut like the range.


def testMarksFollowTheIncomingMask(editor):
    removeMasks(editor, 1003)
    shapes, marks = editor.backend.shapes, [pytest.approx((1003, 1003))]
    for change in (lambda: shapes.setUseIncomingMask(False), shapes.redo):
        change()
        assert getMarks(editor) == []
        shapes.undo()
        assert getMarks(editor) == marks
    editor.session.masksFolder = ""
    editor.backend.reloadMasks()
    assert getMarks(editor) == []


def testReloadMasksOnceTheyAreComputed(editor):
    message, panel = editor.find("message"), editor.find("noMasksMessage")
    button, folder = editor.find("reloadButton"), Path(editor.session.masksFolder)
    editor.setShapes(makeBox(0, 0, 10, 10))
    editor.backend.shapes.select(0)
    editor.press(Qt.Key_2)
    editor.backend.showFrame(1003)
    assert not panel.isVisible()
    removeMasks(editor, *FRAMES)
    assert panel.isVisible()
    assert not message.property("visible")  # The panel already says it.
    folder.rmdir()
    editor.window.grabWindow()  # Places the button.
    editor.click(button, 10, 10)
    assert panel.isVisible()
    folder.mkdir()
    for frame in (1002, 1003):
        writeMask(folder / f"{frame}.exr", np.ones((48, 64), np.float32))
    assert panel.isVisible() and editor.colors() == [(0, 0, 0)] * 2
    state = (editor.backend.shapes.data, editor.backend.shapes.historyNames,
             editor.backend.saveStatus)
    editor.click(button, 10, 10)
    assert not panel.isVisible() and not message.property("visible")
    assert editor.backend.frame == 1003 and editor.colors() == [(255, 255, 255)] * 2
    assert getMarks(editor) == [pytest.approx((1001, 1001)), pytest.approx((1008, 1008)),
                                pytest.approx((1011, 1011))]
    assert (editor.backend.shapes.data, editor.backend.shapes.historyNames,
            editor.backend.saveStatus) == state
    assert editor.backend.shapes.selected == 0
    editor.press(Qt.Key_Right)  # The shortcuts still work.
    assert "No mask" in message.property("text")


def testMessageOfTheMissingMasksKeepsTheClicks(editor):
    removeMasks(editor, *FRAMES)
    editor.setShapes(makeBox(0, 0, 10, 10))
    editor.backend.shapes.select(0)
    editor.window.grabWindow()  # Places the message.
    editor.click(editor.find("noMasksMessage"), 4, 4)
    assert editor.backend.shapes.selected == 0


def testNoMessageWithoutIncomingMasks(editor):
    removeMasks(editor, *FRAMES)
    panel = editor.find("noMasksMessage")
    editor.backend.shapes.setUseIncomingMask(False)
    assert not panel.isVisible() and not editor.find("message").property("visible")
    editor.backend.shapes.undo()
    assert panel.isVisible()
    editor.session.masksFolder = ""
    editor.backend.reloadMasks()
    assert not panel.isVisible() and not editor.find("message").property("visible")


def openKeys(editor):
    """Show a box in the timeline. It moves by 20 pixels to the right from 1002 to 1006."""
    shapes = editor.backend.shapes
    editor.setShapes(makeBox(10, 10, 20, 20))
    shapes.select(0)
    shapes.toggleKey(1002)
    shapes.move([], QPointF(20, 0), 1006, False)
    return editor.find("timeline"), shapes


def pressTimeline(editor, *frames, y=34):
    """Press the button in the timeline at a frame, then move to other ones. Return the last."""
    timeline = editor.find("timeline")
    first, *others = [editor.toWindow(timeline, timeline.toX(frame), y) for frame in frames]
    QTest.mousePress(editor.window, Qt.LeftButton, pos=first)
    for position in others:
        QTest.mouseMove(editor.window, position)
    return others[-1] if others else first


def getKeyFrames(shapes):
    return [key["frame"] for key in shapes.keys]


def testDraggingAKeyInTheTimeline(editor):
    _, shapes = openKeys(editor)
    shapes.setUseIncomingMask(False)  # It is already white behind the shape.
    editor.backend.showFrame(1003)
    before, mask = shapes.data, editor.backend.imageProvider.mask
    x = editor.backend.points[0][0]
    last = pressTimeline(editor, 1006, 1005, 1004)
    # During the drag, the outline and the mask follow.
    preview = editor.content.parentItem().property("preview")
    assert preview["points"][0][0] > x + 1
    assert shapes.data is before
    previewedMask = editor.backend.imageProvider.mask
    assert (previewedMask != mask * 255).any()
    editor.window.grabWindow()  # Drawn without errors.
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=last)
    assert getKeyFrames(shapes) == [1, 1002, 1004]
    assert (previewedMask == editor.backend.imageProvider.mask * 255).all()
    assert editor.backend.points[0][0] == pytest.approx(preview["points"][0][0])
    assert editor.backend.frame == 1003  # The current frame stays.
    assert shapes.historyNames[-1] == "box: move the key at 1006 to 1004"
    last = pressTimeline(editor, 1004, 1001)  # It cannot pass the key before it.
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=last)
    assert getKeyFrames(shapes) == [1, 1002, 1003]
    for _ in range(2):
        editor.press(Qt.Key_Z, Qt.ControlModifier)
    assert shapes.data is before


def testKeysOfTheFeatherInTheTimeline(editor):
    timeline, shapes = openKeys(editor)
    bar = editor.find("bar")

    def isPurple(frame):
        color = editor.window.grabWindow().pixelColor(
            editor.toWindow(bar, timeline.toX(frame) - bar.x(), 15))
        return color.getRgb()[:3] == (0xd3, 0xb0, 0xff)

    shapes.toggleKey(1)  # The outline keeps its keys at 1002 and 1006.
    assert timeline.property("featherFrames").toVariant() == []  # The shape has no feather.
    shapes.setFeather(10, 1002)
    shapes.setFeather(20, 1008)
    assert [frame for frame in range(1002, 1010) if isPurple(frame)] == [1002, 1008]
    path = shapes.data.shapes[0].path
    bottom = bar.y() + 17
    last = pressTimeline(editor, 1002, 1004, y=bottom)  # Below the key of the outline.
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=last)
    assert [key["frame"] for key in shapes.featherKeys] == [1004, 1008]
    assert shapes.data.shapes[0].path is path
    shapes.undo()
    last = pressTimeline(editor, 1002, 1004, y=bar.y() + 7)
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=last)
    assert getKeyFrames(shapes) == [1004, 1006]
    assert [key["frame"] for key in shapes.featherKeys] == [1002, 1008]


def testClickingAKeyInTheTimelineGoesToIt(editor):
    _, shapes = openKeys(editor)
    before = shapes.data
    for key, frame in ((1002, 1002), (1006, 1008)):  # The closest image.
        last = pressTimeline(editor, key)
        QTest.mouseMove(editor.window, last + QPoint(2, 0))  # It shakes a little.
        QTest.mouseRelease(editor.window, Qt.LeftButton, pos=last)
        assert editor.backend.frame == frame
    last = pressTimeline(editor, 1006, 1004, 1006)  # A drag that comes back changes nothing.
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=last)
    assert shapes.data is before


@pytest.mark.parametrize("stop", [
    lambda editor: editor.press(Qt.Key_Escape),
    lambda editor: editor.press(Qt.Key_Z, Qt.ControlModifier),
    lambda editor: editor.press(Qt.Key_Delete),
    lambda editor: editor.press(Qt.Key_C)])
def testDragInTheTimelineIsCancelled(editor, stop):
    timeline, shapes = openKeys(editor)
    last = pressTimeline(editor, 1006, 1004)
    assert timeline.property("preview") is not None
    stop(editor)
    after = shapes.data
    QTest.mouseMove(editor.window, last + QPoint(5, 0))
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=last)
    assert shapes.data is after
    assert timeline.property("preview") is None


def testInterpolationOfTheKeyAtTheFrame(editor):
    shapes, group = editor.backend.shapes, editor.find("interpolationGroup")
    editor.setShapes(makeBox(40, 10, 50, 40))
    shapes.select(0)
    shapes.move([], QPointF(10, 0), 1011, False)
    editor.toggleSettings()
    assert not group.property("enabled")
    assert group.x() == editor.find("allFramesBox").x()  # In the same column.
    editor.press(Qt.Key_K)
    modes = []
    for index in range(4):
        editor.click(group, group.width() * (index + 0.5) / 4, 10)
        modes.append(shapes.keys[1]["interpolation"])
    assert modes == ["constant", "linear", "smooth", "bezier"]


def testDraggingMovesTheSelectedShapeBelowAnother(editor):
    shapes = editor.backend.shapes
    editor.setShapes(makeBox(10, 10, 30, 30), makeBox(0, 0, 60, 45))
    top = shapes.data.shapes[1]
    shapes.select(0)
    editor.drag((20, 20), (30, 25))
    editor.release(30, 25)
    assert shapes.data.shapes[1] is top
    assert shapes.data.shapes[0].getOutlineAt(1001)[0, :2] == pytest.approx([20, 15], abs=0.1)
    editor.click(editor.content, 25, 25)  # Without moving, it selects the top one.
    assert shapes.selected == 1


def testMovesThatDoNothing(editor):
    shapes = editor.backend.shapes
    editor.setShapes(makeBox(0, 0, 20, 20), makeBox(30, 0, 50, 20))
    before = shapes.data
    editor.drag((10, 10), (10.1, 10.1))  # A click that shakes.
    editor.release(10.1, 10.1)
    editor.drag((60, 40), (40, 30))  # From outside of the shapes.
    editor.release(40, 30)
    editor.drag((10, 10), (20, 20))
    editor.press(Qt.Key_Escape)
    editor.drag((25, 25))
    editor.release(25, 25)
    assert shapes.data is before
    editor.drag((10, 10), (20, 20))
    editor.press(Qt.Key_Delete)
    editor.release(20, 20)
    assert shapes.data.shapes == before.shapes[1:]


@pytest.mark.parametrize("state", [Qt.WindowNoState, Qt.WindowMaximized])
def testFullScreenGoesBackToTheSameWindow(editor, state):
    editor.window.setWindowState(state)
    editor.press(Qt.Key_F11)
    assert editor.window.windowState() == Qt.WindowFullScreen
    editor.press(Qt.Key_F11)
    assert editor.window.windowState() == state


def testShapeList(editor):
    shapes = editor.backend.shapes
    editor.setShapes(makeBox(0, 0, 10, 10), makeBox(0, 0, 20, 20, operation="subtract"))
    shapeList = editor.find("shapeList")
    editor.window.grabWindow()  # Places the rows.
    assert (shapeList.property("count"), shapes.selected) == (2, -1)
    assert not editor.find("deleteButton").property("enabled")
    # The last shape is at the top.
    editor.click(shapeList, 100, 16)
    assert shapes.selected == 1
    assert editor.find("subtractButton").property("highlighted")
    editor.click(shapeList, 14, 48)  # The checkbox of the first shape.
    assert [shape.enabled for shape in shapes.data.shapes] == [False, True]
    assert shapes.selected == 1
    editor.press(Qt.Key_Delete)
    assert [shape.operation for shape in shapes.data.shapes] == ["add"]
    editor.press(Qt.Key_Z, Qt.ControlModifier)
    assert (len(shapes.data.shapes), shapes.selected) == (2, 1)
    editor.press(Qt.Key_Z, Qt.ControlModifier | Qt.ShiftModifier)
    assert len(shapes.data.shapes) == 1
    editor.window.grabWindow()
    editor.click(shapeList, 100, 16)
    assert shapes.selected == 0
    editor.click(editor.find("emptyArea"), 100, 10)
    assert shapes.selected == -1


def openList(editor, count):
    """Show shapes with the names 0, 1, 2... from the bottom of the list to its top."""
    editor.setShapes(*[replace(makeBox(0, 0, 10, 10), name=str(i)) for i in range(count)])
    editor.window.grabWindow()  # Places the rows.
    return editor.find("shapeList"), editor.backend.shapes


def pressList(editor, *heights):
    """Press the button in the list, then move to other heights. Return the last position."""
    first, *others = [editor.toWindow(editor.find("shapeList"), 100, y) for y in heights]
    QTest.mousePress(editor.window, Qt.LeftButton, pos=first)
    for position in others:
        QTest.mouseMove(editor.window, position)
    return others[-1] if others else first


def getNames(editor):
    return " ".join(shape.name for shape in editor.backend.shapes.data.shapes)


def getShownNames(editor):
    """Return the names that the rows show, from the bottom of the list to its top."""
    shapeList = editor.find("shapeList")
    rows = [item for item in shapeList.property("contentItem").childItems()
            if item.property("shape") and item.opacity() > 0]
    dragged = editor.find("draggedRow").property("item")
    if dragged:
        rows.append(dragged)
    rows.sort(key=lambda row: -row.mapToItem(shapeList, QPointF(0, 0)).y())
    return " ".join(row.property("shape")["name"] for row in rows)


def testDraggingAShapeInTheList(editor):
    _, shapes = openList(editor, 4)
    before = shapes.data
    last = pressList(editor, 16, 40, 80)  # From the top row to the third one.
    QTest.qWait(200)  # The other rows make room.
    assert (getShownNames(editor), shapes.data) == ("0 3 1 2", before)
    editor.window.grabWindow()  # Drawn without errors.
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=last)
    assert (getNames(editor), shapes.selected) == ("0 3 1 2", 1)
    assert getShownNames(editor) == "0 3 1 2"  # Without waiting for an animation.
    last = pressList(editor, 112, 50, -200)  # Above the list.
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=last)
    assert (getNames(editor), shapes.selected) == ("3 1 2 0", 3)
    after = shapes.data
    editor.window.grabWindow()  # Places the items, otherwise another one may get the click.
    last = pressList(editor, 48, 52)  # A click that shakes a little.
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=last)
    assert shapes.selected == 2
    editor.click(editor.find("shapeList"), 100, 0)  # The first pixel of the top row.
    assert shapes.selected == 3
    last = pressList(editor, 16, 80, 16)
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=last)
    assert shapes.data is after
    for _ in range(2):
        editor.press(Qt.Key_Z, Qt.ControlModifier)
    assert shapes.data is before


def testADragOfLessThanHalfARowChangesNothing(editor):
    shapeList, shapes = openList(editor, 40)
    before, height = shapes.data, shapeList.height()
    last = pressList(editor, height - 112, height - 124)  # Less than half a row.
    editor.window.grabWindow()
    assert (shapeList.height(), shapeList.property("target")) == (height, 3)
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=last)
    editor.window.grabWindow()
    assert shapes.data is before


def testOrderInTheListChangesTheMask(editor):
    editor.setShapes(makeBox(32, 0, 64, 48), makeBox(32, 0, 64, 48, operation="subtract"))
    editor.press(Qt.Key_2)
    assert editor.colors()[1] == (0, 0, 0)
    last = pressList(editor, 16, 48)
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=last)
    assert editor.colors()[1] == (255, 255, 255)


def testHoldingADraggedShapeScrollsTheList(editor):
    shapeList, shapes = openList(editor, 40)
    last = pressList(editor, shapeList.height() - 16, 100, 5)
    # The mouse does not move.
    for _ in range(100):
        if shapeList.property("target") == 39:
            break
        QTest.qWait(100)
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=last)
    assert (shapes.data.shapes[-1].name, shapes.selected) == ("0", 39)


@pytest.mark.parametrize("stop", [
    lambda editor: editor.press(Qt.Key_Escape),
    lambda editor: editor.press(Qt.Key_Z, Qt.ControlModifier),
    lambda editor: editor.press(Qt.Key_Delete)])
def testDragInTheListIsCancelled(editor, stop):
    shapeList, shapes = openList(editor, 4)
    shapes.setEnabled(0, False)
    shapes.select(3)
    last = pressList(editor, 16, 80)
    stop(editor)
    after = shapes.data
    assert getShownNames(editor) == getNames(editor)
    QTest.mouseMove(editor.window, last - QPoint(0, 30))
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=last)
    assert shapes.data is after
    assert shapeList.property("target") == -1


def testEscCancelsTheDragInTheListBeforeTheDrawing(editor):
    shapeList, shapes = openList(editor, 4)
    before = shapes.data
    editor.press(Qt.Key_B)
    drawPoints(editor, (10, 10), (40, 10))
    last = pressList(editor, 16, 80)
    editor.press(Qt.Key_Escape)
    assert shapeList.property("target") == -1 and shapes.drawing
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=last)
    assert shapes.data is before
    editor.press(Qt.Key_Escape)
    assert not shapes.drawing


def testShapeListScrollsToTheSelectedShape(editor):
    editor.setShapes(*[makeBox(0, 0, 10, 10)] * 40)
    shapeList = editor.find("shapeList")
    for index in (0, 39, 20):
        editor.backend.shapes.select(index)
        editor.window.grabWindow()  # Places the rows.
        assert shapeList.property("currentIndex") == index
        row = shapeList.property("currentItem")
        top = row.mapToItem(shapeList, QPointF(0, 0)).y()
        assert 0 <= top <= shapeList.height() - row.height()


def testSelectedShapeStaysVisibleWhenItsSettingsOpen(editor):
    editor.setShapes(*[makeBox(0, 0, 10, 10) for _ in range(40)])
    shapeList = editor.find("shapeList")

    def isSelectedVisible():
        editor.window.grabWindow()  # Places the rows.
        row = shapeList.property("currentItem")
        top = row.mapToItem(shapeList, QPointF(0, 0)).y()
        return 0 <= top <= shapeList.height() - row.height()

    editor.window.grabWindow()
    editor.click(shapeList, 100, shapeList.height() - 16)
    assert editor.backend.shapes.selected == 0
    editor.toggleSettings()
    assert isSelectedVisible()
    editor.backend.shapes.select(39)
    editor.press(Qt.Key_Delete)
    editor.window.grabWindow()
    editor.press(Qt.Key_Z, Qt.ControlModifier)
    assert editor.backend.shapes.selected == 39
    assert isSelectedVisible()


def testShapeListStaysInPlaceWhenAShapeIsRemoved(editor):
    shapes = editor.backend.shapes
    editor.setShapes(*[makeBox(0, 0, 10, 10) for _ in range(40)])
    shapeList = editor.find("shapeList")

    def bottomEdge():
        """Return where the list is scrolled."""
        editor.window.grabWindow()  # Places the rows.
        return shapeList.property("contentY") + shapeList.height()

    shapes.select(15)
    before = bottomEdge()
    assert before < -100  # Not at the bottom, which is 0.
    editor.press(Qt.Key_Delete)
    assert bottomEdge() == before
    editor.press(Qt.Key_Z, Qt.ControlModifier)
    assert bottomEdge() == before
    shapes.addShape("Rectangle", QRectF(0, 0, 9, 9), 1001)
    editor.press(Qt.Key_Z, Qt.ControlModifier)
    assert bottomEdge() < before  # Still near the top, where the new shape was.


def testIncomingMaskCheckbox(editor):
    editor.press(Qt.Key_2)
    editor.click(editor.find("incomingBox"), 12, 16)
    assert editor.colors() == [(0, 0, 0)] * 2
    editor.click(editor.find("undoButton"), 10, 10)
    assert editor.colors() == [(255, 255, 255), (0, 0, 0)]
    assert editor.find("incomingBox").property("checked")


def testEnterWithoutAChangeKeepsAllTheFrames(editor):
    editor.setShapes(makeBox(0, 0, 10, 10))
    editor.backend.shapes.select(0)
    editor.toggleSettings()
    editor.enter("firstFrameBox", "")
    assert editor.backend.shapes.data.shapes[0].range is None


def testSettingsOfTheSelectedShape(editor):
    editor.setShapes(makeBox(0, 0, 10, 10))
    editor.backend.shapes.select(0)
    editor.toggleSettings()

    def shape():
        return editor.backend.shapes.data.shapes[0]

    editor.click(editor.find("subtractButton"), 10, 10)
    editor.click(editor.find("allFramesBox"), 12, 10)
    assert (shape().operation, shape().range) == ("subtract", (1001, 1011))
    editor.enter("firstFrameBox", "1003")
    editor.enter("lastFrameBox", "1008")
    assert shape().range == (1003, 1008)
    editor.click(editor.find("allFramesBox"), 12, 10)
    assert shape().range is None


def testFeatherOfTheSelectedShape(editor):
    shapes, slider = editor.backend.shapes, editor.find("featherSlider")
    editor.setShapes(makeBox(16, -50, 100, 100))
    shapes.setUseIncomingMask(False)
    shapes.select(0)
    editor.toggleSettings()
    before = shapes.data
    center = editor.toWindow(slider, slider.width() / 2, slider.height() / 2)
    QTest.mousePress(editor.window, Qt.LeftButton,
                     pos=editor.toWindow(slider, 8, slider.height() / 2))
    QTest.mouseMove(editor.window, center - QPoint(20, 0))
    QTest.mouseMove(editor.window, center)
    assert shapes.data is before
    assert editor.find("featherBox").property("value") == pytest.approx(30, abs=1)
    QTest.mouseMove(editor.window, center + QPoint(1, 0))
    assert editor.backend.getPixelAt(5, 24, "Matte")[0] > 20  # The preview of the soft edge.
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=center)
    assert editor.backend.feather == pytest.approx(30, abs=1)
    assert 0.05 < editor.backend.getPixelAt(5, 24, "Matte")[0] < 0.3
    assert len(shapes.historyNames) == 4  # One change for the whole drag.
    editor.enter("featherBox", "900")
    assert editor.backend.feather == 500 and slider.property("value") == 60
    editor.enter("featherBox", "2,5")
    assert editor.backend.feather == 2.5
    editor.click(slider, slider.width() / 2, slider.height() / 2)  # Without a drag.
    assert editor.backend.feather == pytest.approx(30, abs=1)
    assert slider.property("preview") is None


def testSettingsOnlyOpenWithTheirButton(editor):
    shapeList, shapes = openList(editor, 40)
    settings, closed = editor.find("settings"), shapeList.height()
    editor.click(shapeList, 100, closed - 16)
    editor.window.grabWindow()
    assert (shapes.selected, shapeList.height()) == (0, closed) and not settings.isVisible()
    editor.press(Qt.Key_I)
    assert shapes.data.shapes[0].range == (1001, 1011)  # The shortcuts still work.
    editor.toggleSettings()
    opened = shapeList.height()
    assert settings.isVisible() and opened < closed - 100
    shapes.select(-1)
    editor.window.grabWindow()
    assert shapeList.height() == opened  # They only turn gray.
    assert not editor.find("subtractButton").property("enabled")
    editor.toggleSettings()
    assert not settings.isVisible() and shapeList.height() == closed


def testKeysSetTheRangeOfTheSelectedShape(editor):
    shapes = editor.backend.shapes
    editor.setShapes(makeBox(0, 0, 10, 10))
    shapes.select(0)
    editor.backend.showFrame(1003)
    editor.press(Qt.Key_I)
    editor.backend.showFrame(1008)
    editor.press(Qt.Key_O)
    assert shapes.data.shapes[0].range == (1003, 1008)


def startRenaming(editor, y=16):
    """Double-click a row of the list. Return the box that opens for its name."""
    position = editor.toWindow(editor.find("shapeList"), 100, y)
    QTest.mouseDClick(editor.window, Qt.LeftButton, pos=position)
    QTest.qWait(1)  # The name is selected.
    return editor.window.activeFocusItem()


def isRenaming(editor):
    return editor.find("shapeList").property("renaming")


def testRenamingAShapeInTheList(editor):
    _, shapes = openList(editor, 3)
    assert startRenaming(editor, 48).property("selectedText") == "1"
    editor.press("a")
    editor.press(Qt.Key_Return)
    assert (getNames(editor), shapes.selected) == ("0 a 2", 1)
    assert not isRenaming(editor)
    after = shapes.data
    startRenaming(editor, 48)
    editor.press("b")
    editor.press(Qt.Key_Escape)
    assert not isRenaming(editor) and shapes.data is after
    startRenaming(editor, 48)
    editor.press("b")
    editor.click(editor.find("shapeList"), 100, 16)  # Another row.
    assert not isRenaming(editor) and shapes.data is after
    editor.press(Qt.Key_Delete)  # The keyboard is back to the shortcuts.
    assert getNames(editor) == "0 a"


def testRenamingContinuesAfterAnotherWindowIsUsed(editor):
    openList(editor, 1)
    startRenaming(editor)
    editor.press("a")
    leaveAndComeBack(editor)
    assert isRenaming(editor)
    editor.press("b")
    editor.press(Qt.Key_Return)
    assert getNames(editor) == "ab"
    assert not isRenaming(editor)


def testClickingTheImageFromTheMenuEndsTheRenaming(editor):
    openList(editor, 1)
    startRenaming(editor)
    useMenuThenClickTheImage(editor, editor.window.activeFocusItem())
    assert not isRenaming(editor)


def testClickingBelowTheListEndsTheRenaming(editor):
    shapeList, shapes = openList(editor, 2)
    startRenaming(editor)
    editor.click(editor.find("emptyArea"), 100, 10)
    assert (shapes.selected, isRenaming(editor)) == (-1, False)
    editor.click(shapeList, 100, 48)
    assert (shapes.selected, isRenaming(editor)) == (0, False)


@pytest.mark.parametrize("settingsOpen", (False, True))
def testRenamingTheLowestVisibleShape(editor, settingsOpen):
    shapeList, shapes = openList(editor, 40)
    if settingsOpen:
        editor.toggleSettings()
    low = shapeList.height() - 16
    editor.click(shapeList, 100, low)
    clicked = shapes.selected
    editor.window.grabWindow()  # Nothing moves between the two clicks.
    startRenaming(editor, low)
    assert (shapes.selected, isRenaming(editor)) == (clicked, True)


def testDuplicatingTheSelectedShape(editor):
    _, shapes = openList(editor, 2)
    button = editor.find("duplicateButton")
    assert not button.property("enabled")
    shapes.select(0)
    editor.press(Qt.Key_D, Qt.ControlModifier)
    assert (getNames(editor), shapes.selected) == ("0 0 1 1", 1)
    editor.click(button, 10, 10)
    assert (getNames(editor), shapes.selected) == ("0 0 1 0 2 1", 2)


def testEscCancelsTheNewNameBeforeTheDrawing(editor):
    _, shapes = openList(editor, 1)
    editor.press(Qt.Key_B)
    drawPoints(editor, (10, 10), (40, 10))
    startRenaming(editor)
    editor.press(Qt.Key_Escape)
    assert not isRenaming(editor) and shapes.drawing


def testKeysInTheNameBoxDoNotChangeTheShapes(editor):
    openList(editor, 1)
    startRenaming(editor)
    for key in (Qt.Key_Delete, Qt.Key_Space, Qt.Key_F, Qt.Key_2, Qt.Key_I, Qt.Key_O):
        editor.press(key)
    editor.press(Qt.Key_Z, Qt.ControlModifier)
    assert [(shape.name, shape.range) for shape in editor.backend.shapes.data.shapes] \
        == [("0", None)]
    assert editor.colors()[1] == (101, 101, 101)  # Still in Overlay.


def testSavingShowsTheNameThatIsSaved(editor):
    openList(editor, 1)
    box = startRenaming(editor)
    editor.press("a")
    assert box.property("text") == "a"
    editor.press(Qt.Key_S, Qt.ControlModifier)  # Without Enter, the name is not applied.
    assert [shape.name for shape in fromJson(editor.savedText()).shapes] == ["0"]
    assert (getShownNames(editor), isRenaming(editor)) == ("0", False)


def testChangesAreUnsavedUntilMeshroomHasThem(editor):
    backend = editor.backend
    assert (backend.isUnsaved, backend.saveStatus) == (False, "")
    editor.setShapes(makeBox(0, 0, 10, 10))
    assert (backend.isUnsaved, backend.saveStatus) == (True, "Unsaved changes")
    editor.press(Qt.Key_S, Qt.ControlModifier)
    assert [shape.name for shape in fromJson(editor.savedText()).shapes] == ["box"]
    editor.setShapes()  # Before the answer of Meshroom.
    editor.session.receive("ok")
    assert backend.saveStatus == "Unsaved changes"
    backend.shapes.undo()
    assert (backend.isUnsaved, backend.saveStatus) == (False, "Saved")


def testFailedSaveIsShownAndCanBeRetried(editor, capsys):
    path = editor.session.path
    editor.session.path = path.parent / "missing" / "session.json"
    editor.press(Qt.Key_S, Qt.ControlModifier)
    assert editor.backend.saveStatus == "Not saved: No such file or directory"
    assert capsys.readouterr().out == ""
    editor.session.path = path
    editor.press(Qt.Key_S, Qt.ControlModifier)
    assert editor.backend.saveStatus == "Saving..."
    assert capsys.readouterr().out == "saved\n"


def testClosingAsksBeforeLosingChanges(editor):
    dialog = editor.find("closeDialog")
    editor.setShapes(makeBox(0, 0, 10, 10))
    editor.window.close()
    QTest.qWait(300)  # The dialog opens with an animation.
    assert editor.window.isVisible() and dialog.property("visible")
    editor.press(Qt.Key_Escape)
    QTest.qWait(300)
    assert editor.window.isVisible() and not dialog.property("visible")
    editor.window.close()
    dialog.discarded.emit()
    assert not editor.window.isVisible()


def testClosingDoesNotAskWhenNothingIsLost(editor):
    editor.setShapes(makeBox(0, 0, 10, 10))
    editor.backend.save()
    editor.session.receive("ok")
    editor.window.close()
    assert not editor.window.isVisible()


def testHistoryPanel(editor):
    shapes = editor.backend.shapes
    for number in range(60):
        editor.setShapes(*[makeBox(0, 0, 9, 9)] * (number % 2))
    assert editor.find("historyPanel") is None
    editor.click(editor.find("historyButton"), 10, 10)
    QTest.qWait(1)
    changes = editor.find("historyList")

    def bottomEdge():
        editor.window.grabWindow()  # Places the rows.
        return changes.property("contentY") + changes.height()

    assert changes.property("count") == 61
    assert bottomEdge() == changes.property("contentHeight")  # It opens at the last change.
    editor.click(changes, 20, changes.height() - 26 * 2.5)
    assert (shapes.historyIndex, len(shapes.data.shapes)) == (58, 1)
    assert bottomEdge() == changes.property("contentHeight")  # The rows stay in place.
    shapes.goToChange(0)
    editor.window.grabWindow()
    assert changes.property("contentY") == 0  # The current change is always visible.
    editor.press(Qt.Key_Z, Qt.ControlModifier | Qt.ShiftModifier)
    assert shapes.historyIndex == 1
    editor.setShapes()  # A new change replaces the others.
    assert changes.property("count") == 3
    editor.click(editor.find("historyButton"), 10, 10)
    QTest.qWait(1)
    assert editor.find("historyPanel") is None


def testClosingSaysWhetherTheHistoryKeepsTheChanges(editor):
    def dialogText():
        return next(label.property("text") for label in editor.find("closeDialog").property(
            "contentItem").childItems() if label.property("text"))

    assert "They stay in the history" in dialogText()
    assert not editor.find("message").property("visible")
    editor.backend.shapes._history._stopFile(OSError("The disk is full."))
    editor.setShapes(makeBox(0, 0, 9, 9))
    assert "Closing loses them" in dialogText()
    assert "The disk is full." in editor.find("message").property("text")


def testRedoBringsBackTheWorkOfACrash(app, editor, tmp_path):
    path = tmp_path / "history.txt"
    crashed = Backend(editor.session, editor.views, path)
    crashed.shapes.addShape("Rectangle", QRectF(0, 0, 9, 9), 1001)
    crashed.shapes._history._file = None  # Closes the file.
    backend = Backend(editor.session, editor.views, path)  # The node still has no shapes.
    assert not backend.isUnsaved
    backend.shapes.redo()
    assert [shape.name for shape in backend.shapes.data.shapes] == ["Rectangle 1"]
    assert backend.isUnsaved


def testBlockedEditorClosesWithoutAsking(editor):
    editor.setShapes(makeBox(0, 0, 10, 10))
    editor.session.receive("blocked: The inputs of the node have changed.")
    editor.find("blockDialog").rejected.emit()
    assert not editor.window.isVisible()


def openCurves(editor):
    """Open the curves of a box, which moves by 20 pixels to the right from 1001 to 1011."""
    editor.setShapes(makeBox(10, 10, 20, 20))
    editor.backend.shapes.select(0)
    editor.backend.shapes.toggleKey(1001)
    editor.backend.shapes.move([], QPointF(20, 0), 1011, False)
    editor.press(Qt.Key_C)
    QTest.qWait(50)  # The panel takes its size.
    return editor.find("curveGraph")


def findRow(editor, name):
    """Return an item of the list of curves. The method find does not see those of a Repeater."""
    items = [editor.find("curveList")]
    for item in items:
        items += item.childItems()
    return next(item for item in items if item.objectName() == name)


def findInGraph(graph, frame, value):
    """Return the position of a frame and a value in the graph."""
    x = graph.toX(frame)
    fromTop = (graph.property("topValue") - value) * graph.property("valueHeight")
    return x, graph.property("rulerHeight") + fromTop


def testCurvesReplaceTheTimeline(editor):
    graph, timeline = openCurves(editor), editor.find("timeline")
    assert graph.isVisible() and not timeline.isVisible()
    assert editor.find("curvesButton").property("highlighted")
    editor.press(Qt.Key_C)
    QTest.qWait(1)
    assert editor.find("curveGraph") is None and timeline.isVisible()
    assert editor.find("keysButton").property("highlighted")


def testCurvesAreDrawnThroughTheirValues(editor):
    graph = openCurves(editor)

    def isDrawn(frame, value):
        """Return whether there is a line of a curve at this place."""
        color = editor.window.grabWindow().pixelColor(
            editor.toWindow(graph, *findInGraph(graph, frame, value)))
        return max(color.red(), color.green()) > 130

    editor.backend.showFrame(1003)
    # Not at the middle, where a grid line can be.
    places = [(1004.3, 21.6), (1008.2, 29.4), (1004.3, 15), (1004.3, 25)]
    assert [isDrawn(*place) for place in places] == [True, True, True, False]
    editor.click(findRow(editor, "curveName1"), 10, 10)
    places = [(1004.3, 15), (1004.3, 14.4)]
    assert [isDrawn(*place) for place in places] == [True, False]


def testCurvesFitTheHeightOfThePanel(editor):
    graph = openCurves(editor)
    height = editor.find("plot").height()
    lowest, highest = findInGraph(graph, 1001, 15)[1], findInGraph(graph, 1011, 35)[1]
    assert graph.property("rulerHeight") < highest < lowest < height + 24
    editor.click(findRow(editor, "curveName1"), 10, 10)  # The curve of y does not move.
    assert findInGraph(graph, 1001, 15)[1] == pytest.approx(24 + height / 2)
    editor.backend.shapes.select(-1)  # An empty graph has no error.
    editor.window.grabWindow()


def testChoosingTheVisibleCurves(editor):
    openCurves(editor)

    def visibleCurves():
        return [findRow(editor, f"curveBox{index}").property("checked") for index in range(2)]

    states = [visibleCurves()]
    for name in ("curveName1", "curveBox0", "curveName0", "curveBox0"):
        editor.click(findRow(editor, name), 8, 8)
        states.append(visibleCurves())
    assert states == [[True, True], [False, True], [True, True], [True, False], [False, False]]
    editor.press(Qt.Key_C)
    editor.press(Qt.Key_C)
    assert visibleCurves() == [False, False]


def testCurvesSayWhatTheyShow(editor):
    openCurves(editor)

    def texts():
        return [findRow(editor, name).property("text")
                for name in ("curvesTitle", "curveValue0", "curveValue1")]

    assert texts() == ["box: whole shape", "15.0 px", "15.0 px"]
    editor.backend.showFrame(1011)
    editor.backend.shapes.selectPoints([0], False)
    assert texts() == ["box: 1 point", "30.0 px", "10.0 px"]
    editor.backend.shapes.selectPoints([2], True)
    assert texts() == ["box: 2 points", "35.0 px", "15.0 px"]
    editor.backend.shapes.select(-1)
    assert texts() == ["No shape", "", ""]


def testFrameNumbersOfTheCurvesChooseTheFrame(editor):
    graph = openCurves(editor)
    start, end = [editor.toWindow(graph, findInGraph(graph, frame, 0)[0], 10)
                  for frame in (1003.2, 1010)]
    QTest.mousePress(editor.window, Qt.LeftButton, pos=start)
    assert editor.backend.frame == 1003
    QTest.mouseMove(editor.window, end)
    assert editor.backend.frame == 1011
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=end)
    playhead = editor.find("curvePlayhead")
    assert playhead.x() + 1 == pytest.approx(findInGraph(graph, 1011, 0)[0])
    editor.click(graph, *findInGraph(graph, 1003, 20))  # Not on the numbers.
    assert editor.backend.frame == 1011


def testCurvesKeepTheZoomOfTheTimeline(editor):
    bar = editor.find("bar")
    zoomTimeline(editor, bar, bar.width(), 20)
    graph = openCurves(editor)
    assert getVisibleFrames(editor) == (1007, 1011)
    x = findInGraph(graph, 1009, 0)[0]
    assert x == pytest.approx(graph.property("leftMargin") + editor.find("plot").width() / 2)
    color = editor.window.grabWindow().pixelColor(
        editor.toWindow(graph, *findInGraph(graph, 1008.2, 29.4)))
    assert color.red() > 130  # The curve of x passes there.
    zoomTimeline(editor, graph, x, -1)
    assert getVisibleFrames(editor) == pytest.approx((1006, 1011), abs=0.01)
    assert findInGraph(graph, 1009, 0)[0] == pytest.approx(x + graph.property("frameWidth") / 2,
                                                           abs=1)


def testLongNamesDoNotShrinkTheGraph(editor):
    graph = openCurves(editor)
    width = graph.width()
    editor.backend.shapes.rename("left arm " * 20)
    QTest.qWait(50)
    assert graph.width() == width


def testClickingTheTitleOfTheCurvesFreesTheKeyboard(editor):
    openCurves(editor)
    editor.click(editor.find("frameBox"), 10, 10)
    assert editor.find("frameBox").property("activeFocus")
    editor.click(findRow(editor, "curvesTitle"), 5, 5)
    assert not editor.find("frameBox").property("activeFocus")


def dragCurvesTo(editor, height):
    """Drag the top of the curves, to give them this height. Return their new height."""
    panel, resizer = editor.find("curvePanel"), editor.find("curvesResizer")
    start = editor.toWindow(resizer, 200, 3)
    end = start - QPoint(0, round(height - panel.height()))
    QTest.mousePress(editor.window, Qt.LeftButton, pos=start)
    QTest.mouseMove(editor.window, (start + end) / 2)
    QTest.qWait(50)  # The bar moves with the mouse.
    QTest.mouseMove(editor.window, end)
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=end)
    QTest.qWait(50)
    return panel.height()


def getSmallestHeight(editor):
    """Return the smallest height of the window with the timeline."""
    return 440 + round(editor.find("statusBar").height())


def testCurvesAreResizedAndRememberTheirHeight(app, editor):
    openCurves(editor)
    assert dragCurvesTo(editor, 300) == 300
    assert dragCurvesTo(editor, 10) == 150
    largest = dragCurvesTo(editor, 9999)
    assert largest == editor.window.height() - getSmallestHeight(editor) + 48
    assert dragCurvesTo(editor, 260) == 260
    QTest.qWait(600)  # The settings are written a moment later.
    other = Editor(editor.session, editor.views)
    openCurves(other)
    QTest.qWait(50)
    assert other.find("curvePanel").height() == 260


def testCurvesFitInTheSmallestWindow(editor):
    smallest = getSmallestHeight(editor)
    editor.window.resize(900, smallest)
    QTest.qWait(1)
    openCurves(editor)
    QTest.qWait(50)
    assert editor.window.height() == editor.window.minimumHeight() == smallest + 150 - 48
    panel, title = editor.find("curvePanel"), editor.find("curveList")
    assert panel.height() == 150
    bottom = editor.toWindow(title, 0, title.implicitHeight()).y()
    assert bottom <= editor.window.height()
    editor.press(Qt.Key_C)
    assert editor.window.minimumHeight() == smallest


def pressGraph(editor, graph, *places):
    """Press the button at a frame and a value of the graph, then move through other ones."""
    first, *others = [editor.toWindow(graph, *findInGraph(graph, *place)) for place in places]
    QTest.mousePress(editor.window, Qt.LeftButton, pos=first)
    for position in others:
        QTest.mouseMove(editor.window, position)
    return first, others[-1] if others else first


def dragInGraph(editor, graph, *places):
    """Drag from a frame and a value of the graph to other ones."""
    _, last = pressGraph(editor, graph, *places)
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=last)


def testDraggingAKeyInTheCurves(editor):
    graph, shapes = openCurves(editor), editor.backend.shapes
    label = editor.find("selectedKeyLabel")
    editor.backend.showFrame(1003)
    before, points = shapes.data, editor.backend.points
    top = graph.property("topValue")
    first, last = pressGraph(editor, graph, (1011, 35), (1010, 36), (1008, 45))
    # During the drag, the shape and the curve follow, but not the scale.
    assert shapes.data is before
    version = editor.backend.maskVersion
    preview = editor.content.parentItem().property("preview")
    assert preview["points"][0][0] > points[0][0] + 1
    assert findRow(editor, "curveValue0").property("text") == "23.6 px"
    assert label.property("text") == "Key at 1008"
    assert graph.property("topValue") == top
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=last)
    assert [key["frame"] for key in shapes.keys] == [1, 1001, 1008]
    assert shapes.curves[0]["keys"][2] == [1008, pytest.approx(45, abs=0.3)]
    assert shapes.curves[1] == {**shapes.curves[1], "lowest": 15, "highest": 15}
    assert editor.backend.maskVersion == version + 1
    assert label.property("text") == "Key at 1008"
    assert shapes.historyNames[-1] == "box: move the key at 1011 to 1008"
    editor.press(Qt.Key_Z, Qt.ControlModifier)
    assert shapes.data is before
    assert label.property("text") == "No key selected"


def testDraggingAKeyInAZoomedGraph(editor):
    graph, shapes = openCurves(editor), editor.backend.shapes
    zoomTimeline(editor, graph, graph.toX(1011), 20)  # From 1007 to 1011.
    dragInGraph(editor, graph, (1011, 35), (1010, 36), (1009, 30))
    assert [key["frame"] for key in shapes.keys] == [1, 1001, 1009]
    assert shapes.curves[0]["keys"][2] == [1009, pytest.approx(30, abs=0.3)]
    editor.find("timeView").moveTo(1001)  # The key is no longer visible.
    assert graph.findKey(graph.toX(1009), graph.toY(30)) is None


def testClickingAKeyOnlySelectsIt(editor):
    graph, shapes = openCurves(editor), editor.backend.shapes
    before, label = shapes.data, editor.find("selectedKeyLabel")
    buttons = [editor.find(name) for name in ("curveInterpolationGroup", "deleteKeyButton")]
    assert [button.property("enabled") for button in buttons] == [False, False]
    x, y = findInGraph(graph, 1011, 35)
    editor.click(graph, x + 5, y - 3)
    assert label.property("text") == "Key at 1011"
    assert [button.property("enabled") for button in buttons] == [True, True]
    editor.click(graph, *findInGraph(graph, 1006, 20))
    assert label.property("text") == "No key selected"
    editor.click(graph, x, y)
    shapes.select(-1)
    shapes.select(0)
    assert label.property("text") == "No key selected"
    assert shapes.data is before


@pytest.mark.parametrize("stop", [
    lambda editor: editor.press(Qt.Key_Escape),
    lambda editor: editor.press(Qt.Key_Z, Qt.ControlModifier),
    lambda editor: editor.press(Qt.Key_Delete),
    lambda editor: editor.press(Qt.Key_C)])
def testDragOfAKeyIsCancelled(editor, stop):
    graph, shapes = openCurves(editor), editor.backend.shapes
    _, last = pressGraph(editor, graph, (1011, 35), (1009, 40))
    stop(editor)
    after = shapes.data
    QTest.mouseMove(editor.window, last + QPoint(5, 5))
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=last)
    assert shapes.data is after
    assert editor.content.parentItem().property("preview") is None


def testHiddenCurvesCannotBeDragged(editor):
    graph = openCurves(editor)
    editor.click(findRow(editor, "curveBox1"), 8, 8)
    QTest.qWait(1)
    before = editor.backend.shapes.data
    dragInGraph(editor, graph, (1011, 15), (1009, 18))  # The key of y, among the values of x.
    assert editor.backend.shapes.data is before


def testADragThatChangesNothingIsNotInTheHistory(editor):
    graph = openCurves(editor)
    before = editor.backend.shapes.data
    dragInGraph(editor, graph, (1011, 35), (1009, 40), (1011.2, 35))
    assert editor.backend.shapes.data is before


def testDraggingTheFeatherInItsCurve(editor):
    graph, shapes = openCurves(editor), editor.backend.shapes
    shapes.setFeather(10, 1003)
    shapes.setFeather(20, 1011)
    path = shapes.data.shapes[0].path
    editor.click(findRow(editor, "curveName2"), 8, 8)  # Only the feather is visible.
    QTest.qWait(1)
    dragInGraph(editor, graph, (1011, 20), (1009, 15))
    assert shapes.getFeatherAt(1009) == pytest.approx(15, abs=0.2)
    assert editor.find("selectedKeyLabel").property("text") == "Key at 1009"
    editor.click(editor.find("deleteKeyButton"), 10, 10)
    assert [key["frame"] for key in shapes.featherKeys] == [1003]
    editor.backend.showFrame(1008)
    editor.click(editor.find("addKeyButton"), 10, 10)
    assert [key["frame"] for key in shapes.featherKeys] == [1003, 1008]
    group = editor.find("curveInterpolationGroup")
    editor.click(group, group.width() * 0.9, 10)
    assert shapes.featherKeys[1]["interpolation"] == "bezier"
    position = editor.toWindow(graph, *findInGraph(graph, 1005, 10))
    QTest.mouseDClick(editor.window, Qt.LeftButton, pos=position)
    assert [key["frame"] for key in shapes.featherKeys] == [1003, 1005, 1008]
    assert shapes.data.shapes[0].path is path


def testKeysAreThoseOfTheCurveThatWasClicked(editor):
    graph, shapes = openCurves(editor), editor.backend.shapes
    shapes.setFeather(10, 1001)
    editor.click(findRow(editor, "curveBox2"), 8, 8)  # All the curves are visible.
    QTest.qWait(1)
    editor.click(graph, *findInGraph(graph, 1001, 10))
    assert graph.property("keys") == shapes.featherKeys
    editor.click(graph, *findInGraph(graph, 1011, 35))
    assert graph.property("keys") == shapes.keys
    assert graph.property("selectedFrame") == 1011
    editor.click(graph, *findInGraph(graph, 1005, 10))  # On the line of the feather, without key.
    assert graph.property("keys") == shapes.featherKeys
    assert graph.property("selectedFrame") is None


def testKeysOutsideTheSequenceCannotBeDragged(editor):
    graph, shapes = openCurves(editor), editor.backend.shapes
    shapes.toggleKey(1000)
    # A frame has a few pixels.
    editor.find("timeView").setProperty("frames", list(range(1001, 1241)))
    dragInGraph(editor, graph, (1000, 15), (1000, 25))  # It is hidden, but not the next one.
    assert graph.property("selectedFrame") == 1001
    assert shapes.getCurveValuesAt(1000) == pytest.approx([15, 15, 0])


def testTheKeyOnTopIsDragged(editor):
    graph, shapes = openCurves(editor), editor.backend.shapes
    dragInGraph(editor, graph, (1001, 15), (1001, 20))  # The keys of x and y are there.
    assert shapes.getCurveValuesAt(1001) == pytest.approx([15, 20, 0], abs=0.2)


def testDraggedKeysStayInTheGraph(editor):
    graph = openCurves(editor)
    pressGraph(editor, graph, (1011, 35), (1011, 80))
    above = editor.toWindow(graph, *findInGraph(graph, 1011, 80))
    assert editor.window.grabWindow().pixelColor(above) != QColor("white")


def testDoubleClickOnASteepCurveAddsAKey(editor):
    graph, shapes = openCurves(editor), editor.backend.shapes
    shapes.move([], QPointF(3000, 0), 1005, False)
    # A frame has a few pixels.
    editor.find("timeView").setProperty("frames", list(range(1001, 1241)))
    count = len(shapes.keys)
    for value in range(1000, 2000, 100):
        position = editor.toWindow(graph, *findInGraph(graph, 1003, value))
        QTest.mouseDClick(editor.window, Qt.LeftButton, pos=position)
        assert len(shapes.keys) == count + 1
        shapes.undo()


def testDoubleClickOnACurveAddsAKey(editor):
    graph, shapes = openCurves(editor), editor.backend.shapes
    label = editor.find("selectedKeyLabel")

    def doubleClick(frame, value):
        position = editor.toWindow(graph, *findInGraph(graph, frame, value))
        QTest.mouseClick(editor.window, Qt.LeftButton, pos=position)
        QTest.mouseDClick(editor.window, Qt.LeftButton, pos=position)
        QTest.qWait(500)  # The next click must not be part of this one.

    before = shapes.data
    for place in ((1006, 20), (1011, 35)):  # Between the curves, and on a key.
        doubleClick(*place)
    assert shapes.data is before
    doubleClick(1004.3, 21.6)
    assert [key["frame"] for key in shapes.keys] == [1, 1001, 1004, 1011]
    assert label.property("text") == "Key at 1004"
    assert shapes.curves[0]["keys"][2] == [1004, pytest.approx(21)]
    doubleClick(1007, 15)  # On the curve of y.
    assert label.property("text") == "Key at 1007"
    assert shapes.historyNames[-1] == "box: set a key at 1007"


def testButtonsOfTheCurves(editor):
    graph, shapes = openCurves(editor), editor.backend.shapes
    add, delete = editor.find("addKeyButton"), editor.find("deleteKeyButton")
    group, label = editor.find("curveInterpolationGroup"), editor.find("selectedKeyLabel")
    assert not add.property("enabled")  # There is a key at the current frame.
    editor.backend.showFrame(1003)
    editor.click(add, 10, 10)
    assert label.property("text") == "Key at 1003"
    editor.backend.showFrame(1008)  # The buttons change the selected key, not this frame.
    for index, mode in enumerate(("constant", "linear", "smooth", "bezier")):
        editor.click(group, group.width() * (index + 0.5) / 4, 10)
        modes = [key["interpolation"] for key in shapes.keys]
        assert modes == ["linear", "linear", mode, "linear"]
    editor.click(delete, 10, 10)
    assert [key["frame"] for key in shapes.keys] == [1, 1001, 1011]
    assert label.property("text") == "No key selected" and not delete.property("enabled")
    shapes.toggleKey(1)
    shapes.toggleKey(1001)
    editor.click(graph, *findInGraph(graph, 1011, 35))
    assert label.property("text") == "Key at 1011" and not delete.property("enabled")
    shapes.select(-1)
    assert not add.property("enabled")


def findHandle(graph, isOut, column=0) -> Any:
    """Return the frame and the value where a handle of the selected key ends, or None."""
    return next((handle["end"] for handle in graph.property("handles").toVariant()
                 if (handle["isOut"], handle["column"]) == (isOut, column)), None)


def dragHandleWithKey(editor, graph, place, modifier):
    """Drag the outgoing handle to a frame and a value, while a key of the keyboard is down."""
    first, last = [editor.toWindow(graph, *findInGraph(graph, *place))
                   for place in (findHandle(graph, True), place)]
    QTest.mousePress(editor.window, Qt.LeftButton, modifier, first)
    # QTest.mouseMove does not send the keys that are down.
    QGuiApplication.sendEvent(editor.window, QMouseEvent(
        QEvent.MouseMove, QPointF(last), QPointF(editor.window.mapToGlobal(last)), Qt.NoButton,
        Qt.LeftButton, modifier))
    QTest.mouseRelease(editor.window, Qt.LeftButton, modifier, last)


def testShiftSnapsAHandle(editor):
    graph, shapes = openCurves(editor), editor.backend.shapes
    shapes.toggleKey(1006)
    shapes.setInterpolation(1006, "bezier")
    editor.click(graph, *findInGraph(graph, 1006, 25))
    ratio = graph.property("valueHeight") / graph.property("frameWidth")  # Before the drag.
    dragHandleWithKey(editor, graph, (1006.7, 36), Qt.ShiftModifier)
    frame, value = findHandle(graph, True)
    assert (value - 25) * ratio == pytest.approx(frame - 1006)  # 45 degrees.
    dragHandleWithKey(editor, graph, (1005, 36), Qt.ShiftModifier)
    assert findHandle(graph, True) == [pytest.approx(1006.01), pytest.approx(36, abs=0.3)]
    dragHandleWithKey(editor, graph, (1008, 25.5), Qt.ShiftModifier)
    assert findHandle(graph, True) == [pytest.approx(1008, abs=0.01), pytest.approx(25)]
    assert findHandle(graph, False)[1] == pytest.approx(25)


def testDraggingTheHandlesOfABezierKey(editor):
    graph, shapes = openCurves(editor), editor.backend.shapes
    shapes.toggleKey(1006)
    editor.click(graph, *findInGraph(graph, 1006, 25))
    assert findHandle(graph, True) is None  # The key is linear.
    before = shapes.data
    group = editor.find("curveInterpolationGroup")
    editor.click(group, group.width() * 0.9, 10)
    assert findHandle(graph, True) == [pytest.approx(1006 + 5 / 3), pytest.approx(85 / 3)]
    assert shapes.data.shapes[0].getOutlineAt(1008) == pytest.approx(
        before.shapes[0].getOutlineAt(1008))
    bezier = shapes.data
    editor.backend.showFrame(1008)
    _, last = pressGraph(editor, graph, findHandle(graph, True), (1008, 26), (1009, 25))
    assert shapes.data is bezier
    version = editor.backend.maskVersion
    preview = editor.content.parentItem().property("preview")
    assert preview["points"][0][0] < editor.backend.points[0][0] - 1
    assert findHandle(graph, True) == pytest.approx([1009, 25], abs=0.2)
    QTest.mouseRelease(editor.window, Qt.LeftButton, pos=last)
    assert editor.backend.maskVersion == version + 1
    assert findHandle(graph, True) == pytest.approx([1009, 25], abs=0.2)
    assert findHandle(graph, False)[1] == pytest.approx(25, abs=0.2)  # It turned too.
    assert editor.find("selectedKeyLabel").property("text") == "Key at 1006"
    assert shapes.historyNames[-1] == "box: move a handle at 1006"

    opposite = findHandle(graph, False)
    dragHandleWithKey(editor, graph, (1009, 30), Qt.AltModifier)
    assert findHandle(graph, True) == pytest.approx([1009, 30], abs=0.2)
    assert findHandle(graph, False) == pytest.approx(opposite)
    for _ in range(3):
        editor.press(Qt.Key_Z, Qt.ControlModifier)
    assert shapes.data is before


def testDraggingAHandleInAZoomedGraph(editor):
    graph, shapes = openCurves(editor), editor.backend.shapes
    shapes.toggleKey(1006)
    shapes.setInterpolation(1006, "bezier")
    zoomTimeline(editor, graph, graph.toX(1006), 20)  # From 1004 to 1008.
    editor.click(graph, *findInGraph(graph, 1006, 25))
    dragInGraph(editor, graph, findHandle(graph, True), (1007, 26), (1007, 25))
    assert findHandle(graph, True) == pytest.approx([1007, 25], abs=0.2)
    editor.find("timeView").moveTo(1007)  # The handles are hidden with their key.
    assert findHandle(graph, True) is None


def testHandlesBelongToTheVisibleCurvesOfTheSelectedKey(editor):
    graph, shapes = openCurves(editor), editor.backend.shapes
    for frame in (1001, 1011):
        shapes.setInterpolation(frame, "bezier")

    def handles():
        return [[findHandle(graph, isOut, column) is not None for isOut in (False, True)]
                for column in (0, 1)]

    assert handles() == [[False, False]] * 2
    editor.click(graph, *findInGraph(graph, 1011, 35))
    assert handles() == [[True, False]] * 2  # There is no key after this one.
    editor.click(findRow(editor, "curveBox1"), 8, 8)
    assert handles() == [[True, False], [False, False]]
    shapes.toggleKey(1011)
    assert handles() == [[False, False]] * 2
