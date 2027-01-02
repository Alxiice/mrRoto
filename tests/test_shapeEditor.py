"""Tests of the changes made to the shapes."""
from dataclasses import replace

import numpy as np
import pytest
from PySide6.QtCore import QPointF, QRectF

from rotoLib.curves import Curve, Key
from rotoLib.editor.display import outlineToSvg
from rotoLib.editor.shapeEditor import ShapeEditor
from rotoLib.shapes import RotoData, fromJson, movePoints, toJson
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


def testMovingInTheListKeepsTheSelectedShape(shapes):
    before = shapes.data
    shapes.moveInList(1, 2)
    assert (names(shapes), shapes.selected) == ("acb", 2)
    shapes.moveInList(2, 0)
    assert (names(shapes), shapes.selected) == ("bac", 0)
    shapes.undo()
    assert (names(shapes), shapes.selected) == ("acb", 2)
    shapes.select(1)
    shapes.undo()  # The selected shape is now c, which also moves.
    assert (names(shapes), shapes.selected) == ("abc", 2)
    assert shapes.data is before
    shapes.redo()
    assert (names(shapes), shapes.selected) == ("acb", 1)
    shapes.select(-1)
    shapes.undo()
    assert (names(shapes), shapes.selected) == ("abc", -1)


def testOrderIsInTheHistoryOnTheDisk(shapes, tmp_path):
    data = shapes.data
    edited = ShapeEditor(data, [10, 15, 20], tmp_path / "history.txt")
    edited.moveInList(0, 2)
    del edited._history  # It releases the file, like a crash.
    reopened = ShapeEditor(data, [10, 15, 20], tmp_path / "history.txt")
    reopened.redo()
    assert names(reopened) == "bca"


