"""Use the editor like a person, and take pictures of its window.

The window is never on the screen. Its mouse is drawn in the GIFs, with the keys that are pressed.
"""
import json
import shutil
import subprocess
from pathlib import Path
from time import sleep
from typing import Any, Callable

from PySide6.QtCore import (QCoreApplication, QElapsedTimer, QPoint, QPointF, QRect, QRectF,
                            Qt)
from PySide6.QtGui import QColor, QCursor, QFont, QImage, QPainter, QPen, QPolygonF, QTransform
from PySide6.QtTest import QTest

from rotoLib.editor.backend import Backend
from rotoLib.editor.savedCopies import SavedCopies
from rotoLib.editor.session import Session
from rotoLib.editor.window import openWindow
from rotoLib.sequence import View

FRAME_DURATION = 50  # In milliseconds. GIF files only accept multiples of 10.
CURSOR = [(0, 0), (0, 17), (4, 13.5), (6.5, 19.5), (9.5, 18), (7, 12.5), (12, 12.5)]


def letTimePass(milliseconds: int) -> None:
    """Let the editor work. QTest.qWait would block its threads, which read the images."""
    timer = QElapsedTimer()
    timer.start()
    while True:
        QCoreApplication.processEvents()
        if timer.elapsed() >= milliseconds:
            return
        sleep(0.002)


