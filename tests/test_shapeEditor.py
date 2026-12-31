"""Tests of the changes made to the shapes."""
from dataclasses import replace

import pytest
from PySide6.QtCore import QRectF

from rotoLib.editor.shapeEditor import ShapeEditor
from rotoLib.shapes import RotoData
from test_rasterizer import makeBox


@pytest.fixture
def shapes():
    """The shapes a, b and c on the frames 10 to 20, with b selected."""
    data = RotoData(shapes=[replace(makeBox(0, 0, 9, 9), name=name) for name in "abc"])
    shapes = ShapeEditor(data, [10, 15, 20])
    shapes.select(1)
    return shapes


def names(shapes):
    return "".join(shape.name for shape in shapes.data.shapes)


def testSettingsChangeOnlyTheSelectedShape(shapes):
    a, b, c = shapes.data.shapes
    shapes.setOperation("subtract")
    shapes.rename(" lamp ")
    assert shapes.data.shapes == [a, replace(b, name="lamp", operation="subtract"), c]
    assert b.name == "b"  # A change makes a copy.
    shapes.setEnabled(2, False)
    assert [shape.enabled for shape in shapes.data.shapes] == [True, True, False]
    assert shapes.selected == 1


@pytest.mark.parametrize("change", [
    lambda shapes: shapes.rename("b"),
    lambda shapes: shapes.rename("  "),
    lambda shapes: shapes.setOperation("add"),
    lambda shapes: shapes.setEnabled(1, True),
    lambda shapes: shapes.setAllFrames(True),
])
def testNothingToChangeKeepsTheSameData(shapes, change):
    before = shapes.data
    change(shapes)
    assert shapes.data is before


def testWithoutASelectionTheSettingsDoNothing(shapes):
    before = shapes.data
    shapes.select(-1)
    shapes.rename("lamp")
    shapes.setFirstFrame(12)
    shapes.setLastFrame(12)
    shapes.deleteSelected()
    assert shapes.data is before


def testDeletingTheSelectedShape(shapes):
    shapes.deleteSelected()
    assert (names(shapes), shapes.selected) == ("ac", -1)


def testRangeStartsWithTheWholeSequenceAndStaysInOrder(shapes):
    def frameRange():
        return shapes.data.shapes[1].range

    shapes.setAllFrames(False)
    assert frameRange() == (10, 20)
    shapes.setFirstFrame(12)
    shapes.setLastFrame(15)
    assert frameRange() == (12, 15)
    shapes.setFirstFrame(18)
    assert frameRange() == (18, 18)
    shapes.setLastFrame(11)
    assert frameRange() == (11, 11)
    shapes.setAllFrames(True)
    assert frameRange() is None
    shapes.setLastFrame(15)
    assert frameRange() == (10, 15)


def testSettingsSentToQml(shapes):
    shapes.setFirstFrame(15)
    assert shapes.items[1] == {"name": "b", "operation": "add", "enabled": True,
                               "allFrames": False, "firstFrame": 15, "lastFrame": 20}
    assert (shapes.items[0]["allFrames"], shapes.items[0]["firstFrame"]) == (True, 10)


def testNewShapeIsOnTopAndSelected(shapes):
    shapes.addShape("Rectangle", QRectF(5, 6, 20, 10), 15)
    shapes.addShape("Rectangle", QRectF(0, 0, 1, 1), 15)
    assert [shape.name for shape in shapes.data.shapes[3:]] == ["Rectangle 1", "Rectangle 2"]
    assert shapes.selected == 4
    added = shapes.data.shapes[3]
    assert (added.operation, added.range, list(added.path.keys)) == ("add", None, [15])
    assert added.outlineAt(15)[:, :2].tolist() == [[5, 6], [25, 6], [25, 16], [5, 16]]


def testDeletedNameIsFreeAgain(shapes):
    for _ in range(3):
        shapes.addShape("Rectangle", QRectF(0, 0, 1, 1), 15)
    shapes.select(4)
    shapes.deleteSelected()
    shapes.addShape("Rectangle", QRectF(0, 0, 1, 1), 15)
    assert shapes.data.shapes[-1].name == "Rectangle 2"
