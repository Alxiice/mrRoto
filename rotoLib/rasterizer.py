"""Draw the shapes in the mask of an image."""
from math import ceil
from typing import NamedTuple

import numpy as np
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QTransform

from rotoLib.shapes import RotoData, Shape


class Output(NamedTuple):
    """The settings of the node that change the values of the masks."""
    isSoft: bool = False  # Keep the grays and the feather, instead of only black and white.
    isInverted: bool = False


SOFT = Output(isSoft=True)  # What the editor always shows, whatever the settings of the node.


def drawMask(data: RotoData, frame: int, incoming: np.ndarray,
             scale: tuple[float, float] = (1, 1), output: Output = Output()) -> np.ndarray:
    """Return the mask of a frame, from 0 to 1: the incoming mask, changed by the shapes.

    The scale is the width and the height of the incoming mask, divided by those of the image.
    """
    if not data.useIncomingMask:
        incoming = np.zeros_like(incoming)
    shapes = [shape for shape in data.shapes if shape.isActive(frame)]
    mask = np.clip(incoming, 0, 1)
    if shapes:
        # The feather is centred on the outline, so a binary mask does not need it.
        mask = _drawShapes(shapes, frame, mask, scale, hasFeather=output.isSoft)
    if not output.isSoft:
        mask = mask >= 0.5
    mask = mask.astype(np.float32)
    return 1 - mask if output.isInverted else mask


def _drawShapes(shapes: list[Shape], frame: int, incoming: np.ndarray,
                scale: tuple[float, float], hasFeather: bool) -> np.ndarray:
    """Return the incoming mask with the shapes painted over it, in order."""
    height, width = incoming.shape
    image, pixels = _makeImage(width, height)
    pixels[:] = incoming * 255 + 0.5
    for shape in shapes:
        path = QTransform.fromScale(*scale).map(toPath(shape.getOutlineAt(frame)))
        feather = shape.getFeatherAt(frame) * scale[0] if hasFeather else 0
        # White over the mask adds the shape, and black removes it.
        color = Qt.white if shape.operation == "add" else Qt.black
        if feather > 0:
            _fillWithFeather(pixels, path, feather, QColor(color).value())
        else:
            _fill(image, path, color)
    return pixels / np.float32(255)


def _makeImage(width: int, height: int) -> tuple[QImage, np.ndarray]:
    """Return a black image for Qt, and its pixels, which share the same memory."""
    image = QImage(width, height, QImage.Format_Grayscale8)
    image.fill(0)
    return image, np.frombuffer(image.bits(), np.uint8).reshape(height, -1)[:, :width]


def _fill(image: QImage, path: QPainterPath, color: Qt.GlobalColor) -> None:
    """Paint the inside of a path."""
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.fillPath(path, QColor(color))
    painter.end()


def _fillWithFeather(pixels: np.ndarray, path: QPainterPath, feather: float, value: int) -> None:
    """Paint the inside of a path with a soft edge: a ramp, centred on the outline.

    The feather is the width of the ramp, in pixels.
    """
    import cv2
    height, width = pixels.shape
    margin = ceil(feather / 2) + 1
    # Only what the ramp can reach, as the distances are slow. It goes past the edges of the image,
    # because an outline that is just outside also changes what is inside.
    area = (path.boundingRect().toAlignedRect().adjusted(-margin, -margin, margin, margin)
            & QRect(-margin, -margin, width + 2 * margin, height + 2 * margin))
    visible = area & QRect(0, 0, width, height)
    if visible.isEmpty():
        return
    image, coverage = _makeImage(area.width(), area.height())
    _fill(image, path.translated(-area.x(), -area.y()), Qt.white)

    # The distance from each pixel to the outline, positive inside. OpenCV gives the one to the
    # closest pixel of the other side, which is half a pixel further.
    inside = (coverage >= 128).astype(np.uint8)
    toOutside, toInside = (cv2.distanceTransform(side, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
                           for side in (inside, 1 - inside))
    distances = toOutside - toInside + np.float32(0.5) - inside
    # On the outline itself, the antialiasing is more exact.
    edge = (coverage > 0) & (coverage < 255)
    distances[edge] = coverage[edge] / np.float32(255) - 0.5

    left, top = visible.x() - area.x(), visible.y() - area.y()
    ramp = np.clip(distances[top:top + visible.height(), left:left + visible.width()]
                   / max(feather, 1) + 0.5, 0, 1)
    changed = pixels[visible.y():visible.y() + visible.height(),
                     visible.x():visible.x() + visible.width()]
    changed[:] = changed + ramp * (np.float32(value) - changed) + 0.5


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
