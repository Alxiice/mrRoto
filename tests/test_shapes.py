"""Tests of the shapes and their JSON."""
import json
from dataclasses import replace
from math import inf

import numpy as np
import pytest

from rotoLib.curves import BEZIER, CONSTANT, LINEAR, SMOOTH, Curve, Handle, Key
from rotoLib.shapes import (RotoData, Shape, bsplineToBezier, findChangedFrames, findOnOutline,
                            fromJson, makeEllipse, makeRectangle, moveControlPoint, movePoints,
                            toJson)

TRIANGLE = np.array([[0.0, 0.0], [90.0, 0.0], [0.0, 60.0]])


def makeShape(**settings):
    """Return a bezier triangle that moves 100 pixels to the right in 10 frames."""
    start = np.hstack([TRIANGLE, np.zeros((3, 4))])
    end = start + [100, 0, 0, 0, 0, 0]
    return Shape("triangle", Curve({0: Key(start, LINEAR), 10: Key(end, LINEAR)}), **settings)


def makeContent():
    """Return the JSON content of a valid shape, to break it in the tests."""
    return json.loads(toJson(RotoData(shapes=[makeShape()])))


def drawSide(outline, index, positions):
    """Return positions along one side of an outline."""
    start, end = outline[index], outline[(index + 1) % len(outline)]
    t = np.reshape(positions, (-1, 1))
    return ((1 - t) ** 3 * start[:2] + 3 * (1 - t) ** 2 * t * (start[:2] + start[4:])
            + 3 * (1 - t) * t ** 2 * (end[:2] + end[2:4]) + t ** 3 * end[:2])


def testJsonKeepsEverything():
    slopes = np.full((3, 6), 1.5)
    shape = makeShape(operation="subtract", enabled=False, range=(2, 8))
    shape.path.keys[10] = Key(shape.path.keys[10].values, BEZIER, Handle(2.5, slopes))
    shape.feather = Curve({4: Key(np.array([[12.5]]))})
    bspline = Shape("spline", Curve({-5: Key(TRIANGLE)}), kind="bspline")
    text = toJson(RotoData(useIncomingMask=False, shapes=[shape, bspline]))

    data = fromJson(text)
    assert toJson(data) == text
    assert data.useIncomingMask is False
    assert [s.name for s in data.shapes] == ["triangle", "spline"]
    assert data.shapes[0].range == (2, 8)
    handleIn = data.shapes[0].path.keys[10].handleIn
    assert handleIn and handleIn.length == 2.5
    assert data.shapes[0].path.keys[10].handleOut is None
    assert data.shapes[1].path.keys[-5].values == pytest.approx(TRIANGLE)


def testEmptyTextGivesNoShapes():
    assert fromJson("") == RotoData(useIncomingMask=True, shapes=[])
    assert toJson(fromJson("")) == ""


def testIgnoredIncomingMaskIsSavedWithoutShapes():
    assert fromJson(toJson(RotoData(useIncomingMask=False))).useIncomingMask is False


@pytest.mark.parametrize("change, message", [
    (lambda content: content.update(version=2), "version 2"),
    (lambda content: content.pop("shapes"), "'shapes' is missing"),
    (lambda content: content["shapes"][0].update(kind="brush"), "'brush' is not one of"),
    (lambda content: content["shapes"][0].update(operation="blur"), "'blur' is not one of"),
    (lambda content: content["shapes"][0].update(path={}), "at least one key"),
    (lambda content: content["shapes"][0]["path"]["0"]["values"].pop(), "rows of 6 numbers"),
    (lambda content: content["shapes"][0].update(range=5), "Invalid shapes"),
])
def testInvalidContentIsRefused(change, message):
    content = makeContent()
    change(content)
    with pytest.raises(ValueError, match=message):
        fromJson(json.dumps(content))


@pytest.mark.parametrize("text", ["not json", "[]", "3", '{"version": 1, "shapes": [4]}'])
def testOtherTextIsRefused(text):
    with pytest.raises(ValueError, match="Invalid shapes"):
        fromJson(text)


