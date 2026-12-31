"""Tests of the values between keys."""
import numpy as np
import pytest

from rotoLib.curves import (BEZIER, CONSTANT, INTERPOLATIONS, LINEAR, SMOOTH,
                            Curve, Handle, Key, computeBezier)


def makeCurve(values, interpolation, **handles):
    """Return a curve of one number, from its value at each key."""
    return Curve({frame: Key(np.array([float(value)]), interpolation, **handles)
                  for frame, value in values.items()})


@pytest.mark.parametrize("interpolation", INTERPOLATIONS)
def testCurveGoesThroughItsKeys(interpolation):
    values = {1: 0, 5: 80, 6: -20, 20: 40}
    curve = makeCurve(values, interpolation)
    for frame, value in values.items():
        assert curve.getValueAt(frame) == pytest.approx(value)


@pytest.mark.parametrize("interpolation", INTERPOLATIONS)
def testValueHoldsOutsideTheKeys(interpolation):
    curve = makeCurve({10: 3, 20: 7}, interpolation)
    assert curve.getValueAt(0) == 3
    assert curve.getValueAt(99) == 7


@pytest.mark.parametrize("interpolation", INTERPOLATIONS)
def testOneKeyGivesTheSameValueEverywhere(interpolation):
    curve = makeCurve({10: 3}, interpolation)
    assert [curve.getValueAt(frame)[0] for frame in (0, 10, 20)] == [3, 3, 3]


def testConstantHoldsUntilTheNextKey():
    curve = makeCurve({0: 0, 10: 100}, CONSTANT)
    assert curve.getValueAt(9) == 0
    assert curve.getValueAt(10) == 100


@pytest.mark.parametrize("interpolation", [LINEAR, SMOOTH, BEZIER])
def testTwoKeysWithoutHandlesMakeAStraightLine(interpolation):
    curve = makeCurve({0: 0, 10: 100}, interpolation)
    assert curve.getValueAt(3) == pytest.approx(30)


def testSmoothKeyHasNoCorner():
    curve = makeCurve({0: 0, 10: 100, 20: 120}, SMOOTH)
    step = 0.001
    before = (curve.getValueAt(10) - curve.getValueAt(10 - step)) / step
    after = (curve.getValueAt(10 + step) - curve.getValueAt(10)) / step
    assert before == pytest.approx(6, abs=0.01)
    assert after == pytest.approx(6, abs=0.01)


def testFlatHandlesEaseInAndOut():
    flat = Handle(5, np.array([0.0]))
    curve = makeCurve({0: 0, 10: 100}, BEZIER, handleIn=flat, handleOut=flat)
    assert curve.getValueAt(1) < 5
    assert curve.getValueAt(5) == pytest.approx(50)
    assert curve.getValueAt(9) > 95


def testTooLongHandlesStopAtTheNextKey():
    tooLong = Handle(1000, np.array([0.0]))
    curve = makeCurve({0: 0, 10: 100}, BEZIER, handleIn=tooLong, handleOut=tooLong)
    values = [curve.getValueAt(frame)[0] for frame in np.linspace(0, 10, 50)]
    assert values == sorted(values)


@pytest.mark.parametrize("interpolation", [LINEAR, SMOOTH, BEZIER])
def testControlPointsDrawTheCurve(interpolation):
    curve = makeCurve({0: 0, 10: 100, 14: 30}, interpolation,
                      handleOut=Handle(6, np.array([-5.0])))
    times, values = curve.getControlPoints(0, 10)
    for position in (0, 0.2, 0.7, 1):
        frame = computeBezier(position, *times)
        assert curve.getValueAt(frame) == pytest.approx(computeBezier(position, *values))


def testHandlesOfAKeyInEachInterpolation():
    def slopes(interpolation):
        curve = makeCurve({0: 0, 9: 90, 15: 0}, interpolation)
        return [(handle.length, handle.slopes[0]) if handle else None
                for frame in (0, 9, 15) for handle in curve.getHandles(frame)]

    assert slopes(LINEAR) == [None, (3, 10), (3, 10), (2, -15), (2, -15), None]
    assert slopes(SMOOTH) == slopes(BEZIER) == [None, (3, 10), (3, 0), (2, 0), (2, -15), None]


def testSideWithoutAHandleContinuesTheOtherOne():
    """An eased last key stays still when a key is added after it, and the same before a first."""
    handle = Handle(2, np.array([0.0]))
    after = makeCurve({0: 0, 10: 100, 19: 100}, BEZIER, handleIn=handle)
    assert after.getHandles(10) == (handle, Handle(3, handle.slopes))
    assert after.getValueAt(13) == pytest.approx(100)
    before = makeCurve({0: 100, 9: 100, 20: 0}, BEZIER, handleOut=handle)
    assert before.getHandles(9) == (Handle(3, handle.slopes), handle)


def testKeysKeepTheShapeOfTheirValues():
    curve = Curve({0: Key(np.zeros((4, 6))), 10: Key(np.ones((4, 6)))})
    assert curve.getValueAt(5) == pytest.approx(np.full((4, 6), 0.5))


def testKeysAreEqualWhenTheirValuesAre():
    def makeKey(value=1.0, slope=2.0):
        return Key(np.full((3, 6), value), "bezier", Handle(1, np.full((3, 6), slope)))

    assert makeKey() == makeKey()
    assert makeKey() != makeKey(value=3)
    assert makeKey() != makeKey(slope=3)
