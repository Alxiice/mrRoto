"""Shapes that correct a mask, and the JSON text that stores them."""
import json
from collections.abc import Callable, Collection
from dataclasses import dataclass, field, replace
from itertools import zip_longest
from math import inf
from typing import Any

import numpy as np

from rotoLib.curves import BEZIER, INTERPOLATIONS, Curve, Handle, Key, computeBezier

# Number of values per point, for each kind of shape.
# bezier: x, y, then the incoming and outgoing tangents, relative to the point.
# bspline: x, y. The outline passes near the points.
POINT_SIZES: dict[str, int] = {"bezier": 6, "bspline": 2}

OPERATIONS: tuple[str, ...] = ("add", "subtract")
MIN_POINTS = 3
JSON_VERSION = 1

# Length of the tangents that draw a quarter of a circle, for a radius of 1.
CIRCLE_TANGENT: float = 4 / 3 * (np.sqrt(2) - 1)


@dataclass
class Shape:
    """A closed outline with its settings. Positions are in pixels of the full size image.

    It has two tracks, each with its own keys: "path" and "feather". The methods that change a key
    change the one of the path, unless another track is given.
    """
    name: str
    path: Curve  # Values: one row per point.
    kind: str = "bezier"
    operation: str = "add"
    enabled: bool = True
    range: tuple[int, int] | None = None  # First and last frames, or None for all the frames.
    # Width of the soft edge, in pixels. It is half inside the outline, and half outside.
    feather: Curve = field(default_factory=lambda: Curve({0: Key(np.zeros((1, 1)))}))

    @property
    def pointCount(self) -> int:
        """Return the number of points, which is the same in all the keys."""
        return len(next(iter(self.path.keys.values())).values)

    def isActive(self, frame: int) -> bool:
        """Return True if the shape changes the mask of this frame."""
        return self.enabled and (self.range is None or self.range[0] <= frame <= self.range[1])

    def getOutlineAt(self, frame: int) -> np.ndarray:
        """Return the bezier points of the outline at a frame, whatever the kind of the shape."""
        points = self.path.getValueAt(frame)
        return bsplineToBezier(points) if self.kind == "bspline" else points

    def getFeatherAt(self, frame: float) -> float:
        """Return the feather at a frame. A smooth curve can go below 0 between two keys."""
        return max(0.0, self.feather.getValueAt(frame).item())

    def getAverageCurve(self, indices: list[int]) -> Curve:
        """Return the curve of averagePosition for these points. It has the same keys."""
        return self._changePoints(lambda points: averagePosition(points, indices)).path

    def copyAndSetKey(self, frame: int, values: np.ndarray, track: str = "path") -> "Shape":
        """Return a copy of the shape that has these values at this frame.

        This adds a key at the frame. If there is already one, only its values change, and it
        keeps its interpolation.
        """
        keys: dict[int, Key] = dict(getattr(self, track).keys)
        keys[frame] = replace(keys[frame], values=values) if frame in keys else Key(values)
        return replace(self, **{track: Curve(keys)})

    def copyAndDeleteKey(self, frame: int, track: str = "path") -> "Shape":
        """Return a copy of the shape, where the key at this frame is deleted.

        The track must have another key, as it has no values without keys.
        """
        keys: dict[int, Key] = dict(getattr(self, track).keys)
        del keys[frame]
        return replace(self, **{track: Curve(keys)})

    def copyAndMoveKey(self, frame: int, newFrame: int, values: np.ndarray,
                       track: str = "path") -> "Shape":
        """Return a copy of the shape, where a key goes to another frame and has these values.

        No other key can be at the new frame.
        """
        keys: dict[int, Key] = dict(getattr(self, track).keys)
        keys[newFrame] = replace(keys.pop(frame), values=values)
        return replace(self, **{track: Curve(keys)})

    def copyAndSetInterpolation(self, frame: int, interpolation: str,
                                track: str = "path") -> "Shape":
        """Return a copy of the shape, where the key at this frame has another interpolation.

        A bezier key starts with the handles of the present curve, so that the motion stays the
        same. Only the jump after a constant key becomes a straight line.
        """
        isBezier = interpolation == BEZIER
        curve: Curve = getattr(self, track)
        handleIn, handleOut = curve.getHandles(frame) if isBezier else (None, None)
        return self._replaceKey(frame, track, interpolation=interpolation, handleIn=handleIn,
                                handleOut=handleOut)

    def copyAndMoveHandle(self, frame: int, isOut: bool, length: float, slopeChanges: np.ndarray,
                          oppositeLength: float | None, track: str = "path") -> "Shape":
        """Return a copy of the shape, where a handle of a bezier key has another length.

        The changes are added to its slopes, and to those of the opposite handle, which gets its
        own new length. Without this length, the handle moves alone.
        """
        curve: Curve = getattr(self, track)
        key = curve.keys[frame]
        handleIn, handleOut = curve.getHandles(frame)
        # The stored handles go first, as the others stop at the next key.
        handles = [key.handleIn or handleIn, key.handleOut or handleOut]
        for index, handle in enumerate(handles):
            newLength = length if index == isOut else oppositeLength
            if handle and newLength is not None:
                handles[index] = Handle(newLength, handle.slopes + slopeChanges)
        return self._replaceKey(frame, track, handleIn=handles[0], handleOut=handles[1])

    def copyAndAddPoint(self, index: int, position: float) -> "Shape":
        """Return a copy with a new point after another one, in all the keys.

        The position goes from 0, at the point of this index, to 1, at the next point.
        On a bezier shape, the outline does not change.
        """
        split = _splitBspline if self.kind == "bspline" else _splitBezier
        return self._changePoints(lambda points: split(points, index, position))

    def copyAndDeletePoints(self, indices: list[int]) -> "Shape":
        """Return a copy without these points, in all the keys."""
        if self.pointCount - len(set(indices)) < MIN_POINTS:
            raise ValueError(f"a shape needs at least {MIN_POINTS} points")
        return self._changePoints(lambda points: np.delete(points, indices, axis=0))

    def copyAndAddControlPoints(self, indices: list[int]) -> "Shape":
        """Return a copy where these points of a bezier shape are smooth, in all the keys."""
        return self._changePoints(lambda points: _addTangents(points, indices))

    def copyAndRemoveControlPoints(self, indices: list[int]) -> "Shape":
        """Return a copy where these points of a bezier shape are corners, in all the keys."""
        kept = np.ones((self.pointCount, 6))
        kept[indices, 2:] = 0
        return self._changePoints(lambda points: points * kept)

    def _replaceKey(self, frame: int, track: str, **changes: Any) -> "Shape":
        """Return a copy of the shape, where the key at this frame has other settings."""
        keys: dict[int, Key] = getattr(self, track).keys
        return replace(self, **{track: Curve(keys | {frame: replace(keys[frame], **changes)})})

    def _changePoints(self, change: Callable[[np.ndarray], np.ndarray]) -> "Shape":
        """Return a copy with a change of the points, in all the keys and their handles.

        The change must only mix and scale the points, without adding a constant. The same change
        then suits the slopes, and the frames between the keys follow.
        """
        def changeHandle(handle: Handle | None) -> Handle | None:
            return handle and replace(handle, slopes=change(handle.slopes))

        return replace(self, path=Curve({
            frame: replace(key, values=change(key.values), handleIn=changeHandle(key.handleIn),
                           handleOut=changeHandle(key.handleOut))
            for frame, key in self.path.keys.items()}))