def testRangeAndCheckboxDecideTheActiveFrames():
    assert makeShape().isActive(1000)
    ranged = makeShape(range=(5, 7))
    assert [ranged.isActive(frame) for frame in (4, 5, 7, 8)] == [False, True, True, False]
    assert not makeShape(enabled=False).isActive(5)


def testOutlineFollowsTheKeys():
    assert makeShape().getOutlineAt(5)[:, :2] == pytest.approx(TRIANGLE + [50, 0])


def testBsplineIsDrawnExactlyByItsBezier():
    points = np.random.default_rng(0).uniform(0, 100, (7, 2))
    outline = bsplineToBezier(points)
    for index in range(7):
        # The four points that shape this part of the B-spline, and their standard weights.
        a, b, c, d = points[[index - 1, index, (index + 1) % 7, (index + 2) % 7]]
        for t in np.linspace(0, 1, 5):
            expected = ((1 - t) ** 3 * a + (3 * t ** 3 - 6 * t ** 2 + 4) * b
                        + (-3 * t ** 3 + 3 * t ** 2 + 3 * t + 1) * c + t ** 3 * d) / 6
            assert drawSide(outline, index, t)[0] == pytest.approx(expected)


def makeCurvedShape():
    """Return a shape of five random points, with a bezier key between two smooth ones."""
    random = np.random.default_rng(1)

    def values():
        return random.uniform(-50, 50, (5, 6))

    middle = Key(values(), BEZIER, Handle(3, values()), Handle(4, values()))
    return Shape("curved", Curve({0: Key(values(), SMOOTH), 10: middle,
                                  20: Key(values(), SMOOTH)}))


@pytest.mark.parametrize("index", [0, 2, 4])  # 4 is the side that closes the shape.
def testAddingAPointKeepsTheOutlineAtEveryFrame(index):
    original = makeCurvedShape()
    split = original.copyAndAddPoint(index, 0.3)
    positions = np.linspace(0, 1, 6)
    for frame in (0, 4, 10, 13, 20):
        before, after = original.getOutlineAt(frame), split.getOutlineAt(frame)
        assert len(after) == 6
        assert drawSide(after, index, positions) == pytest.approx(
            drawSide(before, index, 0.3 * positions))
        assert drawSide(after, index + 1, positions) == pytest.approx(
            drawSide(before, index, 0.3 + 0.7 * positions))


def testAddingAPointToABspline():
    shape = Shape("spline", Curve({0: Key(TRIANGLE), 9: Key(TRIANGLE + 5)}), kind="bspline")
    added = shape.copyAndAddPoint(2, 0.5)  # Between the last point and the first one.
    assert added.path.keys[0].values[3] == pytest.approx([0, 30])
    assert added.path.keys[9].values[3] == pytest.approx([5, 35])


def testDeletingPointsChangesAllTheKeys():
    original = makeCurvedShape()
    shape = original.copyAndDeletePoints([1, 3])
    for frame in (0, 4, 10, 13, 20):
        assert shape.getOutlineAt(frame) == pytest.approx(original.getOutlineAt(frame)[[0, 2, 4]])


def testControlPointsAreAddedAndRemovedInAllTheKeys():
    original = makeCurvedShape()
    corners = original.copyAndRemoveControlPoints([1, 3])
    smooth = corners.copyAndAddControlPoints([1])
    for frame in (0, 4, 10, 13, 20):
        before, after = original.getOutlineAt(frame), corners.getOutlineAt(frame)
        assert (after[[1, 3], 2:] == 0).all()
        assert after[:, :2] == pytest.approx(before[:, :2])
        assert after[[0, 2, 4]] == pytest.approx(before[[0, 2, 4]])
        tangent = (before[2, :2] - before[0, :2]) / 6
        assert smooth.getOutlineAt(frame)[1, 2:] == pytest.approx([*-tangent, *tangent])
        assert smooth.getOutlineAt(frame)[2:] == pytest.approx(after[2:])


