"""Tests of the changes made to the shapes."""
from dataclasses import replace

import numpy as np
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
    lambda shapes: shapes.setInterpolation(1, "linear"),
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
    shapes.move([], QPointF(10, 5), 20, False)
    assert (shapes.data.shapes[0], shapes.data.shapes[2]) == (a, c)
    assert shapes.data.shapes[1].getOutlineAt(20)[0, :2].tolist() == [10, 5]
    shapes.undo()
    assert shapes.data is before
    assert before.shapes[1].getOutlineAt(20)[0, :2].tolist() == [0, 0]


def testPreviewIsTheOutlineAfterTheMove(shapes):
    before = shapes.data
    preview = shapes.previewMove([], QPointF(3, 4), 15, False)
    assert shapes.data is before
    shapes.move([], QPointF(3, 4), 15, False)
    assert preview["path"] == outlineToSvg(shapes.data.shapes[1].getOutlineAt(15))
    assert preview["points"] == shapes.getPointsAt(15)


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
    shapes.move([], QPointF(20, 0), 21, False)
    assert keyFrames(shapes) == [1, 21]
    assert [corner(1), corner(11), corner(21)] == pytest.approx([0, 10, 20])
    shapes.move([], QPointF(5, 0), 21, False)
    assert (keyFrames(shapes), corner(21)) == ([1, 21], 25)
    shapes.select(-1)
    assert keyFrames(shapes) == []


def testKeyIsSetAndDeleted(shapes):
    shapes.move([], QPointF(20, 0), 21, False)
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
    assert shapes.keys == [{"frame": 1, "interpolation": "linear"}]


def testOnlyTheSelectedPointsMove(shapes):
    shapes.selectPoint(0, False)
    shapes.selectPoint(2, True)
    shapes.selectPoint(3, True)
    shapes.selectPoint(3, True)  # Removes it.
    assert shapes.selectedPoints == [0, 2]
    shapes.move([0, 0], QPointF(1, 2), 15, False)
    assert [row[:2] for row in shapes.getPointsAt(15)] == [[1, 2], [9, 0], [10, 11], [0, 9]]
    assert shapes.selectedPoints == [0, 2]
    shapes.undo()
    assert (shapes.getPointsAt(15)[0][:2], shapes.selectedPoints) == ([0, 0], [0, 2])
    shapes.select(1)
    assert shapes.selectedPoints == []


def testPointsBelongToTheSelectedShape(shapes):
    for change in (lambda: shapes.select(0), shapes.deleteSelected, shapes.undo,
                   lambda: shapes.addShape("Rectangle", QRectF(0, 0, 1, 1), 15)):
        shapes.select(1)
        shapes.selectPoint(2, False)
        change()
        assert shapes.selectedPoints == []


def testControlPointsUnderThePointer(shapes):
    def find(x, y):
        return shapes.findControlPoint(QPointF(x, y), 2, 15)

    shapes.addShape("Ellipse", QRectF(0, 0, 100, 100), 15)
    assert (find(50, 1), find(77, 0), find(50, 50)) == ([0, 0], [], [])
    shapes.selectPoint(0, False)  # Its control points are now visible.
    assert (find(50, 1), find(77, 0), find(23, 0)) == ([0, 0], [0, 4], [0, 2])
    shapes.setLastFrame(14)
    assert find(50, 1) == []
    shapes.select(1)
    shapes.selectPoint(0, False)  # A corner: its control points cannot be grabbed.
    assert find(0, 0) == [0, 0]
    shapes.select(-1)
    assert find(0, 0) == []


def testMovingAControlPoint(shapes):
    shapes.addShape("Ellipse", QRectF(0, 0, 100, 100), 15)
    before = shapes.getPointsAt(15)
    shapes.move([0, 4], QPointF(0, 5), 15, True)
    after = shapes.getPointsAt(15)
    assert after[0] == [*before[0][:5], 5]
    assert after[1:] == before[1:]


def testDeletingPoints(shapes):
    shapes.selectPoint(1, False)
    shapes.deleteSelected()
    assert [row[:2] for row in shapes.getPointsAt(15)] == [[0, 0], [9, 9], [0, 9]]
    assert (names(shapes), shapes.selected, shapes.selectedPoints) == ("abc", 1, [])
    shapes.selectPoint(0, False)
    shapes.deleteSelected()  # Two points would remain.
    assert (names(shapes), shapes.selected) == ("ac", -1)
    shapes.undo()
    shapes.selectPoint(2, False)
    shapes.undo()
    assert (len(shapes.getPointsAt(15)), shapes.selectedPoints) == (4, [])


