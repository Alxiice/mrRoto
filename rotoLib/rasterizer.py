"""Draw the shapes in the mask of an image."""
from typing import NamedTuple

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath

from rotoLib.shapes import RotoData, Shape


class Output(NamedTuple):
    """The settings of the node that change the values of the masks."""
    isSoft: bool = False  # Keep the grays, instead of only black and white.
    isInverted: bool = False


def drawMask(data: RotoData, frame: int, incoming: np.ndarray,
             scale: tuple[float, float] = (1, 1), output: Output = Output()) -> np.ndarray:
    """Return the mask of a frame, from 0 to 1: the incoming mask, changed by the shapes.

    The scale is the width and the height of the incoming mask, divided by those of the image.
    """
    if not data.useIncomingMask:
        incoming = np.zeros_like(incoming)
    shapes = [shape for shape in data.shapes if shape.isActive(frame)]
    mask = _drawShapes(shapes, frame, incoming, scale) if shapes else np.clip(incoming, 0, 1)
    if not output.isSoft:
        mask = mask >= 0.5
    mask = mask.astype(np.float32)
    return 1 - mask if output.isInverted else mask


def _drawShapes(shapes: list[Shape], frame: int, incoming: np.ndarray,
                scale: tuple[float, float]) -> np.ndarray:
    """Return the incoming mask with the shapes painted over it, in order."""
    height, width = incoming.shape
    image = QImage(width, height, QImage.Format_Grayscale8)
    pixels = np.frombuffer(image.bits(), np.uint8).reshape(height, -1)[:, :width]
    pixels[:] = np.clip(incoming, 0, 1) * 255 + 0.5
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.scale(*scale)
    for shape in shapes:
        # White over the mask adds the shape, and black removes it.
        color = Qt.white if shape.operation == "add" else Qt.black
        painter.fillPath(toPath(shape.getOutlineAt(frame)), QColor(color))
    painter.end()
    return pixels / np.float32(255)


def toPath(outline: np.ndarray) -> QPainterPath:
    """Return the Qt path of a closed outline, given by its bezier points."""
    points = outline[:, :2]
    path = QPainterPath()
    path.setFillRule(Qt.WindingFill)  # No hole where the outline crosses itself.
    path.moveTo(*points[0])
    for index in range(len(points)):
        following = (index + 1) % len(points)
        path.cubicTo(*(points[index] + outline[index, 4:]),
                     *(points[following] + outline[following, 2:4]), *points[following])
    path.closeSubpath()
    return path