def testClosestPositionOnTheOutline():
    outline = makeEllipse(0, 0, 2000, 1000)
    for index, position in ((0, 0.123), (3, 0.777)):
        x, y = drawSide(outline, index, position)[0]
        found = findOnOutline(outline, x, y)
        assert found == (index, pytest.approx(position), pytest.approx(0, abs=1e-6))
    assert findOnOutline(outline, 1000, -30) == (0, 0, 30)


def testClosestSideOfAThinShape():
    pole = Shape("pole", Curve({0: Key(makeRectangle(0, 0, 6, 2000))})).copyAndAddPoint(1, 0.4)
    for y in range(200, 1800, 7):
        index, _, distance = findOnOutline(pole.getOutlineAt(0), 0, y)
        assert (index, distance) == (4, pytest.approx(0, abs=1e-6))


def testThreePointsAlwaysRemain():
    shape = makeCurvedShape()
    with pytest.raises(ValueError, match="at least 3 points"):
        shape.copyAndDeletePoints([0, 1, 2])


@pytest.mark.parametrize("size", [6, 2])  # A bezier shape, and a B-spline.
def testMovingPointsKeepsTheirTangents(size):
    points = np.arange(3.0 * size).reshape(3, size)
    moved = movePoints(points, 10, 20)
    assert (moved[:, :2] == points[:, :2] + [10, 20]).all()
    assert (moved[:, 2:] == points[:, 2:]).all()
    assert points[0, 0] == 0


def testOnlySomePointsMove():
    moved = movePoints(np.zeros((4, 6)), 1, 2, [0, 3])
    assert moved[:, :2].tolist() == [[1, 2], [0, 0], [0, 0], [1, 2]]


@pytest.mark.parametrize("opposite, alone, expected", [
    ((-20, 0), False, (0, -20)),  # A smooth point: the opposite one turns, with its own length.
    ((-20, 1), False, (0, -20.025)),  # Nearly smooth.
    ((-20, 0), True, (-20, 0)),
    ((-20, 9), False, (-20, 9)),  # An angle.
    ((-20, 2), False, (-20, 2)),  # A small angle.
    ((0, 0), False, (0, 0)),
])
def testMovingAControlPoint(opposite, alone, expected):
    points = np.zeros((3, 6))
    points[1] = [5, 5, *opposite, 10, 0]
    moved = moveControlPoint(points, 1, 4, -10, 7, alone)
    assert moved[1] == pytest.approx([5, 5, *expected, 0, 7], abs=0.001)
    assert (moved[[0, 2]] == 0).all()
    swapped = moveControlPoint(points[:, [0, 1, 4, 5, 2, 3]], 1, 2, -10, 7, alone)
    assert (swapped[:, [0, 1, 4, 5, 2, 3]] == moved).all()
    assert points[1, 4] == 10


def testControlPointOnItsPoint():
    points = np.zeros((3, 6))
    points[1] = [5, 5, -20, 0, 10, 0]
    assert moveControlPoint(points, 1, 4, -10, 0)[1].tolist() == [5, 5, -20, 0, 0, 0]


def testKeysAreSetAndDeletedInACopy():
    shape = makeShape()
    points = shape.getOutlineAt(5) + 1
    smooth = shape.copyAndSetInterpolation(10, SMOOTH)
    keyed = smooth.copyAndSetKey(5, points).copyAndSetKey(10, points)
    assert [keyed.path.keys[frame].interpolation for frame in (0, 5, 10)] == [
        LINEAR, LINEAR, SMOOTH]  # A new key is linear. The other ones do not change.
    assert (keyed.getOutlineAt(5) == points).all() and (keyed.getOutlineAt(10) == points).all()
    assert list(keyed.copyAndDeleteKey(5).path.keys) == [0, 10]
    assert list(shape.path.keys) == [0, 10]
    assert shape.getOutlineAt(10)[0, 0] == 100


def testKeyMovesInACopy():
    shape = makeCurvedShape()
    key = shape.path.keys[10]
    moved = shape.copyAndMoveKey(10, 12, key.values + 1)
    assert sorted(moved.path.keys) == [0, 12, 20] and sorted(shape.path.keys) == [0, 10, 20]
    assert moved.path.keys[12] == replace(key, values=key.values + 1)