@dataclass
class RotoData:
    """Everything the editor saves in the node. The first shape of the list is applied first."""
    useIncomingMask: bool = True
    shapes: list[Shape] = field(default_factory=list)


def findChangedFrames(before: RotoData, after: RotoData) -> tuple[float, float] | None:
    """Return the first and the last frames whose mask may not be the same, or None.

    The shapes that did not change must be the same objects in both.
    """
    if before.useIncomingMask != after.useIncomingMask:
        return -inf, inf
    old, new = list(before.shapes), list(after.shapes)
    # Without the same shapes at both ends, an added or deleted shape is alone.
    for end in (0, -1):
        while old and new and old[end] is new[end]:
            del old[end], new[end]
    ranges = [found for pair in zip_longest(old, new) if (found := _findShapeChanges(*pair))]
    if not ranges:
        return None
    return min(first for first, _ in ranges), max(last for _, last in ranges)


def _findShapeChanges(before: Shape | None, after: Shape | None) -> tuple[float, float] | None:
    """Return the first and the last frames where a shape does not draw the same thing, or None.

    There is no shape before it is added, and after it is deleted.
    """
    active = [shape.range or (-inf, inf) for shape in (before, after) if shape and shape.enabled]
    if not active:
        return None
    first, last = min(first for first, _ in active), max(last for _, last in active)
    if before and after and replace(before, name=after.name, path=after.path,
                                    feather=after.feather) == after:
        # Only the keys changed.
        changes = [found for found in (_findCurveChanges(before.path, after.path),
                                       _findCurveChanges(before.feather, after.feather)) if found]
        if not changes:
            return None
        first = max(first, min(start for start, _ in changes))
        last = min(last, max(end for _, end in changes))
    return (first, last) if first <= last else None


