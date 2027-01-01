"""The sequence shown in the pictures: a statue raises its arm, next to a lamp post.

Its masks have two mistakes to fix: the arm is missing for a few frames, and the lamp post is kept.
A balloon crosses the sky, to show how a shape follows a motion.
"""
import math
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QPolygonF

from rotoLib.sequence import View

SIZE = QSize(1920, 1080)
FRAMES = range(1001, 1031)
FRAMES_WITHOUT_ARM = range(1011, 1021)
SHOULDER = QPointF(1010, 440)


def getArmAngle(frame: int) -> float:
    """Return the angle of the arm in radians. 0 is horizontal."""
    return math.radians(70 * (frame - FRAMES[0]) / (len(FRAMES) - 1))


def getBalloonCenter(frame: int) -> QPointF:
    """Return the position of the balloon, which starts and stops slowly and goes up and down."""
    time = (frame - FRAMES[0]) / (len(FRAMES) - 1)
    return QPointF(1420 + 300 * (1 - math.cos(math.pi * time)) / 2,
                   330 - 170 * math.sin(math.pi * time))


def drawBackground(painter: QPainter) -> None:
    """Draw the sky, the hills and the ground."""
    for top, color in ((0, "#8db6cc"), (300, "#a9c9d3"), (560, "#cfdcd4")):
        painter.fillRect(QRectF(0, top, SIZE.width(), SIZE.height() - top), QColor(color))
    for center, width, color in ((350, 1500, "#87a99a"), (1550, 1700, "#769b8b")):
        painter.setBrush(QColor(color))
        painter.drawEllipse(QPointF(center, 960), width / 2, 300)
    painter.fillRect(QRectF(0, 880, SIZE.width(), 200), QColor("#5d7f6a"))
    painter.fillRect(QRectF(0, 1000, SIZE.width(), 80), QColor("#c9bda4"))


def drawBalloon(painter: QPainter, center: QPointF) -> None:
    """Draw a hot air balloon."""
    painter.setBrush(QColor("#7a5c45"))
    painter.drawRect(QRectF(center.x() - 16, center.y() + 92, 32, 26))
    painter.setBrush(QColor("#f0c04a"))
    painter.drawEllipse(center, 74, 82)
    painter.setBrush(QColor("#fdf3dc"))
    painter.drawEllipse(center, 28, 82)


def drawLamp(painter: QPainter, post: str, glass: str) -> None:
    """Draw the lamp post, on the left of the statue."""
    painter.setBrush(QColor(post))
    for box in (QRectF(450, 330, 22, 600), QRectF(428, 900, 66, 40), QRectF(416, 200, 90, 18)):
        painter.drawRect(box)
    painter.setBrush(QColor(glass))
    painter.drawPolygon(QPolygonF([QPointF(424, 218), QPointF(498, 218), QPointF(484, 330),
                                   QPointF(438, 330)]))


def drawStatue(painter: QPainter, light: str, dark: str, armAngle: float | None) -> None:
    """Draw the statue on its pedestal. Without an angle, its raised arm is missing."""
    painter.setBrush(QColor(dark))
    painter.drawRect(QRectF(800, 810, 320, 40))
    painter.setBrush(QColor(light))
    painter.drawRect(QRectF(830, 850, 260, 130))
    # The body, and the other arm on the hip.
    body = QPainterPath(QPointF(900, 385))
    body.cubicTo(960, 360, 1000, 375, 1040, 420)
    body.cubicTo(1060, 560, 1030, 610, 1080, 810)
    body.lineTo(840, 810)
    body.cubicTo(890, 620, 850, 560, 860, 430)
    body.closeSubpath()
    painter.drawPath(body)
    painter.drawEllipse(QRectF(895, 225, 115, 140))
    painter.drawRect(QRectF(925, 340, 56, 60))
    painter.setPen(QPen(QColor(dark), 46, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    painter.setBrush(Qt.NoBrush)
    painter.drawPolyline([QPointF(880, 440), QPointF(795, 560), QPointF(880, 640)])
    if armAngle is not None:
        hand = SHOULDER + QPointF(math.cos(armAngle), -math.sin(armAngle)) * 300
        painter.setPen(QPen(QColor(light), 62, Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(SHOULDER, hand)
    painter.setPen(Qt.NoPen)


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
    drawBackground(painter)
    drawBalloon(painter, getBalloonCenter(frame))
    drawLamp(painter, "#39424e", "#ffe6a3")
    drawStatue(painter, "#e4e0d6", "#c2bdb0", getArmAngle(frame))
    painter.end()
    return image


def drawMask(frame: int) -> QImage:
    """Return the mask of one frame, with its mistakes."""
    image = QImage(SIZE, QImage.Format_Grayscale8)
    image.fill(Qt.black)
    painter = newPainter(image)
    drawLamp(painter, "white", "white")
    drawStatue(painter, "white", "white",
               None if frame in FRAMES_WITHOUT_ARM else getArmAngle(frame))
    painter.end()
    return image


def writeSequence(folder: Path) -> list[View]:
    """Write the images, and the masks in a `masks` folder. Return the views."""
    (folder / "masks").mkdir(parents=True, exist_ok=True)
    views = []
    for frame in FRAMES:
        path = folder / f"statue.{frame}.png"
        drawPlate(frame).save(str(path))
        drawMask(frame).save(str(folder / "masks" / path.name))
        views.append(View(frame, frame, path, SIZE.width(), SIZE.height()))
    return views