def testInterpolationOfAKeyChangesInACopy():
    shape = makeShape()
    assert shape.copyAndSetInterpolation(0, CONSTANT).getOutlineAt(9)[0, 0] == 0
    assert shape.getOutlineAt(9)[0, 0] == pytest.approx(90)


def getMotion(shape):
    """Return the points of the shape at many frames, from its first key to its last one."""
    frames = np.linspace(min(shape.path.keys), max(shape.path.keys), 41)
    return np.array([shape.path.getValueAt(frame) for frame in frames])


@pytest.mark.parametrize("interpolation", [LINEAR, SMOOTH, BEZIER])
@pytest.mark.parametrize("frame", [0, 10, 20])
def testChoosingBezierKeepsTheMotion(interpolation, frame):
    shape = makeCurvedShape()
    key = Key(shape.path.keys[frame].values, interpolation)
    shape = replace(shape, path=Curve(shape.path.keys | {frame: key}))
    changed = shape.copyAndSetInterpolation(frame, BEZIER)
    assert getMotion(changed) == pytest.approx(getMotion(shape))
    # The handles are now those of the key: they no longer follow the other keys.
    handles = changed.path.getHandles(frame)
    moved = changed.copyAndSetKey(20 if frame < 20 else 10, np.zeros((5, 6)))
    assert moved.path.getHandles(frame) == handles
    # Another interpolation forgets them, as Bezier must start again from the present curve.
    key = changed.copyAndSetInterpolation(frame, SMOOTH).path.keys[frame]
    assert (key.handleIn, key.handleOut) == (None, None)


def testMovingAHandle():
    shape = makeCurvedShape()
    key, motion = shape.path.keys[10], getMotion(shape)
    assert key.handleIn and key.handleOut
    changes = np.arange(30.0).reshape(5, 6)
    moved = shape.copyAndMoveHandle(10, True, 5, changes, oppositeLength=2)
    assert moved.path.keys[10] == replace(
        key, handleIn=Handle(2, key.handleIn.slopes + changes),
        handleOut=Handle(5, key.handleOut.slopes + changes))
    alone = shape.copyAndMoveHandle(10, False, 5, changes, oppositeLength=None)
    assert alone.path.keys[10] == replace(key, handleIn=Handle(5, key.handleIn.slopes + changes))
    assert getMotion(alone)[20:] == pytest.approx(motion[20:])  # After the key.
    assert shape.path.keys[10] is key and (getMotion(shape) == motion).all()


@pytest.mark.parametrize("frame, isOut", [(0, True), (10, True), (10, False), (20, False)])
def testHandleOfAKeyWithoutStoredHandles(frame, isOut):
    """It behaves like a smooth key, and the first move starts from there."""
    shape = makeCurvedShape()
    keys = {frame: Key(key.values, BEZIER) for frame, key in shape.path.keys.items()}
    shape = replace(shape, path=Curve(keys))
    present = shape.path.getHandles(frame)[isOut]
    assert present
    moved = shape.copyAndMoveHandle(frame, isOut, present.length, np.zeros((5, 6)),
                                    oppositeLength=None)
    assert getMotion(moved) == pytest.approx(getMotion(shape))
    assert moved.path.keys[frame].handleOut if isOut else moved.path.keys[frame].handleIn


@pytest.mark.parametrize("indices", [[1], [0, 2], []])
def testAverageCurveIsTheAverageOfThePoints(indices):
    shape = makeCurvedShape()
    average = shape.getAverageCurve(indices)
    assert average.keys.keys() == shape.path.keys.keys()
    for frame in np.linspace(min(average.keys), max(average.keys), 9):
        points = shape.path.getValueAt(frame)[indices or slice(None)]
        assert average.getValueAt(frame) == pytest.approx(points[:, :2].mean(axis=0))


def moveKeys(shape, **keys):
    """Return a copy of a shape with other positions at some frames, such as k10=5."""
    for name, x in keys.items():
        frame = int(name[1:])
        shape = shape.copyAndSetKey(frame, shape.path.getValueAt(frame) + x)
    return shape


