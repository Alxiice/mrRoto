"""Tests of the shapes and their JSON."""
import json

import numpy as np
import pytest

from rotoLib.curves import BEZIER, CONSTANT, LINEAR, SMOOTH, Curve, Handle, Key
from rotoLib.shapes import (RotoData, Shape, bsplineToBezier, fromJson, moveControlPoint,
                            movePoints, toJson)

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
    original, split = makeCurvedShape(), makeCurvedShape()
    split.addPoint(index, 0.3)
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
    shape.addPoint(2, 0.5)  # Between the last point and the first one.
    assert shape.path.keys[0].values[3] == pytest.approx([0, 30])
    assert shape.path.keys[9].values[3] == pytest.approx([5, 35])


def testDeletingPointsChangesAllTheKeys():
    original, shape = makeCurvedShape(), makeCurvedShape()
    shape.deletePoints([1, 3])
    for frame in (0, 4, 10, 13, 20):
        assert shape.getOutlineAt(frame) == pytest.approx(original.getOutlineAt(frame)[[0, 2, 4]])


def testThreePointsAlwaysRemain():
    shape = makeCurvedShape()
    with pytest.raises(ValueError, match="at least 3 points"):
        shape.deletePoints([0, 1, 2])
    assert len(shape.getOutlineAt(0)) == 5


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


def testInterpolationOfAKeyChangesInACopy():
    shape = makeShape()
    assert shape.copyAndSetInterpolation(0, CONSTANT).getOutlineAt(9)[0, 0] == 0
    assert shape.getOutlineAt(9)[0, 0] == pytest.approx(90)
