"""Tests of the masks drawn from shapes."""
from dataclasses import replace

import numpy as np
import pytest

from rotoLib.curves import LINEAR, Curve, Key
from rotoLib.rasterizer import Output, drawMask
from rotoLib.shapes import RotoData, Shape, makeEllipse, makeRectangle

BLACK = np.zeros((48, 66), np.float32)  # Qt adds bytes at the end of the rows of this width.


def makeBox(left, top, right, bottom, **settings):
    """Return a rectangle, as a bezier shape."""
    return Shape("box", Curve({1: Key(makeRectangle(left, top, right, bottom))}), **settings)


def draw(*shapes, incoming=BLACK, frame=1, useIncomingMask=True, **output):
    return drawMask(RotoData(useIncomingMask, list(shapes)), frame, incoming,
                    output=Output(**output))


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


def testEllipseCoversItsPixels():
    mask = draw(Shape("ellipse", Curve({1: Key(makeEllipse(3, 4, 63, 44))})))
    y, x = np.mgrid[:48, :66] + 0.5
    distance = ((x - 33) / 30) ** 2 + ((y - 24) / 20) ** 2
    assert (mask[distance < 0.95] == 1).all()
    assert (mask[distance > 1.05] == 0).all()
    assert mask.sum() == pytest.approx(np.pi * 30 * 20, rel=0.01)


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


@pytest.mark.parametrize("shapes", [[], [makeBox(60, 0, 66, 48)]])
def testSoftMaskKeepsTheGrays(shapes):
    incoming = BLACK.copy()
    incoming[0, :4] = (-1, 0.2, 0.8, 7)
    soft = draw(*shapes, incoming=incoming, isSoft=True)
    assert soft[0, :4].tolist() == pytest.approx([0, 0.2, 0.8, 1], abs=0.01)


def testSoftMaskHasSmoothEdges():
    mask = draw(makeBox(10.25, 0, 30, 48), isSoft=True)
    assert mask[24, 9:12].tolist() == pytest.approx([0, 0.75, 1], abs=0.05)


def makeFeather(width):
    return Curve({1: Key(np.array([[width]]))})


def testFeatherIsARampCentredOnTheOutline():
    row = draw(makeBox(20, -50, 100, 100, feather=makeFeather(10)), isSoft=True)[24]
    expected = np.clip((np.arange(66) + 0.5 - 20) / 10 + 0.5, 0, 1)
    assert row == pytest.approx(expected, abs=0.005)


def testSmallestFeatherIsTheAntialiasing():
    box = makeBox(10.25, 5, 30, 20)
    soft = draw(replace(box, feather=makeFeather(0.5)), isSoft=True)
    assert soft == pytest.approx(draw(box, isSoft=True), abs=0.01)


def testBinaryMaskHasNoFeather():
    box, other = makeBox(5, 5, 30, 40), makeBox(32, 5, 60, 40)
    feather = makeFeather(20)
    assert (draw(replace(box, feather=feather), replace(other, feather=feather))
            == draw(box, other)).all()


def testFeatherOfAShapeOutsideTheImage():
    """It still reaches the image, with the outline 2 pixels away."""
    mask = draw(makeBox(-40, -50, -2, 100, feather=makeFeather(10)), isSoft=True)
    assert mask[24, :5].tolist() == pytest.approx([0.25, 0.15, 0.05, 0, 0], abs=0.005)
    assert draw(makeBox(-40, -50, -20, 100, feather=makeFeather(10)), isSoft=True).max() == 0


def testFeatherIsMixedWithTheShapesBelow():
    large = makeBox(-50, -50, 100, 100)
    hole = makeBox(20, -50, 100, 100, operation="subtract", feather=makeFeather(10))
    half = makeBox(20, -50, 100, 100, feather=makeFeather(10))
    gray = np.full_like(BLACK, 0.5)
    ramp = np.clip((np.arange(66) + 0.5 - 20) / 10 + 0.5, 0, 1)
    assert draw(large, hole, isSoft=True)[24] == pytest.approx(1 - ramp, abs=0.01)
    assert draw(half, incoming=gray, isSoft=True)[24] == pytest.approx(0.5 + ramp / 2, abs=0.01)
    assert draw(hole, incoming=gray, isSoft=True)[24] == pytest.approx(0.5 - ramp / 2, abs=0.01)


def testFeatherFollowsTheScaleOfTheMask():
    data = RotoData(shapes=[makeBox(20, -50, 100, 100, feather=makeFeather(20))])
    small = drawMask(data, 1, BLACK[::2, ::2], (0.5, 0.5), Output(isSoft=True))
    assert small[12] == pytest.approx(np.clip((np.arange(33) - 9.5) / 10 + 0.5, 0, 1), abs=0.01)


def testInvertedMask():
    box = makeBox(10, 5, 30, 20)
    assert (draw(box, isInverted=True) == 1 - fill(10, 5, 30, 20)).all()
    assert (draw(isInverted=True) == 1).all()
    gray = np.full_like(BLACK, 0.2)
    assert draw(incoming=gray, isSoft=True, isInverted=True) == pytest.approx(1 - gray)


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


def testSmallMaskHasTheSameShapes():
    box = makeBox(10, 4, 30, 20)
    small = drawMask(RotoData(shapes=[box]), 1, BLACK[::2, ::2], scale=(0.5, 0.5))
    assert (small == fill(10, 4, 30, 20)[::2, ::2]).all()