def testAddingAPointOnTheOutline(shapes):
    before = shapes.data
    shapes.addPointAt(QPointF(4, 3), 2, 15)  # Too far.
    assert shapes.data is before
    shapes.addPointAt(QPointF(-1, 3), 2, 15)
    assert [row[:2] for row in shapes.getPointsAt(15)][-1] == pytest.approx([0, 3], abs=0.01)
    assert (len(shapes.getPointsAt(15)), shapes.selectedPoints) == (5, [4])
    assert shapes.keys[0]["frame"] == 1
    shapes.select(-1)
    before = shapes.data
    shapes.addPointAt(QPointF(0, 3), 2, 15)
    assert shapes.data is before


def testControlPointsOfTheSelectedPoints(shapes):
    def smooth():
        return [index for index, row in enumerate(shapes.getPointsAt(15)) if any(row[2:])]

    shapes.addShape("Ellipse", QRectF(0, 0, 100, 100), 15)
    ellipse = shapes.getPointsAt(15)
    shapes.selectPoint(0, False)
    assert shapes.describePoints(15) == {"hasCorners": False, "hasSmooth": True}
    shapes.removeControlPoints()
    assert smooth() == [1, 2, 3]
    assert shapes.describePoints(15) == {"hasCorners": True, "hasSmooth": False}
    shapes.selectPoint(1, True)
    assert shapes.describePoints(15) == {"hasCorners": True, "hasSmooth": True}
    shapes.addControlPoints(15)
    assert smooth() == [0, 1, 2, 3]
    assert shapes.getPointsAt(15)[1] == ellipse[1]  # It was already smooth.


def testDrawingABezierShape(shapes):
    def draw(x, y):
        shapes.drawPoint(QPointF(x, y), 1)

    def isOnFirstPoint(x, y):
        return shapes.isOnFirstPoint(QPointF(x, y), 1)

    before = shapes.data
    draw(0, 0)
    assert not isOnFirstPoint(0, 0)  # It can still be curved.
    draw(0.5, 0)  # On the last point: this adds nothing.
    draw(50, 0)
    assert (isOnFirstPoint(0, 0.5), isOnFirstPoint(0, 2)) == (True, False)
    assert (shapes.selected, shapes.canUndo) == (-1, True)
    shapes.curveDrawnPoint(QPointF(5, 6))
    assert not shapes.closeDrawing(15)  # Too small.
    assert shapes.drawing == {"path": "M0.000 0.000C0.000 0.000 45.000 -6.000 50.000 0.000",
                              "points": [[0, 0, 0, 0, 0, 0], [50, 0, -5, -6, 5, 6]]}
    assert shapes.data is before
    draw(50, 50)
    assert shapes.closeDrawing(15)
    assert (shapes.drawing, shapes.selected) == ({}, 3)
    assert [row[:2] for row in shapes.getPointsAt(15)] == [[0, 0], [50, 0], [50, 50]]
    shapes.undo()
    assert shapes.data is before


def testNoRedoWhileDrawing(shapes):
    shapes.deleteSelected()
    shapes.undo()
    assert shapes.canRedo
    shapes.drawPoint(QPointF(0, 0), 1)
    assert not shapes.canRedo
    shapes.cancelDrawing()
    assert shapes.canRedo and not shapes.canUndo


def testMovingAKeyChangesItsFrameAndTheSelectedPoints(shapes):
    shapes.move([], QPointF(10, 0), 15, False)
    shape = shapes.data.shapes[1]
    before = shape.path.keys[15].values
    shapes.selectPoint(0, False)
    shapes.selectPoint(2, True)
    preview = shapes.previewKeyMove(15, 17, 1, 5, 16)
    assert shapes.data.shapes[1] is shape
    assert shapes.moveKey(15, 17, 1, 5) == preview["key"] == 17
    assert keyFrames(shapes) == [1, 17]
    change = shapes.data.shapes[1].path.keys[17].values - before
    assert change[:, 1].tolist() == [5, 0, 5, 0]
    assert not np.delete(change, 1, axis=1).any()
    # The preview is what the change gives, except for the mask.
    assert preview["points"] == shapes.getPointsAt(16)
    assert preview["path"] == outlineToSvg(shapes.data.shapes[1].getOutlineAt(16))
    assert preview["position"] == shapes.getAveragePositionAt(16)
    assert preview["curves"] == shapes.curves
    shapes.undo()
    assert shapes.data.shapes[1] is shape


def testMovingAKeyWithoutPointsMovesTheWholeShape(shapes):
    before = shapes.data.shapes[1].path.keys[1].values
    shapes.moveKey(1, 1, 0, -3)
    change = shapes.data.shapes[1].path.keys[1].values - before
    assert change[:, 0].tolist() == [-3] * 4 and not change[:, 1:].any()


def testMovedKeyIsInTheHistoryOnTheDisk(shapes, tmp_path):
    before = shapes.data
    edited = ShapeEditor(before, [10, 15, 20], tmp_path / "history.txt")
    edited.select(1)
    edited.moveKey(1, 3, 0, 2.5)
    del edited._history  # It releases the file, like a crash.
    reopened = ShapeEditor(before, [10, 15, 20], tmp_path / "history.txt")
    reopened.redo()
    assert reopened.data.shapes[1].path.keys[3].values[0, 0] == 2.5


