"""Draw the test sequence: a sailboat passes a lighthouse, and the camera follows it.

    python tools/pictures/scene.py

This writes the images and the masks again in examples/sailboat.
The masks have two mistakes to fix: the sail is missing for a few frames, and the lighthouse is
kept.
A balloon crosses the sky, to show how a shape follows a motion.
"""
import math
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QTransform

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "sailboat"
SIZE = QSize(1920, 1080)
FRAMES = range(1001, 1031)
FRAMES_WITHOUT_SAIL = range(1011, 1021)
CAMERA_TRAVEL = 300  # How far the camera goes to the right, in pixels at the distance of the boat.

Part = tuple[str, QPainterPath]  # A color and an outline.


def getTime(frame: int) -> float:
    """Return the time of a frame, from 0 at the first one to 1 at the last one."""
    return (frame - FRAMES[0]) / (len(FRAMES) - 1)


def getCameraShift(frame: int, closeness: float) -> float:
    """Return how far the camera moves something in the image. The closeness of the boat is 1."""
    return -CAMERA_TRAVEL * closeness * getTime(frame)


def getBalloonCenter(frame: int) -> QPointF:
    """Return the position of the balloon, which starts and stops slowly and goes up and down."""
    time = getTime(frame)
    return QPointF(1420 + 300 * (1 - math.cos(math.pi * time)) / 2,
                   330 - 170 * math.sin(math.pi * time))


def getLighthouseTransform(frame: int) -> QTransform:
    """Return where the lighthouse is. It only moves because of the camera."""
    return QTransform.fromTranslate(430 + getCameraShift(frame, 0.5), 740)


def getBoatTransform(frame: int) -> QTransform:
    """Return where the boat is. It is faster than the camera, and rocks on the waves."""
    time = getTime(frame)
    x = 860 + 500 * time + getCameraShift(frame, 1)
    y = 850 + 12 * math.cos(2 * math.pi * time)
    return QTransform.fromTranslate(x, y).rotate(5 * math.sin(2 * math.pi * time))


def makeOutline(start: tuple[float, float], *steps: tuple[float, ...]) -> QPainterPath:
    """Return a closed outline. A step has 2 numbers for a line, and 6 for a curve."""
    outline = QPainterPath(QPointF(*start))
    for step in steps:
        if len(step) == 2:
            outline.lineTo(*step)
        else:
            outline.cubicTo(*step)
    outline.closeSubpath()
    return outline


def makeBox(x: float, y: float, width: float, height: float) -> QPainterPath:
    """Return the outline of a rectangle."""
    return makeOutline((x, y), (x + width, y), (x + width, y + height), (x, y + height))


def getLighthouseParts() -> list[Part]:
    """Return the lighthouse, around the middle of its base."""
    return [
        ("#f4efe6", makeOutline((-60, 0), (-44, -400), (44, -400), (60, 0))),
        ("#3d6b80", makeOutline((-47, -320), (47, -320), (50, -240), (-50, -240))),
        ("#3d6b80", makeOutline((-54, -160), (54, -160), (57, -80), (-57, -80))),
        ("#ffe6a3", makeBox(-30, -478, 60, 66)),
        ("#39424e", makeBox(-58, -414, 116, 16)),
        ("#39424e", makeOutline((-42, -476), (0, -528), (42, -476))),
    ]


def getBoatParts(hasSail: bool) -> list[Part]:
    """Return the boat, around the middle of its waterline."""
    parts = [
        ("#6b4a35", makeBox(-7, -540, 14, 480)),
        ("#e9c46a", makeOutline((-16, -490), (-60, -340, -130, -210, -215, -120),
                                (-150, -100, -80, -100, -16, -115))),
        ("#2b4a5e", makeOutline((-235, -70), (-80, -50, 90, -50, 260, -85),
                                (235, 0, 190, 50, 150, 60), (-150, 60),
                                (-200, 40, -225, -10, -235, -70))),
    ]
    if hasSail:
        parts.append(("#f7efe0", makeOutline((14, -530), (120, -420, 230, -260, 235, -125),
                                             (160, -105, 80, -105, 14, -115))))
    return parts


def drawParts(painter: QPainter, parts: list[Part], transform: QTransform,
              maskColor: str = "") -> None:
    """Draw something in its place, with its colors or with the one of the mask."""
    painter.save()
    painter.setTransform(transform, True)
    for color, outline in parts:
        painter.fillPath(outline, QColor(maskColor or color))
    painter.restore()


