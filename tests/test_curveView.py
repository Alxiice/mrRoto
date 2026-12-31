"""Tests of the lines that the curves panel draws."""
import re

import numpy as np
import pytest

from rotoLib.curves import (BEZIER, CONSTANT, INTERPOLATIONS, LINEAR, Curve, Handle, Key,
                            computeBezier)
from rotoLib.editor.curveView import describeCurves


def makeCurve(interpolation, **handles):
    """Return a curve of two values, with keys at 10, 16 and 20."""
    values = {10: [0, 50], 16: [90, 40], 20: [30, 40]}
    return Curve({frame: Key(np.array(value, float), interpolation, **handles)
                  for frame, value in values.items()})


def followPath(path):
    """Yield the frames and the values along an SVG path."""
    frame = value = 0.0
    for command, text in re.findall("([MHVC])([^MHVC]*)", path):
        numbers = [float(number) for number in text.split()]
        if command == "C":
            points = np.array([frame, value, *numbers]).reshape(4, 2)
            yield from (computeBezier(position, *points) for position in np.linspace(0, 1, 20))
        frame = numbers[0] if command == "H" else frame if command == "V" else numbers[-2]
        value = numbers[0] if command == "V" else value if command == "H" else numbers[-1]
        yield frame, value


@pytest.mark.parametrize("interpolation", INTERPOLATIONS)
def testLinesFollowTheCurve(interpolation):
    handle = Handle(3, np.array([-20.0, 5.0]))
    curve = makeCurve(interpolation, handleIn=handle, handleOut=handle)
    for column, line in enumerate(describeCurves(curve, 5, 30)):
        points = list(followPath(line["path"]))
        assert (points[0][0], points[-1][0]) == (5, 30)
        for frame, value in points:
            assert line["lowest"] - 0.01 <= value <= line["highest"] + 0.01
            if interpolation != CONSTANT:  # Its jumps have two values at the same frame.
                assert value == pytest.approx(curve.getValueAt(frame)[column], abs=0.05)


def testConstantKeyMakesAStep():
    line = describeCurves(makeCurve(CONSTANT), 10, 20)[0]
    assert line["path"] == "M10 0.000H10H16V90.000H20V30.000H20"


def testLongHandlesFitBetweenTheLowestAndTheHighestValues():
    line = describeCurves(makeCurve(BEZIER, handleOut=Handle(2, np.array([-50.0, 0]))), 10, 20)[0]
    assert line["lowest"] == pytest.approx(-100)


@pytest.mark.parametrize("frames, lowest, highest", [
    ((16, 30), 30, 90), ((1, 10), 0, 0), ((1, 5), 0, 0), ((25, 30), 30, 30), ((12, 14), 0, 90)])
def testOnlyWhatIsInTheSequenceMustFit(frames, lowest, highest):
    line = describeCurves(makeCurve(LINEAR), *frames)[0]
    assert (line["lowest"], line["highest"]) == (lowest, highest)


def testKeysOutsideTheSequenceAreKept():
    first, _ = describeCurves(makeCurve(LINEAR), 12, 18)
    assert first["path"].startswith("M10 0.000H10C") and first["path"].endswith("H20")
    assert first["keys"] == [[10, 0], [16, 90], [20, 30]]


def testOneKeyMakesAFlatLine():
    line = describeCurves(Curve({10: Key(np.array([7.0]))}), 1, 30)[0]
    assert (line["path"], line["lowest"], line["highest"]) == ("M1 7.000H10H30", 7, 7)