class Recorder:
    """The editor, the mouse, and the GIF being recorded."""

    def __init__(self, views: list[View], masksFolder: Path | None, width: int, height: int,
                 shapes: str = "") -> None:
        sessionPath = views[0].path.parent / "session.json"
        sessionPath.write_text(json.dumps({
            "nodeName": "Roto_1", "nodeLabel": "Roto", "shapes": shapes, "scene": "",
            "sfmData": "", "masksFolder": str(masksFolder or ""),
            "output": {"isSoft": False, "isInverted": False}}), "utf-8")
        self.session: Session = Session(sessionPath)
        copies = SavedCopies(sessionPath.with_name("copies"))
        self.backend: Backend = Backend(self.session, views, savedCopies=copies)
        self._engine = openWindow(self.backend)
        self.window: Any = self._engine.rootObjects()[0]
        self.window.resize(width, height)
        self.window.requestActivate()  # Keys need the active window.
        QTest.qWaitForWindowActive(self.window)
        self._mouse: QPointF = QPointF(width * 0.6, height * 0.75)
        self._pressed: bool = False
        self._keyText: str = ""
        self._region: QRect = QRect()
        self._encoder: subprocess.Popen | None = None  # Writes the current GIF.
        self._timer: QElapsedTimer = QElapsedTimer()
        self._timer.start()
        letTimePass(200)

    def find(self, name: str) -> Any:
        """Return the visible QML item that has this object name, or the view of the image."""
        if name == "imageView":
            return self.find("content").parentItem()
        return self._search(lambda item: item.objectName() == name, name)

    def findText(self, text: str) -> Any:
        """Return the visible QML item that has this text, such as an entry of a menu."""
        return self._search(lambda item: item.property("text") == text, text)

    def _search(self, isWanted: Callable[[Any], bool], name: str) -> Any:
        """Return the first visible item that is wanted, from the window to the smallest parts."""
        items = [self.window.contentItem()]
        for item in items:  # It grows during the loop.
            if isWanted(item):
                return item
            items += [child for child in item.childItems() if child.isVisible()]
        raise LookupError(f"There is no '{name}' in the window.")

    def locate(self, target: str | tuple[float, float], x: float = 0.5, y: float = 0.5) -> QPointF:
        """Return a position in the window: a pixel of the image, or a part of a named item."""
        if isinstance(target, tuple):
            return self.find("content").mapToScene(QPointF(*target))
        item = self.find(target)
        return item.mapToScene(QPointF(item.width() * x, item.height() * y))

    def getRegion(self, *names: str, margin: int = 0) -> QRect:
        """Return the part of the window that holds these items."""
        region = QRectF()
        for name in names:
            region |= QRectF(self.locate(name, 0, 0), self.locate(name, 1, 1))
        region.adjust(-margin, -margin, margin, margin)
        return region.toAlignedRect() & QRect(QPoint(0, 0), self.window.size())

    # Actions

    def wait(self, seconds: float) -> None:
        """Let time pass, and record it."""
        for _ in range(max(1, round(seconds * 1000 / FRAME_DURATION))):
            letTimePass(FRAME_DURATION - self._timer.elapsed())
            self._timer.restart()
            if self._encoder:
                image = self._drawFrame()  # Its memory must live until the end of the write.
                self._encoder.stdin.write(image.constBits())

    def moveTo(self, position: QPointF, seconds: float = 0.6) -> None:
        """Move the mouse in a straight line, starting and stopping slowly."""
        start, count = self._mouse, max(1, round(seconds * 1000 / FRAME_DURATION))
        for step in range(1, count + 1):
            time = step / count
            self._mouse = start + (position - start) * (time * time * (3 - 2 * time))
            QTest.mouseMove(self.window, self._mouse.toPoint())
            self.wait(0)

    def press(self, modifier: Qt.KeyboardModifier = Qt.NoModifier) -> None:
        self._pressed = True
        QTest.mousePress(self.window, Qt.LeftButton, modifier, self._mouse.toPoint())
        self.wait(0.1)

    def release(self) -> None:
        self._pressed = False
        QTest.mouseRelease(self.window, Qt.LeftButton, pos=self._mouse.toPoint())
        self.wait(0.1)

    def click(self, position: QPointF, modifier: Qt.KeyboardModifier = Qt.NoModifier) -> None:
        self.moveTo(position)
        self.press(modifier)
        self.release()

    def doubleClick(self, position: QPointF) -> None:
        self.click(position)
        QTest.mouseDClick(self.window, Qt.LeftButton, pos=self._mouse.toPoint())
        self.wait(0.1)

    def rightClick(self, position: QPointF) -> None:
        self.moveTo(position)
        QCursor.setPos(self.window.mapToGlobal(position.toPoint()))  # Where the menu opens.
        QTest.mouseClick(self.window, Qt.RightButton, pos=self._mouse.toPoint())
        self.wait(0.1)

    def drag(self, start: QPointF, end: QPointF, seconds: float = 0.8) -> None:
        self.moveTo(start)
        self.press()
        self.moveTo(end, seconds)
        self.release()

    def type(self, key: Qt.Key, text: str = "") -> None:
        """Press a key. The GIF shows the text for a moment."""
        self._keyText = text
        QTest.keyClick(self.window, key)
        self.wait(0.7 if text else 0)
        self._keyText = ""

    # Pictures

    def takeScreenshot(self, path: Path, region: QRect | None = None) -> None:
        """Save the window, or a part of it, without the mouse."""
        letTimePass(500)  # The full image is read in the background.
        image = self.window.grabWindow()
        if region:
            scale = image.width() / self.window.width()  # The screenshots are larger.
            image = image.copy(QTransform.fromScale(scale, scale).mapRect(region))
        image.save(str(path))

    def startGif(self, path: Path, region: QRect | None = None) -> None:
        """Record what happens from now on, in the window or in a part of it."""
        ffmpeg = shutil.which("ffmpeg")
        assert ffmpeg, "FFmpeg is needed to write the GIFs."
        self._region = region or QRect(QPoint(0, 0), self.window.size())
        # One palette for the whole GIF, and only what changes in each frame: the file is small.
        self._encoder = subprocess.Popen(
            [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pixel_format", "bgra",
             "-video_size", f"{self._region.width()}x{self._region.height()}",
             "-framerate", str(1000 / FRAME_DURATION), "-i", "-",
             "-vf", "split[a][b];[a]palettegen=stats_mode=diff[p];"
                    "[b][p]paletteuse=dither=none:diff_mode=rectangle", str(path)],
            stdin=subprocess.PIPE)

    def stopGif(self) -> None:
        """Write the GIF, after a pause to see the result."""
        self.wait(1.5)
        encoder, self._encoder = self._encoder, None
        encoder.communicate()
        assert encoder.returncode == 0

    def _drawFrame(self) -> QImage:
        """Return the recorded part of the window, with the mouse and the key."""
        image = self.window.grabWindow().convertToFormat(QImage.Format_RGB32)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.Antialiasing)
        if self._pressed:
            painter.setPen(QPen(QColor("white"), 2))
            painter.setBrush(QColor(255, 255, 255, 70))
            painter.drawEllipse(self._mouse, 14, 14)
        painter.setPen(QPen(QColor("black"), 1.2))
        painter.setBrush(QColor("white"))
        painter.drawPolygon(QPolygonF([self._mouse + QPointF(x, y) for x, y in CURSOR]))
        if self._keyText:
            self._drawKey(painter)
        painter.end()
        return image.copy(self._region)

    def _drawKey(self, painter: QPainter) -> None:
        """Draw the pressed key at the bottom of the image."""
        font = QFont(painter.font())
        font.setPixelSize(20)
        font.setBold(True)
        painter.setFont(font)
        box = QRectF(0, 0, painter.fontMetrics().horizontalAdvance(self._keyText) + 36, 42)
        view = QRectF(self.locate("content", 0, 0), self.locate("content", 1, 1))
        box.moveCenter(QPointF(view.center().x(), view.bottom() - 40))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#17154a"))
        painter.drawRoundedRect(box, 8, 8)
        painter.setPen(QColor("white"))
        painter.drawText(box, Qt.AlignCenter, self._keyText)