def _findCurveChanges(before: Curve, after: Curve) -> tuple[float, float] | None:
    """Return the first and the last frames where a curve may not have the same value, or None."""
    frames = sorted(before.keys | after.keys)
    changed = [index for index, frame in enumerate(frames)
               if before.keys.get(frame) != after.keys.get(frame)]
    if not changed:
        return None
    # A key changes the curve up to the second key on each side.
    return (frames[max(changed[0] - 2, 0)] if changed[0] > 0 else -inf,
            frames[min(changed[-1] + 2, len(frames) - 1)] if changed[-1] < len(frames) - 1
            else inf)


def averagePosition(points: np.ndarray, indices: list[int]) -> np.ndarray:
    """Return the average x and y of some points, or of all of them if there is no index."""
    return points[indices or slice(None), :2].mean(axis=0)


def movePoints(points: np.ndarray, x: float, y: float,
               indices: list[int] | slice = slice(None)) -> np.ndarray:
    """Return the points with some of them moved by a distance in pixels, or all of them."""
    points = points.copy()
    points[indices, :2] += (x, y)  # The tangents are relative to the points.
    return points


def moveControlPoint(points: np.ndarray, index: int, column: int, x: float, y: float,
                     alone: bool = False) -> np.ndarray:
    """Return the bezier points with a control point moved by a distance in pixels.

    The column is 2 for the incoming control point, and 4 for the outgoing one. On a smooth point,
    the opposite one turns with it, unless it must move alone.
    """
    points = points.copy()
    moved, opposite = points[index, column:column + 2], points[index, 6 - column:8 - column]
    lengths = np.hypot(*moved) * np.hypot(*opposite)
    # Between two keys, the control points of a smooth point are not always perfectly aligned.
    isSmooth = moved @ -opposite > 0.998 * lengths
    moved += (x, y)
    if isSmooth and not alone and moved.any():
        opposite[:] = -moved * np.hypot(*opposite) / np.hypot(*moved)
    return points


def makeRectangle(left: float, top: float, right: float, bottom: float) -> np.ndarray:
    """Return the bezier points of a rectangle."""
    corners = [[left, top], [right, top], [right, bottom], [left, bottom]]
    return np.hstack([corners, np.zeros((4, 4))])


def makeEllipse(left: float, top: float, right: float, bottom: float) -> np.ndarray:
    """Return the bezier points of the ellipse that fills a rectangle."""
    x, y = (left + right) / 2, (top + bottom) / 2
    along = CIRCLE_TANGENT * (right - left) / 2
    down = CIRCLE_TANGENT * (bottom - top) / 2
    return np.array([[x, top, -along, 0, along, 0],
                     [right, y, 0, -down, 0, down],
                     [x, bottom, along, 0, -along, 0],
                     [left, y, 0, down, 0, -down]])


