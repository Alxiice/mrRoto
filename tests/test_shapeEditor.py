"""Tests of the changes made to the shapes."""
from dataclasses import replace

import pytest
from PySide6.QtCore import QPointF, QRectF

from rotoLib.editor.display import outlineToSvg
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
    assert b.name == "b"  # The history still needs the previous shape.
    shapes.setEnabled(2, False)
    assert [shape.enabled for shape in shapes.data.shapes] == [True, True, False]
    assert shapes.selected == 1


def testEachChangeIsUndone(shapes):
    states = [shapes.data]
    for change in (lambda: shapes.rename("lamp"), lambda: shapes.setUseIncomingMask(False),
                   shapes.deleteSelected, lambda: shapes.setEnabled(0, False)):
        change()
        states.append(shapes.data)
    for state in reversed(states[:-1]):
        shapes.undo()
        assert shapes.data is state
    assert not shapes.canUndo
    for state in states[1:]:
        shapes.redo()
        assert shapes.data is state
    assert not shapes.canRedo


@pytest.mark.parametrize("change", [
    lambda shapes: shapes.rename("b"),
    lambda shapes: shapes.rename("  "),
    lambda shapes: shapes.setOperation("add"),
    lambda shapes: shapes.setEnabled(1, True),
    lambda shapes: shapes.setAllFrames(True),
    lambda shapes: shapes.setInterpolation(1, "smooth"),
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


def testUndoSelectsTheShapeThatChanges(shapes):
    shapes.deleteSelected()
    assert (names(shapes), shapes.selected) == ("ac", -1)
    shapes.undo()
    assert (names(shapes), shapes.selected) == ("abc", 1)
    shapes.setEnabled(2, False)
    shapes.undo()
    assert shapes.selected == 2
    shapes.deleteSelected()
    shapes.undo()
    shapes.redo()
    assert (names(shapes), shapes.selected) == ("ab", -1)


def testRedoOfADeletionSelectsNothing(shapes):
    shapes.deleteSelected()  # In the middle: the next shape takes its place in the list.
    shapes.undo()
    shapes.redo()
    assert (names(shapes), shapes.selected) == ("ac", -1)


def testUndoOfANewShapeSelectsNothing(shapes):
    shapes.addShape("Rectangle", QRectF(0, 0, 1, 1), 15)
    shapes.undo()
    assert (names(shapes), shapes.selected) == ("abc", -1)


def testSettingsSentToQml(shapes):
    shapes.setFirstFrame(15)
    assert shapes.items[1] == {"name": "b", "operation": "add", "enabled": True,
                               "allFrames": False, "firstFrame": 15, "lastFrame": 20}
    assert (shapes.items[0]["allFrames"], shapes.items[0]["firstFrame"]) == (True, 10)


def testNewShapeIsOnTopAndSelected(shapes):
    shapes.addShape("Rectangle", QRectF(5, 6, 20, 10), 15)
    shapes.addShape("Ellipse", QRectF(5, 6, 20, 10), 15)
    shapes.addShape("Rectangle", QRectF(0, 0, 1, 1), 15)
    assert [shape.name for shape in shapes.data.shapes[3:]] == [
        "Rectangle 1", "Ellipse 1", "Rectangle 2"]
    assert shapes.selected == 5
    added = shapes.data.shapes[3]
    assert (added.operation, added.range, list(added.path.keys)) == ("add", None, [15])
    assert added.getOutlineAt(15)[:, :2].tolist() == [[5, 6], [25, 6], [25, 16], [5, 16]]


def testDeletedNameIsFreeAgain(shapes):
    for _ in range(3):
        shapes.addShape("Rectangle", QRectF(0, 0, 1, 1), 15)
    shapes.select(4)
    shapes.deleteSelected()
    shapes.addShape("Rectangle", QRectF(0, 0, 1, 1), 15)
    assert shapes.data.shapes[-1].name == "Rectangle 2"


def testClickSelectsTheShapeOnTop(shapes):
    shapes.addShape("Ellipse", QRectF(0, 0, 20, 20), 15)
    ellipse = shapes.selected

    def selectAt(x, y, frame=15):
        shapes.selectAt(QPointF(x, y), frame)
        return shapes.selected

    assert selectAt(8, 8) == ellipse
    assert selectAt(1, 1) == 2  # In the corner, outside of the ellipse.
    assert selectAt(30, 30) == -1
    shapes.setEnabled(ellipse, False)
    assert selectAt(8, 8) == 2


def testMovingIsUndone(shapes):
    before = shapes.data
    a, _, c = before.shapes
    shapes.moveSelected(QPointF(10, 5), 20)
    assert (shapes.data.shapes[0], shapes.data.shapes[2]) == (a, c)
    assert shapes.data.shapes[1].getOutlineAt(20)[0, :2].tolist() == [10, 5]
    shapes.undo()
    assert shapes.data is before
    assert before.shapes[1].getOutlineAt(20)[0, :2].tolist() == [0, 0]


def testPreviewIsTheOutlineAfterTheMove(shapes):
    before = shapes.data
    preview = shapes.previewMove(QPointF(3, 4), 15)
    assert shapes.data is before
    shapes.moveSelected(QPointF(3, 4), 15)
    assert preview == outlineToSvg(shapes.data.shapes[1].getOutlineAt(15))


def testSelectedShapeIsFoundBelowTheOthers(shapes):
    assert shapes.isSelectedUnder(QPointF(5, 5), 15)
    assert not shapes.isSelectedUnder(QPointF(30, 30), 15)
    shapes.setEnabled(1, False)
    assert not shapes.isSelectedUnder(QPointF(5, 5), 15)


def keyFrames(shapes):
    """Return the frames of the keys that QML shows."""
    return [key["frame"] for key in shapes.keys]


def testMovingSetsAKeyAtTheFrame(shapes):
    def corner(frame):
        return shapes.data.shapes[1].getOutlineAt(frame)[0, 0]

    assert keyFrames(shapes) == [1]
    shapes.moveSelected(QPointF(20, 0), 21)
    assert keyFrames(shapes) == [1, 21]
    assert [corner(1), corner(11), corner(21)] == pytest.approx([0, 10, 20])
    shapes.moveSelected(QPointF(5, 0), 21)
    assert (keyFrames(shapes), corner(21)) == ([1, 21], 25)
    shapes.select(-1)
    assert keyFrames(shapes) == []


def testKeyIsSetAndDeleted(shapes):
    shapes.moveSelected(QPointF(20, 0), 21)
    shapes.toggleKey(11)
    assert keyFrames(shapes) == [1, 11, 21]
    assert shapes.data.shapes[1].getOutlineAt(11)[0, 0] == pytest.approx(10)
    shapes.toggleKey(21)
    shapes.toggleKey(1)
    before = shapes.data
    shapes.toggleKey(11)  # The only one left.
    shapes.select(-1)
    shapes.toggleKey(15)
    assert shapes.data is before
    assert list(before.shapes[1].path.keys) == [11]


def testInterpolationIsUndone(shapes):
    before = shapes.data
    shapes.setInterpolation(1, "constant")
    assert shapes.keys == [{"frame": 1, "interpolation": "constant"}]
    shapes.undo()
    assert shapes.data is before
    assert shapes.keys == [{"frame": 1, "interpolation": "smooth"}]