def testMovedKeyKeepsItsInterpolation(shapes):
    shapes.setInterpolation(1, "constant")
    shapes.moveKey(1, 3, 0, 0)
    assert shapes.keys == [{"frame": 3, "interpolation": "constant"}]


@pytest.mark.parametrize("key, newKey, expected", [
    (12, 11, 11), (12, 5, 10), (12, 15, 14), (12, 99, 14),  # Between 9 and 15.
    (15, 99, 20), (9, 3, 9), (9, 11, 11)])  # The sequence goes from 10 to 20.
def testKeyStaysBetweenItsNeighboursAndInTheSequence(shapes, key, newKey, expected):
    for frame in (9, 12, 15):
        shapes.toggleKey(frame)
    shapes.toggleKey(1)
    assert shapes.moveKey(key, newKey, 0, 0) == expected
    assert expected in keyFrames(shapes) and len(keyFrames(shapes)) == 3


def testPreviewOfAnInactiveShapeHasNoOutline(shapes):
    shapes.setLastFrame(15)
    shapes.toggleKey(12)
    preview = shapes.previewKeyMove(12, 13, 0, 1, 18)
    assert (preview["path"], preview["points"]) == ("", [])
    assert len(preview["curves"]) == 2


def testEachChangeHasAName(shapes):
    b = "b: "
    for change, name in (
            (lambda: shapes.setOperation("subtract"), b + "set to subtract"),
            (lambda: shapes.setEnabled(0, False), "a: turn off"),
            (lambda: shapes.setUseIncomingMask(False), "Incoming mask: turn off"),
            (lambda: shapes.setAllFrames(False), b + "frames 10 to 20"),
            (lambda: shapes.setLastFrame(15), b + "frames 10 to 15"),
            (lambda: shapes.setAllFrames(True), b + "all frames"),
            (lambda: shapes.move([], QPointF(1, 0), 10, False), b + "move at 10"),
            (lambda: shapes.toggleKey(15), b + "set a key at 15"),
            (lambda: shapes.setInterpolation(15, "smooth"), b + "smooth key at 15"),
            (lambda: shapes.toggleKey(15), b + "delete the key at 15"),
            (lambda: shapes.addPointAt(QPointF(5, 0), 2, 10), b + "add a point"),
            (lambda: shapes.move([1, 0], QPointF(0, 1), 10, False), b + "move points at 10"),
            (lambda: shapes.move([1, 4], QPointF(0, 1), 10, False), b + "curve a point at 10"),
            (lambda: shapes.removeControlPoints(), b + "remove control points"),
            (lambda: shapes.addControlPoints(10), b + "add control points"),
            (lambda: shapes.deleteSelected(), b + "delete points"),
            (lambda: shapes.rename("arm"), b + "rename to arm"),
            (lambda: shapes.deleteSelected(), "arm: delete"),
            (lambda: shapes.addShape("Ellipse", QRectF(0, 0, 9, 9), 10), "Ellipse 1: draw")):
        count = len(shapes.historyNames)
        change()
        assert shapes.historyNames[count:] == [name]


def testGoingToAChangeOfTheHistory(shapes):
    states = [shapes.data]
    for name in ("arm", "leg", "head"):
        shapes.rename(name)
        states.append(shapes.data)
    shapes.drawPoint(QPointF(0, 0), 1)
    shapes.goToChange(1)
    assert shapes.data is states[1] and shapes.historyIndex == 1
    assert shapes.drawing == {}
    assert shapes.selected == 1  # The shape that changed.
    shapes.goToChange(3)
    assert shapes.data is states[3] and not shapes.canRedo


def testGoingToAChangeForgetsTheSelectedPoints(shapes):
    shapes.addShape("Rectangle", QRectF(0, 0, 9, 9), 10)
    rectangle = shapes.historyIndex
    shapes.deleteSelected()
    shapes.addShape("Ellipse", QRectF(0, 0, 9, 9), 10)  # At the same place in the list.
    shapes.selectPoint(0, False)
    shapes.goToChange(rectangle)
    assert shapes.selectedPoints == []


def testCurvesAreThoseOfTheSelectedPoints(shapes):
    def keyValues():
        return [[value for _, value in curve["keys"]] for curve in shapes.curves]

    shapes.move([], QPointF(10, 20), 15, False)
    assert keyValues() == [[4.5, 14.5], [4.5, 24.5]]
    assert shapes.getAveragePositionAt(8) == pytest.approx([9.5, 14.5])
    shapes.selectPoint(0, False)
    assert keyValues() == [[0, 10], [0, 20]]
    shapes.selectPoint(1, True)
    assert keyValues() == [[4.5, 14.5], [0, 20]]
    assert shapes.getAveragePositionAt(8) == pytest.approx([9.5, 10])
    shapes.select(-1)
    assert (shapes.curves, shapes.getAveragePositionAt(8)) == ([], [])
