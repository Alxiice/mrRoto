"""Tests of the changes made to the shapes."""
from PySide6.QtCore import QRectF

from rotoLib.editor.shapeEditor import ShapeEditor
from rotoLib.shapes import RotoData


def testNewShapeIsOnTop():
    shapes = ShapeEditor(RotoData())
    before = shapes.data
    shapes.addShape("Rectangle", QRectF(5, 6, 20, 10), 15)
    shapes.addShape("Rectangle", QRectF(0, 0, 1, 1), 15)
    assert [shape.name for shape in shapes.data.shapes] == ["Rectangle 1", "Rectangle 2"]
    added = shapes.data.shapes[0]
    assert (added.operation, added.range, list(added.path.keys)) == ("add", None, [15])
    assert added.outlineAt(15)[:, :2].tolist() == [[5, 6], [25, 6], [25, 16], [5, 16]]
    assert before == RotoData()  # The data that Meshroom has does not change.