@pytest.mark.parametrize("change", [
    lambda shapes: shapes.moveInList(1, 1),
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
    shapes.duplicateSelected()
    shapes.deleteSelected()
    assert shapes.data is before


def testDuplicatingTheSelectedShape(shapes):
    a, b, c = shapes.data.shapes
    shapes.duplicateSelected()
    assert shapes.data.shapes == [a, b, replace(b, name="b 1"), c]
    assert shapes.selected == 2
    shapes.duplicateSelected()
    assert (names(shapes), shapes.selected) == ("abb 1b 2c", 3)
    shapes.move([], QPointF(1, 0), 10, False)
    assert shapes.data.shapes[1] is b  # The copies change alone.
    for _ in range(3):
        shapes.undo()
    assert shapes.data.shapes == [a, b, c]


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
    shapes.selectPoints([0], False)
    shapes.selectPoints([2], True)
    shapes.selectPoints([3], True)
    shapes.selectPoints([3], True)  # Removes it.
    assert shapes.selectedPoints == [0, 2]
    shapes.move([0, 0], QPointF(1, 2), 15, False)
    assert [row[:2] for row in shapes.getPointsAt(15)] == [[1, 2], [9, 0], [10, 11], [0, 9]]
    assert shapes.selectedPoints == [0, 2]
    shapes.undo()
    assert (shapes.getPointsAt(15)[0][:2], shapes.selectedPoints) == ([0, 0], [0, 2])
    shapes.select(1)
    assert shapes.selectedPoints == []


def testSelectingTheTwoPointsOfAnEdge(shapes):
    def findEdge(x, y):
        return shapes.findEdge(QPointF(x, y), 1, 15)

    assert findEdge(4, 4) == {}
    assert findEdge(9.5, 4) == {
        "points": [1, 2], "path": "M9.000 0.000C9.000 0.000 9.000 9.000 9.000 9.000"}
    assert findEdge(0, 4)["points"] == [3, 0]  # The last edge goes back to the first point.
    selected = []
    for points, extend in (([1, 2], False), ([2, 3], True), ([1, 2], True), ([3, 0], False)):
        shapes.selectPoints(points, extend)
        selected.append(shapes.selectedPoints)
    assert selected == [[1, 2], [1, 2, 3], [3], [0, 3]]
    shapes.select(-1)
    assert findEdge(0, 4) == {}


def testPointsBelongToTheSelectedShape(shapes):
    for change in (lambda: shapes.select(0), shapes.deleteSelected, shapes.undo,
                   lambda: shapes.addShape("Rectangle", QRectF(0, 0, 1, 1), 15)):
        shapes.select(1)
        shapes.selectPoints([2], False)
        change()
        assert shapes.selectedPoints == []


def testControlPointsUnderThePointer(shapes):
    def find(x, y):
        return shapes.findControlPoint(QPointF(x, y), 2, 15)

    shapes.addShape("Ellipse", QRectF(0, 0, 100, 100), 15)
    assert (find(50, 1), find(77, 0), find(50, 50)) == ([0, 0], [], [])
    shapes.selectPoints([0], False)  # Its control points are now visible.
    assert (find(50, 1), find(77, 0), find(23, 0)) == ([0, 0], [0, 4], [0, 2])
    shapes.setLastFrame(14)
    assert find(50, 1) == []
    shapes.select(1)
    shapes.selectPoints([0], False)  # A corner: its control points cannot be grabbed.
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
    shapes.selectPoints([1], False)
    shapes.deleteSelected()
    assert [row[:2] for row in shapes.getPointsAt(15)] == [[0, 0], [9, 9], [0, 9]]
    assert (names(shapes), shapes.selected, shapes.selectedPoints) == ("abc", 1, [])
    shapes.selectPoints([0], False)
    shapes.deleteSelected()  # Two points would remain.
    assert (names(shapes), shapes.selected) == ("ac", -1)
    shapes.undo()
    shapes.selectPoints([2], False)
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
    shapes.selectPoints([0], False)
    assert shapes.describePoints(15) == {"hasCorners": False, "hasSmooth": True}
    shapes.removeControlPoints()
    assert smooth() == [1, 2, 3]
    assert shapes.describePoints(15) == {"hasCorners": True, "hasSmooth": False}
    shapes.selectPoints([1], True)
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
                              "points": [[0, 0, 0, 0, 0, 0], [50, 0, -5, -6, 5, 6]],
                              "canClose": False}
    assert shapes.data is before
    draw(50, 50)
    assert shapes.drawing["canClose"]
    assert shapes.closeDrawing(15)
    assert (shapes.drawing, shapes.selected) == ({}, 3)
    assert [row[:2] for row in shapes.getPointsAt(15)] == [[0, 0], [50, 0], [50, 50]]
    shapes.undo()
    assert shapes.data is before


def testUndoReopensABezierShape(shapes):
    before, points = shapes.data, [(0, 0), (50, 0), (50, 50)]
    for x, y in points:
        shapes.drawPoint(QPointF(x, y), 1)
    shapes.curveDrawnPoint(QPointF(5, 6))
    drawn = shapes.drawing
    shapes.closeDrawing(15)
    closed = shapes.data
    shapes.move([], QPointF(1, 1), 15, False)
    shapes.undo()
    assert (shapes.data, shapes.drawing) == (closed, {})
    shapes.undo()
    assert (shapes.data, shapes.drawing) == (before, drawn)
    assert shapes.canRedo
    shapes.redo()  # Closes it again.
    assert (shapes.data, shapes.drawing, shapes.selected) == (closed, {}, 3)
    shapes.undo()
    shapes.undo()
    assert len(shapes.drawing["points"]) == 2
    assert not shapes.canRedo  # It is no longer the shape that was closed.
    shapes.drawPoint(QPointF(60, 60), 1)
    shapes.closeDrawing(15)
    assert [row[:2] for row in shapes.getPointsAt(15)] == [[0, 0], [50, 0], [60, 60]]
    assert (names(shapes), shapes.canRedo) == ("abcBezier 1", False)


def testDrawingABspline(shapes):
    before, points = shapes.data, [[0, 0], [60, 0], [60, 60], [0, 60]]
    for x, y in points:
        shapes.drawPoint(QPointF(x, y), 1, "B-Spline")
        # The curve starts with three points.
        assert (shapes.drawing["path"] != "") == (len(shapes.drawing["points"]) >= 3)
    drawn = shapes.drawing
    assert drawn["points"] == points
    assert shapes.closeDrawing(15)
    closed = shapes.data
    shape = closed.shapes[-1]
    assert (shape.name, shape.kind) == ("B-Spline 1", "bspline")
    assert drawn["path"] == outlineToSvg(shape.getOutlineAt(15))
    shapes.selectPoints([0, 1], False)
    assert shapes.describePoints(15) == {"hasCorners": False, "hasSmooth": False}
    tools = []
    shapes.toolNeeded.connect(tools.append)
    shapes.undo()
    assert (shapes.data, shapes.drawing, tools) == (before, drawn, ["B-Spline"])
    shapes.redo()
    assert shapes.data is closed
    assert fromJson(toJson(closed)).shapes[-1].kind == "bspline"


def testUndoOnlyReopensBezierShapes(shapes):
    shapes.addShape("Ellipse", QRectF(0, 0, 9, 9), 15)
    shapes.rename("Bezier 1: draw")
    for _ in range(2):
        shapes.undo()
        assert shapes.drawing == {}


def testUndoReopensAShapeOfTheHistoryOnTheDisk(shapes, tmp_path):
    def openEditor(data):
        return ShapeEditor(data, [10, 15, 20], tmp_path / "history.txt")

    first = openEditor(shapes.data)
    for x, y in ((0, 0), (50, 0), (50, 50)):
        first.drawPoint(QPointF(x, y), 1)
    first.closeDrawing(15)
    data = first.data
    del first  # Frees the file.
    second = openEditor(data)
    second.undo()
    assert second.data == shapes.data
    assert second.closeDrawing(15)
    assert second.data == data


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
    shapes.selectPoints([0], False)
    shapes.selectPoints([2], True)
    preview = shapes.previewKeyMove(15, 17, 1, 5, 16)
    assert shapes.data.shapes[1] is shape
    assert shapes.moveKey(15, 17, 1, 5) == preview["key"] == 17
    assert keyFrames(shapes) == [1, 17]
    change = shapes.data.shapes[1].path.keys[17].values - before
    assert change[:, 1].tolist() == [5, 0, 5, 0]
    assert not np.delete(change, 1, axis=1).any()
    # The preview is what the change gives.
    assert preview["points"] == shapes.getPointsAt(16)
    assert preview["path"] == outlineToSvg(shapes.data.shapes[1].getOutlineAt(16))
    assert preview["values"] == shapes.getCurveValuesAt(16)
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


@pytest.fixture
def bezierShapes(shapes):
    """The shape b goes to the right from 10 to 20 and stops there, with a bezier key at 14."""
    points = shapes.data.shapes[1].path.keys[1].values
    keys = {frame: Key(movePoints(points, x, 0), "smooth")
            for frame, x in ((10, 0), (14, 40), (20, 40))}
    shape = replace(shapes.data.shapes[1], path=Curve(keys))
    shapes._replaceShape(1, shape, "Test")
    shapes.setInterpolation(14, "bezier")
    return shapes


def getSlopes(shapes, column=0):
    """Return the slopes of the two handles at 14, with one value per point."""
    key = shapes.data.shapes[1].path.keys[14]
    return [handle.slopes[:, column].round(6).tolist() for handle in (key.handleIn, key.handleOut)]


def testHandlesChangeTheSelectedPointsByTheSameSlope(bezierShapes):
    shapes = bezierShapes
    shape = shapes.data.shapes[1]
    assert getSlopes(shapes) == [[4] * 4] * 2
    shapes.selectPoints([1], False)
    shapes.moveHandle(14, True, 0, QPointF(0, 2), True, False, 1)  # One point is now different.
    assert getSlopes(shapes) == [[4] * 4, [4, 5, 4, 4]]
    shapes.selectPoints([2], True)
    preview = shapes.previewHandleMove(14, True, 0, QPointF(2, -5), True, False, 1, 16)
    shapes.moveHandle(14, True, 0, QPointF(2, -5), True, False, 1)
    # The average goes from 9 at 2 frames to 4 at 4 frames, so its slope goes from 4.5 to 1.
    assert getSlopes(shapes) == [[4] * 4, [4, 1.5, 0.5, 4]]
    assert getSlopes(shapes, column=1) == [[0] * 4] * 2
    key = shapes.data.shapes[1].path.keys[14]
    assert (key.handleIn.length, key.handleOut.length) == (pytest.approx(4 / 3), 4)
    assert (key.values == shape.path.keys[14].values).all()
    # The preview is what the change gives.
    assert preview["points"] == shapes.getPointsAt(16)
    assert preview["values"] == shapes.getCurveValuesAt(16)
    assert preview["curves"] == shapes.curves
    shapes.undo()
    shapes.undo()
    assert shapes.data.shapes[1] is shape


def testOppositeHandleTurnsUntilItIsBroken(bezierShapes):
    shapes = bezierShapes  # A ratio of 0 keeps the length of the opposite handle.
    shapes.moveHandle(14, True, 0, QPointF(0, -4), False, False, 0)
    assert getSlopes(shapes) == [[2] * 4] * 2
    shapes.moveHandle(14, False, 0, QPointF(0, -4), True, False, 0)
    assert getSlopes(shapes) == [[5] * 4, [2] * 4]
    shapes.moveHandle(14, False, 0, QPointF(0, 4), False, False, 0)  # They are no longer aligned.
    assert getSlopes(shapes) == [[2] * 4, [2] * 4]
    shapes.moveHandle(14, False, 1, QPointF(0, 4), False, False, 0)
    assert getSlopes(shapes, column=1) == [[-3] * 4] * 2


@pytest.mark.parametrize("isOut, frames, length", [
    (True, 1, 3), (True, 99, 6), (True, -99, 0.01), (False, -1, 7 / 3), (False, -99, 4),
    (False, 99, 0.01)])
def testLengthOfAHandleStopsAtTheKeys(bezierShapes, isOut, frames, length):
    bezierShapes.moveHandle(14, isOut, 0, QPointF(frames, 0), True, False, 1)
    key = bezierShapes.data.shapes[1].path.keys[14]
    lengths = [key.handleIn.length, key.handleOut.length]
    assert lengths[isOut] == pytest.approx(length)
    assert lengths[not isOut] == pytest.approx([4 / 3, 2][not isOut])


@pytest.mark.parametrize("ratio", [0.1, 1])
def testOppositeHandleKeepsItsSizeOnTheScreen(bezierShapes, ratio):
    def getSize():
        handle = bezierShapes.data.shapes[1].path.keys[14].handleIn
        return np.hypot(handle.length, handle.length * handle.slopes[0, 0] * ratio)

    size = getSize()
    for offset in (QPointF(0, 10), QPointF(-1.5, 0), QPointF(1, -30)):
        bezierShapes.moveHandle(14, True, 0, offset, False, False, ratio)
        assert getSize() == pytest.approx(size)
    assert len(set(map(tuple, getSlopes(bezierShapes)))) == 1  # They are still aligned.


@pytest.mark.parametrize("isOut, end, expected", [
    (True, (3, 0.4), (3, 0)), (True, (2, 6), (2.5, 5)), (True, (2, -6), (2.5, -5)),
    (True, (50, 90), (6, 12)), (True, (0.1, 20), (0.01, 20)), (True, (-5, -20), (0.01, -20)),
    (False, (-3, 0.4), (-3, 0)), (False, (-2, 6), (-2.5, 5)), (False, (3, 20), (-0.01, 20))])
def testHandleSnapsToTheAnglesOfTheScreen(bezierShapes, isOut, end, expected):
    """The ends are relative to the key. With a ratio of 0.5, 45 degrees is a slope of 2."""
    side = 1 if isOut else -1

    def getEnd():
        key = bezierShapes.data.shapes[1].path.keys[14]
        handle = key.handleOut if isOut else key.handleIn
        return side * handle.length, side * handle.length * handle.slopes[0, 0]

    x, y = getEnd()
    bezierShapes.moveHandle(14, isOut, 0, QPointF(end[0] - x, end[1] - y), True, True, 0.5)
    assert getEnd() == pytest.approx(expected)


def testFlatHandlesTurnTogetherAgain(bezierShapes):
    shapes = bezierShapes
    shapes.moveHandle(14, True, 0, QPointF(0, 5), True, False, 1)
    for isOut in (True, False):
        key = shapes.data.shapes[1].path.keys[14]
        handle = key.handleOut if isOut else key.handleIn
        side = 1 if isOut else -1
        toFlat = -side * handle.length * handle.slopes[0, 0]
        shapes.moveHandle(14, isOut, 0, QPointF(0, toFlat + 0.1), True, True, 1)
    assert getSlopes(shapes) == [[0] * 4] * 2
    shapes.moveHandle(14, True, 0, QPointF(0, 4), False, False, 1)
    assert getSlopes(shapes) == [[2] * 4] * 2


def testHandlesLongerThanTheDistanceToTheNextKey(bezierShapes):
    shapes = bezierShapes  # A ratio of 0 keeps the length of the opposite handle.
    shapes.moveHandle(14, True, 0, QPointF(99, 0), False, False, 0)
    shapes.moveHandle(14, False, 0, QPointF(-99, 0), False, False, 0)
    shapes.toggleKey(16)  # The outgoing handle is still 6 frames long, but stops there.
    shapes.moveHandle(14, True, 0, QPointF(-1, 0), False, False, 0)
    key = shapes.data.shapes[1].path.keys[14]
    assert (key.handleIn.length, key.handleOut.length) == (4, 1)
    shapes.toggleKey(12)
    shapes.moveHandle(14, True, 0, QPointF(0, 1), False, False, 0)
    assert shapes.data.shapes[1].path.keys[14].handleIn.length == 4  # Only the slope changes.


def testHandlesOfABspline(bezierShapes):
    shapes = bezierShapes
    shape = shapes.data.shapes[1]
    keys = {frame: Key(key.values[:, :2], "bezier") for frame, key in shape.path.keys.items()}
    shapes._replaceShape(1, replace(shape, kind="bspline", path=Curve(keys)), "Test")
    shapes.moveHandle(14, True, 0, QPointF(0, 2), False, False, 1)
    assert getSlopes(shapes) == [[5] * 4] * 2
    assert getSlopes(shapes, column=1) == [[0] * 4] * 2


def testAHandleThatDoesNotMoveIsNotInTheHistory(bezierShapes):
    before = bezierShapes.data
    bezierShapes.moveHandle(14, True, 0, QPointF(0, 0), False, False, 1)
    assert bezierShapes.data is before
    bezierShapes.moveHandle(14, True, 0, QPointF(99, 1), False, False, 1)
    atLimit = bezierShapes.data
    bezierShapes.moveHandle(14, True, 0, QPointF(3, 0), False, False, 1)
    assert bezierShapes.data is atLimit


def testMovedHandleIsInTheHistoryOnTheDisk(bezierShapes, tmp_path):
    before = fromJson(toJson(bezierShapes.data))
    edited = ShapeEditor(before, [10, 15, 20], tmp_path / "history.txt")
    edited.select(1)
    edited.moveHandle(14, True, 0, QPointF(1, 2), False, False, 1)
    saved = toJson(edited.data)
    del edited._history  # It releases the file, like a crash.
    reopened = ShapeEditor(before, [10, 15, 20], tmp_path / "history.txt")
    reopened.redo()
    assert toJson(reopened.data) == saved != toJson(before)
    # The shapes of the node are found in the history, although their numbers were rounded.
    assert not ShapeEditor(fromJson(saved), [10, 15, 20], tmp_path / "copy.txt").canUndo
    assert reopened.data == fromJson(saved)


def testPreviewOfAnInactiveShapeHasNoOutline(shapes):
    shapes.setLastFrame(15)
    shapes.toggleKey(12)
    preview = shapes.previewKeyMove(12, 13, 0, 1, 18)
    assert (preview["path"], preview["points"]) == ("", [])
    assert len(preview["curves"]) == 3


def testFeatherHasItsOwnKeys(shapes):
    path = shapes.data.shapes[1].path
    shapes.setFeather(20, 15)
    assert [shapes.getFeatherAt(frame) for frame in (10, 15, 20)] == [20] * 3  # The first one.
    shapes.setFeather(10, 20)
    assert shapes.getFeatherAt(17) == pytest.approx(16)
    shapes.moveKey(20, 19, 2, 5)
    assert [key["frame"] for key in shapes.featherKeys] == [15, 19]
    assert shapes.getCurveValuesAt(19)[2] == 15
    shapes.moveKey(19, 19, 2, -50)
    assert shapes.getFeatherAt(19) == 0
    shapes.toggleKey(15, 2)
    shapes.toggleKey(19, 2)  # The only key stays.
    assert [key["frame"] for key in shapes.featherKeys] == [19]
    assert shapes.data.shapes[1].path is path


def testFeatherCanStartAtZero(shapes):
    shapes.toggleKey(10, 2)
    shapes.setFeather(8, 18)
    assert shapes.getFeatherAt(14) == pytest.approx(4)


def testSameFeatherIsNotInTheHistory(shapes):
    shapes.setFeather(0, 15)
    assert not shapes.canUndo


def testFeatherKeyDraggedBelowZeroIsNotInTheHistory(shapes):
    shapes.toggleKey(10, 2)
    before = shapes.data
    shapes.moveKey(10, 10, 2, -5)
    assert shapes.data is before


def testFeatherOfTheCurvesCanGoBelowZero(shapes):
    """It is the value that the graph draws, but the mask has no feather there."""
    for frame, feather in ((1, 20), (10, 0), (30, 20)):
        shapes.setFeather(feather, frame)
        shapes.setInterpolation(frame, "smooth", 2)
    shapes.toggleKey(20, 2)
    shapes.moveKey(20, 20, 2, -100)
    shapes.setInterpolation(20, "smooth", 2)
    assert shapes.getCurveValuesAt(15)[2] < 0 == shapes.getFeatherAt(15)


def testPreviewsOfTheFeatherAreWhatTheChangesGive(shapes):
    preview = shapes.previewFeather(20, 15)
    assert shapes.getFeatherAt(15) == 0
    shapes.setFeather(20, 15)
    assert (preview["feather"], preview["points"]) == (20, shapes.getPointsAt(15))
    shapes.setFeather(10, 20)
    shapes.setInterpolation(15, "bezier", 2)
    move = (15, True, 2, QPointF(1, 6), False, False, 1)
    preview = shapes.previewHandleMove(*move, 17)
    shapes.moveHandle(*move)
    assert preview["values"] == shapes.getCurveValuesAt(17)
    assert preview["feather"] == shapes.getFeatherAt(17) > 17
    assert preview["curves"] == shapes.curves


def testEachChangeHasAName(shapes):
    b = "b: "
    for change, name in (
            (lambda: shapes.setOperation("subtract"), b + "set to subtract"),
            (lambda: shapes.setEnabled(0, False), "a: turn off"),
            (lambda: shapes.moveInList(1, 2), b + "move up in the list"),
            (lambda: shapes.moveInList(2, 1), b + "move down in the list"),
            (lambda: shapes.setUseIncomingMask(False), "Incoming mask: turn off"),
            (lambda: shapes.setAllFrames(False), b + "frames 10 to 20"),
            (lambda: shapes.setLastFrame(15), b + "frames 10 to 15"),
            (lambda: shapes.setAllFrames(True), b + "all frames"),
            (lambda: shapes.move([], QPointF(1, 0), 10, False), b + "move at 10"),
            (lambda: shapes.toggleKey(15), b + "set a key at 15"),
            (lambda: shapes.setInterpolation(15, "smooth"), b + "smooth key at 15"),
            (lambda: shapes.moveKey(15, 15, 0, 1), b + "change the key at 15"),
            (lambda: shapes.moveKey(15, 16, 0, 1), b + "move the key at 15 to 16"),
            (lambda: shapes.moveKey(16, 15, 0, 1), b + "move the key at 16 to 15"),
            (lambda: shapes.setInterpolation(15, "bezier"), b + "bezier key at 15"),
            (lambda: shapes.moveHandle(15, False, 0, QPointF(0, 1), False, False, 1),
             b + "move a handle at 15"),
            (lambda: shapes.toggleKey(15), b + "delete the key at 15"),
            (lambda: shapes.setFeather(2.5, 10), b + "feather 2.5 at 10"),
            (lambda: shapes.toggleKey(15, 2), b + "set a feather key at 15"),
            (lambda: shapes.setInterpolation(15, "bezier", 2), b + "bezier feather key at 15"),
            (lambda: shapes.moveHandle(15, False, 2, QPointF(0, 1), False, False, 1),
             b + "move a feather handle at 15"),
            (lambda: shapes.moveKey(15, 16, 2, 1), b + "move the feather key at 15 to 16"),
            (lambda: shapes.toggleKey(16, 2), b + "delete the feather key at 16"),
            (lambda: shapes.addPointAt(QPointF(5, 0), 2, 10), b + "add a point"),
            (lambda: shapes.move([1, 0], QPointF(0, 1), 10, False), b + "move points at 10"),
            (lambda: shapes.move([1, 4], QPointF(0, 1), 10, False), b + "curve a point at 10"),
            (lambda: shapes.removeControlPoints(), b + "remove control points"),
            (lambda: shapes.addControlPoints(10), b + "add control points"),
            (lambda: shapes.deleteSelected(), b + "delete points"),
            (lambda: shapes.rename("arm"), b + "rename to arm"),
            (lambda: shapes.duplicateSelected(), "arm: duplicate"),
            (lambda: shapes.deleteSelected(), "arm 1: delete"),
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
    shapes.selectPoints([0], False)
    shapes.goToChange(rectangle)
    assert shapes.selectedPoints == []


def testCurvesAreThoseOfTheSelectedPoints(shapes):
    def keyValues():
        return [[value for _, value in curve["keys"]] for curve in shapes.curves[:2]]

    shapes.move([], QPointF(10, 20), 15, False)
    assert keyValues() == [[4.5, 14.5], [4.5, 24.5]]
    assert shapes.getCurveValuesAt(8) == pytest.approx([9.5, 14.5, 0])
    shapes.selectPoints([0], False)
    assert keyValues() == [[0, 10], [0, 20]]
    shapes.selectPoints([1], True)
    assert keyValues() == [[4.5, 14.5], [0, 20]]
    assert shapes.getCurveValuesAt(8) == pytest.approx([9.5, 10, 0])
    shapes.select(-1)
    assert (shapes.curves, shapes.getCurveValuesAt(8)) == ([], [])