def findOnOutline(outline: np.ndarray, x: float, y: float) -> tuple[int, float, float]:
    """Return where a closed outline is the closest to a position.

    It is the index of the point before, the position from there (0) to the next point (1), and
    the distance in pixels.
    """
    ends = np.roll(outline, -1, axis=0)
    curves = np.stack([outline[:, :2], outline[:, :2] + outline[:, 4:],
                       ends[:, :2] + ends[:, 2:4], ends[:, :2]])

    found: list[tuple[float, int, float]] = []  # Distance, index and position.
    for index, (a, b, c, d) in enumerate(curves.transpose(1, 0, 2)):
        # The vector from the given position to the curve: one polynomial for x, and one for y.
        toX, toY = np.transpose([d - 3 * c + 3 * b - a, 3 * (a - 2 * b + c), 3 * (b - a),
                                 a - (x, y)])
        squares = np.polyadd(np.polymul(toX, toX), np.polymul(toY, toY))
        # The closest place is an end of the side, or where the distance stops decreasing.
        # The other roots do no harm, as they also give positions on the curve.
        positions = np.clip([0, 1, *np.roots(np.polyder(squares)).real], 0, 1)
        distances = np.linalg.norm(computeBezier(positions[:, None], a, b, c, d) - (x, y), axis=1)
        found.append((float(distances.min()), index, float(positions[distances.argmin()])))
    distance, index, position = min(found)
    return index, position, distance


def bsplineToBezier(points: np.ndarray) -> np.ndarray:
    """Return the bezier points that draw exactly the same closed outline as a B-spline."""
    before, after = np.roll(points, 1, axis=0), np.roll(points, -1, axis=0)
    tangents = (after - before) / 6
    return np.hstack([(before + 4 * points + after) / 6, -tangents, tangents])


def _addTangents(points: np.ndarray, indices: list[int]) -> np.ndarray:
    """Return the points with tangents that follow the direction from a neighbour to the other."""
    tangents = (np.roll(points, -1, axis=0) - np.roll(points, 1, axis=0))[indices, :2] / 6
    points = points.copy()
    points[indices, 2:] = np.hstack([-tangents, tangents])
    return points


def _splitBspline(points: np.ndarray, index: int, position: float) -> np.ndarray:
    """Return the points with a new one, on the straight line between two neighbours."""
    following = (index + 1) % len(points)
    added = _mix(points[index], points[following], position)
    return np.insert(points, index + 1, added, axis=0)


def _splitBezier(points: np.ndarray, index: int, position: float) -> np.ndarray:
    """Return the points with a new one on the outline, which keeps its form (De Casteljau)."""
    following = (index + 1) % len(points)
    a, d = points[index, :2], points[following, :2]
    b, c = a + points[index, 4:], d + points[following, 2:4]

    ab, bc, cd = _mix(a, b, position), _mix(b, c, position), _mix(c, d, position)
    abc, bcd = _mix(ab, bc, position), _mix(bc, cd, position)
    added = _mix(abc, bcd, position)

    points = points.copy()
    points[index, 4:] = ab - a
    points[following, 2:4] = cd - d
    return np.insert(points, index + 1, np.hstack([added, abc - added, bcd - added]), axis=0)


def _mix(first: np.ndarray, second: np.ndarray, position: float) -> np.ndarray:
    """Return the value between two others, from 0 (first) to 1 (second)."""
    return first + (second - first) * position


def toJson(data: RotoData) -> str:
    """Return the JSON text of a RotoData. Without shapes, it is empty like in a new node.

    Another text would change the node, and Meshroom would compute its masks again.
    """
    return "" if data == RotoData() else toChangeJson(data, RotoData())


def fromJson(text: str) -> RotoData:
    """Return the RotoData of a JSON text. An empty text gives no shapes.

    Raise a ValueError that names the problem if the text is not valid.
    """
    return fromChangeJson(text, RotoData()) if text.strip() else RotoData()


def toChangeJson(data: RotoData, previous: RotoData) -> str:
    """Return the JSON text of a RotoData that comes after another one.

    A shape that did not change is only written as its position in the previous RotoData.
    """
    positions = {id(shape): index for index, shape in enumerate(previous.shapes)}
    content: dict[str, Any] = {
        "version": JSON_VERSION,
        "useIncomingMask": data.useIncomingMask,
        "shapes": [positions[id(shape)] if id(shape) in positions else _writeShape(shape)
                   for shape in data.shapes],
    }
    return json.dumps(content, separators=(",", ":"))