def testFramesThatChangeAreThoseAroundTheKeys():
    square = Shape("a", Curve({frame: Key(makeRectangle(0, 0, 10, 10) + frame, interpolation)
                               for frame, interpolation in zip(
                                   range(10, 80, 10),
                                   (LINEAR, SMOOTH, BEZIER, SMOOTH, LINEAR, SMOOTH, SMOOTH))}))
    other = Shape("b", Curve({1: Key(makeRectangle(0, 0, 10, 10))}), range=(20, 25))
    before = RotoData(shapes=[square, other])
    for changed, expected in (
            (square, None), (replace(square, name="c"), None),
            (moveKeys(square, k40=1), (20, 60)), (moveKeys(square, k10=1), (-inf, 30)),
            (moveKeys(square, k20=1), (10, 40)), (moveKeys(square, k70=1), (50, inf)),
            (moveKeys(square, k35=1), (20, 50)), (square.copyAndDeleteKey(40), (20, 60)),
            (square.copyAndMoveKey(40, 45, square.path.keys[40].values), (20, 60)),
            (square.copyAndSetInterpolation(40, CONSTANT), (20, 60)),
            (replace(square, range=(5, 8)), (-inf, inf)),
            (replace(square, operation="subtract"), (-inf, inf))):
        after = RotoData(shapes=[changed, other])
        assert findChangedFrames(before, after) == findChangedFrames(after, before) == expected
        # The frames outside really do not change.
        first, last = expected or (inf, -inf)
        for frame in range(1, 90):
            if not first <= frame <= last and changed.range is None:
                assert (square.getOutlineAt(frame) == changed.getOutlineAt(frame)).all()


def testFramesThatChangeWithTheFeather():
    keys = {frame: Key(np.array([[float(frame)]])) for frame in (10, 20, 30, 40, 50)}
    square = Shape("square", Curve({1: Key(makeRectangle(0, 0, 10, 10))}), feather=Curve(keys))
    softer = replace(square, feather=Curve(keys | {10: Key(np.array([[5.0]]))}))
    assert findChangedFrames(RotoData(shapes=[square]), RotoData(shapes=[softer])) == (-inf, 30)
    # The keys of the path and of the feather change together.
    moved = softer.copyAndSetKey(60, makeRectangle(5, 5, 9, 9))
    assert findChangedFrames(RotoData(shapes=[square]),
                             RotoData(shapes=[moved])) == (-inf, inf)


def testFeatherIsNeverNegative():
    shape = makeShape(feather=Curve({0: Key(np.array([[-4.0]])), 10: Key(np.array([[6.0]]))}))
    assert [shape.getFeatherAt(frame) for frame in (0, 5, 10)] == pytest.approx([0, 1, 6])


def testFramesThatChangeWithTheList():
    a, b, c = [Shape(name, Curve({1: Key(makeRectangle(0, 0, 10, 10) + index)}), range=frames)
               for index, (name, frames) in enumerate((("a", (1, 9)), ("b", (20, 25)),
                                                       ("c", None)))]
    full = RotoData(shapes=[a, b, c])
    for shapes, expected in (([a, c], (20, 25)), ([b, c], (1, 9)), ([a, b], (-inf, inf)),
                             ([b, a, c], (1, 25)), ([a, b, c], None)):
        after = RotoData(shapes=shapes)
        assert findChangedFrames(full, after) == findChangedFrames(after, full) == expected
    assert findChangedFrames(full, replace(full, useIncomingMask=False)) == (-inf, inf)
    hidden = replace(b, enabled=False)
    assert findChangedFrames(full, RotoData(shapes=[a, hidden, c])) == (20, 25)
    renamed = replace(hidden, name="d")
    assert findChangedFrames(RotoData(shapes=[hidden]), RotoData(shapes=[renamed])) is None
    moved = b.copyAndSetKey(1, b.path.keys[1].values + 1)
    assert findChangedFrames(full, RotoData(shapes=[a, moved, c])) == (20, 25)