def drawBackground(painter: QPainter, frame: int) -> None:
    """Draw the sky, the hills far away, the sea and the rock of the lighthouse."""
    for top, color in ((0, "#8db6cc"), (300, "#a9c9d3"), (520, "#cfdcd4")):
        painter.fillRect(QRectF(0, top, SIZE.width(), SIZE.height() - top), QColor(color))
    for center, width, height, closeness, color in ((250, 900, 110, 0.1, "#a9c3bd"),
                                                    (1750, 1100, 150, 0.1, "#a9c3bd"),
                                                    (1150, 800, 80, 0.2, "#8fb0a8")):
        painter.setBrush(QColor(color))
        painter.drawEllipse(QPointF(center + getCameraShift(frame, closeness), 710),
                            width / 2, height)
    drawWave(painter, frame, 700, 5, 90, 0.4, "#5d93a8")
    rock = makeOutline((-230, 60), (-180, -40, -90, -10, 0, -18), (100, -25, 190, 0, 240, 60))
    drawParts(painter, [("#5b6168", rock)], getLighthouseTransform(frame))


def drawBalloon(painter: QPainter, center: QPointF) -> None:
    """Draw a hot air balloon."""
    painter.setBrush(QColor("#7a5c45"))
    painter.drawRect(QRectF(center.x() - 16, center.y() + 92, 32, 26))
    painter.setBrush(QColor("#f0c04a"))
    painter.drawEllipse(center, 74, 82)
    painter.setBrush(QColor("#fdf3dc"))
    painter.drawEllipse(center, 28, 82)


def drawWave(painter: QPainter, frame: int, y: float, height: float, length: float,
             closeness: float, color: str) -> None:
    """Draw the sea from a line of waves to the bottom of the image."""
    shift = getCameraShift(frame, closeness)
    tops = [(x, y + height * math.sin((x - shift) / length))
            for x in range(0, SIZE.width() + 1, 10)]
    outline = makeOutline((0, SIZE.height()), *tops, (SIZE.width(), SIZE.height()))
    painter.fillPath(outline, QColor(color))


def drawFrontWaves(painter: QPainter, frame: int, maskColor: str = "") -> None:
    """Draw the waves in front of the boat."""
    drawWave(painter, frame, 850, 12, 110, 1.2, maskColor or "#3f7891")
    drawWave(painter, frame, 950, 16, 150, 2, maskColor or "#2f627b")


def newPainter(image: QImage) -> QPainter:
    """Return a painter with smooth edges and no outlines."""
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    return painter


def drawPlate(frame: int) -> QImage:
    """Return the image of one frame."""
    image = QImage(SIZE, QImage.Format_RGB888)
    painter = newPainter(image)
    drawBackground(painter, frame)
    drawBalloon(painter, getBalloonCenter(frame))
    drawParts(painter, getLighthouseParts(), getLighthouseTransform(frame))
    drawParts(painter, getBoatParts(hasSail=True), getBoatTransform(frame))
    drawFrontWaves(painter, frame)
    painter.end()
    return image


def drawMask(frame: int) -> QImage:
    """Return the mask of one frame, with its mistakes."""
    image = QImage(SIZE, QImage.Format_Grayscale8)
    image.fill(Qt.black)
    painter = newPainter(image)
    drawParts(painter, getLighthouseParts(), getLighthouseTransform(frame), "white")
    drawParts(painter, getBoatParts(frame not in FRAMES_WITHOUT_SAIL), getBoatTransform(frame),
              "white")
    drawFrontWaves(painter, frame, "black")
    painter.end()
    return image


def reduceColors(image: QImage) -> QImage:
    """Return the image with its 256 most frequent colors. Its file is half as large."""
    image = image.convertToFormat(QImage.Format_RGB32)
    colors, counts = np.unique(np.frombuffer(image.constBits(), np.uint32), return_counts=True)
    palette = colors[np.argsort(counts)[-256:]].tolist()
    return image.convertToFormat(QImage.Format_Indexed8, palette, Qt.ThresholdDither)


def saveImage(image: QImage, path: Path) -> None:
    """Write a PNG file, as small as possible."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if not image.save(str(path), "PNG", 0):  # 0 is the strongest compression, without loss.
        raise OSError(f"Cannot write '{path}'.")


def writeSequence(folder: Path) -> None:
    """Write the images and the masks, in two folders."""
    for frame in FRAMES:
        name = f"sailboat.{frame}.png"
        saveImage(reduceColors(drawPlate(frame)), folder / "images" / name)
        # One bit per pixel is enough: the masks are black and white.
        mask = drawMask(frame).convertToFormat(QImage.Format_Mono, Qt.ThresholdDither)
        saveImage(mask, folder / "masks" / name)


if __name__ == "__main__":
    writeSequence(EXAMPLE)