def fromChangeJson(text: str, previous: RotoData) -> RotoData:
    """Return the RotoData of a text of toChangeJson. It shares the shapes that did not change.

    Raise a ValueError that names the problem if the text is not valid.
    """
    try:
        content: dict[str, Any] = json.loads(text)
        version = content["version"]
        if version != JSON_VERSION:
            raise ValueError(f"version {version} is not supported by this version of mrRoto")
        shapes = [previous.shapes[shape] if isinstance(shape, int) else _readShape(shape)
                  for shape in content["shapes"]]
        return RotoData(bool(content["useIncomingMask"]), shapes)
    except KeyError as error:
        raise ValueError(f"Invalid shapes: {error} is missing.") from error
    except (AttributeError, IndexError, TypeError, ValueError) as error:
        raise ValueError(f"Invalid shapes: {error}.") from error


def _writeShape(shape: Shape) -> dict[str, Any]:
    """Return a shape as JSON content."""
    return {
        "name": shape.name,
        "kind": shape.kind,
        "operation": shape.operation,
        "enabled": shape.enabled,
        "range": shape.range,
        "path": _writeCurve(shape.path),
        "feather": _writeCurve(shape.feather),
    }


def _readShape(content: dict[str, Any]) -> Shape:
    """Return the shape of a JSON content."""
    kind = _readChoice(content["kind"], POINT_SIZES)
    frameRange = content["range"]
    if frameRange is not None:
        first, last = frameRange
        frameRange = (int(first), int(last))
    shape = Shape(
        name=str(content["name"]),
        path=_readCurve(content["path"], POINT_SIZES[kind]),
        kind=kind,
        operation=_readChoice(content["operation"], OPERATIONS),
        enabled=bool(content["enabled"]),
        range=frameRange,
        feather=_readCurve(content["feather"], 1),
    )
    if shape.pointCount < MIN_POINTS:
        raise ValueError(f"a shape needs at least {MIN_POINTS} points")
    return shape


def _writeCurve(curve: Curve) -> dict[str, Any]:
    """Return a curve as JSON content, in the order of the frames."""
    return {str(frame): _writeKey(key) for frame, key in sorted(curve.keys.items())}


def _writeKey(key: Key) -> dict[str, Any]:
    """Return a key as JSON content. Only bezier keys have handles."""
    content: dict[str, Any] = {"interpolation": key.interpolation,
                               "values": _writeArray(key.values)}
    if key.interpolation == BEZIER:
        for side, handle in (("in", key.handleIn), ("out", key.handleOut)):
            if handle:
                slopes = _writeArray(handle.slopes)
                content[side] = {"length": round(handle.length, 4), "slopes": slopes}
    return content


def _readCurve(content: dict[str, Any], pointSize: int) -> Curve:
    """Return the curve of a JSON content. All its keys must have the same number of values."""
    if not content:
        raise ValueError("a curve needs at least one key")
    count = len(next(iter(content.values()))["values"])
    shape = (count, pointSize)
    return Curve({int(frame): _readKey(key, shape) for frame, key in content.items()})


def _readKey(content: dict[str, Any], shape: tuple[int, int]) -> Key:
    """Return the key of a JSON content."""
    handles = [Handle(float(content[side]["length"]), _readArray(content[side]["slopes"], shape))
               if side in content else None for side in ("in", "out")]
    interpolation = _readChoice(content["interpolation"], INTERPOLATIONS)
    return Key(_readArray(content["values"], shape), interpolation, *handles)


def _writeArray(values: np.ndarray) -> list[list[float]]:
    """Return an array as lists. Four decimals are far below what can be seen."""
    return np.round(values, 4).tolist()


def _readArray(content: list[list[float]], shape: tuple[int, int]) -> np.ndarray:
    """Return the array of a JSON content, if it has the expected shape."""
    values = np.array(content, dtype=float)
    if values.shape != shape or not np.isfinite(values).all():
        raise ValueError(f"expected {shape[0]} rows of {shape[1]} numbers in each key")
    return values


def _readChoice(value: str, choices: Collection[str]) -> str:
    """Return the value if it is one of the choices."""
    if value not in choices:
        raise ValueError(f"'{value}' is not one of: {', '.join(choices)}")
    return value
