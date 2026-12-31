"""Animated values: keys, and what happens between them."""
from dataclasses import dataclass, field
from typing import Any, TypeVar

import numpy as np

Value = TypeVar("Value", float, np.ndarray)  # One number, or an array of them.

CONSTANT = "constant"  # Hold the value until the next key.
LINEAR = "linear"      # Aim straight at the keys on each side.
SMOOTH = "smooth"      # Follow the direction from the previous key to the next one.
BEZIER = "bezier"      # Follow the two handles of the key.
INTERPOLATIONS: tuple[str, ...] = (CONSTANT, LINEAR, SMOOTH, BEZIER)


@dataclass
class Handle:
    """One side of a bezier key: its length in frames, and one slope per value."""
    length: float
    slopes: np.ndarray

    def __eq__(self, other: object) -> bool:
        return (isinstance(other, Handle) and self.length == other.length
                and np.array_equal(self.slopes, other.slopes))


@dataclass
class Key:
    """The values at one frame, in an array of any shape. All the values share the same timing."""
    values: np.ndarray
    interpolation: str = LINEAR
    # Only used by bezier keys. A side without a handle continues the other one. Without any, the
    # key behaves like a smooth one.
    handleIn: Handle | None = None
    handleOut: Handle | None = None

    def __eq__(self, other: object) -> bool:
        return (isinstance(other, Key) and self.interpolation == other.interpolation
                and np.array_equal(self.values, other.values)
                and self.handleIn == other.handleIn and self.handleOut == other.handleOut)


@dataclass
class Curve:
    """Keys by frame. A curve needs at least one key to have a value."""
    keys: dict[int, Key] = field(default_factory=dict)

    def getValueAt(self, frame: float) -> np.ndarray:
        """Return the values at a frame. They hold before the first key and after the last one."""
        frames = sorted(self.keys)
        previous = max((f for f in frames if f <= frame), default=frames[0])
        following = min((f for f in frames if f > frame), default=frames[-1])
        start = self.keys[previous]
        if frame <= previous or previous == following or start.interpolation == CONSTANT:
            return start.values

        times, values = self.getControlPoints(previous, following)
        return computeBezier(_solveTime(frame, *times), *values)

    def getControlPoints(self, first: int, second: int) -> tuple[list[float], list[np.ndarray]]:
        """Return the frames and the values of the four points that draw a curve between two keys.

        The keys must be neighbours. The curve is a cubic bezier, both in time and in value,
        except after a constant key.
        """
        start, end = self.keys[first].values, self.keys[second].values
        handleOut, handleIn = self._getHandle(first, second), self._getHandle(second, first)
        return ([first, first + handleOut.length, second - handleIn.length, second],
                [start, start + handleOut.length * handleOut.slopes,
                 end - handleIn.length * handleIn.slopes, end])

    def getHandles(self, frame: int) -> tuple[Handle | None, Handle | None]:
        """Return the handles that make the curve on each side of a key, in any interpolation.

        A side without a neighbour key has none.
        """
        before = max((f for f in self.keys if f < frame), default=None)
        after = min((f for f in self.keys if f > frame), default=None)
        return (None if before is None else self._getHandle(frame, before),
                None if after is None else self._getHandle(frame, after))

    def _getHandle(self, frame: int, neighbour: int) -> Handle:
        """Return the handle of a key, on the side of a neighbour key."""
        key = self.keys[frame]
        gap = abs(neighbour - frame)
        if key.interpolation == BEZIER:
            handle, opposite = key.handleIn, key.handleOut
            if neighbour > frame:
                handle, opposite = opposite, handle
            if handle:
                # Going past the neighbour would give two values to the same frame.
                return Handle(min(handle.length, gap), handle.slopes)
            if opposite:  # The key was the first or the last one when it got its handle.
                return Handle(gap / 3, opposite.slopes)
        # A third of the gap keeps a constant speed when the slopes are those of a straight line.
        if key.interpolation in (SMOOTH, BEZIER):
            return Handle(gap / 3, self._getSmoothSlopes(frame))
        return Handle(gap / 3, self._getSlopes(frame, neighbour))

    def _getSmoothSlopes(self, frame: int) -> np.ndarray:
        """Return the slopes from the previous key to the next one."""
        before = max((f for f in self.keys if f < frame), default=frame)
        after = min((f for f in self.keys if f > frame), default=frame)
        return self._getSlopes(before, after)

    def _getSlopes(self, first: int, second: int) -> np.ndarray:
        """Return the slopes of the straight line between two keys."""
        return (self.keys[second].values - self.keys[first].values) / (second - first)


def computeBezier(position: Any, a: Value, b: Value, c: Value, d: Value) -> Value:
    """Return the point of a cubic bezier, at a position from 0 to 1."""
    rest = 1 - position
    return (rest ** 3 * a + 3 * rest ** 2 * position * b
            + 3 * rest * position ** 2 * c + position ** 3 * d)


def _solveTime(frame: float, a: float, b: float, c: float, d: float) -> float:
    """Return the position where a bezier in time reaches a frame. Time never goes back."""
    low, high = 0.0, 1.0
    for _ in range(40):  # Each step halves the error.
        middle = (low + high) / 2
        if computeBezier(middle, a, b, c, d) < frame:
            low = middle
        else:
            high = middle
    return (low + high) / 2
