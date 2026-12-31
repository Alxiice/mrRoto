"""The shapes being edited, and the changes that the user makes to them."""
from dataclasses import replace
from itertools import count

from PySide6.QtCore import QObject, QRectF, QSize, Signal, Slot

from rotoLib.curves import Curve, Key
from rotoLib.editor.display import outlineToSvg
from rotoLib.shapes import Shape, makeRectangle

# What draws each tool in a box. The result is an ordinary bezier shape.
BOX_TOOLS = {"Rectangle": makeRectangle}


class ShapeEditor(QObject):
    """Holds the shapes, and adds those that the user draws in QML."""

    dataChanged = Signal()

    def __init__(self, data):
        super().__init__()
        self.data = data  # The RotoData to show and to save. A change makes a new one.

    @Slot(str, QRectF, result=str)
    def previewShape(self, tool, box):
        """Return the outline that a tool draws in a box, as an SVG path."""
        return outlineToSvg(BOX_TOOLS[tool](*box.getCoords()))

    @Slot(QSize, int)
    def addTestShapes(self, imageSize, frame):
        """Add 20 rectangles in a grid of 5 x 4 over the image, in one change."""
        width, height = imageSize.width() / 5, imageSize.height() / 4
        shapes = list(self.data.shapes)
        for index in range(20):
            row, column = divmod(index, 5)
            left, top = column * width, row * height
            points = makeRectangle(left, top, left + width / 2, top + height / 2)
            shapes.append(Shape(f"Test {index + 1}", Curve({frame: Key(points)})))
        self._change(replace(self.data, shapes=shapes))

    @Slot(str, QRectF, int)
    def addShape(self, tool, box, frame):
        """Add the shape that a tool draws in a box, with a key at this frame."""
        path = Curve({frame: Key(BOX_TOOLS[tool](*box.getCoords()))})
        shapes = [*self.data.shapes, Shape(self._findName(tool), path)]
        self._change(replace(self.data, shapes=shapes))

    def _findName(self, tool):
        """Return the first name that is free: Rectangle 1, Rectangle 2..."""
        names = {shape.name for shape in self.data.shapes}
        return next(name for number in count(1) if (name := f"{tool} {number}") not in names)

    def _change(self, data):
        """Show new data."""
        self.data = data
        self.dataChanged.emit()
