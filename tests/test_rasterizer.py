"""Tests of the masks drawn from shapes."""
import numpy as np
import pytest

from rotoLib.curves import LINEAR, Curve, Key
from rotoLib.rasterizer import drawMask
from rotoLib.shapes import RotoData, Shape

BLACK = np.zeros((48, 66), np.float32)  # Qt adds bytes at the end of the rows of this width.


def makeBox(left, top, right, bottom, **settings):
    """Return a rectangle, as a bezier shape."""
    corners = [[left, top], [right, top], [right, bottom], [left, bottom]]
    return Shape("box", Curve({1: Key(np.hstack([corners, np.zeros((4, 4))]))}), **settings)


def draw(*shapes, incoming=BLACK, frame=1, useIncomingMask=True):
    return drawMask(RotoData(useIncomingMask, list(shapes)), frame, incoming)


def fill(left, top, right, bottom):
    """Return a mask with a white rectangle."""
    mask = BLACK.copy()
    mask[top:bottom, left:right] = 1
    return mask


def testShapeCoversItsPixels():
    assert (draw(makeBox(10, 5, 30, 20)) == fill(10, 5, 30, 20)).all()


def testPixelsAreKeptWhenHalfOfThemIsInside():
    mask = draw(makeBox(10.4, 5.6, 30.6, 20.4))
    assert (mask == fill(10, 6, 31, 20)).all()


def testCurvesHaveTheRightArea():
    # Four bezier points that draw a circle, with a radius of 20.
    tangent = 20 * 0.5523
    points = [[53, 24, 0, -tangent, 0, tangent], [33, 44, tangent, 0, -tangent, 0],
              [13, 24, 0, tangent, 0, -tangent], [33, 4, -tangent, 0, tangent, 0]]
    mask = draw(Shape("circle", Curve({1: Key(np.array(points))})))
    assert mask.sum() == pytest.approx(np.pi * 20 ** 2, rel=0.01)


def testShapeLargerThanTheImage():
    assert (draw(makeBox(-1e5, -1e5, 1e5, 1e5)) == 1).all()
    assert (draw(makeBox(-50, -50, 10, 5)) == fill(0, 0, 10, 5)).all()
    assert (draw(makeBox(100, 100, 200, 200)) == 0).all()


def testShapesAreAppliedInOrder():
    large = makeBox(10, 10, 40, 40)
    small = makeBox(10, 10, 20, 40, operation="subtract")
    assert (draw(large, small) == fill(20, 10, 40, 40)).all()
    assert (draw(small, large) == fill(10, 10, 40, 40)).all()


def testShapesCorrectTheIncomingMask():
    incoming = fill(0, 0, 33, 48)
    corrected = draw(makeBox(0, 0, 10, 48, operation="subtract"), makeBox(33, 0, 40, 48),
                     incoming=incoming)
    assert (corrected == fill(10, 0, 40, 48)).all()
    assert (incoming == fill(0, 0, 33, 48)).all()
    box = makeBox(50, 0, 60, 48)
    assert (draw(box, incoming=incoming, useIncomingMask=False) == fill(50, 0, 60, 48)).all()


@pytest.mark.parametrize("shapes", [[], [makeBox(60, 0, 66, 48)]])
def testMaskIsBinaryWithAndWithoutShapes(shapes):
    incoming = BLACK.copy()
    incoming[0, :6] = (-1, 0.02, 0.499, 0.5, 0.98, 7)
    assert draw(*shapes, incoming=incoming)[0, :6].tolist() == [0, 0, 0, 1, 1, 1]


def testOnlyActiveShapesAreDrawn():
    box = makeBox(0, 0, 66, 48, range=(5, 7))
    assert [draw(box, frame=frame).max() for frame in (4, 5, 7, 8)] == [0, 1, 1, 0]
    assert draw(makeBox(0, 0, 66, 48, enabled=False)).max() == 0


def testShapeMovesBetweenItsKeys():
    box = makeBox(0, 0, 10, 48)
    box.path.keys[1].interpolation = LINEAR
    box.path.keys[11] = Key(box.path.keys[1].values + [40, 0, 0, 0, 0, 0], LINEAR)
    assert (draw(box, frame=6) == fill(20, 0, 30, 48)).all()


def testOutlineThatCrossesItselfHasNoHole():
    # A star with five branches, drawn in one line.
    angles = np.arange(5) * 4 * np.pi / 5
    corners = np.stack([33 + 22 * np.sin(angles), 24 - 22 * np.cos(angles)], axis=1)
    star = Shape("star", Curve({1: Key(np.hstack([corners, np.zeros((5, 4))]))}))
    assert draw(star)[24, 33] == 1
